"""Knowledge base for the click-to-explain inspector (hold Option/Alt and click anything).

Each entry: title, keys (phrases matched in what you clicked, case-insensitive), what, why (general relevance),
note (anything else worth knowing), pages (page slug -> relevance on that specific page), related (other titles).
Page slugs: briefing events worldmap pilot rates indicators nowcasts predictions seasonality bonds fx cot roc desk
opportunities performance learn.
"""
from __future__ import annotations

E = []


def add(title, keys, what, why, note="", pages=None, related=None):
    E.append({"title": title, "keys": keys, "what": what, "why": why, "note": note,
              "pages": pages or {}, "related": related or []})


# ---------------------------------------------------------------- Rates & bonds
add("2-year Treasury yield", ["ust 2y", "us 2y", "2y yield", "2-year", "2yy=f", "dgs2", "2y t-note"],
    "The yield on 2-year US government debt. It moves almost one-for-one with where traders think the Fed's policy "
    "rate will be over the next two years.",
    "It's the cleanest market read on Fed expectations: 2Y up = market prices a more hawkish Fed (fewer cuts / hikes).",
    "Compare the 2Y with the fed funds rate: 2Y well below the policy rate = cuts priced. A 10bp+ daily move is big. "
    "Yahoo's 2YY=F futures can be stale - the official Treasury number on the Bonds page is the one to quote.",
    {"briefing": "First thing to check each morning: it tells you how the Fed outlook changed overnight.",
     "bonds": "The front end of the curve. Compare it with the 10Y for the 2s10s slope.",
     "rates": "On this page the 2Y vs the policy rate shows how many cuts or hikes the market prices over two years.",
     "cot": "Leveraged funds' 2Y positioning is part of the famous basis trade - extremes can unwind violently."},
    ["Fed funds futures", "2s10s curve slope", "Basis point (bp)"])
add("10-year Treasury yield", ["ust 10y", "us 10y", "10y yield", "10-year", "^tnx", "10y=f", "uST10Y", "10y t-note",
                               "dgs10"],
    "The yield on 10-year US government debt - the world's benchmark long-term interest rate.",
    "It drives mortgage rates, corporate borrowing costs and stock valuations: higher 10Y = future profits are worth "
    "less today, which hits long-duration growth/tech stocks hardest.",
    "The 10Y = expected average policy rate + inflation expectations + term premium. When it rises with stocks, it's "
    "growth optimism; when it rises while stocks fall, it's a rates scare.",
    {"briefing": "Read it with the S&P: same direction = growth story, opposite = rates/inflation scare.",
     "desk": "The rate-shock study uses 10Y moves of ±8bp to see which stocks are rate-sensitive.",
     "bonds": "The anchor of every curve shown here; compare the US 10Y with Germany and Japan for global rates."},
    ["Real yield", "Term premium", "2s10s curve slope"])
add("30-year Treasury yield", ["ust 30y", "us 30y", "30y", "^tyx", "t-bond"],
    "Yield on 30-year US debt - the long end of the curve.",
    "Reflects long-run inflation and confidence in government finances; most sensitive to deficits and debt supply.",
    "A long end rising faster than the front end (bear steepening) often signals worry about fiscal policy or "
    "inflation, not the Fed.", {}, ["Term premium", "Yield curve"])
add("Basis point (bp)", ["bp", "bps", "basis point", "(bp)"],
    "One hundredth of a percentage point: 0.01%. A yield going from 4.25% to 4.33% is +8bp.",
    "Rates traders talk in bp because moves are small in % terms but huge in dollar terms on big positions.",
    "Rule of thumb: on a 10-year bond, +10bp ≈ -0.8% in price.", {}, ["Duration"])
add("2s10s curve slope", ["2s10s", "10y − 2y", "10y - 2y", "10y-2y", "inverted"],
    "10-year yield minus 2-year yield. Positive = normal upward-sloping curve; negative = inverted.",
    "Inversion has preceded every US recession since the 1970s, usually by 12-24 months - but with false signals and "
    "long lags. The *re-steepening* after an inversion has often been the closer warning.",
    "How it steepens matters: bull steepening (2Y falls fastest) = cuts coming; bear steepening (10Y rises fastest) = "
    "inflation/supply fear.", {"bonds": "This tile summarizes the whole curve's shape in one number."},
    ["Yield curve", "Term premium"])
add("Yield curve", ["yield curve", "curve shape", "treasury curve", "par curve", "official daily curves"],
    "A line of yields by maturity (1 month to 30+ years) for the same issuer on the same day.",
    "Its level tells you the price of money; its slope tells you what the market expects for growth, inflation and "
    "policy.",
    "Compare today vs 1 week / 1 month ago: parallel shift = broad repricing; front end moving = central bank story; "
    "long end moving = inflation, growth or debt-supply story.",
    {"bonds": "These curves come straight from the issuers (Treasury, ECB, Bank of Canada, Japan's MOF) - end-of-day "
              "official fixings."}, ["2s10s curve slope", "Term premium"])
add("Euro area AAA curve (ECB)", ["euro area aaa", "ecb)", "aaa curve"],
    "The ECB's estimated yield curve built from AAA-rated euro-area government bonds (mostly Germany, Netherlands).",
    "It's the euro equivalent of the Treasury curve; the US-euro 10Y gap is a big driver of EUR/USD over months.",
    "Riskier countries (Italy, France) trade at a spread above this curve - watch that spread for euro stress.", {},
    ["EUR/USD", "Yield curve"])
add("Japanese government bonds (JGB)", ["japan (mof)", "jgb", "mof"],
    "Yields on Japanese government debt, published daily by Japan's Ministry of Finance.",
    "Japanese investors are among the biggest holders of US and European bonds. When JGB yields rise, money can "
    "flow home - pushing global yields up and the yen higher.",
    "For decades the Bank of Japan pinned these near zero; their rise is one of the biggest macro shifts of the 2020s.",
    {}, ["USD/JPY", "Bank of Japan"])
add("Canada yields (BoC)", ["canada (boc)", "boc"],
    "Benchmark Canadian government bond yields from the Bank of Canada.",
    "The US-Canada 2Y gap is a key driver of USD/CAD.", "", {}, ["USD/CAD"])
add("Real yield", ["real yield", "tips", "dfii10", "dfii5", "10y real"],
    "Yield after expected inflation (the TIPS yield). 10Y nominal 4.2% with 2.3% expected inflation ≈ 1.9% real.",
    "The true cost of money. Rising real yields tighten financial conditions and hurt gold and long-duration stocks.",
    "Gold and real yields usually move opposite - when they both rise, someone (often central banks buying gold) is "
    "overriding the usual link.", {"bonds": "Charted here next to gold so you can see that inverse relationship."},
    ["Breakeven inflation", "Gold"])
add("Breakeven inflation", ["breakeven", "t10yie", "10y breakeven"],
    "Nominal Treasury yield minus TIPS yield = the inflation rate bond investors expect on average.",
    "A market-based inflation forecast the Fed watches closely; rising breakevens = inflation fears building.",
    "Around 2.2-2.5% is 'anchored'. Oil prices move short-dated breakevens a lot.", {}, ["Real yield", "CPI"])
add("Term premium", ["term premium"],
    "The extra yield investors demand for locking money up for longer instead of rolling short-term bills.",
    "When it rises, long yields climb even if the Fed outlook doesn't change - often due to deficits, debt supply or "
    "inflation uncertainty.", "It's estimated by models (e.g. NY Fed ACM), not observed directly.", {},
    ["10-year Treasury yield"])
add("Duration", ["duration"],
    "How sensitive a bond's price is to yield changes: roughly the % price change for a 1-percentage-point yield move.",
    "Longer maturities = more duration = bigger price swings.",
    "On the Performance page 'Avg duration' means average holding time instead - context matters.",
    {"performance": "Here it means how long trades stay open on average (in sessions)."})

# ---------------------------------------------------------------- Fed & central banks
add("Fed funds futures", ["fed funds futures", "futures say", "zq", "implied rate", "implied effective",
                          "market-implied path"],
    "Futures that settle at 100 minus the average fed funds rate for a month. Price 96.25 = the market expects a "
    "3.75% average.",
    "Chaining the months around each FOMC meeting gives the market-implied odds of a cut, hold or hike - the CME "
    "FedWatch method.",
    "Probabilities here assume 25bp steps. Odds shift fast after CPI, payrolls and Fed speeches.",
    {"predictions": "Shown next to Kalshi so you can compare two independent markets pricing the same meeting.",
     "rates": "The step line is where the market thinks the rate will be after each meeting."},
    ["Kalshi prediction market", "FOMC", "EFFR"])
add("EFFR", ["effr", "effective fed funds"],
    "Effective federal funds rate - the actual overnight rate banks lend reserves at, inside the Fed's target range.",
    "The starting point for the futures-implied rate path.", "It usually sits ~7-10bp below the top of the range.", {})
add("FOMC", ["fomc", "fed rate decision", "fed decision", "kxfeddecision"],
    "The Federal Open Market Committee - the 12 Fed officials who set US interest rates at 8 scheduled meetings a year.",
    "The single biggest scheduled event for global markets. Statement at 2:00pm ET, press conference at 2:30.",
    "Quarterly meetings include the 'dot plot' of each member's rate forecast - often more market-moving than the "
    "decision itself.", {"predictions": "This market asks what the Fed does at its next meeting."},
    ["Fed funds futures", "Kalshi prediction market"])
add("Policy rate", ["policy rate", "rate decision", "central banks", "last move", "next decision"],
    "The interest rate a central bank sets (Fed funds, ECB deposit rate, BoE Bank Rate, BoJ rate...).",
    "Every other rate in an economy keys off it; differences between countries' policy rates drive currency carry.",
    "Markets move on the *surprise* vs expectations and on forward guidance, not the decision itself.", {},
    ["Carry", "FOMC"])
add("Bank of Japan", ["boj", "ueda"], "Japan's central bank.",
    "Its slow exit from ultra-low rates is a major driver of the yen and of global bond yields.", "", {},
    ["USD/JPY", "Japanese government bonds (JGB)"])

# ---------------------------------------------------------------- Prediction markets
add("Kalshi prediction market", ["kalshi", "kxfed", "kxcpi", "kxpayrolls", "kxu3", "kxgdp", "kxratecutcount"],
    "A CFTC-regulated exchange where people trade YES/NO contracts that pay $1 if an event happens. A price of $0.72 "
    "means the market puts ~72% odds on it.",
    "A real-money, real-time consensus on Fed decisions and data releases - updates within seconds of news.",
    "Thin markets (wide bid/ask, low volume) give rough probabilities. Compare with fed funds futures and economist "
    "consensus - three independent views.",
    {"predictions": "This page puts Kalshi odds side by side with futures-implied odds."},
    ["Bid/ask spread", "Market median", "Fed funds futures"])
add("Market median", ["market median"],
    "The value where the 'above X' odds cross 50% - the prediction market's central forecast for the number.",
    "It's a crowd forecast you can compare with economists' consensus and the Cleveland Fed nowcast before a release.",
    "Interpolated between ladder strikes, so treat it as approximate.", {}, ["Consensus", "Cleveland Fed nowcast"])
add("Bid/ask spread", ["bid ", "ask ", "bid/ask", "spread (bp)"],
    "Bid = best price someone will pay; ask = best price someone will sell at. The gap is the cost of trading.",
    "A wide spread means few traders and less reliable prices.",
    "In stocks, the estimated spread is a key part of execution cost on the Desk page.", {})
add("Gap between markets", ["gap (cut odds)", "kalshi minus futures", "widest gap"],
    "The difference between two measures of the same thing.",
    "When two markets disagree by a lot, one of them is mispriced - or they're measuring slightly different things.",
    "Check timing: which one moved last, and after what news?",
    {"predictions": "Kalshi cut odds minus futures cut odds. 10+ points is unusual.",
     "fx": "The biggest strength gap between two currencies - often the cleanest pair to trade."})

# ---------------------------------------------------------------- Macro data
add("Macro surprise score", ["surprises", "surprise score", "recent releases vs consensus", "surprise index"],
    "How much a data release beat or missed economists' forecasts, scaled -1 to +1. The regional score averages "
    "recent releases - a mini Citi Economic Surprise Index.",
    "Markets price the forecast in advance, so prices react to the surprise, not the number.",
    "+ means good for that currency: stronger activity or hotter inflation (more hawkish central bank). Surprise "
    "indices mean-revert as economists adjust their forecasts.",
    {"events": "Tiles at the top summarize each region; the calendar shows each release's verdict.",
     "opportunities": "Feeds the 'Macro surprises' factor for FX pairs: base-currency minus quote-currency surprises."},
    ["Consensus", "Beat / Miss", "Hotter / Cooler"])
add("Consensus", ["consensus", "expected", "exp "],
    "The median forecast of economists surveyed before a data release.",
    "It's what's 'priced in' - the reaction comes from the difference between actual and consensus.",
    "The 'whisper number' (where traders really expect it) can differ; prediction markets are a good proxy.", {},
    ["Macro surprise score", "Market median"])
add("Beat / Miss", ["beat", "miss", "in line", "above / ", "below consensus"],
    "Beat = data stronger than consensus; Miss = weaker; In line = within normal noise.",
    "Activity beats tend to lift that currency and yields.",
    "For unemployment and jobless claims a LOWER number is a beat - the scoring flips the sign automatically.", {},
    ["Macro surprise score"])
add("Hotter / Cooler", ["hotter", "cooler"],
    "Inflation came in above (hotter) or below (cooler) the consensus forecast.",
    "Hotter inflation = central bank stays tighter = yields and currency up, usually stocks down.",
    "Core (ex food & energy) surprises matter more than headline.", {}, ["CPI", "Core inflation"])
add("CPI", ["cpi", "hicp", "consumer price"],
    "Consumer Price Index - the change in prices of a basket of consumer goods and services. HICP is the euro-area "
    "harmonized version.",
    "The most market-moving inflation number; drives rate expectations everywhere.",
    "MoM (month-on-month) shows turns fastest: 0.2% ≈ 2.4% annualized, 0.3% ≈ 3.6%. YoY is smoother but lags.",
    {"nowcasts": "The Cleveland Fed estimates it daily before release.",
     "indicators": "Compare the direction more than the level - 3% and falling is dovish, 2.5% and rising is hawkish."},
    ["Core inflation", "PCE", "Cleveland Fed nowcast"])
add("Core inflation", ["core cpi", "core pce", "core "],
    "Inflation excluding volatile food and energy prices.",
    "Central banks focus on core because it shows the underlying trend.",
    "Services ex-housing ('supercore') is the stickiest part.", {}, ["CPI", "PCE"])
add("PCE", ["pce"], "Personal Consumption Expenditures price index - the Fed's official 2% target measure.",
    "Usually runs ~0.3-0.5pp below CPI because of different weights (less housing).",
    "Mostly predictable from CPI and PPI, so it surprises less.", {}, ["CPI"])
add("Nonfarm payrolls", ["payrolls", "nonfarm", "jobs report", "employment change", "payems"],
    "Jobs added in the month (US: BLS, first Friday 8:30am ET).",
    "The biggest monthly data release for US markets - shapes Fed expectations.",
    "Revisions to prior months can matter as much as the headline. Breakeven job growth is now much lower than a "
    "decade ago because of slower labor-force growth.", {}, ["Unemployment rate"])
add("Unemployment rate", ["unemployment", "unrate", "kxu3"],
    "Share of the labor force without a job and looking for one.",
    "Rising unemployment is the clearest recession signal (the 'Sahm rule': 3-month average up 0.5pp from its low).",
    "A higher reading is a MISS in surprise scoring.", {}, ["Nonfarm payrolls", "Jobless claims"])
add("Jobless claims", ["jobless claims", "icsa", "initial claims"],
    "Weekly count of new unemployment-insurance filings (Thursdays 8:30am ET).",
    "The most timely labor-market data - it turns before payrolls.", "Lower than expected = good news (a beat).", {})
add("GDP", ["gdp", "real gdp"],
    "Gross domestic product - total output. US figures are quarterly, annualized.",
    "The broadest measure of growth, but it's released late; nowcasts fill the gap.",
    "~2% is roughly trend growth for the US.", {}, ["GDPNow"])
add("PMI", ["pmi", "ism", "ifo"],
    "Purchasing managers' surveys of business conditions. Above 50 = expansion, below = contraction (Ifo uses its own "
    "scale).", "Timely, forward-looking and market-moving, especially manufacturing new orders.", "", {})
add("Retail sales", ["retail sales", "rsafs"], "Monthly change in spending at retailers.",
    "Consumer spending is ~70% of US GDP.", "The 'control group' (ex autos, gas, building materials) feeds GDP.", {})
add("DBnomics series", ["dbnomics", "eurostat", "ons/", "oecd/", "statjp", "international sources"],
    "DBnomics is a free aggregator of 100+ statistics agencies. The ID shows Provider/Dataset/Series.",
    "Used for international data where FRED's copies are stale or discontinued.",
    "If two sources exist, the card uses whichever has the newest print.", {})
add("Stale / discontinued data", ["stale", "discontinued"],
    "Stale = later than the usual release schedule; discontinued = the source stopped updating the series.",
    "Never trade off a number without checking its date.", "Swap in a current series ID in config.py.", {})

# ---------------------------------------------------------------- Nowcasts & stress
add("GDPNow", ["gdpnow", "atlanta fed"],
    "The Atlanta Fed's model estimate of the current quarter's real GDP growth, updated after each data release.",
    "The real-time read on growth before the official GDP number.",
    "Early-quarter estimates swing a lot; it converges as data comes in.", {}, ["GDP", "St. Louis Fed news index"])
add("St. Louis Fed news index", ["st. louis fed news", "stleni"],
    "A GDP nowcast from the St. Louis Fed based on surprises in economic news.",
    "A second opinion next to GDPNow - when they disagree, uncertainty is high.", "", {}, ["GDPNow"])
add("Cleveland Fed nowcast", ["cleveland"],
    "Daily estimates of this month's CPI and PCE inflation from the Cleveland Fed, using oil, gasoline and past "
    "inflation.", "Historically as accurate as economists' consensus, and available every day.",
    "Compare it with the consensus (Events) and Kalshi's market median before every CPI print.", {},
    ["CPI", "Market median"])
add("NFCI", ["nfci", "chicago fed"],
    "Chicago Fed National Financial Conditions Index. 0 = average; negative = looser than average; positive = tighter.",
    "Loose conditions support risk assets and growth; tightening conditions lead slowdowns.",
    "Weekly. It moves slowly - the direction matters more than the level.", {}, ["Financial stress index"])
add("Financial stress index", ["stlfsi", "financial stress"],
    "St. Louis Fed Financial Stress Index built from 18 market series (yields, spreads, volatility). 0 = normal.",
    "Spikes mark market crises (2008, 2020). Rising stress = reduce risk.", "", {}, ["NFCI", "VIX"])
add("VIX futures curve", ["vix futures", "front month", "2nd month", "roll slope", "front vs spot", "contango",
                          "backwardation"],
    "Prices of VIX futures by expiry. Normally upward sloping (contango): protection further out costs more.",
    "When the front month trades above later months (backwardation), fear is immediate - typically during selloffs.",
    "Roll slope = 2nd month vs front month. Short-volatility products bleed less in steep contango, and get crushed "
    "when the curve inverts.", {}, ["VIX"])
add("VIX", ["vix", "^vix", "vix 3m"],
    "The 30-day implied volatility of the S&P 500, from option prices - Wall Street's 'fear gauge'.",
    "~12-15 calm, 20+ nervous, 30+ stress. Spikes when stocks fall.",
    "VIX vs VIX 3M: when 1-month is above 3-month, near-term panic.", {}, ["VIX futures curve", "Implied volatility"])
add("MOVE index", ["move (rates vol)", "move index"],
    "Implied volatility of Treasury yields - the bond market's VIX.",
    "High MOVE tightens financial conditions and often spills into equities.", "", {})

# ---------------------------------------------------------------- FX
add("Dollar index (DXY)", ["dollar index", "dxy", "dx-y"],
    "The dollar against six major currencies, 57% weighted to the euro.",
    "Dollar up usually pressures gold, commodities, emerging markets and US multinationals' earnings.",
    "Because it's mostly EUR, DXY ≈ the inverse of EUR/USD. Broader trade-weighted indices exist.", {},
    ["EUR/USD", "Currency strength score"])
add("USD/JPY", ["usd/jpy", "usdjpy", "japanese yen", "jpy"],
    "Yen per dollar. Up = dollar stronger / yen WEAKER.",
    "Driven by the US-Japan rate gap; also a risk barometer - the yen rallies in panics as carry trades unwind.",
    "Japan's Ministry of Finance has intervened to support the yen around 150-160.", {},
    ["Carry", "Japanese government bonds (JGB)"])
add("EUR/USD", ["eur/usd", "eurusd", "euro"], "Dollars per euro. Up = euro stronger.",
    "The most traded currency pair; driven by the US-euro rate gap and relative growth.", "", {})
add("GBP/USD", ["gbp/usd", "gbpusd", "british pound", "cable"], "Dollars per pound ('cable').",
    "Sensitive to UK inflation and Bank of England surprises.", "", {})
add("USD/CAD", ["usd/cad", "usdcad", "canadian dollar"], "Canadian dollars per US dollar.",
    "Moves with oil and the US-Canada rate gap.", "", {})
add("USD/CNH", ["usd/cnh", "cnh"], "Offshore Chinese yuan per dollar.",
    "A read on China's economy, trade tensions and policy - Beijing manages it tightly.", "", {})
add("Currency strength score", ["strength", "strongest", "weakest", "fx score", "ranking", "pair strength"],
    "Each major currency scored 0-100 from its moves against all the others across 1H/4H/1D/5D. 50 = neutral.",
    "Pairs the strongest currency against the weakest for the cleanest trend.",
    "Strength that agrees with rate differentials (carry) and data surprises tends to persist.",
    {"worldmap": "The map colors each region by its currency's score (blue strong, red weak).",
     "opportunities": "Feeds the 'Currency strength' factor."}, ["Carry"])
add("Carry", ["carry", "rate gap"],
    "Earning the interest-rate difference by holding the higher-yielding currency (or asset).",
    "Carry trades pay steadily in calm markets and unwind violently in panics.",
    "The classic funding currencies are JPY and CHF.", {}, ["Policy rate", "USD/JPY"])

# ---------------------------------------------------------------- Equities, commodities, credit
add("S&P 500", ["s&p", "sp500", "es=f", "^gspc"], "The 500 largest US companies - the global equity benchmark.",
    "S&P futures trade nearly 24h, so they show the overnight mood before the open.",
    "Top 10 stocks are over a third of the index, so mega-cap tech drives it.", {})
add("Nasdaq-100", ["nasdaq", "nq=f", "ndx"], "The 100 largest non-financial Nasdaq stocks - tech-heavy.",
    "Most sensitive to rates and AI/tech sentiment.", "", {})
add("Russell 2000", ["russell"], "US small caps.",
    "More domestic and more debt-reliant, so sensitive to rates and the US economy.", "", {})
add("Gold", ["gold", "gc=f"], "Gold futures, USD per ounce.",
    "Safe haven and inflation hedge; moves opposite real yields and the dollar - unless central banks are buying.",
    "", {}, ["Real yield"])
add("Silver", ["silver", "si=f"], "Silver futures.", "Part precious metal, part industrial - more volatile than gold.",
    "Gold/silver ratio high = defensive mood.", {})
add("Copper", ["copper", "hg=f"], "Copper futures ('Dr. Copper').",
    "Used in everything from construction to EVs - a global growth barometer, especially for China.",
    "Copper/gold ratio rising = growth optimism; tracks the 10Y yield.", {})
add("Crude oil", ["wti", "brent", "crude", "cl=f", "bz=f"],
    "WTI = US benchmark, Brent = global benchmark (USD per barrel).",
    "Feeds headline inflation and breakevens; geopolitics, OPEC+ and demand drive it.",
    "The Brent-WTI spread reflects shipping and regional supply.", {})
add("Nat gas", ["nat gas", "natural gas", "natgas"], "US natural gas futures.",
    "Highly seasonal (heating demand) and volatile.", "", {})
add("Credit spreads", ["hy spread", "ig spread", "oas", "hyg", "lqd", "credit"],
    "Extra yield corporate bonds pay over Treasuries. HY = high-yield (junk), IG = investment grade.",
    "Widening spreads = investors demand more for default risk - often a warning before stocks fall.",
    "HYG/LQD are ETFs used as live proxies when the official spread data lags a day.", {})
add("Bitcoin", ["bitcoin", "btc"], "The largest cryptocurrency.",
    "Trades 24/7 - often an early read on weekend risk appetite and liquidity.", "", {})
add("Asian & European indices", ["nikkei", "hang seng", "shanghai", "kospi", "euro stoxx", "dax", "ftse", "cac"],
    "Benchmark stock indices for Japan, Hong Kong, China, Korea, the euro area, Germany, the UK and France.",
    "They trade before the US open, so they set the overnight tone.",
    "Nikkei is yen-sensitive (weak yen = exporters up); DAX is sensitive to China and global trade.", {})
add("Movers to check at the close", ["biggest movers", "movers"],
    "The day's largest % moves among liquid names.",
    "Ask for each: news (earnings, guidance, M&A) or flow (sector rotation, index rebalancing)?",
    "If the whole sector moved, it's macro; if only the stock, it's company-specific. Reported = a headline links the "
    "move to that cause. Likely = earnings or a rating change fits the timing. Possible = related news or a sector "
    "move, with no confirmed link. Unclear = no stated cause found. Click 'read more' under a stock for its sources.", {})
add("Top 5 headlines", ["top 5 headlines", "macro driver", "single-stock story", "flow / positioning", "sector theme",
     "wildcard"],
    "One headline per slot: macro driver, single-stock story, flow/positioning, sector theme and wildcard.",
    "Each must pass three checks: does it change trading today, who's affected, and what's the takeaway?",
    "Stories must be under 24 hours old and from a trusted source. If nothing passes, the slot stays empty. "
    "'Why it matters' is a rule of thumb, not a forecast.", {})
add("Headlines feed & tags", ["headlines", "live feed", "local press", "gdelt", "demo wire"],
    "News headlines tagged with the assets they're likely to move.",
    "Context for price moves - but by the time it's a headline, much of the move may be done.",
    "GDELT scans news sites worldwide in 65 languages, so local-press stories show up before wire services.",
    {"worldmap": "Local press for the selected region, via GDELT."})

# ---------------------------------------------------------------- Positioning
add("COT report", ["cot", "commitments of traders", "report as of", "positioning by trader group"],
    "The CFTC's weekly breakdown of who holds futures positions, as of Tuesday, released Friday 3:30pm ET.",
    "Shows whether a trade is crowded - extremes are often contrarian signals.",
    "It's 3 days old when published, and it only covers futures (not options or OTC).", {}, ["% long", "3-year percentile"])
add("% long", ["% long", "long (green)", "% of oi", "net position", "open interest"],
    "Share of a group's positions that are long. Net position = longs minus shorts, here as % of open interest "
    "(all contracts outstanding).",
    "Shows which way each group leans and how hard.",
    "The weekly change shows who's adding or cutting - flows often matter more than levels.", {}, ["3-year percentile"])
add("3-year percentile", ["percentile", "pct", "most long in 3y", "most short in 3y"],
    "Where today's net position ranks vs the last 3 years: 95th = more long than 95% of weeks.",
    "Extremes (above 95 / below 5) flag crowded trades vulnerable to reversals.",
    "Crowded + price stops moving in the crowd's favor = the setup for a squeeze.", {})
add("Leveraged funds", ["leveraged funds", "lev_money"], "Hedge funds and CTAs in financial futures (TFF report).",
    "Fast, trend-following money - the group most likely to be caught offside.",
    "In Treasuries, their huge shorts are mostly the cash-futures basis trade, not outright bets.", {})
add("Asset managers", ["asset managers", "asset_mgr"], "Pensions, insurers, mutual funds (TFF report).",
    "Slow, large, long-term positioning - shows the structural trend.", "", {})
add("Dealers", ["dealers"], "Banks' derivatives desks (TFF report).",
    "Usually on the other side of client flow - not a directional signal by themselves.", "", {})
add("Managed money", ["managed money", "m_money"], "Hedge funds and CTAs in commodities (Disaggregated report).",
    "The classic speculator group - their extremes are a contrarian signal in oil, gold and copper.", "", {})
add("Producers & swap dealers", ["producers", "swap dealers", "hedgers", "prod_merc"],
    "Commercial hedgers: miners, farmers, refiners (producers) and banks hedging swaps (swap dealers).",
    "Hedgers sell into rallies, so they're structurally on the other side of price.",
    "Hedgers at an extreme long is historically a bullish sign.", {})
add("Speculators", ["speculators"], "Non-commercial traders in the legacy report - funds and CTAs.",
    "The legacy 'large speculator' measure with the longest history.", "", {}, ["Leveraged funds", "Managed money"])
add("Small traders", ["small traders", "retail against", "nonrept"],
    "Positions below CFTC reporting thresholds - a rough retail proxy.",
    "Often wrong at extremes; 'retail against speculators' flags a split worth watching.", "", {})

# ---------------------------------------------------------------- Vol & execution (Desk)
add("Implied move", ["implied move", "atm straddle", "straddle", "implied-move term structure"],
    "What option prices say a stock will move (±) by expiry. ATM straddle price ≈ the expected absolute move; "
    "≈ 0.8 × S × σ × √T.",
    "Tells you how big an event (earnings, FDA decision) is priced to be.",
    "Compare with the stock's actual past event moves - that's how traders decide if options are rich or cheap.", {},
    ["IV / RV ratio"])
add("Implied volatility", ["implied vol", " iv", "iv "], "Volatility priced into options (annualized).",
    "The market's forecast of future movement - and the price of insurance.",
    "It typically collapses after an event passes ('vol crush').", {}, ["Realized volatility", "IV / RV ratio"])
add("Realized volatility", ["realized", "rv20", "rv60", " rv"], "How much the stock actually moved (annualized std "
    "dev of daily returns) over the last 20 or 60 days.", "The benchmark implied vol is judged against.", "", {})
add("IV / RV ratio", ["iv/rv", "rich", "cheap", "fair", "blended"],
    "Implied vol divided by realized vol. Above 1.25 = RICH (options expensive), below 0.85 = CHEAP.",
    "Option sellers like rich vol; buyers like cheap vol.",
    "Rich vol before earnings is normal - the question is whether it's richer than usual.", {})
add("Correlation regime", ["correlation", "corr20", "corr60", "stock-bond", "regime", "|δcorr|"],
    "How assets move together over 20 vs 60 days.",
    "When correlations shift, hedges stop working. Stock-bond correlation positive = bonds no longer hedge stocks "
    "(inflation regime).", "A big 20d vs 60d gap flags a regime change in progress.", {})
add("Rate-shock days", ["shock days", "rate-shock", "ret_per", "hit_%", "last 10y move"],
    "Days the 10Y moved ±8bp or more, and how each asset behaved on them.",
    "Shows which holdings are really rate bets in disguise.",
    "Biotech and unprofitable tech usually fall on yield spikes (long duration).", {})
add("Market impact", ["impact", "expected cost", "timing risk", "order", "adv", "participation", "est. duration"],
    "The price move your own order causes. Square-root law: cost ≈ Y × daily vol × √(order ÷ average daily volume).",
    "Big orders must be worked over time - trading faster costs more impact, slower adds timing risk.",
    "Doubling the order size raises impact by ~41%, not 100%.", {})

# ---------------------------------------------------------------- Signals, ROC, performance
add("Confidence score", ["confidence", "conf"],
    "50-100: how strongly the engine's factors agree. 50 = no edge; 80+ = most factors aligned.",
    "Only ideas at 60+ get logged and tracked on Performance.",
    "Confidence isn't a probability of winning - check the Performance page for real hit rates.", {})
add("Entry, stop, target", ["entry", "stop", "target", "r:r", "1:2"],
    "Entry = last close. Stop = 1.5 ATR away. Target = 3 ATR away. So every trade risks 1R to make 2R.",
    "Defines the trade before you take it - the core of risk management.",
    "With 2R targets you only need >33% winners to make money.", {}, ["ATR", "R-multiple"])
add("ATR", ["atr", "average true range"],
    "Average true range - the typical daily price range over 14 days.",
    "Sizes stops to each market's normal noise so you don't get stopped out by routine wiggles.", "", {})
add("Factor bars", ["trend", "momentum", "seasonality", "positioning", "macro surprises", "factor"],
    "Each factor's reading from -1 (bearish) to +1 (bullish): trend (vs moving averages), momentum (20-day move vs "
    "its volatility), seasonality, COT positioning, carry, currency strength, macro surprises.",
    "Several agreeing factors are more reliable than one strong one.",
    "Check Performance to see which factors actually add edge.", {})
add("R-multiple", ["cumulative r", " r ", "expectancy", "avg loss", "profit factor", "realized r:r"],
    "Profit or loss in units of the initial risk. +2R = target hit, -1R = stopped out.",
    "Expectancy (average R per trade) is the real measure of an edge.",
    "Profit factor = gross wins ÷ gross losses; above 1.5 is solid. Need 30+ trades before trusting any of it.", {})
add("Hit rate / win rate", ["hit rate", "target hit rate", "directional accuracy", "win rate"],
    "Share of signals that worked.", "Meaningless without payoff: 40% wins at 2R beats 60% wins at 0.5R.",
    "Directional accuracy = did price move the right way, even if neither stop nor target hit.", {})
add("Rate of change (ROC)", ["roc", "rate of change", "reset", "peak roc", "setups now", "watchlist", "setup"],
    "% price change over the last 50 sessions. The 'trend reset' setup: ROC was strongly positive and has cooled to "
    "near 0 while price stays above a rising 200-day average.",
    "It finds pauses inside uptrends - lower-risk spots to join a trend for the next ~3 months.",
    "Check the 10-year study on the page: the edge is the gap vs buying on any day, not the raw return.", {})
add("200-day moving average", ["200-day", "200d", "in uptrend", "no trend", "50-day"],
    "Average closing price over the last 200 (or 50) sessions - the classic long-term (or medium-term) trend line.",
    "Price above a RISING 200-day = uptrend; the ROC rule ignores everything else.",
    "Many funds use it as a risk on/off switch, which makes it partly self-fulfilling.", {})
add("Backtest stats", ["signals tested", "avg 63", "median return", "avg worst drawdown", "drawdown"],
    "Results of every historical instance of the setup over 10 years.",
    "Tells you if the pattern had an edge and how painful holding it was.",
    "Watch for survivorship bias: today's large caps are the ones that survived.", {})
add("SEC fundamentals", ["revenue", "net income", "diluted eps", "net margin", "10-k", "fundamentals", "operating income"],
    "Annual figures straight from the company's 10-K filings (SEC EDGAR).",
    "Checks whether a price trend has a business behind it: growing revenue and earnings.",
    "Net margin = net income ÷ revenue. Price rising while revenue shrinks = only the valuation multiple is "
    "expanding - more fragile.", {})
add("Earnings & EPS surprise", ["eps", "earnings", "reported eps", "eps estimate"],
    "EPS = earnings per share. Surprise = reported ÷ analyst estimate - 1.",
    "Stocks react to the surprise AND to guidance for next quarter.",
    "Most companies 'beat' because estimates get lowered beforehand - a small beat can still disappoint.", {})
add("Seasonality", ["hit", "avg return", "month", "seasonality"],
    "How an asset has performed in each calendar month historically: average return and % of years positive.",
    "A tailwind/headwind for sizing, not a reason to trade by itself.",
    "Ask why a pattern exists (tax-loss selling, heating demand). No reason = probably noise.", {})
add("Macro Pilot catalysts & scenarios", ["catalyst", "scenario"],
    "Catalysts = events that can reprice assets. Scenarios = if-then plans for what you'd do if each happens.",
    "Planning in advance means reacting with a plan instead of emotion.", "", {})

# ---------------------------------------------------------------- Prep pages
add("Streak", ["streak"], "Consecutive days with at least one routine item checked off.",
    "Market fluency is built by daily repetition - the streak keeps you honest.",
    "Missing a day resets it; that's fine - restart the next morning.", {})
add("Market call record", ["call hit rate", "graded calls", "my market calls", "open calls", "luck check", "p ="],
    "Your own directional calls (market, direction, horizon), graded automatically against real closing prices.",
    "A graded track record is concrete proof you can make calls - something to talk about in every interview.",
    "Hit rate alone can be luck. The luck check (binomial p-value) asks how often a coin-flipper would do as well; "
    "under 0.05 with 20+ calls is meaningful.", {"today": "The core of your scored call journal."})
add("Release predictions", ["release predictions", "release record", "your call:"],
    "Your Above / In line / Below call versus consensus before a data release.",
    "This is exactly what desks do before CPI or payrolls - and it trains you to know the consensus.",
    "Random guessing gets about 33% with three outcomes.", {})
add("Interview readiness", ["interview readiness", "readiness"],
    "A 0-100 coach score averaging five areas measured from what you actually do: market quiz accuracy, mental "
    "math, interview answers practiced, graded calls, and plan progress.",
    "Shows where tomorrow's practice time should go - the lowest area first.",
    "It's not a prediction of interview success; it measures preparation habits.", {})
add("Game plan week", ["week ", "deliverable", "this week's plan"],
    "One of the 13 themed weeks from Nov 30 to Feb 28, each with tasks across Markets, Interview, Career, Licensing "
    "and Build, and a deliverable.", "Keeps learning, practice and networking moving together before you leave.",
    "Behind schedule? Prioritize Markets and Career tasks.", {})
add("Mental math drill", ["mental math", "problems per drill", "drill"],
    "Timed trader-style arithmetic: percentages, bond P&L, fractions in 8ths/16ths/32nds, price moves.",
    "Many trading interviews start with a timed math screen; speed and accuracy under pressure matter.",
    "Target roughly 10 seconds per problem at 90%+ accuracy; also drill Zetamac.", {})
add("Trade pitch", ["pitch", "pitch builder"],
    "A 60-90 second argument for a trade: idea, why now, what's priced vs your view, levels, what proves you wrong, "
    "positioning.", "'Pitch me a trade' is one of the most common S&T questions.",
    "The 'what's priced' line separates good from great; always give a stop.", {})
add("Morning numbers quiz", ["morning numbers", "check my numbers", "allowed ±"],
    "A recall test on the market levels you jot down each morning (10Y, 2Y, S&P, VIX, DXY, oil, gold, Fed rate, HY).",
    "Interviewers often open with 'where's the 10-year?' - you should know it within a few bp.",
    "Say each number with its one-line driver; numbers without a reason are trivia.", {})
add("For You feed", ["for you", "watch / listen", "not for me", "shuffle", "tune your feed", "did you finish",
                     "what it has learned", "why:"],
    "A personal learning feed of podcast episodes and YouTube videos found live across the internet, in every arena "
    "you choose (markets, S&T careers, investing, PE, self-improvement, sales, baseball, golf, your own topics).",
    "It learns from you: after you open something it asks whether you finished it and whether you enjoyed it, and "
    "each answer updates how much it favors that arena, that show or channel, and those topics.",
    "Scoring mixes your stated interest, what you actually enjoy (sampled so it keeps exploring), the show's track "
    "record with you, topics you like, length fit, freshness and this week's Game Plan theme. It caps any one arena "
    "at 40% of the page and any show at 2 items, and always includes one 'exploring' pick.",
    {"learn": "The For You tab - your learning feed."})


# ---------------------------------------------------------------- Fixed-income desk (credit, structure, funding)
add("Option-adjusted spread (OAS)", ["hy oas", "ig oas", "ccc oas", "bamlh0a3hyc", "option-adjusted", "bamlh0a0hym2", "bamlc0a0cm",
                                     "option-adjusted spreads"],
    "The extra yield a basket of corporate bonds pays over Treasuries, adjusted for embedded options (callable bonds). "
    "HY = high-yield (junk) companies, IG = investment-grade. Quoted in basis points (100bp = 1%).",
    "It's the price of default risk. Spreads widening = credit investors getting nervous, which usually shows up "
    "BEFORE equities crack; tightening = risk appetite.",
    "HY is roughly 3-5x IG and much more sensitive to growth scares. Source: ICE BofA indices via FRED, end of day, "
    "1-day lag - use HYG/LQD for an intraday read.",
    {"bonds": "Read the level AND the z-score: a 300bp HY spread is tight historically - little cushion if growth wobbles.",
     "briefing": "Credit is the risk-tone cross-check: stocks up but spreads wider = don't trust the rally."},
    ["Z-score", "Percentile rank", "HYG / LQD ratio", "Credit spreads"])
add("Z-score", ["1y z", "3y z", " z ", "z-score", "zscore"],
    "How many standard deviations today's value is from its average over the window. 0 = average, +1 = higher than "
    "~84% of normal days, +2 = an unusual extreme (only ~2% of days are that high if moves were bell-shaped).",
    "It turns a raw number (e.g. 310bp) into 'is this tight or wide for THIS market?' - so you can compare HY, IG, "
    "the curve and funding on one scale.",
    "Markets have fat tails and regimes, so treat |z| > 2 as 'unusual', not 'impossible'. A 1Y z-score can look "
    "extreme just because the last year was calm - check the 3Y too.",
    {"bonds": "On credit: z below -1.5 = very tight (complacent), above +1.5 = stressed."}, ["Percentile rank"])
add("Percentile rank", ["3y pct", "1y pct", "percentile rank"],
    "The share of days in the window when the value was LOWER than today. 90% = higher than 9 out of 10 days.",
    "Percentiles don't assume a bell curve, so they're robust when data has fat tails - a good companion to the z-score.",
    "For spreads: low percentile = tight (expensive credit), high = wide (cheap credit / stress).",
    {}, ["Z-score"])
add("HYG / LQD ratio", ["hyg / lqd", "hyg/lqd"],
    "Price of the iShares high-yield ETF divided by the investment-grade ETF.",
    "Trades all day, so it's the live proxy for credit risk appetite while FRED's OAS waits until tomorrow. Rising = "
    "junk outperforming = risk-on.",
    "ETF prices also move with rates (LQD has much longer duration), so a big rates day can move the ratio on its own.",
    {}, ["Option-adjusted spread (OAS)"])
add("2s10s slope", ["2s10s", "10y minus 2y", "10y − 2y"],
    "10-year yield minus 2-year yield, in bp. The most quoted measure of the curve's slope.",
    "Negative (inverted) = the market expects the Fed to cut later because growth will slow - historically a "
    "recession warning 12-18 months ahead. Re-steepening out of inversion often happens just before/as the slowdown hits.",
    "Name the move: bull steepener (2Y falling faster - Fed cuts coming), bear steepener (10Y rising faster - "
    "inflation/term premium), bull flattener, bear flattener (2Y rising faster - hawkish Fed).",
    {"bonds": "The tile names this week's move (bull/bear, steepener/flattener) - say it that way in an interview."},
    ["5s30s slope", "2s5s10s butterfly", "Term premium"])
add("5s30s slope", ["5s30s", "30y minus 5y"],
    "30-year yield minus 5-year yield, in bp - the slope of the long end.",
    "Less tied to the Fed than 2s10s; it reacts to term premium, Treasury supply (deficits, auction sizes) and pension "
    "demand for long bonds.",
    "A steepening 5s30s with a stable front end usually means investors want more pay to hold duration - a "
    "fiscal/supply story.", {}, ["2s10s slope", "Term premium"])
add("2s5s10s butterfly", ["2s5s10s", "butterfly", "fly", "2×5y", "belly"],
    "2 × 5Y yield − 2Y − 10Y, in bp. It measures whether the middle of the curve (the 'belly') is cheap or rich "
    "versus the two ends ('wings').",
    "The 5Y is where changes in the expected Fed path hit hardest, so the fly moves when the market reprices cuts "
    "or hikes. Traders use it as a hedged way to express that view without taking an outright duration bet.",
    "Positive and rising = belly cheapening (yields there rising relative to wings). A real desk weights the legs "
    "by DV01 instead of 2:1:1; this is the simple, quoted version.", {}, ["2s10s slope"])
add("Real vs breakeven decomposition", ["10y change = real", "nominal move, split", "driven by", "real yield (tips)"],
    "Nominal 10Y yield = real yield (TIPS) + breakeven inflation. So any change in the 10Y splits exactly into a "
    "real-yield part and an inflation-expectations part.",
    "Same move, different trade: a 10Y rise led by REAL yields = tighter financial conditions (bad for gold, growth "
    "stocks); led by BREAKEVENS = inflation fear (good for commodities, TIPS).",
    "TIPS liquidity is thinner than nominal Treasuries, so breakevens also carry a small liquidity premium.",
    {"bonds": "Use it after every big rates day: 'the 10Y was up 12bp, 9 of it real yields - that's a growth/Fed story, "
              "not inflation.'"}, ["Breakeven inflation", "Real yield", "5Y5Y forward inflation"])
add("5Y5Y forward inflation", ["5y5y", "t5yifr", "5-year, 5-year forward", "5y5y forward"],
    "The average inflation rate the market expects for the five years that START five years from now.",
    "It strips out near-term noise (oil, base effects), so it's the Fed's preferred read on whether LONG-RUN "
    "expectations are anchored near 2%.",
    "Around 2.0-2.5% (on the CPI basis TIPS use) is normal. A sustained break higher is what makes a Fed stay "
    "hawkish even as growth slows.", {}, ["Breakeven inflation"])
add("SOFR", ["sofr", "secured overnight"],
    "Secured Overnight Financing Rate: the cost of borrowing cash overnight against Treasury collateral (repo). It "
    "replaced LIBOR as the main US benchmark rate.",
    "It's the plumbing: when cash or reserves get scarce, SOFR jumps before anything else.",
    "Published by the NY Fed each morning for the prior business day.", {}, ["SOFR − IORB spread", "SOFR − EFFR spread"])
add("SOFR − IORB spread", ["sofr-iorb", "sofr − iorb", "iorb", "interest on reserve"],
    "SOFR minus the rate the Fed pays banks on reserves (IORB), in bp.",
    "Banks can earn IORB risk-free at the Fed, so repo shouldn't need to pay more than that. SOFR above IORB = "
    "cash is scarce in the system - the first sign of funding stress (as in Sept 2019).",
    "Quarter-end spikes are normal (banks shrink balance sheets for reporting dates); the worry is spikes outside "
    "those windows or a rising baseline as the Fed shrinks its balance sheet (QT).", {"nowcasts": "Above +5bp outside "
    "quarter-end is the flag to watch - it can force the Fed to slow QT."}, ["SOFR", "SOFR − EFFR spread"])
add("SOFR − EFFR spread", ["sofr-effr", "sofr − effr"],
    "Secured (repo) overnight rate minus unsecured fed funds, in bp.",
    "Normally a few bp either side of zero. A sustained rise means collateral-backed funding is getting pricier than "
    "unsecured - usually heavy Treasury issuance soaking up cash.",
    "Look at it alongside the quarter-end markers on the chart.", {}, ["SOFR − IORB spread"])


# ---------------------------------------------------------------- Rigor: scoring, regime, trade ideas, execution
add("Brier score", ["brier"],
    "The average squared gap between the confidence you stated and what happened (1 if right, 0 if wrong). 0 = "
    "perfect, 0.25 = what you'd score by always saying 50/50. Brier skill = 1 - Brier/0.25.",
    "Hit rate ignores HOW confident you were. Brier punishes saying 90% and being wrong far more than saying 55% and "
    "being wrong - it measures calibration, which is what a risk manager actually cares about.",
    "Confidence here = the engine's 50-100 score read as a probability. Above 0.25 means the stated confidence is "
    "doing harm: the calls would be scored better if they all said 50%.",
    {"performance": "Compare the calibration chart's dots with the diagonal: dots below = overconfident buckets."},
    ["Hit rate / win rate", "Confidence score"])
add("Expectancy", ["expectancy", "win % vs break-even", "break-even"],
    "Average result per trade in R: win% x average win + loss% x average loss. Break-even win rate = |avg loss| / "
    "(avg win + |avg loss|).",
    "It's the number that pays. A 35% hit rate with +2R winners and -1R losers has positive expectancy; a 60% hit "
    "rate with +0.5R winners and -1R losers loses money.",
    "Judge it on a decent effective sample - with fewer than ~30 independent trades the average is mostly noise.",
    {"performance": "Win % above the break-even line = the payoff structure is working."}, ["R-multiple", "Effective sample size (N_eff)"])
add("Effective sample size (N_eff)", ["effective sample", "n_eff", "overlap at once", "to prove skill"],
    "How many INDEPENDENT calls your track record is really worth. Calls that are open at the same time and share a "
    "driver (long EURUSD, long gold and short USDJPY are all one dollar view) are counted as partly the same bet.",
    "A binomial 'skill vs luck' test assumes independent coin flips. Overlapping macro calls aren't, so the naive "
    "p-value overstates your evidence. N_eff fixes that: DEFF = 1 + (m - 1) x rho (Kish design effect), plus an "
    "AR(1) correction for streaky outcomes - the smaller N wins.",
    "m = average number of calls overlapping each call; rho = measured correlation of outcomes between overlapping "
    "calls (a 0.3 prior until there are enough pairs). Being able to explain this is a strong interview signal.",
    {"performance": "The luck-check p-value next to it is computed on N_eff - use that one, not the naive p."},
    ["Market call record", "Expectancy"])
add("Turbulence (Mahalanobis distance)", ["turbulence", "mahalanobis", "d²", "3-state", "risk direction",
                                          "risk-on / expansion", "transitional / chop", "risk-off / stress", "main drivers"],
    "A multi-asset 'how weird is today?' gauge. It measures the distance of today's moves in equities, VIX, the "
    "2s10s curve and HY credit spreads from their normal pattern, using the covariance between them (Kritzman & Li "
    "2010 'financial turbulence').",
    "Correlations matter: stocks down 2% with VIX up is normal; stocks down 2% with credit TIGHTER is unusual. "
    "Turbulence above the 95% line plus a negative risk direction = Risk-Off / Stress; calm and positive = Risk-On.",
    "d² follows a chi-square with 4 degrees of freedom if markets were normal, so 9.5 is the 95% line. Computed on a "
    "rolling 1-year window with no look-ahead; falls back to a simple z-score composite if the covariance matrix is "
    "unstable.",
    {"desk": "Use the state to size risk: risk-on = normal size, transitional = smaller, risk-off = defend."},
    ["Correlation regime", "Z-score", "Option-adjusted spread (OAS)"])
add("Trade idea anatomy", ["variant view", "expression", "invalidation", "key risk", "trade idea", "risk/reward"],
    "How a desk pitches a trade: Catalyst (what makes it move, and when), Variant view (why the market is wrong), "
    "Expression (the instrument - spot, future, option spread, curve trade), Entry / Target / Invalidation, "
    "Risk/Reward, and the Key cross-asset risk that would hurt it.",
    "Sales & trading interviews ask 'pitch me a trade'. An idea without a catalyst, an invalidation level and a "
    "named risk is just an opinion.",
    "Invalidation is where the THESIS is wrong (not just where you're down money). Here it's a daily close beyond the "
    "1.5-ATR stop. Ideas with no scheduled catalyst inside the holding period are flagged to size smaller.",
    {"opportunities": "Read the Catalyst line first: what date could prove this right or wrong?"},
    ["Entry, stop, target", "Confidence score"])
add("Intraday timing adjustment", ["intraday timing adj", "u-shape", "×1."],
    "A multiplier on the square-root market-impact estimate that depends on WHEN in the day you trade. The open is "
    "more volatile and the U-shaped volume curve is thin midday, so the same shares cost more in those buckets.",
    "The textbook Y·σ·√(Q/ADV) formula uses daily numbers and ignores intraday timing; execution desks don't.",
    "×1.00 = a schedule through average buckets. Above ×1.15 the estimator warns you to start later or cap early "
    "participation.", {}, ["Market impact"])


# ---------------------------------------------------------------- v7: plumbing, auctions, valuation, feeds
add("TGCR / BGCR (tri-party & broad GC repo)", ["tgcr", "bgcr", "tgcr-bgcr", "tri-party", "general collateral"],
    "Two NY Fed repo rates. TGCR = overnight Treasury repo in the tri-party market (money funds lending to dealers). "
    "BGCR = TGCR plus the GCF segment that runs through FICC between dealers.",
    "TGCR normally sits at or a hair below BGCR. If TGCR-BGCR goes more negative, the dealer-to-dealer GCF segment "
    "is getting expensive - a sign dealer balance sheets are stretched (common around quarter-ends and heavy "
    "Treasury settlement days).",
    "Published by the NY Fed around 8am ET for the previous business day, with volumes and percentile ranges.",
    {"nowcasts": "Read it with SOFR−IORB: both widening together outside a quarter-end is the funding-stress tell."},
    ["SOFR", "SOFR − IORB spread"])
add("OBFR (overnight bank funding rate)", ["obfr", "overnight bank funding"],
    "Overnight unsecured bank borrowing: fed funds plus Eurodollar deposits, so broader than EFFR.",
    "It should track EFFR within a basis point or two; a gap means offshore dollar funding is pricing differently.",
    "Published by the NY Fed alongside EFFR.", {}, ["SOFR − EFFR spread"])
add("SOMA holdings / QT", ["soma", "qt", "runoff", "balance sheet", "fed total assets", "walcl"],
    "SOMA (System Open Market Account) is the Fed's securities portfolio: Treasuries and agency MBS bought in QE. "
    "Fed total assets (WALCL) is the whole balance sheet.",
    "Shrinking SOMA (quantitative tightening) drains reserves from banks and adds duration supply for private "
    "investors to absorb; growth adds liquidity. The Fed ended QT runoff in Dec-2025 and began reserve-management "
    "bill purchases, so the 4-week change tells you which regime you're in.",
    "Weekly, as of Wednesday. MBS still rolls off as mortgages prepay even when Treasuries are being bought.",
    {"nowcasts": "Pair it with bank reserves: if reserves fall while SOMA is flat, the TGA or RRP is draining them."},
    ["Net liquidity", "Bank reserves"])
add("Treasury General Account (TGA)", ["tga", "treasury cash", "treasury general account"],
    "The US Treasury's checking account at the Fed. Taxes and debt sales flow in; government spending flows out.",
    "Cash sitting in the TGA is NOT in the banking system. When the Treasury rebuilds the TGA (big bill issuance, tax "
    "dates) it pulls reserves out - a quiet liquidity drain; when it spends it down (e.g. near a debt ceiling) "
    "reserves come back.",
    "From the Daily Treasury Statement (4pm ET, for the prior day). Moves of $100bn+ in a month matter for funding.",
    {"nowcasts": "TGA up + RRP already near zero = the drain comes straight out of bank reserves."},
    ["Net liquidity", "ON reverse repo (RRP)"])
add("ON reverse repo (RRP)", ["reverse repo", "rrp", "rrpontsyd"],
    "Money funds lending cash to the Fed overnight at the RRP rate (the floor of the funds rate range).",
    "RRP was a $2tn buffer of idle cash. As it drained toward zero, any further drain (QT, TGA rebuild) had to come "
    "from bank reserves - which is why repo got tighter in 2025.",
    "Daily from FRED (RRPONTSYD), $bn.", {}, ["Net liquidity", "Treasury General Account (TGA)"])
add("Bank reserves", ["bank reserves", "reserves", "wresbal"],
    "Deposits banks hold at the Fed - the system's ultimate settlement cash.",
    "When reserves get scarce, repo and fed funds rates drift up versus IORB and the Fed has to add liquidity. The "
    "level that is 'ample' is uncertain, which is why the funding spreads are watched so closely.",
    "Weekly average (FRED WRESBAL, published in $ millions; shown here in $tn / $bn).", {}, ["SOFR − IORB spread", "SOMA holdings / QT"])
add("Net liquidity", ["net liquidity"],
    "Fed total assets − Treasury cash (TGA) − overnight reverse repo: a desk shorthand for the dollar liquidity "
    "available to markets.",
    "Many macro traders track its changes against risk assets: rising net liquidity has tended to coincide with "
    "firmer equities and tighter credit. It's a heuristic, not an official statistic, and the relationship breaks "
    "down at times.",
    "Fed assets are weekly (carried forward); TGA and RRP are daily.", {}, ["Treasury General Account (TGA)",
                                                                            "ON reverse repo (RRP)"])
add("Treasury auction demand", ["bid-to-cover", "auction", "high yield", "indirect", "2-year ·", "10-year ·", "30-year ·"],
    "Each coupon auction shows how much was bid versus sold (bid-to-cover), the highest accepted yield, and who "
    "bought - indirect bidders are mainly foreign central banks and asset managers ('real money').",
    "Weak demand at a big auction can push yields up across the curve; strong demand calms supply worries. Desks "
    "judge it against the same maturity's recent auctions, not across maturities.",
    "The number traders actually quote is the TAIL: high yield minus the when-issued yield just before 1pm. "
    "That needs a live WI quote, which this terminal doesn't have, so it shows demand vs history instead.",
    {"bonds": "A weak 10Y or 30Y auction during a bear steepener is the supply story in action."},
    ["5s30s slope", "Term premium"])
add("Real effective exchange rate (REER)", ["reer", "real effective", "expensive", "cheap", "stretched",
                                            "momentum + value", "valuation"],
    "A currency's value against a trade-weighted basket of partners, adjusted for inflation differences (BIS, "
    "monthly, 2020 = 100).",
    "It's the closest thing FX has to a valuation anchor: far above its long-run average = expensive in real terms "
    "(exporters suffer, reversal risk), far below = cheap. Slow-moving, so it frames trades rather than timing them.",
    "Combine with momentum: strong + cheap is the cleanest long; strong + expensive is where reversals start.",
    {"fx": "The label after each row combines the momentum score above with the REER valuation."},
    ["Currency strength score"] if any(e["title"] == "Currency strength score" for e in E) else [])
add("Crude inventories (EIA)", ["crude inventories", "commercial crude", "cushing", "strategic petroleum", "spr",
                                "m bbl"],
    "Weekly US crude oil stocks from the EIA (Wednesdays 10:30am ET): commercial stocks, the Strategic Petroleum "
    "Reserve, and Cushing, Oklahoma - the WTI delivery hub.",
    "Builds are bearish, draws bullish - relative to expectations. Cushing levels drive the shape of the WTI futures "
    "curve: very low stocks squeeze the front months (backwardation).",
    "Compare with the same week in prior years - inventories are seasonal (refinery maintenance, driving season).",
    {}, ["WTI crude"] if any(e["title"] == "WTI crude" for e in E) else [])
add("Quote feed (live vs delayed)", ["live feed", "delayed feed", "alpaca", "finnhub", "frankfurter", "demo feed"],
    "Which data provider is pricing the tickers on screen: Alpaca or Finnhub (real-time, with your free API keys), "
    "yfinance (can lag up to ~15 minutes for some exchanges), or Frankfurter (the ECB's daily FX fix, last resort).",
    "Execution decisions need real-time prices; a delayed print can be several ticks stale in a fast market.",
    "Alpaca's free plan uses the IEX feed: real-time prices, but volume is IEX's share only.",
    {}, [])
