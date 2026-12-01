"""Trade journal: logs engine opportunities and your own calls, then scores them against real prices."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

import config
from analytics.signals import simulate_exit

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
COLUMNS = ["id", "created_at", "source", "asset", "ticker", "direction", "confidence", "entry", "stop", "target",
           "opened", "status", "closed", "exit_price", "r_multiple", "rationale", "components"]


def db_path(demo: bool) -> Path:
    DATA_DIR.mkdir(exist_ok=True)
    return DATA_DIR / ("journal_demo.db" if demo else "journal.db")


def connect(demo: bool) -> sqlite3.Connection:
    con = sqlite3.connect(db_path(demo), timeout=15)
    con.execute("PRAGMA journal_mode=WAL")             # live-refresh reads never block (or get blocked by) writes
    con.execute("PRAGMA busy_timeout=15000")
    con.execute("""CREATE TABLE IF NOT EXISTS trades (
        id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT, source TEXT, asset TEXT, ticker TEXT,
        direction TEXT, confidence REAL, entry REAL, stop REAL, target REAL, opened TEXT, status TEXT,
        closed TEXT, exit_price REAL, r_multiple REAL, rationale TEXT, components TEXT)""")
    return con


def load(demo: bool) -> pd.DataFrame:
    with connect(demo) as con:
        df = pd.read_sql("SELECT * FROM trades", con)
    for c in ("opened", "closed", "created_at"):
        df[c] = pd.to_datetime(df[c], errors="coerce")
    return df


def add(demo: bool, row: dict) -> None:
    row = {**row}
    row.setdefault("created_at", pd.Timestamp.now().isoformat())
    row.setdefault("status", "open")
    for k in ("opened", "closed"):
        if k in row and row[k] is not None and not isinstance(row[k], str):
            row[k] = pd.Timestamp(row[k]).isoformat()
    if isinstance(row.get("components"), dict):
        row["components"] = json.dumps(row["components"])
    if isinstance(row.get("rationale"), list):
        row["rationale"] = " | ".join(row["rationale"])
    cols = [c for c in COLUMNS if c in row and c != "id"]
    with connect(demo) as con:
        con.execute(f"INSERT INTO trades ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                    [row[c] for c in cols])


def add_many(demo: bool, df: pd.DataFrame) -> None:
    for r in df.to_dict("records"):
        add(demo, r)


def has_backtest(demo: bool) -> bool:
    with connect(demo) as con:
        return con.execute("SELECT COUNT(*) FROM trades WHERE source='backtest'").fetchone()[0] > 0


def clear(demo: bool, source: str) -> None:
    with connect(demo) as con:
        con.execute("DELETE FROM trades WHERE source=?", (source,))


def open_assets(demo: bool, source: str = "engine") -> set[str]:
    with connect(demo) as con:
        return {r[0] for r in con.execute("SELECT asset FROM trades WHERE status='open' AND source=?", (source,))}


def update_open(demo: bool, daily: dict[str, pd.DataFrame]) -> int:
    """Score open trades against daily highs/lows since they were opened. Returns how many closed."""
    df = load(demo)
    op = df[df["status"] == "open"]
    closed = 0
    with connect(demo) as con:
        for _, t in op.iterrows():
            d = daily.get(t["ticker"])
            if d is None or d.empty:
                continue
            d = d.dropna(subset=["Close"])
            pos = d.index.searchsorted(pd.Timestamp(t["opened"]).normalize(), side="right") - 1
            if pos < 0 or pos >= len(d) - 1:
                continue
            hold = config.MAX_HOLD_BY_SOURCE.get(t["source"], config.MAX_HOLD_SESSIONS)
            status, j, r = simulate_exit(d, pos, t["direction"], t["entry"], t["stop"], t["target"], hold)
            if status == "open":
                continue
            exit_px = float(d["Close"].iloc[j]) if status == "expired" else (t["target"] if status == "win" else t["stop"])
            con.execute("UPDATE trades SET status=?, closed=?, exit_price=?, r_multiple=? WHERE id=?",
                        (status, d.index[j].isoformat(), exit_px, r, int(t["id"])))
            closed += 1
    return closed


def mark_to_market(df: pd.DataFrame, daily: dict[str, pd.DataFrame]) -> pd.Series:
    """Unrealized R for open trades at the latest close."""
    out = {}
    for _, t in df[df["status"] == "open"].iterrows():
        d = daily.get(t["ticker"])
        if d is None or d.empty:
            continue
        px = float(d["Close"].dropna().iloc[-1])
        risk = abs(t["entry"] - t["stop"]) or np.nan
        out[t["id"]] = ((px - t["entry"]) if t["direction"] == "LONG" else (t["entry"] - px)) / risk
    return pd.Series(out, dtype=float)


def stats(df: pd.DataFrame) -> dict:
    c = df[df["status"].isin(["win", "loss", "expired"])].sort_values("closed")
    if c.empty:
        return {"n": 0}
    r = c["r_multiple"]
    wins, losses = r[r > 0], r[r <= 0]
    dur = (c["closed"] - c["opened"]).dt.total_seconds() / 86400
    return {
        "n": len(c),
        "directional_accuracy": (r > 0).mean() * 100,       # ended in the right direction
        "win_rate": (c["status"] == "win").mean() * 100,    # hit the 2R target
        "profit_factor": wins.sum() / abs(losses.sum()) if losses.sum() != 0 else np.inf,
        "cum_r": r.sum(), "avg_win": wins.mean() if len(wins) else 0.0, "avg_loss": losses.mean() if len(losses) else 0.0,
        "realized_rr": (wins.mean() / abs(losses.mean())) if len(wins) and len(losses) and losses.mean() else np.nan,
        "target_rr": config.TARGET_ATR / config.STOP_ATR, "avg_days": dur.mean(),
        "equity": pd.Series(r.cumsum().values, index=c["closed"].values),
    }


def best_configs(df: pd.DataFrame, min_n: int = 3) -> pd.DataFrame:
    c = df[df["status"].isin(["win", "loss", "expired"])].copy()
    if c.empty:
        return pd.DataFrame()
    c["bucket"] = pd.cut(c["confidence"], [0, 60, 70, 80, 90, 101], right=False,
                         labels=["<60", "60-69", "70-79", "80-89", "90+"])
    g = c.groupby(["asset", "bucket"], observed=True)["r_multiple"].agg(
        n="count", accuracy=lambda x: (x > 0).mean() * 100, cum_r="sum").reset_index()
    return g[g["n"] >= min_n].sort_values(["accuracy", "cum_r"], ascending=False)
