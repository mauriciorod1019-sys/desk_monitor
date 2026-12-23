"""Desk configuration: ticker baskets, lookback windows, thresholds and display palette."""
from __future__ import annotations

# --------------------------------------------------------------------------------------
# Ticker baskets
# --------------------------------------------------------------------------------------
BASKETS: dict[str, list[str]] = {
    "Macro / Rates": ["SPY", "QQQ", "IWM", "TLT", "IEF", "USO", "GLD", "^VIX", "^TNX"],
    "Boston Healthcare / Biotech": ["XBI", "IBB", "VRTX", "MRNA", "LLY", "TMO"],
}
BASKETS["Combined"] = BASKETS["Macro / Rates"] + BASKETS["Boston Healthcare / Biotech"]

RATES_TICKER = "^TNX"                       # always loaded for the rate-shock study
YIELD_TICKERS = {"^IRX", "^FVX", "^TNX", "^TYX"}   # quoted in yield %, so changes are in bp
NO_OPTIONS = {"^VIX", "^TNX", "^IRX", "^FVX", "^TYX"}  # index tickers with no yfinance chains

# --------------------------------------------------------------------------------------
# Lookback windows (trading days unless noted)
# --------------------------------------------------------------------------------------
DAILY_HISTORY_PERIOD = "2y"     # yfinance period for daily OHLCV
INTRADAY_PERIOD = "60d"         # yfinance caps 5m bars at 60 calendar days
INTRADAY_INTERVAL = "5m"
TRADING_DAYS = 252

RV_SHORT = 20                   # realized vol windows
RV_LONG = 60
EVENT_DIST_LOOKBACK = 504       # ~2y of daily moves for the move distribution
EVENT_PCTILE = 90               # reference percentile for "event-size" moves

CORR_SHORT = 20
CORR_LONG = 60
REGIME_SHIFT_THRESHOLD = 0.30   # |20d - 60d corr| flagged as a regime shift
TNX_SHOCK_BP = 8.0              # 10Y yield move that counts as a rate shock

ADV_WINDOW = 20                 # average daily volume window
BUCKET_MINUTES = 30
SESSION_OPEN = "09:30"
SESSION_CLOSE = "16:00"

# --------------------------------------------------------------------------------------
# Rich / cheap and execution parameters
# --------------------------------------------------------------------------------------
RICH_RATIO = 1.25               # implied vol / realized vol at or above -> RICH
CHEAP_RATIO = 0.85              # at or below -> CHEAP
WIDE_SPREAD_PCT = 0.25          # option (ask-bid)/mid above this -> illiquid quote warning
MAX_EXPIRIES_TERM = 6           # expiries used for the implied-move term structure

DEFAULT_PARTICIPATION = 0.10    # 10% of bucket volume
IMPACT_COEFF = 0.8              # Y in the square-root impact law (empirical range ~0.5-1.0)
DEFAULT_HALF_SPREAD_BPS = 2.0   # fallback when the high-low spread estimator is unusable
LARGE_ORDER_ADV = 0.10          # order above 10% ADV -> multi-day / high-impact warning

# --------------------------------------------------------------------------------------
# Dark-mode palette (validated categorical order, fixed; status colors reserved)
# --------------------------------------------------------------------------------------
SERIES = ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#0ca30c", "#9085e9", "#e66767"]
STATUS = {"good": "#0ca30c", "warning": "#fab219", "serious": "#ec835a", "critical": "#d03b3b"}
DIVERGING = [[0.0, "#2a78d6"], [0.5, "#383835"], [1.0, "#e34948"]]
SURFACE = "#1a1a19"
TEXT = "#f0efec"
TEXT_MUTED = "#c3c2b7"
GRID = "rgba(195,194,183,0.12)"

# --------------------------------------------------------------------------------------
# Morning briefing
#   kind: "yield" (CBOE yield index, % level, change in bp) | "price" (% change)
#         "vol" (change in points) | "fred_yield" (FRED % series, change in bp)
#         "fred_spread" (FRED OAS in %, shown in bp)
# --------------------------------------------------------------------------------------
BRIEFING_DESKS: dict[str, list[tuple[str, str, str, int]]] = {
    "Rates": [
        ("2YY=F", "UST 2Y", "yield", 2),          # CME Micro 2Y yield futures (near 24h); falls back to FRED
        ("10Y=F", "UST 10Y", "yield", 2),         # CME Micro 10Y yield futures; falls back to ^TNX
        ("^TYX", "UST 30Y", "yield", 2),
        ("T10YIE", "10Y breakeven", "fred_yield", 2),
    ],
    "FX": [
        ("DX-Y.NYB", "Dollar index", "price", 2),
        ("USDJPY=X", "USD/JPY", "price", 2),
        ("EURUSD=X", "EUR/USD", "price", 4),
        ("GBPUSD=X", "GBP/USD", "price", 4),
        ("USDCNH=X", "USD/CNH", "price", 4),
    ],
    "US equities": [
        ("ES=F", "S&P futures", "price", 2),
        ("NQ=F", "Nasdaq futures", "price", 2),
        ("^GSPC", "S&P 500", "price", 2),
        ("^NDX", "Nasdaq-100", "price", 2),
        ("^RUT", "Russell 2000", "price", 2),
    ],
    "Commodities": [
        ("GC=F", "Gold", "price", 1),
        ("SI=F", "Silver", "price", 2),
        ("HG=F", "Copper", "price", 3),
        ("CL=F", "WTI crude", "price", 2),
        ("BZ=F", "Brent crude", "price", 2),
        ("NG=F", "Nat gas", "price", 3),
    ],
    "Asia": [
        ("^N225", "Nikkei 225", "price", 0),
        ("^HSI", "Hang Seng", "price", 0),
        ("000001.SS", "Shanghai Comp", "price", 1),
        ("^KS11", "KOSPI", "price", 1),
    ],
    "Europe": [
        ("^STOXX50E", "Euro Stoxx 50", "price", 1),
        ("^GDAXI", "DAX", "price", 0),
        ("^FTSE", "FTSE 100", "price", 1),
        ("^FCHI", "CAC 40", "price", 1),
    ],
    "Credit": [
        ("BAMLH0A0HYM2", "HY spread", "fred_spread", 0),
        ("BAMLC0A0CM", "IG spread", "fred_spread", 0),
        ("HYG", "HYG", "price", 2),
        ("LQD", "LQD", "price", 2),
    ],
    "Volatility": [
        ("^VIX", "VIX", "vol", 2),
        ("^VIX3M", "VIX 3M", "vol", 2),
        ("^MOVE", "MOVE (rates vol)", "vol", 1),
        ("BTC-USD", "Bitcoin", "price", 0),
    ],
}
# FRED monthly index levels: label -> (unadjusted, seasonally adjusted). The reported yearly rate uses the first and the
# monthly change the second; mixing them puts the yearly rate off by a tenth in some months.
INFLATION_SERIES = {"CPI": ("CPIAUCNS", "CPIAUCSL"), "Core CPI": ("CPILFENS", "CPILFESL")}
INFLATION_IDS = tuple(s for pair in INFLATION_SERIES.values() for s in pair)
SECTOR_ETFS = {"XLK": "Tech", "XLC": "Comm", "XLY": "Disc", "XLF": "Fins", "XLI": "Indus", "XLV": "Health",
               "XLP": "Staples", "XLE": "Energy", "XLB": "Materials", "XLRE": "Real Est", "XLU": "Utilities"}
NEWS_TICKERS = ["^GSPC", "SPY", "^TNX", "DX-Y.NYB", "CL=F", "GC=F", "XBI"]
# Top 5 headlines: news searches (Google News, Bing as backup). Every result is then graded for every slot.
_WIRES = "(site:reuters.com OR site:cnbc.com OR site:bloomberg.com)"
HEADLINE_SEARCHES = {
    "macro": f"{_WIRES} (stocks OR futures) (Fed OR yields OR jobs OR inflation OR tariffs)",
    "deals": "(site:reuters.com OR site:wsj.com OR site:ft.com OR site:bloomberg.com OR site:cnbc.com) "
             "(acquire OR merger OR takeover OR IPO OR \"share offering\")",
    "calls": "(site:reuters.com OR site:cnbc.com OR site:marketwatch.com OR site:barrons.com) "
             "(guidance OR forecast OR upgrade OR downgrade) shares",
    "press releases": "(site:businesswire.com OR site:prnewswire.com OR site:globenewswire.com) (NYSE OR NASDAQ) "
                      "(\"definitive agreement\" OR \"public offering\" OR \"share repurchase\")",
    "flow": "stocks (\"index rebalance\" OR \"S&P 500 inclusion\" OR \"options expiration\" OR buyback OR "
            "\"fund flows\" OR \"short squeeze\" OR \"equity stake\" OR \"block trade\")",
    "flow (major outlets)": "(site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:barrons.com OR "
                            "site:marketwatch.com OR site:wsj.com) (stake OR buyback OR \"short sellers\" OR \"hedge funds\" "
                            "OR \"fund flows\" OR rebalancing OR \"options expiration\") (stocks OR shares)",
    "sector": "(site:reuters.com OR site:cnbc.com OR site:bloomberg.com OR site:barrons.com OR site:marketwatch.com) "
              "(chip OR AI OR biotech OR healthcare OR bank OR energy OR software) stocks",
    "wildcard": "(site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:ft.com) (Nikkei OR yen OR "
                "\"Bank of Japan\" OR China OR ECB OR STOXX OR oil OR copper)",
    "credit": "(site:reuters.com OR site:bloomberg.com OR site:cnbc.com OR site:ft.com) (\"credit spreads\" OR "
              "\"junk bonds\" OR \"private credit\" OR \"corporate bonds\")",
}
CNBC_RSS = "https://www.cnbc.com/id/100003114/device/rss/rss.html"
MOVER_WATCHLIST = ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "JPM", "GS", "MS", "BAC",
                   "XOM", "CVX", "UNH", "LLY", "VRTX", "MRNA", "TMO", "BIIB", "AMD", "NFLX", "COST", "WMT"]

# --- Event calendar (read through analytics/econ_calendar.py). Checked Dec 23, 2026 against:
#     OMB schedule of principal federal economic indicators for 2027 (jobs, CPI, PCE, GDP, retail sales...),
#     bea.gov, census.gov, federalreserve.gov, oui.doleta.gov (claims) and Treasury's tentative auction schedule.
# Next check: Treasury posts new auction dates each quarterly refunding (early Feb); OMB posts 2028 by Sep 30, 2027.
ECON_2026 = [   # (date, ET, name, tier)
    ("2026-12-04", "08:30", "Jobs report (Nov)", 1), ("2026-12-10", "08:30", "CPI (Nov)", 1),
    ("2026-12-23", "08:30", "PCE inflation (Nov)", 1), ("2026-12-23", "08:30", "GDP Q3 (3rd est.)", 2),
    ("2026-12-23", "08:30", "Durable goods (Nov)", 2), ("2026-12-23", "10:00", "New home sales (Nov)", 3),
]
ECON_2027 = [   # (name, ET, tier, months between the data and its release, day of each month Jan-Dec; 0 = none)
    ("Jobs report", "08:30", 1, 1, [8, 5, 5, 2, 7, 4, 2, 6, 3, 8, 5, 3]),
    ("CPI", "08:30", 1, 1, [13, 11, 10, 13, 12, 10, 14, 11, 14, 14, 10, 10]),
    ("PCE inflation", "08:30", 1, 1, [28, 25, 31, 29, 27, 25, 29, 25, 30, 28, 24, 22]),
    ("GDP", "08:30", 1, 1, [28, 25, 31, 29, 27, 25, 29, 25, 30, 28, 24, 22]),
    ("PPI", "08:30", 2, 1, [14, 12, 12, 14, 13, 11, 15, 10, 10, 15, 12, 15]),
    ("Retail sales", "08:30", 2, 1, [15, 17, 16, 16, 14, 16, 16, 16, 16, 15, 16, 15]),
    ("Employment cost index", "08:30", 2, 1, [29, 0, 0, 30, 0, 0, 30, 0, 0, 29, 0, 0]),
    ("Durable goods", "08:30", 2, 1, [27, 25, 25, 27, 27, 25, 28, 25, 27, 27, 24, 22]),
    ("Industrial production", "09:15", 3, 1, [15, 17, 15, 15, 17, 16, 16, 17, 16, 18, 17, 16]),
    ("Housing starts", "08:30", 3, 1, [20, 18, 17, 20, 18, 17, 20, 17, 21, 19, 17, 16]),
    ("New home sales", "10:00", 3, 1, [27, 24, 23, 23, 25, 24, 26, 24, 24, 26, 24, 22]),
    ("Trade balance", "08:30", 3, 2, [7, 4, 9, 6, 5, 9, 7, 5, 8, 6, 4, 7]),
    ("Factory orders", "10:00", 3, 2, [7, 3, 4, 2, 4, 3, 2, 3, 2, 4, 3, 2]),
]
FOMC_DATES = ["2026-12-09", "2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09", "2027-07-28", "2027-09-15",
              "2027-10-27", "2027-11-17"]                   # decision days
CLAIMS_MOVED = {"2026-11-26": "2026-11-25", "2026-12-24": "2026-12-23", "2027-11-11": "2027-11-10",
                "2027-11-25": "2027-11-24"}                 # Thursday -> the day Labor will publish instead
EARLY_CLOSES = [("2026-12-24", "13:00", "US stocks close early (1 PM; bonds 2 PM)", 2),
                ("2026-12-31", "14:00", "Bond market closes early (2 PM)", 3),
                ("2027-11-26", "13:00", "US stocks close early (1 PM; bonds 2 PM)", 2)]
AUCTION_DATES = [(d, t) for t, days in {                    # tentative until Treasury announces each one
    "2-Year": ["2026-12-28", "2027-01-25", "2027-02-23", "2027-03-23", "2027-04-26"],
    "3-Year": ["2027-01-11", "2027-02-09", "2027-03-09", "2027-04-12"],
    "5-Year": ["2026-12-28", "2027-01-26", "2027-02-24", "2027-03-24", "2027-04-26"],
    "7-Year": ["2026-12-29", "2027-01-28", "2027-02-25", "2027-03-25", "2027-04-27"],
    "10-Year": ["2027-01-12", "2027-02-10", "2027-03-10", "2027-04-12"],
    "20-Year": ["2027-01-20", "2027-02-17", "2027-03-16", "2027-04-21"],
    "30-Year": ["2027-01-13", "2027-02-11", "2027-03-11", "2027-04-13"],
    "5-Year TIPS": ["2026-12-23", "2027-04-22"], "10-Year TIPS": ["2027-01-21", "2027-03-18"],
    "30-Year TIPS": ["2027-02-18"]}.items() for d in days]
TREASURYDIRECT_ANNOUNCED = "https://www.treasurydirect.gov/TA_WS/securities/announced"
FED_CALENDAR = "https://www.federalreserve.gov/json/calendar.json"
# If a primary ticker returns nothing or is older than the fallback, use this source instead: key -> (fallback key, kind)
FALLBACKS = {"2YY=F": ("DGS2", "fred_yield"), "10Y=F": ("^TNX", "yield")}

# Live estimates ("nowcasts") of FRED end-of-day series from ETF prices:
#   est = official + sign * (return_a - return_b) / duration      (returns since the official date)
#   Spreads: credit ETF underperforming duration-matched Treasuries -> spread wider (sign -1).
#   Breakeven: TIPS outperforming nominal Treasuries -> breakeven higher (sign +1).
NOWCASTS = {
    "BAMLH0A0HYM2": ("HYG", "IEI", 3.5, -1),   # HY OAS vs 3-7y Treasuries, HY spread duration ~3.5
    "BAMLC0A0CM": ("LQD", "IEF", 8.0, -1),     # IG OAS vs 7-10y Treasuries, IG spread duration ~8
    "T10YIE": ("TIP", "IEF", 6.8, +1),         # 10Y breakeven from TIPS vs nominal, real duration ~6.8
}

# Exchange time zones for tickers whose trading day isn't the New York calendar day (see analytics/sessions.py)
EXCHANGE_TZ = {"^N225": "Asia/Tokyo", "^HSI": "Asia/Hong_Kong", "000001.SS": "Asia/Shanghai", "^KS11": "Asia/Seoul",
               "^AXJO": "Australia/Sydney", "^NZ50": "Pacific/Auckland", "^STOXX50E": "Europe/Berlin",
               "^GDAXI": "Europe/Berlin", "^FTSE": "Europe/London", "^FCHI": "Europe/Paris", "^SSMI": "Europe/Zurich"}
MAX_PRICE_AGE_DAYS = 5          # calendar days; an older last close gets a warning (covers long weekends)
MAX_FRED_AGE_DAYS = {"D": 7, "W": 21, "M": 75}   # same idea for FRED, by how often the series updates

UP_COLOR, DOWN_COLOR = "#1fb866", "#e66767"

# ======================================================================================
# Terminal (v3)
# ======================================================================================
APP_NAME = "Macro Terminal"
TAPE = [("ES=F", "S&P FUT"), ("NQ=F", "NASDAQ FUT"), ("^GDAXI", "DAX"), ("^N225", "NIKKEI"), ("^TNX", "UST10Y"),
        ("DX-Y.NYB", "DXY"), ("EURUSD=X", "EURUSD"), ("USDJPY=X", "USDJPY"), ("GBPUSD=X", "GBPUSD"),
        ("GC=F", "GOLD"), ("SI=F", "SILVER"), ("CL=F", "WTI"), ("BZ=F", "BRENT"), ("HG=F", "COPPER"),
        ("NG=F", "NATGAS"), ("^VIX", "VIX"), ("BTC-USD", "BTC"), ("ETH-USD", "ETH")]

# --- FX: 8 majors; pairs quoted in market convention by this priority
CCYS = ["EUR", "GBP", "AUD", "NZD", "USD", "CAD", "CHF", "JPY"]
CCY_NAMES = {"USD": "US dollar", "EUR": "Euro", "GBP": "British pound", "JPY": "Japanese yen", "CHF": "Swiss franc",
             "CAD": "Canadian dollar", "AUD": "Australian dollar", "NZD": "NZ dollar"}

# --- Central banks. Fed and ECB rates are pulled live from FRED; the rest are maintained here.
#     Rates and next decision dates checked against public sources on Dec 23, 2026 - re-check after each meeting.
#     Once a "next decision" date passes, pages and signals warn that the rate may be out of date.
CENTRAL_BANKS = [
    # code, name, currency, region, rate %, last move, next decision, FRED series for live rate (or None)
    ("FED", "Federal Reserve", "USD", "US", 4.25, "+25bp Dec 9, 2026", "2027-01-27", "DFEDTARU"),
    ("ECB", "European Central Bank", "EUR", "EU", 2.75, "+25bp Dec 17, 2026", "2027-02-04", "ECBDFR"),
    ("BOE", "Bank of England", "GBP", "UK", 4.00, "+25bp Nov 5, 2026", "2027-02-04", None),
    ("BOJ", "Bank of Japan", "JPY", "JP", 1.50, "+25bp Dec 18, 2026", "2027-01-22", None),
    ("BOC", "Bank of Canada", "CAD", "CA", 2.75, "+25bp Dec 9, 2026", "2027-01-27", None),
    ("RBA", "Reserve Bank of Australia", "AUD", "AU", 4.85, "+25bp Nov 3, 2026", "2027-02-09", None),
    ("RBNZ", "Reserve Bank of NZ", "NZD", "NZ", 3.00, "+25bp Dec 9, 2026", "2027-02-10", None),
    ("SNB", "Swiss National Bank", "CHF", "CH", 0.00, "-25bp Jun 2025", "2027-03-18", None),
]
FOMC_DATES = ["2026-12-09", "2027-01-27", "2027-03-17", "2027-04-28", "2027-06-09", "2027-07-28",
              "2027-09-15", "2027-11-17"]

# --- Regions for the world map / indicators
REGIONS = {
    "US": {"name": "United States", "ccy": "USD", "iso": ["USA"], "index": "^GSPC", "keywords": ["fed", "u.s.", "us ", "treasury", "powell", "warsh", "wall street", "american"]},
    "EU": {"name": "Euro area", "ccy": "EUR", "index": "^STOXX50E",
           "iso": ["DEU", "FRA", "ITA", "ESP", "NLD", "BEL", "AUT", "PRT", "IRL", "FIN", "GRC", "SVK", "SVN", "LTU", "LVA", "EST", "LUX", "HRV", "CYP", "MLT"],
           "keywords": ["ecb", "euro", "europe", "germany", "german", "france", "italy", "lagarde", "eu "]},
    "UK": {"name": "United Kingdom", "ccy": "GBP", "iso": ["GBR"], "index": "^FTSE", "keywords": ["boe", "bank of england", "uk ", "britain", "british", "sterling", "gilt"]},
    "JP": {"name": "Japan", "ccy": "JPY", "iso": ["JPN"], "index": "^N225", "keywords": ["boj", "japan", "yen", "ueda", "nikkei", "jgb"]},
    "CA": {"name": "Canada", "ccy": "CAD", "iso": ["CAN"], "index": "^GSPTSE", "keywords": ["canada", "canadian", "boc", "loonie"]},
    "AU": {"name": "Australia", "ccy": "AUD", "iso": ["AUS"], "index": "^AXJO", "keywords": ["australia", "rba", "aussie"]},
    "NZ": {"name": "New Zealand", "ccy": "NZD", "iso": ["NZL"], "index": "^NZ50", "keywords": ["new zealand", "rbnz", "kiwi"]},
    "CH": {"name": "Switzerland", "ccy": "CHF", "iso": ["CHE"], "index": "^SSMI", "keywords": ["swiss", "snb", "switzerland", "franc"]},
}

# --- Macro indicators from FRED: (series, name, transform, unit, category)
#     transform: yoy | mom | level | diff | diff_k (change in thousands)
INDICATORS = {
    "US": [("CPIAUCNS", "CPI YoY", "yoy", "%", "Inflation"), ("CPILFENS", "Core CPI YoY", "yoy", "%", "Inflation"),
           ("CPIAUCSL", "CPI MoM", "mom", "%", "Inflation"), ("PCEPILFE", "Core PCE YoY", "yoy", "%", "Inflation"),
           ("PPIFIS", "PPI final demand YoY", "yoy", "%", "Inflation"), ("UNRATE", "Unemployment rate", "level", "%", "Employment"),
           ("PAYEMS", "Nonfarm payrolls", "diff", "K", "Employment"), ("ICSA", "Initial jobless claims", "level_k", "K", "Employment"),
           ("A191RL1Q225SBEA", "Real GDP (q/q annualized)", "level", "%", "Growth"), ("RSAFS", "Retail sales MoM", "mom", "%", "Consumer"),
           ("UMCSENT", "Michigan sentiment", "level", "", "Consumer"), ("INDPRO", "Industrial production YoY", "yoy", "%", "Growth"),
           ("HOUST", "Housing starts", "level", "K", "Housing"), ("DFEDTARU", "Fed funds (upper)", "level", "%", "Rates")],
    "EU": [("CP0000EZ19M086NEST", "HICP inflation YoY", "yoy", "%", "Inflation"), ("LRHUTTTTEZM156S", "Unemployment rate", "level", "%", "Employment"),
           ("CLVMNACSCAB1GQEA19", "Real GDP YoY", "yoy4", "%", "Growth"), ("ECBDFR", "ECB deposit rate", "level", "%", "Rates")],
    "UK": [("GBRCPIALLMINMEI", "CPI YoY", "yoy", "%", "Inflation"), ("LRHUTTTTGBM156S", "Unemployment rate", "level", "%", "Employment")],
    "JP": [("JPNCPIALLMINMEI", "CPI YoY", "yoy", "%", "Inflation"), ("LRUN64TTJPM156S", "Unemployment rate", "level", "%", "Employment")],
    "CA": [("CPALCY01CAM661N", "CPI (index) YoY", "yoy", "%", "Inflation"), ("LRUNTTTTCAM156S", "Unemployment rate", "level", "%", "Employment")],
    "AU": [("LRUNTTTTAUM156S", "Unemployment rate", "level", "%", "Employment")],
}

# --- First-published US data (release_history.py): FRED series -> (name, usual release time ET, headline transform)
RELEASES = {
    "CPIAUCNS": ("CPI YoY", "08:30:00", "yoy"),             # unadjusted: the year-over-year rate that is reported
    "CPIAUCSL": ("CPI MoM", "08:30:00", "mom"), "CPILFESL": ("Core CPI MoM", "08:30:00", "mom"),
    "PCEPILFE": ("Core PCE YoY", "08:30:00", "yoy"), "PPIFIS": ("PPI final demand MoM", "08:30:00", "mom"),
    "UNRATE": ("Unemployment rate", "08:30:00", "level"), "PAYEMS": ("Nonfarm payrolls (K)", "08:30:00", "diff"),
    "ICSA": ("Initial jobless claims (K)", "08:30:00", "level_k"), "A191RL1Q225SBEA": ("Real GDP (q/q ann.)", "08:30:00", "level"),
    "RSAFS": ("Retail sales MoM", "08:30:00", "mom"), "INDPRO": ("Industrial production MoM", "09:15:00", "mom"),
    "HOUST": ("Housing starts (K)", "08:30:00", "level"),
}

# --- Idea Lab (analytics/idea_lab.py): name -> (FRED series, Kalshi series, smallest step in the number, Kalshi units per 1)
IDEA_RELEASES = {"Payrolls": ("PAYEMS", "KXPAYROLLS", 1.0, 1000.0), "CPI (yearly rate)": ("CPIAUCNS", "KXCPIYOY", 0.1, 1.0),
                 "Unemployment rate": ("UNRATE", "KXU3", 0.1, 1.0), "GDP growth": ("A191RL1Q225SBEA", "KXGDP", 0.1, 1.0)}
IDEA_MARKETS = {"SHY": "1-3 year Treasuries (falls when the 2-year yield rises)", "IEF": "7-10 year Treasuries (falls when yields rise)",
                "TLT": "20+ year Treasuries (falls when yields rise)", "SPY": "S&P 500", "UUP": "US dollar", "GLD": "Gold"}
IDEA_MIN_EVENTS = 30
IDEA_LUCK = 0.05                # shared across every idea tried on the same release
IDEA_COST_PCT = 0.02            # round trip, % of price

# --- Bonds
US_CURVE = [("^IRX", "3M"), ("2YY=F", "2Y"), ("^FVX", "5Y"), ("10Y=F", "10Y"), ("^TYX", "30Y")]
REAL_YIELDS = {"DFII5": "5Y real (TIPS)", "DFII10": "10Y real (TIPS)"}
# --- Fixed-income desk: credit, curve structure, inflation expectations, funding (all free FRED series)
CREDIT_ETFS = ("HYG", "LQD")                 # live intraday proxy: HYG/LQD price ratio
UST_3M_FRED = "DGS3MO"                       # bond-equivalent yield, comparable with the other tenors (^IRX is a discount rate)
UST_CURVE_FRED = {"2Y": "DGS2", "5Y": "DGS5", "10Y": "DGS10", "30Y": "DGS30"}
INFLATION_EXPECT = {"T10YIE": "10Y breakeven (published)", "T5YIFR": "5Y5Y forward inflation"}
FUNDING = {"SOFR": "SOFR (secured overnight repo)", "EFFR": "Effective fed funds", "IORB": "Interest on reserve balances"}
GLOBAL_10Y = {"US": "IRLTLT01USM156N", "Germany": "IRLTLT01DEM156N", "UK": "IRLTLT01GBM156N", "Japan": "IRLTLT01JPM156N",
              "Canada": "IRLTLT01CAM156N", "Australia": "IRLTLT01AUM156N", "Switzerland": "IRLTLT01CHM156N",
              "Italy": "IRLTLT01ITM156N", "France": "IRLTLT01FRM156N", "New Zealand": "IRLTLT01NZM156N"}

# --- Seasonality universe: label -> (ticker, invert) ; invert=True for USDxxx pairs to express the currency vs USD
SEASONALITY = {
    "Currencies vs USD": {"EUR": ("EURUSD=X", False), "GBP": ("GBPUSD=X", False), "JPY": ("USDJPY=X", True),
                          "CHF": ("USDCHF=X", True), "CAD": ("USDCAD=X", True), "AUD": ("AUDUSD=X", False),
                          "NZD": ("NZDUSD=X", False), "USD (DXY)": ("DX-Y.NYB", False)},
    "Indices": {"S&P 500": ("^GSPC", False), "Nasdaq-100": ("^NDX", False), "Russell 2000": ("^RUT", False),
                "DAX": ("^GDAXI", False), "Euro Stoxx 50": ("^STOXX50E", False), "FTSE 100": ("^FTSE", False),
                "Nikkei 225": ("^N225", False)},
    "Commodities & crypto": {"Gold": ("GC=F", False), "Silver": ("SI=F", False), "WTI crude": ("CL=F", False),
                             "Copper": ("HG=F", False), "Nat gas": ("NG=F", False), "Bitcoin": ("BTC-USD", False)},
}

# --- CFTC Commitments of Traders (legacy, futures only). Codes are CFTC contract market codes.
COT_MARKETS = {
    "Indices": {"S&P 500": "13874A", "Nasdaq-100": "209742", "Dow Jones": "124603", "Russell 2000": "239742",
                "Nikkei 225": "240741", "VIX": "1170E1"},
    "Currencies": {"Dollar (DXY)": "098662", "Euro": "099741", "British pound": "096742", "Japanese yen": "097741",
                   "Swiss franc": "092741", "Canadian dollar": "090741", "Australian dollar": "232741", "NZ dollar": "112741"},
    "Commodities": {"Gold": "088691", "Silver": "084691", "Copper": "085692", "WTI crude": "067651", "Nat gas": "023651"},
    "Crypto": {"Bitcoin": "133741"},
    "Rates": {"2Y T-note": "042601", "5Y T-note": "044601", "10Y T-note": "043602", "T-bond": "020601"},
}
COT_REPORT_CATEGORIES = {"legacy": list(COT_MARKETS), "tff": ["Indices", "Rates", "Currencies", "Crypto"],
                         "disagg": ["Commodities"]}
COT_URL = "https://publicreporting.cftc.gov/resource/6dca-aqww.json"

# --- Signal engine
SIGNAL_UNIVERSE = {"EURUSD": "EURUSD=X", "GBPUSD": "GBPUSD=X", "USDJPY": "USDJPY=X", "AUDUSD": "AUDUSD=X",
                   "USDCAD": "USDCAD=X", "USDCHF": "USDCHF=X", "NZDUSD": "NZDUSD=X", "GOLD": "GC=F", "SILVER": "SI=F",
                   "WTI": "CL=F", "COPPER": "HG=F", "SP500": "ES=F", "NASDAQ": "NQ=F", "DAX": "^GDAXI", "BTC": "BTC-USD"}
SIGNAL_COT = {"EURUSD": ("Euro", 1), "GBPUSD": ("British pound", 1), "USDJPY": ("Japanese yen", -1),
              "AUDUSD": ("Australian dollar", 1), "USDCAD": ("Canadian dollar", -1), "USDCHF": ("Swiss franc", -1),
              "NZDUSD": ("NZ dollar", 1), "GOLD": ("Gold", 1), "SILVER": ("Silver", 1), "WTI": ("WTI crude", 1),
              "COPPER": ("Copper", 1), "SP500": ("S&P 500", 1), "NASDAQ": ("Nasdaq-100", 1), "BTC": ("Bitcoin", 1)}
SIGNAL_WEIGHTS = {"trend": 0.25, "momentum": 0.20, "seasonality": 0.10, "positioning": 0.15, "carry": 0.10,
                  "fx_strength": 0.20, "macro_surprise": 0.10}
SIGNAL_MIN_CONFIDENCE = 60       # only log opportunities at or above this confidence (0-100)
STOP_ATR, TARGET_ATR = 1.5, 3.0  # -> 2R target
MAX_HOLD_SESSIONS = 10
AI_MODEL = "claude-sonnet-5-5"   # used only if ANTHROPIC_API_KEY is set

# --- Trend Reset (ROC) scanner: "50-day rate of change resets near zero while price is above a rising 200-day average"
ROC_UNIVERSE = {
    "Index ETFs": ["SPY", "QQQ", "IWM", "DIA", "MDY"],
    "Sectors & themes": ["XLK", "XLC", "XLY", "XLF", "XLI", "XLV", "XLP", "XLE", "XLB", "XLRE", "XLU", "SMH", "XBI",
                         "IBB", "KRE", "ITB"],
    "Mega caps": ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "BRK-B", "JPM", "V", "MA", "UNH",
                  "LLY", "XOM", "COST", "WMT", "HD", "NFLX", "AMD", "ORCL", "CRM", "ADBE", "PEP", "KO", "GS", "CAT"],
    "Boston healthcare / biotech": ["VRTX", "MRNA", "TMO", "BIIB", "BSX", "ISRG"],
    "Global & commodities": ["EFA", "EEM", "EWJ", "FXI", "GLD", "SLV", "USO", "CPER", "TLT"],
}
ROC_WINDOW = 50            # rate-of-change lookback (sessions)
ROC_PEAK_LOOKBACK = 60     # "was higher" = max ROC over this many prior sessions...
ROC_PEAK_MIN = 15.0        # ...was at least this % (default)
ROC_RESET_BAND = 3.0       # "reset close to 0" = ROC within +/- this %
ROC_SLOPE_SESSIONS = 21    # 200-day average must be higher than it was this many sessions ago
ROC_HOLD_SESSIONS = 63     # ~3 months: the trend you want to ride
MAX_HOLD_BY_SOURCE = {"roc": ROC_HOLD_SESSIONS}

# ======================================================================================
# v4 data sources
# ======================================================================================
# --- Prediction markets (Kalshi public API, no key)
KALSHI_URL = "https://external-api.kalshi.com/trade-api/v2"
KALSHI_SERIES = {  # series ticker -> what it asks
    "KXFEDDECISION": "Fed decision at the next meeting",
    "KXFED": "Fed funds upper bound after upcoming meetings",
    "KXRATECUTCOUNT": "Number of Fed cuts this year",
    "KXCPIYOY": "CPI year-over-year (next print)",
    "KXPAYROLLS": "Nonfarm payrolls (next print)",
    "KXU3": "Unemployment rate (next print)",
    "KXGDP": "GDP growth (next print)",
}

# --- DBnomics (free aggregator, no key). Each indicator tries its candidates; the freshest one wins.
#     transform: "level" (series already a % rate) or "yoy" (index -> % change over 12 months)
DBNOMICS_INDICATORS = {
    "EU": [("Euro area HICP inflation YoY", ["Eurostat/prc_hicp_manr/M.RCH_A.CP00.EA"], "level", "%", "Inflation"),
           ("Euro area unemployment", ["Eurostat/une_rt_m/M.SA.TOTAL.PC_ACT.T.EA21",
                                       "Eurostat/une_rt_m/M.SA.TOTAL.PC_ACT.T.EA20"], "level", "%", "Employment")],
    "UK": [("UK CPI inflation YoY", ["ONS/MM23/D7G7", "OECD/DSD_PRICES@DF_PRICES_ALL/GBR.M.N.CPI.PA._T.N.GY"],
            "level", "%", "Inflation")],
    "JP": [("Japan CPI inflation YoY", ["OECD/DSD_PRICES@DF_PRICES_ALL/JPN.M.N.CPI.PA._T.N.GY"], "level", "%", "Inflation"),
           ("Japan CPI (index, YoY)", ["STATJP/CPIm/001"], "yoy", "%", "Inflation")],
    "CA": [("Canada CPI inflation YoY", ["OECD/DSD_PRICES@DF_PRICES_ALL/CAN.M.N.CPI.PA._T.N.GY"], "level", "%", "Inflation")],
}
DBNOMICS_URL = "https://api.db.nomics.world/v22/series/{}?observations=1"

# --- CFTC report datasets on publicreporting.cftc.gov
COT_DATASETS = {"legacy": "6dca-aqww", "tff": "gpe5-46if", "disagg": "72hh-3qpy"}

# --- Official daily yield curves
TREASURY_CSV = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
                "{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&submit=time+series+1")
ECB_YC = "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.{curve}.SV_C_YM.{tenors}?format=csvdata&startPeriod={start}"
BOC_VALET = "https://www.bankofcanada.ca/valet/observations/{series}/json?recent={n}"
BOC_SERIES = {"2Y": "BD.CDN.2YR.DQ.YLD", "5Y": "BD.CDN.5YR.DQ.YLD", "10Y": "BD.CDN.10YR.DQ.YLD", "30Y": "BD.CDN.LONG.DQ.YLD"}
MOF_JGB = ["https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv",
           "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv"]

# --- Nowcasts & stress (FRED) + Cleveland Fed inflation nowcast page
NOWCAST_FRED = {"GDPNOW": "Atlanta Fed GDPNow (current-quarter real GDP, % ann.)",
                "STLENI": "St. Louis Fed Economic News Index (GDP nowcast)",
                "NFCI": "Chicago Fed financial conditions (NFCI)",
                "STLFSI4": "St. Louis Fed Financial Stress Index"}
CLEVELAND_NOWCAST = "https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting"

# --- VIX futures settlements (Cboe settlement page)
CBOE_SETTLEMENT_URLS = ["https://www.cboe.com/us/futures/market_statistics/settlement/",
                        "https://res.cboe.com/us/futures/market_statistics/settlement"]

# --- GDELT global news (DOC 2.0 API, no key; be gentle - ~1 request / 5s)
GDELT_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
GDELT_TOPIC = '(economy OR inflation OR "central bank" OR "interest rates" OR currency OR bonds OR stocks)'
GDELT_COUNTRY = {"US": ["unitedstates"], "EU": ["germany", "france", "italy", "spain"], "UK": ["unitedkingdom"],
                 "JP": ["japan"], "CA": ["canada"], "AU": ["australia"], "NZ": ["newzealand"], "CH": ["switzerland"]}

# --- SEC EDGAR: the SEC requires a contact in the User-Agent. Put your email here.
SEC_CONTACT_EMAIL = ""          # e.g. "you@example.com"
SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
SEC_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
SEC_ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/{doc}"
INSIDER_LOOKBACK_DAYS = 30          # Form 4 window shown on each mover
ALPHAVANTAGE_API_KEY = ""          # alphavantage.co free key (25 calls/day): news sentiment on movers
DEAD_TICKER_PAUSE_SECONDS = 1800   # a ticker Yahoo returns nothing for is skipped this long before retrying

# --- Stooq backup prices: since 2026 Stooq needs a (free, captcha) API key. Optional.
STOOQ_APIKEY = ""               # get one at https://stooq.com/q/d/?s=spy.us&get_apikey

# --- Macro surprises: events where a HIGHER number is BAD news for the economy/currency
SURPRISE_INVERSE = ["unemployment", "jobless", "claims", "continuing"]
# Market-impact weights for the regional surprise index (first keyword match wins; everything else = 1.0).
# Rough ranking of how much each release typically moves front-end rates - CPI and payrolls dominate.
CALENDAR_KEY = (r"cpi|pce|ppi|hicp|gdp|payroll|unemployment rate|jobless|jolts|retail (?:sales|control)|\bism\b|\bpmi\b|"
                r"durable goods|consumer confidence|u mich (?:sentiment|1yr inf)|housing starts number|new home sales-units|"
                r"industrial production|rate decision|ny fed manuf|philly fed business")   # releases shown on Events
SURPRISE_WEIGHTS = [("core cpi", 3.0), ("cpi", 2.5), ("nonfarm", 3.0), ("payroll", 3.0), ("core pce", 2.0),
                    ("pce", 1.5), ("gdp", 2.0), ("unemployment rate", 2.0), ("retail sales", 1.5), ("ism", 1.5),
                    ("pmi", 1.2), ("ppi", 1.2), ("jobless", 0.7), ("claims", 0.7)]
SURPRISE_REGION_CCY = {"US": "USD", "EU": "EUR", "EZ": "EUR", "EMU": "EUR", "DE": "EUR", "FR": "EUR", "IT": "EUR",
                       "GB": "GBP", "UK": "GBP", "JP": "JPY", "CA": "CAD", "AU": "AUD", "NZ": "NZD", "CH": "CHF"}

# --- For You feed: optional free YouTube Data API key (console.cloud.google.com -> enable "YouTube Data API v3"
#     -> Credentials -> API key). Without it, YouTube comes from channel feeds only; podcasts need no key.
YOUTUBE_API_KEY = ""

# --- Live mode: market pages refresh themselves; numbers flash green (up) / red (down) when they change.
LIVE_DEFAULT_SECONDS = 30                # 15 / 30 / 60 - faster = more Yahoo requests (it can rate-limit)
LIVE_MAX_TICKERS = 150                   # cap on how many tickers get live quotes in one request
LIVE_EXCLUDE_PAGES: list[str] = ["ideas"]   # slugs that should never auto-refresh

# --- Ask the terminal: local AI tutor in the sidebar, through Ollama on this Mac (no key, no cost).
#     Changing the model? Rerun: python tests/ask_eval.py --model NAME   (pass mark 18 of 20)
ASK_MODEL = "gemma4:12b"
ASK_URL = "http://localhost:11434"
ASK_TIMEOUT = 90                         # seconds before an answer is stopped
ASK_KEEP_ALIVE = "5m"                    # unload the model (~8 GB of memory) after this long idle
ASK_MEMORY = 4                           # exchanges remembered; cleared when you change pages
ASK_FACTS_SECONDS = 900                  # a new chat reuses the market snapshot for this long



# ======================================================================================
# Real-time quote providers (all optional - set keys in .streamlit/secrets.toml or environment variables)
#   priority: Alpaca (US equities/ETFs) -> Finnhub (US equities/ETFs) -> yfinance (delayed) -> Frankfurter (FX daily fix)
# ======================================================================================
ALPACA_API_KEY = ""
ALPACA_SECRET_KEY = ""
ALPACA_FEED = "iex"              # free plan: "iex" (real-time, IEX venue only); paid: "sip" (all US exchanges)
ALPACA_DATA_URL = "https://data.alpaca.markets/v2"
ALPACA_UNIVERSE = ["SPY", "QQQ", "IWM", "TLT", "IEF", "SHY", "HYG", "LQD", "GLD", "SLV", "USO", "UUP", "FXE", "FXY"]
FINNHUB_API_KEY = ""
FINNHUB_URL = "https://finnhub.io/api/v1/quote"
FINNHUB_MAX_PER_REFRESH = 25     # free tier: 60 calls/minute
FRANKFURTER_URL = "https://api.frankfurter.dev/v1/latest"
EIA_API_KEY = ""

# --- NY Fed Markets Data API (no key)
NYFED_LATEST = "https://markets.newyorkfed.org/api/rates/all/latest.json"
NYFED_HISTORY = "https://markets.newyorkfed.org/api/rates/{group}/{rate}/last/{n}.json"
NYFED_RATES = {"SOFR": "secured", "TGCR": "secured", "BGCR": "secured", "EFFR": "unsecured", "OBFR": "unsecured"}
NYFED_SOMA = "https://markets.newyorkfed.org/api/soma/summary.json"

# --- U.S. Treasury Fiscal Data API (no key)
FISCAL_BASE = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service"
FISCAL_TGA = FISCAL_BASE + "/v1/accounting/dts/operating_cash_balance"
FISCAL_AUCTIONS = FISCAL_BASE + "/v1/accounting/od/auctions_query"   # backup: lags TreasuryDirect by weeks
TREASURYDIRECT_AUCTIONED = "https://www.treasurydirect.gov/TA_WS/securities/auctioned"   # primary: same-day
AUCTION_TERMS = ["2-Year", "5-Year", "10-Year", "30-Year"]

# --- BIS real effective exchange rates (no key), monthly, broad basket, 2020 = 100
BIS_REER_URL = "https://stats.bis.org/api/v1/data/WS_EER/M.R.B.{areas}/all"
BIS_REER_AREAS = {"USD": "US", "EUR": "XM", "JPY": "JP", "GBP": "GB", "CHF": "CH", "CAD": "CA", "AUD": "AU",
                  "NZD": "NZ"}

# --- EIA weekly petroleum stocks (free key)
EIA_STOCKS_URL = "https://api.eia.gov/v2/petroleum/stoc/wstk/data/"
EIA_SERIES = {"WCESTUS1": "Commercial crude (ex-SPR)", "WCSSTUS1": "Strategic Petroleum Reserve",
              "W_EPC0_SAX_YCUOK_MBBL": "Cushing, OK crude"}

# --- Expanded FRED liquidity & credit
CREDIT_OAS = {"BAMLH0A0HYM2": "US High Yield OAS", "BAMLC0A0CM": "US Investment Grade OAS",
              "BAMLH0A3HYC": "US CCC & lower OAS"}
LIQUIDITY_FRED = {"WALCL": "Fed total assets", "WRESBAL": "Bank reserves", "RRPONTSYD": "ON reverse repo (RRP)"}
LIQUIDITY_UNITS = {"WALCL": "millions", "WRESBAL": "millions", "RRPONTSYD": "billions"}   # as FRED publishes them

# ======================================================================================
# Secrets: Streamlit secrets (.streamlit/secrets.toml locally, the Secrets box on Streamlit Cloud) first, then
# environment variables, then the plain values above. Never commit real keys - see .streamlit/secrets.toml.example.
# ======================================================================================
def secret(name: str, default: str = "") -> str:
    try:
        import streamlit as _st
        v = _st.secrets.get(name)            # raises if no secrets file exists at all
        if v:
            return str(v)
    except Exception:
        pass
    import os as _os
    return _os.environ.get(name) or globals().get(name) or default
