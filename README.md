# Macro Terminal

A Bloomberg-style macro and cross-asset terminal in Python and Streamlit, built on free data: Yahoo Finance, FRED and the CFTC. It covers live market monitoring, central-bank pricing, macro data, positioning and seasonality, plus a multi-factor signal engine whose calls are logged and scored automatically. Built to showcase quantitative and market-analysis skills for Sales & Trading, Equity Research and Asset Management interviews.

## Run it

```bash
cd ~/Documents/Projects/macro_terminal
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m streamlit run app.py              # live data
python check_sources.py                     # checks every live data source and prints a pass/fail report
python kalshi_history.py                    # saves Kalshi odds history to data/kalshi.db; rerun any time to add new days
python release_history.py                   # saves US data as first published to data/releases.db (free FRED key)
python -m pytest tests/                     # offline test suite (pip install -r requirements-dev.txt)
```

Always launch with `python -m streamlit` so the project's own Streamlit runs, not Anaconda's.

## Pages

**Desk View (13 pages)**

| Section | Page | What it does | Source |
|---|---|---|---|
| Daily | **Morning Briefing** | Tab 1, in reading order: risk tone and market snapshot, what's on deck, 5 headline slots with why each matters and what to watch, 5 movers with intraday charts, likely reasons and sources, rates and credit, desk-by-desk cards, top trade idea and read-aloud script. Tab 2 (**Catalysts**): headline feed tagged by asset, economic calendar scored against consensus, earnings, central-bank dates | Yahoo, FRED |
| Macro | **Macro Pilot** | Catalysts and scenario cards by asset (rule-based, or Claude-written with an API key) | Yahoo, FRED |
| Macro | **Rates & Fed Pricing** | Central banks + fed funds futures path, and Kalshi prediction-market odds side by side | FRED, Yahoo, Kalshi |
| Macro | **Indicators** | Regional macro prints, market-impact-weighted economic surprise index | FRED, Yahoo calendar |
| Macro | **Nowcasts & Stress** | GDPNow, Cleveland Fed inflation nowcast, NFCI/STLFSI, **funding & repo** (SOFR−EFFR, SOFR−IORB with quarter-end flags), VIX futures curve | FRED, Cleveland Fed, Cboe |
| Markets | **Bonds & Credit** | US curve, **2s10s / 5s30s / 2s5s10s fly** with bull/bear labels, **10Y change split into real yield vs breakeven**, 5Y5Y forward inflation, **HY/IG OAS with 1Y/3Y z-scores and percentiles + live HYG/LQD**, real yields vs gold, global and official curves | FRED, Treasury, ECB, BoC, MOF |
| Markets | **Currency Strength** | 8-major strength matrix, plus the world map with regional drill-downs and news | Yahoo, GDELT/Google/Bing News |
| Markets | **COT Positioning** | Legacy, Traders in Financial Futures and Disaggregated reports with 3-year extremes | CFTC |
| Markets | **Technicals & Seasonality** | Trend Reset (ROC) scanner with backtest, and monthly seasonality heatmaps | Yahoo, SEC |
| Desk Tools | **Vol · Regime · Execution** | Implied vs realized moves, **3-state Mahalanobis regime** (Risk-On / Transitional / Risk-Off), correlation regimes, block execution with **square-root impact + intraday U-shape adjustment** | Yahoo, FRED |
| Trade Ideas | **Trade Ideas** | Engine setups pitched as institutional ideas: catalyst, variant view, expression, entry / target / invalidation, R/R, key cross-asset risk | all |
| Trade Ideas | **Performance** | Scored journal + **Brier score & calibration chart, expectancy vs break-even, effective sample size (N_eff) and an N_eff-adjusted luck check** | journal |
| Trade Ideas | **Idea Lab** | Write a market idea, lock it, test it on past US data releases; every idea stays in the log | Kalshi odds, first-published FRED data, Yahoo |

## Methodology

**Signal engine** (`analytics/signals.py`). Each asset gets up to six factor readings in [−1, +1]:

- **Trend:** price vs the 50-day average, and the 50-day vs the 200-day average.
- **Momentum:** the 20-day return in units of the asset's own volatility (a t-stat), passed through tanh.
- **Seasonality:** the current month's 10-year hit rate and average return.
- **Positioning:** the 4-week change in CFTC speculator net longs as a share of open interest. Faded at 3-year extremes, i.e. it leans against the crowd when positioning is at its most stretched.
- **Carry (FX only):** the policy-rate differential.
- **Currency strength (FX only):** base minus quote strength score.

The weighted average gives a composite score. |composite| maps to a 50–100 confidence, and calls at 60 or above are logged. Stops are set at 1.5 ATR and targets at 3 ATR, so every trade risks 1R to make 2R.

**Scoring** (`analytics/journal.py`, SQLite in `data/`). Each trade is walked forward on daily highs and lows:

- Target hit = **win** (+2R).
- Stop hit = **loss** (−1R). If both levels trade on the same day, the stop is assumed to hit first (conservative).
- Still open after 10 sessions = **expired**, closed at that session's close.

**Directional accuracy** counts any trade that ended with positive R. On first run, a **price-only backtest** (trend, momentum and seasonality, no look-ahead) seeds the track record. It's kept separate from live engine calls and from your own calls.

**Trend Reset / ROC** (`analytics/roc.py`). ROC = close ÷ close 50 sessions ago − 1. A setup fires on the first day all of these hold:

- price is above its 200-day average, and that average is higher than 21 sessions ago;
- the 50-day ROC peaked at or above the threshold within the prior 60 sessions;
- the 50-day ROC is now inside the ± reset band.

Historical tests use non-overlapping 63-session holds and report the average and hit rate against buying on any day. They're subject to survivorship bias, and costs aren't included.

**Fed odds** (`analytics/rates.py`). A 30-day fed funds future settles at 100 minus the month's average effective rate. For a meeting on day *d* of an *N*-day month:

r_post = (avg − r_pre · d/N) / (1 − d/N)

Meetings are chained, with each meeting's r_post becoming the next meeting's r_pre. The probability of a move is the implied change ÷ 25bp. This is the CME FedWatch method.

**Currency strength** (`analytics/fx.py`). A currency's move against each of its 7 pairs counts positive when it's the base and negative when it's the quote. These are averaged at each horizon, z-scored across the 8 currencies, weighted (1H 10%, 4H 20%, 1D 35%, 5D 35%), and mapped to a 0–100 score.

**Nowcasts** (`analytics/briefing.py`). FRED spreads and breakevens are end-of-day only, so the briefing estimates them live from ETF moves since the last official print:

estimate = official + sign · (r_A − r_B) / duration

- HY spreads: HYG vs IEI, duration 3.5.
- IG spreads: LQD vs IEF, duration 8.
- 10Y breakeven: TIP vs IEF, duration 6.8.

The original desk-tool methodology (straddles, Corwin–Schultz spreads, square-root impact) is documented in the code docstrings.

## Data notes and limits

- **Policy rates:** the Fed and ECB rates update live from FRED. The other six central banks' rates and next decision dates live in `config.CENTRAL_BANKS`, checked Nov 27, 2026. Update them after each meeting.
- **Global yields:** non-US 10Y yields are OECD monthly averages from FRED, because free daily global yields don't exist. Some OECD series may be discontinued; their cards are flagged "stale".
- **Forecasts:** consensus forecasts aren't available from free sources, so macro surprises are measured against the previous print.
- **Yahoo data:** delayed, unofficial and rate-limited. Pages show warnings instead of crashing.
- **AI narratives (optional):** `pip install anthropic`, then `export ANTHROPIC_API_KEY=...` before launching. The Macro Pilot then offers a "Generate AI desk analysis" button. API usage is billed to your account.
- **Not investment advice.** The signal engine is a research and interview project, and its track record is shown in full.

## v4 — new free data sources & learning layer

| Feature | Page | Source |
|---|---|---|
| Macro surprise scores (Actual vs Expected) + regional surprise index, fed into the signal engine | Events, Opportunities | Yahoo economic calendar (no forecasts published as of Dec 2026, so scores are off until they return) |
| Prediction markets vs fed funds futures | Prediction Markets | Kalshi public API |
| Fresher international macro (Eurostat, ONS, OECD, Japan) | Indicators | DBnomics |
| Traders in Financial Futures + Disaggregated COT | COT Positioning | CFTC |
| Daily official curves (UST, ECB AAA, Canada, JGB) | Bonds | Treasury, ECB, Bank of Canada, Japan MOF |
| GDPNow, St. Louis news index, Cleveland inflation nowcast, NFCI, STLFSI, VIX futures curve | Nowcasts & Stress | FRED, Cleveland Fed, Cboe |
| Local-press headlines by region | World Map | GDELT |
| 10-K fundamentals for the charted stock | Trend Reset (ROC) | SEC EDGAR |
| Earnings calendar with EPS surprise | Events | Yahoo |
| Backup daily prices (optional) | all | Stooq (`STOOQ_APIKEY`) |

Every page now has a **📘 How to read this page** panel plus 💡 tips, and there's a **Learn & Glossary** page
(glossary, daily routine, data-source map).

Optional settings in `config.py` (or environment variables): `SEC_CONTACT_EMAIL` (the SEC asks automated users to
identify themselves), `STOOQ_APIKEY`.

New dependency: `pip install lxml` (Cleveland Fed table parsing). Run `python check_sources.py` to test every
source live; `python tests/test_sources.py` tests every parser offline.

### Click-to-explain
Hold **⌥ Option (Alt)** and click anything — a number, card, chart, table row, column, heading — or turn on
**Explain mode** in the sidebar. A popover explains what you clicked, why it matters on that page, and what else is
worth noting, with related terms to jump to. Anything showing a number also gets a "What this number means" box: what it is a share of, what to compare it with, a good/normal/bad verdict and a small-sample warning (`inspector_numbers.py`). Esc closes it. Content lives in `inspector_kb.py`: add an entry there to
teach it a new term.

### Ask the terminal
Turn on **Ask** in the sidebar and type a question about the page or the market. A model on your Mac answers from the
terminal's own numbers, with dates; nothing is sent anywhere and there is no API cost. It needs [Ollama](https://ollama.com)
0.40.25 or newer running and a one-time `ollama pull gemma4:12b`; the model uses about 9 GB of memory while loaded.

- The first load takes about a minute in the background and a new page about 20 seconds; answers then start within about 5.
- Ollama keeps recent chats on this Mac's disk for up to 24 hours (`~/Library/Caches/ollama`, about 400 MB each).
- It can't see charts or tables, or your numbers on Trade Ideas, Performance and Idea Lab. A "Check this" note flags numbers it can't support.
- It remembers the last 4 exchanges, clears when you change page, and pauses live updates while it's on.
- After changing the model or rules, rerun `python tests/ask_eval.py` (`--set first` for the other 20) and grade the answers.

## v5 — Prep & Learn (your coaching layer)

| Page | What it does |
|---|---|
| **Today** | Daily routine checklist + streak; morning-numbers recall quiz (live data); **your market calls**, graded automatically against real closes with a luck check (binomial p-value); Above / In line / Below predictions on data releases, graded when the actual prints; Friday week-in-review you can save and download (.md). |
| **Game Plan** | 13 themed weeks (Nov 30 – Feb 28) across Markets, Interview, Career, Licensing and Build tracks, each with tasks, matched resources and a deliverable; interview-readiness score; resource library (podcasts, YouTube, courses, books, tools); networking tracker with follow-up reminders; résumé bullet + 2-minute demo script. |
| **Interview Prep** | 28-question bank (fit, markets, technical, sales, math) with frameworks, self-grading and spaced ordering; live market cheat sheet; trader mental-math drills; pitch builder seeded from live opportunities; timed mock interview. |

Your progress is stored locally in `data/progress.json` (git-ignored). Demo mode uses a separate file.

### For You (Learn page)
A learning feed of podcast episodes (Apple's public iTunes Search API, no key) and YouTube videos (channel RSS feeds;
optional free `YOUTUBE_API_KEY` in `config.py` adds keyword search across all of YouTube) in every arena you pick,
plus your own topics. Click ▶ to open something; it then asks whether you finished it and whether you enjoyed it, and
updates a small learning model (arena / show / topic preferences, length fit, exploration) that reranks the feed.

### Live mode
On by default (sidebar → **Live updates**, every 15/30/60/120s). Market pages refresh themselves: the latest
1-minute quote for every ticker on screen is fetched in one shared Yahoo request and overlaid on today's daily bar,
so the briefing, tape, KPIs and desks all move together. Numbers flash **green with ▲** when they tick up and
**red with ▼** when they tick down. Pages where you type (Today, Game Plan, Interview Prep, Learn) never
auto-refresh. Nothing moves on weekends until futures reopen Sunday 6pm ET; demo mode simulates ticks.


## v6 — institutional upgrade

- **Navigation:** Desk View / Study Mode; 22 pages consolidated to 12 desk pages (Events -> Briefing tab; Seasonality +
  ROC -> Technicals; Prediction Markets -> Rates tab; World Map -> Currency Strength tab). The Option-click inspector
  knows which tab you clicked in.
- **Fixed-income desk content** (`analytics/fixedincome.py`): credit z-scores/percentiles, curve structure and
  bull/bear naming, an exact real-yield / breakeven decomposition, SOFR funding spreads with quarter-end detection.
- **Rigor** (`analytics/scoring.py`, `analytics/regime.py`): Brier score, expectancy, Kish design-effect + AR(1)
  effective sample size feeding the binomial test; 3-state regime from rolling Mahalanobis turbulence with a z-score
  fallback for ill-conditioned covariance. The surprise index keeps its name - it IS measured against economist
  consensus - and is now weighted by market impact.
- **Trade pitches:** every call you log needs a catalyst & variant view, expression, invalidation level and key risk;
  a close through the invalidation grades it a miss immediately.
- **Storage:** progress moved from `data/progress.json` to SQLite (`data/macro_terminal.db`, WAL mode). The JSON file is
  imported automatically on first run and kept as `progress.json.migrated`.
- **Resilience:** schema guards on scraped/parsed sources (Cboe VX, Cleveland Fed, official curves, every FRED series)
  plus a last-known-good cache in `data/cache/` - if a source fails you see "⏱ Using cached data from ...".
  `check_sources.py` bypasses the cache so it always tests the live source.

## Deploy

**Streamlit Community Cloud** (free, public link): push the repo to GitHub (`data/`, `*.zip` and
`.streamlit/secrets.toml` are git-ignored), create an app pointing at `app.py`, pick Python 3.12, and paste any keys
from `.streamlit/secrets.toml.example` into *App settings -> Secrets*. Note: Cloud storage is ephemeral, so your
journal/progress reset on restarts - use Game Plan -> Backup to download and restore, or run it in Docker with a volume.

**Docker** (any host):

```bash
docker build -t macro-terminal .
docker run -p 8501:8501 -v "$PWD/data:/app/data" -e ANTHROPIC_API_KEY=... macro-terminal
```

Keys are read from Streamlit secrets first, then environment variables, then `config.py` (`config.secret()`).

## v7 — real-time quotes & market plumbing

- **Quote provider chain** (`data_loader.quote_chain`): Alpaca snapshots → Finnhub `/quote` (US equities/ETFs,
  real-time with free keys) → yfinance (delayed) → Frankfurter (ECB daily FX fix, last resort only). Every page
  header shows which feed is live ("Live feed (Alpaca) · 14 real-time, 120 delayed" or "Delayed feed (yfinance)").
  Live quotes deliberately skip the last-known-good cache - a stale quote must never look live.
- **NY Fed Markets API** (no key): SOFR, TGCR, BGCR, EFFR, OBFR with volumes; SOFR−EFFR, TGCR−BGCR, SOFR−IORB
  spreads; SOMA holdings and the 4/13-week runoff pace.
- **Treasury Fiscal Data** (no key): TGA cash balance (Daily Treasury Statement) and 2/5/10/30Y auction results -
  bid-to-cover vs each maturity's recent auctions, high yield, indirect share.
- **FRED liquidity & credit:** CCC OAS, ON RRP, Fed total assets, bank reserves → net liquidity
  (Fed assets − TGA − RRP). Real rates vs breakevens strip on the Morning Briefing.
- **BIS REER** (no key) on Currency Strength: each currency's real valuation vs its 10-year average, combined with the
  momentum score (momentum + value / stretched / cheap / weak-and-expensive).
- **EIA weekly crude stocks** with a free `EIA_API_KEY` (commercial, SPR, Cushing vs 5-year same-week).
- `check_sources.py` now reports PASS / FAIL / SKIPPED (optional key not set).

Set keys in `.streamlit/secrets.toml` (template: `.streamlit/secrets.toml.example`) or as environment variables.
