"""Macro indicators from FRED: transform raw series into the headline number people quote."""
from __future__ import annotations

import numpy as np
import pandas as pd

STALE_DAYS = {"D": 10, "W": 21, "M": 75, "Q": 150}


def _freq(s: pd.Series) -> str:
    gap = s.index.to_series().diff().dt.days.median()
    return "D" if gap <= 3 else "W" if gap <= 8 else "M" if gap <= 35 else "Q"


def lagged(s: pd.Series, periods: int, freq: str) -> pd.Series:
    """The value `periods` months ("M") or quarters ("Q") earlier, matched by calendar so a month that was never
    published (e.g. October 2025 CPI) gives NaN instead of quietly comparing with the wrong month."""
    if freq not in ("M", "Q"):
        return s.shift(periods)
    p = pd.PeriodIndex(s.index, freq=freq)
    old = pd.Series(s.to_numpy(), index=p)
    old = old[~old.index.duplicated(keep="last")]
    return pd.Series(old.reindex(p - periods).to_numpy(), index=s.index)


def transform(s: pd.Series, how: str) -> pd.Series:
    s = s.dropna()
    f = _freq(s)
    yoy_lag = {"D": 252, "W": 52, "M": 12, "Q": 4}[f]
    if how == "yoy":
        return (s / lagged(s, yoy_lag, f) - 1) * 100
    if how == "yoy4":
        return (s / lagged(s, 4, f) - 1) * 100
    if how == "mom":
        return (s / lagged(s, 1, f) - 1) * 100
    if how == "diff":
        return s - lagged(s, 1, f)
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
    prev_note = ""
    if f in ("M", "Q") and (pd.Period(t.index[-1], f) - pd.Period(t.index[-2], f)).n != 1:
        prev_note = f" ({period_label(t.index[-2], f)})"          # the period in between has no valid figure
    age = (pd.Timestamp.today() - t.index[-1]).days
    stale = age > STALE_DAYS[f] + (30 if f in "MQ" else 0)
    discontinued = age > 200
    return {"value": float(t.iloc[-1]), "prev": float(t.iloc[-2]), "change": float(t.iloc[-1] - t.iloc[-2]),
            "prev_note": prev_note, "period": t.index[-1], "hist": t.iloc[-n_hist:].tolist(), "hist_dates": list(t.index[-n_hist:]),
            "freq": f, "stale": stale, "discontinued": discontinued, "yr_ago": float(t.iloc[-13]) if len(t) > 13 else np.nan}


def period_label(ts: pd.Timestamp, freq: str) -> str:
    if freq == "Q":
        return f"Q{(ts.month - 1) // 3 + 1} {ts.year}"
    if freq in ("D", "W"):
        return f"{ts:%b %d, %Y}"
    return f"{ts:%b %Y}"
