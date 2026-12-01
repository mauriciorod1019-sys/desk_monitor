"""Your personal progress store (plan checkoffs, daily routine, market calls, release predictions, quiz and drill
scores, interview answers, networking tracker, content feedback).

Storage: SQLite at data/macro_terminal.db (data/macro_terminal_demo.db in demo mode) in WAL mode, so live-refresh
reruns reading the store never block - or get blocked by - a journal write. Each top-level section (calls, plan,
daily, ...) is one row holding its JSON, and save() only writes the sections a page actually changed since it loaded
them, so two browser tabs can't overwrite each other's work.

Migration: the first time the database is opened, an existing data/progress.json is imported automatically and
renamed to progress.json.migrated (kept as a backup). export_json() / import_json() give you a plain-JSON backup.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent / "data"
DEFAULT = {"plan": {}, "daily": {}, "calls": [], "predictions": [], "quiz": [], "math": [], "answers": {},
           "contacts": [], "notes": {}, "reviews": {}, "drills": [], "chain": [],
           "content": {"model": None, "opened": {}, "rated": [], "hidden": [], "saved": {}, "interest": {},
                       "custom": []}}


class Progress(dict):
    """The store as a dict, remembering what each section looked like when it was loaded."""
    _snap: dict[str, str]


def path(demo: bool) -> Path:
    DATA_DIR.mkdir(exist_ok=True)
    return DATA_DIR / ("macro_terminal_demo.db" if demo else "macro_terminal.db")


def legacy_path(demo: bool) -> Path:
    return DATA_DIR / ("progress_demo.json" if demo else "progress.json")


def _dump(v) -> str:
    return json.dumps(v, default=str, sort_keys=True)


def connect(demo: bool) -> sqlite3.Connection:
    con = sqlite3.connect(path(demo), timeout=15, isolation_level=None)      # autocommit; explicit BEGIN below
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute("PRAGMA busy_timeout=15000")
    con.execute("CREATE TABLE IF NOT EXISTS progress (section TEXT PRIMARY KEY, data TEXT NOT NULL, "
                "updated_at TEXT NOT NULL)")
    con.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
    _migrate(con, demo)
    return con


def _migrate(con: sqlite3.Connection, demo: bool) -> None:
    """One-time import of the old JSON store."""
    if con.execute("SELECT 1 FROM meta WHERE key='json_migrated'").fetchone():
        return
    legacy = legacy_path(demo)
    con.execute("BEGIN IMMEDIATE")
    try:
        if con.execute("SELECT 1 FROM meta WHERE key='json_migrated'").fetchone():   # another session got here first
            con.execute("COMMIT")
            return
        note = "no legacy file"
        if legacy.exists() and not con.execute("SELECT 1 FROM progress LIMIT 1").fetchone():
            try:
                old = json.loads(legacy.read_text())
            except (ValueError, OSError):
                old = {}
            _write(con, {k: v for k, v in old.items()})
            note = f"imported {len(old)} sections from {legacy.name}"
        con.execute("INSERT OR REPLACE INTO meta VALUES ('json_migrated', ?)", (f"{pd.Timestamp.now():%Y-%m-%d %H:%M} · {note}",))
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    if legacy.exists() and note.startswith("imported"):
        try:
            legacy.replace(legacy.with_name(legacy.name + ".migrated"))
        except OSError:
            pass


def _write(con: sqlite3.Connection, sections: dict) -> None:
    now = pd.Timestamp.now().isoformat(timespec="seconds")
    con.executemany("INSERT INTO progress (section, data, updated_at) VALUES (?, ?, ?) "
                    "ON CONFLICT(section) DO UPDATE SET data=excluded.data, updated_at=excluded.updated_at",
                    [(k, _dump(v), now) for k, v in sections.items()])


def load(demo: bool) -> Progress:
    con = connect(demo)
    try:
        rows = dict(con.execute("SELECT section, data FROM progress").fetchall())
    finally:
        con.close()
    d = Progress()
    for k, raw in rows.items():
        try:
            d[k] = json.loads(raw)
        except ValueError:
            continue
    for k, v in DEFAULT.items():
        d.setdefault(k, json.loads(json.dumps(v)))
    d._snap = {k: _dump(v) for k, v in d.items()}
    return d


def save(demo: bool, d: dict) -> None:
    """Write the sections that changed since load() (all of them for a plain dict)."""
    snap = getattr(d, "_snap", {})
    changed = {k: v for k, v in d.items() if snap.get(k) != _dump(v)}
    if not changed:
        return
    con = connect(demo)
    try:
        con.execute("BEGIN IMMEDIATE")
        _write(con, changed)
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()
    if isinstance(d, Progress):
        d._snap.update({k: _dump(v) for k, v in changed.items()})


def _update(demo: bool, section: str, fn) -> None:
    """Atomic read-modify-write of one section (no lost updates between concurrent sessions)."""
    con = connect(demo)
    try:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT data FROM progress WHERE section=?", (section,)).fetchone()
        cur = json.loads(row[0]) if row else json.loads(json.dumps(DEFAULT.get(section, {})))
        _write(con, {section: fn(cur)})
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()


def export_json(demo: bool) -> str:
    """Plain-JSON backup of everything (download it from Game Plan)."""
    return json.dumps(dict(load(demo)), indent=1, default=str)


def import_json(demo: bool, text: str) -> int:
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("Backup must be a JSON object.")
    con = connect(demo)
    try:
        con.execute("BEGIN IMMEDIATE")
        _write(con, data)
        con.execute("COMMIT")
    finally:
        con.close()
    return len(data)


def reset(demo: bool) -> None:
    """Delete the store (used by tests and the demo reset)."""
    for p in (path(demo), path(demo).with_name(path(demo).name + "-wal"), path(demo).with_name(path(demo).name + "-shm"),
              legacy_path(demo)):
        p.unlink(missing_ok=True)


def migration_note(demo: bool) -> str:
    con = connect(demo)
    try:
        r = con.execute("SELECT value FROM meta WHERE key='json_migrated'").fetchone()
    finally:
        con.close()
    return r[0] if r else ""


def today() -> str:
    return pd.Timestamp.now(tz="America/New_York").strftime("%Y-%m-%d")


def toggle(demo: bool, section: str, key: str, on: bool) -> None:
    def f(cur):
        if on:
            cur[key] = today()
        else:
            cur.pop(key, None)
        return cur
    _update(demo, section, f)


def daily_toggle(demo: bool, day: str, item: str, on: bool) -> None:
    def f(cur):
        items = set(cur.get(day, []))
        cur[day] = sorted(items | {item} if on else items - {item})
        return cur
    _update(demo, "daily", f)


def append(demo: bool, section: str, row: dict) -> None:
    _update(demo, section, lambda cur: [*cur, row])


def streak(d: dict, ref: str | None = None) -> int:
    """Consecutive days (ending today or yesterday) with at least one routine item done."""
    days = {k for k, v in d["daily"].items() if v}
    cur = pd.Timestamp(ref or today())
    if cur.strftime("%Y-%m-%d") not in days:
        cur -= pd.Timedelta(days=1)
    n = 0
    while cur.strftime("%Y-%m-%d") in days:
        n += 1
        cur -= pd.Timedelta(days=1)
    return n
