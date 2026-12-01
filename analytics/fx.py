"""Currency strength: each currency scored against the other seven majors."""
from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd

import config

HORIZONS = {"1H": 1, "4H": 4, "1D": 24, "5D": 120}       # in hourly bars
HORIZON_WEIGHTS = {"1H": 0.10, "4H": 0.20, "1D": 0.35, "5D": 0.35}


def pairs() -> list[tuple[str, str, str]]:
    """All 28 pairs in market convention (base has higher priority in config.CCYS). -> (ticker, base, quote)."""
    out = []
    for a, b in combinations(config.CCYS, 2):           # CCYS is already in priority order
        out.append((f"{a}{b}=X", a, b))
    return out


def pair_tickers() -> tuple[str, ...]:
    return tuple(t for t, _, _ in pairs())


def _pct(s: pd.Series, n: int) -> float:
    s = s.dropna()
    return float((s.iloc[-1] / s.iloc[-1 - n] - 1) * 100) if len(s) > n else np.nan


def strength(hourly: pd.DataFrame) -> pd.DataFrame:
    """Per currency: average % move vs the other 7 at each horizon, a composite z-score and a 0-100 score.

    A currency's move against a pair is +pair change when it is the base, -pair change when it is the quote.
    The composite standardizes each horizon across currencies (so 5D doesn't swamp 1H) and weights them.
    """
    moves = {c: {h: [] for h in HORIZONS} for c in config.CCYS}
    for t, base, quote in pairs():
        if t not in hourly:
            continue
        for h, n in HORIZONS.items():
            ch = _pct(hourly[t], n)
            if np.isfinite(ch):
                moves[base][h].append(ch)
                moves[quote][h].append(-ch)
    df = pd.DataFrame({c: {h: np.mean(v) if v else np.nan for h, v in hz.items()} for c, hz in moves.items()}).T
    z = (df - df.mean()) / df.std(ddof=0).replace(0, np.nan)
    comp = sum(z[h].fillna(0) * w for h, w in HORIZON_WEIGHTS.items())
    df["composite"] = comp
    df["score"] = (50 + 12 * comp).clip(0, 100).round(0)
    df["label"] = np.where(df["score"] >= 55, "STRONG", np.where(df["score"] <= 45, "WEAK", "NEUTRAL"))
    df["name"] = [config.CCY_NAMES[c] for c in df.index]
    return df.sort_values("score", ascending=False)


def strength_paths(hourly: pd.DataFrame, hours: int = 120) -> pd.DataFrame:
    """Cumulative average log-move of each currency vs the others over the last `hours` (sparklines)."""
    h = hourly.iloc[-hours - 1:]
    lr = np.log(h).diff().iloc[1:]
    paths = {c: [] for c in config.CCYS}
    for t, base, quote in pairs():
        if t in lr:
            paths[base].append(lr[t])
            paths[quote].append(-lr[t])
    return pd.DataFrame({c: pd.concat(v, axis=1).mean(axis=1).cumsum() * 100 for c, v in paths.items() if v})


def pair_matrix(hourly: pd.DataFrame, scores: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Row currency vs column currency: score gap and actual 1-day % move of row/col."""
    ccys = list(scores.index)
    gap = pd.DataFrame(index=ccys, columns=ccys, dtype=float)
    move = pd.DataFrame(index=ccys, columns=ccys, dtype=float)
    for t, base, quote in pairs():
        if t not in hourly:
            continue
        ch = _pct(hourly[t], 24)
        move.loc[base, quote], move.loc[quote, base] = ch, -ch
    for a in ccys:
        for b in ccys:
            if a != b:
                gap.loc[a, b] = scores[a] - scores[b]
    return gap, move
