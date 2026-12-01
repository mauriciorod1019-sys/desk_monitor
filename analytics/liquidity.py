"""Dollar liquidity plumbing: Fed balance sheet, Treasury cash (TGA), reverse repo, SOMA runoff, repo spreads and
Treasury auction demand.

Net liquidity (a desk shorthand, not an official statistic) = Fed total assets - TGA - ON RRP.
When the Treasury builds its cash balance (TGA up) or money funds park cash at the Fed (RRP up), money is pulled out of
the banking system; when either falls, it is injected back. Bank reserves (WRESBAL) are the closest measured quantity.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def net_liquidity(walcl_mn: pd.Series, tga_bn: pd.Series, rrp_bn: pd.Series) -> pd.DataFrame:
    """Daily frame in $bn: fed_assets, tga, rrp, net. Weekly WALCL is carried forward between Wednesdays."""
    idx = tga_bn.dropna().index.union(rrp_bn.dropna().index)
    df = pd.DataFrame(index=idx.sort_values())
    df["fed_assets"] = (walcl_mn.dropna() / 1e3).reindex(df.index.union(walcl_mn.index)).ffill().reindex(df.index)
    df["tga"] = tga_bn.reindex(df.index).ffill()
    df["rrp"] = rrp_bn.reindex(df.index).ffill()
    df = df.dropna()
    df["net"] = df["fed_assets"] - df["tga"] - df["rrp"]
    return df


def change(s: pd.Series, days: int) -> float:
    """Change over the last `days` calendar days (uses the last observation on/before the start date)."""
    s = s.dropna()
    if len(s) < 2:
        return np.nan
    start = s[s.index <= s.index[-1] - pd.Timedelta(days=days)]
    return float(s.iloc[-1] - start.iloc[-1]) if len(start) else np.nan


def tga_flow(tga_bn: pd.Series) -> dict:
    """Last level and 1w / 1m changes. Rising TGA = drain on bank reserves, falling = injection."""
    s = tga_bn.dropna()
    w, m = change(s, 7), change(s, 30)
    verdict = ("draining liquidity" if m > 50 else "injecting liquidity" if m < -50 else "roughly neutral")
    return {"last": float(s.iloc[-1]), "asof": s.index[-1], "chg_1w": w, "chg_1m": m, "verdict": verdict}


def soma_runoff(df: pd.DataFrame) -> dict:
    """SOMA portfolio pace: 4-week (~monthly) and 13-week changes for total, Treasuries and MBS ($bn).
    Negative = runoff (QT); positive = purchases (QE or reserve-management bill buying)."""
    if df is None or df.empty:
        return {}
    out = {"asof": df.index[-1], "total": float(df["total"].iloc[-1])}
    for col in ("total", "treasuries", "mbs_total", "bills"):
        if col in df:
            s = df[col].dropna()
            out[f"{col}_4w"] = float(s.iloc[-1] - s.iloc[-5]) if len(s) > 4 else np.nan
            out[f"{col}_13w"] = float(s.iloc[-1] - s.iloc[-14]) if len(s) > 13 else np.nan
            out[f"{col}_52w"] = float(s.iloc[-1] - s.iloc[-53]) if len(s) > 52 else np.nan
    t4 = out.get("total_4w", np.nan)
    out["regime"] = ("Runoff (QT)" if t4 < -10 else "Growing (purchases)" if t4 > 10 else "Roughly flat")
    return out


def repo_spreads(h: pd.DataFrame, iorb: pd.Series | None = None) -> pd.DataFrame:
    """bp spreads from NY Fed history: SOFR-EFFR, TGCR-BGCR, and SOFR-IORB if IORB is supplied.
    TGCR (tri-party only) normally sits at or slightly below BGCR (tri-party + GCF); a more negative TGCR-BGCR means
    the dealer-intermediated GCF segment is getting expensive - balance-sheet strain at dealers."""
    out = pd.DataFrame(index=h.index)
    if {"SOFR", "EFFR"} <= set(h):
        out["SOFR-EFFR"] = (h["SOFR"] - h["EFFR"]) * 100
    if {"TGCR", "BGCR"} <= set(h):
        out["TGCR-BGCR"] = (h["TGCR"] - h["BGCR"]) * 100
    if iorb is not None and "SOFR" in h:
        out["SOFR-IORB"] = (h["SOFR"] - iorb.reindex(h.index.union(iorb.index)).ffill().reindex(h.index)) * 100
    from analytics.fixedincome import is_quarter_end_window
    out["quarter_end"] = is_quarter_end_window(out.index)
    return out.dropna(how="all", subset=[c for c in out.columns if c != "quarter_end"])


def auction_scorecard(df: pd.DataFrame, lookback: int = 6) -> pd.DataFrame:
    """Latest auction per term vs that term's previous `lookback` auctions.
    Bid-to-cover above its average = strong demand; indirect share (foreign/official + funds) is the 'real money' tell.
    Note: the true market read is the TAIL (high yield vs the when-issued yield at 1pm), which needs WI data we
    don't have - so this is demand vs history, not a tail."""
    rows = []
    df = df.dropna(subset=["auction_date"])
    for term, g in df.sort_values("auction_date").groupby("term"):
        last, prev = g.iloc[-1], g.iloc[:-1].tail(lookback)
        avg_btc = prev["bid_to_cover"].mean() if len(prev) else np.nan
        d_btc = last["bid_to_cover"] - avg_btc
        avg_ind = prev["indirect_pct"].mean() if len(prev) and prev["indirect_pct"].notna().any() else np.nan
        verdict = ("n/a" if not np.isfinite(d_btc) else "Strong" if d_btc >= 0.10 else "Weak" if d_btc <= -0.10
                   else "In line")
        rows.append({"term": term, "auction_date": last["auction_date"], "high_yield": last["high_yield"],
                     "bid_to_cover": last["bid_to_cover"], "btc_vs_avg": d_btc, "indirect_pct": last["indirect_pct"],
                     "indirect_vs_avg": last["indirect_pct"] - avg_ind if np.isfinite(avg_ind) else np.nan,
                     "n_prev": len(prev), "verdict": verdict})
    order = {t: i for i, t in enumerate(["2-Year", "5-Year", "10-Year", "30-Year"])}
    out = pd.DataFrame(rows)
    return out.sort_values("term", key=lambda s: s.map(order)).reset_index(drop=True) if len(out) else out


def reer_valuation(reer: pd.DataFrame, years: int = 10) -> pd.DataFrame:
    """Per currency: latest REER, % vs its `years`-year average, z-score, percentile, verdict.
    REER above its long-run average = expensive in real, trade-weighted terms (a headwind for exporters and a
    mean-reversion risk); below = cheap. It's a slow valuation anchor, not a timing signal."""
    rows = []
    for c in reer.columns:
        s = reer[c].dropna()
        w = s.iloc[-12 * years:]
        if len(w) < 24:
            continue
        last, mu, sd = s.iloc[-1], w.mean(), w.std()
        dev = (last / mu - 1) * 100
        z = (last - mu) / sd if sd > 0 else np.nan
        rows.append({"ccy": c, "reer": last, "asof": s.index[-1], "vs_avg_pct": dev, "z": z,
                     "pct": float((w < last).mean() * 100), "chg_12m_pct": (last / s.iloc[-13] - 1) * 100 if len(s) > 12 else np.nan,
                     "verdict": "Expensive" if z >= 1 else "Cheap" if z <= -1 else "Fair"})
    return pd.DataFrame(rows).sort_values("z", ascending=False).reset_index(drop=True) if rows else pd.DataFrame()


def crude_stocks(series: pd.Series) -> dict:
    """Weekly change, vs 5-year same-week average (seasonal norm), in thousand barrels."""
    s = series.dropna()
    if len(s) < 2:
        return {}
    wk = s.iloc[-1] - s.iloc[-2]
    week = s.index[-1].isocalendar().week
    hist = s[(s.index.year < s.index[-1].year) & (s.index.year >= s.index[-1].year - 5)]
    same = hist[[abs(int(d.isocalendar().week) - int(week)) <= 1 for d in hist.index]]
    norm = same.mean() if len(same) else np.nan
    return {"last": float(s.iloc[-1]), "asof": s.index[-1], "chg_1w": float(wk),
            "vs_5y_pct": (s.iloc[-1] / norm - 1) * 100 if np.isfinite(norm) else np.nan}
