"""Morning briefing: quote rows per desk, inflation prints, risk tone and a read-aloud script."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

import config

SPARK_DAYS = 22                     # ~1 month of sessions in each sparkline


@dataclass
class Quote:
    key: str
    label: str
    kind: str
    decimals: int
    last: float
    change: float                   # bp for yields/spreads, points for vol, % for prices
    unit: str                       # "bp", "pts", "%"
    asof: pd.Timestamp
    spark: list[float]
    note: str = ""                  # source / estimate note shown under the label

    @property
    def up(self) -> bool:
        return self.change >= 0


def _yield_level(s: pd.Series) -> pd.Series:
    return s / 10 if s.dropna().median() > 20 else s       # old CBOE x10 quoting


def make_quote(key: str, label: str, kind: str, decimals: int, series: pd.Series) -> Quote | None:
    s = series.dropna()
    if len(s) < 2:
        return None
    if kind == "yield":
        s = _yield_level(s)
    last, prev = float(s.iloc[-1]), float(s.iloc[-2])
    if kind in ("yield", "fred_yield", "fred_spread"):
        change, unit = (last - prev) * 100, "bp"
    elif kind == "vol":
        change, unit = last - prev, "pts"
    else:
        change, unit = (last / prev - 1) * 100, "%"
    return Quote(key, label, kind, decimals, last, change, unit, s.index[-1], s.iloc[-SPARK_DAYS:].tolist())


def nowcast(key: str, official: pd.Series, daily: dict[str, pd.DataFrame]) -> tuple[float, float, pd.Timestamp] | None:
    """Live estimate of an end-of-day FRED series from ETF moves since its last official print.

    est = official_last + sign * (r_a - r_b) / duration * 100   (official in %, returns in decimals)
    Returns (estimate, official_last, official_date), or None if the ETFs are unavailable.
    """
    a, b, dur, sign = config.NOWCASTS[key]
    if a not in daily or b not in daily or official is None or official.dropna().empty:
        return None
    off = official.dropna()
    d0, last = off.index[-1], float(off.iloc[-1])
    ca, cb = daily[a]["Close"].dropna(), daily[b]["Close"].dropna()
    base_a, base_b = ca[ca.index <= d0], cb[cb.index <= d0]
    if base_a.empty or base_b.empty:
        return None
    ra = ca.iloc[-1] / base_a.iloc[-1] - 1
    rb = cb.iloc[-1] / base_b.iloc[-1] - 1
    return last + sign * (ra - rb) / dur * 100, last, d0


def _source(key: str, kind: str, daily: dict[str, pd.DataFrame], fred: dict[str, pd.Series]):
    if kind.startswith("fred"):
        return fred.get(key)
    return daily[key]["Close"] if key in daily and daily[key]["Close"].dropna().size >= 2 else None


def desk_quotes(daily: dict[str, pd.DataFrame], fred: dict[str, pd.Series]) -> dict[str, list[Quote]]:
    out: dict[str, list[Quote]] = {}
    for desk, rows in config.BRIEFING_DESKS.items():
        qs = []
        for key, label, kind, dec in rows:
            src, note = _source(key, kind, daily, fred), ""
            if src is None and key in config.FALLBACKS:                 # e.g. yield futures missing
                fb_key, fb_kind = config.FALLBACKS[key]
                src, kind = _source(fb_key, fb_kind, daily, fred), fb_kind
                note = "fallback: " + ("FRED end-of-day" if fb_kind.startswith("fred") else fb_key)
            elif key in config.FALLBACKS:
                note = "futures · live"
            q = make_quote(key, label, kind, dec, src) if src is not None else None
            if q is None:
                continue
            if key in config.NOWCASTS:
                nc = nowcast(key, src, daily)
                if nc:
                    est, official, d0 = nc
                    q.change = (est - official) * 100                    # bp since the official print
                    q.last = est
                    q.unit = "bp"
                    q.spark = q.spark + [est]
                    off_txt = f"{official * 100:,.0f} bp" if kind == "fred_spread" else f"{official:.2f}%"
                    q.note = f"est. live · official {off_txt} ({d0:%b %d})"
                    q.label = q.label + " (est.)"
            elif kind.startswith("fred"):
                q.note = f"{note} ({q.asof:%b %d})" if note else f"as of {q.asof:%b %d}"
            else:
                q.note = note
            qs.append(q)
        out[desk] = qs
    return out


def curve_2s10s(quotes: dict[str, list[Quote]]) -> float | None:
    rates = {q.key: q for q in quotes.get("Rates", [])}
    if "2YY=F" in rates and "10Y=F" in rates:
        return (rates["10Y=F"].last - rates["2YY=F"].last) * 100
    return None


def inflation(fred: dict[str, pd.Series]) -> list[dict]:
    """Year-over-year and month-over-month % change for monthly CPI index series."""
    out = []
    for sid, label in config.INFLATION_SERIES.items():
        s = fred.get(sid)
        if s is None or len(s) < 13:
            continue
        out.append({"label": label, "month": s.index[-1], "yoy": (s.iloc[-1] / s.iloc[-13] - 1) * 100,
                    "mom": (s.iloc[-1] / s.iloc[-2] - 1) * 100, "yoy_prev": (s.iloc[-2] / s.iloc[-14] - 1) * 100
                    if len(s) >= 14 else np.nan})
    return out


def sector_moves(daily: dict[str, pd.DataFrame]) -> list[tuple[str, str, float]]:
    rows = []
    for t, name in config.SECTOR_ETFS.items():
        if t in daily and len(daily[t]["Close"].dropna()) >= 2:
            c = daily[t]["Close"].dropna()
            rows.append((t, name, (c.iloc[-1] / c.iloc[-2] - 1) * 100))
    return sorted(rows, key=lambda r: -r[2])


def risk_tone(quotes: dict[str, list[Quote]]) -> dict:
    """Simple vote across five markets that usually move together in risk-on / risk-off.
    Each signal votes +1 (risk-on), -1 (risk-off) or 0 if the move is too small to matter."""
    q = {x.key: x for rows in quotes.values() for x in rows}
    votes = []

    def vote(key, name, threshold, risk_on_when_up=True):
        if key not in q:
            return
        c = q[key].change
        v = 0 if abs(c) < threshold else (1 if (c > 0) == risk_on_when_up else -1)
        votes.append((name, v, q[key]))

    vote("ES=F", "S&P futures", 0.25)
    vote("^VIX", "VIX", 0.5, risk_on_when_up=False)
    vote("BAMLH0A0HYM2", "HY spreads", 3, risk_on_when_up=False)
    vote("HG=F", "Copper", 0.5)
    vote("USDJPY=X", "USD/JPY", 0.3)          # yen strength (USD/JPY down) = havens bid
    score = sum(v for _, v, _ in votes)
    label = "Risk-on" if score >= 2 else "Risk-off" if score <= -2 else "Mixed"
    return {"label": label, "score": score, "votes": votes}


def next_events(today: pd.Timestamp | None = None, n: int = 3) -> list[dict]:
    today = (today or pd.Timestamp.today()).normalize()
    ev = [{"date": pd.Timestamp(d), "time": t, "event": e} for d, t, e in config.MACRO_EVENTS]
    ev = [e for e in ev if e["date"] >= today][:n]
    for e in ev:
        e["days"] = (e["date"] - today).days
    return ev


def fmt_level(q: Quote) -> str:
    if q.kind in ("yield", "fred_yield"):
        return f"{q.last:.{q.decimals}f}%"
    if q.kind == "fred_spread":
        return f"{q.last * 100:,.0f} bp"
    return f"{q.last:,.{q.decimals}f}"


def fmt_change(q: Quote) -> str:
    arrow = "▲" if q.up else "▼"
    if q.unit == "bp":
        return f"{arrow} {q.change:+.1f} bp"
    if q.unit == "pts":
        return f"{arrow} {q.change:+.2f}"
    return f"{arrow} {q.change:+.2f}%"


def _say(q: Quote) -> str:
    direction = "up" if q.change > 0 else "down" if q.change < 0 else "flat"
    if q.key in config.NOWCASTS and "est." in q.label:
        name = q.label.replace(" (est.)", "")
        return f"{name} estimated around {fmt_level(q)}, {direction} about {abs(q.change):.0f} basis points since the last official print"
    if q.unit == "bp":
        return f"{q.label} at {fmt_level(q)}, {direction} {abs(q.change):.1f} basis points"
    if q.unit == "pts":
        return f"{q.label} at {q.last:.2f}, {direction} {abs(q.change):.2f} points"
    return f"{q.label} {direction} {abs(q.change):.2f}% at {q.last:,.{q.decimals}f}"


def script(headlines: list[dict], movers: list[dict], quotes: dict[str, list[Quote]], infl: list[dict],
           tone: dict, events: list[dict], sectors: list[tuple[str, str, float]]) -> str:
    """Plain-English briefing in the order you'd read it out, desk by desk."""
    L = [f"Good morning. Overall tone: {tone['label'].lower()}."]
    if headlines:
        L.append("\nTop headlines:")
        L += [f"{i}. {h['title']}" for i, h in enumerate(headlines, 1)]
    if movers:
        L.append("\nNames to watch into the close:")
        for m in movers:
            rv = f", on {m['rel_volume']:.1f}x normal volume" if np.isfinite(m.get("rel_volume") or np.nan) else ""
            L.append(f"- {m['symbol']} {'up' if m['pct'] > 0 else 'down'} {abs(m['pct']):.1f}%{rv}.")
    if infl:
        L.append("\nInflation: " + "; ".join(f"{x['label']} is running {x['yoy']:.1f}% year over year as of "
                                             f"{x['month']:%B}" for x in infl) + ".")
    for desk, qs in quotes.items():
        if not qs:
            continue
        line = f"{desk}: " + "; ".join(_say(q) for q in qs) + "."
        if desk == "Rates":
            c = curve_2s10s(quotes)
            if c is not None:
                line += f" The 2s10s curve is {c:+.0f} basis points ({'positively sloped' if c > 0 else 'inverted'})."
        if desk == "US equities" and sectors:
            line += f" Best sector {sectors[0][1]} {sectors[0][2]:+.1f}%, worst {sectors[-1][1]} {sectors[-1][2]:+.1f}%."
        L.append("\n" + line)
    if events:
        e = events[0]
        L.append(f"\nOn deck: {e['event']} on {e['date']:%A %b %d} at {e['time']} ET"
                 f" ({'today' if e['days'] == 0 else str(e['days']) + ' days away'}).")
    return "\n".join(L)
