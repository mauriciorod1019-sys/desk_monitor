"""Where money rotated: sector ETFs, factor pairs and cross-asset moves from daily closes."""
from __future__ import annotations

import math

import pandas as pd

from analytics import sessions

# (label, long leg, short leg). Spread = long % change minus short % change.
FACTOR_PAIRS = [
    ("Growth vs value", "IVW", "IVE"),
    ("Small vs large caps", "IWM", "SPY"),
    ("High beta vs low vol", "SPHB", "SPLV"),
    ("Cyclicals vs defensives", "XLY", "XLP"),
    ("Equal weight vs cap weight", "RSP", "SPY"),
    ("Semis vs S&P", "SMH", "SPY"),
]
CROSS_ASSET = {"SPY": "Stocks (SPY)", "TLT": "Long bonds (TLT)", "HYG": "High yield (HYG)",
               "GLD": "Gold (GLD)", "UUP": "Dollar (UUP)", "USO": "Oil (USO)", "IBIT": "Bitcoin (IBIT)"}

TICKERS = tuple(dict.fromkeys([t for _, a, b in FACTOR_PAIRS for t in (a, b)] + list(CROSS_ASSET)))


def pct_change(df: pd.DataFrame | None, days: int = 1) -> float:
    """Percent change of the last close vs `days` sessions earlier; NaN if not enough data."""
    if df is None or "Close" not in df or len(df["Close"].dropna()) <= days:
        return math.nan
    if days == 1:
        return sessions.day_change(df["Close"])
    c = df["Close"].dropna()
    return float((c.iloc[-1] / c.iloc[-1 - days] - 1) * 100)


def rotation(px: dict, sectors: dict[str, str]) -> dict:
    """{sectors: [(ticker, name, 1d%, 5d%)] best->worst, factors: [(label, spread 1d, long, short)],
    cross: [(label, 1d%)]}. Rows with no data are dropped."""
    sec = [(t, n, pct_change(px.get(t)), pct_change(px.get(t), 5)) for t, n in sectors.items()]
    sec = sorted([r for r in sec if not math.isnan(r[2])], key=lambda r: r[2], reverse=True)
    fac = []
    for label, a, b in FACTOR_PAIRS:
        s = pct_change(px.get(a)) - pct_change(px.get(b))
        if not math.isnan(s):
            fac.append((label, s, a, b))
    cross = [(lbl, pct_change(px.get(t))) for t, lbl in CROSS_ASSET.items()]
    return {"sectors": sec, "factors": fac, "cross": [r for r in cross if not math.isnan(r[1])]}


def markdown(r: dict) -> list[str]:
    """Markdown lines for the export."""
    out = ["## Rotation", ""]
    if r["sectors"]:
        lead, lag = r["sectors"][0], r["sectors"][-1]
        out += [f"Leader: {lead[1]} ({lead[0]}) {lead[2]:+.2f}% · Laggard: {lag[1]} ({lag[0]}) {lag[2]:+.2f}% · "
                f"spread {lead[2] - lag[2]:.2f} pts", "",
                "| Sector | ETF | 1D | 5D |", "|---|---|---|---|",
                *[f"| {n} | {t} | {d1:+.2f}% | {d5:+.2f}% |" for t, n, d1, d5 in r["sectors"]], ""]
    if r["factors"]:
        out += ["| Factor | 1D spread | Pair |", "|---|---|---|",
                *[f"| {lbl} | {s:+.2f} pts | {a} − {b} |" for lbl, s, a, b in r["factors"]], ""]
    if r["cross"]:
        out += ["| Cross-asset | 1D |", "|---|---|", *[f"| {lbl} | {p:+.2f}% |" for lbl, p in r["cross"]], ""]
    if len(out) == 2:
        out.append("No rotation data available.")
    return out
