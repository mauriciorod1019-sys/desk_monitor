"""Game plan content: resource library, a 13-week plan (Nov 30, 2026 -> Feb 28, 2027), daily routine and the
interview question bank. Pure data - views/plan.py, views/today.py and views/interview.py render it.

Resources were checked to be active in 2026. Where an exact channel/episode URL wasn't verified, the link is a
search URL instead of a guessed address.
"""
from __future__ import annotations

import pandas as pd

PLAN_START = pd.Timestamp("2026-11-30")        # Monday
DEPARTURE = pd.Timestamp("2027-03-01")         # leave for baseball
WEEKS = 13


def _yt(q: str) -> str:
    return "https://www.youtube.com/results?search_query=" + q.replace(" ", "+")


def _pod(q: str) -> str:
    return "https://podcasts.apple.com/us/search?term=" + q.replace(" ", "%20")


# ------------------------------------------------------------------ resource library
# id: (name, type, url, cost, what it's for, how to use it)
RESOURCES = {
    "oddlots": ("Odd Lots (Bloomberg)", "Podcast", "https://podcasts.apple.com/us/podcast/odd-lots/id1056200096", "Free",
                "Joe Weisenthal & Tracy Alloway on market plumbing and whatever is moving markets this week. New "
                "episodes Mondays and Thursdays.",
                "Your default commute listen. After each episode, write 3 bullet points and one question you'd ask "
                "a trader about it."),
    "macromusings": ("Macro Musings (Mercatus)", "Podcast",
                     "https://podcasts.apple.com/us/podcast/macro-musings-with-david-beckworth/id1099277290", "Free",
                     "David Beckworth interviews economists and central bankers on monetary policy.",
                     "Pick episodes about the Fed, Treasury market or inflation. Denser - listen at 1x and pause."),
    "forwardguidance": ("Forward Guidance (Blockworks)", "Podcast / YouTube", "https://www.youtube.com/@ForwardGuidanceBW",
                        "Free", "Macro interviews plus a weekly roundup of rates, liquidity, the dollar and positioning.",
                        "The weekly roundup is a great Friday recap - compare their read with your own Week-in-review."),
    "gsexchanges": ("Goldman Sachs Exchanges", "Podcast",
                    "https://podcasts.apple.com/us/podcast/exchanges-at-goldman-sachs/id948913991", "Free",
                    "Short (20-30 min) episodes with Goldman researchers and desk heads.",
                    "Great for how a bank talks to clients: notice how they frame a view in 2-3 points. Copy that structure."),
    "macrovoices": ("Macro Voices", "Podcast", _pod("Macro Voices Erik Townsend"), "Free",
                    "Long-form weekly interviews with macro hedge fund managers; strong on oil, rates and gold.",
                    "Weekend listen. Skip to the main interview; note each guest's trade and their reasoning."),
    "ttu": ("Top Traders Unplugged", "Podcast", _pod("Top Traders Unplugged"), "Free",
            "Systematic and trend-following managers - directly relevant to your ROC trend-reset work.",
            "Listen once you're comfortable with trend/momentum; use it to sharpen how you explain your own strategy."),
    "boyle": ("Patrick Boyle On Finance", "YouTube / Podcast", "https://www.youtube.com/c/PatrickBoyleOnFinance", "Free",
              "A hedge fund manager and professor explaining markets, financial history and current events.",
              "One video a week. Great for the 'what's happening and why' questions interviewers like."),
    "fedguy": ("Joseph Wang - The Fed Guy", "YouTube / Blog / Book", "https://www.youtube.com/@Fedguy12", "Free (book paid)",
               "Former senior trader on the Fed's Open Markets Desk; explains Fed plumbing, QT, repo and Treasury funding.",
               "Read his book 'Central Banking 101' in weeks 2-4 - it's the best short guide to how the Fed really works."),
    "moneymacro": ("Money & Macro", "YouTube", _yt("Money and Macro Joeri Schasfoort"), "Free",
                   "Clear, research-heavy explainers on macro, monetary policy and markets.",
                   "Use when a concept doesn't click - search the channel for the topic."),
    "shiller": ("Financial Markets - Yale (Robert Shiller)", "Course", "https://www.coursera.org/learn/financial-markets-global",
                "Free to audit", "Nobel laureate's intro to markets, risk, bonds, options, banking and regulation.",
                "Watch at 1.5x, one module a week. Skip assignments unless you want the certificate."),
    "bmc": ("Bloomberg Market Concepts (BMC)", "Certificate",
            "https://www.bloomberg.com/professional/product/bloomberg-market-concepts/", "Paid web access, or free on "
            "some library/university terminals",
            "~8 hours of core modules (economic indicators, currencies, fixed income, equities) and a certificate for "
            "your résumé.", "Do one module every 2-3 days in weeks 1-3; put the certificate on LinkedIn and your résumé."),
    "mi_st": ("Mergers & Inquisitions - S&T interview guide", "Guide",
              "https://mergersandinquisitions.com/sales-and-trading-interview-questions/", "Free",
              "Covers fit, market, product and brainteaser questions, plus a checklist and book list.",
              "Read it once in week 5, then use it as a checklist against the Interview Prep page."),
    "zetamac": ("Zetamac arithmetic game", "Practice tool", "https://arithmetic.zetamac.com", "Free",
                "The standard 2-minute mental-math sprint traders use.",
                "5 minutes daily. Log your score in Today; aim for steady improvement week over week."),
    "tradermath": ("Tradermath", "Practice tool", "https://www.tradermath.org/", "Free tier",
                   "Mental math, online-assessment style tests and a trading interview question database.",
                   "Use after Zetamac is comfortable - trader-style percentages and decimals."),
    "khan": ("Khan Academy - Finance & capital markets", "Course",
             "https://www.khanacademy.org/economics-finance-domain/core-finance", "Free",
             "Short videos on bonds, interest rates, options, forwards and the money supply.",
             "Your fallback whenever a basic concept feels shaky - 10-minute fixes."),
    "fomc": ("Federal Reserve - FOMC calendar & statements", "Primary source",
             "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm", "Free",
             "Meeting dates, statements, minutes and the dot plot - straight from the source.",
             "Read the Dec 9 statement the day it comes out and compare it with the previous one line by line."),
    "book_cb101": ("Central Banking 101 - Joseph Wang", "Book", "", "Paid",
                   "How the Fed, banks, repo and the Treasury market actually connect.", "Weeks 2-4."),
    "book_natenberg": ("Option Volatility & Pricing - Sheldon Natenberg", "Book", "", "Paid",
                       "The trader's options bible: volatility, the greeks, spreads.",
                       "Chapters 1-6 in weeks 6-8 alongside the Vol desk page."),
    "book_tuckman": ("Fixed Income Securities - Tuckman & Serrat", "Book", "", "Paid",
                     "Rates and bonds the way a rates desk thinks: duration, DV01, curves, repo.",
                     "Reference text; read the duration and curve chapters in weeks 3-4."),
    "book_liars": ("Liar's Poker - Michael Lewis", "Book", "", "Paid",
                   "The culture of a 1980s bond trading floor - an easy, fun read that gives you language and stories.",
                   "Holiday-week read."),
    "book_wizards": ("Market Wizards - Jack Schwager", "Book", "", "Paid",
                     "Interviews with legendary traders on process, risk and psychology.",
                     "One chapter at a time; note each trader's risk rule."),
}

# ------------------------------------------------------------------ 13-week plan
# each task: (id, track, text, page or resource id or "")
#   tracks: Markets · Interview · Career · Licensing · Build
W = []


def week(n, theme, why, tasks, deliverable):
    start = PLAN_START + pd.Timedelta(weeks=n - 1)
    W.append({"n": n, "start": start, "end": start + pd.Timedelta(days=6), "theme": theme, "why": why,
              "tasks": [{"id": f"w{n}_{i}", "track": t, "text": x, "link": l} for i, (t, x, l) in enumerate(tasks)],
              "deliverable": deliverable})


week(1, "Rates & the Fed: the anchor of everything",
     "Every desk starts the day with rates. If you can explain the 2Y, the 10Y and what the Fed is likely to do, you "
     "can follow any conversation on the floor.",
     [("Markets", "Do the Morning Briefing + morning-numbers quiz 5 days this week", "today"),
      ("Markets", "Read the How-to-read panels on Rates, Bonds and Prediction Markets", "rates"),
      ("Licensing", "BMC module 1: Economic Indicators", "bmc"),
      ("Markets", "Listen: 2 Odd Lots episodes on the Fed or the Treasury market", "oddlots"),
      ("Interview", "Write your 60-second 'tell me about yourself' (baseball -> BDO -> markets) and say it out loud 3x",
       "interview"),
      ("Career", "Send 5 outreach emails to Boston boutiques / small funds about a winter seat", ""),
      ("Markets", "Make 3 market calls in Today (e.g. 2Y direction this week) - start your track record", "today")],
     "One paragraph: where the Fed is, what's priced for Dec 9, and your view.")
week(2, "Fed (Dec 9) + CPI (Dec 10): the biggest week of the quarter",
     "A live FOMC decision followed by CPI the next morning is the best possible lesson: you'll watch futures, Kalshi "
     "and the curve reprice in real time, twice.",
     [("Markets", "Before Dec 9: write your call (cut/hold) + what the 2Y does after; log it in Today", "today"),
      ("Markets", "Before CPI on Dec 10: compare consensus (Events), Cleveland nowcast (Nowcasts) and Kalshi's median; "
                  "log an Above / In line / Below prediction in Today", "today"),
      ("Markets", "On Dec 9: read the statement at 2pm ET, then note 2Y, DXY and S&P moves at 2:05 and 4:00", "fomc"),
      ("Licensing", "BMC module 2: Currencies", "bmc"),
      ("Markets", "Start 'Central Banking 101' (chapters 1-3)", "book_cb101"),
      ("Markets", "Watch 2 Fed Guy videos on QT / repo", "fedguy"),
      ("Interview", "Mental math: 5 min/day (Zetamac or the drill in Interview Prep)", "zetamac"),
      ("Career", "5 more outreach emails; follow up on week-1 emails", "")],
     "FOMC + CPI post-mortem: what was priced, what happened, how each market reacted, and whether your calls were right.")
week(3, "Inflation & data: the surprise game",
     "Markets trade the surprise, not the number. Learn consensus, nowcasts and prediction markets well enough to "
     "forecast a print yourself.",
     [("Markets", "Build your Dec 10 CPI scorecard (consensus vs nowcast vs Kalshi vs actual), then predict every "
                  "release with a consensus this week in Today", "today"),
      ("Licensing", "BMC modules 3-4: Fixed Income & Equities -> download the certificate", "bmc"),
      ("Markets", "Yale Financial Markets (Shiller): modules 1-2", "shiller"),
      ("Markets", "Tuckman: duration & DV01 chapters (or Khan Academy bonds if new to it)", "book_tuckman"),
      ("Interview", "Practice 5 market questions in Interview Prep and self-grade them", "interview"),
      ("Career", "Add BMC certificate to LinkedIn + résumé; message 3 alumni (Rice / Richmond / Belmont Hill)", "")],
     "BMC certificate earned. A CPI scorecard: your forecast vs consensus vs nowcast vs actual.")
week(4, "FX & the dollar",
     "The dollar transmits rate differences across the world. FX questions are common in S&T interviews because "
     "they test macro reasoning.",
     [("Markets", "Currency Strength + World Map daily; explain the strongest and weakest currency each day", "fx"),
      ("Markets", "Learn carry: why USD/JPY tracks the US-Japan rate gap (Bonds page: official JGB curve)", "bonds"),
      ("Markets", "Finish Central Banking 101", "book_cb101"),
      ("Markets", "Listen: Forward Guidance weekly roundup + 1 Macro Musings episode", "forwardguidance"),
      ("Interview", "Write and say out loud: 'What's your view on the dollar?' (2 points + risk)", "interview"),
      ("Career", "Coffee chats: aim for 2 calls this week; send thank-you notes within 24h", "")],
     "A 1-page FX note: your G10 ranking and one pair you'd trade, with entry, stop and catalyst.")
week(5, "Holiday week: positioning, flows and the stories of the floor",
     "Quiet markets = time to go deeper. COT positioning teaches you who's on the other side of a trade.",
     [("Markets", "COT page: all three reports; write down the 3 most crowded trades", "cot"),
      ("Markets", "Read Liar's Poker (holiday read)", "book_liars"),
      ("Interview", "Read the M&I S&T interview guide end to end", "mi_st"),
      ("Interview", "Draft your 'Why S&T?' and 'Why this firm?' answers", "interview"),
      ("Markets", "Week-in-review on Friday (Today page export)", "today"),
      ("Career", "Light week: 2-3 friendly check-ins with your network", "")],
     "Crowded-trades memo + polished 'Why S&T' answer.")
week(6, "Equities, earnings & your stock pitch",
     "'Pitch me a stock' is guaranteed. Combine your golf-products idea with real fundamentals and a catalyst.",
     [("Markets", "Finalize the golf-products stock pitch: thesis, 3 drivers, valuation, catalyst, risks", "interview"),
      ("Markets", "Use Trend Reset (ROC) + SEC fundamentals to check the chart and the business", "roc"),
      ("Markets", "Shiller modules 3-4", "shiller"),
      ("Interview", "Record yourself pitching for 2 minutes; cut it to 90 seconds", "interview"),
      ("Career", "New year push: 10 outreach emails; ask each contact for one more name", ""),
      ("Markets", "Track the early-January jobs report with a prediction in Today (date on the Briefing → Catalysts tab)", "today")],
     "A 90-second stock pitch you can deliver cold.")
week(7, "Options & volatility",
     "Vol is how the market prices uncertainty. Even on a cash desk, you'll be expected to know what implied vol, "
     "a straddle and the VIX mean.",
     [("Markets", "Natenberg chapters 1-3", "book_natenberg"),
      ("Markets", "Vol desk page: compare implied vs realized move for 3 stocks before their earnings", "desk"),
      ("Markets", "Nowcasts & Stress: learn the VIX futures curve; note contango/backwardation daily", "nowcasts"),
      ("Interview", "Answer the options questions in Interview Prep (put-call parity, greeks basics)", "interview"),
      ("Licensing", "If a firm sponsors you: book the Series 7 and start the study plan", ""),
      ("Career", "Follow up with every open conversation; ask for a desk visit or shadow day", "")],
     "Earnings vol study: implied vs actual moves for 3 names.")
week(8, "Macro trade pitch",
     "Trading interviews love 'pitch me a trade'. A macro pitch shows you can connect data, policy, positioning and risk.",
     [("Interview", "Build a macro trade pitch with the Pitch Builder (Interview Prep) from a live Opportunity", "interview"),
      ("Markets", "Back it with: Events (catalyst), COT (positioning), Bonds/FX (levels), Seasonality", "opportunities"),
      ("Markets", "Listen: 2 Macro Voices or Top Traders Unplugged episodes; note each guest's trade", "macrovoices"),
      ("Interview", "Pitch it out loud 3 times; get to 60 seconds", "interview"),
      ("Licensing", "Series 7 study block (if sponsored)", ""),
      ("Career", "Target: 2 coffee chats + 1 'can I sit with your desk for a morning?' ask", "")],
     "A 60-second macro trade pitch with entry, stop, target and catalyst.")
week(9, "Credit & the plumbing",
     "Credit spreads and funding markets are where stress shows up first. Knowing them makes you sound senior.",
     [("Markets", "Morning Briefing credit desk: explain HY vs IG and what widening means each day", "briefing"),
      ("Markets", "Read about the Treasury basis trade (Odd Lots / Fed Guy) and repo", "oddlots"),
      ("Markets", "Nowcasts & Stress: NFCI and the stress index - what would make them spike?", "nowcasts"),
      ("Interview", "Mock interview #1: 10 questions out loud, timed (Interview Prep)", "interview"),
      ("Licensing", "Series 7 study block (if sponsored)", ""),
      ("Career", "Send a 'here's what I've been building' note with a screenshot of this terminal to warm contacts", "")],
     "Mock interview #1 scored; list of weakest 5 answers.")
week(10, "Commodities & geopolitics",
     "Oil, gold and copper tie macro to the real economy - and they're often the first market questions interviewers ask.",
     [("Markets", "Briefing commodities desk daily: explain oil, gold and copper moves in one line each", "briefing"),
      ("Markets", "COT Disaggregated: managed money in crude and gold", "cot"),
      ("Interview", "Fix your 5 weakest answers from mock #1", "interview"),
      ("Markets", "Shiller modules 5-6 (bonds, options, banking)", "shiller"),
      ("Career", "Ask 2 contacts for a mock interview / resume critique", "")],
     "Commodities 1-pager: your view on oil and gold with a reason each.")
week(11, "Superday simulation",
     "Put it all together under pressure. Speed, clarity and composure matter as much as knowledge.",
     [("Interview", "Mock interview #2: market Qs + pitch + fit + math, timed, recorded", "interview"),
      ("Interview", "Mental math: hit your best Zetamac score this week", "zetamac"),
      ("Markets", "Morning numbers quiz: aim for 90%+ all week", "today"),
      ("Licensing", "Series 7 practice exams (if sponsored)", ""),
      ("Career", "Lock in conversations for next fall's role; confirm who to update in-season", "")],
     "Mock #2 scored higher than mock #1 on every section.")
week(12, "Your edge: the terminal story",
     "This terminal is your differentiator. Be ready to demo it in 2 minutes and explain what your call record shows.",
     [("Build", "Write the project paragraph for your résumé and a 2-minute demo script", "learn"),
      ("Build", "Review Performance: your call hit rate, by asset and conviction - what did you learn?", "performance"),
      ("Interview", "Practice: 'Walk me through something you built' - out loud, 2 minutes", "interview"),
      ("Career", "Send thank-you + update notes to everyone who helped this winter", "")],
     "A 2-minute demo you can do on a laptop in an interview.")
week(13, "Pre-season handoff: keep the habit alive",
     "You leave March 1. Set up a lighter in-season routine so you stay market-literate and keep relationships warm.",
     [("Markets", "Design your in-season routine: 15-minute briefing + Odd Lots on bus rides", "today"),
      ("Career", "Calendar monthly check-ins with your top 5 contacts during the season", ""),
      ("Build", "Export your Week-in-reviews and call record (they're your proof of work)", "today"),
      ("Licensing", "Sit the Series 7 if scheduled before departure", "")],
     "In-season plan written; contacts scheduled; proof-of-work exported.")
PLAN = W

# ------------------------------------------------------------------ daily routine (Today page)
DAILY = [
    ("am_numbers", "Morning numbers: 2Y, 10Y, Fed pricing, S&P/Nasdaq futures, VIX, DXY, USD/JPY, oil, HY spread",
     "Write them in your notebook, then take the quiz to check your recall."),
    ("am_brief", "Read the Morning Briefing top to bottom", "One line per desk: what moved and why."),
    ("am_events", "Check today's releases and make a call on any big one", "Above, in line or below consensus?"),
    ("listen", "Listen: this week's assigned podcast/video", "Write 3 bullets + 1 question."),
    ("drill", "5 minutes of mental math", "Zetamac or the drill in Interview Prep."),
    ("question", "Answer today's interview question out loud", "Then type the short version and self-grade it."),
    ("pm_close", "At the close: revisit the 5 movers and grade your open calls", "Was it news or flow?"),
]

# ------------------------------------------------------------------ interview question bank
# (id, category, question, framework / model answer, follow-up to expect)
QUESTIONS = [
    ("fit_tell", "Fit", "Tell me about yourself.",
     "60-90 seconds, three beats: (1) Rice BBA -> Richmond master's in data analytics & finance while pitching D1; "
     "(2) real deal exposure - BDO Capital sell-side work (buyer lists, models, pitch decks) and operating experience "
     "in welding and property renovation; (3) why markets now: you built your own macro terminal, track a scored record "
     "of your calls, passed the SIE. End with why you're here today.",
     "Why did you build the terminal? What's your hit rate?"),
    ("fit_whyst", "Fit", "Why sales & trading (and not investment banking)?",
     "You get your buzz from being right on a call and seeing the result fast - S&T gives daily feedback, IB gives "
     "feedback over months. Mention competition and pressure (pitching) and that sales comes naturally to you. "
     "Avoid 'I like fast-paced environments' without proof - your proof is baseball + the call journal.",
     "Sales or trading? Which product?"),
    ("fit_baseball", "Fit", "How does pro baseball prepare you for a trading floor?",
     "Pick 2: handling failure publicly (a 3-run homer allowed, next pitch matters), preparation (scouting reports = "
     "pre-market prep), staying process-focused when results are noisy (like trading). Give one specific story.",
     "Tell me about a time you failed."),
    ("fit_weak", "Fit", "What's a weakness?",
     "Real but fixable, with proof you're fixing it: e.g. financial modeling speed - you're taking a modeling course "
     "and timing yourself. Never a fake weakness.", "How will you know it's fixed?"),
    ("fit_desk", "Fit", "Which desk interests you most and why?",
     "Have one answer but show flexibility: e.g. rates or macro because you start every day with the 2Y/10Y and the "
     "Fed, and your terminal is built around it - 'but I'm open to where I'd add most value'.",
     "What's the 10-year at right now?"),
    ("mkt_10y", "Markets", "Where's the 10-year and why has it moved recently?",
     "Level (to the bp), direction over the week, the driver (data surprise, Fed pricing, supply, risk sentiment), "
     "and one implication (mortgages, tech stocks, the dollar). Use the live number from the Briefing.",
     "Where do you think it goes from here?"),
    ("mkt_fed", "Markets", "What is the market pricing for the Fed, and do you agree?",
     "Quote fed funds futures odds and Kalshi for the next meeting, then cuts priced over the next year. Your view + "
     "one data point that would change it.", "What would make them hike?"),
    ("mkt_movers", "Markets", "What's been the most interesting thing in markets this week?",
     "Pick ONE story you understand deeply (not the headline everyone knows). Structure: what happened -> why -> who "
     "wins/loses -> what you'd do. Your Week-in-review is the prep for this.", "How would you trade it?"),
    ("mkt_dollar", "Markets", "What's your view on the dollar?",
     "Rate differentials (US vs others), growth/data surprises, risk sentiment (safe haven), positioning (COT). "
     "Give a direction, a pair and a risk.", "Why not just buy gold?"),
    ("mkt_oil", "Markets", "Where's oil and what drives it?",
     "Level for WTI/Brent, supply (OPEC+, US shale), demand (China, global growth), inventories, geopolitics. Link to "
     "inflation expectations.", "How does oil affect the Fed?"),
    ("mkt_pitch", "Markets", "Pitch me a trade.",
     "Structure (60s): idea -> why now (catalyst) -> what's priced vs your view -> levels (entry, stop, target, R:R) "
     "-> risk (what proves you wrong) -> positioning. Use the Pitch Builder.", "What's your stop and why there?"),
    ("mkt_stock", "Markets", "Pitch me a stock.",
     "Company in one line -> 2-3 thesis points the market misses -> valuation vs peers -> catalyst with a date -> "
     "risks. Your golf-products idea.", "What's the bear case?"),
    ("tech_bond", "Technical", "If interest rates rise, what happens to bond prices? By how much?",
     "Prices fall. Size ≈ duration × yield change: a 10Y with duration ~8.5 loses ~8.5% if yields rise 1% (100bp). "
     "Convexity makes the loss slightly smaller than that.", "What's DV01?"),
    ("tech_curve", "Technical", "What does an inverted yield curve mean?",
     "Short yields above long yields: the market expects cuts / slower growth. Historically preceded recessions with "
     "a long and variable lag. Mention how it un-inverts (bull vs bear steepening).", "Is the curve inverted now?"),
    ("tech_duration", "Technical", "What is duration and DV01?",
     "Duration = % price change for a 1% yield move (and the weighted-average time to cash flows). DV01 = dollar "
     "change for a 1bp move = price × duration × 0.0001.", "Which has more duration: a 2Y or a 30Y?"),
    ("tech_real", "Technical", "What's a real yield and why does it matter for gold?",
     "Nominal yield minus expected inflation (TIPS yield). Gold pays no income, so higher real yields raise the "
     "opportunity cost of holding it.", "Why did gold rise with real yields recently?"),
    ("tech_options", "Technical", "What's implied volatility and what's a straddle?",
     "IV = volatility priced into options. A straddle = call + put at the same strike; profits from a big move "
     "either way; ATM straddle ≈ expected move.", "When would you sell a straddle?"),
    ("tech_pcp", "Technical", "What's put-call parity?",
     "C - P = S - K·e^(-rT) (no dividends). A call minus a put at the same strike/expiry behaves like owning the "
     "stock financed with borrowing. Violations = arbitrage.", "How would you arbitrage it?"),
    ("tech_greeks", "Technical", "Explain delta, gamma and vega simply.",
     "Delta: option price change per $1 stock move (≈ probability of finishing in the money). Gamma: how fast delta "
     "changes. Vega: sensitivity to implied vol.", "Who is long gamma?"),
    ("tech_carry", "Technical", "What's a carry trade?",
     "Borrow in a low-rate currency, invest in a high-rate one, earning the differential. Works in calm markets, "
     "unwinds violently in risk-off (yen rallies).", "Why does the yen rally in a crisis?"),
    ("tech_repo", "Technical", "What's repo?",
     "A collateralized short-term loan: sell a Treasury today and buy it back tomorrow at a slightly higher price. "
     "The plumbing that finances dealers and leveraged funds.", "What happened in Sept 2019?"),
    ("tech_cot", "Technical", "How would you use positioning data?",
     "COT shows who's long/short; extremes are contrarian (crowded trades unwind). Combine with price: crowded + "
     "stalling = vulnerable.", "Where's positioning most extreme now?"),
    ("tech_spread", "Technical", "What are credit spreads telling you right now?",
     "HY and IG spreads over Treasuries = price of default risk. Tight = complacency/strong economy; widening = "
     "stress, often before equities fall. Quote the live level.", "Why might spreads widen without a recession?"),
    ("sales_client", "Sales", "A client calls after a hot CPI print. What do you tell them in 30 seconds?",
     "Headline vs consensus, core detail, market reaction (2Y, dollar, equities), what it means for the Fed, and one "
     "trade idea or hedge for THEIR portfolio. End with a question about their positioning.",
     "The client is long duration - what do you suggest?"),
    ("sales_pen", "Sales", "Sell me your terminal.",
     "Ask what they need first (discovery), then pitch the 1-2 features that solve it, quantify the value, handle an "
     "objection, close with a next step. Sales is listening first.", "Why would I pay for this over Bloomberg?"),
    ("math_ev", "Math", "I roll a die and pay you the number shown. What would you pay to play?",
     "Expected value = (1+2+3+4+5+6)/6 = 3.5. You'd pay less than 3.5 to have an edge.",
     "What if you can re-roll once?  (EV = 4.25)"),
    ("math_bp", "Math", "A $10m position in a 10Y with duration 8. Yields up 15bp. P&L?",
     "≈ -10,000,000 × 8 × 0.0015 = -$120,000.", "And the DV01?  ($8,000)"),
    ("math_pct", "Math", "Stock at $247.32 drops 1.7%. New price?",
     "247.32 × 0.017 ≈ 4.20 -> ≈ $243.12.", "And if it then rises 1.7%?"),
]

# what an interviewer could ask about any live number on the Briefing (used by the market quiz)
QUIZ_ITEMS = [  # id, label, source key, tolerance, unit, why it matters
    ("q10y", "US 10-year Treasury yield", "^TNX", 0.10, "%", "The global benchmark rate - mortgages, valuations, the dollar."),
    ("q2y", "US 2-year Treasury yield", "DGS2", 0.10, "%", "The market's read on the Fed over the next two years."),
    ("qspx", "S&P 500 index", "^GSPC", 0.015, "rel", "The global equity benchmark."),
    ("qvix", "VIX", "^VIX", 2.0, "", "Wall Street's fear gauge."),
    ("qdxy", "Dollar index (DXY)", "DX-Y.NYB", 1.0, "", "Dollar vs six majors."),
    ("qjpy", "USD/JPY", "USDJPY=X", 1.5, "", "Yen per dollar - carry and Japan policy."),
    ("qeur", "EUR/USD", "EURUSD=X", 0.012, "", "The world's most traded pair."),
    ("qwti", "WTI crude ($/bbl)", "CL=F", 2.0, "", "Feeds inflation and growth expectations."),
    ("qgold", "Gold ($/oz)", "GC=F", 0.02, "rel", "Safe haven; moves against real yields and the dollar."),
    ("qfed", "Fed funds target (upper bound)", "DFEDTARU", 0.01, "%", "The policy rate everything keys off."),
    ("qhy", "High-yield credit spread", "BAMLH0A0HYM2", 0.30, "%", "The price of default risk."),
]


# ------------------------------------------------------------------ cross-asset chain-reaction drills
# Rapid-fire "X happens - what does Y do in the first hour?" scenarios. Answers are the textbook FIRST-ORDER
# reaction; the 'why' gives the transmission chain and, where real markets often disagree, the second-order caveat.
UP, DOWN, FLAT = "Up / wider", "Down / tighter", "Little change"
STEEP, FLATTER = "Steeper", "Flatter"
CHAIN_DRILLS = [
    {"id": "ch_cpi_retail", "title": "Hot core CPI + weak retail sales",
     "scenario": "Core CPI prints 0.5% m/m vs 0.3% expected; retail sales the same morning come in at -0.6% vs +0.2%.",
     "moves": {
         "2s10s": (FLATTER, "Hot core = fewer Fed cuts, so the 2Y rises most; weak spending caps the 10Y. Bear flattener."),
         "USD/JPY": (UP, "US front-end yields up widens the US-Japan rate gap - dollar up vs yen."),
         "HY OAS": (UP, "Higher rates AND weaker consumer = worse for leveraged borrowers: spreads widen."),
         "Gold": (DOWN, "Real yields rise on the hawkish repricing - the cost of holding gold goes up."),
         "S&P 500": (DOWN, "Stagflation mix: higher discount rate and weaker earnings outlook.")}},
    {"id": "ch_nfp_hot", "title": "Payrolls blowout with hot wages",
     "scenario": "Nonfarm payrolls +350k vs +150k expected, average hourly earnings +0.6% m/m.",
     "moves": {
         "2Y yield": (UP, "Strong labor + wage pressure = Fed holds longer; the 2Y reprices cuts out."),
         "2s10s": (FLATTER, "Front end moves more than the long end on a Fed repricing - bear flattener."),
         "DXY": (UP, "Higher US yields relative to the world pull money into dollars."),
         "Gold": (DOWN, "Real yields up and a stronger dollar both weigh on gold."),
         "HY OAS": (FLAT, "Two forces cancel: better growth (tighter) vs higher rates (wider). Often little net move "
                          "- say both sides in an interview.")}},
    {"id": "ch_fed_50", "title": "Fed cuts 50bp when 25bp was priced",
     "scenario": "The FOMC cuts 50bp; futures had ~80% odds of 25bp. Statement says 'risks to employment have risen'.",
     "moves": {
         "2s10s": (STEEP, "2Y falls hard on a faster cutting path; 10Y falls less (inflation/term premium). Bull steepener."),
         "USD/JPY": (DOWN, "US rate advantage shrinks - dollar down vs yen."),
         "Gold": (UP, "Lower real yields and a weaker dollar."),
         "S&P 500": (UP, "First reaction: cheaper money. Caveat: if the market reads it as a PANIC cut (Fed sees "
                         "something bad), equities can reverse within hours."),
         "HY OAS": (DOWN, "Lower funding costs help leveraged borrowers - initially tighter.")}},
    {"id": "ch_boj_hike", "title": "Bank of Japan surprise hike",
     "scenario": "The BoJ hikes 25bp unexpectedly and signals more; JGB 10Y jumps 15bp.",
     "moves": {
         "USD/JPY": (DOWN, "Higher Japanese yields shrink the US-Japan gap and force carry-trade unwinds - yen rallies."),
         "Nikkei 225": (DOWN, "Stronger yen hurts exporters' earnings."),
         "S&P 500": (DOWN, "Yen-funded carry trades get unwound globally (the Aug-2024 playbook): risk assets sold."),
         "US 10Y yield": (FLAT, "Two-way: Japanese investors may repatriate (bearish USTs) but risk-off buys USTs. "
                                "Usually small first-order move."),
         "Gold": (UP, "Weaker dollar and a risk-off tone.")}},
    {"id": "ch_oil_shock", "title": "Oil supply shock",
     "scenario": "A Middle East supply disruption sends Brent up 15% overnight.",
     "moves": {
         "10Y breakeven": (UP, "Energy feeds straight into headline CPI - inflation expectations rise, short tenors most."),
         "USD/CAD": (DOWN, "Canada is an oil exporter: CAD strengthens, so USD/CAD falls."),
         "S&P 500": (DOWN, "Higher input costs and a consumer tax; energy stocks up but the index falls."),
         "Gold": (UP, "Geopolitical haven demand plus inflation hedging."),
         "2s10s": (FLATTER, "Inflation scare lifts the front end (Fed can't ease) while growth worries cap the long end.")}},
    {"id": "ch_china_credit", "title": "China property-developer default",
     "scenario": "A large Chinese developer misses a dollar-bond payment; contagion fears spread to Asian credit.",
     "moves": {
         "Copper": (DOWN, "Chinese construction is the biggest single source of copper demand."),
         "AUD/USD": (DOWN, "Australia exports iron ore to China and AUD trades as a China/risk proxy."),
         "HY OAS": (UP, "Credit contagion and risk-off: spreads widen globally."),
         "US 10Y yield": (DOWN, "Flight to quality into Treasuries."),
         "Gold": (UP, "Haven demand, plus lower US yields cut the cost of holding it.")}},
    {"id": "ch_supply", "title": "Bigger Treasury auctions",
     "scenario": "Treasury's refunding announcement raises coupon auction sizes more than dealers expected.",
     "moves": {
         "2s10s": (STEEP, "More long-dated supply needs a higher term premium - the long end sells off most. Bear steepener."),
         "US 30Y yield": (UP, "Duration supply has to be absorbed at a higher yield."),
         "S&P 500": (DOWN, "Higher long-end yields raise the discount rate, hitting long-duration growth stocks most."),
         "USD/JPY": (UP, "Higher US yields widen the gap vs Japan."),
         "Gold": (DOWN, "Higher real yields raise the opportunity cost of a zero-yield asset.")}},
    {"id": "ch_repo", "title": "Repo squeeze outside quarter-end",
     "scenario": "Mid-month, SOFR prints 20bp above IORB and the Fed's Standing Repo Facility sees heavy use.",
     "moves": {
         "SOFR − IORB": (UP, "By definition: secured funding is now more expensive than what the Fed pays on reserves."),
         "Odds Fed slows QT": (UP, "Reserves look scarce - repo pressure is what led the Fed to slow and then end QT in 2025."),
         "HY OAS": (UP, "Funding stress makes dealers and levered investors cut risk."),
         "DXY": (UP, "A dollar-funding squeeze raises demand for dollars."),
         "S&P 500": (DOWN, "Liquidity drain: levered positions get cut.")}},
]
CHAIN_OPTIONS = {"2s10s": [STEEP, FLATTER, FLAT]}           # every other asset: [UP, DOWN, FLAT]


def chain_options(asset: str) -> list[str]:
    return CHAIN_OPTIONS.get(asset, [UP, DOWN, FLAT])


# Add the chain drills to the interview question bank as "Cross-asset" questions
QUESTIONS += [
    (d["id"], "Cross-asset", f"{d['scenario']} Walk me through the immediate impact on {', '.join(d['moves'])}.",
     " ".join(f"{a}: {m[0].split(' /')[0].lower()} - {m[1]}" for a, m in d["moves"].items()),
     "Which of those would you actually trade, and how would you express it?")
    for d in CHAIN_DRILLS]
