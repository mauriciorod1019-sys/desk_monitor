"""Turn an engine signal into an institutional trade idea: catalyst, variant view, expression, entry / target /
invalidation, risk-reward and the key cross-asset risk - the format a salesperson would pitch to a client."""
from __future__ import annotations

import numpy as np
import pandas as pd

import config
from analytics import econ_calendar as ec

CCY_BANK = {r[2]: (r[0], r[6]) for r in config.CENTRAL_BANKS}          # "EUR" -> ("ECB", "2026-12-17")
US_LINKED = {"EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "NZDUSD", "GOLD", "SILVER", "SP500",
             "NASDAQ", "BTC"}

KEY_RISK = {
    "USDJPY": "US-Japan rate spread and Japanese MoF intervention risk above ~155-160",
    "EURUSD": "US 2Y yields / a hawkish Fed repricing lifts the dollar",
    "GBPUSD": "UK gilt volatility and the BoE path vs the Fed",
    "AUDUSD": "China growth data and global risk appetite (AUD trades as a risk proxy)",
    "NZDUSD": "Global risk appetite and dairy / China demand",
    "USDCAD": "Oil prices - CAD tracks crude",
    "USDCHF": "Safe-haven flows: a risk-off shock strengthens CHF",
    "GOLD": "Real yields (10Y TIPS): a rise raises the cost of holding gold",
    "SILVER": "Real yields plus industrial demand - silver is half precious, half base metal",
    "WTI": "OPEC+ supply decisions and a growth scare hitting demand",
    "COPPER": "China property / credit data and the dollar",
    "SP500": "Real yields and credit spreads: HY OAS widening usually leads equity drawdowns",
    "NASDAQ": "Real yields - long-duration tech is the most rate-sensitive part of the market",
    "DAX": "EURUSD and China demand for German exports",
    "BTC": "Liquidity and risk appetite - correlation with the Nasdaq rises in sell-offs",
}


FX_CCYS = {"USD", "EUR", "JPY", "GBP", "AUD", "NZD", "CAD", "CHF", "CNH", "SEK", "NOK", "MXN"}


def _ccys(asset: str) -> list[str]:
    """['EUR', 'USD'] for an FX pair like EURUSD; [] for anything else (COPPER and NASDAQ are six letters too)."""
    a = asset.upper()
    return [a[:3], a[3:]] if len(a) == 6 and a[:3] in FX_CCYS and a[3:] in FX_CCYS else []


def catalysts(asset: str, today: pd.Timestamp | None = None, horizon_days: int = 21) -> list[tuple[pd.Timestamp, str]]:
    """Scheduled events inside the holding horizon that matter for this asset, soonest first."""
    today = (today or pd.Timestamp.today()).normalize()
    end = today + pd.Timedelta(days=horizon_days)
    ev = []
    if asset in US_LINKED or asset in ("WTI", "COPPER"):
        ev += [(pd.Timestamp(d), e) for d, _, e in ec.releases(today, end + pd.Timedelta(hours=23), tier=1)]
    for c in _ccys(asset):
        if c in CCY_BANK and c != "USD":
            bank, d = CCY_BANK[c]
            ev.append((pd.Timestamp(d), f"{bank} decision"))
    if asset == "DAX":
        bank, d = CCY_BANK["EUR"]
        ev.append((pd.Timestamp(d), f"{bank} decision"))
    if asset == "WTI":                                                  # EIA inventories every Wednesday
        wed = today + pd.Timedelta(days=(2 - today.weekday()) % 7)
        ev.append((wed, "EIA crude inventories"))
    return sorted({(d, e) for d, e in ev if today <= d <= end})


def expression(sig) -> str:
    a, long = sig.asset, sig.direction == "LONG"
    if _ccys(a):
        opt = "call" if long else "put"
        return (f"Spot {a[:3]}/{a[3:]} {'long' if long else 'short'} (or 1M forward). Options alternative: 1M {a} "
                f"{opt} spread - defined risk through the event.")
    if sig.ticker.endswith("=F") or a in ("SP500", "NASDAQ"):
        return f"Front-month future ({sig.ticker}) {'long' if long else 'short'}, sized to the stop."
    if a == "BTC":
        return f"Spot or CME futures {'long' if long else 'short'}; size small - 24/7 gap risk."
    return f"Cash index / ETF {'long' if long else 'short'} ({sig.ticker})."


def variant_view(sig) -> str:
    """Why this is a view and not the consensus: lead with the strongest factor, then the crowd (COT) if present."""
    comps = sorted(sig.components.items(), key=lambda kv: -abs(kv[1]))
    if not comps:
        return "No factor detail."
    from analytics.signals import FACTOR_LABELS
    lead = ", ".join(FACTOR_LABELS.get(k, k).lower() for k, v in comps[:2] if abs(v) > 0.05) or "a mixed factor read"
    txt = f"Driven by {lead}."
    pos = sig.components.get("positioning")
    if pos is not None and abs(pos) > 0.2:
        with_crowd = np.sign(pos) == (1 if sig.direction == "LONG" else -1)
        txt += (" Specs are moving the same way (momentum in flows)." if with_crowd else
                " Against the crowd: speculators lean the other way - squeeze risk works for us if we're right.")
    return txt


def build(sig, today: pd.Timestamp | None = None) -> dict:
    long = sig.direction == "LONG"
    risk = abs(sig.entry - sig.stop)
    rr = abs(sig.target - sig.entry) / risk if risk else np.nan
    cats = catalysts(sig.asset, today)
    if cats:
        d, e = cats[0]
        catalyst = f"{e} ({d:%b %d})" + (f", then {cats[1][1]} ({cats[1][0]:%b %d})" if len(cats) > 1 else "")
    else:
        catalyst = "No scheduled catalyst inside the hold - a factor-driven setup, so size smaller."
    dec = 4 if sig.entry < 10 else 2
    return {"catalyst": catalyst, "variant": variant_view(sig), "expression": expression(sig),
            "entry": sig.entry, "target": sig.target, "stop": sig.stop, "rr": rr,
            "invalidation": f"Daily close {'below' if long else 'above'} {sig.stop:,.{dec}f} "
                            f"({config.STOP_ATR:g} ATR) - the thesis is wrong, not just early.",
            "key_risk": KEY_RISK.get(sig.asset, "A broad risk-off move (VIX spike, credit widening).")}
