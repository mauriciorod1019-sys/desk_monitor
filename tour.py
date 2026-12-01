"""Audio tour: a narrated, click-through walkthrough of the whole terminal in plain English.

Each step: page (URL slug), optional tab (substring of the tab label), find (text of the element to highlight; '' =
the page title), where ('main' or 'sidebar'), say (what the narrator reads). The player (tour_js) opens the page,
clicks the tab, scrolls to and highlights the element, and reads the line aloud with the browser's voice.
"""
from __future__ import annotations


def S(page, find, say, tab="", where="main"):
    return {"page": page, "tab": tab, "find": find, "where": where, "say": say}


EPISODES = [
    {"id": "welcome", "title": "0 · Welcome: how the terminal is laid out", "steps": [
        S("briefing", "", "Welcome to your Macro Terminal tour. I'll walk you through every page, one thing at a time, "
          "in plain English. Use the buttons to pause, go back, or skip ahead whenever you want."),
        S("briefing", "Mode", "Up here is the mode switch. Desk View is the market terminal - that's what you show in "
          "an interview. Study Mode adds your prep pages: Today, Game Plan, Interview Prep and Learn.", where="sidebar"),
        S("briefing", "Demo mode", "Demo mode swaps real data for made-up data, so everything works offline. Leave it "
          "off for real markets.", where="sidebar"),
        S("briefing", "Explain mode", "Explain mode is your safety net. Hold the Option key and click anything - a "
          "number, a chart, a label - and a box pops up explaining what it is and why it matters.", where="sidebar"),
        S("briefing", "Live updates", "Live updates refresh the market pages on their own. Numbers flash green when "
          "they tick up and red when they tick down. I've paused it while this tour plays.", where="sidebar"),
        S("briefing", "", "At the top of every page there's a small badge telling you where prices come from. "
          "'Delayed feed' means Yahoo Finance, which can lag. 'Live feed' means a real-time provider like Alpaca."),
        S("briefing", "How to read this page", "And every page has this 'How to read this page' box. Open it any time "
          "you forget what you're looking at. Let's start with the page you'll open every morning."),
    ]},
    {"id": "briefing", "title": "1 · Morning Briefing", "steps": [
        S("briefing", "", "The Morning Briefing is your first stop each day. It answers one question: what happened "
          "overnight, and what's the mood of the market?"),
        S("briefing", "NEXT CATALYST", "This top row is the headline view. The first box gives today's date and the "
          "overall risk tone - risk-on means investors are buying risky things like stocks; risk-off means they're "
          "running to safety. Next to it is the next big scheduled event, like a jobs report or a Fed meeting."),
        S("briefing", "Inflation (CPI YoY)", "Inflation shows how fast prices are rising compared with a year ago. "
          "The Fed wants about two percent. Above that, the Fed stays tough; below, it can relax."),
        S("briefing", "2s10s curve", "The 2s10s curve is the 10-year Treasury yield minus the 2-year. When it's "
          "negative - called inverted - markets expect the Fed to cut later because the economy will slow."),
        S("briefing", "HY OAS", "This row is credit. HY OAS is how much extra interest risky companies pay to "
          "borrow compared with the US government. When that gap widens, investors are getting nervous - and "
          "credit usually gets nervous before stocks do."),
        S("briefing", "IG OAS", "IG is the same idea for safe, investment-grade companies, and CCC is the riskiest "
          "junk bonds. Each box tells you if the spread is high or low versus its own history - that's the z-score "
          "and percentile."),
        S("briefing", "HYG / LQD", "HYG divided by LQD compares a junk-bond fund with a safe-bond fund. It trades all "
          "day, so it's your live read on credit. Rising means investors are comfortable taking risk."),
        S("briefing", "10Y real yield", "This row is about interest rates after inflation. The real yield is what "
          "you earn on a 10-year bond after inflation. When it rises, money gets tighter - that's bad for gold and "
          "for fast-growing tech stocks."),
        S("briefing", "10Y breakeven", "The breakeven is the inflation rate the bond market expects over ten years. "
          "Real yield plus breakeven equals the normal 10-year yield."),
        S("briefing", "10Y move, 1 month", "This box splits last month's move in the 10-year yield into those two "
          "parts, so you can say 'yields rose because of real rates' or 'because of inflation fears'. Those are "
          "different stories with different trades."),
        S("briefing", "Top 5 headlines", "Below are the five headlines most likely to move markets, and the five "
          "biggest movers to check again at the close."),
        S("briefing", "Inflation & rates", "Then the desk cards. Read them left to right as one story: rates set the "
          "tone, currencies pass it along, and stocks and commodities react."),
        S("briefing", "Credit", "Each card shows the level, the move, and a tiny chart of the last month. If two "
          "cards disagree - say stocks up but credit spreads wider - one market is wrong, and that's where trade "
          "ideas come from."),
        S("briefing", "Read-aloud briefing script", "This box writes the whole briefing as a script you can read out "
          "loud. It's great practice for the 'walk me through the markets' interview question."),
        S("briefing", "Catalysts", "Now the second tab: Catalysts and calendar.", tab="Catalysts"),
        S("briefing", "surprises", "These boxes score each region's economic data against what economists "
          "expected. Plus one means much better than expected, minus one much worse. Markets move on the "
          "surprise, not the number itself.", tab="Catalysts"),
        S("briefing", "Live feed", "On the left, a live headline feed tagged by the assets each story touches. You "
          "can filter it to just the markets you care about.", tab="Catalysts"),
        S("briefing", "Recent releases vs consensus", "On the right, recent data releases versus the forecast, and "
          "what's coming up next. Before any big release, write down your guess - that habit is gold in "
          "interviews.", tab="Catalysts"),
    ]},
    {"id": "pilot", "title": "2 · Macro Pilot", "steps": [
        S("pilot", "", "Macro Pilot is the big-picture page: what is driving markets right now, and what could "
          "happen next."),
        S("pilot", "Catalysts", "Catalysts are the forces moving prices - things like the Fed, inflation, oil or "
          "growth worries. Each one comes with the evidence behind it."),
        S("pilot", "Scenarios to watch", "Scenarios are 'if this, then that' plans. If inflation comes in hot, what "
          "happens to yields, the dollar and stocks? Traders prepare these before the news, so they act instead of "
          "react."),
        S("pilot", "Data the scenarios are built from", "This box shows the raw numbers behind it all. If you add an "
          "Anthropic key, Claude writes these narratives; otherwise they come from rules."),
    ]},
    {"id": "rates", "title": "3 · Rates & Fed Pricing", "steps": [
        S("rates", "", "This page is all about central banks - the people who set short-term interest rates."),
        S("rates", "Policy rate", "This table lists the major central banks: their current rate, their last move "
          "and their next meeting. When a bank raises rates, its currency usually strengthens."),
        S("rates", "market-implied path", "This chart shows what traders are betting the Fed will do. It comes from "
          "fed funds futures - contracts whose price is one hundred minus the expected interest rate."),
        S("rates", "css:.kpi", "Each box is an upcoming Fed meeting, with the odds of a cut or a hike that the market "
          "is pricing. 'Cut seventy percent' means traders think a cut is likely but not certain."),
        S("rates", "Next Fed decision", "The second tab compares two crowds: futures traders and Kalshi, a "
          "real-money prediction market. When they disagree, that's where the debate is - and a great thing to "
          "bring up in an interview.", tab="Prediction markets"),
        S("rates", "GAP (CUT ODDS)", "The gap box shows how far apart the two crowds are on the odds of a cut.",
          tab="Prediction markets"),
        S("rates", "Data releases & rate path", "Below, Kalshi markets on the next inflation, jobs and "
          "unemployment numbers - the market's real-money forecast for each.", tab="Prediction markets"),
    ]},
    {"id": "indicators", "title": "4 · Indicators", "steps": [
        S("indicators", "", "Indicators is the economy's report card: inflation, jobs, growth, spending and "
          "confidence, region by region."),
        S("indicators", "CPI YoY", "Each card shows the latest number, the previous one, and the trend. CPI is "
          "consumer inflation; core CPI removes food and energy, which jump around."),
        S("indicators", "Unemployment rate", "The labor cards - unemployment, payrolls and jobless claims - tell you "
          "if the economy is hiring or firing. A cooling job market usually means the Fed can cut."),
        S("indicators", "Real GDP", "GDP is the size of the whole economy. Above two percent growth is healthy for "
          "the US; below one percent starts to feel like a slowdown."),
        S("indicators", "Fed funds", "And the policy rate itself, so you can compare the data with what the Fed is "
          "doing about it. Switch regions to see Europe, the UK, Japan, Canada and Australia."),
    ]},
    {"id": "nowcasts", "title": "5 · Nowcasts & Stress (and market plumbing)", "steps": [
        S("nowcasts", "", "This page tells you where the economy is heading before the official numbers come out, "
          "and whether the financial system is under stress."),
        S("nowcasts", "Atlanta Fed GDPNow", "GDPNow is the Atlanta Fed's live estimate of this quarter's growth. It "
          "updates after every data release, so you see the trend weeks before the official GDP number."),
        S("nowcasts", "Cleveland Fed", "The Cleveland Fed boxes estimate the next inflation print. Compare them with "
          "economists' forecasts before CPI day - if they disagree, you have a view."),
        S("nowcasts", "Chicago Fed NFCI", "Financial stress gauges: zero is normal, below zero is calm, above zero "
          "means stress is building."),
        S("nowcasts", "SOFR", "Now the plumbing. SOFR is what it costs to borrow cash overnight using Treasury bonds "
          "as collateral. It's the most important interest rate you've never heard of."),
        S("nowcasts", "TGCR", "TGCR and BGCR are close cousins of SOFR covering different parts of the repo market. "
          "EFFR is the fed funds rate - unsecured lending between banks."),
        S("nowcasts", "SOFR-IORB", "These spreads are the stress alarms. If SOFR rises above IORB - what the Fed "
          "pays banks on their reserves - cash is getting scarce. Spikes at quarter-end are normal; spikes in the "
          "middle of a month are a warning."),
        S("nowcasts", "SOMA holdings", "This row tracks dollar liquidity. SOMA is the pile of bonds the Fed owns. "
          "When it shrinks, that's quantitative tightening, which pulls money out of the system."),
        S("nowcasts", "Treasury cash (TGA)", "The TGA is the government's checking account at the Fed. When the "
          "Treasury fills it up, money leaves the banking system. When it spends it down, money flows back in."),
        S("nowcasts", "Net liquidity", "Net liquidity is a desk shorthand: Fed assets, minus Treasury cash, minus "
          "reverse repo. Rising net liquidity has tended to help stocks; falling has tended to hurt."),
        S("nowcasts", "2-Year", "Treasury auctions. Bid-to-cover is dollars bid for every dollar sold. Higher than "
          "usual means strong demand. Weak auctions can push yields up across the whole curve."),
        S("nowcasts", "Front month", "The VIX futures curve. VIX is the market's fear gauge. Normally later months "
          "cost more - called contango, which is calm. If the front month costs more than later ones, fear is "
          "immediate."),
        S("nowcasts", "US crude inventories", "Finally, weekly US oil inventories. When stockpiles rise more than "
          "expected, that's usually bad for oil prices; when they fall, it's usually good. Cushing, Oklahoma, is "
          "the delivery point for US oil futures, so watch it closely."),
    ]},
    {"id": "bonds", "title": "6 · Bonds & Credit", "steps": [
        S("bonds", "", "Bonds and Credit is the fixed-income desk. A bond yield is the interest rate on lending to "
          "a government or a company."),
        S("bonds", "US 2Y", "The 2-year yield tracks where the Fed is heading. The 10-year reflects growth and "
          "inflation expectations. The 30-year is long-run confidence."),
        S("bonds", "US Treasury curve", "The yield curve plots yields from short to long maturities. Comparing "
          "today's line with last week's and last month's shows you how the market is repricing."),
        S("bonds", "2s10s (10Y minus 2Y)", "Curve structure. 2s10s is the classic slope. The label tells you the "
          "type of move: 'bull' means yields falling, 'bear' means rising; 'steepener' means the gap widened, "
          "'flattener' means it narrowed. A bull steepener is the classic 'Fed is about to cut' move."),
        S("bonds", "5s30s (30Y", "5s30s is the long end of the curve. It moves on government borrowing and how much "
          "extra investors want for locking money up for decades."),
        S("bonds", "2s5s10s (2", "The butterfly compares the middle of the curve - the 5-year - with the two ends. It "
          "moves when the market changes its mind about the Fed's path. Traders use it to bet on the Fed without "
          "betting on the overall level of rates."),
        S("bonds", "What moved the 10Y", "This chart splits the 10-year's move into real yields - blue - and "
          "inflation expectations - orange. Same move in the 10-year, very different meaning."),
        S("bonds", "Credit spreads", "Credit spreads again, in more depth, with the junk-bond and investment-grade "
          "history over three years."),
        S("bonds", "Treasury auctions", "Treasury auction demand, same as on the Nowcasts page: compare each "
          "auction with that maturity's recent ones."),
        S("bonds", "Fed balance sheet", "The Fed's balance sheet and the government's cash - the liquidity "
          "backdrop for every bond trade."),
        S("bonds", "Real yields and gold", "Gold pays no interest, so when real yields rise, holding gold costs "
          "you more. That's why these two usually move in opposite directions."),
        S("bonds", "Global 10-year yields", "Global 10-year yields let you compare countries. Money flows toward "
          "higher yields, which moves currencies."),
        S("bonds", "Official daily curves", "And the official curves, straight from the US Treasury, the ECB, the "
          "Bank of Canada and Japan's Ministry of Finance. Quote these when someone asks 'where's the 2-year?'"),
    ]},
    {"id": "fx", "title": "7 · Currency Strength", "steps": [
        S("fx", "", "Currency Strength ranks eight major currencies against each other."),
        S("fx", "Strongest", "Strongest and weakest are today's winner and loser. The cleanest trade is usually the "
          "strongest currency against the weakest one."),
        S("fx", "Ranking", "The ranking scores each currency from zero to one hundred, using moves over the last "
          "hour, four hours, day and week. Fifty is neutral."),
        S("fx", "Pair strength matrix", "Read the matrix across a row. Blue means the row currency is beating the "
          "column currency."),
        S("fx", "Valuation: real", "This section adds valuation. The real effective exchange rate measures a currency "
          "against all its trading partners, adjusted for inflation. Far above its ten-year average means "
          "expensive; far below means cheap."),
        S("fx", "Real valuation vs 10-year average", "Each row combines valuation with momentum. 'Momentum plus "
          "value' is the cleanest long. 'Strong but stretched' is where reversals start."),
        S("fx", "World map", "The second tab is a world map. Pick a region to see its currency, central bank, stock "
          "index and local news in one place.", tab="World map"),
    ]},
    {"id": "cot", "title": "8 · COT Positioning", "steps": [
        S("cot", "", "COT stands for Commitments of Traders. Every week the CFTC publishes who holds which futures "
          "contracts. It tells you how crowded a trade is."),
        S("cot", "Positioning by trader group", "Each row shows a group of traders - speculators, hedgers, asset "
          "managers - and whether they're net long or short, plus the weekly change."),
        S("cot", "History", "The history chart shows how positioning has changed over time. Flows often matter more "
          "than levels: who's adding, and who's cutting?"),
        S("cot", "how extreme is each group", "This box shows how extreme each group is versus the last three years. "
          "When everyone is on one side, there's nobody left to buy - so crowded trades can reverse violently. "
          "Note the data is three days old when published."),
    ]},
    {"id": "technicals", "title": "9 · Technicals & Seasonality", "steps": [
        S("technicals", "", "Technicals and Seasonality are timing tools. They help you pick when to enter a trade, "
          "not what the trade should be."),
        S("technicals", "Setups now", "Trend Reset looks for stocks in a healthy uptrend whose momentum has cooled "
          "back to zero - a pause before the next leg up. 'Setups now' counts names that qualify today."),
        S("technicals", "Does it work?", "This section backtests the exact same setup over ten years. It's honest: "
          "it shows the hit rate and the worst drawdowns, not just the wins."),
        S("technicals", "Hit rate", "Hit rate is how often the setup made money. Compare it with buying on any random "
          "day - if it's not better than that, the setup has no edge."),
        S("technicals", "Month-by-month detail", "The Seasonality tab shows how each calendar month has performed "
          "historically. Check the hit rate, not just the average - one crazy year can fool you.", tab="Seasonality"),
    ]},
    {"id": "desk", "title": "10 · Vol · Regime · Execution", "steps": [
        S("desk", "", "This is the trading desk toolkit: options pricing, market regimes and how to execute a big "
          "order."),
        S("desk", "Implied move", "The implied move is how much the options market expects a stock to move by a "
          "certain date. It comes from the price of an at-the-money straddle."),
        S("desk", "IV / RV", "IV over RV compares implied volatility - what options charge - with realized "
          "volatility - what the stock actually does. Above one means options are expensive; below one, cheap."),
        S("desk", "3-state macro regime", "The Cross-Asset Regime tab sorts the market into three states: Risk-On, "
          "Transitional, or Risk-Off.", tab="Cross-Asset Regime"),
        S("desk", "Turbulence (Mahalanobis", "Turbulence measures how unusual today's combination of moves is. Stocks down with "
          "volatility up is normal. Stocks down while credit gets tighter is weird - and weird is a warning. Above "
          "the 95 percent line means markets are acting strangely.", tab="Cross-Asset Regime"),
        S("desk", "Stock-bond regime", "The stock-bond correlation tells you if bonds are protecting you. Negative "
          "means bonds rally when stocks fall - your hedge works. Positive means both fall together, usually "
          "because of inflation.", tab="Cross-Asset Regime"),
        S("desk", "Institutional block order estimator", "The execution tab estimates the cost of a large order. "
          "Trading ten percent of a stock's daily volume costs much more than one percent - but not ten times "
          "more. That's the square-root law.", tab="Liquidity & Block Execution"),
        S("desk", "Expected cost", "It also adjusts for time of day. The opening minutes are the most volatile, so "
          "starting there costs more.", tab="Liquidity & Block Execution"),
        S("desk", "Desk color", "The Desk Summary writes everything up as a desk note you can download.",
          tab="Desk Summary"),
    ]},
    {"id": "ideas", "title": "11 · Trade Ideas", "steps": [
        S("opportunities", "", "Trade Ideas turns the signal engine's views into trades pitched the way a sales "
          "trader would pitch them to a client."),
        S("opportunities", "Catalyst", "Catalyst: what event could make this move, and when. No catalyst means "
          "you're relying on the trend alone - so size smaller."),
        S("opportunities", "Variant view", "Variant view: why the market might have it wrong. It names the factors "
          "driving the idea, and whether you're with or against the crowd."),
        S("opportunities", "Expression", "Expression: the instrument you'd actually use - spot, futures, or an "
          "options spread that limits your loss."),
        S("opportunities", "Invalidation", "Invalidation: the price where your idea is wrong. Not just losing "
          "money - wrong. Always know it before you enter."),
        S("opportunities", "Key risk", "Key risk: the other market that could hurt this trade, like real yields "
          "for gold."),
        S("opportunities", "Open trades", "On the right, every open trade marked to the latest price, and a form to "
          "log your own calls. They get scored exactly like the engine's."),
    ]},
    {"id": "performance", "title": "12 · Performance", "steps": [
        S("performance", "", "Performance is the honest scorecard. Every call is tracked to its target, its stop, or "
          "ten trading days - wins and losses alike."),
        S("performance", "Directional accuracy", "Directional accuracy is how often a call ended up moving the right "
          "way. A coin flip gets fifty percent."),
        S("performance", "Profit factor", "Profit factor is money won divided by money lost. Above one means you're "
          "making money overall, even if you're wrong more often than right."),
        S("performance", "Brier score", "The Brier score grades confidence. Saying ninety percent and being wrong is "
          "punished much more than saying fifty-five percent and being wrong. Lower is better; 0.25 is what you'd "
          "get by always saying fifty-fifty."),
        S("performance", "Expectancy", "Expectancy is the average result per trade, measured in R - the amount you "
          "risked. This, not your win rate, is the number that pays."),
        S("performance", "Effective sample", "The effective sample shrinks your trade count when calls overlap. Ten "
          "dollar trades open at the same time are really one bet, not ten."),
        S("performance", "Luck check", "The luck check asks: could a coin-flipper have done this well? Below 0.05 "
          "suggests real skill. Being able to explain this in an interview really stands out."),
    ]},
    {"id": "today", "title": "13 · Today (Study Mode)", "steps": [
        S("today", "", "Now your prep pages. Today is your daily driver - start here every morning after the "
          "Briefing."),
        S("today", "Streak", "These boxes track your habits: your streak, today's routine, how accurate your market "
          "calls are, an interview readiness score, and the days left before you leave for baseball."),
        S("today", "Daily routine", "Tick off the daily routine as you go. Small daily reps beat cramming."),
        S("today", "Morning numbers quiz", "The morning numbers quiz asks you to recall key market levels from "
          "memory. Interviewers love asking 'where's the 10-year?'"),
        S("today", "60-second market wrap", "The 60-second wrap. Press start and talk through the markets out loud "
          "in one minute: stocks, rates, the dollar, credit, commodities, and the biggest catalyst. Then reveal the "
          "real numbers and grade yourself."),
        S("today", "My market calls", "My market calls: pitch a real trade with all four parts - catalyst, "
          "expression, invalidation and key risk. The app grades it automatically against real prices."),
        S("today", "Data release predictions", "Predict whether upcoming data will beat or miss, and it gets "
          "scored when the number comes out."),
        S("today", "Week in review", "Every Friday, write what mattered this week and download your review."),
    ]},
    {"id": "plan", "title": "14 · Game Plan", "steps": [
        S("plan", "", "Game Plan is your thirteen-week roadmap to a sales and trading seat before March first."),
        S("plan", "Readiness by area", "Readiness by area shows where you're strong and where to focus next."),
        S("plan", "13-week plan", "Each week has a theme - the Fed, inflation, currencies, options - with tasks to "
          "tick off.", tab="13-week plan"),
        S("plan", "Networking", "The networking tracker keeps your contacts and follow-ups in one place.",
          tab="Networking tracker"),
        S("plan", "Backup", "And this is where you back up all your progress to a file.", tab="13-week plan"),
    ]},
    {"id": "interview", "title": "15 · Interview Prep", "steps": [
        S("interview", "", "Interview Prep drills the four things sales and trading interviews test: fit, market "
          "knowledge, technical understanding and quick math."),
        S("interview", "Question bank", "The question bank puts the questions you haven't practiced, or scored low "
          "on, first. Answer out loud, then compare with the model answer.", tab="Question bank"),
        S("interview", "Check my chain", "Chain reactions: a scenario like 'hot inflation plus weak spending' - and "
          "you call what happens to the yield curve, the yen, credit, gold and stocks. The skill is explaining the "
          "because.", tab="Chain reactions"),
        S("interview", "Start a new drill", "Mental math: trader-style arithmetic against the clock.",
          tab="Mental math"),
        S("interview", "Start from a live opportunity", "The pitch builder turns a live trade idea into a pitch you "
          "can practice.", tab="Pitch builder"),
        S("interview", "Start a new mock", "And the mock interview: six questions across every category, like a "
          "mini superday.", tab="Mock interview"),
    ]},
    {"id": "learn", "title": "16 · Learn", "steps": [
        S("learn", "", "Last stop: Learn - your library for everything you don't know yet."),
        S("learn", "Tune your feed", "For You suggests podcasts and videos and learns from your ratings - finish "
          "something you enjoyed, and it finds more like it.", tab="For You"),
        S("learn", "Search a term", "The glossary explains every piece of jargon in the terminal. Search any word.",
          tab="Glossary"),
        S("learn", "Before the open", "The daily routine is a simple schedule for building the habit.",
          tab="Daily routine"),
        S("learn", "Page", "Page guides collect every 'How to read this page' box in one place.", tab="Page guides"),
        S("learn", "", "That's the whole terminal. Replay any episode from the player whenever you need a refresher. "
          "And remember: hold Option and click anything to have it explained. Good luck - go get that seat."),
    ]},
]


def transcript_md() -> str:
    out = ["# Macro Terminal - audio tour transcript", ""]
    for ep in EPISODES:
        out += [f"## {ep['title']}", ""]
        for i, s in enumerate(ep["steps"], 1):
            where = f"*{s['page']}{' → ' + s['tab'] if s['tab'] else ''}{' → ' + s['find'] if s['find'] else ''}*"
            out.append(f"{i}. {s['say']}  \n   {where}")
        out.append("")
    return "\n".join(out)


def n_steps() -> int:
    return sum(len(e["steps"]) for e in EPISODES)
