"""Intraday liquidity profile and institutional block-execution cost estimator."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

import config


# --------------------------------------------------------------------------------------
# Liquidity inputs
# --------------------------------------------------------------------------------------
def volume_curve(bars: pd.DataFrame, bucket_minutes: int = config.BUCKET_MINUTES) -> pd.DataFrame:
    """Average share of the day's volume traded in each time bucket (09:30-16:00 ET).

    Each session is normalized to 100% first, then averaged, so heavy days don't dominate.
    Also returns intraday return vol per bucket (where the tape is most volatile).
    """
    df = bars.copy()
    df["session"] = df.index.date
    df["bucket"] = df.index.floor(f"{bucket_minutes}min").strftime("%H:%M")
    df["ret"] = np.log(df["Close"]).groupby(df["session"]).diff()
    by = df.groupby(["session", "bucket"]).agg(volume=("Volume", "sum"), ret_sd=("ret", "std"))
    by["share"] = by["volume"] / by.groupby(level="session")["volume"].transform("sum")
    by = by[np.isfinite(by["share"])]
    curve = by.groupby(level="bucket").agg(
        pct_of_day=("share", "mean"), pct_p25=("share", lambda x: x.quantile(0.25)),
        pct_p75=("share", lambda x: x.quantile(0.75)), avg_volume=("volume", "mean"),
        ret_sd_bps=("ret_sd", lambda x: x.mean() * 1e4))
    curve["pct_of_day"] /= curve["pct_of_day"].sum()     # re-normalize after averaging
    curve["cum_pct"] = curve["pct_of_day"].cumsum()
    curve.attrs["n_sessions"] = int(by.index.get_level_values("session").nunique())
    return curve


def adv(daily: pd.DataFrame, window: int = config.ADV_WINDOW) -> float:
    return float(daily["Volume"].iloc[-window:].mean())


def daily_vol_bps(daily: pd.DataFrame, window: int = config.RV_SHORT) -> float:
    return float(np.log(daily["Close"]).diff().iloc[-window:].std() * 1e4)


def corwin_schultz_half_spread_bps(daily: pd.DataFrame, window: int = config.ADV_WINDOW) -> float:
    """Corwin-Schultz (2012) bid-ask spread estimate from daily highs/lows, returned as half-spread bps.

    The high-low ratio mixes volatility (scales with the number of days) and the spread (does not);
    comparing 1-day and 2-day ranges separates the two.
    """
    h, l = daily["High"], daily["Low"]
    beta = np.log(h / l) ** 2 + np.log(h.shift(-1) / l.shift(-1)) ** 2
    gamma = np.log(np.maximum(h, h.shift(-1)) / np.minimum(l, l.shift(-1))) ** 2
    k = 3 - 2 * np.sqrt(2)
    alpha = (np.sqrt(2 * beta) - np.sqrt(beta)) / k - np.sqrt(gamma / k)
    spread = (2 * (np.exp(alpha) - 1) / (1 + np.exp(alpha))).clip(lower=0)
    est = spread.iloc[-window - 1:-1].mean() / 2 * 1e4
    return float(est) if np.isfinite(est) and est > 0 else np.nan


# --------------------------------------------------------------------------------------
# Block order estimator
# --------------------------------------------------------------------------------------
@dataclass
class BlockEstimate:
    shares: float
    notional: float
    pct_adv: float
    participation: float
    buckets_used: int
    duration_minutes: int
    sessions: int
    finish: str                     # "Day N HH:MM"
    half_spread_bps: float
    impact_bps: float
    timing_risk_bps: float          # 1-sigma price drift risk while working the order
    total_cost_bps: float
    total_cost_usd: float
    schedule: pd.DataFrame
    bottlenecks: pd.DataFrame
    warnings: list[str]
    impact_base_bps: float = np.nan  # textbook square-root law on the whole order, before the intraday adjustment
    u_factor: float = 1.0            # intraday (U-shape) adjustment applied to the base impact


def estimate_block(shares: float, price: float, adv_shares: float, curve: pd.DataFrame,
                   daily_sigma_bps: float, half_spread_bps: float,
                   participation: float = config.DEFAULT_PARTICIPATION, start_bucket: str = "09:30",
                   impact_coeff: float = config.IMPACT_COEFF, max_sessions: int = 20) -> BlockEstimate:
    """POV schedule across time buckets plus a square-root market-impact cost estimate.

    Schedule: in each bucket we can trade participation x expected bucket volume, where
    expected bucket volume = ADV x the bucket's share of the day.

    Cost (bps of notional):
      spread  = half-spread (crossing half the bid-ask on average)
      impact  = Y * sigma_daily * sqrt(Q / ADV)          (square-root law; Almgren et al. 2005,
                                                           Toth et al. 2011)
                * U-shape factor = sum_b w_b * (sigma_b / sigma_vwap) * sqrt(rho_b / rho_avg)
                  w_b = share of the order filled in bucket b, sigma_b = that bucket's intraday volatility,
                  rho_b = local participation (fill / expected bucket volume). Trading in the volatile open, or
                  front-loading into thin buckets, costs more than the daily formula alone implies; a pure POV
                  schedule through average buckets gives a factor of ~1.
      timing  = sigma_daily * sqrt(T_days / 3)           (1-sigma risk of a linear liquidation)
    """
    warns: list[str] = []
    buckets = list(curve.index)
    if start_bucket not in buckets:
        start_bucket = buckets[0]
    cap = (participation * adv_shares * curve["pct_of_day"]).to_dict()

    rows, remaining, day = [], shares, 1
    i = buckets.index(start_bucket)
    while remaining > 0 and day <= max_sessions:
        b = buckets[i]
        fill = min(remaining, cap[b])
        remaining -= fill
        rows.append({"session": day, "bucket": b, "expected_mkt_volume": adv_shares * curve.loc[b, "pct_of_day"],
                     "capacity": cap[b], "filled": fill})
        i += 1
        if i == len(buckets):
            i, day = 0, day + 1
    sched = pd.DataFrame(rows)
    sched["cum_filled"] = sched["filled"].cumsum()
    sched["cum_pct"] = sched["cum_filled"] / shares * 100
    sched["label"] = "D" + sched["session"].astype(str) + " " + sched["bucket"]
    if remaining > 0:
        warns.append(f"Order not complete after {max_sessions} sessions at {participation:.0%} participation.")

    sessions = int(sched["session"].max())
    n_buckets = int((sched["filled"] > 0).sum())
    duration = n_buckets * config.BUCKET_MINUTES
    pct_adv = shares / adv_shares
    if pct_adv > config.LARGE_ORDER_ADV:
        warns.append(f"Order is {pct_adv:.0%} of ADV - expect meaningful footprint; consider a risk "
                     "price / capital commitment or a longer schedule.")
    if participation > 0.20:
        warns.append(f"{participation:.0%} participation is aggressive - you become the market in thin buckets.")

    impact_base = impact_coeff * daily_sigma_bps * np.sqrt(pct_adv)
    u = u_shape_factor(sched, curve)
    impact = impact_base * u
    if u >= 1.15:
        warns.append(f"Intraday timing adds {(u - 1) * 100:.0f}% to impact - the schedule leans on volatile or thin "
                     "buckets (usually the open). Starting later or capping early participation is cheaper.")
    # Trading time in units of sessions (a 6.5h session = 1.0)
    t_days = duration / (6.5 * 60)
    timing = daily_sigma_bps * np.sqrt(t_days / 3)
    total = half_spread_bps + impact
    notional = shares * price

    # Bottlenecks: the thinnest buckets, ranked by capacity relative to the busiest bucket.
    bn = curve[["pct_of_day"]].copy()
    bn["capacity_shares"] = bn.index.map(cap)
    bn["vs_peak"] = bn["capacity_shares"] / bn["capacity_shares"].max()
    bn = bn.sort_values("pct_of_day").head(3)

    return BlockEstimate(shares, notional, pct_adv, participation, n_buckets, duration, sessions,
                         sched.loc[sched["filled"] > 0, "label"].iloc[-1] if n_buckets else "-",
                         half_spread_bps, impact, timing, total, notional * total / 1e4, sched, bn, warns,
                         impact_base, u)


def u_shape_factor(sched: pd.DataFrame, curve: pd.DataFrame) -> float:
    """Volume- and volatility-aware adjustment to the daily square-root impact (see estimate_block docstring)."""
    f = sched[sched["filled"] > 0]
    if f.empty or "ret_sd_bps" not in curve:
        return 1.0
    sig = curve["ret_sd_bps"].astype(float)
    sig_vwap = float((sig * curve["pct_of_day"]).sum() / curve["pct_of_day"].sum()) if sig.notna().all() else np.nan
    w = f["filled"] / f["filled"].sum()
    rho = f["filled"] / f["expected_mkt_volume"].replace(0, np.nan)
    rho_avg = f["filled"].sum() / f["expected_mkt_volume"].sum()
    s_ratio = f["bucket"].map(sig).to_numpy() / sig_vwap if np.isfinite(sig_vwap) and sig_vwap > 0 else 1.0
    val = float(np.nansum(w.to_numpy() * s_ratio * np.sqrt((rho / rho_avg).to_numpy())))
    return float(np.clip(val, 0.5, 2.5)) if np.isfinite(val) and val > 0 else 1.0
