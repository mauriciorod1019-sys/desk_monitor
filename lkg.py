"""Last-known-good (LKG) disk cache + schema guards for fragile sources.

Every guarded loader validates what it parsed (sources.validate_*). Valid data is saved to data/cache/<name>.pkl;
if a later fetch fails, is rate-limited, or the page layout changed so the parse no longer validates, the loader
serves the last good copy instead and adds a clear warning: "Using cached data from YYYY-MM-DD HH:MM".
"""
from __future__ import annotations

import os
import pickle
import re
import tempfile
from pathlib import Path
from typing import Any, Callable

import pandas as pd

CACHE_DIR = Path(__file__).resolve().parent / "data" / "cache"
MAX_AGE_DAYS = 30
STALE_PREFIX = "Using cached data from"


class SchemaError(ValueError):
    """Parsed data doesn't look like what the source normally returns (layout change, error page, partial file)."""


def _file(name: str) -> Path:
    return CACHE_DIR / (re.sub(r"[^A-Za-z0-9_.-]+", "_", name) + ".pkl")


def save(name: str, data: Any) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=CACHE_DIR, suffix=".tmp")
        with os.fdopen(fd, "wb") as f:
            pickle.dump({"saved_at": pd.Timestamp.now(tz="America/New_York").tz_localize(None), "data": data}, f)
        os.replace(tmp, _file(name))
    except OSError:
        pass                                     # read-only filesystem (some cloud hosts): just skip caching


def load(name: str, max_age_days: int = MAX_AGE_DAYS) -> tuple[Any, pd.Timestamp | None]:
    p = _file(name)
    try:
        with open(p, "rb") as f:
            blob = pickle.load(f)
    except (OSError, pickle.UnpicklingError, EOFError, AttributeError, ImportError):
        return None, None
    ts = blob.get("saved_at")
    if ts is None or (pd.Timestamp.now(tz="America/New_York").tz_localize(None) - ts).days > max_age_days:
        return None, None
    return blob.get("data"), ts


def stale_note(ts: pd.Timestamp) -> str:
    return f"{STALE_PREFIX} {ts:%Y-%m-%d %H:%M}"


def is_stale(warnings: list[str]) -> str | None:
    return next((w for w in warnings if w.startswith(STALE_PREFIX)), None)


def guard(name: str, data: Any, warnings: list[str], validate: Callable[[Any], None],
          post: Callable[[Any], Any] | None = None) -> tuple[Any, list[str]]:
    """Validate fresh data; save it if good; otherwise fall back to the last good copy. Returns (data, warnings)."""
    problem = None
    if data is not None:
        try:
            validate(data)
            save(name, data)
            return data, warnings
        except SchemaError as e:
            problem = f"{name}: schema check failed - {e}"
    warns = list(warnings) + ([problem] if problem else [])
    if os.environ.get("MT_NO_LKG") == "1":      # check_sources.py: test the live source only, never the cache
        return None, warns
    cached, ts = load(name)
    if cached is not None:
        return (post(cached) if post else cached), warns + [stale_note(ts)]
    return None, warns
