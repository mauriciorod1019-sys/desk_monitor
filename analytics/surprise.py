"""Macro surprise scores: did the data beat or miss what economists expected?

For every released event: surprise = Actual - Expected, scaled by how much that number normally moves
(|Expected - Last|, floored at 10% of |Expected|), then squashed with tanh into -1..+1.
Events where a higher print is BAD news (unemployment, jobless claims) have their sign flipped,
so +1 always means "good news for the currency": stronger activity, or hotter inflation (which makes the central
bank more hawkish). Inflation releases are labelled Hotter/Cooler rather than Beat/Miss to keep that clear.
Averaging the recent scores by region - weighted by how much each release typically moves front-end rates
(config.SURPRISE_WEIGHTS: CPI and payrolls count ~3x a minor survey) - gives a mini Citi-style Economic Surprise Index.

"Expected" is the economists' consensus forecast published with Yahoo Finance's economic calendar, so this IS a
consensus surprise measure. Caveats: coverage is only the releases in that calendar, the scale is our own
(not Citi's), and the index is an average of recent releases rather than Citi's exponentially-decayed 3-month window.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import config
from sources import to_number


def _col(df: pd.DataFrame, *names: str) -> str | None:
    norm = {c.lower().replace(" ", "").replace("_", ""): c for c in df.columns}
    return next((norm[n] for n in names if n in norm), None)


def inverse(event: str) -> bool:
    e = str(event).lower()
    return any(k in e for k in config.SURPRISE_INVERSE)


INFLATION_WORDS = ("cpi", "ppi", "pce", "inflation", "price index", "hicp")


def is_inflation(event: str) -> bool:
    e = str(event).lower()
    return any(k in e for k in INFLATION_WORDS)


def score_row(actual: float, expected: float, last: float, inv: bool) -> float:
    if not (np.isfinite(actual) and np.isfinite(expected)):
        return np.nan
    scale = max(abs(expected - last) if np.isfinite(last) else 0.0, 0.1 * abs(expected), 0.05)
    s = float(np.tanh((actual - expected) / scale))
    return -s if inv else s


def score_calendar(cal: pd.DataFrame) -> pd.DataFrame:
    """Add actual/expected/last numbers, surprise score (-1..1) and a Beat/Miss/In line verdict."""
    if cal is None or len(cal) == 0:
        return pd.DataFrame()
    df = cal.copy()
    ev, rg = _col(df, "event"), _col(df, "region", "country")
    a, e, l = _col(df, "actual"), _col(df, "expected", "forecast", "consensus"), _col(df, "last", "previous", "prior")
    tm = _col(df, "eventtime", "time", "date")
    out = pd.DataFrame({"event": df[ev] if ev else "", "region": df[rg].astype(str).str.upper() if rg else "",
                        "time": pd.to_datetime(df[tm], errors="coerce") if tm else pd.NaT,
                        "actual": df[a].map(to_number) if a else np.nan,
                        "expected": df[e].map(to_number) if e else np.nan,
                        "last": df[l].map(to_number) if l else np.nan})
    if hasattr(out["time"].dt, "tz") and out["time"].dt.tz is not None:
        out["time"] = out["time"].dt.tz_convert("America/New_York").dt.tz_localize(None)
    out["inverse"] = out["event"].map(inverse)
    out["surprise"] = [score_row(r.actual, r.expected, r.last, r.inverse) for r in out.itertuples()]
    infl = out["event"].map(is_inflation)
    out["kind"] = np.where(infl, "Inflation", "Activity")
    out["verdict"] = np.select([(out["surprise"] > 0.2) & infl, (out["surprise"] < -0.2) & infl,
                                out["surprise"] > 0.2, out["surprise"] < -0.2, out["surprise"].notna()],
                               ["Hotter", "Cooler", "Beat", "Miss", "In line"], "")
    return out


def weight(event: str) -> float:
    e = str(event).lower()
    return next((w for k, w in config.SURPRISE_WEIGHTS if k in e), 1.0)


def region_index(scored: pd.DataFrame) -> pd.DataFrame:
    """Market-impact-weighted average surprise per region (released events only) -> region, ccy, score, n, beats, misses."""
    d = scored.dropna(subset=["surprise"]) if len(scored) else scored
    if d is None or d.empty:
        return pd.DataFrame(columns=["region", "ccy", "score", "n", "beats", "misses"])
    d = d.assign(w=d["event"].map(weight))
    g = d.groupby("region")
    wsum = (d["surprise"] * d["w"]).groupby(d["region"]).sum() / d["w"].groupby(d["region"]).sum()
    out = pd.DataFrame({"score": wsum,
                        "n": g.size(),
                        "beats": g["surprise"].apply(lambda s: (s > 0.2).sum()),
                        "misses": g["surprise"].apply(lambda s: (s < -0.2).sum())}).reset_index()
    out["ccy"] = out["region"].map(config.SURPRISE_REGION_CCY)
    return out.sort_values("score", ascending=False)


def by_currency(idx: pd.DataFrame) -> dict[str, float]:
    if idx is None or idx.empty:
        return {}
    d = idx.dropna(subset=["ccy"])
    return d.groupby("ccy")["score"].mean().to_dict()

