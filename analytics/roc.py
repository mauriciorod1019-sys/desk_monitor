"""Trend Reset scanner - the rate-of-change pullback setup.

Rule (from a hedge-fund trader's process):
  1. Only names above their 200-day moving average, with that average pointing UP (a real uptrend).
  2. Rate of change (ROC) = % performance over the last 50 sessions, rolling.
  3. Look for ROC that was strongly positive and has now RESET close to 0: the stock went sideways while the trend
     held - a consolidation - which is where you want to get on for the next ~3-month leg higher.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import config


def indicators(close: pd.Series, n: int = config.ROC_WINDOW) -> pd.DataFrame:
    c = close.dropna()
    df = pd.DataFrame({"close": c})
    df["roc"] = (c / c.shift(n) - 1) * 100
    df["sma50"] = c.rolling(50).mean()
    df["sma200"] = c.rolling(200).mean()
    df["sma200_slope"] = (df["sma200"] / df["sma200"].shift(config.ROC_SLOPE_SESSIONS) - 1) * 100   # % per ~month
    df["roc_peak"] = df["roc"].shift(1).rolling(config.ROC_PEAK_LOOKBACK).max()
    return df


def conditions(df: pd.DataFrame, peak_min: float, band: float) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    out["uptrend"] = (df["close"] > df["sma200"]) & (df["sma200_slope"] > 0)
    out["was_higher"] = df["roc_peak"] >= peak_min
    out["reset"] = df["roc"].abs() <= band
    out["setup"] = out["uptrend"] & out["was_higher"] & out["reset"]
    # watch: still in the trend, momentum cooling toward zero but not there yet
    out["watch"] = out["uptrend"] & out["was_higher"] & (df["roc"] > band) & (df["roc"] <= band + 6) & \
                   (df["roc"] < df["roc"].shift(5))
    return out


def scan(daily: dict[str, pd.DataFrame], peak_min: float = config.ROC_PEAK_MIN,
         band: float = config.ROC_RESET_BAND) -> pd.DataFrame:
    rows = []
    for t, d in daily.items():
        c = d["Close"].dropna()
        if len(c) < 260:
            continue
        ind = indicators(c)
        cond = conditions(ind, peak_min, band)
        last, cl = ind.iloc[-1], cond.iloc[-1]
        peak_window = ind["roc"].iloc[-config.ROC_PEAK_LOOKBACK - 1:-1]
        status = "SETUP" if cl["setup"] else "WATCH" if cl["watch"] else \
                 "UPTREND" if cl["uptrend"] else "NO TREND"
        rows.append({"ticker": t, "status": status, "price": last["close"], "roc": last["roc"],
                     "roc_peak": last["roc_peak"],
                     "days_since_peak": int(len(peak_window) - 1 - np.nanargmax(peak_window.values)) + 1
                     if peak_window.notna().any() else np.nan,
                     "pct_above_200d": (last["close"] / last["sma200"] - 1) * 100,
                     "sma200_slope": last["sma200_slope"],
                     "roc_5d_chg": last["roc"] - ind["roc"].iloc[-6]})
    order = {"SETUP": 0, "WATCH": 1, "UPTREND": 2, "NO TREND": 3}
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["_o"] = df["status"].map(order)
    return df.sort_values(["_o", "roc_peak"], ascending=[True, False]).drop(columns="_o").reset_index(drop=True)


def events(close: pd.Series, peak_min: float = config.ROC_PEAK_MIN, band: float = config.ROC_RESET_BAND,
           hold: int = config.ROC_HOLD_SESSIONS) -> pd.DataFrame:
    """Historical setups: the first day the setup appears, then a cooldown of `hold` sessions (no overlap).
    Forward return = close `hold` sessions later vs the signal-day close (no look-ahead in the signal)."""
    ind = indicators(close)
    cond = conditions(ind, peak_min, band)
    c = ind["close"].values
    sig = cond["setup"].values
    rows, i = [], 0
    while i < len(c):
        if sig[i] and (i == 0 or not sig[i - 1]):
            j = i + hold
            fwd = (c[j] / c[i] - 1) * 100 if j < len(c) else np.nan
            path = c[i:min(j, len(c) - 1) + 1]
            mdd = (path.min() / c[i] - 1) * 100 if len(path) else np.nan
            rows.append({"date": ind.index[i], "price": c[i], "fwd_ret": fwd, "max_drawdown": mdd,
                         "complete": j < len(c)})
            i += hold
        else:
            i += 1
    return pd.DataFrame(rows)


def baseline(close: pd.Series, hold: int = config.ROC_HOLD_SESSIONS) -> tuple[float, float]:
    """Average and hit rate of `hold`-session forward returns on ALL days (what you'd get with no signal)."""
    c = close.dropna()
    fwd = (c.shift(-hold) / c - 1).dropna() * 100
    return (float(fwd.mean()), float((fwd > 0).mean() * 100)) if len(fwd) else (np.nan, np.nan)


def study(daily: dict[str, pd.DataFrame], peak_min: float = config.ROC_PEAK_MIN,
          band: float = config.ROC_RESET_BAND) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per-ticker and pooled stats of the setup vs. a buy-on-any-day baseline."""
    per, pooled = [], []
    for t, d in daily.items():
        c = d["Close"].dropna()
        if len(c) < 400:
            continue
        ev = events(c, peak_min, band)
        done = ev[ev["complete"]] if not ev.empty else ev
        b_mean, b_hit = baseline(c)
        if not done.empty:
            pooled.append(done.assign(ticker=t))
        per.append({"ticker": t, "signals": len(done),
                    "avg_fwd": done["fwd_ret"].mean() if len(done) else np.nan,
                    "hit_rate": (done["fwd_ret"] > 0).mean() * 100 if len(done) else np.nan,
                    "avg_mdd": done["max_drawdown"].mean() if len(done) else np.nan,
                    "base_avg": b_mean, "base_hit": b_hit})
    return pd.DataFrame(per), (pd.concat(pooled) if pooled else pd.DataFrame())


def trade_levels(d: pd.DataFrame) -> tuple[float, float, float]:
    """Entry at last close; stop at the 200-day average (the trend is broken below it); target = 2R."""
    c = d["Close"].dropna()
    entry = float(c.iloc[-1])
    stop = float(c.rolling(200).mean().iloc[-1])
    if not np.isfinite(stop) or stop >= entry:
        stop = entry * 0.92
    return entry, stop, entry + 2 * (entry - stop)
