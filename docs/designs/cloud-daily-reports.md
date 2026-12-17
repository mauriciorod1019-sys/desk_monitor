# Cloud daily reports: open and close, sent by email and Notion

Status: draft for approval · 2026-12-17

## Goal
Each weekday, two market reports are ready on your phone whether or not your Mac is on:
- **Open snapshot, 8:35 AM ET.** This comes after the 8:30 data releases and before the 9:30 open.
- **Close wrap, 4:45 PM ET.** This comes after closing prices settle and after-hours earnings are out.

Each report is emailed to you and also saved as a dated entry in a Notion "Market Journal".

## What changes
| Today | After |
|---|---|
| Local scheduled tasks at 8:05 and 4:31 | Cloud scheduled tasks at 8:35 and 4:45 ET, Mon–Fri |
| Need the Mac awake | Run on Anthropic's cloud from the `desk_monitor` GitHub repo |
| Written only to `reports/*.md` | Sent by email and saved to Notion (and still written to a file in the run) |
| Close report is a review of the day | Close report is a market wrap in the style of a Bloomberg close |

When the cloud tasks are confirmed working, the local tasks are turned off so you don't get duplicates.

## Report contents
Both reports open with a **numbers block** taken from `briefing_snapshot.py briefing` and `snapshot`. It covers:
- Market mood
- Breadth
- Overnight moves and futures
- The day's calendar and the events driving markets
- Stocks in motion
- Rates and credit
- Desk-by-desk numbers: Rates, Credit, Equities, Equity Derivatives, FX, Commodities and Securitized

**Open, 8:35 AM.** One page, built for copying into your notebook:
1. The tape in three lines: futures, the 10-year yield, the dollar, oil and the VIX
2. The 8:30 release: what printed, what was expected, and how markets reacted
3. The numbers block
4. A watch list of 3–5 things to look for at the open
5. Today's calendar: data releases, Fed speakers and earnings
6. Terms worth knowing and a prompt to write your own view

**Close, 4:45 PM.** About two pages:
1. The headline and the day in one paragraph
2. The numbers block at the close, with the change since the open snapshot
3. **Where money rotated.** This compares sector ETFs (XLK, XLF, XLE and the rest), factor pairs (growth vs. value, small vs. large caps through IWM vs. SPY, high-beta vs. low-vol) and cross-asset moves (stocks vs. bonds vs. gold vs. the dollar).
4. **Biggest stock moves and why.** The top 5 gainers and top 5 losers among large caps and your watchlist, with the cause of each (earnings, a downgrade, news, insider trades from SEC data).
5. How the morning watch list played out
6. Tomorrow's calendar
7. Data notes

## Delivery
- **Email.** From your Gmail to the same Gmail address (no one else). The subject line looks like `Open · Thu Dec 17 · ES +0.4%, 10Y 4.82%`, with the report in the body as plain text.
- **Notion.** A new database, "Market Journal", in your workspace with these fields: Date, Type (Open/Close), Headline, S&P change, 10-year yield, VIX, and the report text in the page body. The finance recruiting CRM is not touched.

## Data
The reports use the existing free sources: Yahoo, FRED, SEC EDGAR and Alpha Vantage. Web search adds the explanations. Price levels are never invented: if a source fails, the report says so under Data notes.

API keys: `secrets.toml` stays off GitHub. Any key the cloud run needs (for example Alpha Vantage) is set as a secret in the cloud environment.

## Open questions, to settle at the start of the build
1. **Can a cloud task use Gmail and Notion?** If it can't, the fallback is for the cloud task to commit the report to a `reports` branch, and a light local task (or a GitHub Action) sends it on. I'll check this first and tell you.
2. **The code has to be on GitHub.** The latest changes (insider trades, sentiment, the polish) need one commit and push to `desk_monitor`. I'll ask before pushing.
3. **Holidays.** On days the market is closed, skip the report or send a one-line "market closed" note.

## Build steps
1. Commit and push the current code, after you OK it.
2. Add sector, factor and rotation data to `briefing_snapshot.py`, with tests.
3. Create the Notion Market Journal database.
4. Create the two cloud tasks and do one test run of each.
5. Turn off the old local tasks.
