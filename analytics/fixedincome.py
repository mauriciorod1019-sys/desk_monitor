"""Fixed-income desk analytics: credit-spread context, curve structure, real-rate decomposition, funding spreads.

All inputs are plain pandas Series of percent yields (FRED convention: 4.12 = 4.12%); outputs are in basis points
where a trader would quote them in bp.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

YEAR = 252


# ---------------------------------------------------------------- credit
def context(s: pd.Series, years: tuple[int, ...] = (1, 3)) -> dict:
    """Where the latest value sits vs its own history: z-score and percentile rank per lookback, plus changes.
    z = (last - mean) / std over the window; percentile = share of window observations below the last value."""
    s = pd.Series(s).dropna()
    out = {"last": float(s.iloc[-1]) if len(s) else np.nan, "asof": s.index[-1] if len(s) else None}
    for k, days in (("1d", 1), ("1w", 5), ("1m", 21)):
        out[f"chg_{k}"] = float(s.iloc[-1] - s.iloc[-1 - days]) if len(s) > days else np.nan
    for y in years:
        w = s.iloc[-YEAR * y:]
        full = len(s) >= YEAR * y * 0.9                     # flag when we don't really have that much history
        sd = w.std()
        out[f"z{y}y"] = float((w.iloc[-1] - w.mean()) / sd) if len(w) > 20 and sd > 0 else np.nan
        out[f"pct{y}y"] = float((w < w.iloc[-1]).mean() * 100) if len(w) > 20 else np.nan
        out[f"full{y}y"] = full
    return out


def ratio(a: pd.Series, b: pd.Series) -> pd.Series:
    """Price ratio (e.g. HYG / LQD): rising = high yield outperforming investment grade = risk appetite."""
    df = pd.concat([a, b], axis=1, keys=["a", "b"]).dropna()
    return (df["a"] / df["b"]).rename("ratio")


def credit_regime(z: float) -> str:
    if not np.isfinite(z):
        return "n/a"
    return "Very tight" if z < -1.5 else "Tight" if z < -0.5 else "Normal" if z < 0.5 else "Wide" if z < 1.5 else "Stressed"


# ---------------------------------------------------------------- curve structure
def curve_structure(y2: pd.Series, y5: pd.Series, y10: pd.Series, y30: pd.Series | None = None) -> pd.DataFrame:
    """2s10s, 5s30s and the 2s5s10s butterfly, all in bp.
    Butterfly = 2*5Y - 2Y - 10Y: positive = the 5Y 'belly' is cheap (high) vs the wings, negative = rich."""
    cols = {"2Y": y2, "5Y": y5, "10Y": y10}
    if y30 is not None:
        cols["30Y"] = y30
    df = pd.concat(cols, axis=1, sort=True).ffill().dropna(subset=["2Y", "5Y", "10Y"])
    out = pd.DataFrame(index=df.index)
    out["2s10s"] = (df["10Y"] - df["2Y"]) * 100
    if "30Y" in df:
        out["5s30s"] = (df["30Y"] - df["5Y"]) * 100
    out["2s5s10s"] = (2 * df["5Y"] - df["2Y"] - df["10Y"]) * 100
    return out


def curve_label(slope_chg_bp: float, front_chg_bp: float, back_chg_bp: float) -> str:
    """Name a curve move the way a rates desk would (bull/bear x steepener/flattener)."""
    if not all(np.isfinite([slope_chg_bp, front_chg_bp, back_chg_bp])) or abs(slope_chg_bp) < 0.5:
        return "parallel"
    bull = (front_chg_bp + back_chg_bp) / 2 < 0                    # yields falling = prices up = "bull"
    return f"{'bull' if bull else 'bear'} {'steepener' if slope_chg_bp > 0 else 'flattener'}"


# ---------------------------------------------------------------- real rates
def real_decomposition(nominal: pd.Series, real: pd.Series, windows: dict[str, int] | None = None) -> pd.DataFrame:
    """Split the change in a nominal yield into real yield (TIPS) and breakeven inflation (nominal - real).
    It's an identity, so the two parts always add up exactly to the nominal move."""
    windows = windows or {"1 day": 1, "1 week": 5, "1 month": 21, "3 months": 63}
    df = pd.concat([nominal, real], axis=1, keys=["nom", "real"]).dropna()
    df["be"] = df["nom"] - df["real"]
    rows = []
    for name, d in windows.items():
        if len(df) <= d:
            continue
        ch = (df.iloc[-1] - df.iloc[-1 - d]) * 100
        share = ch["real"] / ch["nom"] * 100 if abs(ch["nom"]) >= 0.5 else np.nan
        rows.append({"window": name, "nominal_bp": ch["nom"], "real_bp": ch["real"], "breakeven_bp": ch["be"],
                     "real_share_pct": share, "driver": "too small to call" if not np.isfinite(share) else
                     ("real yields" if abs(ch["real"]) >= abs(ch["be"]) else "inflation expectations")})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- funding
def funding_spreads(sofr: pd.Series, effr: pd.Series, iorb: pd.Series | None = None) -> pd.DataFrame:
    """SOFR - EFFR and SOFR - IORB in bp. SOFR is secured (repo) overnight funding; EFFR unsecured fed funds;
    IORB the rate the Fed pays banks on reserves. Repo printing above IORB = collateral/cash is scarce."""
    cols = {"SOFR": sofr, "EFFR": effr}
    if iorb is not None:
        cols["IORB"] = iorb
    df = pd.concat(cols, axis=1, sort=True)
    df[["EFFR"] + (["IORB"] if "IORB" in df else [])] = df[["EFFR"] + (["IORB"] if "IORB" in df else [])].ffill()
    df = df.dropna(subset=["SOFR", "EFFR"])
    out = pd.DataFrame(index=df.index)
    out["SOFR-EFFR"] = (df["SOFR"] - df["EFFR"]) * 100
    if "IORB" in df:
        out["SOFR-IORB"] = (df["SOFR"] - df["IORB"]) * 100
    out["quarter_end"] = is_quarter_end_window(out.index)
    return out


def is_quarter_end_window(idx: pd.DatetimeIndex, days: int = 3) -> np.ndarray:
    """True for the last `days` business days of a quarter and the first business day after (balance-sheet dates)."""
    idx = pd.DatetimeIndex(idx)
    qe = (idx + pd.offsets.QuarterEnd(0)).normalize()
    bdays_left = np.array([np.busday_count(d.date(), q.date()) for d, q in zip(idx, qe)])
    qs = idx.to_period("Q").start_time
    first_after = np.array([np.busday_count(q.date(), d.date()) == 0 for d, q in zip(idx, qs)])
    return (bdays_left < days) | first_after


def funding_flag(f: pd.DataFrame) -> tuple[str, str]:
    """(level, message) for the latest funding print."""
    if f.empty:
        return "n/a", "No funding data."
    last = f.iloc[-1]
    vs_iorb = last.get("SOFR-IORB", np.nan)
    vs_effr = last["SOFR-EFFR"]
    base = f["SOFR-EFFR"].iloc[-60:].median()
    if np.isfinite(vs_iorb) and vs_iorb >= 5:
        return "stress", (f"SOFR is {vs_iorb:+.0f}bp over IORB: repo is trading above what the Fed pays on reserves - "
                          "cash is scarce. Watch the Standing Repo Facility usage and quarter-end.")
    if vs_effr - base >= 5:
        return "elevated", (f"SOFR-EFFR {vs_effr:+.0f}bp is {vs_effr - base:+.0f}bp above its 3-month norm - secured "
                            "funding is tightening" + (" (quarter-end window - partly seasonal)." if last["quarter_end"]
                                                       else "."))
    return "normal", f"SOFR-EFFR {vs_effr:+.0f}bp, in line with its recent norm ({base:+.0f}bp) - funding is calm."
