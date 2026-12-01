"""CFTC Commitments of Traders: how speculators, hedgers and small traders are positioned."""
from __future__ import annotations

import numpy as np
import pandas as pd

from sources import COT_GROUPS, normalize_cot

REPORT_LABELS = {"legacy": "Legacy (all futures)", "tff": "Financial futures (TFF)", "disagg": "Commodities (Disaggregated)"}
DESCRIPTIONS = {
    "Speculators": "Non-commercial: funds/CTAs, the classic 'large speculator'",
    "Hedgers": "Commercial: producers/users hedging business exposure",
    "Small traders": "Non-reportable: positions below CFTC reporting size (retail proxy)",
    "Leveraged funds": "Hedge funds & CTAs - the fast money in financial futures",
    "Asset managers": "Pensions, insurers, mutual funds - slow, real money",
    "Dealers": "Banks' derivatives desks - usually the other side of client flow",
    "Managed money": "Hedge funds & CTAs in commodities - the trend followers",
    "Producers": "Producers, merchants, processors, users - physical hedgers",
    "Swap dealers": "Banks hedging commodity swaps they sold to clients",
}

GROUPS = list(COT_GROUPS["legacy"])          # back-compat: legacy group names


def _norm(df: pd.DataFrame, report: str) -> pd.DataFrame:
    """Accept either a raw CFTC frame or an already-normalized one."""
    if any(c.endswith("_long") for c in df.columns) and "date" in df.columns:
        return df
    return normalize_cot(df, report)


def groups_in(df: pd.DataFrame, report: str = "legacy") -> list[str]:
    return [g for g in COT_GROUPS[report] if f"{g}_long" in df.columns]


def summarize(df: pd.DataFrame, markets: dict[str, str], report: str = "legacy") -> pd.DataFrame:
    """One row per market: % long for each group, weekly change, 3y percentile of net position, 4w net change."""
    df = _norm(df, report)
    groups = groups_in(df, report)
    rows = []
    for name, code in markets.items():
        d = df[df["cftc_contract_market_code"] == code].sort_values("date")
        if len(d) < 2:
            continue
        last, prev = d.iloc[-1], d.iloc[-2]
        row = {"market": name, "code": code, "date": last["date"], "report": report}
        for g in groups:
            lc, sc = f"{g}_long", f"{g}_short"
            L, Sh, pL, pS = last[lc], last[sc], prev[lc], prev[sc]
            row[f"{g}_long_pct"] = L / (L + Sh) * 100 if (L + Sh) else np.nan
            row[f"{g}_chg"] = row[f"{g}_long_pct"] - (pL / (pL + pS) * 100 if (pL + pS) else np.nan)
            net = (d[lc] - d[sc]) / d["open_interest_all"].replace(0, np.nan)
            row[f"{g}_net_pctile"] = float((net <= net.iloc[-1]).mean() * 100)
            row[f"{g}_net_4w_chg"] = float((net.iloc[-1] - net.iloc[-5]) * 100) if len(net) > 5 else np.nan
        row["tags"] = tags(row, groups)
        rows.append(row)
    return pd.DataFrame(rows)


def tags(row: dict, groups: list[str] | None = None) -> list[tuple[str, str]]:
    """Plain-English flags: (text, tone) where tone is 'bull', 'bear' or 'info'."""
    groups = groups or GROUPS
    out = []
    for g in groups[:2]:                                  # the two big groups of each report
        p = row.get(f"{g}_net_pctile")
        if p is not None and p >= 95:
            out.append((f"{g} most long in 3y", "bull"))
        elif p is not None and p <= 5:
            out.append((f"{g} most short in 3y", "bear"))
    s_long, r_long = row.get(f"{groups[0]}_long_pct", 50), row.get("Small traders_long_pct", 50)
    if (s_long - 50) * (r_long - 50) < 0 and abs(r_long - 50) > 8:
        out.append((f"Retail against {groups[0].lower()}", "info"))
    return out


def history(df: pd.DataFrame, code: str, report: str = "legacy") -> pd.DataFrame:
    df = _norm(df, report)
    d = df[df["cftc_contract_market_code"] == code].sort_values("date").set_index("date")
    out = pd.DataFrame(index=d.index)
    for g in groups_in(df, report):
        out[g] = (d[f"{g}_long"] - d[f"{g}_short"]) / d["open_interest_all"].replace(0, np.nan) * 100
    return out
