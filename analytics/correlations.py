"""Cross-asset correlation regimes and rate-shock conditional performance."""
from __future__ import annotations

import numpy as np
import pandas as pd

import config


def _normalize_yield(s: pd.Series) -> pd.Series:
    # CBOE yield indices were historically quoted as yield x 10; normalize to percent.
    return s / 10 if s.dropna().median() > 20 else s


def daily_returns(closes: pd.DataFrame) -> pd.DataFrame:
    """Simple % returns for prices; basis-point changes for yield indices (e.g. ^TNX)."""
    out = {}
    for t in closes.columns:
        s = closes[t]
        out[t] = _normalize_yield(s).diff() * 100 if t in config.YIELD_TICKERS else s.pct_change() * 100
    return pd.DataFrame(out).iloc[1:]


def corr_matrix(rets: pd.DataFrame, window: int) -> pd.DataFrame:
    return rets.iloc[-window:].corr()


def regime_shifts(rets: pd.DataFrame, short: int = config.CORR_SHORT, long: int = config.CORR_LONG,
                  top: int | None = None) -> pd.DataFrame:
    """Every unique pair ranked by |short-window corr - long-window corr|."""
    cs, cl = corr_matrix(rets, short), corr_matrix(rets, long)
    cols = list(cs.columns)
    rows = []
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            s, l_ = cs.loc[a, b], cl.loc[a, b]
            rows.append({"pair": f"{a} / {b}", "a": a, "b": b, f"corr_{short}d": s, f"corr_{long}d": l_,
                         "shift": s - l_, "flag": abs(s - l_) >= config.REGIME_SHIFT_THRESHOLD})
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.reindex(df["shift"].abs().sort_values(ascending=False).index).reset_index(drop=True)
    return df.head(top) if top else df


def rolling_pair(rets: pd.DataFrame, a: str, b: str, windows=(config.CORR_SHORT, config.CORR_LONG)) -> pd.DataFrame:
    return pd.DataFrame({f"{w}d": rets[a].rolling(w).corr(rets[b]) for w in windows})


def stock_bond_regime(rets: pd.DataFrame, equity: str = "SPY", bond: str = "TLT") -> dict | None:
    """Sign of the stock-bond correlation is the macro regime tell:
    negative -> growth shocks dominate (bonds hedge equities);
    positive -> inflation / rate shocks dominate (bonds and equities sell off together)."""
    if equity not in rets or bond not in rets:
        return None
    c20 = rets[equity].iloc[-config.CORR_SHORT:].corr(rets[bond].iloc[-config.CORR_SHORT:])
    c60 = rets[equity].iloc[-config.CORR_LONG:].corr(rets[bond].iloc[-config.CORR_LONG:])
    label = "Inflation / rates-driven (bonds NOT hedging)" if c60 > 0.1 else \
            "Growth-driven (bonds hedging equities)" if c60 < -0.1 else "Transition / mixed"
    return {"corr20": c20, "corr60": c60, "label": label}


def rate_shock_study(rets: pd.DataFrame, rates: str = config.RATES_TICKER,
                     threshold_bp: float = config.TNX_SHOCK_BP) -> tuple[pd.DataFrame, dict]:
    """Average return of each asset on days the 10Y moves more than `threshold_bp` up or down."""
    if rates not in rets:
        return pd.DataFrame(), {}
    dy = rets[rates]
    up, down = dy >= threshold_bp, dy <= -threshold_bp
    assets = [c for c in rets.columns if c != rates]
    rows = []
    for t in assets:
        r = rets[t]
        idx = r.dropna().index.intersection(dy.dropna().index)
        beta = np.polyfit(dy[idx], r[idx], 1)[0] * 10 if len(idx) > 30 else np.nan
        rows.append({
            "ticker": t,
            "avg_all_days": r.mean(),
            "avg_yield_up": r[up].mean(), "hit_up_%": (r[up] > 0).mean() * 100 if up.any() else np.nan,
            "avg_yield_down": r[down].mean(), "hit_down_%": (r[down] > 0).mean() * 100 if down.any() else np.nan,
            "ret_per_+10bp": beta,          # regression slope, % return per +10bp in the 10Y
        })
    meta = {"n_up": int(up.sum()), "n_down": int(down.sum()), "n_days": int(dy.notna().sum()),
            "threshold_bp": threshold_bp, "last_move_bp": float(dy.iloc[-1])}
    return pd.DataFrame(rows).set_index("ticker"), meta
