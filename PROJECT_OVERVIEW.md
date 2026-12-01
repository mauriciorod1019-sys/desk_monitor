# Macro Terminal: Project Overview

> **Update (v6):** consolidated to a 12-page Desk View plus a Study Mode; added credit (HY/IG OAS z-scores), curve
> structure (2s10s, 5s30s, 2s5s10s fly), a real-yield vs breakeven decomposition, SOFR funding spreads, Brier/expectancy
> and an N_eff-adjusted significance test, a 3-state Mahalanobis regime model, structured trade pitches, chain-reaction
> drills, SQLite storage and a last-known-good cache. See README "v6".

> **Context for the reviewer:** I'm Mauricio, a recent MS (Data Analytics & Finance) graduate in Boston, recruiting for **sales & trading** roles. I built this tool for two reasons. It's a portfolio project I can demo in interviews, and it's a daily training system to get me desk-ready before **March 1** (when I leave for my baseball season). Please read the whole description, then tell me **what you would improve, add, cut or fix**. The specific questions are at the bottom.

---

## 1. What it is, in one paragraph

**Macro Terminal** is a local, Bloomberg-style market dashboard written in Python and Streamlit. It pulls free public data from about 25 sources: market prices, central banks, government statistics, futures positioning, prediction markets, news and SEC filings. It turns that data into a cross-asset morning briefing, macro and rates analysis, positioning and FX dashboards, and a signal engine that makes directional calls and scores itself honestly. Above that sits a **learning layer** that explains everything in plain English (hold Option and click any number to learn what it means). It also has a **career-prep layer**: a 13-week plan, daily routine, interview drills, a scored "make a market call" journal, and a personalized YouTube/podcast feed that learns from my feedback. Market pages update live, and numbers flash green or red as they tick.

## 2. Tech stack

- **Python 3**, **Streamlit** (multipage app with `st.navigation`, cached loaders, `st.fragment` for live refresh)
- **pandas / numpy / scipy** for analytics; **Plotly** for charts
- **yfinance** for prices (daily, plus 1-minute bars for live mode)
- **requests + lxml** and custom parsers for every other source (CSV, JSON, RSS, HTML tables)
- Optional: **Anthropic API** for AI-written macro narratives; **YouTube Data API** key for wider video search
- Persistence: local JSON (`data/progress.json`) for journal, progress, feedback and networking tracker
- About **10,600 lines** of Python across about 50 modules. There are **37 automated tests**: parser unit tests plus a headless render test of every page through Streamlit's AppTest. A `check_sources.py` script live-pings every data source and reports PASS/FAIL with the reason.
- **Demo mode**: a fully synthetic dataset, so the whole app runs offline and the tests are deterministic.

### Code layout
```
app.py              navigation, sidebar (demo / explain / live toggles), live-refresh loop
config.py           tickers, thresholds, refresh intervals, optional API keys
data_loader.py      every network fetch (cached, with timeouts, retries and fallbacks); returns data + warnings
sources.py          pure parsers for each source format (unit-tested)
pipeline.py         assembles page-level datasets
analytics/          rates, fx, macro, volatility, correlations, seasonality, COT, ROC, signals, execution,
                    surprise index, prediction-market comparison, coaching stats, recommender, journal
views/              one file per page (22 pages)
ui.py, inspector*.py  shared UI, ticker tape, click-to-explain system and number interpreter
curriculum.py, progress.py, content_sources.py  prep plan, progress store, learning-feed arenas
tests/              test_sources.py (parsers/analytics), test_desk.py (renders every page)
```

## 3. Pages (22, in 6 groups)

### Daily
- **Morning Briefing**: 5 headlines, biggest movers, then a desk-by-desk read (inflation, 2Y, 10Y, DXY, yen, S&P, Nasdaq, gold, silver, copper, WTI, Brent) with an optional AI-written narrative.
- **Events**: market-moving headline feed, economic calendar, central-bank meeting dates.
- **World Map**: currency strength by region, with a drill-down per region (local news via GDELT, falling back to Google News and then Bing News).

### Macro
- **Macro Pilot**: what is driving markets now, plus scenarios to watch.
- **Interest Rates**: central-bank policy-rate table and what fed funds futures imply for upcoming FOMC meetings.
- **Indicators**: FRED macro series by region, plus an **economic surprise index** (actual vs. expectation, z-scored).
- **Nowcasts & Stress**: Atlanta Fed GDPNow, St. Louis Fed news index, Cleveland Fed inflation nowcast, financial-stress indices (NFCI, STLFSI), and the **VIX futures term structure** (contango vs. backwardation) from Cboe.
- **Prediction Markets**: Kalshi contract probabilities (Fed decisions, CPI, recession) compared with what fed funds futures price.
- **Seasonality**: heatmaps of the average move by calendar month.

### Markets
- **Bonds**: the US curve built daily from Treasury.gov, curve history, real yields vs. gold, global 10Y yields (ECB, Bank of Canada, Japan MOF and DBnomics).
- **Currency Strength**: 8 majors scored against each other.
- **COT Positioning**: CFTC Commitments of Traders in all three formats (Legacy, Traders in Financial Futures for asset managers vs. leveraged funds, and Disaggregated), with percentile extremes.
- **Trend Reset (ROC)**: rate-of-change scanner across the ticker universe.

### Desk Tools
- **Vol · Regime · Execution**: implied move into events, cross-asset regime classification, a block-execution simulator (slippage and market impact), and a desk summary.

### Signals
- **Opportunities**: the engine's current directional calls with rationale, open trades, and my own calls.
- **Performance**: a scored journal of every call, wins and losses, with directional accuracy, a **binomial "is this skill or luck?" test**, and calibration.

### Prep & Learn
- **Today**: daily driver. Routine checklist, a "morning numbers" recall quiz, making a scored market call, predicting data releases, week in review, and a readiness score.
- **Game Plan**: a 13-week plan (Nov 30 to Feb 28) mapped to real data releases (e.g. the CPI week), a resource library, a networking tracker, and a builder for my project story.
- **Interview Prep**: a 28-question bank with model frameworks, spaced repetition ordering, a live market cheat sheet, trader mental-math drills, a pitch builder and a timed mock interview.
- **Learn & Glossary**: glossary, a daily research routine, "where every number comes from," every page explainer in one place, and **For You**. For You is a personalized feed of podcasts and YouTube across 9 arenas (macro, markets, S&T careers, interviewing, investing, business, self-improvement and others). After I open an item it asks whether I finished it and whether I enjoyed it, then updates its recommendations. The recommender uses Thompson sampling per arena, Bayesian source scores, keyword weights, length fit, a freshness decay, a boost from my plan's current theme, diversity caps and one "explore" slot.

## 4. Cross-cutting features

- **Click-to-explain inspector**: hold Option and click any element. A panel explains what the element is, why it matters on this page, and what to watch. For **numbers**, it interprets the value in context. For example, "Directional accuracy 44%" becomes: 44% of what, compared with what baseline (a coin flip is 50%), and whether that is good or bad given the sample size.
- **Plain-English explainers** on every page and chart.
- **Live mode**: market pages auto-refresh every 15 to 120 seconds, overlaying 1-minute quotes on daily data. Numbers **flash green or red** when they tick up or down, and a scrolling ticker tape runs across the top. Pages where I type are excluded from refresh so input isn't lost. A market-closed notice appears on weekends.
- **Resilience**: every loader returns data plus human-readable warnings instead of crashing. Timeouts, retries on rate limits, and fallback chains (e.g. GDELT to Google News to Bing News). Caching TTLs are tuned per source.

## 5. Data sources (all free)
Yahoo Finance (yfinance), FRED, US Treasury yield CSVs, ECB data portal, Bank of Canada Valet, Japan Ministry of Finance JGB CSV, DBnomics, CFTC (Socrata API, 3 COT report types), Kalshi public API, Atlanta Fed GDPNow, Cleveland Fed nowcast, St. Louis Fed, Chicago Fed NFCI, Cboe VIX futures, SEC EDGAR companyfacts, yfinance earnings calendar, Stooq, GDELT, Google News RSS, Bing News RSS, Apple Podcasts (iTunes Search API), YouTube channel RSS and YouTube Data API (optional).

## 6. Known limitations (be honest about these in your review)

- **Not deployed yet** (Dockerfile + Streamlit Cloud config ready). Single-user, SQLite storage.
- **yfinance is unofficial**, and its intraday data is delayed. "Live" means near-real-time, not a trading feed.
- **Several sources are scraped** (Cboe page, Cleveland Fed HTML table), so they break if the page changes. Some sources rate-limit or time out (GDELT).
- **The signal engine is simple** (trend, momentum, carry and positioning rules). The sample size is still small, and I want its accuracy reporting to stay honest rather than flattering.
- **Surprise index coverage:** it compares releases with economist consensus from Yahoo Finance's economic calendar, so coverage is limited to what that calendar lists, and the scale is my own (not Citi's).
- **The AI narrative** needs a paid API key, and the app falls back to templated text without one.
- Streamlit limits UI polish and real-time performance.

## 7. What I want from you

1. **Interview value:** what would make this most impressive to an S&T hiring manager or trader at a bank in a 5-minute demo? What should I lead with, and what would they poke holes in?
2. **Missing desk content:** what do real S&T desks (rates, FX, credit, equities, commodities) look at every morning that this doesn't cover? Examples might be credit spreads, swap spreads, options skew, cross-currency basis or flows.
3. **Analytics rigor:** where are the methods naive, and what would a quant criticize (signal scoring, surprise index, regime model, recommender)?
4. **Learning system:** how could the prep layer (plan, quizzes, mock interviews, content feed) better prepare me to talk markets fluently in an interview within 13 weeks?
5. **Engineering:** best way to deploy it (Streamlit Cloud, Docker, other), store data (SQLite, Postgres, Google Sheets), and make it more robust and faster.
6. **What to cut:** anything that adds complexity without adding value.

Please prioritize your suggestions by **impact on landing an S&T role** vs. **effort**, and be specific.
