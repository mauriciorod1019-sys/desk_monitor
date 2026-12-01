"""3-state cross-asset regime: Risk-On / Expansion, Transitional / Chop, Risk-Off / Stress.

Inputs (daily): equity return, VIX change, 2s10s slope change, HY credit spread change - all over a 5-day horizon so
one noisy day doesn't flip the state.

Two ingredients, computed on a rolling 1-year window:
  * Turbulence = squared Mahalanobis distance of today's feature vector from its rolling mean, using the rolling
    covariance (Kritzman & Li, 2010). It measures how UNUSUAL today is given how these markets normally move
    together - e.g. stocks down with credit TIGHTER is odd even if each move is small. Under normality d^2 ~ chi^2(k),
    so with 4 features d^2 > 9.49 happens ~5% of the time.
  * Direction = average of the standardized features, each signed so + = risk-on (stocks up, VIX down, credit
    tighter; curve steepening counted as mildly pro-growth).
Classification: Risk-Off if (turbulent and direction < 0) or direction <= -1; Risk-On if calm and direction > 0.25;
otherwise Transitional. If the covariance matrix is ill-conditioned (too little data, collinear inputs) we fall back
to a standardized z-score composite (diagonal covariance) and say so.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import chi2

FEATURES = {"equity": ("Equities 5d return", +1.0), "vix": ("VIX 5d change", -1.0),
            "curve": ("2s10s 5d change", +0.5), "credit": ("HY OAS 5d change", -1.0)}
STATES = ("Risk-On / Expansion", "Transitional / Chop", "Risk-Off / Stress")
WINDOW, HORIZON, MIN_OBS = 252, 5, 120
COND_MAX = 1e6


def features(equity: pd.Series, vix: pd.Series, y2: pd.Series, y10: pd.Series, hy_oas: pd.Series) -> pd.DataFrame:
    df = pd.concat({"eq": equity, "vix": vix, "y2": y2, "y10": y10, "hy": hy_oas}, axis=1, sort=True).ffill().dropna()
    out = pd.DataFrame(index=df.index)
    out["equity"] = np.log(df["eq"]).diff(HORIZON) * 100                 # % log return
    out["vix"] = df["vix"].diff(HORIZON)                                 # vol points
    out["curve"] = ((df["y10"] - df["y2"]) * 100).diff(HORIZON)          # bp
    out["credit"] = (df["hy"] * 100).diff(HORIZON)                       # bp
    return out.dropna()


def _state(turb_p: float, direction: float) -> str:
    if (turb_p >= 0.95 and direction < 0) or direction <= -1.0:
        return STATES[2]
    if turb_p < 0.75 and direction > 0.25:
        return STATES[0]
    return STATES[1]


def classify(X: pd.DataFrame, window: int = WINDOW) -> pd.DataFrame:
    """Rolling classification for every date with enough history. Columns: d2, turb_pct, direction, state, method,
    plus each feature's z-score and its contribution to d2."""
    cols = list(FEATURES)
    k = len(cols)
    signs = np.array([FEATURES[c][1] for c in cols])
    rows = []
    vals = X[cols].to_numpy()
    for i in range(len(X)):
        hist = vals[max(0, i - window):i]                                # strictly past data: no look-ahead
        if len(hist) < MIN_OBS:
            continue
        mu, sd = hist.mean(axis=0), hist.std(axis=0, ddof=1)
        if (sd <= 0).any():
            continue
        x = vals[i] - mu
        z = x / sd
        cov = np.cov(hist, rowvar=False)
        method = "mahalanobis"
        cond = np.linalg.cond(cov)
        if not np.isfinite(cond) or cond > COND_MAX:
            inv, method = np.diag(1 / sd ** 2), "z-score fallback"
        else:
            inv = np.linalg.inv(cov)
        d2 = float(x @ inv @ x)
        contrib = x * (inv @ x)                                          # sums to d2; who is driving the turbulence
        direction = float((z * signs).sum() / np.abs(signs).sum())
        p = float(chi2.cdf(d2, k))
        rows.append({"date": X.index[i], "d2": d2, "turb_pct": p, "direction": direction,
                     "state": _state(p, direction), "method": method,
                     **{f"z_{c}": z[j] for j, c in enumerate(cols)}, **{f"c_{c}": contrib[j] for j, c in enumerate(cols)}})
    return pd.DataFrame(rows).set_index("date") if rows else pd.DataFrame()


def summary(r: pd.DataFrame) -> dict:
    if r.empty:
        return {}
    last = r.iloc[-1]
    run = int((r["state"][::-1] == last["state"]).cumprod().sum())      # sessions in the current state
    drivers = sorted(FEATURES, key=lambda c: -abs(last[f"c_{c}"]))
    share = r["state"].iloc[-252:].value_counts(normalize=True).reindex(STATES).fillna(0) * 100
    return {"state": last["state"], "d2": last["d2"], "turb_pct": last["turb_pct"] * 100, "direction": last["direction"],
            "method": last["method"], "days_in_state": run, "drivers": drivers,
            "z": {c: last[f"z_{c}"] for c in FEATURES}, "share_1y": share.to_dict(),
            "threshold_95": float(chi2.ppf(0.95, len(FEATURES)))}
