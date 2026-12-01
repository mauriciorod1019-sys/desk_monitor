"""Macro Terminal - Streamlit front-end.

    python -m streamlit run app.py              # live data
    python -m streamlit run app.py -- --demo    # synthetic data (offline)
"""
from __future__ import annotations

import os
import sys

import pandas as pd
import streamlit as st

import config

st.set_page_config(page_title=config.APP_NAME, page_icon="📈", layout="wide")

from ui import inject_css, inject_terminal_css, ticker_tape  # noqa: E402
from analytics import narrative  # noqa: E402
import inspector  # noqa: E402
import importlib  # noqa: E402
import navmap  # noqa: E402
import data_loader as dl  # noqa: E402

inject_css()
inject_terminal_css()

with st.sidebar:
    st.markdown(f"<div style='font-size:1.15rem;font-weight:700;letter-spacing:.22em;margin:4px 0 2px'>"
                f"{config.APP_NAME.upper()}</div>", unsafe_allow_html=True)
    mode = st.radio("Mode", navmap.MODES, horizontal=True, key="mode",
                    index=navmap.MODES.index(st.session_state.get("mode", navmap.saved_mode(config.DEFAULT_MODE))),
                    on_change=lambda: navmap.save_mode(st.session_state["mode"]),
                    help="Desk View = the market terminal only (use this in demos). Study Mode adds Today, Game Plan, "
                         "Interview Prep and Learn.")
    demo = st.toggle("Demo mode (synthetic data)", key="demo",
                     value=st.session_state.get("demo", "--demo" in sys.argv or os.environ.get("DESK_DEMO") == "1"))
    explain_mode = st.toggle("Explain mode", key="explain_mode",
                             help="Click anything on any page for a plain-English explanation. Shortcut: hold "
                                  "Option (Alt) and click - no need to switch this on.")
    st.caption("💡 Hold **⌥ Option** and click anything to have it explained.")
    tour_on = st.toggle("🎧 Audio tour", key="tour", value=st.session_state.get("tour", False),
                        help="A narrated, click-through walkthrough of the whole terminal. A player appears bottom-right: "
                             "press Play and it opens each page, highlights what it's talking about, and explains it "
                             "out loud. Live updates pause while it's on.")
    live = st.toggle("Live updates", key="live", value=st.session_state.get("live", True),
                     help="Market pages refresh on their own; numbers flash green when they tick up, red when they "
                          "tick down. Pages where you type (Today, Game Plan, Interview Prep, Learn) never auto-refresh.")
    if live:
        st.select_slider("Refresh every (seconds)", [15, 30, 60, 120], key="live_secs",
                         value=st.session_state.get("live_secs", config.LIVE_DEFAULT_SECONDS))
    live_status = st.empty()
    if st.button("Refresh data", key="refresh"):
        st.cache_data.clear()
    st.caption("AI narratives: " + ("on (Claude)" if narrative.ai_available() else "off - set ANTHROPIC_API_KEY"))


def page(module, title: str, icon: str, slug: str, default: bool = False):
    return st.Page(lambda: module.render(demo), title=title, icon=icon, url_path=slug, default=default)


PAGES = {g: [page(importlib.import_module(f"views.{m}"), t, i, u, default=(u == "briefing")) for m, t, i, u in items]
         for g, items in navmap.visible(mode).items()}

try:
    nav = st.navigation(PAGES, expanded=True)
except TypeError:            # older Streamlit without `expanded`
    nav = st.navigation(PAGES)
ticker_tape(demo)
inspector.mount(explain_mode)
import tour_player  # noqa: E402
tour_player.mount(tour_on)
slug = (getattr(nav, "url_path", "") or "briefing")
refreshing = live and slug not in config.LIVE_EXCLUDE_PAGES and not tour_on    # tour: keep the page still
nav.run()


def _status() -> None:
    last = st.session_state.get("live_last")
    when = f" · last tick {last:%H:%M:%S}" if last is not None else ""
    if not live:
        live_status.caption("○ Live updates off")
    elif not refreshing:
        live_status.caption("⏸ Paused on this page (you type here)" + when)
    else:
        now = pd.Timestamp.now(tz="America/New_York")
        closed = now.weekday() == 5 or (now.weekday() == 6 and now.hour < 18) or (now.weekday() == 4 and now.hour >= 17)
        feed, _lvl = dl.feed_badge(st.session_state.get("live_sources", {}), demo)
        live_status.markdown(f"<span style='color:#1fb866'>●</span> <b>LIVE</b> · every {st.session_state.get('live_secs', 30)}s"
                             f"{when}<br><span style='font-size:.75rem;color:#8a8984'>{feed}</span>" + ("<br><span style='font-size:.75rem;color:#8a8984'>Markets closed - futures "
                                         "reopen Sunday 6pm ET</span>" if closed and not demo else ""),
                             unsafe_allow_html=True)


_status()
if refreshing:
    _frag = getattr(st, "fragment", None) or getattr(st, "experimental_fragment", None)
    if _frag is not None:
        import time as _time
        _secs = st.session_state.get("live_secs", config.LIVE_DEFAULT_SECONDS)
        st.session_state["_full_run_at"] = _time.time()      # top-level code only runs on full reruns

        @_frag(run_every=_secs)
        def _tick():                                         # timer fires -> rerun the whole page with fresh quotes
            if _time.time() - st.session_state.get("_full_run_at", 0) >= _secs - 1:
                st.rerun()
        _tick()
