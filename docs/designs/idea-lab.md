# Idea Lab: write an idea, test it once, log the result

Status: approved and built · 2026-12-23

## Goal
One page where you write a market idea, lock it, test it on past data and see Pass, Fail or Not enough data. Every
idea stays in the log, including the failures. No AI agents, no automatic idea generation and no orders.

## What the data allows
Expectations come from Kalshi's odds the night before each release, and results from first-published data. CPI and
unemployment are reported to one decimal, so many releases match expectations. Those are in line and aren't traded.

| Release | Tradable past events | Since | Above / below expectations | In line |
|---|---|---|---|---|
| Payrolls | 42 | Apr 2023 | 24 / 18 | 0 |
| CPI, year over year | 22 | Jan 2023 | 9 / 13 | 19 |
| Unemployment rate | 32 | Jan 2023 | 13 / 19 | 12 |
| GDP | 14 | Jan 2023 | 9 / 5 | 0 |

Samples this small only show large effects. If an idea is a coin flip, it still gets 27 of 42 right about 1 time in 20.
An idea that truly works 60% of the time would reach 27 of 42 only about a third of the time. So **Fail means "not
shown", not "proven wrong"**.

For longer tests, a release can be compared with its own recent average instead of Kalshi's odds. That gives about 290
payrolls releases since the bond ETFs began in 2002, but it measures "stronger than lately", not "a surprise".

## How an idea is written
You fill in a form, not code:

| Field | Choices in version 1 | Example |
|---|---|---|
| Release | Payrolls, CPI, unemployment, GDP | Payrolls |
| Compared with | Kalshi's night-before odds, or the average of the last 3 releases | Kalshi's odds |
| Condition | Above, below, or both ways (above = one side, below = the other) | Both ways |
| Market | SHY, IEF, TLT, SPY, UUP, GLD | SHY (moves opposite to the 2-year yield) |
| Direction | Up or down when the release is above | Down |
| Holding time | Same day (open to close), or 1, 5 or 20 trading days | Same day |
| Why it should work | One or two sentences, required | Strong jobs data means fewer Fed cuts |

## Rules that keep the test honest
1. **Lock before testing.** Saving an idea locks it. Results appear only afterward, and a changed idea is a new entry.
2. **Trade only after the news.** Releases come out at 8:30, so the test enters at that day's 9:30 open. The jump at 8:30
   is shown separately as "the reaction", because nobody could have traded it knowing the number.
3. **Compare with shuffled history.** The test reshuffles which releases were above and below 10,000 times and asks how
   often luck does as well. Unlike a 50% benchmark, this allows for markets that usually drift up.
4. **Count every try.** The bar rises with the number of ideas tested on the same release. After 20 payrolls ideas, one
   would need roughly 31 of 42 right instead of 27.
5. **Include costs.** 0.02% per round trip by default.

## What counts as a pass
All four must hold:
- At least 30 events
- Luck does as well less than 5% of the time, divided by the number of ideas tried on that release
- Positive after costs
- Positive in both the earlier and later half of the events

Fewer than 30 events gives **Not enough data**, so CPI and GDP ideas against Kalshi's odds can't pass yet. A pass means "worth
watching", not "trade it".

## After the test
A locked idea keeps being scored on releases that happen after its lock date, shown apart from the past test. Those are
the most honest results, since they didn't exist when the idea was written.

## What gets built
| Piece | Purpose |
|---|---|
| `analytics/idea_lab.py` | Expectation from Kalshi's odds, event list, returns, shuffle test, verdict |
| `views/idealab.py` | Form, result and log, as a new page beside Performance |
| `data/ideas.db` | Locked ideas and results. Separate from the trade journal, and never edited by the page once locked |
| `tests/test_idea_lab.py` | Offline tests |

Price history uses Yahoo daily bars, already in the terminal, over the full available period. If Yahoo is down or a price
is missing, that event is left out and counted on screen. It's never filled with a guess.

## How it will be checked
- A made-up market with a planted effect must pass, and random ones must pass about 1 time in 20 or less.
- Moving a release one day later must change the result, and data published after the entry time must never be read.
- Five payrolls events are checked by hand against Kalshi, FRED and Yahoo.

## Not in version 1
- Signal weights, the opportunity engine and the trade journal: unchanged
- Fed decision ideas: the night-before favorite won all 30 past decisions, so there were no upsets to test
- Intraday prices, options, and combinations of several conditions

## Decisions approved
1. Enter at the 9:30 open, never at the price before the release.
2. The four pass rules above, with the bar rising for each idea tried.
3. Six liquid ETFs in version 1 rather than futures, whose history has contract-roll gaps.
