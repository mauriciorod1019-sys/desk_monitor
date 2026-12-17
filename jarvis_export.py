"""Headless exports of the Morning Briefing and a market snapshot, for OpenJarvis.

Reuses the same data code as the Streamlit Morning Briefing page (data_loader, analytics.briefing,
views.briefing helpers). Nothing in the app changes; this only writes files.

    python jarvis_export.py briefing  [--out ~/JarvisNotes/briefings/latest.md]
    python jarvis_export.py snapshot  [--out ~/JarvisNotes/briefings/market.json]

Run with this project's venv:  .venv/bin/python jarvis_export.py briefing
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
logging.getLogger("streamlit").setLevel(logging.ERROR)
os.chdir(Path(__file__).resolve().parent)          # the app expects to run from the project folder
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import config  # noqa: E402
import data_loader as dl  # noqa: E402
from analytics import briefing as br  # noqa: E402
from analytics import rotation as rot  # noqa: E402

NOTES = Path.home() / "JarvisNotes" / "briefings"

# The eight headline numbers: (key, label, kind, decimals). Yields fall back the same way the app does.
SNAPSHOT = [
    ("^GSPC", "S&P 500", "price", 2),
    ("^IXIC", "Nasdaq Composite", "price", 2),
    ("2YY=F", "UST 2Y", "yield", 3),
    ("10Y=F", "UST 10Y", "yield", 3),
    ("DX-Y.NYB", "Dollar index (DXY)", "price", 2),
    ("USDJPY=X", "USD/JPY", "price", 2),
    ("GC=F", "Gold", "price", 1),
    ("CL=F", "WTI crude", "price", 2),
]


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)                                    # atomic: readers never see a half-written file


def _quote(key, label, kind, dec, px, fred):
    src = br._source(key, kind, px, fred)
    note = ""
    if src is None and key in config.FALLBACKS:
        fb_key, fb_kind = config.FALLBACKS[key]
        src, kind = br._source(fb_key, fb_kind, px, fred), fb_kind
        note = "fallback: " + ("FRED end-of-day" if fb_kind.startswith("fred") else fb_key)
    q = br.make_quote(key, label, kind, dec, src) if src is not None else None
    if q is not None:
        q.note = note
    return q


def snapshot() -> dict:
    keys = [k for k, *_ in SNAPSHOT] + [fb for fb, kind in config.FALLBACKS.values() if not kind.startswith("fred")]
    px = dl.fetch_daily_ohlcv(tuple(dict.fromkeys(keys)), period="3mo").data or {}
    fred = dl.fetch_fred(tuple(fb for fb, kind in config.FALLBACKS.values() if kind.startswith("fred"))).data or {}
    rows = []
    for key, label, kind, dec in SNAPSHOT:
        q = _quote(key, label, kind, dec, px, fred)
        if q is None:
            rows.append({"key": key, "label": label, "error": "no data"})
            continue
        rows.append({"key": key, "label": label, "last": round(q.last, dec), "change": round(q.change, 2),
                     "unit": q.unit, "asof": str(pd.Timestamp(q.asof).date()), "note": q.note})
    mv = dl.fetch_movers(5)
    movers = [{"symbol": m["symbol"], "name": m.get("long_name") or m.get("name") or "",
               "pct": round(float(m["pct"]), 2), "phase": m.get("phase", "")}
              for m in (mv.data or []) if np.isfinite(m.get("pct", np.nan))]
    return {"generated": pd.Timestamp.now(tz="America/New_York").isoformat(timespec="seconds"),
            "quotes": rows, "movers": movers, "warnings": (mv.warnings or [])[:5]}


def briefing() -> str:
    from views import briefing as vb                     # page helpers (imports streamlit, but renders nothing)
    from analytics import headlines as hl

    px_keys = [k for rows in config.BRIEFING_DESKS.values() for k, _, kind, _ in rows if not kind.startswith("fred")]
    px_keys += [fb for fb, kind in config.FALLBACKS.values() if not kind.startswith("fred")]
    px_keys += [t for a, b, _, _ in config.NOWCASTS.values() for t in (a, b)]
    fred_keys = [k for rows in config.BRIEFING_DESKS.values() for k, _, kind, _ in rows if kind.startswith("fred")]
    fred_keys += [fb for fb, kind in config.FALLBACKS.values() if kind.startswith("fred")] + ["DGS10", "DGS2"]
    b_px = dl.fetch_daily_ohlcv(tuple(dict.fromkeys(px_keys + list(config.SECTOR_ETFS) + list(rot.TICKERS))), period="3mo")
    b_fred = dl.fetch_fred(tuple(fred_keys + list(config.INFLATION_SERIES)))
    px, fred = b_px.data or {}, b_fred.data or {}
    quotes = br.desk_quotes(px, fred)
    infl, tone, events, sectors = br.inflation(fred), br.risk_tone(quotes), br.next_events(), br.sector_moves(px)
    by_key = {q.key: q for qs in quotes.values() for q in qs}

    b_news, b_movers = dl.fetch_headline_pool(), dl.fetch_movers(5)
    b_why = dl.fetch_mover_evidence(tuple((m["symbol"], m.get("long_name") or m.get("name") or "")
                                          for m in b_movers.data or []))
    movers = vb._with_catalysts(b_movers.data or [], b_why.data or {}, px)
    moves = {**{k: q.change for k, q in by_key.items() if q.unit == "%"}, **{t: p for t, _, p in sectors}}
    news = b_news.data or {}
    picks = hl.pick(news.get("stories") or [], pd.Timestamp.now(tz="UTC"), movers, news.get("lookup"), moves,
                    config.MACRO_EVENTS)
    text = br.script(picks, movers, quotes, infl, tone, events, sectors, fred)

    now = pd.Timestamp.now(tz="America/New_York")
    table = ["| Desk | Instrument | Last | Change |", "|---|---|---|---|"]
    for desk, qs in quotes.items():
        for q in qs:
            table.append(f"| {desk} | {q.label} | {br.fmt_level(q)} | {br.fmt_change(q)} |")
    warns = (b_px.warnings + b_fred.warnings + b_news.warnings + b_movers.warnings + b_why.warnings)[:8]
    md = [f"# Morning briefing · {now:%A %B %d, %Y} · generated {now:%I:%M %p} ET",
          "", "Source: Macro Terminal · Yahoo Finance, FRED, news feeds", "",
          "## Read-aloud script", "", text.strip(), "", "## Snapshot", "", *table, "", *rot.markdown(rot.rotation(px, config.SECTOR_ETFS))]
    if warns:
        md += ["", "## Data warnings", "", *[f"- {w}" for w in warns]]
    return "\n".join(md) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=["briefing", "snapshot"])
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    if a.what == "briefing":
        out = a.out or NOTES / "latest.md"
        _write(out, briefing())
    else:
        out = a.out or NOTES / "market.json"
        _write(out, json.dumps(snapshot(), indent=1))
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
