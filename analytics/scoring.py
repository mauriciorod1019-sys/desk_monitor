"""Honest scoring for directional calls: calibration (Brier), payoff (expectancy / R-multiples) and a significance test
that does not pretend overlapping, correlated macro calls are independent coin flips.

Effective sample size (N_eff)
-----------------------------
A binomial test assumes N independent trials. Ten macro calls open over the same fortnight - long EURUSD, long gold,
short USDJPY - are largely ONE bet on the dollar, so they carry much less information than ten independent calls.
We shrink N two ways and keep the more conservative:

1. Overlap design effect (Kish): DEFF = 1 + (m - 1) * rho, N_eff = N / DEFF, where m = average number of calls
   whose holding windows overlap a given call (itself included) and rho = correlation of outcomes between overlapping
   calls, estimated from the data (floored at 0, prior of 0.3 when there are too few overlapping pairs).
2. Serial correlation (AR(1)) in the time-ordered outcomes: N_eff = N * (1 - r1) / (1 + r1).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

RHO_PRIOR = 0.3          # used when fewer than 10 overlapping pairs exist to estimate outcome correlation
BRIER_NAIVE = 0.25       # always saying 50% scores exactly 0.25


def brier(prob: pd.Series, hit: pd.Series) -> dict:
    """prob = stated probability the call is directionally right (confidence / 100); hit = 1 if it was.
    Lower is better: 0 = perfect, 0.25 = no better than always saying 50/50."""
    p = pd.Series(prob, dtype=float).clip(0, 1)
    o = pd.Series(hit, dtype=float)
    ok = p.notna() & o.notna()
    p, o = p[ok], o[ok]
    if p.empty:
        return {"brier": np.nan, "skill": np.nan, "n": 0, "reliability": np.nan, "avg_prob": np.nan, "hit_rate": np.nan}
    b = float(((p - o) ** 2).mean())
    return {"brier": b, "skill": 1 - b / BRIER_NAIVE, "n": int(len(p)), "avg_prob": float(p.mean()),
            "hit_rate": float(o.mean()), "reliability": float(p.mean() - o.mean())}   # > 0 = overconfident


def calibration_table(prob: pd.Series, hit: pd.Series, edges=(0.5, 0.6, 0.7, 0.8, 0.9, 1.01)) -> pd.DataFrame:
    df = pd.DataFrame({"p": pd.Series(prob, dtype=float), "o": pd.Series(hit, dtype=float)}).dropna()
    if df.empty:
        return pd.DataFrame()
    df["bucket"] = pd.cut(df["p"], list(edges), right=False)
    g = df.groupby("bucket", observed=True).agg(n=("o", "size"), stated=("p", "mean"), actual=("o", "mean")).reset_index()
    g["bucket"] = g["bucket"].map(lambda iv: f"{iv.left * 100:.0f}-{min(iv.right, 1) * 100:.0f}%")
    return g


def expectancy(r: pd.Series) -> dict:
    """Expectancy = win% x avg win - loss% x |avg loss| = average R per trade. Win rate alone says nothing without
    the payoff: 35% winners at +2R beats 60% winners at +0.5R."""
    r = pd.Series(r, dtype=float).dropna()
    if r.empty:
        return {"n": 0, "expectancy": np.nan}
    w, l = r[r > 0], r[r <= 0]
    pw = len(w) / len(r)
    out = {"n": int(len(r)), "expectancy": float(r.mean()), "win_pct": pw * 100,
           "avg_win_r": float(w.mean()) if len(w) else 0.0, "avg_loss_r": float(l.mean()) if len(l) else 0.0,
           "median_r": float(r.median()), "sd_r": float(r.std()) if len(r) > 1 else np.nan,
           "breakeven_win_pct": np.nan}
    if len(w) and len(l) and l.mean() < 0:
        out["breakeven_win_pct"] = abs(l.mean()) / (w.mean() + abs(l.mean())) * 100
    # t-stat of the mean R (naive) - reported alongside N_eff
    out["t_naive"] = out["expectancy"] / (out["sd_r"] / np.sqrt(len(r))) if len(r) > 2 and out["sd_r"] > 0 else np.nan
    return out


def _overlap_matrix(opened: pd.Series, closed: pd.Series) -> np.ndarray:
    o = pd.to_datetime(opened).values
    c = pd.to_datetime(closed).fillna(pd.Timestamp.max.normalize()).values
    return (o[:, None] <= c[None, :]) & (o[None, :] <= c[:, None])


def effective_n(df: pd.DataFrame) -> dict:
    """df needs opened, closed, hit (0/1). Returns N, both N_eff estimates, the one used and the inputs."""
    d = df.dropna(subset=["opened", "hit"]).sort_values("opened").reset_index(drop=True)
    n = len(d)
    if n < 3:
        return {"n": n, "n_eff": float(n), "m": 1.0, "rho": np.nan, "rho_source": "n/a", "r1": np.nan,
                "n_eff_overlap": float(n), "n_eff_serial": float(n), "method": "too few calls"}
    ov = _overlap_matrix(d["opened"], d["closed"])
    m = float(ov.sum(axis=1).mean())
    hits = d["hit"].astype(float).to_numpy()
    iu = np.triu_indices(n, 1)
    pairs = ov[iu]
    if pairs.sum() >= 10 and hits.std() > 0:
        i, j = iu[0][pairs], iu[1][pairs]
        a, b = np.r_[hits[i], hits[j]], np.r_[hits[j], hits[i]]          # symmetric pairs = pairwise ICC
        rho = float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 else RHO_PRIOR
        rho, src = (max(rho, 0.0), "estimated") if np.isfinite(rho) else (RHO_PRIOR, "prior")
    else:
        rho, src = RHO_PRIOR, "prior"
    deff = 1 + (m - 1) * rho
    n_ov = n / max(deff, 1.0)
    r1 = float(pd.Series(hits).autocorr(1)) if n > 3 and hits.std() > 0 else 0.0
    r1 = 0.0 if not np.isfinite(r1) else float(np.clip(r1, 0.0, 0.95))     # only positive autocorrelation shrinks N
    n_se = n * (1 - r1) / (1 + r1)
    n_eff = min(n_ov, n_se)
    return {"n": n, "n_eff": float(n_eff), "m": m, "rho": rho, "rho_source": src, "r1": r1, "n_eff_overlap": n_ov,
            "n_eff_serial": n_se, "method": "overlap design effect" if n_ov <= n_se else "serial correlation"}


def skill_test(df: pd.DataFrame, p0: float = 0.5) -> dict:
    """One-sided binomial test of hit rate > p0, naive (all N) and on the effective sample size."""
    from scipy.stats import binomtest
    from scipy.stats import beta as _beta
    eff = effective_n(df)
    n = eff["n"]
    if n == 0:
        return {**eff, "hit_rate": np.nan, "p_naive": np.nan, "p_adj": np.nan}
    k = float(df["hit"].astype(float).sum())
    rate = k / n
    p_naive = float(binomtest(int(k), n, p0, alternative="greater").pvalue)
    ne = eff["n_eff"]
    ke = rate * ne
    # continuous binomial tail via the regularized incomplete beta, so fractional N_eff works
    p_adj = float(_beta.cdf(p0, ke, ne - ke + 1)) if ke > 0 else 1.0
    return {**eff, "hit_rate": rate * 100, "p_naive": p_naive, "p_adj": p_adj,
            "calls_needed": calls_needed(rate, eff["n_eff"] / n if n else 1.0, p0)}


def calls_needed(rate: float, eff_ratio: float, p0: float = 0.5, alpha: float = 0.05) -> float:
    """Roughly how many calls (at this hit rate and this overlap) you'd need for p < alpha."""
    if not np.isfinite(rate) or rate <= p0 or eff_ratio <= 0:
        return np.inf
    z = 1.645
    n_eff = (z * np.sqrt(p0 * (1 - p0)) / (rate - p0)) ** 2
    return float(np.ceil(n_eff / eff_ratio))


def scorecard(df: pd.DataFrame) -> dict:
    """Everything for the Performance page from a journal frame (closed trades)."""
    c = df[df["status"].isin(["win", "loss", "expired"])].copy()
    if c.empty:
        return {"n": 0}
    c["hit"] = (c["r_multiple"] > 0).astype(float)
    return {"n": len(c), "brier": brier(c["confidence"] / 100, c["hit"]),
            "calibration": calibration_table(c["confidence"] / 100, c["hit"]),
            "expectancy": expectancy(c["r_multiple"]), "skill": skill_test(c[["opened", "closed", "hit"]])}
