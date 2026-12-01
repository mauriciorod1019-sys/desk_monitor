"""Seasonality: average return by calendar month, and how often that month finished higher."""
from __future__ import annotations

import numpy as np
import pandas as pd

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def monthly_returns(close: pd.Series, invert: bool = False) -> pd.DataFrame:
    """Year x month table of % returns. `invert` expresses USDxxx pairs as the currency vs USD."""
    s = close.dropna()
    s = 1 / s if invert else s
    s = s.resample("ME").last()
    r = s.pct_change().dropna() * 100
    df = pd.DataFrame({"year": r.index.year, "month": r.index.month, "ret": r.values})
    return df.pivot(index="year", columns="month", values="ret").reindex(columns=range(1, 13))


def profile(table: pd.DataFrame, years: int | None = 10) -> pd.DataFrame:
    """Per month: mean return, % of years up, sample size - over the last `years` completed observations."""
    t = table if years is None else table.iloc[-years - 1:]
    rows = []
    for m in range(1, 13):
        col = t[m].dropna()
        if years is not None:
            col = col.iloc[-years:]
        rows.append({"month": MONTHS[m - 1], "mean": col.mean(), "median": col.median(),
                     "hit_up": (col > 0).mean() * 100 if len(col) else np.nan, "n": len(col)})
    return pd.DataFrame(rows).set_index("month")


def heatmap(closes: dict[str, tuple[pd.Series, bool]], years: int | None = 10) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Assets x months of mean return and hit rate."""
    means, hits = {}, {}
    for label, (s, inv) in closes.items():
        p = profile(monthly_returns(s, inv), years)
        means[label], hits[label] = p["mean"], p["hit_up"]
    return pd.DataFrame(means).T[MONTHS], pd.DataFrame(hits).T[MONTHS]


def current_month_bias(close: pd.Series, invert: bool = False, years: int = 10,
                       month: int | None = None) -> tuple[float, float, int]:
    """(mean %, hit-rate %, n) for the given/current calendar month."""
    month = month or pd.Timestamp.today().month
    p = profile(monthly_returns(close, invert), years).iloc[month - 1]
    return float(p["mean"]), float(p["hit_up"]), int(p["n"])
