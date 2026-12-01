"""Catalysts, scenarios and region notes.

Rule-based by default. If ANTHROPIC_API_KEY is set (and the `anthropic` package is installed), Claude writes the
macro-pilot catalysts and scenarios from the live headlines and data instead. Nothing here places trades.
"""
from __future__ import annotations

import json
import os
import re

import numpy as np
import pandas as pd

import config

# keyword -> assets it typically moves (used to tag headlines; no direction is implied)
ASSET_KEYWORDS = {
    "DXY": ["dollar", "fed", "treasury", "tariff", "powell", "warsh", "payroll", "jobs report"],
    "US10Y": ["treasury", "yield", "bond", "fed", "inflation", "cpi", "pce", "deficit", "auction"],
    "SP500": ["stocks", "s&p", "wall street", "earnings", "tariff", "recession"],
    "NASDAQ": ["nasdaq", "tech", "chip", "ai ", "nvidia", "semiconductor", "apple", "microsoft"],
    "EURUSD": ["ecb", "euro", "lagarde", "germany", "eurozone"],
    "GBPUSD": ["boe", "bank of england", "sterling", "pound", "gilt", "uk "],
    "USDJPY": ["boj", "yen", "japan", "ueda", "jgb"],
    "GOLD": ["gold", "safe haven", "geopolit", "real yield"],
    "OIL": ["oil", "opec", "crude", "brent", "iran", "hormuz", "saudi"],
    "COPPER": ["copper", "china", "metals"],
    "BTC": ["bitcoin", "crypto"],
}
TICKER_TAGS = {"^TNX": "US10Y", "DX-Y.NYB": "DXY", "ES=F": "SP500", "^GSPC": "SP500", "SPY": "SP500", "NQ=F": "NASDAQ",
               "^NDX": "NASDAQ", "EURUSD=X": "EURUSD", "GBPUSD=X": "GBPUSD", "USDJPY=X": "USDJPY", "GC=F": "GOLD",
               "CL=F": "OIL", "BZ=F": "OIL", "HG=F": "COPPER", "BTC-USD": "BTC", "AUDUSD=X": "AUDUSD", "^GDAXI": "DAX"}


def tag_headline(h: dict) -> list[str]:
    title = " " + h.get("title", "").lower() + " "
    tags = {TICKER_TAGS[t] for t in h.get("tickers", []) if t in TICKER_TAGS}
    for asset, kws in ASSET_KEYWORDS.items():
        if any(k in title for k in kws):
            tags.add(asset)
    return sorted(tags)


def region_headlines(feed: list[dict], region: str, n: int = 6) -> list[dict]:
    kws = config.REGIONS[region]["keywords"]
    return [h for h in feed if any(k in (" " + h["title"].lower() + " ") for k in kws)][:n]


# --------------------------------------------------------------------------------------
# Rule-based scenarios (always available)
# --------------------------------------------------------------------------------------
def rule_scenarios(ctx: dict) -> list[dict]:
    """Scenario cards from the data. ctx keys (all optional): fed_path (DataFrame), curve_bp, oil_20d, dxy_20d,
    gold_20d, real10, vix, hy_bp, cpi_yoy."""
    out = []
    fp = ctx.get("fed_path")
    if fp is not None and len(fp):
        m = fp.iloc[0]
        out.append({"title": f"FOMC {m['meeting']:%b %d}: market leans {m['call'].lower()} "
                             f"({m['prob_move']:.0f}% odds of a {m['direction']})",
                    "likelihood": f"{max(m['prob_move'], 100 - m['prob_move']):.0f}%",
                    "body": f"Fed funds futures imply {m['implied_rate']:.2f}% after the meeting "
                            f"({m['change_bp']:+.0f}bp). Surprises vs this pricing move the front end first.",
                    "implications": [("DXY", "up" if m['change_bp'] > 0 else "down", "rate differential"),
                                     ("US2Y", "up" if m['change_bp'] > 0 else "down", "front-end repricing"),
                                     ("GOLD", "down" if m['change_bp'] > 0 else "up", "real-rate channel"),
                                     ("SP500", "down" if m['change_bp'] > 0 else "up", "discount-rate channel")],
                    "confirm": "Fed speakers, CPI and payrolls before the meeting."})
    c = ctx.get("curve_bp")
    if c is not None:
        out.append({"title": "Yield curve " + ("inverted - recession signal still on" if c < 0 else
                                               "positively sloped - growth/term-premium regime"),
                    "likelihood": "current state", "body": f"2s10s at {c:+.0f}bp.",
                    "implications": [("BANKS", "up" if c > 0 else "down", "net interest margin"),
                                     ("US10Y", "up" if c > 0 else "down", "term premium")],
                    "confirm": "Direction of the long end on data surprises."})
    o = ctx.get("oil_20d")
    if o is not None and abs(o) > 5:
        out.append({"title": f"Oil {'shock' if o > 0 else 'slide'}: WTI {o:+.1f}% in 20 sessions",
                    "likelihood": "in progress", "body": "Energy moves feed headline inflation and terms of trade.",
                    "implications": [("OIL", "up" if o > 0 else "down", "momentum"),
                                     ("USDCAD", "down" if o > 0 else "up", "CAD terms of trade"),
                                     ("BREAKEVENS", "up" if o > 0 else "down", "headline inflation")],
                    "confirm": "Inventories, OPEC+ communications, shipping lanes."})
    r = ctx.get("real10")
    g = ctx.get("gold_20d")
    if r is not None and g is not None:
        out.append({"title": f"Gold vs real yields: 10Y real {r:.2f}%, gold {g:+.1f}% (20d)",
                    "likelihood": "current state",
                    "body": "Gold usually trades inversely to real yields; when both rise together, "
                            "central-bank/haven demand is dominating.",
                    "implications": [("GOLD", "down" if r > 2 else "up", "opportunity cost")],
                    "confirm": "TIPS yields and central-bank buying."})
    v = ctx.get("vix")
    if v is not None and v > 22:
        out.append({"title": f"Risk-off regime: VIX {v:.1f}", "likelihood": "current state",
                    "body": "Elevated implied vol: correlations rise, carry trades unwind.",
                    "implications": [("USDJPY", "down", "carry unwind"), ("SP500", "down", "de-risking"),
                                     ("GOLD", "up", "haven")],
                    "confirm": "VIX term structure (inversion = acute stress)."})
    return out


# --------------------------------------------------------------------------------------
# Optional: Claude-written narratives
# --------------------------------------------------------------------------------------
def ai_available() -> bool:
    import config
    key = config.secret("ANTHROPIC_API_KEY")
    if not key:
        return False
    os.environ.setdefault("ANTHROPIC_API_KEY", key)          # the anthropic client reads it from the environment
    try:
        import anthropic  # noqa: F401
        return True
    except ImportError:
        return False


def _extract_json(text: str):
    m = re.search(r"\{.*\}|\[.*\]", text, re.S)
    return json.loads(m.group(0)) if m else None


def ai_pilot(headlines: list[str], data_lines: list[str]) -> dict | None:
    """Ask Claude for catalysts + scenarios as JSON. Returns None if unavailable or on any error."""
    if not ai_available():
        return None
    import anthropic
    prompt = (
        "You are a macro strategist writing a morning desk note. Using ONLY the headlines and market data below, "
        "return JSON with keys 'catalysts' (list of up to 5 objects: title, summary (2 sentences), "
        "assets (list of objects: asset, direction 'up'|'down'|'mixed')) and 'scenarios' (list of 2-4 objects: "
        "title, likelihood ('low'|'moderate'|'high'), body (2 sentences), implications (list of objects: asset, "
        "direction, reason), confirm (what would confirm or invalidate it)). Be specific, cite the data, no advice.\n\n"
        "HEADLINES:\n- " + "\n- ".join(headlines[:20]) + "\n\nDATA:\n- " + "\n- ".join(data_lines))
    try:
        client = anthropic.Anthropic()
        msg = client.messages.create(model=config.AI_MODEL, max_tokens=2000,
                                     messages=[{"role": "user", "content": prompt}])
        return _extract_json(msg.content[0].text)
    except Exception:
        return None
