"""Plain-English explainers shown on every page ("How to read this page") plus the Learn page glossary.

Each page entry:  what (one paragraph) · read (how to read the numbers) · watch (what matters / signals)
                  · research (how to dig deeper) · interview (a one-liner you could say out loud)
"""
from __future__ import annotations

PAGES = {
    "today": {
        "what": "Your daily driver. The routine checklist, a recall quiz on the market numbers you jot down each "
                "morning, your own market calls graded automatically against real prices, predictions on data releases, "
                "and a Friday week-in-review you can download.",
        "read": ["**Streak** = consecutive days with at least one routine item done. Habits beat cramming.",
                 "**Call hit rate** = share of your graded calls that moved the way you said. 50% = coin flip.",
                 "**Luck check (p-value)** = the chance a coin-flipper would do at least as well. Under 0.05 with 20+ "
                 "calls = likely real skill.",
                 "**Release predictions** are graded Above / In line / Below consensus - random guessing gets ~33%."],
        "watch": ["Is your hit rate higher on high-conviction calls? If not, your conviction isn't calibrated yet.",
                  "Which markets do you call best? That's a hint about which desk fits you."],
        "research": ["Write the reason for every call. When you miss, the reason tells you what you misunderstood.",
                     "Read your week-in-review before every interview - it's your answer to 'what's interesting in "
                     "markets right now?'"],
        "interview": "\"I've logged 40 graded market calls this winter with a 58% hit rate - better on rates than FX, "
                     "which is part of why I'm drawn to a rates desk.\"",
    },
    "plan": {
        "what": "A 13-week plan from Nov 30 to Feb 28 built around your goal: a Boston S&T seat. Each week has a "
                "market theme, learning tasks, interview practice, networking actions and a deliverable - plus the "
                "resource library, a networking tracker and your résumé/demo story.",
        "read": ["**Readiness** averages five areas measured from what you actually do in the app.",
                 "**Tracks**: Markets (knowledge), Interview (practice), Career (outreach), Licensing (BMC / Series 7), "
                 "Build (your project story)."],
        "watch": ["Fall behind? Do the Markets and Career tasks first - knowledge and relationships compound.",
                  "The Series 7 requires a sponsoring firm, so those tasks only apply once someone sponsors you."],
        "research": ["Each week's resources are matched to its theme - listen on bus rides and gym sessions.",
                     "Use the networking tracker religiously: the follow-up is where most people drop the ball."],
        "interview": "\"This winter I followed a structured plan: Fed and rates first, then inflation, FX, equities and "
                     "vol - and I kept a scored record of my calls the whole time.\"",
    },
    "interview": {
        "what": "Practice for the four things S&T interviews test: fit, live market knowledge, technical "
                "understanding and quick math - plus a builder for the 'pitch me a trade' question and a timed mock.",
        "read": ["**Self-grade 1-5**: 1 = couldn't answer, 3 = OK but rambled, 5 = crisp and specific.",
                 "The question list puts unpracticed and low-scored questions first (spaced practice).",
                 "**Mental math** targets ~10 seconds per problem at 90%+ accuracy."],
        "watch": ["Market questions must use today's numbers - the cheat sheet shows them live.",
                  "Always end a pitch with a stop: risk first is how traders think."],
        "research": ["Record yourself on your phone. Listen back for filler words and hedging.",
                     "Glassdoor and the M&I guide have real reported questions - add any you hear about."],
        "interview": "\"My trade: long 2-year Treasuries into the CPI print - the market prices X, the Cleveland Fed "
                     "nowcast says Y, my stop is Z.\"",
    },
    "briefing": {
        "what": "Your morning routine in seven steps: market mood, what's on deck, the five headlines that matter, the five "
                "biggest movers, rates and credit, every desk, then a trade idea and a script to practice out loud.",
        "read": ["**Green/red** = up/down on the day. For yields, up = bond prices DOWN.",
                 "**bp (basis point)** = 0.01%. The 10Y moving 8bp in a day is a big move; 2bp is noise.",
                 "**DXY** is the dollar vs six majors (57% euro). DXY up = dollar strong = usually pressure on gold, "
                 "commodities and emerging markets.",
                 "**USD/JPY up** means the yen is *weaker* (it takes more yen to buy one dollar).",
                 "**Breakeven inflation** = nominal Treasury yield minus TIPS yield = what the bond market expects "
                 "inflation to average."],
        "watch": ["Do stocks and yields agree? Stocks up + yields up = growth optimism. Stocks down + yields up = "
                  "inflation/rates scare (the worst mix).",
                  "Copper/gold ratio rising = market sees growth; falling = risk-off.",
                  "Credit spreads (HY) widening while stocks rise is a warning - bond investors are nervous first."],
        "research": ["For each big mover, ask: was it news (earnings, guidance, M&A) or flow (sector rotation, index "
                     "rebalance)? Check the headline, then the sector ETF - if the whole sector moved, it's macro.",
                     "Write one sentence per desk before the open. Compare it with what actually happened at the close."],
        "interview": "\"Overnight the 2-year sold off 6bp after a hot jobs print, the curve bear-flattened, and the "
                     "dollar caught a bid - so I'd watch rate-sensitive tech into the open.\"",
    },
    "technicals": {
        "what": "Two price-only tools on one page. **Trend Reset (ROC)** finds names in a healthy uptrend whose "
                "momentum has cooled back toward zero - a pullback-style entry. **Seasonality** shows how each calendar "
                "month has performed historically.",
        "read": ["Each tab has its own guide - Option-click anything inside a tab for that tool's explanation.",
                 "Treat both as *context*, never as a reason on their own: a setup plus a catalyst plus positioning "
                 "is a trade idea; a setup alone is a chart."],
        "watch": ["Do ROC setups line up with a seasonally strong month? Two independent tailwinds beat one."],
        "research": ["Before acting on a setup, ask what the catalyst is and where you'd be wrong."],
        "interview": "\"Technicals are my timing tool, not my thesis. I want a macro reason to be long - say, falling real "
                     "yields for gold - and then I use a trend reset to pick an entry with a clear invalidation level.\"",
    },
    "events": {
        "what": "What could move markets next: a live headline feed tagged by asset, the economic calendar with "
                "**surprise scores** (did data beat or miss forecasts?), the earnings calendar and central-bank dates.",
        "read": ["**Expected** = the economists' consensus forecast. Markets price the consensus *before* the release, "
                 "so prices move on the **surprise** (Actual - Expected), not on the number itself.",
                 "**Surprise score** runs -1 to +1. +1 = much better than expected for the economy. For unemployment and "
                 "jobless claims a *higher* number is bad, so the sign is flipped automatically.",
                 "**Regional surprise index** = the average score of recent releases. It's a mini version of the Citi "
                 "Economic Surprise Index that macro traders watch.",
                 "**EPS surprise** = (reported EPS / estimate - 1). A beat with a stock that *falls* usually means "
                 "guidance disappointed."],
        "watch": ["A string of positive US surprises tends to push yields and the dollar up.",
                  "When surprises turn negative but the market keeps rallying, it's pricing future rate cuts.",
                  "The bigger the release (CPI, payrolls), the bigger the reaction per unit of surprise."],
        "research": ["Before a release, note the consensus and the 'whisper' (Kalshi on Rates & Fed Pricing → Prediction markets "
                     "is a great proxy). After it, note the 2Y and DXY move in the first 5 minutes.",
                     "Keep a log: event, surprise, 2Y move. After 10 releases you'll know which ones the market cares about."],
        "interview": "\"Payrolls beat by 50k but the unemployment rate ticked up, so the surprise index barely moved - "
                     "the market cared more about the household survey.\"",
    },
    "worldmap": {
        "what": "A geographic view: each region coloured by its currency's strength, with its central bank, macro "
                "prints, equity index and both Yahoo and GDELT world-news headlines.",
        "read": ["Blue = strong currency this week, red = weak (score 0-100, 50 = neutral).",
                 "GDELT scans news in 65 languages worldwide, so you'll see stories local outlets cover before the "
                 "US press picks them up."],
        "watch": ["A weak currency + rising local yields = capital flight (bad). Weak currency + falling yields = "
                  "the central bank is easing on purpose (often fine)."],
        "research": ["Pick one region a week. Read its central bank's last statement and write the 3 things it's "
                     "worried about."],
        "interview": "\"The yen is the weakest G10 currency this week even though JGB yields are rising - the market "
                     "doesn't think the BoJ will keep up.\"",
    },
    "pilot": {
        "what": "A regime read: is the macro environment risk-on or risk-off, inflationary or disinflationary? It "
                "rolls trend, credit and volatility signals into one view.",
        "read": ["**Regime** describes conditions, not a prediction. Strategies that work in one regime often fail in another."],
        "watch": ["Regime changes are the most important moments - that's when positioning gets caught offside."],
        "research": ["Read about the four macro 'seasons' (growth up/down x inflation up/down) and which assets win in each."],
        "interview": "\"We're in a growth-up, inflation-down regime - historically the best quadrant for equities "
                     "and credit.\"",
    },
    "rates": {
        "what": "Central-bank policy rates, what futures say the Fed will do, the US curve and real yields.",
        "read": ["**Fed funds futures** settle at 100 minus the average rate for their month. If a contract trades "
                 "at 96.25, the market expects a 3.75% average. Chaining months gives the implied path (CME FedWatch method).",
                 "**Real yield** = nominal yield - expected inflation. It's the true cost of money; rising real yields "
                 "hurt gold and long-duration growth stocks."],
        "watch": ["When the 2Y falls faster than the 10Y (bull steepener) the market is pricing cuts.",
                  "Compare the futures-implied path with Kalshi's Fed odds - when they disagree, one of them is wrong."],
        "research": ["Read the latest FOMC statement and the dot plot. Is the market pricing more or fewer cuts than the dots?"],
        "interview": "\"Futures price about 1.5 cuts by June, fewer than the dots - the market is skeptical inflation "
                     "is beaten.\"",
    },
    "indicators": {
        "what": "Official macro prints by region (FRED), plus extra international series from **DBnomics** - a free "
                "aggregator of 100+ statistics agencies (Eurostat, ONS, OECD, Japan's Statistics Bureau...).",
        "read": ["**YoY** (year over year) compares with the same month last year - smooths out seasonality.",
                 "**MoM** compares with last month - noisier but shows turns faster. 0.3% MoM ≈ 3.6% annualized.",
                 "**Stale** means the agency hasn't published recently; **discontinued** means the series stopped."],
        "watch": ["The direction of inflation matters more than the level for markets: 3% and falling is "
                  "dovish, 2.5% and rising is hawkish."],
        "research": ["For any number, find the release calendar on the agency's website and note the next date.",
                     "DBnomics series IDs look like Provider/Dataset/Series - search db.nomics.world, copy the ID into "
                     "config.DBNOMICS_INDICATORS."],
        "interview": "\"Euro-area core inflation is still above 2.5% YoY, so the ECB can't cut as fast as the Fed.\"",
    },
    "seasonality": {
        "what": "How each asset has historically performed in each calendar month (hit rate and average return).",
        "read": ["**Hit rate** = % of years the month was positive. 70%+ over 15+ years is meaningful; 55% is a coin flip."],
        "watch": ["Seasonality is a tailwind, not a reason to trade. Use it to size, not to decide."],
        "research": ["Ask *why* a pattern exists (tax-loss selling in December, heating demand for nat gas). No "
                     "reason = probably noise."],
        "interview": "\"Gold has been up in January 70% of the last 20 years, partly Chinese New Year demand.\"",
    },
    "bonds": {
        "what": "Treasury yields, the curve, real yields and international curves straight from official sources: "
                "US Treasury, ECB, Bank of Canada and Japan's Ministry of Finance.",
        "read": ["**Yield curve** = yields by maturity. Normally upward sloping (lend longer, earn more).",
                 "**2s10s** = 10Y yield - 2Y yield. Negative = inverted, historically a recession warning (with a long lag).",
                 "**Bear steepener** (long yields up most) = inflation/supply fear. **Bull steepener** (short yields "
                 "down most) = cuts priced. **Bear flattener** = hikes priced. **Bull flattener** = growth scare.",
                 "**Duration**: a 10Y bond loses roughly 8-9% if yields rise 1%."],
        "watch": ["US-German and US-Japan 10Y spreads drive EUR/USD and USD/JPY over months.",
                  "JGB yields rising fast can pull money home from the US - a global rates risk."],
        "research": ["Pull up the Treasury auction calendar. Weak auctions (high 'tail') push yields up."],
        "interview": "\"The curve bear-steepened 10bp this week on supply worries - term premium is coming back.\"",
    },
    "fx": {
        "what": "Which of the eight major currencies are strong or weak, computed from all 28 currency pairs.",
        "read": ["Each currency gets a 0-100 score from its moves vs all the others (50 = neutral).",
                 "Trading the **strongest vs the weakest** currency is the classic way to use a strength meter."],
        "watch": ["Strength that agrees with rate differentials (carry) and data surprises tends to persist."],
        "research": ["When a currency jumps, check: central bank speaker? data surprise? risk-off (JPY/CHF/USD rally)?"],
        "interview": "\"AUD is the strongest G10 currency this week - copper's up and Aussie data keeps beating.\"",
    },
    "cot": {
        "what": "Who is long or short each futures market, from the CFTC's weekly Commitments of Traders. Three "
                "reports: **Legacy** (speculators vs hedgers), **TFF** for financial futures (leveraged funds, asset "
                "managers, dealers) and **Disaggregated** for commodities (managed money, producers, swap dealers).",
        "read": ["Data is as of **Tuesday**, published **Friday** - it's 3 days old when you see it.",
                 "**Leveraged funds / managed money** = hedge funds & CTAs: fast, trend-following money.",
                 "**Asset managers** = pensions & mutual funds: slow, big, long-term.",
                 "**Producers/hedgers** are usually on the opposite side of price (miners sell gold when it rises).",
                 "**3y percentile**: 95+ means positioning is the most extreme in 3 years - crowded."],
        "watch": ["Extremes are contrarian: when everyone's long, there's no one left to buy.",
                  "Divergence between leveraged funds and asset managers often marks turning points."],
        "research": ["Pair COT with price: crowded long + price stops rising = vulnerable to a squeeze lower."],
        "interview": "\"Leveraged funds are the most short Treasuries in 3 years - the basis trade - so a rally could "
                     "force covering.\"",
    },
    "roc": {
        "what": "The hedge-fund trader's 'trend reset': stocks above a rising 200-day average whose 50-day rate of "
                "change has pulled back near zero - a pause inside an uptrend. Now with SEC-filed fundamentals.",
        "read": ["**ROC(50)** = % change over 50 trading days. Near 0 in an uptrend = consolidation, not breakdown.",
                 "**200-day average rising** = the long-term trend is up. The rule ignores anything below it.",
                 "**Fundamentals** come straight from 10-K filings (SEC EDGAR): revenue and earnings growth tell you "
                 "whether the trend has a business reason."],
        "watch": ["Best setups: price trend up + revenue growing + margins stable. Price up while revenue shrinks = "
                  "multiple expansion only, more fragile."],
        "research": ["Open the latest 10-K's 'Risk Factors' and 'MD&A' sections for any name you'd buy."],
        "interview": "\"NVDA's ROC reset to near zero above a rising 200-day while revenue grew 60% - that's a "
                     "pullback in a fundamentally driven trend.\"",
    },
    "desk": {
        "what": "Trader tools: implied vs realized volatility (is the event priced rich or cheap?), correlation "
                "regimes, and execution cost estimates for block trades.",
        "read": ["**3-state regime**: Mahalanobis turbulence (how unusual today's cross-asset moves are) plus a risk direction -> Risk-On / Transitional / Risk-Off.",
                 "**Intraday timing adj.** scales square-root impact for when in the day you trade - the open costs more.",
                 "**Implied move** ≈ 0.8 × straddle price: what options say the stock will move by expiry.",
                 "**IV/RV > 1.25** = options expensive vs how much the stock actually moves; **< 0.85** = cheap.",
                 "**Square-root impact**: cost ≈ Y × daily vol × √(order size / daily volume). Doubling size costs ~41% more, not 2x."],
        "watch": ["Implied vol typically collapses after earnings ('vol crush') - selling rich vol before events "
                  "is a classic trade, with tail risk."],
        "research": ["Before an earnings date, compare implied move with the last 8 actual earnings moves."],
        "interview": "\"The straddle implies 6%, but the last eight prints averaged 4% - vol looks rich.\"",
    },
    "opportunities": {
        "what": "A rules-based engine that scores each asset on trend, momentum, seasonality, positioning, carry, "
                "currency strength and **macro surprises**, then proposes swing trades with ATR stops.",
        "read": ["Each idea is pitched like a desk would: **Catalyst** (what and when), **Variant view**, **Expression** (instrument), **Invalidation**, **Key risk**.",
                 "**Confidence 50-100** = how strongly the factors agree (50 = no edge).",
                 "**ATR** (average true range) = typical daily range. Stop 1.5 ATR, target 3 ATR = risk 1 to make 2 (2R).",
                 "**Factor bars** right = bullish, left = bearish. Many agreeing bars matter more than one big one."],
        "watch": ["Factors disagreeing (trend up, positioning crowded) = smaller size or wait."],
        "research": ["For each idea, write the one thing that would prove it wrong. That's your real stop."],
        "interview": "\"EUR/USD scores 72 long: trend, carry and data surprises all point the same way.\"",
    },
    "performance": {
        "what": "The honest scoreboard: every engine idea, ROC setup and your own calls tracked to stop, target or time-out.",
        "read": ["**Brier score** grades the stated confidence: 0.25 = no better than always saying 50/50, lower = better calibrated.",
                 "**Expectancy** = average R per trade - the number that pays, not the win rate. Compare win % with the break-even win % next to it.",
                 "**Effective sample (N_eff)** shrinks the trade count for calls that overlap in time and share a driver; the luck-check p-value uses N_eff.",
                 "**R-multiple**: +2R = hit target, -1R = stopped. Expectancy = average R per trade.",
                 "**Win rate** alone is meaningless - 40% wins at 2R beats 60% wins at 0.5R."],
        "watch": ["Need ~30+ trades before trusting any statistic."],
        "research": ["Group results by factor: which factor actually adds edge? Drop the ones that don't."],
        "interview": "\"Expectancy is +0.3R over 60 trades - the edge comes mostly from trend in FX.\"",
    },
    "ideas": {
        "what": "Write a market idea, lock it, then see how it did on past US data releases. Every idea stays in the log.",
        "read": ["**Pass** needs all four checks. It means worth watching, not trade it.",
                 "**Fail** means not shown. With about 40 events, an idea that truly works 60% of the time is missed more often than it's found.",
                 "**Luck** is how often shuffling the same trades across the same releases does at least as well.",
                 "**The reaction** is the jump from the prior close to the 9:30 open. Nobody could trade it knowing the number."],
        "watch": ["Each idea on a release raises the bar for all of them, so an early Pass can turn into a Fail.",
                  "Results since locking are the most honest: those releases hadn't happened when you wrote the idea."],
        "research": ["Before you lock an idea, write down what would prove your reasoning wrong."],
        "interview": "",
    },
    "predictions": {
        "what": "Real-money prediction markets (Kalshi, a CFTC-regulated exchange) on the Fed, CPI, payrolls and "
                "unemployment, next to what fed funds futures imply.",
        "read": ["A contract pays $1 if the event happens. Price 0.72 = the market says **72% probability**.",
                 "**Bid/ask spread** wide = few traders, treat the probability as rough.",
                 "Ladders like 'CPI above 2.8% / 3.0% / 3.2%' form a distribution: the 50% crossing is the market's median forecast.",
                 "**Volume / open interest** = how much money backs the number."],
        "watch": ["Kalshi vs futures disagreeing by 10+ points on a Fed decision = worth investigating.",
                  "Odds jumping right after a speech or data print = the market's real-time reaction."],
        "research": ["Before CPI: Kalshi median vs economist consensus (Briefing → Catalysts) vs Cleveland Fed nowcast "
                     "(Nowcasts page). Three independent forecasts - who was closest?"],
        "interview": "\"Kalshi prices a 72% chance of a December cut versus about 65% in fed funds futures - the "
                     "retail crowd is more dovish than the futures market.\"",
    },
    "nowcasts": {
        "what": "Real-time estimates of the economy *before* official data comes out (GDPNow, St. Louis Fed news "
                "index, Cleveland Fed inflation nowcast) and financial-stress gauges, including the VIX futures curve.",
        "read": ["**GDPNow** = Atlanta Fed model estimate of this quarter's real GDP growth (annualized %). It "
                 "updates after each data release.",
                 "**Cleveland nowcast** = daily estimate of this month's CPI/PCE using oil and gasoline prices.",
                 "**NFCI** (Chicago Fed): negative = looser-than-average financial conditions; positive = tighter.",
                 "**STLFSI** (St. Louis Fed stress): 0 = normal, above 0 = more stress than average.",
                 "**VIX futures curve**: normally upward sloping (**contango**). When the front month is above later "
                 "months (**backwardation**), the market is in panic mode."],
        "watch": ["GDPNow falling sharply while stocks rally = market is betting on cuts.",
                  "Stress rising + VIX curve flattening = de-risk early."],
        "research": ["Compare the Cleveland CPI nowcast with the consensus on the Briefing → Catalysts tab before every CPI print."],
        "interview": "\"GDPNow is tracking 2.4% and the Cleveland nowcast has core CPI at 0.24% MoM - no reason for "
                     "the Fed to rush.\"",
    },
}

GLOSSARY = {
    "Rates & bonds": {
        "Basis point (bp)": "0.01 percentage point. 4.25% → 4.33% is +8bp.",
        "Yield vs price": "Move opposite. Yields up = bond prices down.",
        "2s10s": "10-year minus 2-year yield. Negative = inverted curve.",
        "Term premium": "Extra yield investors demand for locking money up longer.",
        "Real yield": "Nominal yield minus expected inflation (TIPS yield).",
        "Breakeven": "Nominal minus real yield = market-implied inflation.",
        "Duration": "Price sensitivity to yields; ~% price change for a 1% yield move.",
        "Fed funds futures": "Settle at 100 - average Fed funds rate for the month.",
        "Dot plot": "Each FOMC member's projected rate path, published quarterly.",
    },
    "FX": {
        "Base/quote": "EUR/USD = price of 1 euro in dollars. EUR is base.",
        "Carry": "Earning the rate differential by owning the higher-yielding currency.",
        "Safe havens": "JPY, CHF, USD - tend to rally when markets panic.",
        "DXY": "Dollar index vs EUR, JPY, GBP, CAD, SEK, CHF (57% euro).",
        "Pip": "0.0001 in most pairs, 0.01 in yen pairs.",
    },
    "Macro": {
        "Consensus": "Median economist forecast for a data release.",
        "Surprise": "Actual minus consensus - what actually moves prices.",
        "Nowcast": "Model estimate of the current period before official data.",
        "Core inflation": "Excludes food and energy - the Fed's focus.",
        "PCE vs CPI": "PCE is the Fed's target measure; usually runs ~0.3-0.5pp below CPI.",
        "Nonfarm payrolls": "Monthly US jobs added (BLS), first Friday of the month.",
        "PMI": "Purchasing managers' survey; above 50 = expansion.",
    },
    "Volatility & options": {
        "Implied vol (IV)": "Volatility priced into options.",
        "Realized vol (RV)": "How much the asset actually moved.",
        "Straddle": "Call + put at the same strike; profits from a big move either way.",
        "Vol crush": "IV collapsing after the event passes.",
        "Contango / backwardation": "Futures above / below spot. VIX backwardation = panic.",
        "VIX": "30-day implied vol of the S&P 500. ~12-15 calm, 20+ nervous, 30+ stress.",
    },
    "Positioning & flows": {
        "COT": "CFTC weekly report of futures positions by trader type.",
        "Open interest": "Total contracts outstanding.",
        "Crowded trade": "Positioning at an extreme - vulnerable to sharp reversals.",
        "Short squeeze": "Shorts forced to buy back, accelerating a rally.",
        "Basis trade": "Long cash Treasuries, short futures, financed with repo - big hedge fund trade.",
    },
    "Trading & risk": {
        "ATR": "Average true range - typical daily move, used to size stops.",
        "R-multiple": "Profit or loss in units of initial risk.",
        "Expectancy": "Average R per trade = edge.",
        "Rate of change (ROC)": "% change over N periods.",
        "200-day moving average": "The classic long-term trend line.",
        "Market impact": "Price moved by your own order; grows with size/volume.",
    },
}

ROUTINE = [
    ("Before the open (15 min)", "Morning Briefing top to bottom. Write one line per desk. Check Events for today's "
     "releases and the consensus. Look at Kalshi odds for anything big."),
    ("At the open", "Watch the first 15 minutes of the 2Y yield and DXY - they tell you the macro tone for the day."),
    ("Midday", "Trade Ideas page: any new setups? For each, write the thesis and what would prove it wrong."),
    ("At the close", "Revisit the 5 movers from the morning. Was the move news or flow? Did your desk calls hold?"),
    ("Friday", "COT report (3pm ET). Who added, who cut? Update Performance; review which factors worked."),
    ("Weekly deep-dive", "Pick one region (World Map) or one stock (ROC + its 10-K). Write a 5-sentence pitch."),
]

SOURCES = [
    ("Yahoo Finance (yfinance)", "Prices, options, news, economic & earnings calendars", "Unofficial; can rate-limit"),
    ("FRED (St. Louis Fed)", "US & global macro series, GDPNow, NFCI, stress index", "Official, free, no key (CSV)"),
    ("DBnomics", "Eurostat, ONS, OECD, Japan Statistics Bureau and 100+ agencies", "Free aggregator, no key"),
    ("US Treasury", "Daily par yield curve 1M-30Y", "Official"),
    ("ECB Data Portal", "Euro-area AAA government yield curve", "Official"),
    ("Bank of Canada Valet", "Canadian benchmark bond yields", "Official"),
    ("Japan Ministry of Finance", "JGB yields 1Y-40Y", "Official"),
    ("CFTC", "Commitments of Traders: Legacy, TFF, Disaggregated", "Official, weekly"),
    ("Kalshi", "Prediction-market odds on Fed, CPI, payrolls", "CFTC-regulated exchange, public API"),
    ("Cleveland Fed", "Daily CPI/PCE inflation nowcast", "Official"),
    ("Cboe", "VIX futures settlement prices", "Official exchange data"),
    ("GDELT", "Global news in 65 languages, tagged by country", "Free research project"),
    ("SEC EDGAR", "Fundamentals from 10-K XBRL filings", "Official; set a contact email"),
    ("Stooq", "Backup daily prices", "Optional; free API key since 2026"),
]
