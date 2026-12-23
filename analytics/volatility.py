"""Catalyst & implied-move tracker: ATM straddles vs. realized volatility and move distributions."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.stats import percentileofscore

import config
from analytics import sessions

# E|Z| for a standard normal = sqrt(2/pi) ~ 0.798. An ATM straddle pays |S_T - K|, so
# straddle ~ 0.798 * S * sigma * sqrt(T): the straddle prices the *expected absolute* move.
ABS_NORMAL = np.sqrt(2 / np.pi)


@dataclass
class StraddleQuote:
    ticker: str
    expiry: str
    spot: float
    call_strike: float
    put_strike: float
    call_price: float
    put_price: float
    call_source: str            # "mid" or "last"
    put_source: str
    straddle: float
    implied_move_pct: float     # straddle / spot
    dte_calendar: int
    dte_trading: int
    implied_vol: float          # annualized, backed out of the straddle
    call_spread_pct: float
    put_spread_pct: float
    warnings: list[str] = field(default_factory=list)


def ordinal(x: float) -> str:
    n = int(round(x))
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def realized_vol(close: pd.Series, window: int) -> pd.Series:
    """Close-to-close annualized realized vol (decimal)."""
    return np.log(close).diff().rolling(window).std() * np.sqrt(config.TRADING_DAYS)


def _price(row: pd.Series) -> tuple[float, str, float]:
    """Mid if a two-sided quote exists, else lastPrice. Returns (price, source, spread % of mid)."""
    bid, ask, last = (float(row.get(k, 0) or 0) for k in ("bid", "ask", "lastPrice"))
    if bid > 0 and ask > 0 and ask >= bid:
        mid = (bid + ask) / 2
        return mid, "mid", (ask - bid) / mid
    if last > 0:
        return last, "last", np.nan
    return np.nan, "none", np.nan


def _nearest(df: pd.DataFrame, spot: float) -> pd.Series:
    return df.loc[(df["strike"] - spot).abs().idxmin()]


def atm_straddle(ticker: str, calls: pd.DataFrame, puts: pd.DataFrame, spot: float, expiry: str,
                 asof: pd.Timestamp | None = None) -> StraddleQuote | None:
    """Closest-to-spot call and put, priced at mid (fallback lastPrice). None if there are no usable quotes or the expiry's
    last session is over. `asof` is New York time (default: now); after 4 PM that day's session no longer counts."""
    if calls is None or puts is None or calls.empty or puts.empty or not spot:
        return None
    asof = asof if asof is not None else pd.Timestamp.now(tz=sessions.NY).tz_localize(None)
    dte_trd = sessions.sessions_left(asof, pd.Timestamp(expiry))
    if dte_trd < 1:
        return None
    c, p = _nearest(calls, spot), _nearest(puts, spot)
    cpx, csrc, cspr = _price(c)
    ppx, psrc, pspr = _price(p)
    warns: list[str] = []
    if not np.isfinite(cpx) or not np.isfinite(ppx):
        return None
    for leg, src, spr in (("call", csrc, cspr), ("put", psrc, pspr)):
        if src == "last":
            warns.append(f"ATM {leg} has no two-sided quote; using lastPrice (may be stale).")
        elif spr > config.WIDE_SPREAD_PCT:
            warns.append(f"ATM {leg} bid/ask is {spr:.0%} of mid - illiquid quote, treat as indicative.")
    if c["strike"] != p["strike"]:
        warns.append(f"Nearest call ({c['strike']:g}) and put ({p['strike']:g}) strikes differ.")

    exp = pd.Timestamp(expiry)
    dte_cal = max((exp - asof.normalize()).days, 0)
    straddle = cpx + ppx
    move = straddle / spot
    iv = move / (ABS_NORMAL * np.sqrt(dte_trd / config.TRADING_DAYS))
    return StraddleQuote(ticker, expiry, spot, float(c["strike"]), float(p["strike"]), cpx, ppx, csrc, psrc,
                         straddle, move, dte_cal, dte_trd, iv, cspr, pspr, warns)


def move_distribution(close: pd.Series, horizon: int = 1,
                      lookback: int = config.EVENT_DIST_LOOKBACK) -> pd.Series:
    """Absolute log moves over `horizon` trading days (overlapping windows), past `lookback` days."""
    lr = np.log(close.dropna().iloc[-(lookback + horizon):])
    return (lr.diff(horizon).abs()).dropna()


def assess(quote: StraddleQuote, close: pd.Series) -> dict:
    """Rich/cheap verdict for front-month vol with the evidence behind it."""
    rv20 = realized_vol(close, config.RV_SHORT).iloc[-1]
    rv60 = realized_vol(close, config.RV_LONG).iloc[-1]
    h = quote.dte_trading
    one_day = move_distribution(close, 1)
    horizon = move_distribution(close, h)

    ratio20, ratio60 = quote.implied_vol / rv20, quote.implied_vol / rv60
    blended = np.nanmean([ratio20, ratio60])
    # What realized vol says the straddle *should* cost, in move terms, over the same horizon.
    rv_move20 = ABS_NORMAL * rv20 * np.sqrt(h / config.TRADING_DAYS)
    p_event = np.percentile(one_day, config.EVENT_PCTILE)
    horizon_pctile = percentileofscore(horizon, quote.implied_move_pct, kind="weak") if len(horizon) > 20 else np.nan

    verdict = "RICH" if blended >= config.RICH_RATIO else "CHEAP" if blended <= config.CHEAP_RATIO else "FAIR"
    why = [f"Implied vol {quote.implied_vol:.1%} vs RV20 {rv20:.1%} ({ratio20:.2f}x) and RV60 {rv60:.1%} ({ratio60:.2f}x)."]
    why.append(f"Straddle implies ±{quote.implied_move_pct:.2%} over {h} trading day(s); "
               f"20d realized vol implies ±{rv_move20:.2%}.")
    if np.isfinite(horizon_pctile):
        why.append(f"The implied move sits at the {ordinal(horizon_pctile)} percentile of actual "
                   f"{h}-day moves over the past ~2 years.")
    if h <= 2 and quote.implied_move_pct >= p_event:
        why.append(f"Front expiry prices a move at or above the {ordinal(config.EVENT_PCTILE)}-percentile single-day move "
                   f"({p_event:.2%}) - the market is pricing a catalyst.")
    return {
        "rv20": rv20, "rv60": rv60, "iv": quote.implied_vol, "iv_rv20": ratio20, "iv_rv60": ratio60,
        "blended_ratio": blended, "rv_implied_move20": rv_move20, "p_event_1d": p_event,
        "one_day_quantiles": one_day.quantile([0.5, 0.75, 0.9, 0.95, 0.99]),
        "horizon_moves": horizon, "one_day_moves": one_day, "horizon_pctile": horizon_pctile,
        "verdict": verdict, "rationale": why,
    }


def term_structure(quotes: list[StraddleQuote]) -> pd.DataFrame:
    """Implied move and vol by expiry. Forward vol between expiries exposes event kinks."""
    if not quotes:
        return pd.DataFrame()
    df = pd.DataFrame([{"expiry": q.expiry, "dte": q.dte_trading, "implied_move_pct": q.implied_move_pct,
                        "implied_vol": q.implied_vol, "straddle": q.straddle} for q in quotes])
    df = df.sort_values("dte").reset_index(drop=True)
    # Forward variance between consecutive expiries: (s2^2 T2 - s1^2 T1) / (T2 - T1).
    var_t = df["implied_vol"] ** 2 * df["dte"]
    fwd = np.sqrt((var_t.diff() / df["dte"].diff()).clip(lower=0))
    fwd.iloc[0] = df["implied_vol"].iloc[0]
    df["forward_vol"] = fwd
    return df
