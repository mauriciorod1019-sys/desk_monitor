"""Arenas for the For You feed: what to search for, starter shows/channels, and keywords that define each arena.

Discovery is live: podcast episodes come from Apple's public iTunes Search API (keyword search across every show),
YouTube videos from channel RSS feeds (and, if you add a free YOUTUBE_API_KEY, keyword search across all of YouTube).
Shows and channels you like get pulled in more; ones you dislike fade out.
"""
from __future__ import annotations

# arena -> searches (run live), starter podcasts (by name), starter YouTube channels (handle or /c/ path),
#          keywords (used to tag any item and to learn what you like)
ARENAS = {
    "Markets & macro": {
        "queries": ["federal reserve interest rates", "treasury bond market", "inflation economy markets"],
        "podcasts": ["Odd Lots", "Macro Musings", "Forward Guidance", "Goldman Sachs Exchanges", "Macro Voices"],
        "youtube": ["@Fedguy12", "@ForwardGuidanceBW", "c/PatrickBoyleOnFinance"],
        "keywords": ["fed", "rates", "inflation", "treasury", "bond", "yield", "macro", "dollar", "recession", "cpi",
                     "central bank", "economy", "oil", "gold", "liquidity"],
    },
    "Sales & trading / Wall Street careers": {
        "queries": ["sales and trading career", "trading floor wall street", "finance interview tips"],
        "podcasts": [], "youtube": [],
        "keywords": ["trading", "trader", "sales", "desk", "wall street", "bank", "interview", "career", "superday",
                     "analyst", "goldman", "morgan stanley", "jpmorgan"],
    },
    "Investing & stock picking": {
        "queries": ["stock pitch investing", "hedge fund manager interview", "company deep dive business"],
        "podcasts": ["Invest Like the Best", "Acquired"], "youtube": [],
        "keywords": ["stock", "investing", "investor", "valuation", "earnings", "hedge fund", "portfolio", "equity",
                     "company", "moat", "returns"],
    },
    "Options, vol & quant": {
        "queries": ["options volatility trading", "systematic trend following", "quantitative trading"],
        "podcasts": ["Top Traders Unplugged", "Flirting with Models"], "youtube": [],
        "keywords": ["options", "volatility", "vix", "quant", "systematic", "trend", "derivatives", "gamma", "risk"],
    },
    "Private equity & owning businesses": {
        "queries": ["buying a small business acquisition", "private equity deals", "entrepreneurship through acquisition"],
        "podcasts": ["Acquiring Minds"], "youtube": [],
        "keywords": ["private equity", "acquisition", "small business", "buyout", "deal", "owner", "entrepreneur",
                     "cash flow", "search fund", "laundromat", "hvac", "car wash"],
    },
    "Self-improvement & performance": {
        "queries": ["habits discipline productivity", "mental performance focus", "high performance mindset"],
        "podcasts": ["Huberman Lab", "The Tim Ferriss Show"], "youtube": [],
        "keywords": ["habit", "discipline", "focus", "mindset", "productivity", "sleep", "performance", "confidence",
                     "motivation", "learning", "stress", "goals"],
    },
    "Sales, communication & networking": {
        "queries": ["sales skills persuasion", "public speaking communication", "networking career advice"],
        "podcasts": [], "youtube": [],
        "keywords": ["sales", "persuasion", "communication", "speaking", "networking", "negotiation", "pitch",
                     "storytelling", "influence"],
    },
    "Baseball & pitching": {
        "queries": ["pitching velocity training", "baseball pitching development"],
        "podcasts": [], "youtube": [],
        "keywords": ["pitching", "pitcher", "velocity", "baseball", "mlb", "throwing", "arm", "mound", "spin"],
    },
    "Golf": {
        "queries": ["golf course management", "golf improvement tips"],
        "podcasts": [], "youtube": [],
        "keywords": ["golf", "swing", "putting", "course management", "handicap", "driver", "short game"],
    },
}
DEFAULT_INTEREST = {"Markets & macro": 5, "Sales & trading / Wall Street careers": 5, "Investing & stock picking": 4,
                    "Options, vol & quant": 3, "Private equity & owning businesses": 3,
                    "Self-improvement & performance": 4, "Sales, communication & networking": 3,
                    "Baseball & pitching": 2, "Golf": 1}
