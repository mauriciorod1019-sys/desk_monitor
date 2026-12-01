"""Live data diagnostic: checks every external source the terminal uses and prints a pass/fail report.

    python check_sources.py
"""
from __future__ import annotations

import logging
import os
import sys
import time
import warnings

warnings.filterwarnings("ignore")
os.environ.setdefault("STREAMLIT_LOGGER_LEVEL", "error")   # hide "No runtime found" noise outside the app
os.environ["MT_NO_LKG"] = "1"            # test live sources only - never pass a check on last-known-good cache
import streamlit  # noqa: E402,F401

for _name in list(logging.root.manager.loggerDict):
    if _name.startswith("streamlit"):
        logging.getLogger(_name).setLevel(logging.ERROR)

import pandas as pd  # noqa: E402

import config  # noqa: E402
import data_loader as dl  # noqa: E402
from analytics import fx, rates  # noqa: E402

results: list[tuple[str, bool, str]] = []


def check(name: str, fn) -> None:
    t0 = time.time()
    try:
        ok, detail = fn()
    except Exception as e:  # noqa: BLE001
        ok, detail = False, f"{type(e).__name__}: {str(e)[:160]}"
    results.append((name, ok, detail))
    tag = "SKIPPED" if ok is None else "PASS" if ok else "FAIL"
    print(f"{tag:<7} {name:<34} {detail}  ({time.time() - t0:.1f}s)", flush=True)


def daily(tickers, period="3mo"):
    r = dl.fetch_daily_ohlcv(tuple(tickers), period=period)
    got = sorted(r.data or {})
    miss = [t for t in tickers if t not in got]
    return not miss, f"{len(got)}/{len(tickers)} ok" + (f" · missing: {', '.join(miss)}" if miss else "")


def last(t):
    r = dl.fetch_daily_ohlcv((t,), period="1mo")
    d = (r.data or {}).get(t)
    return (d is not None and not d.empty), (f"last {d['Close'].iloc[-1]:.4f} on {d.index[-1]:%Y-%m-%d}" if d is not None and not d.empty else "no data")


print(f"Python {sys.version.split()[0]} · checking live sources...\n")
check("Yahoo: briefing + tape tickers", lambda: daily(sorted({k for rows in config.BRIEFING_DESKS.values()
                                                                for k, _, kind, _ in rows if not kind.startswith('fred')}
                                                               | {t for t, _ in config.TAPE})))
check("Yahoo: 2Y yield futures 2YY=F", lambda: last("2YY=F"))
check("Yahoo: 10Y yield futures 10Y=F", lambda: last("10Y=F"))
check("Yahoo: signal universe", lambda: daily(list(config.SIGNAL_UNIVERSE.values()), "2y"))
check("Yahoo: region indices", lambda: daily([r["index"] for r in config.REGIONS.values()]))


def ff():
    cons = rates.ff_contracts(9)
    r = dl.fetch_daily_ohlcv(tuple(t for t, _ in cons), period="1mo")
    got = [t for t, _ in cons if t in (r.data or {})]
    return len(got) >= 3, f"{len(got)}/{len(cons)} contracts: {', '.join(got[:4])}{'...' if len(got) > 4 else ''}"


check("Yahoo: fed funds futures (ZQ)", ff)


def hourly():
    r = dl.fetch_hourly(fx.pair_tickers())
    n = 0 if r.data is None else r.data.shape[1]
    return n >= 24, f"{n}/28 FX pairs hourly"


check("Yahoo: hourly FX (28 pairs)", hourly)


def monthly():
    tick = sorted({t for g in config.SEASONALITY.values() for t, _ in g.values()})
    r = dl.fetch_monthly(tuple(tick))
    n = 0 if r.data is None else r.data.shape[1]
    yrs = 0 if r.data is None or r.data.empty else (r.data.index[-1] - r.data.index[0]).days / 365
    return n >= len(tick) - 2, f"{n}/{len(tick)} tickers, ~{yrs:.0f} years"


check("Yahoo: monthly history", monthly)


def news():
    r = dl.fetch_feed(("^GSPC", "EURUSD=X", "GC=F", "CL=F"), 20)
    return len(r.data or []) > 0, f"{len(r.data or [])} headlines" + (f" · newest: {r.data[0]['title'][:60]}" if r.data else "")


check("Yahoo: news feed", news)


def movers():
    r = dl.fetch_movers(5)
    src = "screener" if not any("watchlist" in w for w in r.warnings) else "watchlist fallback"
    return len(r.data or []) > 0, f"{len(r.data or [])} movers via {src}"


check("Yahoo: movers screener", movers)


def cal():
    r = dl.fetch_econ_calendar(7)
    ok = r.data is not None and len(r.data) > 0
    return ok, (f"{len(r.data)} events · columns: {', '.join(map(str, r.data.columns[:6]))}" if ok else "; ".join(r.warnings))


check("Yahoo: economic calendar", cal)


def fred_probe():
    t0 = time.time()
    sid, s, err = dl._fred_one("DGS2")
    if s is None:
        return False, err
    return True, f"DGS2 = {s.iloc[-1]:.2f}% on {s.index[-1]:%Y-%m-%d} ({time.time() - t0:.1f}s for one series)"


check("FRED: single-series probe", fred_probe)


def fred():
    ids = sorted({s for v in config.INDICATORS.values() for s, *_ in v} | set(config.REAL_YIELDS)
                 | set(config.GLOBAL_10Y.values()) | {"DGS2", "T10YIE", "BAMLH0A0HYM2", "BAMLC0A0CM", "EFFR",
                                                      "CPIAUCSL", "CPILFESL", "ECBDFR", "DFEDTARU"})
    r = dl.fetch_fred(tuple(ids))
    got = r.data or {}
    stale = [s for s, x in got.items() if (pd.Timestamp.today() - x.index[-1]).days > 200]
    miss = [s for s in ids if s not in got]
    return len(miss) <= 3, (f"{len(got)}/{len(ids)} series" + (f" · missing: {', '.join(miss)}" if miss else "")
                            + (f" · stale (>200d): {', '.join(stale)}" if stale else ""))




def cot():
    codes = {k: v for g in config.COT_MARKETS.values() for k, v in g.items()}
    r = dl.fetch_cot(tuple(codes.values()))
    if r.data is None:
        return False, "; ".join(r.warnings)
    have = set(r.data["cftc_contract_market_code"])
    miss = [k for k, v in codes.items() if v not in have]
    return len(miss) <= 2, (f"{len(codes) - len(miss)}/{len(codes)} markets, latest {r.data['date'].max():%Y-%m-%d}"
                            + (f" · missing: {', '.join(miss)}" if miss else ""))


check("CFTC: COT positioning", cot)


def cot_report(rep):
    import pipeline
    mk = pipeline.cot_markets(rep)
    r = dl.fetch_cot(tuple(mk.values()), report=rep)
    if r.data is None:
        return False, "; ".join(r.warnings)
    from analytics import cot as cotm
    groups = cotm.groups_in(r.data, rep)
    have = set(r.data["cftc_contract_market_code"])
    miss = [k for k, v in mk.items() if v not in have]
    return bool(groups) and len(miss) <= 3, (f"{len(mk) - len(miss)}/{len(mk)} markets · groups: {', '.join(groups)}"
                                             + (f" · missing: {', '.join(miss)}" if miss else ""))


check("CFTC: TFF (financial futures)", lambda: cot_report("tff"))
check("CFTC: Disaggregated (commodities)", lambda: cot_report("disagg"))


def surprises():
    import pipeline
    sc, idx, w = pipeline.surprises(False)
    if sc.empty:
        return False, "; ".join(w) or "no calendar"
    n = int(sc["surprise"].notna().sum())
    return True, f"{len(sc)} events, {n} with actual+expected scored · regions: {', '.join(idx['region'])}"


def kalshi():
    r = dl.fetch_kalshi(tuple(config.KALSHI_SERIES))
    if r.data is None:
        return False, "; ".join(w[:110] for w in r.warnings[:2])
    got = r.data.groupby("series").size()
    miss = [x for x in config.KALSHI_SERIES if x not in got]
    return True, (", ".join(f"{k}:{v}" for k, v in got.items()) + (f" · none open: {', '.join(miss)}" if miss else ""))


def dbn():
    ids = tuple(dict.fromkeys(i for v in config.DBNOMICS_INDICATORS.values() for _, c, *_ in v for i in c))
    r = dl.fetch_dbnomics(ids)
    got = r.data or {}
    info = [f"{i.split('/')[-1]}→{s.index[-1]:%b %Y}" for i, s in got.items()]
    return len(got) >= len(ids) // 2, f"{len(got)}/{len(ids)} series · " + ", ".join(info) + (
        f" · failed: {'; '.join(w[:70] for w in r.warnings[:4])}" if r.warnings else "")


def curves():
    r = dl.fetch_global_curves()
    got = r.data or {}
    det = [f"{k}: 10Y {v['10Y'].dropna().iloc[-1]:.2f}% ({v.index[-1]:%m-%d})" for k, v in got.items()
           if "10Y" in v and v["10Y"].dropna().size]
    return len(got) >= 3, " · ".join(det) + (f" · failed: {'; '.join(w[:80] for w in r.warnings)}" if r.warnings else "")


def nowcasts():
    r = dl.fetch_fred(tuple(config.NOWCAST_FRED))
    got = r.data or {}
    if not got:
        return False, "; ".join(w[:100] for w in r.warnings[:2])
    return len(got) == len(config.NOWCAST_FRED), " · ".join(f"{k} {v.iloc[-1]:.2f} ({v.index[-1]:%Y-%m-%d})"
                                                            for k, v in got.items())


def cleveland():
    r = dl.fetch_cleveland_nowcast()
    if not r.data:
        return False, "; ".join(r.warnings)
    m = r.data.get("mom")
    return "mom" in r.data, f"tables: {', '.join(r.data)}" + (f" · {m.iloc[0, 0]} core CPI {m['Core CPI'].iloc[0]:.2f}% m/m"
                                                              if m is not None and len(m) else "")


def vx():
    r = dl.fetch_vx_curve()
    if r.data is None or r.data.empty:
        return False, "; ".join(r.warnings)
    d = r.data
    return len(d) >= 3, f"{len(d)} contracts · " + ", ".join(f"{c} {p:.2f}" for c, p in zip(d['contract'][:4], d['price'][:4]))


def gdelt():
    r = dl.fetch_gdelt(config.GDELT_TOPIC + " sourcecountry:japan sourcelang:english", 20, "2d",
                       fallback_q="Japan economy OR markets", country="Japan")
    via = next((f"via {x} fallback" for x in ("Bing News", "Google News") if any(f"showing {x}" in w for w in r.warnings)),
               "via GDELT" if r.data else "")
    detail = " | ".join(w[:110] for w in r.warnings[1:]) if not r.data else ""
    return bool(r.data), f"{len(r.data or [])} articles {via}" + (f" · why: {detail}" if detail else "")


def sec():
    r = dl.fetch_sec_facts("AAPL")
    if r.data is None:
        return False, "; ".join(r.warnings)
    f = r.data
    return True, f"AAPL FY{f.index[-1]} revenue ${f['Revenue'].iloc[-1] / 1e9:,.1f}B" + (
        f" · {r.warnings[0]}" if r.warnings else "")


def earnings():
    r = dl.fetch_earnings_calendar(14)
    if r.data is None:
        return False, "; ".join(r.warnings)
    return True, f"{len(r.data)} events · columns: {', '.join(map(str, r.data.columns[:7]))}"


def stooq():
    if not config.secret("STOOQ_APIKEY"):
        return True, "skipped (optional - no STOOQ_APIKEY set)"
    d = dl.fetch_stooq("SPY")
    return d is not None and not d.empty, (f"SPY last {d['Close'].iloc[-1]:.2f}" if d is not None else "no data")


check("Macro surprises (calendar scored)", surprises)
check("Kalshi prediction markets", kalshi)
check("DBnomics international series", dbn)
check("Official curves (UST/ECB/BoC/MOF)", curves)
check("Nowcasts & stress (FRED)", nowcasts)
check("Cleveland Fed inflation nowcast", cleveland)
check("Cboe VIX futures curve", vx)
check("World news (GDELT, Google News fallback)", gdelt)
check("SEC EDGAR fundamentals", sec)
check("Yahoo earnings calendar", earnings)
check("Stooq backup prices", stooq)


def podcasts():
    r = dl.fetch_podcast_search("federal reserve interest rates", "Markets & macro")
    if not r.data:
        return False, "; ".join(r.warnings) or "no episodes"
    e = r.data[0]
    return True, f"{len(r.data)} episodes · e.g. '{e['title'][:50]}' ({e['source']}, {e['minutes']} min)"


def youtube_feed():
    r = dl.fetch_youtube_channel("@Fedguy12", "Markets & macro")
    if not r.data:
        return False, "; ".join(r.warnings) or "no videos"
    return True, f"{len(r.data)} videos · latest '{r.data[0]['title'][:50]}'"


def youtube_search():
    if not dl.youtube_key():
        return True, "skipped (optional - no YOUTUBE_API_KEY set)"
    r = dl.fetch_youtube_search("sales and trading career", "Sales & trading / Wall Street careers", 5)
    return bool(r.data), f"{len(r.data or [])} videos" + (f" · {r.warnings[0][:100]}" if r.warnings else "")


def live_quotes():
    q = dl._live_quotes_cached(("ES=F", "^TNX", "EURUSD=X", "CL=F", "AAPL", "SPY"), False, 0,
                               tuple(sorted(dl.provider_status().items())))["q"]
    if not q:
        return False, "no 1-minute quotes returned (Yahoo rate limit or network)"
    return len(q) >= 3, " · ".join(f"{t} {px:,.2f} @ {ts:%a %H:%M}" for t, (px, ts, _) in q.items())


check("Live quotes (1-minute, for live mode)", live_quotes)
check("For You: podcast search (Apple)", podcasts)
check("For You: YouTube channel feed", youtube_feed)
check("For You: YouTube search (optional)", youtube_search)
print("Pulling all FRED series in parallel (can take ~30s)...", flush=True)
def fixed_income():
    ids = tuple(dict.fromkeys(list(config.CREDIT_OAS) + list(config.UST_CURVE_FRED.values())
                              + list(config.INFLATION_EXPECT) + list(config.FUNDING) + list(config.REAL_YIELDS)))
    r = dl.fetch_fred(ids)
    got = r.data or {}
    miss = [s for s in ids if s not in got]
    stale = [s for s, x in got.items() if (pd.Timestamp.today() - x.dropna().index[-1]).days > 10]
    px = dl.fetch_daily_ohlcv(config.CREDIT_ETFS, period="1mo")
    etf = all(t in (px.data or {}) for t in config.CREDIT_ETFS)
    return not miss and etf, (f"{len(got)}/{len(ids)} FRED series (credit, curve, breakevens, SOFR/EFFR/IORB)"
                              + f" · HYG/LQD {'ok' if etf else 'MISSING'}"
                              + (f" · missing: {', '.join(miss)}" if miss else "")
                              + (f" · stale (>10d): {', '.join(stale)}" if stale else ""))


check("Fixed income: credit, curve, real rates, funding", fixed_income)
check("FRED: all series", fred)


# ---------------------------------------------------------------- v7 sources
def _skip(provider: str, keys: str):
    return None, f"SKIPPED (missing optional key: {keys})"


def alpaca():
    if not dl.provider_status()["Alpaca"]:
        return _skip("Alpaca", "ALPACA_API_KEY + ALPACA_SECRET_KEY")
    q, w = dl.fetch_alpaca_snapshots(tuple(config.ALPACA_UNIVERSE))
    if not q:
        return False, "; ".join(w) or "no snapshots returned"
    age = max((pd.Timestamp.now(tz="America/New_York").tz_localize(None) - ts).total_seconds() / 60 for _, ts, _ in q.values())
    return len(q) >= len(config.ALPACA_UNIVERSE) - 2, (f"{len(q)}/{len(config.ALPACA_UNIVERSE)} ETFs via "
                                                       f"{config.ALPACA_FEED.upper()} · SPY {q.get('SPY', (0,))[0]:,.2f} "
                                                       f"· oldest print {age:,.0f} min")


def alpaca_bars():
    if not dl.provider_status()["Alpaca"]:
        return _skip("Alpaca", "ALPACA_API_KEY + ALPACA_SECRET_KEY")
    r = dl.fetch_alpaca_bars(("SPY",))
    b = (r.data or {}).get("SPY")
    return (b is not None and len(b) > 0), (f"{len(b)} one-minute SPY bars, last {b.index[-1]:%a %H:%M}" if b is not None
                                            and len(b) else "; ".join(r.warnings) or "no bars")


def finnhub():
    if not dl.provider_status()["Finnhub"]:
        return _skip("Finnhub", "FINNHUB_API_KEY")
    q, w = dl.fetch_finnhub_quotes(("SPY", "TLT", "GLD"))
    return len(q) == 3, (" · ".join(f"{t} {px:,.2f}" for t, (px, _, _) in q.items()) or "; ".join(w))


def frankfurter():
    r = dl.fetch_frankfurter()
    if not r.data:
        return False, "; ".join(r.warnings)
    import sources
    rates, d = r.data
    return len(rates) > 20, (f"{len(rates)} currencies, ECB fix of {d:%b %d} · EURUSD "
                             f"{sources.fx_from_rates('EURUSD=X', rates):.4f} · USDJPY {sources.fx_from_rates('JPY=X', rates):.2f}")


def feed_chain():
    q, src, w = dl.quote_chain(("SPY", "TLT", "EURUSD=X", "ES=F"), dl._yahoo_live)
    if not q:
        return False, "no provider returned quotes · " + "; ".join(w[:2])
    label, _ = dl.feed_badge(src)
    return True, f"{label} · " + ", ".join(f"{t}←{s.split(' (')[0]}" for t, s in src.items())


def nyfed():
    r = dl.fetch_nyfed_rates(30)
    if not r.data:
        return False, "; ".join(w[:110] for w in r.warnings)
    h = r.data["history"]
    last = h.iloc[-1]
    return set(config.NYFED_RATES) <= set(h.columns), (f"{h.index[-1]:%b %d}: " + " · ".join(
        f"{k} {last[k]:.2f}%" for k in config.NYFED_RATES if k in h) + f" · {len(h)} days"
        + (f" · warnings: {'; '.join(w[:60] for w in r.warnings)}" if r.warnings else ""))


def soma():
    r = dl.fetch_soma()
    if r.data is None:
        return False, "; ".join(r.warnings)
    from analytics import liquidity as lq
    so = lq.soma_runoff(r.data)
    return True, f"${so['total'] / 1e3:,.2f}tn as of {so['asof']:%b %d} · {so['total_4w']:+,.0f}bn 4w · {so['regime']}"


def tga():
    r = dl.fetch_tga(60)
    if r.data is None or not len(r.data):
        return False, "; ".join(r.warnings)
    return True, f"TGA ${r.data.iloc[-1]:,.0f}bn on {r.data.index[-1]:%b %d} · {len(r.data)} days"


def auctions():
    r = dl.fetch_auctions()
    if r.data is None or not len(r.data):
        return False, "; ".join(r.warnings) or "no rows"
    from analytics import liquidity as lq
    d = r.data.dropna(subset=["auction_date"])
    by_src = " · ".join(f"{s_}: {len(g)} rows, newest {g['auction_date'].max():%Y-%m-%d}"
                        for s_, g in d.groupby(d.get("source", pd.Series("?", index=d.index))))
    sc = lq.auction_scorecard(d)
    newest = pd.to_datetime(sc["auction_date"]).max() if len(sc) else pd.NaT
    fresh = pd.notna(newest) and (pd.Timestamp.today() - newest).days <= 45
    rows = " · ".join(f"{x['term']} {pd.Timestamp(x['auction_date']):%m-%d} {x['high_yield']:.3f}% "
                      f"{x['bid_to_cover']:.2f}x" for _, x in sc.iterrows())
    return set(sc["term"]) == set(config.AUCTION_TERMS) and fresh, (("" if fresh else "STALE · ") + rows
                                                                     + f" || {by_src}"
                                                                     + (f" || {'; '.join(w[:90] for w in r.warnings)}"
                                                                        if r.warnings else ""))


def liquidity_fred():
    r = dl.fetch_fred(tuple(config.LIQUIDITY_FRED) + ("BAMLH0A3HYC",))
    got = r.data or {}
    miss = [s for s in list(config.LIQUIDITY_FRED) + ["BAMLH0A3HYC"] if s not in got]
    return not miss, " · ".join(f"{k} {v.dropna().iloc[-1]:,.1f} ({v.dropna().index[-1]:%m-%d})" for k, v in got.items()) \
        + (f" · missing: {', '.join(miss)}" if miss else "")


def bis():
    r = dl.fetch_bis_reer()
    if r.data is None or r.data.empty:
        return False, "; ".join(w[:150] for w in r.warnings)
    return r.data.shape[1] >= 6, (f"{r.data.shape[1]} currencies · {len(r.data)} months to {r.data.index[-1]:%b %Y} · "
                                  + ", ".join(f"{c} {r.data[c].dropna().iloc[-1]:.1f}" for c in r.data.columns[:4]))


def eia():
    if not dl.provider_status()["EIA"]:
        return _skip("EIA", "EIA_API_KEY")
    r = dl.fetch_eia_crude()
    if not r.data:
        return False, "; ".join(r.warnings)
    s = r.data.get("WCESTUS1")
    return s is not None and len(s) > 10, (f"commercial crude {s.iloc[-1] / 1e3:,.1f}m bbl ({s.index[-1]:%b %d}) · "
                                           f"{len(r.data)} series" if s is not None else f"series: {list(r.data)}")


print("\n-- v7: real-time providers, NY Fed, Treasury, BIS, EIA --", flush=True)
check("Quotes: Alpaca snapshots (optional)", alpaca)
check("Quotes: Alpaca 1-min bars (optional)", alpaca_bars)
check("Quotes: Finnhub /quote (optional)", finnhub)
check("Quotes: Frankfurter FX (ECB daily fix)", frankfurter)
check("Quotes: provider chain + feed badge", feed_chain)
check("NY Fed reference rates (SOFR/TGCR/BGCR/EFFR/OBFR)", nyfed)
check("NY Fed SOMA holdings", soma)
check("Treasury TGA (Daily Treasury Statement)", tga)
check("Treasury auction results (2/5/10/30Y)", auctions)
check("FRED liquidity + CCC (WALCL, WRESBAL, RRP, CCC OAS)", liquidity_fred)
check("BIS real effective exchange rates", bis)
check("EIA weekly crude stocks (optional)", eia)

bad = [n for n, ok, _ in results if ok is False]
skipped = [n for n, ok, _ in results if ok is None]
ok_n = len(results) - len(bad) - len(skipped)
print(f"\n{ok_n}/{len(results) - len(skipped)} sources OK" + (f", {len(skipped)} skipped (optional keys not set)"
                                                             if skipped else "") + "."
      + (f" Failing: {', '.join(bad)}" if bad else ""))
print("Paste this whole report back into the chat if anything failed.")
