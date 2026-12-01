"""Coaching logic: grading your market calls and release predictions, the live-data market quiz, trader mental-math
drills, and an interview-readiness score. Pure functions - tested offline."""
from __future__ import annotations

import random

import numpy as np
import pandas as pd

from analytics import surprise as sp

CALL_ASSETS = {"US 10Y yield": "^TNX", "US 2Y yield": "DGS2", "S&P 500": "^GSPC", "Nasdaq-100": "^NDX",
               "Russell 2000": "^RUT", "Dollar index (DXY)": "DX-Y.NYB", "EUR/USD": "EURUSD=X", "USD/JPY": "USDJPY=X",
               "GBP/USD": "GBPUSD=X", "Gold": "GC=F", "WTI crude": "CL=F", "Copper": "HG=F", "VIX": "^VIX",
               "Bitcoin": "BTC-USD"}
HORIZONS = {"Next close (1 day)": 1, "1 week": 5, "2 weeks": 10, "1 month": 21}


# ------------------------------------------------------------------ market calls
# Institutional trade-pitch schema: every call must say what moves it, how it's expressed, where it's wrong and what
# else could hurt it.
EXPRESSIONS = ["Outright / spot", "Futures", "Curve steepener", "Curve flattener", "Options / vol",
               "Relative value / spread"]
PITCH_FIELDS = {"catalyst": "Catalyst & variant view", "expression": "Trade expression",
                "stop": "Invalidation / stop level", "risk": "Key cross-asset risk"}


def validate_pitch(direction: str, entry: float, pitch: dict) -> list[str]:
    """Return a list of problems (empty = a complete, coherent pitch)."""
    errs = []
    if len((pitch.get("catalyst") or "").strip()) < 15:
        errs.append("Catalyst & variant view: say what moves it AND why the market has it wrong (a full sentence).")
    if pitch.get("expression") not in EXPRESSIONS:
        errs.append("Pick a trade expression.")
    stop = pitch.get("stop")
    if stop is None or not np.isfinite(stop) or stop <= 0:
        errs.append("Set an invalidation level - the price where your thesis is wrong.")
    elif direction == "Up" and stop >= entry:
        errs.append(f"For an Up call the invalidation must be BELOW the current level ({entry:,.4g}).")
    elif direction == "Down" and stop <= entry:
        errs.append(f"For a Down call the invalidation must be ABOVE the current level ({entry:,.4g}).")
    if len((pitch.get("risk") or "").strip()) < 8:
        errs.append("Name the key cross-asset risk (e.g. 'a hot CPI lifts real yields').")
    return errs


def new_call(asset: str, ticker: str, direction: str, horizon: str, conviction: int, reason: str,
             series: pd.Series, now: pd.Timestamp | None = None, pitch: dict | None = None) -> dict:
    s = series.dropna()
    now = now or pd.Timestamp.now(tz="America/New_York").tz_localize(None)
    n = HORIZONS[horizon]
    start = s.index[-1]
    return {"id": f"{now:%Y%m%d%H%M%S}-{ticker}", "made": now.strftime("%Y-%m-%d %H:%M"), "asset": asset,
            "ticker": ticker, "direction": direction, "horizon": horizon, "days": n, "conviction": int(conviction),
            "reason": reason.strip(), "entry_date": start.strftime("%Y-%m-%d"), "entry": float(s.iloc[-1]),
            "due": (start + pd.offsets.BDay(n)).strftime("%Y-%m-%d"), "status": "open", "exit": None,
            "exit_date": None, "change_pct": None, "hit": None, "invalidated": False,
            **({k: pitch.get(k) for k in PITCH_FIELDS} if pitch else {})}


def grade_call(c: dict, series: pd.Series | None) -> dict:
    """Close the call once a price exists on/after the due date. Hit = price moved the called way."""
    if c["status"] != "open" or series is None or series.dropna().empty:
        return c
    s = series.dropna()
    after = s[s.index >= pd.Timestamp(c["due"])]
    last = s.iloc[-1]
    move = (last / c["entry"] - 1) * 100 if c["entry"] else np.nan
    c = {**c, "mark": float(last), "mark_pct": float(move)}
    stop = c.get("stop")
    if stop is not None and np.isfinite(stop):          # a close through the invalidation level ends the call as a miss
        live = s[(s.index > pd.Timestamp(c["entry_date"])) & (s.index <= pd.Timestamp(c["due"]))]
        breach = live[live <= stop] if c["direction"] == "Up" else live[live >= stop]
        if len(breach):
            px = float(breach.iloc[0])
            c.update(status="closed", exit=px, exit_date=breach.index[0].strftime("%Y-%m-%d"),
                     change_pct=float((px / c["entry"] - 1) * 100), hit=False, invalidated=True)
            return c
    if len(after):
        px = float(after.iloc[0])
        ch = (px / c["entry"] - 1) * 100
        c.update(status="closed", exit=px, exit_date=after.index[0].strftime("%Y-%m-%d"), change_pct=float(ch),
                 hit=bool((ch > 0) if c["direction"] == "Up" else (ch < 0)))
    return c


def call_stats(calls: list[dict]) -> dict:
    closed = [c for c in calls if c["status"] == "closed"]
    out = {"n_open": sum(c["status"] == "open" for c in calls), "n_closed": len(closed),
           "hit_rate": float(np.mean([c["hit"] for c in closed]) * 100) if closed else np.nan}
    if closed:
        df = pd.DataFrame(closed)
        out["by_asset"] = df.groupby("asset")["hit"].agg(["mean", "size"]).rename(columns={"mean": "hit", "size": "n"})
        out["by_conviction"] = df.groupby("conviction")["hit"].agg(["mean", "size"]).rename(
            columns={"mean": "hit", "size": "n"})
        out["by_horizon"] = df.groupby("horizon")["hit"].agg(["mean", "size"]).rename(columns={"mean": "hit", "size": "n"})
        # binomial check: how likely is this hit rate from coin flips? Computed on the effective sample size, since
        # calls open at the same time on related markets are partly the same bet.
        from analytics import scoring
        sk = scoring.skill_test(pd.DataFrame({"opened": pd.to_datetime(df["entry_date"]),
                                              "closed": pd.to_datetime(df["exit_date"]),
                                              "hit": df["hit"].astype(float)}))
        out["p_value"], out["p_naive"], out["n_eff"] = sk["p_adj"], sk["p_naive"], sk["n_eff"]
        out["invalidated"] = int(df.get("invalidated", pd.Series(False, index=df.index)).fillna(False).sum())
        out["pitched"] = int(sum(all(c.get(k) not in (None, "") for k in PITCH_FIELDS) for c in closed))
    return out


# ------------------------------------------------------------------ data-release predictions
def new_prediction(row: dict, call: str) -> dict:
    return {"id": f"{row['event']}|{row['region']}|{pd.Timestamp(row['time']):%Y-%m-%d}", "event": row["event"],
            "region": row["region"], "time": str(row["time"]), "expected": row.get("expected"), "last": row.get("last"),
            "call": call, "made": pd.Timestamp.now(tz="America/New_York").strftime("%Y-%m-%d %H:%M"),
            "status": "open", "actual": None, "outcome": None, "hit": None}


def outcome(actual: float, expected: float, last: float) -> str:
    """Raw direction vs consensus (NOT sign-flipped for unemployment): Above / In line / Below."""
    s = sp.score_row(actual, expected, last if last is not None else np.nan, False)
    return "Above" if s > 0.2 else "Below" if s < -0.2 else "In line"


def grade_prediction(p: dict, scored: pd.DataFrame) -> dict:
    if p["status"] != "open" or scored is None or scored.empty:
        return p
    day = pd.Timestamp(p["time"]).normalize()
    m = scored[(scored["event"] == p["event"]) & (scored["region"] == p["region"])
               & (pd.to_datetime(scored["time"]).dt.normalize() == day) & scored["actual"].notna()]
    if m.empty:
        return p
    r = m.iloc[0]
    exp = p["expected"] if p["expected"] is not None and np.isfinite(p["expected"]) else r["expected"]
    o = outcome(float(r["actual"]), float(exp), r["last"])
    return {**p, "status": "closed", "actual": float(r["actual"]), "outcome": o, "hit": o == p["call"]}


# ------------------------------------------------------------------ live market quiz
def quiz_answer(value: float, guess: float, tol: float, unit: str) -> tuple[bool, float]:
    """Within tolerance? unit 'rel' = tolerance is a fraction of the level."""
    t = abs(value) * tol if unit == "rel" else tol
    return abs(guess - value) <= t + 1e-12, t


def build_quiz(levels: dict[str, tuple[float, pd.Timestamp]], items: list, k: int = 6, seed: int | None = None) -> list:
    """Pick k numeric questions whose data is available."""
    avail = [it for it in items if it[2] in levels]
    rng = random.Random(seed)
    rng.shuffle(avail)
    return avail[:k]


# ------------------------------------------------------------------ trader mental math
def math_problem(rng: random.Random) -> dict:
    kind = rng.choice(["mul", "mul", "pct", "pct", "frac", "div", "bp", "move", "add"])
    if kind == "mul":
        a, b = rng.randint(12, 99), rng.randint(3, 49)
        return {"kind": "Multiplication", "q": f"{a} × {b}", "a": a * b, "tol": 0,
                "how": f"Split it: {a}×{b} = {a}×{b // 10 * 10} + {a}×{b % 10} = {a * (b // 10 * 10)} + {a * (b % 10)}."}
    if kind == "pct":
        p, x = rng.choice([5, 12, 15, 18, 25, 35, 45, 7.5, 2.5]), rng.randrange(400, 9000, 50)
        return {"kind": "Percent of", "q": f"{p}% of {x:,}", "a": p / 100 * x, "tol": 0.01,
                "how": f"10% of {x:,} = {x / 10:,.0f}; scale to {p}% -> {p / 100 * x:,.2f}."}
    if kind == "frac":
        n, d = rng.choice([(1, 8), (3, 8), (5, 8), (7, 8), (1, 16), (3, 16), (5, 16), (1, 32), (3, 32), (2, 3), (5, 6)])
        return {"kind": "Fraction -> decimal", "q": f"{n}/{d} as a decimal (4 dp)", "a": n / d, "tol": 0.0001,
                "how": "Bond prices quote in 32nds: memorize eighths (0.125 steps) and sixteenths (0.0625)."}
    if kind == "div":
        b = rng.randint(3, 19)
        a = b * rng.randint(11, 99) + rng.choice([0, 0, b // 2])
        return {"kind": "Division", "q": f"{a} ÷ {b} (2 dp)", "a": a / b, "tol": 0.01,
                "how": f"{b}×{a // b} = {b * (a // b)}, remainder {a - b * (a // b)} -> {a / b:.2f}."}
    if kind == "bp":
        dur, bp, size = rng.choice([2, 4.5, 6, 8, 8.5, 17]), rng.choice([5, 8, 10, 12, 15, 20, 25]), rng.choice([5, 10, 25, 50])
        pnl = size * 1e6 * dur * bp / 1e4
        return {"kind": "Bond P&L", "q": f"${size}m of a bond with duration {dur}. Yields +{bp}bp. Loss in $ thousands?",
                "a": pnl / 1e3, "tol": 0.5,
                "how": f"Loss ≈ size × duration × Δy = {size}m × {dur} × {bp}bp = ${pnl:,.0f}."}
    if kind == "move":
        px, ch = round(rng.uniform(20, 400), 2), round(rng.choice([-1, 1]) * rng.uniform(0.5, 4.0), 1)
        return {"kind": "Price move", "q": f"Stock at {px} moves {ch:+}%. New price (2 dp)?", "a": px * (1 + ch / 100),
                "tol": 0.02, "how": f"{px} × {abs(ch)}% = {px * abs(ch) / 100:.2f}; {'add' if ch > 0 else 'subtract'} it."}
    a, b = rng.randint(1000, 9999), rng.randint(100, 9999)
    return {"kind": "Addition", "q": f"{a:,} + {b:,}", "a": a + b, "tol": 0,
            "how": "Add thousands, then hundreds, then the rest."}


def check_math(p: dict, guess: float) -> bool:
    return abs(guess - p["a"]) <= p["tol"] + 1e-9


# ------------------------------------------------------------------ readiness score
def readiness(d: dict, n_questions: int, plan_tasks: int) -> dict:
    """0-100 per area, from what you've actually done. Each area explains itself."""
    quiz = d["quiz"][-10:]
    q_acc = np.mean([x["score"] / x["n"] for x in quiz]) * 100 if quiz else 0
    math = d["math"][-10:]
    m_acc = np.mean([x["correct"] / x["n"] for x in math]) * 100 if math else 0
    ans = d["answers"]
    practiced = sum(1 for v in ans.values() if v)
    avg_grade = np.mean([v[-1]["grade"] for v in ans.values() if v]) if practiced else 0
    closed = [c for c in d["calls"] if c["status"] == "closed"]
    plan_done = len(d["plan"]) / plan_tasks * 100 if plan_tasks else 0
    areas = {
        "Market knowledge": (min(q_acc, 100), f"morning-numbers quiz accuracy, last {len(quiz)} quizzes"),
        "Mental math": (min(m_acc, 100), f"drill accuracy, last {len(math)} drills"),
        "Interview answers": (min(practiced / max(n_questions, 1) * 60 + avg_grade / 5 * 40, 100),
                              f"{practiced}/{n_questions} questions practiced, avg self-grade {avg_grade:.1f}/5"),
        "Track record": (min(len(closed) / 30 * 100, 100), f"{len(closed)} graded calls (30 = a meaningful sample)"),
        "Game plan": (min(plan_done, 100), f"{len(d['plan'])}/{plan_tasks} plan tasks done"),
    }
    total = float(np.mean([v for v, _ in areas.values()]))
    return {"total": total, "areas": areas}
