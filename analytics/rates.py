"""Central banks and what the market is pricing for the Fed (fed funds futures, CME-FedWatch method)."""
from __future__ import annotations

import calendar

import numpy as np
import pandas as pd

import config

MONTH_CODES = "FGHJKMNQUVXZ"


def central_bank_table(fred: dict[str, pd.Series], today: pd.Timestamp | None = None) -> pd.DataFrame:
    """`outdated`: the rate is hand-kept in config and its next decision date has passed, so it may have changed."""
    today = (today or pd.Timestamp.today()).normalize()
    rows = []
    for code, name, ccy, region, rate, last_move, nxt, fred_id in config.CENTRAL_BANKS:
        src = "config"
        if fred_id and fred_id in fred and not fred[fred_id].dropna().empty:
            rate, src = float(fred[fred_id].dropna().iloc[-1]), f"FRED {fred_id}"
        nd = pd.Timestamp(nxt)
        rows.append({"code": code, "bank": name, "ccy": ccy, "region": region, "rate": rate, "last_move": last_move,
                     "next": nd, "days": (nd - today).days, "source": src,
                     "outdated": src == "config" and nd < today})
    return pd.DataFrame(rows)


def ff_contracts(months: int = 9, today: pd.Timestamp | None = None) -> list[tuple[str, pd.Timestamp]]:
    """Yahoo tickers for the next `months` 30-day fed funds futures, e.g. ZQZ26.CBT."""
    today = (today or pd.Timestamp.today()).normalize()
    out = []
    for i in range(months):
        m = (today + pd.DateOffset(months=i)).replace(day=1)
        out.append((f"ZQ{MONTH_CODES[m.month - 1]}{m.year % 100:02d}.CBT", m))
    return out


def fed_path(contract_prices: dict[str, float], effr: float, today: pd.Timestamp | None = None,
             step: float = 0.25) -> pd.DataFrame:
    """Implied policy rate after each upcoming FOMC meeting.

    A fed funds future settles at 100 - average effective rate over its month. For a month with a meeting on
    day d (of N days), avg = r_pre * d/N + r_post * (N-d)/N, so r_post = (avg - r_pre*d/N) / (1 - d/N).
    Meetings are chained: each meeting's r_post becomes the next meeting's r_pre (start = today's EFFR).
    """
    today = (today or pd.Timestamp.today()).normalize()
    avg = {}
    for t, m in ff_contracts(12, today):
        if t in contract_prices and np.isfinite(contract_prices[t]):
            avg[(m.year, m.month)] = 100 - contract_prices[t]
    rows, r_pre = [], effr
    for ds in config.FOMC_DATES:
        d = pd.Timestamp(ds)
        if d < today:
            continue
        key = (d.year, d.month)
        nxt = (d + pd.DateOffset(months=1))
        if key not in avg:
            break
        N = calendar.monthrange(d.year, d.month)[1]
        frac = d.day / N                        # decision effective the day after the meeting
        if frac > 0.85 and (nxt.year, nxt.month) in avg:
            r_post = avg[(nxt.year, nxt.month)]  # late-month meeting: next month's contract is cleaner
        else:
            r_post = (avg[key] - r_pre * frac) / (1 - frac)
        move = r_post - r_pre
        p = min(abs(move) / step, 1.0) * 100
        rows.append({"meeting": d, "implied_rate": r_post, "change_bp": move * 100,
                     "cum_change_bp": (r_post - effr) * 100,
                     "call": ("Hike" if move > 0 else "Cut") if p >= 50 else "Hold",
                     "prob_move": p, "direction": "hike" if move > 0 else "cut"})
        r_pre = r_post
    return pd.DataFrame(rows)


def two_year_gap(two_year: pd.Series, policy_upper: pd.Series) -> pd.DataFrame:
    """2Y yield minus policy rate mid: >0 means the market expects hikes over 2 years, <0 cuts."""
    pol = policy_upper.reindex(two_year.index, method="ffill") - 0.125
    return pd.DataFrame({"2Y": two_year, "policy_mid": pol, "gap_bp": (two_year - pol) * 100}).dropna()
