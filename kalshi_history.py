"""Daily price history of Kalshi's macro markets, saved in data/kalshi.db for testing ideas.

    python kalshi_history.py          # first run downloads everything; later runs add what's new

Kalshi serves settled markets from /historical and recent ones from the normal API, and each refuses the other's
tickers. A stored day covers midnight to midnight ET, and only finished days are kept. Read it with odds_asof(), which
returns what was known at a given moment and never the outcome.
"""
from __future__ import annotations

import datetime as dt
import logging
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

import config
from sources import to_number

DB = Path(__file__).resolve().parent / "data" / "kalshi.db"
DAY = 86400
BATCH_TICKERS, BATCH_ROWS = 100, 9000       # Kalshi's limits per request are 100 markets and 10,000 rows
WIDE_SPREAD = 0.10                          # a wider bid-ask gap marks the price as weak
OLD_DAYS = 3                                # so does a price older than this

SCHEMA = """
CREATE TABLE IF NOT EXISTS markets (ticker TEXT PRIMARY KEY, series TEXT, event TEXT, title TEXT, outcome TEXT,
    strike_type TEXT, floor REAL, cap REAL, open_ts INTEGER, close_ts INTEGER, settled_ts INTEGER, result TEXT,
    settled_value TEXT, complete INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS prices (ticker TEXT, end_ts INTEGER, bid REAL, ask REAL, last REAL, volume REAL,
    open_interest REAL, PRIMARY KEY (ticker, end_ts)) WITHOUT ROWID;
"""


def connect(path: Path | str = DB) -> sqlite3.Connection:
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=15)
    con.executescript(SCHEMA)
    return con


# --------------------------------------------------------------------------------------- parsing
def _ts(v) -> int | None:
    t = pd.to_datetime(v, errors="coerce", utc=True)
    return None if pd.isna(t) else int(t.timestamp())


def _num(d: dict | None, key: str) -> float | None:
    """The normal API names prices 'close_dollars' and counts 'volume_fp'; /historical says 'close' and 'volume'."""
    d = d or {}
    v = next((d[k] for k in (f"{key}_dollars", f"{key}_fp", key) if d.get(k) is not None), None)
    x = to_number(v) if v is not None else np.nan
    return float(x) if np.isfinite(x) else None


def _strike(m: dict, key: str) -> float | None:
    """Some markets store "above 4.1%" as 4.099999, which would count a 4.1% print as above it."""
    x = _num(m, key)
    return None if x is None else round(x, 4)


def parse_market(m: dict, series: str) -> tuple:
    return (m["ticker"], series, m.get("event_ticker", ""), m.get("title", ""),
            m.get("yes_sub_title") or m.get("subtitle") or "", m.get("strike_type"), _strike(m, "floor_strike"),
            _strike(m, "cap_strike"), _ts(m.get("open_time")), _ts(m.get("close_time")), _ts(m.get("settlement_ts")),
            m.get("result") or None, m.get("expiration_value") or None)


def parse_prices(ticker: str, candles: list[dict], now: int) -> list[tuple]:
    """Finished days only: today's row would change until midnight."""
    return [(ticker, c["end_period_ts"], _num(c.get("yes_bid"), "close"), _num(c.get("yes_ask"), "close"),
             _num(c.get("price"), "close"), _num(c, "volume"), _num(c, "open_interest"))
            for c in candles if c["end_period_ts"] <= now]


# --------------------------------------------------------------------------------------- download
def _get(path: str, **params) -> dict:
    from data_loader import _get_retry
    return _get_retry(config.KALSHI_URL + path, params, headers={"User-Agent": "Mozilla/5.0"}, tries=5).json()


def _list(get, path: str, series: str) -> list[dict]:
    out, cursor = [], None
    while True:
        d = get(path, series_ticker=series, limit=1000, **({"cursor": cursor} if cursor else {}))
        out += d.get("markets") or []
        cursor = d.get("cursor")
        if not cursor or not d.get("markets"):
            return out


def batches(todo: list[tuple[str, int]], now: int) -> list[list[tuple[str, int]]]:
    """Group (ticker, start) pairs so no request goes over Kalshi's limits."""
    out, cur = [], []
    for t, start in sorted(todo, key=lambda x: x[1]):          # similar start dates together
        first = min([start] + [s for _, s in cur])
        if cur and (len(cur) == BATCH_TICKERS or (len(cur) + 1) * ((now - first) // DAY + 2) > BATCH_ROWS):
            out.append(cur)
            cur = []
        cur.append((t, start))
    return out + ([cur] if cur else [])


def update(con: sqlite3.Connection, series=None, get=_get, now: int | None = None, say=print) -> list[str]:
    """Add new markets, outcomes and finished days. Safe to stop and rerun. -> problems, one line each."""
    now, problems, old = now or int(time.time()), [], set()
    for sr in series or config.KALSHI_SERIES:
        try:
            hist, live = _list(get, "/historical/markets", sr), _list(get, "/markets", sr)
        except Exception as e:
            problems.append(f"{sr}: couldn't list its markets ({type(e).__name__}); nothing new saved for it.")
            continue
        recent = {m["ticker"] for m in live}
        old |= {m["ticker"] for m in hist} - recent
        with con:
            con.executemany(
                "INSERT INTO markets (ticker, series, event, title, outcome, strike_type, floor, cap, open_ts, close_ts, "
                "settled_ts, result, settled_value) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(ticker) DO UPDATE SET "
                "floor=excluded.floor, cap=excluded.cap, close_ts=excluded.close_ts, settled_ts=excluded.settled_ts, result=excluded.result, "
                "settled_value=excluded.settled_value", [parse_market(m, sr) for m in hist + live])
        say(f"{sr}: {len(recent | {m['ticker'] for m in hist})} markets")

    names = tuple(series or config.KALSHI_SERIES)
    todo = {t: (last or start or 0, end) for t, start, last, end in con.execute(
        "SELECT m.ticker, m.open_ts, (SELECT MAX(end_ts) FROM prices p WHERE p.ticker = m.ticker), m.close_ts FROM markets m "
        f"WHERE complete = 0 AND open_ts <= ? AND series IN ({','.join('?' * len(names))})", (now, *names))}

    def one(t):
        return [(t, get(f"/historical/markets/{t}/candlesticks", start_ts=todo[t][0],
                        end_ts=min(now, (todo[t][1] or now) + DAY), period_interval=1440).get("candlesticks") or [])]

    def many(group):
        d = get("/markets/candlesticks", market_tickers=",".join(t for t, _ in group),
                start_ts=min(s for _, s in group), end_ts=now, period_interval=1440)
        got = {m["market_ticker"]: m.get("candlesticks") or [] for m in d.get("markets") or []}
        return [(t, got[t]) for t, _ in group if t in got]

    def safe(job):
        fn, arg, tickers = job
        try:
            return fn(arg), tickers, None
        except Exception as e:
            return [], tickers, e

    jobs = [(many, g, [t for t, _ in g]) for g in batches([(t, s) for t, (s, _) in todo.items() if t not in old], now)]
    jobs += [(one, t, [t]) for t in todo if t in old]
    failed, done = [], 0
    with ThreadPoolExecutor(4) as pool:
        for got, tickers, _err in pool.map(safe, jobs):
            with con:                                            # one commit per answer, so a stopped run keeps its work
                for t, candles in got:
                    con.executemany("INSERT OR REPLACE INTO prices VALUES (?,?,?,?,?,?,?)", parse_prices(t, candles, now))
                    # Finished once it has settled and the day it closed is over
                    con.execute("UPDATE markets SET complete = 1 WHERE ticker = ? AND result IS NOT NULL AND close_ts + ? < ?",
                                (t, DAY, now))
            failed += sorted(set(tickers) - {t for t, _ in got})
            done += len(tickers)
            if done % 500 < len(tickers):
                say(f"  prices: {done} of {len(todo)} markets")
    if failed:
        problems.append(f"{len(failed)} markets returned no price data (first: {failed[0]}); the next run tries them again.")
    return problems


# --------------------------------------------------------------------------------------- reading
def odds_asof(con: sqlite3.Connection, series: str, when) -> pd.DataFrame:
    """Each market's odds as they stood at `when` (ET if it has no time zone), from the last day that had finished.
    Outcomes are left out on purpose. `weak` says why a price shouldn't be read as a probability; blank means usable.
    `traded` is separate: a tight quote is still a real price on a day when nobody traded."""
    t = pd.Timestamp(when)
    t = int((t.tz_localize("America/New_York") if t.tzinfo is None else t).timestamp())
    df = pd.read_sql_query(
        "SELECT m.event, m.ticker, m.outcome, m.strike_type, m.floor, m.cap, p.end_ts, p.bid, p.ask, p.last, p.volume, "
        "p.open_interest FROM markets m JOIN prices p ON p.ticker = m.ticker AND p.end_ts = "
        "(SELECT MAX(end_ts) FROM prices WHERE ticker = m.ticker AND end_ts <= ?) "
        "WHERE m.series = ? AND m.open_ts <= ? AND (m.settled_ts IS NULL OR m.settled_ts > ?) ORDER BY m.event, m.floor, m.ticker",
        con, params=(t, series, t, t))
    num = ["floor", "cap", "bid", "ask", "last", "volume", "open_interest"]
    df[num] = df[num].astype(float)
    quoted = df["bid"].notna() & df["ask"].notna() & ~((df["bid"] <= 0) & (df["ask"] >= 1))
    df["prob"] = ((df["bid"] + df["ask"]) / 2).where(quoted)
    df["weak"] = [", ".join(w for w, hit in (("no quotes", not q), ("wide bid-ask", q and a - b > WIDE_SPREAD + 1e-9),
                                              ("old price", t - e > OLD_DAYS * DAY)) if hit)
                  for q, a, b, e in zip(quoted, df["ask"], df["bid"], df["end_ts"])]
    df["traded"] = df["volume"] > 0
    df["through"] = pd.to_datetime(df.pop("end_ts"), unit="s", utc=True).dt.tz_convert("America/New_York")
    return df


def summary(con: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql_query(
        "SELECT m.series, COUNT(DISTINCT m.event) AS events, COUNT(DISTINCT m.ticker) AS markets, "
        "COUNT(DISTINCT CASE WHEN m.result IS NOT NULL THEN m.event END) AS settled_events, COUNT(p.end_ts) AS price_days, "
        "date(MIN(p.end_ts) - 43200, 'unixepoch') AS first_day, date(MAX(p.end_ts) - 43200, 'unixepoch') AS last_day, "
        "COUNT(DISTINCT m.ticker) - COUNT(DISTINCT p.ticker) AS no_prices "
        "FROM markets m LEFT JOIN prices p ON p.ticker = m.ticker GROUP BY m.series", con)


def main() -> int:
    logging.disable(logging.WARNING)            # Streamlit warns on every cached function when run outside the app
    con = connect()
    t0 = dt.datetime.now()
    problems = update(con)
    print("\n" + summary(con).to_string(index=False))
    print(f"\nSaved to {DB} in {(dt.datetime.now() - t0).seconds} s.")
    for p in problems:
        print("PROBLEM:", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
