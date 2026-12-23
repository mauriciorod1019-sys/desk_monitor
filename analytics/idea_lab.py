"""Idea Lab: test one written idea on past US data releases, once, and keep the result. See docs/designs/idea-lab.md.

A release is "above" or "below" what was expected the night before; the idea says which way a market goes after that.
The test enters at the first 9:30 open after the number is out, and compares the result with shuffled history.
"""
from __future__ import annotations

import functools
import hashlib
import json
import sqlite3
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

import config
from analytics import sessions

DB = Path(__file__).resolve().parent.parent / "data" / "ideas.db"
NY = "America/New_York"
VERSUS = {"odds": "Kalshi's odds the night before", "recent": "the average of its last 3 releases"}
EXPECTED = {"odds": "what Kalshi's odds pointed to the night before", "recent": VERSUS["recent"]}
WHEN = {"both": "above, and the opposite when below", "above": "above", "below": "below"}
HOLD = {0: "that day's close", 1: "the next day's close", 5: "the close 5 trading days later", 20: "the close 20 trading days later"}
SHUFFLES = 10000

SCHEMA = """
CREATE TABLE IF NOT EXISTS ideas (id INTEGER PRIMARY KEY AUTOINCREMENT, locked_at TEXT NOT NULL, spec TEXT NOT NULL UNIQUE,
    release TEXT NOT NULL, why TEXT NOT NULL, luck REAL, events TEXT NOT NULL, left_out TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS ideas_no_edit BEFORE UPDATE ON ideas BEGIN SELECT RAISE(ABORT, 'locked ideas cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS ideas_no_delete BEFORE DELETE ON ideas BEGIN SELECT RAISE(ABORT, 'locked ideas cannot be deleted'); END;
"""


class LabError(Exception):
    """Something the reader can act on, in plain words."""


@dataclass(frozen=True)
class Idea:
    release: str            # key of config.IDEA_RELEASES
    versus: str             # key of VERSUS
    when: str               # key of WHEN
    market: str             # key of config.IDEA_MARKETS
    direction: int          # +1 the market rises when the condition is met, -1 it falls
    hold: int               # key of HOLD

    def text(self) -> str:
        w = "below" if self.when == "below" else "above"
        other = f" (and {'falls' if self.direction > 0 else 'rises'} when it is below)" if self.when == "both" else ""
        return (f"When the {self.release} number is {w} {EXPECTED[self.versus]}, {self.market} {'rises' if self.direction > 0 else 'falls'}"
                f"{other} from the 9:30 open to {HOLD[self.hold]}.")


def connect(path: Path | str = DB) -> sqlite3.Connection:
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=15)
    con.executescript(SCHEMA)
    return con


# --------------------------------------------------------------------------------------- what was expected
def expected_from_odds(odds: pd.DataFrame, tick: float, scale: float = 1.0) -> float:
    """The middle of Kalshi's "above X" prices for one release, or NaN if they don't bracket it. "Above 3.6%" means 3.7% or
    more once the number is rounded, so the line between the two sits half a step higher."""
    o = odds[(odds["strike_type"] == "greater") & (odds["weak"] == "") & odds["floor"].notna()].sort_values("floor")
    if len(o) < 2:
        return np.nan
    p, f = np.minimum.accumulate(o["prob"].to_numpy(float)), o["floor"].to_numpy(float) / scale
    if p[0] < 0.5 or p[-1] > 0.5:
        return np.nan
    i = int(np.argmax(p <= 0.5))
    mid = f[0] if i == 0 else f[i - 1] + (p[i - 1] - 0.5) / (p[i - 1] - p[i]) * (f[i] - f[i - 1])
    return float(mid + tick / 2)


def releases(name: str, versus: str, rel_con, odds_con) -> pd.DataFrame:
    """Every first-published number with what was expected before it. -> released, number, expected, side (+1, 0, -1; NaN when
    there was no usable expectation). A number within half a step of expectations is in line: side 0."""
    import kalshi_history as kh
    import release_history as rh
    fred, kalshi, tick, scale = config.IDEA_RELEASES[name]
    f = rh.first_prints(rel_con, fred).dropna(subset=["first"]).sort_values("released").reset_index(drop=True)
    if f.empty:
        raise LabError(f"There is no saved history for {name} yet. Press Update history.")
    digits = 0 if tick >= 1 else 1
    f["number"] = f["first"].round(digits)
    if versus == "recent":
        f["expected"] = f["number"].rolling(3).mean().shift(1)
    else:
        ev = pd.read_sql_query("SELECT event, MAX(close_ts) AS close_ts FROM markets WHERE series = ? GROUP BY event",
                               odds_con, params=(kalshi,))
        if ev.empty:
            raise LabError("There are no saved Kalshi odds yet. Press Update history.")
        first = pd.Timestamp(ev["close_ts"].min(), unit="s", tz="UTC") - pd.Timedelta(days=1)
        f = f[f["released"] >= first].reset_index(drop=True)
        out = []
        for t in f["released"]:
            gap = (ev["close_ts"] - t.timestamp()).abs()
            if gap.min() > 86400:                               # no market closed around this release
                out.append(np.nan)
                continue
            o = kh.odds_asof(odds_con, kalshi, t)
            out.append(expected_from_odds(o[o["event"] == ev.loc[gap.idxmin(), "event"]], tick, scale))
        f["expected"] = out
    gap = f["number"] - f["expected"]
    f["side"] = np.sign(gap).where(gap.abs() > tick / 2 + 1e-9, 0.0).where(f["expected"].notna())
    return f[["released", "number", "expected", "side"]]


# --------------------------------------------------------------------------------------- what the market did
@functools.lru_cache(maxsize=None)
def _session(day: pd.Timestamp, n: int) -> pd.Timestamp:
    """The US session `n` sessions after the first one on or after `day`."""
    d = day.date()
    hol = sessions.us_holidays(d, (day + pd.Timedelta(days=n * 2 + 15)).date())
    return pd.Timestamp(np.busday_offset(np.datetime64(d), n, roll="forward", holidays=hol))


def outcomes(rel: pd.DataFrame, bars: pd.DataFrame, hold: int, today: pd.Timestamp) -> tuple[pd.DataFrame, dict[str, int]]:
    """Add the market's move after each release, in %. `ret` runs from the first 9:30 open after the release to the exit
    close; `jump` is the prior close to that open, which nobody could trade knowing the number.
    -> (usable events, {reason: how many were left out})."""
    left = {"no usable expectation": int(rel["side"].isna().sum()), "no price for that day": 0, "before the ETF existed": 0,
            "not finished yet": 0}
    rows, idx = [], bars.index
    for r in rel.dropna(subset=["side"]).itertuples():
        t = r.released.tz_convert(NY).tz_localize(None)
        late = t.hour * 60 + t.minute >= 9 * 60 + 30
        entry = _session(t.normalize() + pd.Timedelta(days=int(late)), 0)
        leave = _session(entry, hold)
        if entry <= idx[0]:
            left["before the ETF existed"] += 1
        elif leave >= today.normalize():                        # today's bar can still change
            left["not finished yet"] += 1
        elif entry not in idx or leave not in idx or not (bars.at[entry, "Open"] > 0 and bars.at[leave, "Close"] > 0):
            left["no price for that day"] += 1
        else:
            o, before = float(bars.at[entry, "Open"]), float(bars["Close"].iloc[idx.get_loc(entry) - 1])
            rows.append((r.released, r.number, r.expected, r.side, entry, leave, (float(bars.at[leave, "Close"]) / o - 1) * 100,
                         (o / before - 1) * 100))
    cols = ["released", "number", "expected", "side", "entry", "exit", "ret", "jump"]
    return pd.DataFrame(rows, columns=cols), {k: v for k, v in left.items() if v}


def positions(idea: Idea, side: pd.Series) -> np.ndarray:
    """+1 long, -1 short, 0 no trade, for each release."""
    s = side.to_numpy(float)
    met = {"both": s, "above": (s > 0) * 1.0, "below": (s < 0) * 1.0}[idea.when]
    return met * idea.direction


# --------------------------------------------------------------------------------------- the test
def luck(pos: np.ndarray, ret: np.ndarray, seed: int) -> float:
    """How often shuffling the same trades across the same releases does at least as well. Shuffling keeps the market's own
    drift in both, so a market that usually rises doesn't make "it rises" look clever."""
    if not np.any(pos):
        return float("nan")
    rng = np.random.default_rng(seed)
    shuffled = rng.permuted(np.tile(pos, (SHUFFLES, 1)), axis=1) @ ret
    return float((1 + np.sum(shuffled >= pos @ ret - 1e-12)) / (1 + SHUFFLES))


def trades(idea: Idea, ev: pd.DataFrame) -> pd.DataFrame:
    """The events the idea takes a position in, with its result after costs."""
    pos = positions(idea, ev["side"]) if len(ev) else np.array([])
    t = ev.assign(pos=pos)
    t = t[t["pos"] != 0].copy()
    t["net"] = t["pos"] * t["ret"] - config.IDEA_COST_PCT
    t["reaction"] = t["pos"] * t["jump"]
    return t


def judge(idea: Idea, ev: pd.DataFrame, p: float | None, tries: int) -> dict:
    """The verdict and its four checks, given how many ideas have been tried on this release."""
    t = trades(idea, ev)
    n, bar = len(t), config.IDEA_LUCK / max(tries, 1)
    half = n // 2
    early, late = (float(x.mean()) if len(x) else np.nan for x in (t["net"].iloc[:half], t["net"].iloc[half:]))
    p = float("nan") if p is None else p
    avg = float(t["net"].mean()) if n else np.nan
    checks = [(f"At least {config.IDEA_MIN_EVENTS} events", n >= config.IDEA_MIN_EVENTS, f"{n}"),
              (f"Luck does as well less than {bar * 100:.2g}% of the time", bool(p < bar), "n/a" if np.isnan(p) else f"{p * 100:.2g}%"),
              ("Makes money after costs", bool(avg > 0), "n/a" if np.isnan(avg) else f"{avg:+.3f}% a trade"),
              ("Makes money in both halves", bool(early > 0 and late > 0),
               "n/a" if np.isnan(early) else f"{early:+.3f}% then {late:+.3f}%")]
    verdict = "Not enough data" if not checks[0][1] else "Pass" if all(c[1] for c in checks) else "Fail"
    return {"verdict": verdict, "checks": checks, "n": n, "right": int((t["net"] > 0).sum()), "avg": avg, "luck": p, "bar": bar,
            "reaction": float(t["reaction"].mean()) if n else np.nan, "trades": t}


# --------------------------------------------------------------------------------------- the log
def _spec(idea: Idea) -> str:
    return json.dumps(asdict(idea), sort_keys=True)


def lock_and_test(con: sqlite3.Connection, idea: Idea, why: str, rel: pd.DataFrame, bars: pd.DataFrame,
                  now: pd.Timestamp) -> int:
    """Lock an idea and store its past test in one step, so a result can't be seen without being logged. -> its number."""
    if len(why.split()) < 5:
        raise LabError("Write a sentence on why it should work before you test it.")
    old = con.execute("SELECT id FROM ideas WHERE spec = ?", (_spec(idea),)).fetchone()
    if old:
        raise LabError(f"You already tested this as idea {old[0]}. Its result is in the log.")
    ev, left = outcomes(rel[rel["released"] <= now], bars, idea.hold, now.tz_convert(NY).tz_localize(None))
    if ev.empty:
        raise LabError("None of the past releases has both an expectation and a price, so there is nothing to test. Not locked.")
    seed = int(hashlib.sha256(_spec(idea).encode()).hexdigest()[:8], 16)
    p = luck(positions(idea, ev["side"]), ev["ret"].to_numpy(float), seed)
    with con:
        cur = con.execute("INSERT INTO ideas (locked_at, spec, release, why, luck, events, left_out) VALUES (?,?,?,?,?,?,?)",
                          (now.isoformat(), _spec(idea), idea.release, why.strip(), None if np.isnan(p) else p,
                           ev.to_json(orient="split", date_format="iso", double_precision=10), json.dumps(left)))
    return cur.lastrowid


def load(con: sqlite3.Connection) -> list[dict]:
    """Every locked idea, newest first, judged against the number of ideas tried on its release so far."""
    rows = con.execute("SELECT id, locked_at, spec, release, why, luck, events, left_out FROM ideas ORDER BY id DESC").fetchall()
    tried = pd.Series([r[3] for r in rows]).value_counts() if rows else {}
    out = []
    for i, at, spec, release, why, p, events, left in rows:
        d = json.loads(events)
        ev = pd.DataFrame(d["data"], columns=d["columns"])
        ev["released"] = pd.to_datetime(ev["released"], utc=True).dt.tz_convert(NY)
        for c in ("entry", "exit"):
            ev[c] = pd.to_datetime(ev[c]).dt.tz_localize(None)
        idea = Idea(**json.loads(spec))
        out.append({"id": i, "locked_at": pd.Timestamp(at), "idea": idea, "why": why, "left_out": json.loads(left),
                    "tries": int(tried[release]), **judge(idea, ev, p, int(tried[release]))})
    return out


def since_locked(row: dict, rel: pd.DataFrame, bars: pd.DataFrame, now: pd.Timestamp) -> pd.DataFrame:
    """The idea's trades on releases that came out after it was locked."""
    ev, _ = outcomes(rel[rel["released"] > row["locked_at"]], bars, row["idea"].hold, now.tz_convert(NY).tz_localize(None))
    return trades(row["idea"], ev)
