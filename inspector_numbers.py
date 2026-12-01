"""Number interpretation for the click-to-explain inspector.

When you click something that shows a number, the inspector finds the matching spec below (by the element's label)
and explains: what the number is OF, what to compare it with, a verdict band (good / normal / bad...), and caveats.

Spec fields
  label    regex (JavaScript syntax, case-insensitive) matched against the element's label
  page     optional page slug the spec is limited to
  src      where the number is: "value" (default) or "sub" (the small line under it); num_re picks it out
  entry    KB entry title used for the rest of the popover (what it is / why / notes)
  means    what the number literally is. Placeholders: {v} shown value, {x} number, {ax} absolute number,
           {sub} the small line, {label}, {n} sample size, {row} row name
  compare  the benchmark to judge it against
  bands    [[upper_bound (exclusive, None = infinity), verdict, tone, comment], ...] checked in order on the number
           (on |number| when abs=True). tone: good / bad / warn / neutral
  n_re     regex to find a sample size anywhere in the page's KPI text; min_n = below this, add a small-sample warning
"""
from __future__ import annotations

N = []


def num(label, means, compare, bands, entry=None, page=None, src="value", num_re=None, abs_=False, n_re=None,
        min_n=None, caveat="", n_sub=False, small=None):
    """n_sub: look for the sample size in the element's own sub line instead of the whole page.
    small: warning shown when n < min_n ({n} and {min_n} placeholders)."""
    N.append({"label": label, "means": means, "compare": compare, "bands": bands, "entry": entry, "page": page,
              "src": src, "num_re": num_re, "abs": abs_, "n_re": n_re, "min_n": min_n, "caveat": caveat,
              "n_sub": n_sub, "small": small or "Small sample: only {n} closed trades so far. Below ~{min_n}, a number "
                                                 "like this is mostly luck - treat it as a first read, not a verdict."})


TRADES = r"(\d+)\s+closed trades"

# ------------------------------------------------------------------ Performance page
num(r"^directional accuracy", page="performance", entry="Hit rate / win rate", n_re=TRADES, min_n=30,
    means="{v} of the engine's closed trades finished in the direction it called: price ended higher than entry on a "
          "LONG call, or lower on a SHORT call - whether or not the stop or target was hit.",
    compare="A coin flip gets 50%. Above 50% = the engine picks direction better than chance. But direction alone "
            "doesn't make money: with 2R targets and 1R stops, you can be profitable well below 50%.",
    caveat="",
    bands=[[40, "Poor", "bad", "Worse than a coin flip by a clear margin - the calls are leaning the wrong way. "
                               "On this page: profit factor {k:Profit factor}, cumulative {k:Cumulative R}."],
           [50, "Below random", "warn", "Slightly worse than a coin flip. Whether that's a problem depends on payoff - on "
                                        "this page profit factor is {k:Profit factor} and cumulative result is "
                                        "{k:Cumulative R} (profit factor above 1 / positive R = the bigger winners are "
                                        "still covering the extra losers)."],
           [55, "About random", "neutral", "Roughly coin-flip direction. Any profit comes from the 2:1 payoff, not "
                                           "from picking direction."],
           [62, "Good", "good", "Meaningfully better than chance - most professional systematic strategies live "
                                "in the 52-60% range."],
           [None, "Excellent / check it", "good", "Unusually high. Great if it holds, but small samples often look "
                                                  "this good by luck."]])
num(r"^target hit rate", page="performance", entry="Hit rate / win rate", n_re=TRADES, min_n=30,
    means="{v} of closed trades reached the full 2R target before the stop or the time limit.",
    compare="Break-even for a 2R target / 1R stop is 33.3% (1 win of +2R pays for 2 losses of -1R). Time-outs make "
            "the real break-even a bit different, but 33% is the line to beat.",
    bands=[[25, "Rarely reaches target", "bad", "Well below the 33% line - most profit (if any) comes from trades that "
                                                "timed out in the green rather than hitting the full target. Realized R:R "
                                                "here is {k:Realized R:R} vs the 2.00 design."],
           [33.3, "Below break-even", "warn", "Just under the 33% line - roughly flat to slightly losing on hits alone."],
           [45, "Profitable", "good", "Above the 33% break-even: the 2:1 payoff makes this a winning profile."],
           [None, "Strong", "good", "Hitting a 2R target this often is a strong edge (if the sample is large enough)."]])
num(r"^profit factor", page="performance", entry="R-multiple", n_re=TRADES, min_n=30,
    means="Total R won on winning trades divided by total R lost on losing trades. {v} means every 1R lost was "
          "matched by {x}R won.",
    compare="1.0 = break-even. 1.3-1.5 = decent, 1.5-2 = good, above 2 = excellent (or a small sample).",
    bands=[[1.0, "Losing", "bad", "Losses outweigh wins."], [1.3, "Marginal", "warn", "Slightly profitable - costs and "
                                                                                      "slippage could erase it."],
           [2.0, "Good", "good", "A solid, tradeable edge."], [None, "Excellent", "good", "Very strong - verify the "
                                                                                       "sample size."]])
num(r"^cumulative r", page="performance", entry="R-multiple", n_re=TRADES, min_n=30,
    means="The sum of every closed trade's result in R (risk units). {v} = if you risked $100 per trade, you'd be "
          "about ${usd100} {updown} in total.",
    compare="0R = break-even. Divide by the number of trades for expectancy (average R per trade): +0.1 to +0.3R per "
            "trade is a good systematic edge.",
    bands=[[0, "Net loser", "bad", "The strategy has lost money so far."],
           [None, "Net winner", "good", "The strategy has made money so far."]])
num(r"^realized r:r", page="performance", entry="R-multiple",
    means="Average winning trade divided by average losing trade (in R). {v} = the typical win is {x} times the "
          "typical loss.",
    compare="The design target is 2.0x (3 ATR target vs 1.5 ATR stop). Below 2 means winners are being cut short by "
            "time-outs; above 2 means losers are smaller than planned.",
    bands=[[1, "Wins smaller than losses", "bad", "You need a hit rate above 50% to profit with this."],
           [1.8, "Below design", "warn", "Winners exit before the target fairly often (time-outs)."],
           [None, "On or above design", "good", "Payoffs are working as intended."]])
num(r"^avg win", page="performance", entry="R-multiple",
    means="The average result of winning trades, in R. {v} = a typical winner made {x} times the amount risked.",
    compare="Max possible is +2.0R (the target). Lower averages mean many winners closed at the time limit.",
    bands=[[1, "Small", "warn", "Most winners are time-outs, not target hits."], [None, "Healthy", "good", ""]])
num(r"^avg loss", page="performance", entry="R-multiple",
    means="The average result of losing trades, in R. {v} = a typical loser lost {ax} times the amount risked.",
    compare="Worst case is -1.0R (the stop). Closer to 0 means many losers were cut at the time limit before the stop.",
    bands=[[-0.95, "Full stops", "neutral", "Most losers hit the full stop."], [None, "Contained", "good",
                                                                                  "Losers are often smaller than 1R."]])
num(r"^avg duration", page="performance", entry="Duration",
    means="Closed trades stayed open {v} on average.",
    compare="Engine trades time out at 10 sessions; ROC setups at 63. Short durations = stops/targets hit quickly "
            "(volatile markets).", bands=[[None, "", "neutral", ""]])
num(r"^target r:r", page="performance", entry="Entry, stop, target",
    means="The planned reward-to-risk on each trade: target distance ÷ stop distance = {v}.",
    compare="2.0 = risk 1 to make 2. Break-even hit rate = 1 ÷ (1 + R:R) = 33% at 2.0.", bands=[[None, "", "neutral", ""]])

# ------------------------------------------------------------------ ROC backtest
num(r"^signals tested", page="roc", entry="Backtest stats",
    means="{v} historical trend-reset signals across the universe over ~10 years, each followed for 63 sessions.",
    compare="Under ~30 signals, statistics are noise. A few hundred gives a reasonable read.",
    bands=[[30, "Too few", "bad", "Don't trust the stats yet."], [100, "Thin", "warn", "Indicative only."],
           [None, "Decent sample", "good", "Enough to take the averages seriously (still beware survivorship bias)."]])
num(r"^avg \d+-day return", page="roc", entry="Backtest stats", src="value",
    means="The average return {v} in the 63 sessions (~3 months) after a reset signal. Compare it with the line below: "
          "{sub}.",
    compare="The edge is the GAP between the setup's return and buying the same stocks on any random day - not the "
            "raw number, because these stocks mostly went up over the decade anyway.",
    bands=[[0, "Negative", "bad", "On average the setup lost money."], [None, "Positive", "good",
                                                                      "Check that it beats the any-day baseline."]])
num(r"^hit rate", page="roc", entry="Hit rate / win rate",
    means="{v} of reset signals were higher 63 sessions later. Baseline: {sub}.",
    compare="Judge it against the 'any day' rate shown underneath: +5 points or more above it suggests a real edge.",
    bands=[[50, "Below coin flip", "bad", ""], [None, "Above 50%", "neutral", "Now compare with the any-day baseline."]])
num(r"^median return", page="roc", entry="Backtest stats",
    means="Half of all signals did better than {v} over 63 sessions, half did worse.",
    compare="If the median is much lower than the average, a few huge winners drive the average - typical of trend "
            "following.", bands=[[0, "Typical signal lost", "warn", ""], [None, "Typical signal made money", "good", ""]])
num(r"^avg worst drawdown", page="roc", entry="Backtest stats", abs_=True,
    means="On average, the position fell {ax}% below the entry price at its worst point while being held.",
    compare="This is the pain you must sit through. Compare it with the average return: a -8% typical dip for a +2% "
            "average gain is a poor ratio.",
    bands=[[5, "Mild", "good", ""], [10, "Moderate", "warn", "Expect real swings - size positions accordingly."],
           [None, "Painful", "bad", "Large dips are common; most people would get shaken out."]])
num(r"^setups now", page="roc", entry="Rate of change (ROC)",
    means="{v} stocks currently meet every rule: above a rising 200-day average, ROC was strongly positive, and has "
          "now reset to near 0.", compare="Zero is normal in strong or weak markets; many at once often happens "
                                          "after a broad pullback inside a bull market.",
    bands=[[1, "None today", "neutral", ""], [None, "Candidates", "good", "Chart each one and check fundamentals."]])
num(r"^in uptrend", page="roc", entry="200-day moving average",
    means="{v} of the scanned names are above a rising 200-day average (the only ones the rule will trade).",
    compare="Above ~60% = broad bull market; below ~40% = most stocks in downtrends (fewer, riskier setups).",
    bands=[[None, "", "neutral", ""]])
num(r"^net margin", page="roc", entry="SEC fundamentals",
    means="Net income ÷ revenue = {v}: the company keeps {x} cents of profit from every dollar of sales.",
    compare="S&P 500 average is roughly 10-13%. Software/semis often 25%+, retail and autos often under 5%. "
            "Rising margins over time = operating leverage.",
    bands=[[0, "Loss-making", "bad", ""], [8, "Thin", "warn", ""], [20, "Healthy", "good", ""],
           [None, "Very high", "good", "Typical of dominant tech or asset-light businesses."]])
num(r"^(revenue|net income|diluted eps) fy", page="roc", entry="SEC fundamentals", src="sub",
    num_re=r"([+-]?\d+(?:\.\d+)?)%",
    means="{label}: {v}. Growth vs the prior fiscal year: {x}%.",
    compare="Revenue growth above ~10% a year is strong for a large company; mega-cap tech often 15-30%. Shrinking "
            "revenue while the stock trends up = only the valuation multiple is rising.",
    bands=[[0, "Shrinking", "bad", ""], [10, "Modest growth", "neutral", ""], [25, "Strong growth", "good", ""],
           [None, "Hyper-growth", "good", "Check it's sustainable - one-off contracts can inflate a single year."]])

# ------------------------------------------------------------------ Prediction markets, rates
num(r"^kalshi says", page="predictions", entry="Kalshi prediction market",
    means="Kalshi traders price a {x}% chance of the most likely outcome ({v}). Price $0.{x2} on a $1 contract.",
    compare="Above 80% = market sees it as very likely (a different outcome would be a big surprise). 50-70% = "
            "genuinely uncertain - expect a big reaction either way.",
    bands=[[60, "Uncertain", "warn", "Close call - the decision itself will move markets."],
           [85, "Likely", "neutral", "Mostly priced in, but a surprise is still possible."],
           [None, "Near-certain", "good", "Fully priced in; markets will move on the guidance, not the decision."]])
num(r"^futures say", page="predictions", entry="Fed funds futures",
    means="Fed funds futures imply a {x}% chance of the most likely outcome ({v}) at that meeting.",
    compare="Compare with the Kalshi number next to it - two independent markets on the same question.",
    bands=[[60, "Uncertain", "warn", ""], [85, "Likely", "neutral", ""], [None, "Near-certain", "good", ""]])
num(r"^gap \(cut odds\)", page="predictions", entry="Gap between markets", abs_=True,
    means="Kalshi's cut probability minus the futures-implied cut probability: {v}.",
    compare="Within ±5 points = the two markets agree. 10+ points = a real disagreement worth investigating.",
    bands=[[5, "Agree", "good", ""], [10, "Small gap", "neutral", ""],
           [None, "Big disagreement", "warn", "One of the two is probably mispriced, or one moved on news first."]])
num(r"^(above|below|over) ", page="predictions", entry="Kalshi prediction market", num_re=r"(\d+)%\s*$",
    means="Traders price a {x}% chance that '{label}' happens.",
    compare="Across a ladder, the strike where odds cross 50% is the market's central forecast (the 'Market median').",
    bands=[[20, "Unlikely", "neutral", ""], [50, "Less likely than not", "neutral", ""],
           [80, "More likely than not", "neutral", ""], [None, "Very likely", "neutral", ""]])
num(r"^(cut|hold|hike)", page="predictions", entry="FOMC", num_re=r"(\d+)%\s*$",
    means="Traders price a {x}% chance the Fed's decision is '{label}'.",
    compare="Probabilities across all outcomes add to ~100%.", bands=[[None, "", "neutral", ""]])
num(r"^(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec) \d+, \d{4}", page="rates", entry="Fed funds futures",
    src="sub", num_re=r"implied (\d+\.\d+)%",
    means="After this meeting, futures imply a fed funds rate of {x}%. {sub}.",
    compare="Each 25bp cut lowers the implied rate by 0.25. The 'odds' are the share of a 25bp move that's priced.",
    bands=[[None, "", "neutral", ""]])

# ------------------------------------------------------------------ Nowcasts & stress
num(r"atlanta fed gdpnow|st\. louis fed news", page="nowcasts", entry="GDPNow",
    means="The model estimates real GDP is growing at a {v} annualized rate this quarter.",
    compare="US trend growth is about 1.8-2%. Below 1% = stall speed; negative = contraction.",
    bands=[[0, "Contraction", "bad", ""], [1, "Stall speed", "warn", ""], [2.5, "Around trend", "neutral", ""],
           [None, "Above trend", "good", "Strong growth - can keep the Fed cautious about cutting."]])
num(r"^cleveland fed · (?!yoy)", page="nowcasts", entry="Cleveland Fed nowcast",
    means="Core CPI is tracking +{x}% this month (month-over-month). Annualized that's about {ann}%.",
    compare="0.17% m/m ≈ the Fed's 2% target. 0.2% ≈ 2.4%, 0.3% ≈ 3.6% annualized.",
    bands=[[0.18, "On target", "good", ""], [0.25, "Slightly hot", "warn", ""],
           [None, "Hot", "bad", "Too fast for the Fed - hawkish for rates and the dollar."]])
num(r"^cleveland fed · yoy", page="nowcasts", entry="Cleveland Fed nowcast",
    means="Headline CPI is tracking {v} higher than a year ago.", compare="The Fed's target is 2% (on PCE, which runs "
                                                                         "~0.3-0.5pp below CPI).",
    bands=[[2.5, "Near target", "good", ""], [3.5, "Above target", "warn", ""], [None, "Well above target", "bad", ""]])
num(r"chicago fed nfci", page="nowcasts", entry="NFCI",
    means="Financial conditions are {ax} standard deviations {looser} than their long-run average.",
    compare="0 = average. Negative = easy credit and calm markets; positive = tight conditions (stress).",
    bands=[[-0.3, "Loose", "good", "Supportive for growth and risk assets."], [0, "Slightly loose", "neutral", ""],
           [0.5, "Tight", "warn", ""], [None, "Very tight", "bad", "Historically seen in crises."]])
num(r"financial stress", page="nowcasts", entry="Financial stress index",
    means="Market stress is {v} (0 = normal).", compare="Below 0 = calmer than normal. 2008 peaked near 5; March 2020 near 5.",
    bands=[[0, "Calm", "good", ""], [1, "Elevated", "warn", ""], [None, "High stress", "bad", ""]])
num(r"^roll slope", entry="VIX futures curve",
    means="The 2nd-month VIX future is {v} {abovebelow} the front month.",
    compare="+5-10% is normal contango in calm markets. Near 0 = tension. Negative (backwardation) = active stress.",
    bands=[[0, "Backwardation", "bad", "Fear is immediate - typical of selloffs."], [3, "Flat", "warn", ""],
           [None, "Contango", "good", "Normal, calm structure."]])
num(r"^front vs spot", entry="VIX futures curve",
    means="The front VIX future is {v} versus spot VIX.",
    compare="Futures usually sit above spot (positive) in calm markets. Futures below spot = the market expects the "
            "current fear to fade.", bands=[[0, "Futures below spot", "warn", "Spot fear is elevated."],
                                           [None, "Futures above spot", "good", "Normal."]])
num(r"^front month|^2nd month", entry="VIX", means="That VIX futures contract settled at {v}.",
    compare="VIX ~12-15 calm, 20+ nervous, 30+ stressed.",
    bands=[[15, "Calm", "good", ""], [20, "Normal", "neutral", ""], [30, "Nervous", "warn", ""], [None, "Stressed", "bad", ""]])

# ------------------------------------------------------------------ Events, FX, bonds
num(r"surprises$", page="events", entry="Macro surprise score", n_re=r"(\d+) releases", n_sub=True, min_n=3,
    small="Based on only {n} release(s) - one data point can swing this score. Wait for 3+ before reading much into it.",
    means="The average surprise across this region's recent releases: {v} on a scale of -1 (everything far worse "
          "than forecast) to +1 (everything far better). {sub}.",
    compare="Within ±0.15 = data broadly as expected. Persistent readings above +0.3 tend to push that currency and "
            "its bond yields up.",
    bands=[[-0.3, "Weak data", "bad", ""], [-0.15, "Slightly weak", "warn", ""], [0.15, "As expected", "neutral", ""],
           [0.3, "Slightly strong", "good", ""], [None, "Strong data", "good", ""]])
num(r"^(strongest|weakest)", page="fx", entry="Currency strength score", src="sub", num_re=r"score (\d+)",
    means="{label}: {v} scores {x}/100 on combined 1-hour, 4-hour, 1-day and 5-day moves vs the other 7 majors.",
    compare="50 = neutral. Above 65 or below 35 = a clear trend this week.",
    bands=[[35, "Clearly weak", "bad", ""], [45, "Soft", "neutral", ""], [55, "Neutral", "neutral", ""],
           [65, "Firm", "neutral", ""], [None, "Clearly strong", "good", ""]])
num(r"^widest gap", page="fx", entry="Gap between markets", src="sub", num_re=r"(\d+) points",
    means="{x} points separate the strongest and weakest currency.",
    compare="Above ~30 points = a clean divergence, the best conditions for trading the strongest vs the weakest.",
    bands=[[15, "Little divergence", "neutral", ""], [30, "Some divergence", "neutral", ""],
           [None, "Clear divergence", "good", ""]])
num(r"^10y − 2y|^2s10s", entry="2s10s curve slope",
    means="The 10-year yield is {ax}bp {abovebelow} the 2-year yield.",
    compare="Long-run average is about +90bp. Below 0 = inverted (historical recession warning); +50 to +150 = normal.",
    bands=[[0, "Inverted", "bad", "Short rates above long rates - the market expects cuts / slower growth."],
           [50, "Flat", "warn", ""], [150, "Normal", "good", ""], [None, "Steep", "neutral",
                                                                 "Often seen early in recoveries or with high term premium."]])
num(r"^10y real yield", entry="Real yield",
    means="After expected inflation, a 10-year Treasury pays {v} a year.",
    compare="2010s average was around 0.5%. Above 2% = restrictive for the economy and a headwind for gold and "
            "growth stocks.", bands=[[0, "Negative", "good", "Very easy money."], [1, "Low", "neutral", ""],
                                    [2, "Moderate", "neutral", ""], [None, "Restrictive", "warn", ""]])
num(r"^us (2y|10y|30y|3m|5y)$", page="bonds", entry="10-year Treasury yield", src="sub", num_re=r"([+-]?\d+(?:\.\d+)?)bp 1d",
    means="{label} is at {val}. It moved {x}bp today. {sub}.",
    compare="A typical day is 3-6bp. 10bp+ in a day is a big move.", abs_=True,
    bands=[[3, "Quiet day", "neutral", ""], [7, "Normal day", "neutral", ""], [12, "Big move", "warn", ""],
           [None, "Very big move", "bad", "Likely a data surprise or Fed news."]])

# ------------------------------------------------------------------ Desk
num(r"^implied move", page="desk", entry="Implied move",
    means="Options price a move of {v} (up or down) by expiry - roughly a 1-standard-deviation range: about 2/3 of "
          "the time the stock should end inside it.",
    compare="Compare with how much the stock actually moved on past events (earnings).", abs_=True,
    bands=[[None, "", "neutral", ""]])
num(r"^iv / rv", page="desk", entry="IV / RV ratio",
    means="Options imply {x} times the volatility the stock has actually shown recently.",
    compare="1.0 = options fairly priced vs recent moves. Above 1.25 = rich (sellers favored); below 0.85 = cheap.",
    bands=[[0.85, "Cheap", "good", "Buying options is relatively cheap."], [1.25, "Fair", "neutral", ""],
           [None, "Rich", "warn", "Options are expensive - often before events."]])
num(r"^implied vol", page="desk", entry="Implied volatility",
    means="Options price an annualized volatility of {v} - about {daily}% per day (÷ 16).",
    compare="Large-cap stocks typically 20-35%; biotech often 50%+; the S&P 500 about 15-20%.",
    bands=[[None, "", "neutral", ""]])
num(r"^realized vol", page="desk", entry="Realized volatility",
    means="The stock has actually moved with {v} annualized volatility - about {daily}% per day.",
    compare="Compare with implied vol: the ratio tells you if options are rich or cheap.", bands=[[None, "", "neutral", ""]])
num(r"spy/tlt corr", page="desk", entry="Correlation regime",
    means="Stocks and long bonds have had a {x} correlation (-1 to +1).",
    compare="Negative = bonds hedge stocks (the classic 60/40 works). Positive = both fall together - an inflation "
            "regime where bonds don't protect you.",
    bands=[[-0.2, "Bonds hedge stocks", "good", ""], [0.2, "No clear link", "neutral", ""],
           [None, "Bonds DON'T hedge", "warn", ""]])
num(r"% of adv", page="desk", entry="Market impact",
    means="The order is {v} of the stock's average daily volume.",
    compare="Under 1% = easy. 5-10% = needs to be worked over the day. 20%+ = multi-day, significant impact.",
    bands=[[1, "Small", "good", ""], [5, "Moderate", "neutral", ""], [20, "Large", "warn", ""], [None, "Very large", "bad", ""]])
num(r"^expected cost", page="desk", entry="Market impact",
    means="Estimated total execution cost: {x}bp = {pct}% of the order's value ({sub}).",
    compare="Liquid large caps: a few bp. Small caps / big orders: 25bp+.",
    bands=[[10, "Cheap", "good", ""], [30, "Moderate", "neutral", ""], [None, "Expensive", "warn", ""]])

# ------------------------------------------------------------------ Signals cards & factor bars
num(r"^(trend|momentum|seasonality|positioning|carry|currency strength|macro surprises)", entry="Factor bars",
    means="This factor reads {v} on a -1 (strongly bearish) to +1 (strongly bullish) scale for {row}.",
    compare="Within ±0.2 = little to say. Beyond ±0.5 = a strong signal from this factor.", abs_=True,
    bands=[[0.2, "Weak signal", "neutral", ""], [0.5, "Moderate signal", "neutral", ""], [None, "Strong signal", "good", ""]])
num(r"^confidence|^(long|short)$", entry="Confidence score",
    means="Engine confidence {v} on a 50-100 scale (50 = factors cancel out, 100 = all factors agree at full strength).",
    compare="Ideas are only logged at 60+. Above 75 = strong agreement. It is NOT a win probability.",
    bands=[[60, "Low", "neutral", ""], [75, "Moderate", "neutral", ""], [None, "High", "good", ""]])

# ------------------------------------------------------------------ COT cells
num(r"column$", page="cot", entry="% long", num_re=r"(\d+(?:\.\d+)?)% long",
    means="{x}% of this group's positions are long ({rest}% short). That share changed by {sub} points since last "
          "week's report.",
    compare="50% = balanced. Above 70% or below 30% = strongly one-sided. Check the 3-year percentile at the bottom "
            "of the page to see if it's extreme for THIS market.",
    bands=[[30, "Heavily short", "bad", ""], [45, "Leaning short", "neutral", ""], [55, "Balanced", "neutral", ""],
           [70, "Leaning long", "neutral", ""], [None, "Heavily long", "good", ""]])
num(r"th pct", page="cot", entry="3-year percentile", num_re=r"(\d+)th pct",
    means="This group's net position is higher than in {x}% of the weeks over the last 3 years.",
    compare="Above 90 = near the most long in 3 years (crowded); below 10 = near the most short.",
    bands=[[10, "Extreme short", "warn", "Crowded short - vulnerable to a squeeze higher."], [90, "Normal range", "neutral", ""],
           [None, "Extreme long", "warn", "Crowded long - vulnerable if price stalls."]])

num(r"cpi|pce|ppi|inflation", page="briefing", entry="CPI",
    means="{label}: prices are {v} higher than a year ago.",
    compare="The Fed targets 2% (on PCE; CPI usually runs ~0.3-0.5pp higher). Above ~3% = clearly too hot.",
    bands=[[2.2, "Near target", "good", ""], [3, "Above target", "warn", ""], [None, "Well above target", "bad", ""]])

# ------------------------------------------------------------------ Prep pages
num(r"^streak", entry="Streak", means="You've done routine work {x} days in a row.",
    compare="Habits form over weeks: 5+ days = building, 20+ = it's part of your day.",
    bands=[[1, "Not started", "neutral", "Check off one routine item today to start."], [5, "Building", "neutral", ""],
           [20, "Solid habit", "good", ""], [None, "Locked in", "good", ""]])
num(r"^call hit rate|^hit rate$", page="today", entry="Market call record", n_re=r"(\d+) graded calls", n_sub=True,
    min_n=20, small="Only {n} graded calls - under ~{min_n}, a hit rate is mostly luck. Keep logging calls.",
    means="{v} of your graded calls moved in the direction you called.",
    compare="50% = coin flip. Sustained 55%+ is good for short-horizon directional calls; 60%+ is excellent.",
    bands=[[45, "Below coin flip", "bad", "Check your reasons on the misses - is one market or horizon dragging?"],
           [52, "About random", "neutral", ""], [60, "Good", "good", ""], [None, "Excellent", "good", ""]])
num(r"^luck check", page="today", entry="Market call record", src="value", num_re=r"p = ([\d.]+)",
    means="If you were flipping coins, there'd be a {x2pct} chance of doing at least this well.",
    compare="Below 0.05 (5%) with 20+ calls = strong evidence of skill. Above 0.2 = can't tell skill from luck yet.",
    bands=[[0.05, "Likely skill", "good", ""], [0.2, "Promising", "neutral", ""], [None, "Can't tell yet", "neutral", ""]])
num(r"^interview readiness", entry="Interview readiness", means="Your preparation score is {x}/100.",
    compare="Under 40 = early days; 40-70 = building; 70+ = interview-ready habits. Look at the lowest area on "
            "Game Plan.", bands=[[40, "Early", "warn", ""], [70, "Building", "neutral", ""], [None, "Ready", "good", ""]])
num(r"^days to departure", entry="Game plan week", means="{x} days until you leave for baseball on March 1.",
    compare="The plan is 13 weeks; each week has a theme and a deliverable.",
    bands=[[21, "Final stretch", "warn", "Prioritize interviews and locking in next fall's role."],
           [None, "Time to build", "neutral", ""]])
num(r"^routine today", entry="Streak", src="value", num_re=r"(\d+)/",
    means="You've done {x} of the 7 routine items today.", compare="All 7 takes about 60-75 minutes; 4+ is a solid day.",
    bands=[[1, "Not started", "neutral", ""], [4, "Partial", "neutral", ""], [None, "Strong day", "good", ""]])

# ------------------------------------------------------------------ Briefing quote rows: typical daily moves
QUOTES = [  # label regex, typical daily move, unit, what an up move means
    (r"^ust (2y|10y|30y)", 5, "bp", "yields up = bond prices down"),
    (r"breakeven", 3, "bp", "higher = more inflation expected"),
    (r"dollar index", 0.4, "%", "dollar stronger"),
    (r"usd/jpy", 0.6, "%", "yen weaker"),
    (r"eur/usd|gbp/usd", 0.4, "%", "euro/pound stronger vs the dollar"),
    (r"usd/cnh", 0.2, "%", "yuan weaker"),
    (r"s&p|nasdaq|russell", 1.0, "%", "stocks up"),
    (r"^gold", 1.0, "%", ""), (r"^silver", 2.0, "%", ""), (r"^copper", 1.3, "%", "usually read as better growth"),
    (r"crude", 2.0, "%", "can feed into inflation"), (r"nat gas", 3.5, "%", ""),
    (r"nikkei|hang seng|shanghai|kospi|stoxx|dax|ftse|cac", 1.0, "%", ""),
    (r"hy spread|ig spread", 4, "bp", "wider spreads = more credit stress"),
    (r"^hyg|^lqd", 0.3, "%", "price up = spreads/yields down"),
    (r"^vix", 6, "%", "more fear"), (r"__movers__", 2.0, "%", "the stock rose"), (r"move", 4, "%", "more rates volatility"), (r"bitcoin", 3.0, "%", ""),
]


# ------------------------------------------------------------------ Fixed income (Bonds & Credit, Briefing, Nowcasts)
num(r"^(hy|ig|ccc) oas", entry="Option-adjusted spread (OAS)", src="sub", num_re=r"1Y z ([+-]?\d+\.?\d*)",
    means="Today's spread is {x} standard deviations from its 1-year average ({sub}).",
    compare="0 = an average day for the last year. Beyond ±1.5 is unusual; check the 3Y percentile in the same line "
            "for the longer view.",
    bands=[[-1.5, "Very tight", "warn", "Credit is priced for perfection - investors are paid little for default risk. "
                                       "Not a sell signal alone, but there's little cushion if growth wobbles."],
           [-0.5, "Tight", "neutral", "Spreads on the tight side - consistent with a risk-on market."],
           [0.5, "Normal", "neutral", "Spreads about where they've been all year."],
           [1.5, "Wide", "warn", "Credit investors are demanding more - check whether equities have noticed yet."],
           [None, "Stressed", "bad", "Unusually wide: credit is flashing risk-off. Historically equities follow credit."]])
num(r"^2s10s", entry="2s10s slope",
    means="The 10-year Treasury yields {x}bp more than the 2-year (a negative number means less: the curve is inverted).",
    compare="Long-run average is about +90bp. Below 0 = inverted (recession signal historically); 0 to +50 = flat; "
            "above +100 = steep (typical early in an easing cycle).",
    bands=[[0, "Inverted", "warn", "Market expects the Fed to cut later as growth slows."],
           [50, "Flat", "neutral", "Little extra pay for lending long - late-cycle shape."],
           [150, "Normal / steep", "good", "Upward-sloping curve: the healthy shape."],
           [None, "Very steep", "warn", "Often seen when the Fed is cutting hard or term premium spikes."]])
num(r"^2s5s10s", entry="2s5s10s butterfly",
    means="2×5Y − 2Y − 10Y = {x}bp. Negative = the 5Y belly yields less than the average of the wings (rich); "
          "positive = belly cheap.",
    compare="Compare with its own history on the chart - the level matters less than the change, which tells you how "
            "the market is repricing the Fed path.",
    bands=[[-30, "Belly rich", "neutral", "The belly has rallied relative to the wings - typical when cuts get priced in."],
           [30, "Neutral", "neutral", "No strong belly view priced."],
           [None, "Belly cheap", "neutral", "The 5Y has sold off relative to the wings - often when cuts get priced OUT."]])
num(r"^sofr-iorb", entry="SOFR − IORB spread",
    means="Overnight repo (SOFR) is {v} vs the rate the Fed pays on reserves.",
    compare="Normally slightly negative (repo a few bp under IORB). At or above +5bp = funding pressure.",
    bands=[[0, "Calm", "good", "Cash is plentiful - repo trades below the Fed's reserve rate."],
           [5, "Firm", "warn", "Repo is near the Fed's reserve rate - watch quarter-end and Treasury settlement days."],
           [None, "Stress", "bad", "Repo is ABOVE what the Fed pays on reserves: cash is scarce. This is how 2019 started."]])
num(r"^sofr-effr", entry="SOFR − EFFR spread",
    means="Secured overnight funding costs {v} relative to unsecured fed funds.",
    compare="A few bp either side of 0 is normal; compare with the 3-month median shown under it.",
    bands=[[-3, "Repo cheap", "neutral", "Collateral is scarce or cash abundant - repo trades below fed funds."],
           [5, "Normal", "good", "Typical spread."],
           [None, "Elevated", "warn", "Repo is getting expensive - heavy Treasury issuance or quarter-end."]])


# ------------------------------------------------------------------ Rigor metrics
num(r"^brier score", page="performance", entry="Brier score", n_re=TRADES, min_n=30,
    means="Average squared error of the stated confidence: {v}. Lower is better.",
    compare="0.25 = always saying 50/50. Below 0.20 is genuinely good for market calls; above 0.25 the confidence "
            "numbers are doing harm.",
    bands=[[0.20, "Skilled & calibrated", "good", "Confidence carries real information."],
           [0.25, "Slightly better than 50/50", "neutral", "Some information, but not much."],
           [None, "Worse than 50/50", "bad", "Overconfident: the calls would score better if they all said 50%."]])
num(r"^expectancy", page="performance", entry="Expectancy", n_re=TRADES, min_n=30,
    means="On average each trade made {v} (R = the amount risked).",
    compare="0 = break-even. +0.1R to +0.3R per trade is a solid systematic edge; anything above +0.5R on a small "
            "sample is probably luck.",
    bands=[[0, "Losing", "bad", "Negative expectancy - the payoffs don't cover the losers."],
           [0.1, "Marginal", "neutral", "Barely positive - within noise until the sample grows."],
           [0.5, "Good edge", "good", "A real edge if it holds on 30+ effective trades."],
           [None, "Exceptional / check it", "good", "Unusually high - check the sample size."]])
num(r"^effective sample", page="performance", entry="Effective sample size (N_eff)",
    means="Your calls carry the information of about {v} independent calls.",
    compare="Compare with the raw count in the line below: the bigger the gap, the more your calls overlap and "
            "share the same driver.",
    bands=[[10, "Tiny", "bad", "Far too few independent calls to conclude anything."],
           [30, "Small", "warn", "Early read only."],
           [None, "Usable", "good", "Enough independent evidence to start judging skill."]])
num(r"^luck check \(p\)", page="performance", entry="Effective sample size (N_eff)",
    means="If the calls were coin flips, there'd be a {v} chance of a hit rate this good - computed on the effective "
          "sample, not the raw count.",
    compare="Below 0.05 = unlikely to be luck. Always quote this adjusted p, not the naive one shown under it.",
    bands=[[0.05, "Likely skill", "good", "Unlikely to be luck even after accounting for overlapping calls."],
           [0.2, "Suggestive", "neutral", "Promising but not conclusive."],
           [None, "Indistinguishable from luck", "warn", "Can't tell this apart from coin flips yet."]])
num(r"^turbulence", page="desk", entry="Turbulence (Mahalanobis distance)",
    means="Today's cross-asset moves sit {x} squared standard-deviation units from normal (Mahalanobis d²).",
    compare="With 4 inputs, 9.5 is the 95% line: above it, today's combination of moves is unusual. Median is ~3.4.",
    bands=[[3.4, "Calm", "good", "Markets moving in their usual pattern."],
           [9.5, "Normal-to-busy", "neutral", "Some unusual moves, nothing extreme."],
           [None, "Turbulent", "bad", "Unusual combination of moves - correlations may be breaking down."]])


# ------------------------------------------------------------------ v7 plumbing metrics
num(r"^tgcr-bgcr", entry="TGCR / BGCR (tri-party & broad GC repo)",
    means="Tri-party repo trades {v} relative to broad GC repo.",
    compare="Normally 0 to −1bp. Below −3bp = the dealer-cleared GCF segment is under strain.",
    bands=[[-3, "Strained", "bad", "Dealer balance sheets are stretched - check whether it's a quarter-end window."],
           [None, "Normal", "good", "No sign of dealer balance-sheet strain."]])
num(r"^treasury cash \(tga\)", entry="Treasury General Account (TGA)", src="sub", num_re=r"([+-][\d,]+)bn 1m",
    means="Over the last month the Treasury's cash balance changed by {x}bn ({sub}).",
    compare="Within ±$50bn is neutral. A rise drains bank reserves; a fall adds them back.",
    bands=[[-50, "Injecting liquidity", "good", "Treasury is spending down cash - reserves flow back to banks."],
           [50, "Roughly neutral", "neutral", "No big liquidity effect from Treasury cash this month."],
           [None, "Draining liquidity", "warn", "Treasury is soaking up cash - watch repo and funding spreads."]])
num(r"^soma holdings", entry="SOMA holdings / QT", src="sub", num_re=r"([+-][\d,]+)bn 4w",
    means="The Fed's securities portfolio changed by {x}bn over the last four weeks.",
    compare="Negative = runoff (QT, draining reserves); positive = purchases (adding reserves).",
    bands=[[-10, "Runoff (QT)", "warn", "The Fed is shrinking its holdings."],
           [10, "Roughly flat", "neutral", "Maturities are being reinvested."],
           [None, "Growing", "good", "The Fed is buying - reserves rising."]])
num(r"^(2|5|10|30)-year ·", page="bonds", entry="Treasury auction demand", src="sub",
    num_re=r"bid-to-cover ([+-][\d.]+) vs",
    means="Bid-to-cover was {x} versus the average of this maturity's recent auctions.",
    compare="Within ±0.10 is in line; above = strong demand, below = weak.",
    bands=[[-0.10, "Weak", "bad", "Below-average demand - supply is weighing on this part of the curve."],
           [0.10, "In line", "neutral", "Normal demand."],
           [None, "Strong", "good", "Above-average demand - eases supply worries."]])
num(r"^net liquidity", entry="Net liquidity", src="sub", num_re=r"([+-][\d,]+)bn 1m",
    means="Net liquidity (Fed assets − TGA − RRP) changed {x}bn over the last month.",
    compare="Changes matter more than the level. ±$100bn in a month is a meaningful swing.",
    bands=[[-100, "Draining", "warn", "Liquidity is being pulled - historically a headwind for risk assets."],
           [100, "Stable", "neutral", "No big liquidity impulse."],
           [None, "Adding", "good", "Liquidity is rising - historically a tailwind for risk assets."]])
