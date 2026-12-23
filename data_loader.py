"""yfinance data access with Streamlit caching and graceful failure.

Every loader returns a `LoadResult` (data + human-readable warnings) instead of raising,
so the UI can show a warning and keep running when Yahoo rate-limits or a quote is missing.
Pass `demo=True` to use synthetic data (offline testing).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import re

import numpy as np
import pandas as pd
import streamlit as st

import config
import demo_data


@dataclass
class LoadResult:
    data: Any
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.data is not None and not (isinstance(self.data, (pd.DataFrame, dict)) and len(self.data) == 0)


def _explain(exc: Exception, what: str) -> str:
    msg = str(exc)
    if "Rate" in type(exc).__name__ or "rate limit" in msg.lower() or "Too Many Requests" in msg:
        return f"Yahoo Finance rate-limited the request for {what}. Wait a minute, then hit Refresh."
    return f"Could not load {what}: {type(exc).__name__}: {msg[:160]}"


# --------------------------------------------------------------------------------------
# Daily OHLCV
# --------------------------------------------------------------------------------------
def fetch_daily_ohlcv(tickers: tuple[str, ...], period: str = config.DAILY_HISTORY_PERIOD,
                      demo: bool = False) -> LoadResult:
    """Daily OHLCV per ticker. In live mode, today's bar is overlaid with the latest 1-minute quote, so every
    number built from daily prices (briefing, tape, KPIs, desks) updates on each refresh."""
    res = _fetch_daily_cached(tickers, period, demo)
    if not live_on() or not res.data:
        return res
    q = live_quotes(tuple(res.data), demo)
    if not q:
        return res
    return LoadResult({t: overlay_quote(df, q.get(t), t) for t, df in res.data.items()}, res.warnings)


_OHLC = ["Open", "High", "Low", "Close"]


def adjust_dividends(df: pd.DataFrame) -> pd.DataFrame:
    """Raw Yahoo bars -> dividend-adjusted OHLCV. Yahoo lists a dividend before it adjusts the older prices for it, so an
    ex-dividend day briefly looks like a loss. Any listed dividend Yahoo hasn't applied yet is applied here."""
    df = df.copy()
    if "Adj Close" in df:
        f = (df["Adj Close"] / df["Close"]).ffill().bfill().fillna(1.0)
        div = df["Dividends"].fillna(0.0) if "Dividends" in df else pd.Series(0.0, index=df.index)
        for i in np.flatnonzero(div.to_numpy() > 0):
            if i == 0:
                continue
            want = 1 - float(div.iloc[i]) / float(df["Close"].iloc[i - 1])
            have = float(f.iloc[i - 1] / f.iloc[i])
            if 0 < want < 1 and (1 - have) < (1 - want) / 2:
                f.iloc[:i] *= want
        df[_OHLC] = df[_OHLC].mul(f / f.iloc[-1], axis=0)
    return df[_OHLC + ["Volume"]]


def fill_blank_closes(t: str, df: pd.DataFrame, bars: pd.Series | None) -> tuple[pd.DataFrame, list[pd.Timestamp]]:
    """Yahoo often leaves the newest finished session's close blank, or drops the row. Fill it with the last 5-minute
    price of that session. Returns (bars with a close, sessions that still have none)."""
    from analytics import sessions
    df = df.copy()
    blank = set(df.index[df["Close"].isna() & df["Open"].notna()])
    df = df[df["Close"].notna()]
    if df.empty:
        return df, []
    filled = []
    if bars is not None and len(bars.dropna()):
        b = bars.dropna()
        b = b.groupby(b.index.tz_convert(sessions.exchange_tz(t)).tz_localize(None).normalize()).agg(["first", "max", "min", "last"])
        for day, r in b.iterrows():
            if day in df.index or day < df.index[0] or (day.weekday() >= 5 and not t.endswith("-USD")):
                continue
            df.loc[day, _OHLC] = [r["first"], r["max"], r["min"], r["last"]]
            df.loc[day, "Volume"] = 0
            blank.discard(day)
            filled.append(f"{day:%Y-%m-%d}")
        df = df.sort_index()
    df.attrs["filled"] = filled
    return df, sorted(blank)


def splice_contract(cont: pd.DataFrame, contract: pd.DataFrame | None) -> pd.DataFrame | None:
    """Yahoo's =F series jumps from one contract to the next, so a change across the roll mixes two prices. Use the
    current contract's own history instead. None if it isn't available."""
    if contract is None or len(contract) < 10:
        return None
    newer = cont[cont.index > contract.index[-1]]
    return pd.concat([contract, newer]) if len(newer) else contract


@st.cache_data(ttl=3600, show_spinner=False)
def _front_contracts(tickers: tuple[str, ...]) -> dict[str, str]:
    """{"HG=F": "HGH27.CMX"}: the contract Yahoo's continuous ticker is quoting now. Missing if Yahoo won't say."""
    import yfinance as yf
    from concurrent.futures import ThreadPoolExecutor

    def one(t):
        try:
            return t, yf.Ticker(t).info.get("underlyingSymbol")
        except Exception:                               # reported by the caller as "couldn't confirm the contract"
            return t, None
    with ThreadPoolExecutor(8) as pool:
        return {t: c for t, c in pool.map(one, tickers) if c}


def _recent_bars(tickers: tuple[str, ...]) -> dict[str, pd.Series]:
    """Last 5 days of 5-minute closes (regular session), used only to fill blank daily closes."""
    import yfinance as yf
    if not tickers:
        return {}
    raw = yf.download(list(tickers), period="5d", interval="5m", group_by="ticker", progress=False, threads=True,
                      prepost=False, auto_adjust=False)
    if raw is None or raw.empty:
        return {}
    out = {}
    for t in tickers:
        if isinstance(raw.columns, pd.MultiIndex) and t not in raw.columns.get_level_values(0):
            continue
        s = (raw[t] if isinstance(raw.columns, pd.MultiIndex) else raw)["Close"].dropna()
        if len(s):
            s.index = s.index.tz_localize("UTC") if s.index.tz is None else s.index
            out[t] = s
    return out


@st.cache_data(ttl=900, show_spinner="Loading daily OHLCV...")
def _fetch_daily_cached(tickers: tuple[str, ...], period: str = config.DAILY_HISTORY_PERIOD,
                        demo: bool = False) -> LoadResult:
    """Daily OHLCV per ticker -> LoadResult(data={ticker: DataFrame[Open, High, Low, Close, Volume]}).
    Dividends are adjusted here and blank closes are filled from 5-minute bars. With period="3mo" (briefing, tape and
    email) futures use the current contract's own history; longer periods keep Yahoo's continuous series."""
    if demo:
        days = {"3mo": None, "10y": 2520, "5y": 1260}.get(period, 504)
        return LoadResult({t: demo_data.briefing_daily(t, 70) if period == "3mo" else demo_data.daily_ohlcv(t, days)
                           for t in tickers})

    import yfinance as yf
    out: dict[str, pd.DataFrame] = {}
    warns: list[str] = []
    from analytics import sessions
    rolls = tuple(t for t in tickers if t.endswith("=F") and t not in config.FALLBACKS) if period == "3mo" else ()
    front = _front_contracts(rolls) if rolls else {}
    try:
        raw = yf.download(list(tickers) + list(front.values()), period=period, interval="1d", auto_adjust=False,
                          actions=True, group_by="ticker", progress=False, threads=True)
    except Exception as e:
        return LoadResult({}, [_explain(e, "daily prices")])
    if raw is None or raw.empty:
        return LoadResult({}, ["Yahoo Finance returned no daily data (rate limit or network issue)."])
    try:
        recent = _recent_bars(tuple(t for t in tickers if not t.endswith(("=F", "=X"))))
    except Exception as e:
        recent = {}
        warns.append(_explain(e, "5-minute bars used to fill blank closes"))

    def daily(t: str) -> tuple[pd.DataFrame, list[pd.Timestamp]]:
        df = (raw[t] if isinstance(raw.columns, pd.MultiIndex) else raw).copy()
        df.index = pd.to_datetime(df.index).tz_localize(None)
        df, blank = fill_blank_closes(t, df, recent.get(t))
        return (adjust_dividends(df) if len(df) else df), blank

    today = pd.Timestamp.now(tz="America/New_York").tz_localize(None).normalize()
    for t in tickers:
        try:
            df, blank = daily(t)
            if df.empty:
                warns.append(f"{t}: no daily data returned - dropped from the basket.")
                continue
            if t in rolls:
                own = None
                if t in front:
                    try:
                        own, blank2 = daily(front[t])
                        own = splice_contract(df, own)
                        blank = blank2 if own is not None else blank
                    except KeyError:
                        own = None
                if own is None:
                    df.attrs["roll_unknown"] = True
                    warns.append(f"{t}: couldn't confirm the futures contract, so its 1-day change isn't shown.")
                else:
                    df = own
            sessions.note_gaps(df, blank)
            if blank:
                warns.append(f"{t}: Yahoo has no close for {', '.join(f'{d:%b %d}' for d in blank)}.")
            if (today - df.index[-1]).days > config.MAX_PRICE_AGE_DAYS:
                warns.append(f"{t}: latest price is from {df.index[-1]:%b %d} ({(today - df.index[-1]).days} days old).")
            out[t] = df
        except KeyError:
            warns.append(f"{t}: not found on Yahoo Finance - dropped from the basket.")
    for t in [t for t in tickers if t not in out]:          # Stooq backup (only if you set an API key)
        b = fetch_stooq(t)
        if b is not None and not b.empty:
            out[t] = b
            warns.append(f"{t}: Yahoo had no data - using Stooq backup prices.")
    return LoadResult(out, warns)


def close_panel(daily: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Align closes on the common (equity) trading calendar."""
    return pd.DataFrame({t: df["Close"] for t, df in daily.items()}).sort_index().ffill(limit=2)


# --------------------------------------------------------------------------------------
# Intraday bars
# --------------------------------------------------------------------------------------
@st.cache_data(ttl=600, show_spinner="Loading 5-minute bars...")
def fetch_intraday(ticker: str, period: str = config.INTRADAY_PERIOD,
                   interval: str = config.INTRADAY_INTERVAL, demo: bool = False) -> LoadResult:
    """5-minute bars in US/Eastern, regular session only."""
    if demo:
        return LoadResult(demo_data.intraday_5m(ticker))

    import yfinance as yf
    try:
        df = yf.Ticker(ticker).history(period=period, interval=interval, auto_adjust=False, prepost=False)
    except Exception as e:
        return LoadResult(None, [_explain(e, f"{ticker} intraday bars")])
    if df is None or df.empty:
        return LoadResult(None, [f"{ticker}: no intraday bars returned (yfinance keeps 5m data for ~60 days)."])
    idx = pd.to_datetime(df.index)
    df.index = idx.tz_localize("UTC").tz_convert("America/New_York") if idx.tz is None else idx.tz_convert("America/New_York")
    df = df.between_time(config.SESSION_OPEN, config.SESSION_CLOSE, inclusive="left")
    warns = [] if df["Volume"].sum() > 0 else [f"{ticker}: intraday volume is zero (index or illiquid ticker)."]
    return LoadResult(df[["Open", "High", "Low", "Close", "Volume"]], warns)


# --------------------------------------------------------------------------------------
# Options
# --------------------------------------------------------------------------------------
@st.cache_data(ttl=900, show_spinner=False)
def fetch_option_expiries(ticker: str, demo: bool = False) -> LoadResult:
    if ticker in config.NO_OPTIONS:
        return LoadResult([], [f"{ticker} has no listed options on Yahoo Finance; pick an ETF or stock."])
    if demo:
        return LoadResult(demo_data.expiries(ticker))
    import yfinance as yf
    try:
        exps = list(yf.Ticker(ticker).options)
    except Exception as e:
        return LoadResult([], [_explain(e, f"{ticker} option expiries")])
    return LoadResult(exps, [] if exps else [f"{ticker}: no option expiries available."])


@st.cache_data(ttl=300, show_spinner="Loading option chain...")
def fetch_option_chain(ticker: str, expiry: str, demo: bool = False) -> LoadResult:
    """-> LoadResult(data={"calls": DataFrame, "puts": DataFrame, "spot": float, "expiry": str})."""
    if demo:
        spot = float(demo_data.daily_ohlcv(ticker)["Close"].iloc[-1])
        calls, puts = demo_data.option_chain(ticker, expiry, spot)
        return LoadResult({"calls": calls, "puts": puts, "spot": spot, "expiry": expiry})

    import yfinance as yf
    try:
        tk = yf.Ticker(ticker)
        chain = tk.option_chain(expiry)
        spot = None
        try:
            spot = float(tk.fast_info["last_price"])
        except Exception:
            pass
        if not spot or not np.isfinite(spot):
            hist = tk.history(period="5d")
            spot = float(hist["Close"].iloc[-1]) if not hist.empty else None
    except Exception as e:
        return LoadResult(None, [_explain(e, f"{ticker} {expiry} option chain")])
    if spot is None:
        return LoadResult(None, [f"{ticker}: could not determine a spot price."])
    if chain.calls.empty or chain.puts.empty:
        return LoadResult(None, [f"{ticker} {expiry}: option chain is empty."])
    return LoadResult({"calls": chain.calls, "puts": chain.puts, "spot": spot, "expiry": expiry})


# --------------------------------------------------------------------------------------
# Morning briefing sources
# --------------------------------------------------------------------------------------
FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"


def _fred_one(sid: str) -> tuple[str, pd.Series | None, str | None]:
    import io
    import requests
    try:
        r = requests.get(FRED_CSV.format(sid), timeout=(5, 20),
                         headers={"User-Agent": "Mozilla/5.0 (Macintosh) desk-monitor", "Accept": "text/csv"})
        r.raise_for_status()
        df = pd.read_csv(io.StringIO(r.text))
        s = pd.Series(pd.to_numeric(df.iloc[:, 1], errors="coerce").values,
                      index=pd.to_datetime(df.iloc[:, 0])).dropna()
        if s.empty:
            raise ValueError("empty series")
        return sid, s, None
    except Exception as e:
        return sid, None, f"FRED {sid}: {type(e).__name__} - {str(e)[:120]}"


@st.cache_data(ttl=6 * 3600, show_spinner="Loading FRED series...")
def fetch_fred(series_ids: tuple[str, ...], demo: bool = False) -> LoadResult:
    """FRED series via the public CSV endpoint (no API key), fetched in parallel. -> {series_id: Series}."""
    if demo:
        return LoadResult({s: demo_data.fred_series(s) for s in series_ids})
    from concurrent.futures import ThreadPoolExecutor
    out, warns = {}, []
    import lkg
    import sources
    with ThreadPoolExecutor(max_workers=min(8, max(len(series_ids), 1))) as pool:
        for sid, s, err in pool.map(_fred_one, series_ids):
            s, w = lkg.guard(f"fred_{sid}", s, [err] if err else [], sources.validate_series)
            if s is not None:
                out[sid] = s
            warns += [f"FRED {sid}: {x}" if x.startswith(lkg.STALE_PREFIX) else x for x in w]
            old = fred_age_warning(sid, s)
            warns += [old] if old else []
    return LoadResult(out, warns)


def fred_age_warning(sid: str, s: pd.Series | None, today: pd.Timestamp | None = None) -> str | None:
    """A series can download fine and still be months old. Daily and weekly series plus CPI are checked; other monthly
    series are flagged on the Macro page, which knows each release's lag."""
    from analytics import macro
    if s is None or s.dropna().size < 3:
        return None
    s = s.dropna()
    freq = macro._freq(s)
    limit = config.MAX_FRED_AGE_DAYS.get(freq)
    if limit is None or (freq == "M" and sid not in config.INFLATION_SERIES):
        return None
    age = ((today or pd.Timestamp.today()).normalize() - s.index[-1]).days
    return f"FRED {sid}: latest value is from {s.index[-1]:%b %d, %Y} ({age} days old)." if age > limit else None


def _norm_news(item: dict) -> dict | None:
    """yfinance has shipped two news formats; normalize both to title/publisher/link/time."""
    c = item.get("content", item)
    title = c.get("title")
    if not title:
        return None
    link = (c.get("canonicalUrl") or {}).get("url") or (c.get("clickThroughUrl") or {}).get("url") or c.get("link")
    pub = (c.get("provider") or {}).get("displayName") or c.get("publisher") or ""
    ts = c.get("pubDate") or c.get("displayTime") or c.get("providerPublishTime")
    try:
        t = pd.to_datetime(ts, unit="s", utc=True) if isinstance(ts, (int, float)) else pd.to_datetime(ts, utc=True)
    except Exception:
        t = pd.NaT
    return {"title": title.strip(), "publisher": pub, "link": link, "time": t, "summary": c.get("summary") or ""}


@st.cache_data(ttl=900, show_spinner="Loading headlines...")
def fetch_news(tickers: tuple[str, ...], n: int = 5, demo: bool = False) -> LoadResult:
    if demo:
        return LoadResult(demo_data.news(n))
    import yfinance as yf
    items, warns = [], []
    for t in tickers:
        try:
            for raw in yf.Ticker(t).news or []:
                x = _norm_news(raw)
                if x:
                    items.append(x)
        except Exception as e:
            warns.append(_explain(e, f"{t} news"))
    if not items:
        return LoadResult([], warns or ["No headlines returned by Yahoo Finance."])
    df = pd.DataFrame(items).drop_duplicates("title")
    df = df.sort_values("time", ascending=False, na_position="last").head(n)
    return LoadResult(df.to_dict("records"), [])


_MOVER_SCREENS = ("most_actives", "day_gainers", "day_losers", "small_cap_gainers", "undervalued_growth_stocks")


def _premarket_movers(n: int) -> tuple[list[dict], list[str]]:
    """Before the open, Yahoo's movers screeners still rank yesterday's session and can't sort by pre-market move.
    So: pull a broad pool (most active, yesterday's gainers/losers, small-cap gainers, growth names), add companies
    that reported since yesterday's close, and rank them by pre-market % change. Same filters: >$2B cap, >$5 price."""
    import yfinance as yf
    pool, warns = {}, []
    for q in _MOVER_SCREENS:
        try:
            for x in yf.screen(q, count=250).get("quotes", []):
                pool.setdefault(x.get("symbol"), x)
        except Exception as e:
            warns.append(_explain(e, f"the {q} screener"))
    rows = []
    for x in pool.values():
        pct, px, cap = x.get("preMarketChangePercent"), x.get("preMarketPrice"), x.get("marketCap") or 0
        if pct is None or not px or px <= 5 or cap <= 2e9 or x.get("quoteType") != "EQUITY":
            continue
        rows.append({"symbol": x["symbol"], "name": x.get("shortName") or x.get("longName") or "", "price": px, "pct": pct,
                     "rel_volume": np.nan, "mkt_cap": cap, "long_name": x.get("longName") or x.get("shortName") or "",
                     "asof": pd.to_datetime(x.get("preMarketTime"), unit="s", utc=True), "phase": "pre"})
    extra, w = _earnings_premarket(set(pool))
    return rows + extra, warns + w


def _earnings_premarket(skip: set[str]) -> tuple[list[dict], list[str]]:
    """Companies that reported after yesterday's close or before today's open, which the screeners can miss."""
    import yfinance as yf
    now = pd.Timestamp.now(tz="America/New_York")
    try:
        cal = yf.Calendars().get_earnings_calendar(start=(now - pd.Timedelta(days=4)).strftime("%Y-%m-%d"),
                                                   end=(now + pd.Timedelta(days=1)).strftime("%Y-%m-%d"), limit=250,
                                                   filter_most_active=False)
    except Exception as e:
        return [], [_explain(e, "the earnings calendar (pre-market movers)")]
    if cal is None or not len(cal):
        return [], []
    cal = cal.reset_index()
    sym = cal["Symbol"] if "Symbol" in cal else cal.iloc[:, 0]
    when = pd.to_datetime(cal.get("Event Start Date", cal.get("Earnings Date")), errors="coerce", utc=True)
    cap = pd.to_numeric(cal.get("Marketcap", pd.Series(0, index=cal.index)), errors="coerce").fillna(0)
    since = (now.normalize() - pd.offsets.BDay(1) + pd.Timedelta(hours=16)).tz_convert("UTC")
    names = [s for s, t, c in zip(sym, when, cap) if isinstance(s, str) and s.isalpha() and s not in skip and c > 2e9
             and pd.notna(t) and since <= t <= now.tz_convert("UTC")][:40]
    if not names:
        return [], []
    try:
        day = yf.download(names, period="5d", interval="1d", prepost=False, auto_adjust=False, group_by="ticker",
                          progress=False, threads=True)
        bars = yf.download(names, period="1d", interval="5m", prepost=True, auto_adjust=False, group_by="ticker",
                           progress=False, threads=True)
    except Exception as e:
        return [], [_explain(e, "pre-market prices for earnings names")]
    out, today = [], now.tz_localize(None).normalize()
    for s in names:
        try:
            d = day[s]["Close"].dropna()
            d = d[pd.DatetimeIndex(d.index).tz_localize(None).normalize() < today]
            b = bars[s]["Close"].dropna()
            b.index = pd.DatetimeIndex(b.index).tz_convert("America/New_York")
            b = b[(b.index.normalize().tz_localize(None) == today) & (b.index.hour * 60 + b.index.minute < 570)]
            if d.empty or b.empty or b.iloc[-1] <= 5:
                continue
            out.append({"symbol": s, "name": "", "price": float(b.iloc[-1]), "pct": (b.iloc[-1] / d.iloc[-1] - 1) * 100,
                        "rel_volume": np.nan, "mkt_cap": np.nan, "long_name": "", "asof": b.index[-1], "phase": "pre"})
        except (KeyError, TypeError):
            continue
    return out, []


@st.cache_data(ttl=300, show_spinner="Scanning for movers...")
def fetch_movers(n: int = 5, demo: bool = False) -> LoadResult:
    """Biggest US movers right now (>$2B cap, >$5 price). Before the open (4:00-9:30 ET): ranked by pre-market move.
    During the session: today's move. After the close and overnight: the last session, labelled as such.
    Falls back to a watchlist if the screener is unavailable."""
    if demo:
        return LoadResult(demo_data.movers(n))
    import yfinance as yf
    rows, warns = [], []
    now = pd.Timestamp.now(tz="America/New_York")
    mins = now.hour * 60 + now.minute
    if now.weekday() < 5 and 240 <= mins < 570:                 # pre-market
        rows, warns = _premarket_movers(n)
        if rows:
            df = pd.DataFrame(rows).dropna(subset=["pct"])
            df = df.reindex(df["pct"].abs().sort_values(ascending=False).index).drop_duplicates("symbol").head(n)
            return LoadResult(df.to_dict("records"), warns)
        warns.append("No pre-market prices yet - showing the last session instead.")
    try:
        for q in ("day_gainers", "day_losers"):
            for x in yf.screen(q, count=15).get("quotes", []):
                avg = x.get("averageDailyVolume3Month") or x.get("averageDailyVolume10Day")
                rows.append({"symbol": x.get("symbol"), "name": x.get("shortName") or x.get("longName") or "",
                             "price": x.get("regularMarketPrice"), "pct": x.get("regularMarketChangePercent"),
                             "rel_volume": (x.get("regularMarketVolume") or 0) / avg if avg else np.nan,
                             "mkt_cap": x.get("marketCap"), "long_name": x.get("longName") or x.get("shortName") or "",
                             "asof": pd.to_datetime(x.get("regularMarketTime"), unit="s", utc=True), "phase": "regular"})
    except Exception as e:
        warns.append(_explain(e, "the Yahoo movers screener") + " Using the watchlist instead.")
    if not rows:
        res = fetch_daily_ohlcv(tuple(config.MOVER_WATCHLIST), period="3mo")
        for t, d in res.data.items():
            if len(d) < 21:
                continue
            rows.append({"symbol": t, "name": "", "price": d["Close"].iloc[-1],
                         "pct": (d["Close"].iloc[-1] / d["Close"].iloc[-2] - 1) * 100,
                         "rel_volume": d["Volume"].iloc[-1] / d["Volume"].iloc[-21:-1].mean(), "mkt_cap": np.nan,
                         "long_name": "", "asof": d.index[-1], "phase": "regular"})
    if not rows:
        return LoadResult([], warns + ["No mover data available."])
    df = pd.DataFrame(rows).dropna(subset=["pct"])
    if df.empty:
        return LoadResult([], warns + ["No mover data available."])
    df = df.reindex(df["pct"].abs().sort_values(ascending=False).index).drop_duplicates("symbol").head(n)
    return LoadResult(df.to_dict("records"), warns)


def _mover_evidence(symbol: str, name: str) -> tuple[str, dict, list[str]]:
    """Everything that could explain one stock's move. Each source fails on its own without losing the others."""
    import yfinance as yf
    from analytics import catalysts
    tk = yf.Ticker(symbol)
    ev, warns = {"news": [], "earnings": [], "ratings": [], "filings": [], "sector": ""}, []

    def num(v):
        return float(v) if v is not None and pd.notna(v) else None

    def info():
        i = tk.info or {}
        ev["sector"] = i.get("sector") or ""
        return i.get("longName") or ""

    def news():
        ev["news"] += [x for x in map(_norm_news, tk.news or []) if x]

    def earnings():
        df = tk.earnings_dates
        for t, r in (df.iterrows() if df is not None else ()):
            ev["earnings"].append({"time": t, "estimate": num(r.get("EPS Estimate")), "actual": num(r.get("Reported EPS"))})

    def ratings():
        df = tk.upgrades_downgrades                                  # GradeDate is UTC without a timezone label
        for t, r in (df.sort_index(ascending=False).head(15).iterrows() if df is not None else ()):
            ev["ratings"].append({"time": t, "firm": r.get("Firm"), "to": r.get("ToGrade"), "action": r.get("Action"),
                                  "target": num(r.get("currentPriceTarget")),
                                  "prior_target": num(r.get("priorPriceTarget"))})

    def filings():
        for f in (tk.sec_filings or [])[:10]:
            ev["filings"].append({"date": f.get("date"), "type": f.get("type"), "link": f.get("edgarUrl")})

    def run(what, fn):
        try:
            return fn()
        except Exception as e:
            warns.append(_explain(e, f"{symbol} {what}"))

    full = run("company profile", info) or name
    for what, fn in (("news", news), ("earnings dates", earnings), ("analyst ratings", ratings), ("SEC filings", filings)):
        run(what, fn)
    query = f'"{catalysts.clean_name(full)}" stock' if catalysts.clean_name(full) else f"{symbol} stock"
    g = _news_search(query, 25)
    ev["news"] += g.data or []
    if not g.data:
        warns += [f"{symbol} news search: {w}" for w in g.warnings]
    ev["name"] = full
    return symbol, ev, warns


@st.cache_data(ttl=900, show_spinner="Finding out why they're moving...")
def fetch_mover_evidence(movers: tuple[tuple[str, str], ...], demo: bool = False) -> LoadResult:
    """((symbol, name), ...) -> {symbol: {news, earnings, ratings, filings, sector, name}}, fetched in parallel."""
    if demo:
        return LoadResult(demo_data.mover_evidence())
    if not movers:
        return LoadResult({})
    from concurrent.futures import ThreadPoolExecutor
    out, warns = {}, []
    with ThreadPoolExecutor(max_workers=min(5, len(movers))) as pool:
        for sym, ev, w in pool.map(lambda m: _mover_evidence(*m), movers):
            out[sym] = ev
            warns += w
    return LoadResult(out, warns)


@st.cache_data(ttl=900, show_spinner="Loading mover charts...")
def fetch_mover_charts(movers: tuple[tuple[str, str], ...], demo: bool = False, prepost: bool = False) -> LoadResult:
    """((symbol, quote time), ...) -> {symbol: 5-minute closes in ET, regular hours}. The quote time is part of the
    cache key, so the charts reload whenever the movers' prices do."""
    if demo:
        return LoadResult(demo_data.mover_charts())
    if not movers:
        return LoadResult({})
    import yfinance as yf
    syms = [s for s, _ in movers]
    try:
        raw = yf.download(syms, period="5d", interval="5m", auto_adjust=False, prepost=prepost, group_by="ticker",
                          progress=False, threads=True)
    except Exception as e:
        return LoadResult({}, [_explain(e, "mover charts")])
    out, warns = {}, []
    for s in syms:
        try:
            c = (raw[s] if isinstance(raw.columns, pd.MultiIndex) else raw)["Close"].dropna()
            idx = pd.DatetimeIndex(c.index)
            c.index = (idx.tz_localize("UTC") if idx.tz is None else idx).tz_convert("America/New_York")
            if c.empty:
                raise KeyError(s)
            out[s] = c
        except (KeyError, TypeError, AttributeError):
            warns.append(f"{s}: no 5-minute prices for its chart.")
    return LoadResult(out, warns)


_US_EXCHANGES = {"NMS", "NYQ", "NGM", "NCM", "ASE", "BTS", "PCX"}


def _us_ticker(name: str) -> str | None:
    """US-listed ticker for a company name, but only if Yahoo's company name really matches."""
    import yfinance as yf
    from analytics import catalysts
    want = catalysts.clean_name(name).lower()
    if len(want) < 3:
        return None
    for q in yf.Search(name, max_results=5, news_count=0).quotes:
        got = catalysts.clean_name(q.get("longname") or q.get("shortname") or "").lower()
        if q.get("quoteType") == "EQUITY" and q.get("exchange") in _US_EXCHANGES and \
                (got == want or (" " in want and got.startswith(want + " "))):
            return q.get("symbol")
    return None


@st.cache_data(ttl=900, show_spinner="Choosing today's headlines...")
def fetch_headline_pool(demo: bool = False) -> LoadResult:
    """Candidate stories for the five headline slots -> {stories, lookup: {company name: US ticker}}."""
    if demo:
        return LoadResult({"stories": demo_data.headline_pool(), "lookup": {}})
    from concurrent.futures import ThreadPoolExecutor
    import sources
    from analytics import headlines as hl

    def cnbc():
        try:
            return [{**x, "publisher": x["publisher"] or "CNBC"}
                    for x in sources.parse_rss_items(_get(config.CNBC_RSS, timeout=(8, 20), headers=BROWSER_UA).text)], []
        except Exception as e:
            return [], [_err("CNBC", e)]

    def search(item):
        r = _news_search(item[1], 100)
        return r.data or [], [] if r.data else [f"Headline search ({item[0]}): {w}" for w in r.warnings]

    def yahoo():
        out = []
        try:
            for t in ("^GSPC", "SPY"):
                out += [x for x in map(_norm_news, yf.Ticker(t).news or []) if x]
        except Exception as e:
            return out, [_explain(e, "market headlines")]
        return out, []

    def resolve(name):
        try:
            return name, _us_ticker(name)
        except Exception:                                   # no ticker just means the story can't use this name
            return name, None

    import yfinance as yf
    with ThreadPoolExecutor(max_workers=6) as pool:
        jobs = [pool.submit(cnbc), pool.submit(yahoo)] + [pool.submit(search, i) for i in config.HEADLINE_SEARCHES.items()]
        results = [j.result() for j in jobs]
        stories = [s for found, _ in results for s in found]
        warns = [w for _, ws in results for w in ws]
        now = pd.Timestamp.now(tz="UTC")
        names = list(dict.fromkeys(n for s in stories if hl.usable(s, now) and hl._match("stock", s["title"])
                                   for n in hl.deal_names(s["title"]) if n not in hl.NAMES))[:16]
        lookup = {n: t for n, t in pool.map(resolve, names) if t}
    if not stories:
        warns.append("No headlines returned by any news source.")
    return LoadResult({"stories": stories, "lookup": lookup}, warns)


# --------------------------------------------------------------------------------------
# Terminal sources
# --------------------------------------------------------------------------------------
@st.cache_data(ttl=600, show_spinner="Loading hourly FX...")
def fetch_hourly(tickers: tuple[str, ...], period: str = "7d", demo: bool = False) -> LoadResult:
    """Hourly closes -> LoadResult(DataFrame index=UTC time, columns=tickers)."""
    if demo:
        return LoadResult(demo_data.hourly_fx(tickers))
    import yfinance as yf
    try:
        raw = yf.download(list(tickers), period=period, interval="1h", auto_adjust=True, group_by="ticker",
                          progress=False, threads=True)
    except Exception as e:
        return LoadResult(None, [_explain(e, "hourly FX")])
    if raw is None or raw.empty:
        return LoadResult(None, ["No hourly data returned."])
    out = {}
    for t in tickers:
        try:
            s = (raw[t] if isinstance(raw.columns, pd.MultiIndex) else raw)["Close"].dropna()
            if not s.empty:
                out[t] = s
        except KeyError:
            pass
    df = pd.DataFrame(out).sort_index().ffill(limit=3)
    missing = [t for t in tickers if t not in out]
    return LoadResult(df, [f"No hourly data for {', '.join(missing)}."] if missing else [])


@st.cache_data(ttl=24 * 3600, show_spinner="Loading monthly history...")
def fetch_monthly(tickers: tuple[str, ...], period: str = "25y", demo: bool = False) -> LoadResult:
    """Month-end closes -> LoadResult(DataFrame)."""
    if demo:
        return LoadResult(demo_data.monthly(tickers))
    import yfinance as yf
    try:
        raw = yf.download(list(tickers), period=period, interval="1mo", auto_adjust=True, group_by="ticker",
                          progress=False, threads=True)
    except Exception as e:
        return LoadResult(None, [_explain(e, "monthly history")])
    out = {}
    for t in tickers:
        try:
            s = (raw[t] if isinstance(raw.columns, pd.MultiIndex) else raw)["Close"].dropna()
            if len(s) > 13:
                out[t] = s
        except KeyError:
            pass
    df = pd.DataFrame(out)
    df.index = pd.to_datetime(df.index).tz_localize(None)
    missing = [t for t in tickers if t not in out]
    return LoadResult(df, [f"No monthly history for {', '.join(missing)}."] if missing else [])


COT_FALLBACK_IDS = {"legacy": ["6dca-aqww", "jun7-fc8e"], "tff": ["gpe5-46if", "yw9f-hn96"],
                    "disagg": ["72hh-3qpy", "kh3c-gbw2"]}


@st.cache_data(ttl=6 * 3600, show_spinner="Loading CFTC positioning...")
def fetch_cot(codes: tuple[str, ...], weeks: int = 160, demo: bool = False, report: str = "legacy") -> LoadResult:
    """CFTC Commitments of Traders via the public Socrata API (no key), normalized to <group>_long/_short columns.
    report: legacy (speculators/hedgers), tff (financial futures by trader type), disagg (commodities)."""
    from sources import normalize_cot
    if demo:
        return LoadResult(demo_data.cot_report(codes, report, weeks))
    import requests
    since = (pd.Timestamp.today() - pd.Timedelta(weeks=weeks)).strftime("%Y-%m-%dT00:00:00")
    code_list = ",".join(f"'{c}'" for c in codes)
    params = {"$where": f"cftc_contract_market_code in({code_list}) AND report_date_as_yyyy_mm_dd > '{since}'",
              "$order": "report_date_as_yyyy_mm_dd ASC", "$limit": 50000}
    errs = []
    for ds in COT_FALLBACK_IDS[report]:
        try:
            r = requests.get(f"https://publicreporting.cftc.gov/resource/{ds}.json", params=params, timeout=30)
            r.raise_for_status()
            raw = pd.DataFrame(r.json())
            if raw.empty:
                errs.append(f"{ds}: no rows")
                continue
            df = normalize_cot(raw, report)
            missing = [c for c in codes if c not in set(df["cftc_contract_market_code"])]
            return LoadResult(df, [f"No {report.upper()} COT data for codes: {', '.join(missing)} "
                                   "(that market may not be in this report)."] if missing else [])
        except Exception as e:
            errs.append(f"{ds}: {type(e).__name__} - {str(e)[:120]}")
    return LoadResult(None, [f"CFTC {report} report unavailable: " + " | ".join(errs)])


@st.cache_data(ttl=1800, show_spinner="Loading economic calendar...")
def fetch_econ_calendar(days: int = 7, demo: bool = False, back: int = 1) -> LoadResult:
    """Economic calendar from `back` days ago to `days` days ahead (actual / expected / last)."""
    if demo:
        return LoadResult(demo_data.econ_calendar())
    import yfinance as yf
    start = pd.Timestamp.now(tz="America/New_York").tz_localize(None).normalize() - pd.Timedelta(days=back)
    cal, frames, failed, err = yf.Calendars(), [], [], None
    for day in pd.date_range(start, periods=days + back + 1):
        try:
            frames += _econ_day(cal, day)
        except Exception as e:
            failed.append(f"{day:%b %d}")
            err = e
    if not frames:
        return LoadResult(None, [_explain(err, "the economic calendar")] if err
                          else ["Yahoo returned no economic calendar events."])
    df = pd.concat(frames, ignore_index=True)
    df = df.drop_duplicates([c for c in ("Event", "Region", "Event Time", "For") if c in df.columns])
    warns = [f"Economic calendar: Yahoo didn't return {', '.join(failed)}."] if failed else []
    return LoadResult(df.sort_values("Event Time", ascending=False).reset_index(drop=True), warns)


def _econ_day(cal, day: pd.Timestamp, page: int = 100) -> list[pd.DataFrame]:
    """One day of Yahoo's calendar. Yahoo returns 100 rows at most, newest first, so a longer range silently loses its
    earliest days. Full days are read in overlapping pages because rows with the same time can swap between pages."""
    out, offset = [], 0
    while offset < 1000:
        d = cal.get_economic_events_calendar(start=f"{day:%Y-%m-%d}", end=f"{day + pd.Timedelta(days=1):%Y-%m-%d}",
                                             limit=page, offset=offset)
        if d is None or len(d) == 0:
            break
        out.append(d.reset_index())
        if len(d) < page:
            break
        offset += page // 2
    return out


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_announced_events(demo: bool = False) -> LoadResult:
    """Auctions Treasury has announced and Fed Board speeches, to add to the schedule in config. -> list of events."""
    from analytics import econ_calendar as ec
    if demo:
        return LoadResult([])
    import json
    out, warns = [], []
    for src, url, params, parse in (
            ("Treasury auction announcements", config.TREASURYDIRECT_ANNOUNCED, {"format": "json"},
             lambda r: ec.parse_auctions(r.json())),
            ("Fed speech calendar", config.FED_CALENDAR, None,
             lambda r: ec.parse_fed(json.loads(r.content.decode("utf-8-sig"))["events"]))):
        try:
            out += parse(_get_retry(url, params, timeout=(5, 15), tries=2))
        except Exception as e:
            warns.append(_err(src, e))
    return LoadResult(out, warns)


@st.cache_data(ttl=600, show_spinner="Loading news feed...")
def fetch_feed(tickers: tuple[str, ...], n: int = 60, demo: bool = False) -> LoadResult:
    """Headlines across many tickers, de-duplicated, newest first, each tagged with the tickers it came from."""
    if demo:
        return LoadResult(demo_data.feed(n))
    import yfinance as yf
    items: dict[str, dict] = {}
    warns = []
    for t in tickers:
        try:
            for raw in yf.Ticker(t).news or []:
                x = _norm_news(raw)
                if not x:
                    continue
                key = x["title"].lower()
                items.setdefault(key, {**x, "tickers": []})["tickers"].append(t)
        except Exception as e:
            warns.append(_explain(e, f"{t} news"))
    if not items:
        return LoadResult([], warns or ["No headlines returned by Yahoo Finance."])
    df = pd.DataFrame(items.values()).sort_values("time", ascending=False, na_position="last").head(n)
    return LoadResult(df.to_dict("records"), warns[:3])


# ======================================================================================
# v4 sources. Parsing lives in sources.py (unit-tested); these functions only do HTTP + caching.
# ======================================================================================
UA = {"User-Agent": "Mozilla/5.0 (Macintosh) MacroTerminal/1.0"}


def _get(url: str, params: dict | None = None, timeout=(5, 25), headers: dict | None = None):
    import requests
    r = requests.get(url, params=params, timeout=timeout, headers=headers or UA)
    r.raise_for_status()
    return r


def _err(src: str, e: Exception) -> str:
    return f"{src}: {type(e).__name__} - {str(e)[:140]}"


@st.cache_data(ttl=600, show_spinner="Loading prediction markets...")
def fetch_kalshi(series: tuple[str, ...], demo: bool = False) -> LoadResult:
    """Open Kalshi markets for each series -> one DataFrame (see sources.parse_kalshi_markets)."""
    import sources
    if demo:
        return LoadResult(demo_data.kalshi())
    frames, warns = [], []
    hosts = [config.KALSHI_URL, "https://api.elections.kalshi.com/trade-api/v2"]
    for sr in series:
        for h in hosts:
            try:
                r = _get(f"{h}/markets", {"series_ticker": sr, "status": "open", "limit": 200})
                df = sources.parse_kalshi_markets(r.json(), sr)
                if not df.empty:
                    frames.append(df)
                break
            except Exception as e:
                if h == hosts[-1]:
                    warns.append(_err(f"Kalshi {sr}", e))
    if not frames:
        return LoadResult(None, warns or ["Kalshi returned no open markets for these series."])
    return LoadResult(pd.concat(frames, ignore_index=True), warns)


@st.cache_data(ttl=12 * 3600, show_spinner="Loading DBnomics series...")
def fetch_dbnomics(ids: tuple[str, ...], demo: bool = False) -> LoadResult:
    """DBnomics series ('Provider/Dataset/Series') -> {id: Series}. No key needed."""
    import sources
    if demo:
        return LoadResult({i: demo_data.dbnomics(i) for i in ids})
    from concurrent.futures import ThreadPoolExecutor

    def one(i):
        try:
            s = sources.parse_dbnomics(_get(config.DBNOMICS_URL.format(i)).json())
            return i, s, None if s is not None else f"DBnomics {i}: no observations"
        except Exception as e:
            return i, None, _err(f"DBnomics {i}", e)
    out, warns = {}, []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for i, s, w in pool.map(one, ids):
            if s is not None:
                out[i] = s
            if w:
                warns.append(w)
    return LoadResult(out, warns)


@st.cache_data(ttl=3 * 3600, show_spinner="Loading official yield curves...")
def fetch_global_curves(demo: bool = False) -> LoadResult:
    """Daily official curves -> {'US Treasury': df, 'Euro area AAA (ECB)': df, 'Canada (BoC)': df, 'Japan (MOF)': df}.
    Each df: date index, tenor columns (e.g. '2Y', '10Y'), values in %."""
    import sources
    if demo:
        return LoadResult({"US Treasury": demo_data.treasury_curve(), "Euro area AAA (ECB)": demo_data.ecb_curve(),
                           "Canada (BoC)": demo_data.boc_curve(), "Japan (MOF)": demo_data.jgb_curve()})
    out, warns = {}, []
    y = pd.Timestamp.today().year
    try:
        frames = [sources.parse_treasury_csv(_get(config.TREASURY_CSV.format(y=yy)).text) for yy in (y - 1, y)]
        out["US Treasury"] = pd.concat(frames).sort_index().loc[lambda d: ~d.index.duplicated()]
    except Exception as e:
        warns.append(_err("US Treasury curve", e))
    try:
        start = (pd.Timestamp.today() - pd.Timedelta(days=550)).strftime("%Y-%m-%d")
        url = config.ECB_YC.format(curve="G_N_A", tenors="SR_1Y+SR_2Y+SR_5Y+SR_10Y+SR_30Y", start=start)
        out["Euro area AAA (ECB)"] = sources.parse_ecb_csv(_get(url, headers={**UA, "Accept": "text/csv"}).text)
    except Exception as e:
        warns.append(_err("ECB yield curve", e))
    try:
        codes = ",".join(config.BOC_SERIES.values())
        out["Canada (BoC)"] = sources.parse_valet(_get(config.BOC_VALET.format(series=codes, n=400)).json(),
                                                  config.BOC_SERIES)
    except Exception as e:
        warns.append(_err("Bank of Canada curve", e))
    for url in config.MOF_JGB:
        try:
            r = _get(url)
            df = sources.parse_mof_csv(r.content.decode("utf-8", errors="replace"))
            if "Japan (MOF)" in out:
                df = pd.concat([out["Japan (MOF)"], df]).sort_index()
                df = df[~df.index.duplicated(keep="last")]
            out["Japan (MOF)"] = df.iloc[-600:]
            if len(df) > 250:
                break
        except Exception as e:
            warns.append(_err("Japan MOF JGB curve", e))
    import lkg
    for name in ("US Treasury", "Euro area AAA (ECB)", "Canada (BoC)", "Japan (MOF)"):
        d, w = lkg.guard(f"curve_{name}", {name: out[name]} if name in out else None, [], sources.validate_curves)
        if d is not None:
            out[name] = d[name]
        warns += [f"{name}: {x}" if x.startswith(lkg.STALE_PREFIX) else x for x in w]
    return LoadResult(out, warns)


@st.cache_data(ttl=6 * 3600, show_spinner="Loading Cleveland Fed nowcast...")
def fetch_cleveland_nowcast(demo: bool = False) -> LoadResult:
    import io
    import sources
    if demo:
        return LoadResult(demo_data.cleveland())
    import lkg
    try:
        tables = pd.read_html(io.StringIO(_get(config.CLEVELAND_NOWCAST).text))
        out, warns = sources.parse_cleveland_tables(tables), []
    except Exception as e:
        out, warns = None, [_err("Cleveland Fed inflation nowcast", e)]
    return LoadResult(*lkg.guard("cleveland_nowcast", out, warns, sources.validate_cleveland))


@st.cache_data(ttl=1800, show_spinner="Loading VIX futures curve...")
def fetch_vx_curve(demo: bool = False) -> LoadResult:
    import sources
    if demo:
        return LoadResult(demo_data.vx_curve(float(demo_data.briefing_daily("^VIX", 70)["Close"].iloc[-1]) * 0.97))
    import lkg
    live = lambda d: d[d["expiry"] >= pd.Timestamp.today().normalize()].reset_index(drop=True)
    errs, got = [], None
    for url in config.CBOE_SETTLEMENT_URLS:
        try:
            df = sources.parse_cboe_vx(_get(url).text)
            if not df.empty:
                got = df
                break
            errs.append(f"{url}: no VX rows found")
        except Exception as e:
            errs.append(_err("Cboe settlements", e))
    data, warns = lkg.guard("vx_curve", got, errs if got is None else [], sources.validate_vx, post=live)
    return LoadResult(live(data) if data is not None else None, warns)


@st.cache_data(ttl=900, show_spinner="Loading global news (GDELT)...")
def fetch_gdelt(query: str, n: int = 75, timespan: str = "1d", demo: bool = False,
                fallback_q: str = "", country: str = "") -> LoadResult:
    """GDELT world news. GDELT is a free research service that is often slow and allows ~1 request / 5s, so:
    longer timeouts, one retry after 5s, then fall back to Google News RSS (fallback_q) so the panel isn't empty."""
    import time
    import sources
    if demo:
        return LoadResult(demo_data.gdelt(n))
    params = {"query": query, "mode": "ArtList", "format": "json", "maxrecords": n, "timespan": timespan,
              "sort": "DateDesc"}
    err = ""
    for attempt in range(2):
        try:
            r = _get(config.GDELT_URL, params, timeout=(12, 25))
            try:
                items = sources.parse_gdelt(r.json())
                if items:
                    return LoadResult(items, [])
                err = "GDELT: no articles for this query"
                break
            except ValueError:                                        # plain-text error (often the rate limit)
                err = f"GDELT: {r.text[:120]}"
                if attempt == 0 and "limit" in r.text.lower():
                    time.sleep(5)                                     # it asked us to slow down: wait, retry once
                    continue
                break
        except Exception as e:                                        # timeout / connection: don't wait again,
            err = _err("GDELT", e)                                    # go straight to the Google News fallback
            break
    if fallback_q:
        g = fetch_google_news(fallback_q, n, country)
        if g.data:
            src = "Bing News" if "via Bing News" in g.warnings else "Google News"
            return LoadResult(g.data, [f"{err} - showing {src} instead."])
        return LoadResult([], [err] + g.warnings)
    return LoadResult([], [err])


BROWSER_UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
                            "Chrome/131.0 Safari/537.36", "Accept": "application/rss+xml,application/xml;q=0.9,*/*;q=0.8",
              "Accept-Language": "en-US,en;q=0.9"}


@st.cache_data(ttl=900, show_spinner=False)
def fetch_google_news(query: str, n: int = 40, country: str = "") -> LoadResult:
    """News search fallback chain (free, no keys): Google News RSS, then Bing News RSS."""
    return _news_search(query, n, country)


def _news_search(query: str, n: int = 40, country: str = "") -> LoadResult:
    """Uncached body of fetch_google_news, safe to call from worker threads."""
    import sources
    warns = []
    feeds = [("Google News", "https://news.google.com/rss/search",
              {"q": f"{query} when:2d", "hl": "en-US", "gl": "US", "ceid": "US:en"}),
             ("Bing News", "https://www.bing.com/news/search", {"q": query, "format": "rss", "qft": "interval=\"7\""})]
    for name, url, params in feeds:
        try:
            r = _get(url, params, timeout=(8, 20), headers=BROWSER_UA)
            items = sources.parse_rss_items(r.text, country)
            if items:
                return LoadResult(items[:n], [f"via {name}"] if name != "Google News" else [])
            snippet = re.sub(r"\s+", " ", r.text[:90])
            warns.append(f"{name}: HTTP {r.status_code}, no articles parsed (got: {snippet})")
        except Exception as e:
            warns.append(_err(name, e))
    return LoadResult([], warns)


def _sec_headers() -> dict:
    import os
    email = config.secret("SEC_CONTACT_EMAIL")
    return {"User-Agent": f"MacroTerminal research {email or 'macro-terminal@example.com'}", "Accept-Encoding": "gzip, deflate"}


@st.cache_data(ttl=24 * 3600, show_spinner="Loading SEC filings data...")
def fetch_sec_facts(ticker: str, demo: bool = False) -> LoadResult:
    """Annual 10-K fundamentals from SEC EDGAR XBRL company facts (free, no key; SEC asks for a contact UA)."""
    import sources
    if demo:
        return LoadResult(demo_data.sec_facts(ticker))
    warns = [] if config.secret("SEC_CONTACT_EMAIL") else \
        ["Tip: set SEC_CONTACT_EMAIL in config.py - the SEC asks automated users to identify themselves."]
    try:
        tick = _get(config.SEC_TICKERS_URL, headers=_sec_headers()).json()
        cik = next((int(v["cik_str"]) for v in tick.values() if v.get("ticker", "").upper() == ticker.upper()), None)
        if cik is None:
            return LoadResult(None, warns + [f"SEC: no CIK for {ticker} (not a US filer, or an ETF/future)."])
        df = sources.parse_sec_facts(_get(config.SEC_FACTS_URL.format(cik=cik), headers=_sec_headers()).json())
        return LoadResult(df if not df.empty else None, warns + ([] if not df.empty else [f"SEC: no 10-K facts for {ticker}."]))
    except Exception as e:
        return LoadResult(None, warns + [_err(f"SEC EDGAR {ticker}", e)])


@st.cache_data(ttl=3600, show_spinner="Loading earnings calendar...")
def fetch_earnings_calendar(days: int = 14, demo: bool = False) -> LoadResult:
    if demo:
        return LoadResult(demo_data.earnings_calendar())
    import yfinance as yf
    start = pd.Timestamp.today().normalize() - pd.Timedelta(days=3)
    try:
        df = yf.Calendars().get_earnings_calendar(start=start.strftime("%Y-%m-%d"),
                                                  end=(start + pd.Timedelta(days=days)).strftime("%Y-%m-%d"),
                                                  limit=100, filter_most_active=True)
    except Exception as e:
        return LoadResult(None, [_explain(e, "the earnings calendar")])
    if df is None or len(df) == 0:
        return LoadResult(None, ["Yahoo returned no earnings events."])
    df = df.reset_index()
    if "Symbol" not in df.columns:
        df = df.rename(columns={df.columns[0]: "Symbol"})
    return LoadResult(df, [])


def fetch_stooq(ticker: str) -> pd.DataFrame | None:
    """Backup daily prices for US stocks/ETFs from Stooq (needs the free STOOQ_APIKEY since 2026)."""
    import io
    import os
    key = config.secret("STOOQ_APIKEY")
    if not key or any(ch in ticker for ch in "^=-"):
        return None
    try:
        r = _get("https://stooq.com/q/d/l/", {"s": f"{ticker.lower()}.us", "i": "d", "apikey": key})
        df = pd.read_csv(io.StringIO(r.text), parse_dates=["Date"]).set_index("Date")
        return df[["Open", "High", "Low", "Close", "Volume"]].iloc[-800:] if "Close" in df else None
    except Exception:
        return None


# ======================================================================================
# For You content discovery (no keys needed; optional YOUTUBE_API_KEY adds YouTube keyword search)
# ======================================================================================
ITUNES = "https://itunes.apple.com"


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def fetch_podcast_search(term: str, arena: str, limit: int = 15, demo: bool = False) -> LoadResult:
    """Podcast EPISODES matching a keyword, across every show in Apple Podcasts."""
    import sources
    if demo:
        return LoadResult([i for i in demo_data.content_items() if i["arena"] == arena and i["format"] == "Podcast"])
    try:
        r = _get(f"{ITUNES}/search", {"term": term, "media": "podcast", "entity": "podcastEpisode",
                                      "limit": limit, "country": "US"})
        return LoadResult(sources.parse_itunes_episodes(r.json(), arena, term))
    except Exception as e:
        return LoadResult([], [_err(f"Podcast search '{term}'", e)])


@st.cache_data(ttl=30 * 24 * 3600, show_spinner=False)
def find_podcast_id(name: str) -> int | None:
    import sources
    try:
        shows = sources.parse_itunes_shows(_get(f"{ITUNES}/search", {"term": name, "media": "podcast",
                                                                      "entity": "podcast", "limit": 3}).json())
        return shows[0][0] if shows else None
    except Exception:
        return None


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def fetch_podcast_show(collection_id: int, arena: str, limit: int = 10, demo: bool = False) -> LoadResult:
    """Latest episodes of one show (used for starter shows and shows you've liked)."""
    import sources
    if demo:
        return LoadResult([])
    try:
        r = _get(f"{ITUNES}/lookup", {"id": collection_id, "media": "podcast", "entity": "podcastEpisode",
                                      "limit": limit, "country": "US"})
        return LoadResult(sources.parse_itunes_episodes(r.json(), arena))
    except Exception as e:
        return LoadResult([], [_err(f"Podcast {collection_id}", e)])


@st.cache_data(ttl=30 * 24 * 3600, show_spinner=False)
def resolve_youtube_channel(handle: str) -> str | None:
    """'@Fedguy12' or 'c/PatrickBoyleOnFinance' or a UC... id -> channel id (cached for a month)."""
    import sources
    if handle.startswith("UC") and len(handle) == 24:
        return handle
    try:
        r = _get(f"https://www.youtube.com/{handle.lstrip('/')}", headers={**UA, "Accept-Language": "en-US,en;q=0.9"})
        return sources.youtube_channel_id(r.text)
    except Exception:
        return None


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def fetch_youtube_channel(handle: str, arena: str, demo: bool = False) -> LoadResult:
    import sources
    if demo:
        return LoadResult([i for i in demo_data.content_items() if i["arena"] == arena and i["format"] == "Video"])
    cid = resolve_youtube_channel(handle)
    if not cid:
        return LoadResult([], [f"YouTube: couldn't find channel {handle}"])
    try:
        r = _get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
        items = [i for i in sources.parse_youtube_rss(r.text, arena) if i["format"] != "Short"]
        return LoadResult(items)
    except Exception as e:
        return LoadResult([], [_err(f"YouTube {handle}", e)])


def youtube_key() -> str:
    import os
    return config.secret("YOUTUBE_API_KEY")


@st.cache_data(ttl=12 * 3600, show_spinner=False)
def fetch_youtube_search(query: str, arena: str, n: int = 10) -> LoadResult:
    """Keyword search across all of YouTube (needs a free API key; each search costs 100 of 10,000 daily units)."""
    import sources
    key = youtube_key()
    if not key:
        return LoadResult([])
    try:
        r = _get("https://www.googleapis.com/youtube/v3/search",
                 {"part": "snippet", "q": query, "type": "video", "maxResults": n, "order": "relevance",
                  "videoDuration": "medium", "relevanceLanguage": "en", "safeSearch": "moderate",
                  "publishedAfter": (pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=120)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                  "key": key})
        return LoadResult(sources.parse_youtube_search(r.json(), arena, query))
    except Exception as e:
        return LoadResult([], [_err(f"YouTube search '{query}'", e)])


fetch_daily_ohlcv.clear = _fetch_daily_cached.clear          # keep `.clear()` working on the public function

# ======================================================================================
# Live mode: latest 1-minute quotes overlaid on today's daily bar
# ======================================================================================
def live_on() -> bool:
    try:
        return bool(st.session_state.get("live", False))
    except Exception:                                      # outside a Streamlit session (scripts/tests)
        return False


def live_seconds() -> int:
    try:
        return int(st.session_state.get("live_secs", config.LIVE_DEFAULT_SECONDS))
    except Exception:
        return config.LIVE_DEFAULT_SECONDS


def live_quotes(tickers: tuple[str, ...], demo: bool) -> dict:
    """One shared request per refresh for every ticker seen this session (so all pages stay in sync).
    Goes through the provider chain (Alpaca -> Finnhub -> yfinance -> Frankfurter) and records which feed served
    each ticker in st.session_state['live_sources'] for the header badge."""
    import time
    uni = st.session_state.setdefault("live_universe", set())
    uni.update(tickers)
    universe = tuple(sorted(uni))[: config.LIVE_MAX_TICKERS]
    bucket = int(time.time() // max(live_seconds(), 5))
    res = _live_quotes_cached(universe, demo, bucket, tuple(sorted(provider_status().items())))
    st.session_state["live_last"] = pd.Timestamp.now(tz="America/New_York")
    st.session_state.setdefault("live_sources", {}).update(res["src"])
    st.session_state["live_warnings"] = res["warns"]
    return res["q"]


_DEAD: dict[str, float] = {}        # ticker -> time before which we don't ask Yahoo again (e.g. 2YY=F off-hours)


def _yahoo_live(universe: tuple[str, ...]) -> dict:
    """{ticker: (price, timestamp, None)} from yfinance 1-minute bars (delayed / near-real-time).
    Tickers that came back empty are paused for DEAD_TICKER_PAUSE_SECONDS, so the log isn't flooded every tick and
    the page falls back (e.g. 2YY=F -> FRED DGS2) without a wasted request."""
    import time
    import yfinance as yf
    now = time.time()
    asked = tuple(t for t in universe if _DEAD.get(t, 0) <= now)
    if not asked:
        return {}
    universe = asked
    try:
        raw = yf.download(list(universe), period="1d", interval="1m", group_by="ticker", progress=False,
                          threads=True, prepost=True, auto_adjust=True)
        if raw is None or raw.empty:
            raw = yf.download(list(universe), period="5d", interval="5m", group_by="ticker", progress=False,
                              threads=True, prepost=True, auto_adjust=True)
    except Exception:
        return {}
    out = {}
    for t in universe:
        try:
            c = (raw[t] if isinstance(raw.columns, pd.MultiIndex) else raw)["Close"].dropna()
            if len(c):
                ts = pd.Timestamp(c.index[-1])
                ts = ts.tz_convert("America/New_York").tz_localize(None) if ts.tzinfo else ts
                out[t] = (float(c.iloc[-1]), ts, None)
        except Exception:
            continue
    for t in universe:
        if t not in out:
            _DEAD[t] = now + config.DEAD_TICKER_PAUSE_SECONDS
    return out


@st.cache_data(ttl=120, max_entries=6, show_spinner=False)
def _live_quotes_cached(universe: tuple[str, ...], demo: bool, bucket: int, providers: tuple = ()) -> dict:
    """{"q": {ticker: (price, timestamp, step)}, "src": {ticker: feed}, "warns": [...]}. `bucket` changes every
    refresh period -> fresh fetch. Live quotes deliberately have no last-known-good cache: a stale quote shown as
    live would mislead; if every provider fails, pages keep showing the daily data."""
    if demo:                                               # simulated ticks: a small move vs each series' own close
        now = pd.Timestamp.now(tz="America/New_York").tz_localize(None)
        q = {t: (None, now, float(np.random.default_rng(abs(hash((t, bucket))) % 2**32).normal(0, 0.0012)))
             for t in universe}
        return {"q": q, "src": {t: "Demo (simulated)" for t in universe}, "warns": []}
    q, src, warns = quote_chain(universe, _yahoo_live)
    return {"q": q, "src": src, "warns": warns}


DAILY_FIX = "daily fix"             # marks a once-a-day reference rate, which must never replace a market price


def overlay_quote(df: pd.DataFrame, q: tuple | None, ticker: str = "") -> pd.DataFrame:
    """Put a live quote into today's daily bar (or start today's bar if the daily data hasn't got one yet).
    "Today" is the exchange's own trading day, so a Tokyo quote doesn't land on New York's date."""
    from analytics import sessions
    if q is None or df is None or df.empty:
        return df
    px, ts, step = q
    last_day = pd.Timestamp(df.index[-1]).normalize()
    if px is None:                                         # demo tick
        px, ts = float(df["Close"].iloc[-1]) * (1 + step), df.index[-1]
    if not np.isfinite(px) or px <= 0:
        return df
    day = pd.Timestamp(ts).normalize() if q[0] is None else sessions.trade_day(ticker, ts)
    if day < last_day or (day == last_day and step == DAILY_FIX):
        return df                                         # stale quote: keep the daily data
    out = df.copy()
    if day == last_day:
        i = out.index[-1]
        out.loc[i, "Close"] = px
        out.loc[i, "High"] = max(out.loc[i, "High"], px) if pd.notna(out.loc[i, "High"]) else px
        out.loc[i, "Low"] = min(out.loc[i, "Low"], px) if pd.notna(out.loc[i, "Low"]) else px
    else:
        out.loc[day] = {"Open": px, "High": px, "Low": px, "Close": px, "Volume": 0}
    return out


# ======================================================================================
# v7 sources: retrying GET, real-time quote providers, NY Fed, Treasury Fiscal Data, BIS REER, EIA
# ======================================================================================
def _get_retry(url: str, params: dict | None = None, timeout=(6, 20), headers: dict | None = None, tries: int = 3,
               backoff: float = 1.0):
    """GET with retries on timeouts, connection errors, HTTP 429 and 5xx (exponential backoff). 4xx fail fast."""
    import time
    import requests
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, params=params, timeout=timeout, headers=headers or UA)
            if r.status_code == 429 or r.status_code >= 500:
                last = requests.HTTPError(f"HTTP {r.status_code}", response=r)
            else:
                r.raise_for_status()
                return r
        except (requests.Timeout, requests.ConnectionError) as e:
            last = e
        if i < tries - 1:
            time.sleep(backoff * (2 ** i))
    raise last


def _guarded(name: str, data, warns: list[str], validate, post=None) -> LoadResult:
    import lkg
    return LoadResult(*lkg.guard(name, data, warns, validate, post))


# --------------------------------------------------------------------------- quote providers
def provider_status() -> dict[str, bool]:
    """Which optional real-time providers are configured (keys via st.secrets / env / config)."""
    return {"Alpaca": bool(config.secret("ALPACA_API_KEY") and config.secret("ALPACA_SECRET_KEY")),
            "Finnhub": bool(config.secret("FINNHUB_API_KEY")), "EIA": bool(config.secret("EIA_API_KEY")),
            "Alpha Vantage": bool(config.secret("ALPHAVANTAGE_API_KEY"))}


def fetch_alpaca_snapshots(symbols: tuple[str, ...]) -> tuple[dict, list[str]]:
    """Real-time snapshots for US equities/ETFs (one request). -> ({sym: (px, ts, prev_close)}, warnings)."""
    import sources
    if not provider_status()["Alpaca"] or not symbols:
        return {}, []
    hdr = {"APCA-API-KEY-ID": config.secret("ALPACA_API_KEY"), "APCA-API-SECRET-KEY": config.secret("ALPACA_SECRET_KEY")}
    try:
        r = _get_retry(f"{config.ALPACA_DATA_URL}/stocks/snapshots",
                       {"symbols": ",".join(sources.alpaca_symbol(s) for s in symbols), "feed": config.ALPACA_FEED},
                       timeout=(4, 10), headers=hdr, tries=2, backoff=0.5)
        return sources.parse_alpaca_snapshots(r.json()), []
    except Exception as e:
        return {}, [_err("Alpaca snapshots", e)]


@st.cache_data(ttl=60, show_spinner=False)
def fetch_alpaca_bars(symbols: tuple[str, ...], minutes: int = 390, demo: bool = False) -> LoadResult:
    """1-minute bars for today's session from Alpaca (IEX feed on the free plan = IEX-venue volume only)."""
    import sources
    if demo:
        return LoadResult({s: demo_data.intraday_bars(s) for s in symbols} if hasattr(demo_data, "intraday_bars")
                          else {}, [])
    if not provider_status()["Alpaca"]:
        return LoadResult(None, ["SKIPPED: Alpaca keys not set (ALPACA_API_KEY / ALPACA_SECRET_KEY)."])
    hdr = {"APCA-API-KEY-ID": config.secret("ALPACA_API_KEY"), "APCA-API-SECRET-KEY": config.secret("ALPACA_SECRET_KEY")}
    start = (pd.Timestamp.now(tz="UTC") - pd.Timedelta(minutes=minutes + 60 * 18)).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        r = _get_retry(f"{config.ALPACA_DATA_URL}/stocks/bars",
                       {"symbols": ",".join(sources.alpaca_symbol(s) for s in symbols), "timeframe": "1Min",
                        "start": start, "limit": 10000, "feed": config.ALPACA_FEED}, headers=hdr)
        return LoadResult(sources.parse_alpaca_bars(r.json()), [])
    except Exception as e:
        return LoadResult(None, [_err("Alpaca 1-min bars", e)])


def fetch_finnhub_quotes(symbols: tuple[str, ...]) -> tuple[dict, list[str]]:
    """Real-time US equity/ETF quotes from Finnhub /quote (one call per symbol, capped per refresh)."""
    import sources
    from concurrent.futures import ThreadPoolExecutor
    key = config.secret("FINNHUB_API_KEY")
    if not key or not symbols:
        return {}, []
    syms = list(symbols)[: config.FINNHUB_MAX_PER_REFRESH]

    def one(s):
        try:
            return s, sources.parse_finnhub_quote(_get_retry(config.FINNHUB_URL, {"symbol": s, "token": key},
                                                              timeout=(4, 8), tries=2, backoff=0.5).json()), None
        except Exception as e:
            return s, None, _err(f"Finnhub {s}", e)
    out, warns = {}, []
    with ThreadPoolExecutor(4) as pool:
        for s, q, err in pool.map(one, syms):
            if q:
                out[s] = q
            elif err:
                warns.append(err)
    return out, warns[:3]


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_frankfurter(demo: bool = False) -> LoadResult:
    """ECB reference FX rates (USD base) - a DAILY fix (~16:00 CET), used only as the last FX fallback."""
    import sources
    if demo:
        return LoadResult(({"USD": 1.0, "EUR": 0.909, "JPY": 150.0, "GBP": 0.769, "CHF": 0.88, "CAD": 1.39,
                            "AUD": 1.53, "NZD": 1.69}, pd.Timestamp.today().normalize()), [])
    try:
        rates, d = sources.parse_frankfurter(_get_retry(config.FRANKFURTER_URL, {"base": "USD"}, tries=2).json())
        return (LoadResult((rates, d), []) if rates else LoadResult(None, ["Frankfurter: no rates in response"]))
    except Exception as e:
        return LoadResult(None, [_err("Frankfurter FX", e)])


def quote_chain(universe: tuple[str, ...], yahoo_fetch) -> tuple[dict, dict, list[str]]:
    """Priority chain. Returns ({ticker: (px, ts, step)}, {ticker: source}, warnings).
    1 Alpaca snapshots  2 Finnhub /quote  (US equities/ETFs, real-time)  3 yfinance 1-min (delayed)
    4 Frankfurter (FX only, ECB daily fix)."""
    import sources
    quotes, src, warns = {}, {}, []
    eq = tuple(t for t in universe if sources.is_us_equity(t))
    if eq and provider_status()["Alpaca"]:
        got, w = fetch_alpaca_snapshots(eq)
        warns += w
        for t, (px, ts, _pc) in got.items():
            quotes[t], src[t] = (px, ts, None), f"Alpaca ({config.ALPACA_FEED.upper()}, real-time)"
    rest = tuple(t for t in eq if t not in quotes)
    if rest and provider_status()["Finnhub"]:
        got, w = fetch_finnhub_quotes(rest)
        warns += w
        for t, (px, ts, _pc) in got.items():
            quotes[t], src[t] = (px, ts, None), "Finnhub (real-time)"
    rest = tuple(t for t in universe if t not in quotes)
    if rest:
        for t, q in (yahoo_fetch(rest) or {}).items():
            quotes[t], src[t] = q, "yfinance (delayed)"
    fx_missing = [t for t in universe if t.endswith("=X") and t not in quotes]
    if fx_missing:
        fr = fetch_frankfurter()
        if fr.data:
            rates, d = fr.data
            for t in fx_missing:
                px = sources.fx_from_rates(t, rates)
                if px:
                    quotes[t], src[t] = (px, pd.Timestamp(d) + pd.Timedelta(hours=10), DAILY_FIX), "Frankfurter (ECB daily fix)"
        warns += fr.warnings
    return quotes, src, warns


def feed_badge(sources_by_ticker: dict[str, str], demo: bool = False) -> tuple[str, str]:
    """(label, level) for the header: 'live' when any real-time provider supplied quotes, else 'delayed'."""
    if demo:
        return "Demo feed (simulated ticks)", "demo"
    if not sources_by_ticker:
        return "No live quotes yet", "delayed"
    rt = sorted({s.split(" (")[0] for s in sources_by_ticker.values() if "real-time" in s})
    n_rt = sum("real-time" in s for s in sources_by_ticker.values())
    n_del = len(sources_by_ticker) - n_rt
    if rt:
        return (f"Live feed ({'/'.join(rt)}) · {n_rt} real-time" + (f", {n_del} delayed" if n_del else ""), "live")
    return "Delayed feed (yfinance)", "delayed"


# --------------------------------------------------------------------------- NY Fed
@st.cache_data(ttl=3600, show_spinner="Loading NY Fed reference rates...")
def fetch_nyfed_rates(n: int = 260, demo: bool = False) -> LoadResult:
    """SOFR, TGCR, BGCR, EFFR, OBFR: latest (with volumes / percentiles) + daily history. -> {latest, history}."""
    import sources
    from concurrent.futures import ThreadPoolExecutor
    if demo:
        return LoadResult(demo_data.nyfed_rates(n))
    warns, latest = [], pd.DataFrame()
    try:
        latest = sources.parse_nyfed_rates(_get_retry(config.NYFED_LATEST).json())
    except Exception as e:
        warns.append(_err("NY Fed latest rates", e))

    def hist(item):
        rate, group = item
        try:
            return sources.parse_nyfed_rates(_get_retry(config.NYFED_HISTORY.format(group=group, rate=rate.lower(),
                                                                                       n=n)).json()), None
        except Exception as e:
            return None, _err(f"NY Fed {rate} history", e)
    with ThreadPoolExecutor(5) as pool:
        res = list(pool.map(hist, config.NYFED_RATES.items()))
    warns += [w for _, w in res if w]
    h = sources.nyfed_history_frame([f for f, _ in res])
    data = {"latest": latest, "history": h} if len(h) else None
    return _guarded("nyfed_rates", data, warns, sources.validate_nyfed)


@st.cache_data(ttl=6 * 3600, show_spinner="Loading Fed SOMA holdings...")
def fetch_soma(demo: bool = False) -> LoadResult:
    import sources
    if demo:
        return LoadResult(demo_data.soma_summary())
    try:
        df, w = sources.parse_soma_summary(_get_retry(config.NYFED_SOMA, timeout=(6, 40)).json()), []
    except Exception as e:
        df, w = None, [_err("NY Fed SOMA summary", e)]
    return _guarded("soma_summary", df, w, sources.validate_soma)


# --------------------------------------------------------------------------- Treasury Fiscal Data
@st.cache_data(ttl=3 * 3600, show_spinner="Loading Treasury cash balance (TGA)...")
def fetch_tga(days: int = 400, demo: bool = False) -> LoadResult:
    import sources
    if demo:
        return LoadResult(demo_data.tga())
    start = (pd.Timestamp.today() - pd.Timedelta(days=days)).strftime("%Y-%m-%d")
    try:
        r = _get_retry(config.FISCAL_TGA, {"filter": f"record_date:gte:{start}", "sort": "-record_date",
                                           "page[size]": 5000}, timeout=(6, 40))
        s, w = sources.parse_tga(r.json()), []
    except Exception as e:
        s, w = None, [_err("Treasury TGA (Daily Treasury Statement)", e)]
    return _guarded("tga", s, w, sources.validate_tga)


@st.cache_data(ttl=3 * 3600, show_spinner="Loading Treasury auction results...")
def fetch_auctions(days: int = 400, demo: bool = False) -> LoadResult:
    """Coupon auction results: TreasuryDirect (same-day) merged with Fiscal Data (backup, can lag by weeks)."""
    import sources
    if demo:
        return LoadResult(demo_data.auctions())
    frames, warns = [], []
    for typ in ("Note", "Bond"):
        try:
            r = _get_retry(config.TREASURYDIRECT_AUCTIONED, {"format": "json", "type": typ, "pagesize": 250},
                           timeout=(6, 30))
            frames.append(sources.parse_treasurydirect(r.json(), config.AUCTION_TERMS).assign(source="TreasuryDirect"))
        except Exception as e:
            warns.append(_err(f"TreasuryDirect {typ} auctions", e))
    start = (pd.Timestamp.today() - pd.Timedelta(days=days)).strftime("%Y-%m-%d")
    try:
        r = _get_retry(config.FISCAL_AUCTIONS, {"filter": f"record_date:gte:{start},security_type:in:(Note,Bond)",
                                                "sort": "-record_date", "page[size]": 1000}, timeout=(6, 40))
        frames.append(sources.parse_auctions(r.json(), config.AUCTION_TERMS).assign(source="Fiscal Data"))
    except Exception as e:
        warns.append(_err("Fiscal Data auctions", e))
    good = [f for f in frames if f is not None and len(f)]
    df = None
    if good:
        df = (pd.concat(good, ignore_index=True).dropna(subset=["auction_date"])                      # TreasuryDirect rows come first -> kept
              .drop_duplicates(subset=["term", "auction_date"], keep="first")
              .sort_values("auction_date", ascending=False).reset_index(drop=True))
        newest = df.groupby("term")["auction_date"].max()
        stale = [t for t, d in newest.items() if (pd.Timestamp.today() - d).days > 45]
        if stale:
            warns.append(f"Auction data looks stale for {', '.join(stale)} (newest result over 45 days old) - "
                         "the 2Y/5Y sell monthly, 10Y/30Y monthly incl. reopenings.")
    return _guarded("treasury_auctions_by_sale_date", df, warns, sources.validate_auctions)


# --------------------------------------------------------------------------- BIS REER, EIA
@st.cache_data(ttl=24 * 3600, show_spinner="Loading BIS real effective exchange rates...")
def fetch_bis_reer(demo: bool = False) -> LoadResult:
    import sources
    if demo:
        return LoadResult(demo_data.bis_reer())
    url = config.BIS_REER_URL.format(areas="+".join(config.BIS_REER_AREAS.values()))
    try:
        r = _get_retry(url, {"format": "csv", "startPeriod": str(pd.Timestamp.today().year - 26)},
                       timeout=(6, 40), headers={**UA, "Accept": "text/csv"})
        df, w = sources.parse_bis_csv(r.text, config.BIS_REER_AREAS), []
    except Exception as e:
        df, w = None, [_err("BIS REER", e)]
    return _guarded("bis_reer", df, w, sources.validate_reer)


@st.cache_data(ttl=6 * 3600, show_spinner="Loading EIA crude inventories...")
def fetch_eia_crude(demo: bool = False) -> LoadResult:
    """Weekly US crude stocks (thousand barrels). Needs a free EIA_API_KEY; without one, a clear SKIPPED warning."""
    import sources
    if demo:
        return LoadResult(demo_data.eia_stocks())
    key = config.secret("EIA_API_KEY")
    if not key:
        return LoadResult(None, ["SKIPPED: EIA_API_KEY not set - get a free key at eia.gov/opendata to show weekly "
                                 "crude inventories."])
    params = [("api_key", key), ("frequency", "weekly"), ("data[0]", "value"),
              *[("facets[series][]", s) for s in config.EIA_SERIES],
              ("start", (pd.Timestamp.today() - pd.Timedelta(days=3 * 365)).strftime("%Y-%m-%d")),
              ("sort[0][column]", "period"), ("sort[0][direction]", "desc"), ("length", 5000)]
    try:
        d, w = sources.parse_eia(_get_retry(config.EIA_STOCKS_URL, params, timeout=(6, 40)).json()), []
    except Exception as e:
        d, w = None, [_err("EIA weekly stocks", e).replace(key, "***")]
    return _guarded("eia_crude", d, w, sources.validate_eia)


# --------------------------------------------------------------------------------------
# SEC Form 4 insider trades (free, no key) and Alpha Vantage news sentiment (free key)
# --------------------------------------------------------------------------------------
@st.cache_data(ttl=24 * 3600, show_spinner=False)
def _sec_cik_map() -> dict[str, int]:
    tick = _get(config.SEC_TICKERS_URL, headers=_sec_headers()).json()
    return {v["ticker"].upper(): int(v["cik_str"]) for v in tick.values() if v.get("ticker")}


def _parse_form4(xml: str) -> list[dict]:
    """Open-market buys (P) and sells (S) from one Form 4 XML. Grants, exercises and gifts are left out on purpose:
    they say little about what an insider thinks of the price."""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(xml)

    def txt(node, path):
        el = node.find(path)
        return (el.text or "").strip() if el is not None and el.text else ""

    owner = txt(root, "reportingOwner/reportingOwnerId/rptOwnerName")
    rel = root.find("reportingOwner/reportingOwnerRelationship")
    role = ""
    if rel is not None:
        role = txt(rel, "officerTitle") or ("Director" if txt(rel, "isDirector") in ("1", "true") else
                                            "10% owner" if txt(rel, "isTenPercentOwner") in ("1", "true") else "")
    out = []
    for tx in root.findall("nonDerivativeTable/nonDerivativeTransaction"):
        code = txt(tx, "transactionCoding/transactionCode")
        if code not in ("P", "S"):
            continue
        try:
            sh = float(txt(tx, "transactionAmounts/transactionShares/value") or 0)
            px = float(txt(tx, "transactionAmounts/transactionPricePerShare/value") or 0)
        except ValueError:
            continue
        out.append({"date": txt(tx, "transactionDate/value"), "owner": owner.title(), "role": role,
                    "side": "buy" if code == "P" else "sell", "shares": sh, "price": px, "value": sh * px})
    return out


def _insiders_one(sym: str, cik: int, days: int) -> tuple[str, dict, list[str]]:
    sub = _get(config.SEC_SUBMISSIONS_URL.format(cik=cik), headers=_sec_headers()).json()
    rec = sub.get("filings", {}).get("recent", {})
    cutoff = (pd.Timestamp.today().normalize() - pd.Timedelta(days=days)).strftime("%Y-%m-%d")
    rows, warns, seen = [], [], 0
    for form, date, acc, doc in zip(rec.get("form", []), rec.get("filingDate", []), rec.get("accessionNumber", []),
                                    rec.get("primaryDocument", [])):
        if date < cutoff:
            break                                             # newest first
        if form != "4" or seen >= 25:
            continue
        seen += 1
        url = config.SEC_ARCHIVE_URL.format(cik=cik, acc=acc.replace("-", ""), doc=doc.split("/")[-1])
        try:
            rows += [{**r, "filed": date, "link": url} for r in _parse_form4(_get(url, headers=_sec_headers()).text)]
        except Exception as e:
            warns.append(_err(f"SEC Form 4 {sym}", e))
    buy = sum(r["value"] for r in rows if r["side"] == "buy")
    sell = sum(r["value"] for r in rows if r["side"] == "sell")
    return sym, {"buy": buy, "sell": sell, "net": buy - sell, "n": len(rows), "forms": seen,
                 "rows": sorted(rows, key=lambda r: r["date"], reverse=True)}, warns


@st.cache_data(ttl=6 * 3600, show_spinner="Checking insider trades (SEC Form 4)...")
def fetch_insider_trades(symbols: tuple[str, ...], days: int = config.INSIDER_LOOKBACK_DAYS,
                         demo: bool = False) -> LoadResult:
    """{symbol: {buy, sell, net ($), n trades, forms filed, rows[...]}} of open-market insider buys/sells from SEC
    Form 4 filings in the last `days`. Free and keyless; symbols without a CIK (ETFs, foreign) are skipped."""
    if demo:
        return LoadResult({s: {"buy": 0.0, "sell": 0.0, "net": 0.0, "n": 0, "forms": 0, "rows": []} for s in symbols})
    from concurrent.futures import ThreadPoolExecutor
    try:
        ciks = _sec_cik_map()
    except Exception as e:
        return LoadResult(None, [_err("SEC ticker list", e)])
    todo = [(s, ciks[s.upper()]) for s in symbols if s.upper() in ciks]
    out, warns = {}, []
    with ThreadPoolExecutor(max_workers=4) as ex:              # SEC allows 10 requests/second
        for fut in [ex.submit(_insiders_one, s, c, days) for s, c in todo]:
            try:
                s, v, w = fut.result()
                out[s], warns = v, warns + w
            except Exception as e:
                warns.append(_err("SEC Form 4", e))
    return LoadResult(out, warns)


@st.cache_data(ttl=12 * 3600, show_spinner="Scoring news sentiment (Alpha Vantage)...")
def fetch_news_sentiment(symbols: tuple[str, ...], day: str = "", demo: bool = False) -> LoadResult:
    """{symbol: {score -1..1, label, n articles}} from Alpha Vantage NEWS_SENTIMENT over the last 3 days.
    Free key = 25 calls/day, so it's one call per symbol cached 12h (`day` keys the cache per date)."""
    if demo:
        return LoadResult({})
    key = config.secret("ALPHAVANTAGE_API_KEY")
    if not key:
        return LoadResult({}, ["SKIPPED: ALPHAVANTAGE_API_KEY not set - get a free key at alphavantage.co to score "
                               "news sentiment on movers."])
    since = (pd.Timestamp.utcnow() - pd.Timedelta(days=3)).strftime("%Y%m%dT%H%M")
    out, warns = {}, []
    for s in symbols:
        try:
            j = _get("https://www.alphavantage.co/query", params={"function": "NEWS_SENTIMENT", "tickers": s,
                     "time_from": since, "limit": 50, "apikey": key}).json()
            if "feed" not in j:
                warns.append(f"Alpha Vantage {s}: {(j.get('Information') or j.get('Note') or j.get('Error Message') or 'no feed')[:140]}")
                if "Information" in j or "Note" in j:
                    break                                     # daily limit hit: stop asking
                continue
            scores = [float(t["ticker_sentiment_score"]) * float(t.get("relevance_score") or 1)
                      for a in j["feed"] for t in a.get("ticker_sentiment", []) if t.get("ticker") == s]
            rel = [float(t.get("relevance_score") or 1) for a in j["feed"] for t in a.get("ticker_sentiment", [])
                   if t.get("ticker") == s]
            if not scores:
                continue
            sc = sum(scores) / max(sum(rel), 1e-9)
            label = ("Bullish" if sc >= .35 else "Somewhat bullish" if sc >= .15 else "Bearish" if sc <= -.35
                     else "Somewhat bearish" if sc <= -.15 else "Neutral")
            out[s] = {"score": sc, "label": label, "n": len(scores)}
        except Exception as e:
            warns.append(_err(f"Alpha Vantage {s}", e))
    return LoadResult(out, warns)
