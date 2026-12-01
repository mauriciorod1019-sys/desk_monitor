"""Macro indicators from FRED: transform raw series into the headline number people quote."""
from __future__ import annotations

import numpy as np
import pandas as pd

STALE_DAYS = {"D": 10, "W": 21, "M": 75, "Q": 150}


def _freq(s: pd.Series) -> str:
    gap = s.index.to_series().diff().dt.days.median()
    return "D" if gap <= 3 else "W" if gap <= 8 else "M" if gap <= 35 else "Q"


def transform(s: pd.Series, how: str) -> pd.Series:
    s = s.dropna()
    f = _freq(s)
    yoy_lag = {"D": 252, "W": 52, "M": 12, "Q": 4}[f]
    if how == "yoy":
        return (s / s.shift(yoy_lag) - 1) * 100
    if how == "yoy4":
        return (s / s.shift(4) - 1) * 100
    if how == "mom":
        return (s / s.shift(1) - 1) * 100
    if how == "diff":
        return s.diff()
    if how == "level_k":
        return s / 1000
    return s


def indicator(series: pd.Series | None, how: str, n_hist: int = 12) -> dict | None:
    if series is None or series.dropna().empty:
        return None
    raw = series.dropna()
    t = transform(raw, how).dropna()
    regular = raw.index.to_series().diff().dropna().nunique() <= 1      # avoids pandas' deprecated inferred_freq
    if not regular and _freq(raw) == "D":
        t = t.resample("ME").last().dropna()          # daily series: show month-end history
    if len(t) < 2:
        return None
    f = _freq(raw)
    age = (pd.Timestamp.today() - t.index[-1]).days
    stale = age > STALE_DAYS[f] + (30 if f in "MQ" else 0)
    discontinued = age > 200
    return {"value": float(t.iloc[-1]), "prev": float(t.iloc[-2]), "change": float(t.iloc[-1] - t.iloc[-2]),
            "period": t.index[-1], "hist": t.iloc[-n_hist:].tolist(), "hist_dates": list(t.index[-n_hist:]),
            "freq": f, "stale": stale, "discontinued": discontinued, "yr_ago": float(t.iloc[-13]) if len(t) > 13 else np.nan}


def period_label(ts: pd.Timestamp, freq: str) -> str:
    if freq == "Q":
        return f"Q{(ts.month - 1) // 3 + 1} {ts.year}"
    if freq in ("D", "W"):
        return f"{ts:%b %d, %Y}"
    return f"{ts:%b %Y}"
