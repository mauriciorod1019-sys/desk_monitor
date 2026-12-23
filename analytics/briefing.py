"""Morning briefing: quote rows per desk, inflation prints, risk tone and a read-aloud script."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

import config
from analytics import econ_calendar as ec
from analytics import macro, sessions
from analytics.headlines import SLOTS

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

    @property
    def flat(self) -> bool:
        """No change at the precision shown, or no valid 1-day change to show."""
        return not np.isfinite(self.change) or round(self.change, 1 if self.unit == "bp" else 2) == 0


def _yield_level(s: pd.Series) -> pd.Series:
    return s / 10 if s.dropna().median() > 20 else s       # old CBOE x10 quoting


def make_quote(key: str, label: str, kind: str, decimals: int, series: pd.Series) -> Quote | None:
    s = series.dropna()
    if len(s) < 2:
        return None
    ok = sessions.one_day_ok(series)
    prev_filled, last_filled = (f"{d:%Y-%m-%d}" in series.attrs.get("filled", ()) for d in s.index[-2:])
    if kind == "yield":
        s = _yield_level(s)
    last, prev = float(s.iloc[-1]), float(s.iloc[-2])
    if kind in ("yield", "fred_yield", "fred_spread"):
        change, unit = (last - prev) * 100, "bp"
    elif kind == "vol":
        change, unit = last - prev, "pts"
    else:
        change, unit = (last / prev - 1) * 100, "%"
    note = "price from 5-minute bars" if last_filled else "prior close from 5-minute bars" if prev_filled else ""
    if not ok:
        change = float("nan")
        note = "1-day change unknown: " + ("contract roll" if series.attrs.get("roll_unknown") else "prior close missing")
    return Quote(key, label, kind, decimals, last, change, unit, s.index[-1], s.iloc[-SPARK_DAYS:].tolist(), note)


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


def session_ref(quotes: dict[str, list[Quote]]) -> pd.Timestamp | None:
    """The latest US session with a price. Anything dated before it is from an earlier day."""
    days = [pd.Timestamp(q.asof).normalize() for d in ("US equities", "Rates", "Commodities") for q in quotes.get(d, [])]
    return max(days) if days else None


def is_old(q: Quote, ref: pd.Timestamp | None) -> bool:
    return ref is not None and pd.Timestamp(q.asof).normalize() < ref


def dated_note(q: Quote) -> str:
    """The quote's date, plus its source note if it has one."""
    day = f"{pd.Timestamp(q.asof):%b %d}"
    return q.note if day in q.note else f"{day} · {q.note}" if q.note else day


def desk_quotes(daily: dict[str, pd.DataFrame], fred: dict[str, pd.Series],
                today: pd.Timestamp | None = None) -> dict[str, list[Quote]]:
    today = (today or pd.Timestamp.now(tz=sessions.NY).tz_localize(None)).normalize()
    out: dict[str, list[Quote]] = {}
    for desk, rows in config.BRIEFING_DESKS.items():
        qs = []
        for key, label, kind, dec in rows:
            src, note = _source(key, kind, daily, fred), ""
            if key in config.FALLBACKS:                                 # yield futures: often missing or days old
                fb_key, fb_kind = config.FALLBACKS[key]
                fb = _source(fb_key, fb_kind, daily, fred)
                if src is None or (fb is not None and fb.dropna().size >= 2
                                   and fb.dropna().index[-1] > src.dropna().index[-1]):
                    src, kind = fb, fb_kind
                    note = "fallback: " + ("FRED end-of-day" if fb_kind.startswith("fred") else fb_key)
                else:
                    note = "futures · live" if src.dropna().index[-1].normalize() >= today else "futures"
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
                    etf = daily[config.NOWCASTS[key][0]]["Close"].dropna().index[-1]
                    q.asof = max(pd.Timestamp(etf), pd.Timestamp(d0))
                    q.note = f"est. {q.asof:%b %d} · change since official {off_txt} ({d0:%b %d})"
                    q.label = q.label + " (est.)"
            elif kind.startswith("fred"):
                q.note = f"{note} ({q.asof:%b %d})" if note else f"as of {q.asof:%b %d}"
            else:
                q.note = " · ".join(x for x in (note, q.note) if x)
            qs.append(q)
        out[desk] = qs
    return out


def curve(quotes: dict[str, list[Quote]], fred: dict[str, pd.Series] | None = None) -> dict | None:
    """2s10s in bp, never mixing dates. The 2Y and 10Y shown if both are from the same day; otherwise FRED's DGS10 minus
    DGS2 on their latest shared date. -> {"bp", "date", "live"}, or None."""
    rates = {q.key: q for q in quotes.get("Rates", [])}
    two, ten = rates.get("2YY=F"), rates.get("10Y=F")
    if two and ten and pd.Timestamp(two.asof).normalize() == pd.Timestamp(ten.asof).normalize():
        return {"bp": (ten.last - two.last) * 100, "date": pd.Timestamp(ten.asof), "live": True}
    fred = fred or {}
    if "DGS10" in fred and "DGS2" in fred:
        both = pd.concat([fred["DGS10"], fred["DGS2"]], axis=1, join="inner").dropna()
        if len(both):
            return {"bp": float(both.iloc[-1, 0] - both.iloc[-1, 1]) * 100, "date": both.index[-1], "live": False}
    return None


def curve_2s10s(quotes: dict[str, list[Quote]], fred: dict[str, pd.Series] | None = None) -> float | None:
    c = curve(quotes, fred)
    return c["bp"] if c else None


def curve_note(c: dict | None) -> str:
    if c is None:
        return ""
    return f"10Y minus 2Y, both {c['date']:%b %d}" if c["live"] else f"10Y minus 2Y, FRED {c['date']:%b %d} (latest date with both)"


def inflation(fred: dict[str, pd.Series]) -> list[dict]:
    """The reported CPI rates: year-over-year from the unadjusted index, month-over-month from the adjusted one."""
    out = []
    for label, (unadjusted, adjusted) in config.INFLATION_SERIES.items():
        s, sa = fred.get(unadjusted), fred.get(adjusted)
        if s is None or len(s.dropna()) < 13:
            continue
        yoy = macro.transform(s, "yoy")
        mom = macro.transform(sa, "mom") if sa is not None and len(sa.dropna()) > 2 else pd.Series(dtype=float)
        month = yoy.index[-1]
        before = yoy[pd.PeriodIndex(yoy.index, freq="M") == pd.Period(month, "M") - 1]
        out.append({"label": label, "month": month, "yoy": float(yoy.iloc[-1]), "mom": float(mom.get(month, np.nan)),
                    "yoy_prev": float(before.iloc[-1]) if len(before) else np.nan})
    return out


def pct_or_na(v: float, spec: str = ".1f") -> str:
    return f"{v:{spec}}%" if np.isfinite(v) else "n/a"


def prior_text(x: dict) -> str:
    """"prior 3.7%", or why there isn't one (a comparison month that was never published)."""
    return f"prior {x['yoy_prev']:.1f}%" if np.isfinite(x["yoy_prev"]) else "prior n/a (year-ago month missing)"


def sector_moves(daily: dict[str, pd.DataFrame]) -> list[tuple[str, str, float]]:
    rows = []
    for t, name in config.SECTOR_ETFS.items():
        if t in daily and np.isfinite(p := sessions.day_change(daily[t]["Close"])):
            rows.append((t, name, p))
    return sorted(rows, key=lambda r: -r[2])


def risk_tone(quotes: dict[str, list[Quote]]) -> dict:
    """Simple vote across five markets that usually move together in risk-on / risk-off.
    Each signal votes +1 (risk-on), -1 (risk-off) or 0 if the move is too small to matter."""
    q = {x.key: x for rows in quotes.values() for x in rows}
    votes = []

    def vote(key, name, threshold, risk_on_when_up=True):
        if key not in q or not np.isfinite(q[key].change):       # no valid 1-day change: no vote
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


def next_events(today: pd.Timestamp | None = None, n: int = 3, extras: list[dict] | None = None) -> list[dict]:
    """What's on deck from this minute on: anything already released today is left out."""
    return ec.next_events(today, n, extras)


def fmt_level(q: Quote) -> str:
    if q.kind in ("yield", "fred_yield"):
        return f"{q.last:.{q.decimals}f}%"
    if q.kind == "fred_spread":
        return f"{q.last * 100:,.0f} bp"
    return f"{q.last:,.{q.decimals}f}"


def fmt_change(q: Quote) -> str:
    if not np.isfinite(q.change):
        return "n/a"
    if q.flat:
        return {"bp": "• 0.0 bp", "pts": "• 0.00"}.get(q.unit, "• 0.00%")
    arrow = "▲" if q.up else "▼"
    if q.unit == "bp":
        return f"{arrow} {q.change:+.1f} bp"
    if q.unit == "pts":
        return f"{arrow} {q.change:+.2f}"
    return f"{arrow} {q.change:+.2f}%"


def _say(q: Quote) -> str:
    if not np.isfinite(q.change):
        return f"{q.label} at {fmt_level(q)}, 1-day change not available"
    direction = "up" if q.change > 0 else "down" if q.change < 0 else "flat"
    if q.key in config.NOWCASTS and "est." in q.label:
        name = q.label.replace(" (est.)", "")
        return f"{name} estimated around {fmt_level(q)}, {direction} about {abs(q.change):.0f} basis points since the last official print"
    if q.unit == "bp":
        return f"{q.label} at {fmt_level(q)}, {direction} {abs(q.change):.1f} basis points"
    if q.unit == "pts":
        return f"{q.label} at {q.last:.2f}, {direction} {abs(q.change):.2f} points"
    return f"{q.label} {direction} {abs(q.change):.2f}% at {q.last:,.{q.decimals}f}"


def _why(c) -> str:
    """Mover's reason for the read-aloud script, worded to match how strong the evidence is."""
    if c is None:
        return ""
    if c.level == "Unclear":
        return " No clear catalyst found."
    lead = {"Reported": "Reported reason", "Likely": "Likely reason, based on timing"}.get(c.level, "Possible reason, not confirmed")
    return f" {lead} ({c.category}): {c.reason.rstrip('.')}" + (f", per {c.source}." if c.source else ".")


def script(headlines: list, movers: list[dict], quotes: dict[str, list[Quote]], infl: list[dict],
           tone: dict, events: list[dict], sectors: list[tuple[str, str, float]], fred: dict | None = None) -> str:
    """Plain-English briefing in the order you'd read it out, desk by desk."""
    L = [f"Good morning. Overall tone: {tone['label'].lower()}."]
    if events:
        e = events[0]
        L.append(f"\nOn deck: {e['event']} on {e['date']:%A %b %d} at {e['time']} ET"
                 f" ({'today' if e['days'] == 0 else str(e['days']) + ' days away'}).")
    if headlines:
        L.append("\nTop headlines:")
        for i, h in enumerate(headlines, 1):
            if isinstance(h, dict):
                L.append(f"{i}. {h['title']}")
            else:                                                # headlines.Pick: say why it matters and what to watch
                L.append(f"{i}. {SLOTS[h.slot]}: {h.title}. {h.why} Watch: {h.watch}.")
    if movers:
        L.append("\nNames to watch into the close:")
        for m in movers:
            rv = f", on {m['rel_volume']:.1f}x normal volume" if np.isfinite(m.get("rel_volume") or np.nan) else ""
            L.append(f"- {m['symbol']} {'up' if m['pct'] > 0 else 'down'} {abs(m['pct']):.1f}%{rv}.{_why(m.get('catalyst'))}")
    if infl:
        L.append("\nInflation: " + "; ".join(f"{x['label']} is running {pct_or_na(x['yoy'])} year over year as of "
                                             f"{x['month']:%B}" for x in infl) + ".")
    for desk, qs in quotes.items():
        if not qs:
            continue
        line = f"{desk}: " + "; ".join(_say(q) for q in qs) + "."
        if desk == "Rates":
            cv = curve(quotes, fred)
            if cv is not None:
                c = cv["bp"]
                when = "" if cv["live"] else f" as of {cv['date']:%B %d}"
                line += f" The 2s10s curve is {c:+.0f} basis points{when} ({'positively sloped' if c > 0 else 'inverted'})."
        if desk == "US equities" and sectors:
            line += f" Best sector {sectors[0][1]} {sectors[0][2]:+.1f}%, worst {sectors[-1][1]} {sectors[-1][2]:+.1f}%."
        L.append("\n" + line)
    return "\n".join(L)
