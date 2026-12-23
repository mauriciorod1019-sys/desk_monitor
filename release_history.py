"""US economic data as it was published at the time, saved in data/releases.db for testing ideas.

    python release_history.py         # downloads every published version; rerun any time to add new releases

FRED's ordinary series hold today's revised numbers, which nobody had on release day. This keeps every version with the
date it came out (free FRED_API_KEY in .streamlit/secrets.toml). Read it with as_known(), which returns only what was
public at a given moment, or first_prints(), which lists each release's first number.

FRED records release dates, not times, so each series uses its usual release time (config.RELEASES). A release that came
out later in the day than usual, as some did after the 2025 shutdown, would look a little too early.
"""
from __future__ import annotations

import logging
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import config
from analytics import macro

DB = Path(__file__).resolve().parent / "data" / "releases.db"
URL = "https://api.stlouisfed.org/fred/series/observations"
ET = "America/New_York"
MAX_LAG = {"W": 75, "M": 120, "Q": 240}     # days from a period's start to its first release; later means a back-fill

SCHEMA = """CREATE TABLE IF NOT EXISTS versions (series TEXT, period TEXT, published TEXT, value REAL,
    PRIMARY KEY (series, period, published)) WITHOUT ROWID;"""


def connect(path: Path | str = DB) -> sqlite3.Connection:
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=15)
    con.executescript(SCHEMA)
    return con


# --------------------------------------------------------------------------------------- download
def _get(series: str, offset: int) -> dict:
    """One page of every published version. Errors never carry the web address, because it contains the key."""
    import requests
    from data_loader import _get_retry
    try:
        return _get_retry(URL, {"series_id": series, "api_key": config.secret("FRED_API_KEY"), "file_type": "json",
                                "realtime_start": "1776-07-04", "realtime_end": "9999-12-31", "limit": 100000,
                                "offset": offset}, timeout=(6, 40)).json()
    except requests.RequestException as e:
        code = getattr(getattr(e, "response", None), "status_code", None)
        raise RuntimeError(f"HTTP {code}" if code else type(e).__name__) from None


def fetch(series: str, get=_get) -> list[tuple]:
    rows = []
    while True:
        d = get(series, len(rows))
        page = d.get("observations") or []
        rows += page
        if not page or len(rows) >= d.get("count", 0):
            break
    # FRED writes "." for a number that was never published or was withdrawn. It is kept as blank, not dropped.
    return [(series, r["date"], r["realtime_start"], None if r["value"] == "." else float(r["value"])) for r in rows]


def update(con: sqlite3.Connection, series=None, get=_get) -> list[str]:
    """Refresh each series in full; one request covers its whole history. -> problems, one line each."""
    problems = []
    for sid in series or config.RELEASES:
        try:
            rows = fetch(sid, get)
        except Exception as e:
            problems.append(f"{sid}: {e if isinstance(e, RuntimeError) else type(e).__name__}; kept the copy already saved.")
            continue
        have = con.execute("SELECT COUNT(*) FROM versions WHERE series = ?", (sid,)).fetchone()[0]
        if not rows or len(rows) < have * 0.9:                  # history only grows; a short answer is a bad answer
            problems.append(f"{sid}: FRED sent {len(rows)} rows but {have} are saved; kept the saved copy.")
            continue
        with con:
            con.execute("DELETE FROM versions WHERE series = ?", (sid,))
            con.executemany("INSERT INTO versions VALUES (?,?,?,?)", rows)
    return problems


# --------------------------------------------------------------------------------------- reading
def _versions(con: sqlite3.Connection, series: str) -> pd.DataFrame:
    df = pd.read_sql_query("SELECT period, published, value FROM versions WHERE series = ? ORDER BY published, period",
                           con, params=(series,))
    df["period"], df["published"] = pd.to_datetime(df["period"]), pd.to_datetime(df["published"])
    df["value"] = df["value"].astype(float)
    return df


def _latest(v: pd.DataFrame) -> pd.Series:
    """The newest version of each period (rows are sorted by publication date)."""
    return v.drop_duplicates("period", keep="last").set_index("period")["value"].sort_index()


def as_known(con: sqlite3.Connection, series: str, when) -> pd.Series:
    """The whole series as it stood at `when` (ET if it has no time zone). A date alone means the start of that day,
    so that day's own release isn't included."""
    t = pd.Timestamp(when)
    t = t if t.tzinfo is None else t.tz_convert(ET).tz_localize(None)
    v = _versions(con, series)
    return _latest(v[v["published"] + pd.Timedelta(config.RELEASES[series][1]) <= t])


def first_prints(con: sqlite3.Connection, series: str, how: str | None = None) -> pd.DataFrame:
    """One row per release: when it came out, the headline number that day, and the same number in today's data.
    `how` is a macro.transform name; the default is the one the desk quotes. Growth rates use only figures from the same
    day's release. Periods from before FRED's archive starts are left out, since their first number isn't known."""
    name, hour, usual = config.RELEASES[series]
    how, v = how or usual, _versions(con, series)
    cols = ["period", "released", "first", "today"]
    if v.empty:
        return pd.DataFrame(columns=cols)
    now = macro.transform(_latest(v), how)
    lag = MAX_LAG[macro._freq(_latest(v))]
    first = v.dropna(subset=["value"]).drop_duplicates("period")
    first = first[(first["published"] > v["published"].iloc[0]) & ((first["published"] - first["period"]).dt.days <= lag)]
    rows = []
    for day, g in first.groupby("published"):
        then = macro.transform(_latest(v[v["published"] <= day]), how)
        rows += [(p, (day + pd.Timedelta(hour)).tz_localize(ET), then.get(p, np.nan), now.get(p, np.nan)) for p in g["period"]]
    return pd.DataFrame(rows, columns=cols).sort_values("period").reset_index(drop=True)


def main() -> int:
    logging.disable(logging.WARNING)            # Streamlit warns on every cached function when run outside the app
    if not config.secret("FRED_API_KEY"):
        print("Add a free FRED_API_KEY to .streamlit/secrets.toml first (fred.stlouisfed.org/docs/api/api_key.html).")
        return 1
    con = connect()
    problems = update(con)
    for sid, (name, _, _) in config.RELEASES.items():
        f = first_prints(con, sid).dropna(subset=["first"])
        if len(f):
            r = f.iloc[-1]
            print(f"{name:32s} {len(f):5d} releases since {f['released'].iloc[0]:%b %Y}. Latest: {r['released']:%b %d, %Y}, "
                  f"{r['first']:,.1f}")
    print(f"\nSaved to {DB}")
    for p in problems:
        print("PROBLEM:", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
