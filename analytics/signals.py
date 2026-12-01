"""Directional opportunity engine.

Each asset gets up to six factor readings in [-1, +1] (positive = bullish for the asset as quoted):
  trend        price vs 50d average, and 50d vs 200d average
  momentum     20-day return in units of its own volatility (a t-stat), squashed with tanh
  seasonality  how this calendar month has historically gone (hit rate and average return, ~10y)
  positioning  CFTC speculators adding/cutting net longs over 4 weeks, faded at 3y extremes
  carry        policy-rate differential (FX only): you earn the higher-yielding currency
  fx_strength  base-currency strength minus quote-currency strength (FX only)
  macro_surprise  economic data beating/missing forecasts in the base vs quote economy (FX only)
The weighted average of the available factors is the composite; |composite| maps to a 50-100 confidence.
Stops and targets come from ATR: stop 1.5 ATR, target 3 ATR -> every trade risks 1R to make 2R.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

import config
from analytics import seasonality as sea

FACTOR_LABELS = {"trend": "Trend", "momentum": "Momentum", "seasonality": "Seasonality",
                 "positioning": "Positioning (COT)", "carry": "Carry", "fx_strength": "Currency strength",
                 "macro_surprise": "Macro surprises"}


@dataclass
class Signal:
    asset: str
    ticker: str
    direction: str                 # LONG / SHORT
    confidence: float              # 50-100
    composite: float               # -1..+1
    entry: float
    stop: float
    target: float
    atr: float
    asof: pd.Timestamp
    components: dict = field(default_factory=dict)
    rationale: list = field(default_factory=list)


def atr(df: pd.DataFrame, n: int = 14) -> float:
    h, l, c = df["High"], df["Low"], df["Close"]
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    return float(tr.iloc[-n:].mean())


def f_trend(close: pd.Series) -> tuple[float, str] | None:
    if len(close) < 200:
        return None
    c, s50, s200 = close.iloc[-1], close.iloc[-50:].mean(), close.iloc[-200:].mean()
    v = (np.sign(c - s50) + np.sign(s50 - s200)) / 2
    txt = f"price {'above' if c > s50 else 'below'} 50d avg, 50d {'above' if s50 > s200 else 'below'} 200d"
    return float(v), txt


def f_momentum(close: pd.Series, n: int = 20) -> tuple[float, str] | None:
    if len(close) < 80:
        return None
    lr = np.log(close).diff().dropna()
    t = lr.iloc[-n:].sum() / (lr.iloc[-60:].std() * np.sqrt(n))
    return float(np.tanh(t / 1.5)), f"{t:+.1f}σ move over 20 sessions"


def f_seasonality(monthly: pd.Series | None, month: int) -> tuple[float, str] | None:
    if monthly is None or monthly.dropna().size < 60:
        return None
    mean, hit, n = sea.current_month_bias(monthly, False, 10, month)
    if n < 8 or not np.isfinite(hit):
        return None
    v = np.clip((hit - 50) / 50 * 0.6 + np.tanh(mean / 2) * 0.4, -1, 1)
    return float(v), f"{sea.MONTHS[month - 1]} up {hit:.0f}% of the last {n} years (avg {mean:+.1f}%)"


def f_positioning(cot_row: pd.Series | None, sign: int) -> tuple[float, str] | None:
    if cot_row is None or not np.isfinite(cot_row.get("Speculators_net_4w_chg", np.nan)):
        return None
    flow, pct = cot_row["Speculators_net_4w_chg"], cot_row["Speculators_net_pctile"]
    v = np.tanh(flow / 5)
    if pct >= 95:
        v -= 0.4          # crowded long: fade
    elif pct <= 5:
        v += 0.4
    v = float(np.clip(v * sign, -1, 1))
    txt = f"speculators {'adding' if flow > 0 else 'cutting'} net longs ({flow:+.1f}% of OI in 4w, {pct:.0f}th pctile)"
    return v, txt


def f_carry(base_rate: float | None, quote_rate: float | None, base: str, quote: str) -> tuple[float, str] | None:
    if base_rate is None or quote_rate is None:
        return None
    d = base_rate - quote_rate
    return float(np.tanh(d / 2)), f"rate gap {d:+.2f}pp ({base} {base_rate:.2f}% vs {quote} {quote_rate:.2f}%)"


def f_fx_strength(scores: pd.Series | None, base: str, quote: str) -> tuple[float, str] | None:
    if scores is None or base not in scores or quote not in scores:
        return None
    gap = float(scores[base] - scores[quote])
    return float(np.clip(gap / 20, -1, 1)), f"{base} strength {scores[base]:.0f} vs {quote} {scores[quote]:.0f}"


def f_macro_surprise(by_ccy: dict | None, base: str, quote: str) -> tuple[float, str] | None:
    if not by_ccy or (base not in by_ccy and quote not in by_ccy):
        return None
    b, q = by_ccy.get(base, 0.0), by_ccy.get(quote, 0.0)
    return float(np.clip(b - q, -1, 1)), f"data surprises {base} {b:+.2f} vs {quote} {q:+.2f}"


def combine(components: dict[str, tuple[float, str]], weights: dict[str, float] | None = None) -> tuple[float, float]:
    weights = weights or config.SIGNAL_WEIGHTS
    w = {k: weights[k] for k in components}
    tot = sum(w.values())
    comp = sum(components[k][0] * w[k] for k in components) / tot if tot else 0.0
    return float(comp), float(50 + 50 * min(abs(comp), 1))


def build_signal(asset: str, ticker: str, daily: pd.DataFrame, components: dict) -> Signal | None:
    if not components or len(daily) < 20:
        return None
    comp, conf = combine(components)
    a = atr(daily)
    px = float(daily["Close"].iloc[-1])
    long = comp >= 0
    stop = px - config.STOP_ATR * a if long else px + config.STOP_ATR * a
    target = px + config.TARGET_ATR * a if long else px - config.TARGET_ATR * a
    contrib = sorted(components.items(), key=lambda kv: -abs(kv[1][0] * config.SIGNAL_WEIGHTS[kv[0]]))
    why = [f"{FACTOR_LABELS[k]} {'supports' if (v > 0) == long else 'opposes'}: {txt}"
           for k, (v, txt) in contrib if abs(v) > 0.05]
    return Signal(asset, ticker, "LONG" if long else "SHORT", round(conf, 0), comp, px, stop, target, a,
                  daily.index[-1], {k: v for k, (v, _) in components.items()}, why)


def generate(daily: dict[str, pd.DataFrame], monthly: pd.DataFrame | None, cot_summary: pd.DataFrame | None,
             cb_rates: dict[str, float], fx_scores: pd.Series | None, month: int | None = None,
             surprises: dict[str, float] | None = None) -> list[Signal]:
    month = month or pd.Timestamp.today().month
    cot_by_name = cot_summary.set_index("market") if cot_summary is not None and not cot_summary.empty else None
    out = []
    for asset, t in config.SIGNAL_UNIVERSE.items():
        if t not in daily:
            continue
        d = daily[t].dropna(subset=["Close"])
        close = d["Close"]
        comps = {}
        for k, val in (("trend", f_trend(close)), ("momentum", f_momentum(close)),
                       ("seasonality", f_seasonality(monthly[t] if monthly is not None and t in monthly else None, month))):
            if val:
                comps[k] = val
        if asset in config.SIGNAL_COT and cot_by_name is not None:
            name, sign = config.SIGNAL_COT[asset]
            row = cot_by_name.loc[name] if name in cot_by_name.index else None
            v = f_positioning(row, sign)
            if v:
                comps["positioning"] = v
        if t.endswith("=X") and len(asset) == 6:
            base, quote = asset[:3], asset[3:]
            for k, val in (("carry", f_carry(cb_rates.get(base), cb_rates.get(quote), base, quote)),
                           ("fx_strength", f_fx_strength(fx_scores, base, quote)),
                           ("macro_surprise", f_macro_surprise(surprises, base, quote))):
                if val:
                    comps[k] = val
        s = build_signal(asset, t, d, comps)
        if s:
            out.append(s)
    return sorted(out, key=lambda s: -s.confidence)


# --------------------------------------------------------------------------------------
# Backtest: price-only factors (trend, momentum, seasonality), no look-ahead
# --------------------------------------------------------------------------------------
def simulate_exit(d: pd.DataFrame, i0: int, direction: str, entry: float, stop: float, target: float,
                  max_hold: int = config.MAX_HOLD_SESSIONS) -> tuple[str, int, float]:
    """Walk forward from bar i0+1. Stop is assumed to fill first if both levels trade on the same day."""
    risk = abs(entry - stop)
    for j in range(i0 + 1, min(i0 + 1 + max_hold, len(d))):
        hi, lo = d["High"].iloc[j], d["Low"].iloc[j]
        if direction == "LONG":
            if lo <= stop:
                return "loss", j, -1.0
            if hi >= target:
                return "win", j, abs(target - entry) / risk
        else:
            if hi >= stop:
                return "loss", j, -1.0
            if lo <= target:
                return "win", j, abs(target - entry) / risk
    j = min(i0 + max_hold, len(d) - 1)
    if j <= i0:
        return "open", i0, 0.0
    px = d["Close"].iloc[j]
    r = (px - entry) / risk if direction == "LONG" else (entry - px) / risk
    return ("expired" if j - i0 >= max_hold else "open"), j, float(r)


def backtest(daily: dict[str, pd.DataFrame], every: int = 5, min_conf: float = config.SIGNAL_MIN_CONFIDENCE) -> pd.DataFrame:
    w = {k: config.SIGNAL_WEIGHTS[k] for k in ("trend", "momentum", "seasonality")}
    rows = []
    for asset, t in config.SIGNAL_UNIVERSE.items():
        if t not in daily:
            continue
        d = daily[t].dropna(subset=["Close"])
        if len(d) < 260:
            continue
        monthly = d["Close"].resample("ME").last()
        next_ok = 210
        for i in range(210, len(d) - 1, every):
            if i < next_ok:
                continue
            sub = d.iloc[: i + 1]
            comps = {}
            for k, val in (("trend", f_trend(sub["Close"])), ("momentum", f_momentum(sub["Close"])),
                           ("seasonality", f_seasonality(monthly[monthly.index <= sub.index[-1]], sub.index[-1].month))):
                if val:
                    comps[k] = val
            if not comps:
                continue
            comp, conf = combine(comps, w)
            if conf < min_conf:
                continue
            long = comp >= 0
            a = atr(sub)
            entry = float(sub["Close"].iloc[-1])
            stop = entry - config.STOP_ATR * a if long else entry + config.STOP_ATR * a
            target = entry + config.TARGET_ATR * a if long else entry - config.TARGET_ATR * a
            status, j, r = simulate_exit(d, i, "LONG" if long else "SHORT", entry, stop, target)
            if status == "open":
                break
            rows.append({"source": "backtest", "asset": asset, "ticker": t, "direction": "LONG" if long else "SHORT",
                         "confidence": round(conf, 0), "entry": entry, "stop": stop, "target": target,
                         "opened": sub.index[-1], "closed": d.index[j], "status": status, "r_multiple": r,
                         "exit_price": float(d["Close"].iloc[j]) if status == "expired" else (target if status == "win" else stop),
                         "rationale": "price-only backtest (trend, momentum, seasonality)"})
            next_ok = j + 1
    return pd.DataFrame(rows)
