"""Helpers for prediction-market ladders ("Above 2.8% / Above 3.0% / ...") and Fed-decision markets."""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

_NUM = re.compile(r"(-?\d+(?:\.\d+)?)\s*(%|K|k|bps)?")


def threshold(outcome: str) -> float | None:
    """'Above 3.75%' -> 3.75; '150K or more' -> 150. None if the outcome isn't a numeric threshold."""
    o = str(outcome)
    if not re.search(r"above|over|more than|at least|>|or more|higher", o, re.I):
        return None
    m = _NUM.search(o)
    return float(m.group(1)) if m else None


def events(df: pd.DataFrame, series: str) -> list[pd.DataFrame]:
    """Open events of a series, nearest close first, each sorted for display."""
    d = df[df["series"] == series]
    out = []
    for _, g in sorted(d.groupby("event"), key=lambda kv: kv[1]["close_time"].min()):
        g = g.copy()
        g["thr"] = g["outcome"].map(threshold)
        g = g.sort_values("thr") if g["thr"].notna().all() else g.sort_values("prob", ascending=False)
        out.append(g)
    return out


def implied_median(g: pd.DataFrame) -> float | None:
    """For an 'above X' ladder, the value where P(above) crosses 50% (linear interpolation)."""
    if "thr" not in g or g["thr"].isna().any() or len(g) < 2:
        return None
    x, p = g["thr"].to_numpy(float), g["prob"].to_numpy(float)
    if not np.isfinite(p).all():
        return None
    for i in range(len(x) - 1):
        if (p[i] - 0.5) * (p[i + 1] - 0.5) <= 0 and p[i] != p[i + 1]:
            return float(x[i] + (0.5 - p[i]) * (x[i + 1] - x[i]) / (p[i + 1] - p[i]))
    return None


def fed_decision(g: pd.DataFrame) -> dict[str, float]:
    """Collapse decision outcomes into cut / hold / hike probabilities (normalized to sum to 1)."""
    out = {"cut": 0.0, "hold": 0.0, "hike": 0.0}
    for o, p in zip(g["outcome"], g["prob"]):
        if not np.isfinite(p):
            continue
        k = "cut" if re.search(r"cut|lower|decrease", str(o), re.I) else \
            "hike" if re.search(r"hike|raise|increase", str(o), re.I) else "hold"
        out[k] += p
    tot = sum(out.values())
    return {k: v / tot for k, v in out.items()} if tot else out
