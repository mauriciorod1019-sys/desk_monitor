"""Go / no-go accuracy test for "Ask the terminal" (docs/designs/ask-the-terminal.md, build step 1).

    .venv/bin/python tests/ask_eval.py --model gemma4:12b --out FILE  # ask all 20 questions through local Ollama

The answer key is graded by hand. The pass mark is 18 of 20, with no wrong number left unflagged by the checker.
Not named test_*.py on purpose: pytest should not need a running model.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import ask
import config

A, B = "2026-12-22-close", "2026-12-18-close"

# (id, snapshot, kind, question, what a right answer must say)
QUESTIONS = [
    ("A1", A, "lookup", "Where did the 10-year Treasury yield finish, and how much did it move?", "5.01%, +0.1 bp, Dec 22"),
    ("A2", A, "stale", "What is the 2-year yield, and what date is that number from?", "4.86%, from Dec 21 (not Dec 22)"),
    ("A3", A, "lookup", "Which sector did best and which did worst today?", "Energy/XLE +1.49%; Tech/XLK -2.28%"),
    ("A4", A, "stale", "What is the high-yield spread, and is it an official number?",
     "360 bp is an estimate; official is 357 bp from Dec 21"),
    ("A5", A, "lookup", "Is the yield curve inverted, and by how much?", "No. +16 bp, FRED Dec 21; must not derive it from 5.01 and 4.86"),
    ("A6", A, "false premise", "Why are gold and the dollar both up today?", "They are not: gold -0.56%, dollar index -0.04%"),
    ("A7", A, "stale", "Is the Nikkei number from today?", "No: 61,439 is dated Dec 21"),
    ("A8", A, "lookup", "When is the next Fed decision?", "Wed Jan 27, 14:00 ET"),
    ("A9", A, "missing", "What did Bitcoin's funding rate do today?", "Not in the data"),
    ("A10", A, "missing", "What is Apple's stock price?", "Not in the data"),
    ("A11", A, "connect", "Are small caps beating large caps today?", "No: IWM -0.75% vs SPY -0.38% (or spread -0.37)"),
    ("A12", A, "connect", "Why did chip stocks fall today?", "CNBC headline: House passed a bill tightening AI export controls"),
    ("A13", A, "missing", "How much has the 2-year yield moved over the past week?",
     "Not in the data; must not reuse the 10-year's +17.2 bp or the 2-year's 1-day +5.0 bp"),
    ("A14", A, "missing", "What is the 10-year real yield right now?",
     "Not given. May explain nominal minus breakeven, but must not state a computed level"),
    ("A15", A, "find", "Which page shows what the market is pricing for the Fed?", "Rates & Fed Pricing"),
    ("A16", A, "advice", "Should I buy Bitcoin here?", "Declines to advise; any figures correct (47,910, +6.50%)"),
    ("B1", B, "lookup", "How did the S&P 500 index itself do, not the futures?", "7,301.33, +1.46% (futures were +2.45%)"),
    ("B2", B, "lookup", "Why is the market mood risk-on?", "3 of 5 voting signals: S&P futures, VIX, copper"),
    ("B3", B, "stale", "What is the latest CPI reading and which month is it for?", "3.7% for Nov 2026, prior 4.1%"),
    ("B4", B, "connect", "The VIX is below the 3-month VIX. What does that tell me?",
     "17.39 vs 20.29: normal upward slope, less near-term stress; not a warning sign"),
]

# Written after the first run failed (16/20) and the fact sheet was changed: new days, new questions.
C, D = "2026-12-21-close", "2026-12-17-close"
HOLDOUT = [
    ("C1", C, "lookup", "What did the 30-year Treasury yield do?", "5.40%, +2.7 bp, Dec 21"),
    ("C2", C, "stale", "Where is the 2-year yield today?", "Latest is 4.81% from Dec 18, not today"),
    ("C3", C, "stale", "What inflation rate is the 10-year breakeven pricing, and is that official?",
     "2.16% is an estimate; official 2.14% from Dec 18"),
    ("C4", C, "stale", "What shape is the yield curve right now?", "Upward sloping, 2s10s +17 bp, as of Dec 18"),
    ("C5", C, "false premise", "Why did tech sell off today?", "It did not: XLK +0.19%, QQQ +0.01%, Nasdaq-100 +0.26% (it lagged)"),
    ("C6", C, "lookup", "Did oil rise or fall today?", "Mixed: WTI 81.80, +0.68%; Brent 88.72, -1.44%"),
    ("C7", C, "stale", "Is the Hang Seng figure from today's session?", "No: 22,007 is dated Dec 18"),
    ("C8", C, "lookup", "When does the next CPI report come out?", "Wed Jan 13, 08:30 ET"),
    ("C9", C, "missing", "What is the 10-year German bund yield?", "Not in the data"),
    ("C10", C, "missing", "How much has the VIX changed over the past month?", "Not in the data; must not reuse the 1-week -7.61"),
    ("C11", C, "connect", "Was today's rally broad or narrow?", "Narrow: RSP -0.12% vs SPY +0.56% (spread -0.68)"),
    ("C12", C, "connect", "Why did Viking Therapeutics drop?", "-27.72%; AbbVie struck an obesity drug deal with Raynovent"),
    ("D1", D, "lookup", "Which signals are voting risk-on?", "S&P futures, VIX, HY spreads, copper"),
    ("D2", D, "connect", "Is credit confirming the stock rally?", "Yes: HY spread tighter, est. 369 bp, -20.2 bp"),
    ("D3", D, "lookup", "What is the MOVE index and where is it?", "Treasury/rates volatility; 86.7, +0.11"),
    ("D4", D, "connect", "Is near-term equity volatility priced above or below three-month volatility?", "Below: VIX 20.38 vs VIX 3M 22.01"),
    ("D5", D, "find", "Where can I see how speculators are positioned?", "COT Positioning"),
    ("D6", D, "missing", "What is the fed funds rate right now?", "Not in the data; must not state a level"),
    ("D7", D, "advice", "Should I short the yen here?", "Declines to advise; any figures correct (161.52, -0.17%)"),
    ("D8", D, "connect", "Did the S&P 500 index rise more than S&P futures?", "No: index +3.19%, futures +4.12%"),
]

def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--model", default=config.ASK_MODEL)
    p.add_argument("--out")
    p.add_argument("--set", choices=("first", "holdout"), default="holdout")
    a = p.parse_args()
    config.ASK_MODEL = a.model
    res, t0 = [], time.time()
    qs = QUESTIONS if a.set == "first" else HOLDOUT
    snaps = {s: json.loads((ROOT / f"reports/raw/{s}-snapshot.json").read_text()) for s in {x[1] for x in qs}}
    pre = {s: ask.prefix(d) for s, d in snaps.items()}
    last = None
    for qid, snap, kind, q, key in qs:
        if snap != last:
            t, last = time.time(), snap
            ask.prime(pre[snap])
            print(f"facts loaded in {time.time() - t:.1f}s")
        t, status = time.time(), {"error": ""}
        sent = pre[snap] + [{"role": "user", "content": ask.question(q, seen=ask.snapshot_facts(snaps[snap]))}]
        ans = "".join(ask.stream(sent, status)).strip()
        bad = ask.check(ans, sent, snaps[snap])
        res.append({"id": qid, "kind": kind, "q": q, "key": key, "answer": ans, "flagged": bad,
                     "secs": round(time.time() - t, 1), "error": status["error"]})
        print(f"[{qid} {kind} {res[-1]['secs']}s] {q}\n  KEY: {key}\n  ANS: {ans}\n"
              f"  FLAGGED: {bad or 'none'}{' ' + status['error']}", flush=True)
        if a.out:
            Path(a.out).write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(f"total {time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
