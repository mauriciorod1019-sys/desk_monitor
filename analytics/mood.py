"""Market mood: 1-day and 1-week signal moves, Treasury yields, breadth and a one-line read. Pure logic.

The overall tone still comes from briefing.risk_tone (five votes). Rates are the sixth signal shown, but never vote,
because a yield move can come from growth, inflation or the Fed. "1 week" = 5 US stock-market sessions for every
signal, so a holiday that only some markets trade through can't give them different start dates.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from analytics import sessions as ses

WATCH_BP = 8.0                      # a 10Y move bigger than this in one day is marked WATCH
WEEK = 5
BREADTH = ("RSP", "SPY", "IWM", "QQQ")
_DP = {"%": 2, "bp": 1, "pts": 2}


@dataclass
class Row:
    key: str
    name: str
    level: str
    label: str                      # risk-on / risk-off / neutral / WATCH
    d1: float
    w1: float | None
    unit: str                       # "%", "bp" or "pts"
    d1_label: str = "1D"
    note: str = ""

    @property
    def reversal(self) -> bool:
        """1-day and 1-week moves point opposite ways, judged on the rounded numbers shown."""
        if self.w1 is None:
            return False
        dp = _DP[self.unit]
        return round(self.d1, dp) * round(self.w1, dp) < 0


def fmt(v: float | None, unit: str) -> str:
    if v is None or pd.isna(v):
        return "n/a"
    return f"{v:+.{_DP[unit]}f}" + {"%": "%", "bp": " bp", "pts": " pts"}[unit]


def _clean(s) -> pd.Series:
    s = s.dropna()
    s.index = pd.DatetimeIndex(s.index).tz_localize(None).normalize()
    return s


def _closes(daily: dict, key: str) -> pd.Series | None:
    if key not in daily:
        return None
    s = _clean(daily[key]["Close"])
    if key == "^TNX" and len(s) and s.median() > 20:
        s = s / 10                                                  # old Cboe x10 quoting
    return s if len(s) >= 2 else None


def week_start(latest: pd.Timestamp, sessions: pd.DatetimeIndex) -> pd.Timestamp | None:
    """The 5th US session before `latest`. Also works before the open, when today isn't a session yet."""
    before = sessions[sessions < latest]
    return before[-WEEK] if len(before) >= WEEK else None


def _week_base(s: pd.Series, latest: pd.Timestamp, sessions: pd.DatetimeIndex) -> float | None:
    start = week_start(latest, sessions)
    old = s[s.index <= start] if start is not None else s.iloc[:0]
    return float(old.iloc[-1]) if len(old) else None


def _signal(name: str, vote: int, q, level: str, daily: dict, fred: dict, sessions: pd.DatetimeIndex) -> Row:
    """One voting signal. The 1-day move is the same number the vote used."""
    label = "risk-on" if vote > 0 else "risk-off" if vote < 0 else "neutral"
    row = Row(q.key, name, level, label, q.change, None, q.unit)
    if q.kind.startswith("fred"):
        s = _clean(fred[q.key]) if q.key in fred else None
        if s is None or s.empty:
            return row
        latest = s.index[-1]
        if "(est.)" in q.label:                                     # live ETF estimate on top of the last print
            hyg = _closes(daily, "HYG")
            now = hyg.index[-1] if hyg is not None else latest
            row.note = f"estimate for {now:%b %d} vs {latest:%b %d} official"
            earlier = sessions[sessions < now]
            if not len(earlier) or latest != earlier[-1]:           # the gap isn't exactly one session
                row.d1_label = f"Since {latest:%b %d}"
            latest = max(now, latest)
        else:
            row.note = f"as of {latest:%b %d}"
        base = _week_base(s, latest, sessions)
        row.w1 = None if base is None else (q.last - base) * 100
        return row
    row.note = f"as of {pd.Timestamp(q.asof):%b %d}"
    s = _closes(daily, q.key)
    base = _week_base(s, s.index[-1], sessions) if s is not None else None
    if base:
        row.w1 = q.last - base if q.unit == "pts" else (q.last / base - 1) * 100
    return row


def rates(daily: dict, fred: dict, sessions: pd.DatetimeIndex) -> tuple[Row | None, dict]:
    """(10Y signal, {2Y level and move, 2s10s}). 10Y: live ^TNX, else FRED. 2Y: FRED. 2s10s: FRED on one shared date."""
    s10, note = _closes(daily, "^TNX"), "^TNX"
    d10 = _clean(fred["DGS10"]) if "DGS10" in fred else pd.Series(dtype=float)
    d2 = _clean(fred["DGS2"]) if "DGS2" in fred else pd.Series(dtype=float)
    if s10 is None and len(d10) >= 2:
        s10, note = d10, "FRED"
    row = None
    if s10 is not None:
        last, d1 = float(s10.iloc[-1]), (float(s10.iloc[-1]) - float(s10.iloc[-2])) * 100
        if not ses.one_day_ok(s10):
            d1 = float("nan")
        base = _week_base(s10, s10.index[-1], sessions)
        row = Row("10Y", "10Y yield", f"{last:.2f}%", "WATCH" if round(abs(d1), 1) > WATCH_BP else "neutral", d1,
                  None if base is None else (last - base) * 100, "bp", note=f"{note}, {s10.index[-1]:%b %d}")
    extra: dict = {}
    if len(d2) >= 2:
        extra["y2"] = {"level": float(d2.iloc[-1]), "d1": float(d2.iloc[-1] - d2.iloc[-2]) * 100, "date": d2.index[-1]}
    both = pd.concat([d10, d2], axis=1, join="inner").dropna() if len(d10) and len(d2) else pd.DataFrame()
    if len(both):
        curve = (both.iloc[:, 0] - both.iloc[:, 1]) * 100
        extra["curve"] = {"bp": float(curve.iloc[-1]), "date": curve.index[-1],
                          "d1": float(curve.iloc[-1] - curve.iloc[-2]) if len(curve) >= 2 else None}
    return row, extra


def breadth(daily: dict) -> dict | None:
    """1-day and 1-week % moves for RSP, SPY, IWM and QQQ, compared only on dates all four traded."""
    got = {t: _closes(daily, t) for t in BREADTH}
    if any(s is None or not ses.one_day_ok(s) for s in got.values()):
        return None
    px = pd.DataFrame(got).dropna()
    if len(px) < WEEK + 1:
        return None
    d1 = {t: float(px[t].iloc[-1] / px[t].iloc[-2] - 1) * 100 for t in BREADTH}
    w1 = {t: float(px[t].iloc[-1] / px[t].iloc[-1 - WEEK] - 1) * 100 for t in BREADTH}

    def leader(m: dict) -> str:
        gap = round(m["RSP"], 2) - round(m["SPY"], 2)
        return "tied" if abs(gap) < 0.005 else "RSP leading" if gap > 0 else "SPY leading"

    gap = round(d1["QQQ"] - d1["SPY"], 2)
    return {"d1": d1, "w1": w1, "lead_d1": leader(d1), "lead_w1": leader(w1), "tech_gap": gap,
            "tech": "tech leading" if gap > 0 else "tech lagging" if gap < 0 else "tech in line",
            "date": px.index[-1], "week_from": px.index[-1 - WEEK]}


def one_line(tone: str, rows: list[Row], b: dict | None) -> str:
    """The read at the top, built only from the numbers shown below it."""
    votes = [r for r in rows if r.key != "10Y"]
    by = {r.key: r for r in rows}
    on, off = sum(r.label == "risk-on" for r in votes), sum(r.label == "risk-off" for r in votes)
    if not votes:
        head = "No signal data right now"
    elif tone == "Mixed":
        head = f"Mixed: {on} risk-on and {off} risk-off out of {len(votes)} voting signals"
    else:
        same = on if tone == "Risk-on" else off
        head = f"{tone} across the board" if same == len(votes) == 5 else f"{tone} ({same} of {len(votes)} voting signals)"
    if b:
        head += f", {b['tech']}"
    ten = by.get("10Y")
    if ten is not None and pd.notna(ten.d1):
        move = f"10Y {ten.d1:+.0f}bp to {ten.level}"
        head += (f", {'but' if tone == 'Risk-on' else 'and'} {move} is the thing to watch" if ten.label == "WATCH"
                 else f", {move}")
    hy = by.get("BAMLH0A0HYM2")
    tail = ""
    if hy is not None and hy.w1 is not None:
        day, week = round(hy.d1, 1), round(hy.w1, 1)
        if day < 0 < week:
            tail = "HY still wider on the 1-week" + (", so this looks like a bounce" if tone == "Risk-on" else "")
        elif week < 0 < day:
            tail = "HY still tighter on the 1-week" + (", so this looks like a pullback" if tone == "Risk-off" else "")
        elif day > 0 and week > 0:
            tail = "HY wider on both the 1-day and 1-week" + (", so credit isn't confirming" if tone == "Risk-on" else "")
        elif day < 0 and week < 0:
            tail = "HY tighter on both the 1-day and 1-week" + (", so credit confirms" if tone == "Risk-on" else
                                                               ", so credit isn't confirming" if tone == "Risk-off" else "")
        if tail and hy.d1_label != "1D":                            # don't call a longer gap a 1-day move
            tail = tail.replace("the 1-day and 1-week", f"the move since {hy.d1_label[6:]} and the 1-week")
    flips = [r.name for r in rows if r.reversal and r.key != "BAMLH0A0HYM2"]
    if not tail and flips:
        tail = "moving against the 1-week trend: " + ", ".join(flips)
    return head + (f"; {tail}" if tail else "") + "."


def build(tone: dict, levels: dict[str, str], daily: dict, fred: dict) -> dict:
    """Everything the Market mood section shows. `levels` = {signal key: formatted level}."""
    spy = _closes(daily, "SPY")
    sessions = spy.index if spy is not None else pd.DatetimeIndex([])
    rows = [_signal(n, v, q, levels.get(q.key, ""), daily, fred, sessions) for n, v, q in tone["votes"]]
    ten, extra = rates(daily, fred, sessions)
    if ten is not None:
        rows.append(ten)
    b = breadth(daily)
    return {"rows": rows, **extra, "breadth": b, "read": one_line(tone["label"], rows, b)}


# ---------------------------------------------------------------------------------------- plain-English reasons
# Smallest move that counts as a vote. Must match briefing.risk_tone (checked in tests/test_mood.py).
VOTE_MIN = {"ES=F": 0.25, "^VIX": 0.5, "BAMLH0A0HYM2": 3.0, "HG=F": 0.5, "USDJPY=X": 0.3}
_WHY = {
    "ES=F": ("Investors are buying US stocks.", "Investors are selling US stocks."),
    "^VIX": ("Investors are paying more for protection against a stock drop, which signals fear.",
             "Investors are paying less for protection against a stock drop, so fear is easing."),
    "BAMLH0A0HYM2": ("Lenders want more extra yield to hold junk bonds, so they're more worried about defaults.",
                     "Lenders want less extra yield to hold junk bonds, so they're less worried about defaults."),
    "HG=F": ("Copper is often read as a bet on stronger global growth.",
             "Copper is often read as a sign of weaker global growth."),
    "USDJPY=X": ("The yen is weaker, so investors aren't seeking it out as a safe place to park money.",
                 "The yen is stronger, so money is moving into it as a safe place to park money."),
}


def why(r: Row) -> str:
    """One plain-English line on why a signal votes the way it does."""
    move = fmt(r.d1, r.unit)
    if pd.isna(r.d1):
        return "The previous close is missing, so there's no 1-day move to judge."
    if r.key == "10Y":
        if r.label == "WATCH":
            return (f"Moved {move}, more than ±{WATCH_BP:.0f} bp. That's big enough to move stocks, but it can come from "
                    "stronger growth or from rate worries, so it isn't counted as risk-on or risk-off.")
        return f"Moved {move}, within ±{WATCH_BP:.0f} bp, so it's a normal day for yields. Rates never vote."
    if r.key not in _WHY:
        return ""
    if r.label == "neutral":
        floor = VOTE_MIN[r.key]
        unit = {"%": "%", "bp": " bp", "pts": " pts"}[r.unit]
        return f"Moved {move}, less than the ±{floor:g}{unit} needed to count, so it's neutral."
    up, down = _WHY[r.key]
    when = "" if r.d1_label == "1D" else " " + r.d1_label[0].lower() + r.d1_label[1:]       # e.g. "since Nov 30"
    return f"{'Up' if r.d1 > 0 else 'Down'} {move.lstrip('+-')}{when}. " + (up if r.d1 > 0 else down)


def breadth_reads(b: dict) -> dict[str, str]:
    """What each breadth comparison means, in plain English."""
    def cmp(gap: float) -> int:
        return 0 if abs(round(gap, 2)) < 0.005 else (1 if gap > 0 else -1)
    when = f"on {b['date']:%b %d}" if b.get("date") is not None else "in the last session"
    out = {}
    e1, ew = cmp(b["d1"]["RSP"] - b["d1"]["SPY"]), cmp(b["w1"]["RSP"] - b["w1"]["SPY"])
    out["RSP"] = {1: f"The average stock is beating the biggest companies {when}, so the move is broad.",
                  -1: f"The biggest companies are doing most of the work {when}, so the move is narrow.",
                  0: f"The average stock and the biggest companies are moving together {when}."}[e1]
    if e1 and ew and e1 != ew:
        out["RSP"] += " That's the opposite of the past week."
    gap = b["d1"]["IWM"] - b["d1"]["SPY"]
    s1 = 0 if abs(gap) < 0.10 else cmp(gap)                         # under 0.1 point apart counts as together
    out["IWM"] = {1: f"Small caps are beating the S&P {when}.", -1: f"Small caps are lagging the S&P {when}.",
                  0: f"Small caps are moving with the S&P {when}."}[s1] + (
        " Smaller companies borrow more and rely more on the US economy, so they tend to lead when investors expect "
        "growth and lower rates.")
    out["QQQ"] = {"tech leading": f"Money is favoring tech and other Nasdaq growth names over the broader market {when}.",
                  "tech lagging": f"Money is moving away from tech and other Nasdaq growth names {when}.",
                  "tech in line": f"Tech is moving with the broader market {when}."}[b["tech"]]
    return out
