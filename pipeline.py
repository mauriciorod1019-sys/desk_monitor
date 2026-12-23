"""Shared, cached data pipelines used by several pages."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

import config
import data_loader as dl
from analytics import cot, fx, journal as jr, rates, signals as sg, surprise as sp

COT_ALL = {k: v for g in config.COT_MARKETS.values() for k, v in g.items()}


def cb_table(demo: bool) -> tuple[pd.DataFrame, list[str]]:
    ids = tuple(f for *_, f in config.CENTRAL_BANKS if f)
    r = dl.fetch_fred(ids, demo=demo)
    cb = rates.central_bank_table(r.data or {})
    old = cb[cb["outdated"]]
    return cb, r.warnings + [f"{k.bank}: the {k.rate:.2f}% rate may be out of date. Its {k.next:%b %d} decision has passed; "
                             "update CENTRAL_BANKS in config.py." for k in old.itertuples()]


def fx_strength(demo: bool) -> tuple[pd.DataFrame | None, pd.DataFrame | None, list[str]]:
    r = dl.fetch_hourly(fx.pair_tickers(), demo=demo)
    if r.data is None or r.data.empty:
        return None, None, r.warnings
    return fx.strength(r.data), r.data, r.warnings


def cot_markets(report: str = "legacy") -> dict[str, str]:
    return {k: v for c in config.COT_REPORT_CATEGORIES[report] for k, v in config.COT_MARKETS[c].items()}


def cot_summary(demo: bool, report: str = "legacy") -> tuple[pd.DataFrame | None, pd.DataFrame | None, list[str]]:
    mk = cot_markets(report)
    r = dl.fetch_cot(tuple(mk.values()), demo=demo, report=report)
    if r.data is None:
        return None, None, r.warnings
    return cot.summarize(r.data, mk, report), r.data, r.warnings


def surprises(demo: bool, back: int = 1) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
    """Scored economic calendar (released events) + regional surprise index."""
    cal = dl.fetch_econ_calendar(10, demo=demo, back=back)
    sc = sp.score_calendar(cal.data) if cal.data is not None else pd.DataFrame()
    warns = list(cal.warnings)
    if len(sc) and sc["actual"].notna().sum() >= 10 and sc["expected"].isna().all():
        warns.append("Economic calendar: Yahoo is not publishing economists' forecasts, so there are no surprise scores and "
                     "the macro surprise factor is left out of trade ideas.")
    return sc, sp.region_index(sc), warns


def signal_universe_daily(demo: bool):
    return dl.fetch_daily_ohlcv(tuple(config.SIGNAL_UNIVERSE.values()), demo=demo)


def signals(demo: bool) -> tuple[list[sg.Signal], dict, list[str]]:
    """Current opportunities plus the inputs used (for display)."""
    warns = []
    d = signal_universe_daily(demo)
    warns += d.warnings
    m = dl.fetch_monthly(tuple(config.SIGNAL_UNIVERSE.values()), demo=demo)
    warns += m.warnings
    cs, _, w = cot_summary(demo)
    warns += w
    cb, w = cb_table(demo)
    warns += w
    fs, _, w = fx_strength(demo)
    warns += w
    _, sidx, w = surprises(demo)
    warns += w
    sigs = sg.generate(d.data or {}, m.data, cs, dict(zip(cb["ccy"], cb["rate"])),
                       fs["score"] if fs is not None else None, surprises=sp.by_currency(sidx))
    return sigs, d.data or {}, warns


def sync_journal(demo: bool, sigs: list[sg.Signal], daily: dict) -> int:
    """Score open trades, then log any new engine opportunity (one open trade per asset at a time)."""
    log = jr.load(demo)
    missing = tuple(sorted(set(log.loc[log["status"] == "open", "ticker"]) - set(daily)))
    if missing:                                   # e.g. ROC-scanner or manual trades outside the engine universe
        extra = dl.fetch_daily_ohlcv(missing, period="2y", demo=demo).data or {}
        daily = {**daily, **extra}
    jr.update_open(demo, daily)
    if not jr.has_backtest(demo) and daily:
        bt = sg.backtest(daily)
        if not bt.empty:
            jr.add_many(demo, bt)
    busy = jr.open_assets(demo, "engine")
    added = 0
    for s in sigs:
        if s.confidence >= config.SIGNAL_MIN_CONFIDENCE and s.asset not in busy:
            jr.add(demo, {"source": "engine", "asset": s.asset, "ticker": s.ticker, "direction": s.direction,
                          "confidence": s.confidence, "entry": s.entry, "stop": s.stop, "target": s.target,
                          "opened": s.asof, "rationale": s.rationale, "components": s.components})
            added += 1
    return added


def fed_path(demo: bool) -> tuple[pd.DataFrame, float | None, list[str]]:
    cons = rates.ff_contracts(12)
    px = dl.fetch_daily_ohlcv(tuple(t for t, _ in cons), period="1mo", demo=demo)
    prices = {t: float(df["Close"].dropna().iloc[-1]) for t, df in (px.data or {}).items() if not df["Close"].dropna().empty}
    f = dl.fetch_fred(("EFFR", "DFEDTARU"), demo=demo)
    effr, warns = None, []
    if f.data and "EFFR" in f.data:
        effr = float(f.data["EFFR"].dropna().iloc[-1])
    elif f.data and "DFEDTARU" in f.data:
        effr = float(f.data["DFEDTARU"].dropna().iloc[-1]) - 0.12
        warns = [f"The effective fed funds rate isn't available. Using {effr:.2f}%, estimated from the target range, so hike "
                 "and cut odds are approximate."]
    if effr is None or not prices:
        return pd.DataFrame(), effr, px.warnings + f.warnings + ["Fed funds futures unavailable - showing 2Y proxy only."]
    return rates.fed_path(prices, effr), effr, px.warnings + f.warnings + warns


def closes(demo: bool, tickers: tuple[str, ...], period: str = "3mo") -> tuple[dict[str, pd.Series], list[str]]:
    """Daily closes for Yahoo tickers and FRED series (IDs starting with DGS/DFEDTARU/BAML) in one dict."""
    fred_ids = tuple(t for t in tickers if t.startswith(("DGS", "DFEDTARU", "BAML", "DFF")))
    yahoo = tuple(t for t in tickers if t not in fred_ids)
    out, warns = {}, []
    if yahoo:
        r = dl.fetch_daily_ohlcv(yahoo, period=period, demo=demo)
        warns += r.warnings
        for t, df in (r.data or {}).items():
            s = df["Close"].dropna()
            out[t] = s / 10 if t in ("^TNX", "^TYX", "^FVX", "^IRX") and len(s) and s.median() > 20 else s
    if fred_ids:
        f = dl.fetch_fred(fred_ids, demo=demo)
        warns += f.warnings
        out.update({k: v.dropna() for k, v in (f.data or {}).items()})
    return out, warns


def gather_feed(demo: bool, interest: dict, custom: tuple[str, ...], liked_sources: tuple[str, ...],
                budget: int = 18) -> tuple[list[dict], list[str]]:
    """Collect candidate items live. Apple allows ~20 searches/minute, so each refresh spends a budget of podcast
    calls on your highest-interest arenas first (results are cached for 6 hours)."""
    from content_sources import ARENAS
    from analytics.recommender import tag_arena
    items, warns, calls = {}, [], 0
    if demo:
        from demo_data import content_items
        return content_items(), []
    order = sorted((a for a in ARENAS if interest.get(a, 0) > 0), key=lambda a: -interest.get(a, 0))
    jobs = []
    for t in custom:                                            # your own topics first
        jobs.append(("pod_search", t, "Your topics"))
    for src in liked_sources:                                   # shows/channels you've liked
        kind, _, sid = src.partition(":")
        jobs.append(("pod_show" if kind == "pod" else "yt_chan", sid, None))
    for a in order:
        lvl = interest[a]
        for q in ARENAS[a]["queries"][: (2 if lvl >= 4 else 1)]:
            jobs.append(("pod_search", q, a))
            if dl.youtube_key() and lvl >= 3:
                jobs.append(("yt_search", q, a))
        for name in ARENAS[a]["podcasts"][: (3 if lvl >= 4 else 1 if lvl >= 3 else 0)]:
            jobs.append(("pod_name", name, a))
        for h in ARENAS[a]["youtube"]:
            jobs.append(("yt_chan", h, a))
    for kind, key, arena in jobs:
        if kind.startswith("pod"):
            if calls >= budget:
                continue
            calls += 1
        try:
            if kind == "pod_search":
                r = dl.fetch_podcast_search(key, arena)
            elif kind == "pod_name":
                cid = dl.find_podcast_id(key)
                r = dl.fetch_podcast_show(cid, arena) if cid else dl.LoadResult([], [f"Podcast not found: {key}"])
            elif kind == "pod_show":
                r = dl.fetch_podcast_show(int(key), arena or "Markets & macro")
            elif kind == "yt_search":
                r = dl.fetch_youtube_search(key, arena)
            else:
                r = dl.fetch_youtube_channel(key, arena or "Markets & macro")
        except Exception as e:                                  # never let one source break the feed
            warns.append(f"{key}: {type(e).__name__}")
            continue
        warns += r.warnings
        for it in r.data or []:
            items.setdefault(it["id"], it)
    out = [{**it, "arena": tag_arena(it, ARENAS)} for it in items.values()]
    return out, warns[:8]
