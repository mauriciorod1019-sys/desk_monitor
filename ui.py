"""Shared UI: theme CSS, layout constants, chart styling and HTML building blocks."""
from __future__ import annotations

import os
import sys
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import ask
import config
import data_loader as dl
from analytics import briefing as br
from analytics import correlations as cor
from analytics import execution as ex
from analytics import volatility as vol

# Streamlit >= 1.50 sizes widgets with width="stretch"; older versions (e.g. Anaconda's) use use_container_width.
_ST_VERSION = tuple(int(p) for p in st.__version__.split(".")[:2] if p.isdigit())
WIDE = {"width": "stretch"} if _ST_VERSION >= (1, 50) else {"use_container_width": True}
S, STATUS = config.SERIES, config.STATUS
VERDICT_COLOR = {"RICH": STATUS["critical"], "CHEAP": STATUS["good"], "FAIR": "#8a8984"}


def inject_css() -> None:
    st.markdown(f"""
    <style>
      .block-container {{padding-top: 2.2rem; max-width: 1500px;}}
      div[data-testid="stMetric"] {{background:{config.SURFACE}; border:1px solid #2b2b29; border-radius:8px; padding:12px 16px;}}
      div[data-testid="stMetricLabel"] p {{color:{config.TEXT_MUTED}; font-size:0.78rem; letter-spacing:.01em;}}
      .badge {{display:inline-block; padding:4px 12px; border-radius:6px; font-weight:600; letter-spacing:.01em;}}
      .bcard {{background:{config.SURFACE}; border:1px solid #2b2b29; border-radius:12px; padding:16px 16px 8px; margin-bottom:16px;}}
      .bcard h4 {{font-size:0.74rem; font-weight:600; color:{config.TEXT_MUTED}; letter-spacing:.01em; margin:0 0 6px; padding:0;}}
      .brow {{display:grid; grid-template-columns:minmax(0,1.5fr) 84px minmax(0,1fr) minmax(0,1fr); gap:8px; align-items:center;
              padding:8px 0; border-top:1px solid #262624; font-variant-numeric:tabular-nums; font-size:0.92rem;}}
      .brow .lbl {{color:{config.TEXT};}} .brow .lvl {{text-align:right; font-weight:600;}} .brow .chg {{text-align:right; font-size:0.85rem;}}
      .brow .sub {{color:{config.TEXT_MUTED}; font-size:0.72rem; display:block;}}
      .up {{color:{config.UP_COLOR};}} .dn {{color:{config.DOWN_COLOR};}} .muted {{color:{config.TEXT_MUTED};}}
      .hero {{display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:12px; margin:6px 0 16px;}}
      .hero > div {{background:{config.SURFACE}; border:1px solid #2b2b29; border-radius:12px; padding:12px 16px;}}
      .hero .k {{font-size:0.72rem; color:{config.TEXT_MUTED}; letter-spacing:.01em;}}
      .hero .v {{font-size:1.45rem; font-weight:600; margin-top:2px;}} .hero .s {{font-size:0.8rem; color:{config.TEXT_MUTED};}}
      .news {{display:flex; gap:12px; padding:8px 0; border-top:1px solid #262624; align-items:flex-start;}}
      .news .n {{min-width:24px; height:24px; border-radius:6px; background:#262624; color:{config.TEXT_MUTED}; font-weight:600;
                 font-size:0.8rem; display:flex; align-items:center; justify-content:center;}}
      .news a {{color:{config.TEXT}; text-decoration:none; font-weight:500;}} .news a:hover {{text-decoration:underline;}}
      .chips {{display:flex; flex-wrap:wrap; gap:6px; padding:8px 0 6px; border-top:1px solid #262624;}}
      .chip {{padding:4px 8px; border-radius:6px; font-size:0.78rem; font-variant-numeric:tabular-nums;}}
      .desk-h {{font-size:0.8rem; color:{config.TEXT_MUTED}; letter-spacing:.01em; margin-bottom:-6px;}}
    </style>""", unsafe_allow_html=True)



# --------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------
def style(fig: go.Figure, height: int = 360, title: str | None = None, x: str | None = None,
          y: str | None = None, hover: str = "x unified") -> go.Figure:
    fig.update_layout(template="plotly_dark", height=height,
                      title=dict(text=title, font=dict(size=14), y=0.98, yanchor="top", x=0.01),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", hovermode=hover,
                      margin=dict(l=10, r=10, t=78 if title else 30, b=10), font=dict(color=config.TEXT, size=12),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, bgcolor="rgba(0,0,0,0)"),
                      hoverlabel=dict(bgcolor=config.SURFACE))
    fig.update_xaxes(title=x, showgrid=False, linecolor="#3a3a38")
    fig.update_yaxes(title=y, gridcolor=config.GRID, zeroline=False, linecolor="#3a3a38")
    return fig


def info_metric(col, label: str, value: str, note: str) -> None:
    """Metric whose delta is context, not a change: no arrow, neutral color."""
    ask.record(label, value, note)
    try:
        col.metric(label, value, note, delta_color="off", delta_arrow="off")
    except TypeError:       # older Streamlit without delta_arrow
        col.metric(label, value, note, delta_color="off")


def show_warnings(warns: list[str], where=st) -> None:
    for w in dict.fromkeys(warns):        # de-duplicate, keep order
        where.warning(w, icon=":material/warning:")


def diverging_cell(v: float, vmax: float = 1.0) -> str:
    """Blue (negative) -> neutral -> red (positive) cell shading, without matplotlib."""
    if not isinstance(v, (int, float)) or not np.isfinite(v):
        return ""
    t = max(-1.0, min(1.0, v / vmax))
    rgb = (42, 120, 214) if t < 0 else (227, 73, 72)
    return f"background-color: rgba({rgb[0]},{rgb[1]},{rgb[2]},{abs(t) * 0.75:.2f}); color: {config.TEXT}"


def badge(text: str, color: str) -> str:
    return f"<span class='badge' style='background:{color}22;border:1px solid {color};color:{color}'>{text}</span>"


def heatmap(m: pd.DataFrame, title: str, zmin=-1, zmax=1) -> go.Figure:
    fig = go.Figure(go.Heatmap(z=m.values, x=m.columns, y=m.index, zmin=zmin, zmax=zmax, colorscale=config.DIVERGING,
                               text=np.round(m.values, 2), texttemplate="%{text}", textfont=dict(size=10),
                               hovertemplate="%{y} vs %{x}: %{z:.2f}<extra></extra>", colorbar=dict(thickness=10)))
    fig.update_yaxes(autorange="reversed")
    return style(fig, 470, title, hover="closest")


@st.cache_data(ttl=300, show_spinner=False)
def front_straddle(ticker: str, expiry: str, demo: bool):
    r = dl.fetch_option_chain(ticker, expiry, demo=demo)
    if not r.ok:
        return None, r.warnings
    d = r.data
    q = vol.atm_straddle(ticker, d["calls"], d["puts"], d["spot"], expiry)
    return q, r.warnings + ([] if q else [f"{ticker} {expiry}: no usable ATM quotes, or this expiry has finished trading."])



# --------------------------------------------------------------------------------------
# Briefing rendering helpers
# --------------------------------------------------------------------------------------
def sparkline(values: list[float], up: bool, w: int = 84, h: int = 24) -> str:
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v)]
    if len(v) < 2:
        return ""
    lo, hi = v.min(), v.max()
    rng_ = hi - lo or 1.0
    xs = np.linspace(2, w - 4, len(v))
    ys = h - 3 - (v - lo) / rng_ * (h - 6)
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    col = config.UP_COLOR if up else config.DOWN_COLOR
    return (f"<svg width='{w}' height='{h}' viewBox='0 0 {w} {h}'><polyline points='{pts}' fill='none' stroke='{col}' "
            f"stroke-width='1.6' stroke-linejoin='round' stroke-linecap='round'/><circle cx='{xs[-1]:.1f}' "
            f"cy='{ys[-1]:.1f}' r='2.4' fill='{col}'/></svg>")


def quote_row(q, sub: str = "", old: bool = False) -> str:
    """One market. `old` fades a row whose price is from an earlier session than the rest of the page."""
    ask.record(q.label, br.fmt_level(q), f"{br.fmt_change(q)}, {br.dated_note(q)}")
    cls = "muted" if q.flat else "up" if q.up else "dn"
    sub_html = f"<span class='sub'>{sub}</span>" if sub else ""
    fade = " style='opacity:.55'" if old else ""
    return (f"<div class='brow'{fade}><div class='lbl'>{q.label}{sub_html}</div><div>{sparkline(q.spark, q.up)}</div>"
            f"<div class='lvl'>{br.fmt_level(q)}</div><div class='chg {cls}'>{br.fmt_change(q)}</div></div>")


def text_row(label: str, value: str, change: str = "", cls: str = "", sub: str = "") -> str:
    ask.record(label, value, f"{change} {sub}")
    sub_html = f"<span class='sub'>{sub}</span>" if sub else ""
    return (f"<div class='brow'><div class='lbl'>{label}{sub_html}</div><div></div><div class='lvl'>{value}</div>"
            f"<div class='chg {cls}'>{change}</div></div>")


def card(title: str, body: str) -> str:
    return f"<div class='bcard'><h4>{title}</h4>{body}</div>"


def stale_note(q, today: pd.Timestamp) -> str:
    d = (today.normalize() - pd.Timestamp(q.asof).normalize()).days
    return f"as of {pd.Timestamp(q.asof):%b %d}" if d >= 1 else ""


def ago(t) -> str:
    if t is None or pd.isna(t):
        return ""
    mins = (pd.Timestamp.now(tz="UTC") - pd.Timestamp(t)).total_seconds() / 60
    return f"{mins:.0f}m ago" if mins < 60 else f"{mins / 60:.0f}h ago" if mins < 1440 else f"{mins / 1440:.0f}d ago"


# ======================================================================================
# Terminal look & shared components
# ======================================================================================
TERMINAL_CSS = f"""
<style>
  .block-container {{padding-top: 3.2rem;}}
  section[data-testid="stSidebar"] {{background:#0d0e10; border-right:1px solid #1f2022;}}
  .tape {{position:fixed; top:0; left:0; right:0; height:34px; z-index:999990; background:#0b0c0e;
          border-bottom:1px solid #222326; overflow:hidden; white-space:nowrap;
          font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size:12.5px;}}
  .tape-inner {{display:inline-block; padding-left:100%; animation: tape-scroll 120s linear infinite; line-height:34px;}}
  .tape:hover .tape-inner {{animation-play-state: paused;}}
  .tape span.t {{margin-right:26px; color:{config.TEXT_MUTED};}} .tape b {{color:{config.TEXT}; font-weight:600; margin:0 4px;}}
  @keyframes tape-scroll {{ from {{transform: translateX(0);}} to {{transform: translateX(-100%);}} }}
  @media (prefers-reduced-motion: reduce) {{ .tape-inner {{animation:none; padding-left:12px;}} }}
  .ph {{display:flex; align-items:baseline; gap:14px; margin: 4px 0 2px;}}
  .ph h1 {{font-size:1.55rem !important; margin:0; padding:0;}} .ph .sub {{color:{config.TEXT_MUTED}; font-size:0.85rem;}}
  .phd {{color:{config.TEXT_MUTED}; font-size:0.88rem; margin: 0 0 14px; max-width: 980px;}}
  .opp {{background:{config.SURFACE}; border:1px solid #2b2b29; border-radius:12px; padding:16px; margin-bottom:12px;}}
  .opp.long {{border-left:2px solid {config.UP_COLOR};}} .opp.short {{border-left:2px solid {config.DOWN_COLOR};}}
  .opp .top {{display:flex; align-items:center; gap:10px; flex-wrap:wrap;}}
  .opp .asset {{font-size:1.15rem; font-weight:600; letter-spacing:.02em;}}
  .opp .pitch {{display:grid; grid-template-columns:104px 1fr; gap:8px; font-size:.82rem; padding:3px 0;
               border-top:1px dashed #2b2b29;}}
  .opp .pitch .pl {{color:{config.TEXT_MUTED}; font-size:.7rem; letter-spacing:.01em; 
                   padding-top:2px;}}
  .pill {{display:inline-block; padding:2px 8px; border-radius:5px; font-size:0.72rem; font-weight:600; letter-spacing:.01em;}}
  .conf {{margin-left:auto; font-size:1.35rem; font-weight:600; font-variant-numeric:tabular-nums;}}
  .lv {{display:flex; gap:18px; font-size:0.82rem; color:{config.TEXT_MUTED}; margin:6px 0; font-variant-numeric:tabular-nums;}}
  .lv b {{color:{config.TEXT};}}
  .why {{font-size:0.84rem; color:{config.TEXT}; margin:4px 0 0 0; padding-left:16px;}}
  .fbar {{display:grid; grid-template-columns:120px 1fr 44px; gap:8px; align-items:center; font-size:0.75rem;
          color:{config.TEXT_MUTED}; margin:2px 0;}}
  .fbar .track {{position:relative; height:6px; background:#262624; border-radius:3px;}}
  .fbar .fill {{position:absolute; top:0; height:6px; border-radius:3px;}}
  .kpi {{background:{config.SURFACE}; border:1px solid #2b2b29; border-radius:10px; padding:12px 14px;}}
  .kpi .k {{font-size:0.7rem; color:{config.TEXT_MUTED}; letter-spacing:.01em;}}
  .kpi .v {{font-size:1.5rem; font-weight:600; font-variant-numeric:tabular-nums; margin-top:2px;}}
  .kpi .s {{font-size:0.75rem; color:{config.TEXT_MUTED};}}
  .grid {{display:grid; gap:12px;}}
  .cotrow {{display:grid; grid-template-columns: 190px repeat(3, minmax(0,1fr)); gap:18px; align-items:center;
            padding:10px 0; border-top:1px solid #262624;}}
  .cotbar {{display:flex; height:7px; border-radius:4px; overflow:hidden; background:#262624;}}
  .cotlbl {{display:flex; justify-content:space-between; font-size:0.75rem; color:{config.TEXT_MUTED}; margin-top:4px;
            font-variant-numeric:tabular-nums;}}
  .tag {{display:inline-block; margin:3px 4px 0 0; padding:2px 7px; border-radius:5px; font-size:0.68rem; font-weight:600;}}
  .feed {{display:grid; grid-template-columns:62px 1fr; gap:12px; padding:9px 0; border-top:1px solid #262624;}}
  .feed .tm {{font-family: ui-monospace, Menlo, monospace; color:{config.TEXT_MUTED}; font-size:0.8rem;}}
  .feed a {{color:{config.TEXT}; text-decoration:none;}} .feed a:hover {{text-decoration:underline;}}
  .scn {{background:{config.SURFACE}; border:1px solid #2b2b29; border-radius:12px; padding:16px; margin-bottom:12px;}}
  .scn h5 {{margin:0 0 6px; font-size:1rem;}}
  .tipbox {{background:#2a78d614; border:1px solid #2a78d640; border-radius:8px; padding:8px 12px; font-size:0.86rem;
            margin-top:6px;}}
  .tipline {{color:{config.TEXT_MUTED}; font-size:0.8rem; margin:-4px 0 12px; max-width:980px;}}
  .crow {{display:grid; grid-template-columns:minmax(0,1fr) auto 66px; gap:10px; align-items:center; padding:7px 0;
          border-top:1px solid #262624; font-size:0.86rem; font-variant-numeric:tabular-nums;}}
  .crow .sub {{color:{config.TEXT_MUTED}; font-size:0.7rem; display:block;}} .crow .v {{text-align:right; font-weight:600;}}
  .prob {{display:grid; grid-template-columns:minmax(0,1.3fr) minmax(0,2fr) 56px; gap:10px; align-items:center;
          padding:8px 0; border-top:1px solid #262624; font-size:0.88rem; font-variant-numeric:tabular-nums;}}
  .prob .track {{height:8px; background:#262624; border-radius:4px; overflow:hidden;}}
  .prob .fill {{height:8px; border-radius:4px;}}
</style>
"""

BULL, BEAR, INFO = config.UP_COLOR, config.DOWN_COLOR, "#86b6ef"


def inject_terminal_css() -> None:
    st.markdown(TERMINAL_CSS, unsafe_allow_html=True)


def ticker_tape(demo: bool) -> None:
    res = dl.fetch_daily_ohlcv(tuple(t for t, _ in config.TAPE), period="3mo", demo=demo)
    from analytics import sessions
    today = pd.Timestamp.now(tz="America/New_York").tz_localize(None).normalize()
    items = []
    for t, label in config.TAPE:
        df = (res.data or {}).get(t)
        if df is None or df["Close"].dropna().size < 2:
            continue
        c = df["Close"].dropna()
        last, ch = c.iloc[-1], sessions.day_change(df["Close"])
        dec = 4 if last < 10 else 2
        cls = "muted" if pd.isna(ch) or round(ch, 2) == 0 else "up" if ch > 0 else "dn"
        day = "" if c.index[-1].normalize() >= today else f" <span class='muted'>{c.index[-1]:%b %d}</span>"
        items.append(f"<span class='t'>{label}<b>{last:,.{dec}f}</b><span class='{cls}'>"
                     f"{'n/a' if pd.isna(ch) else f'{ch:+.2f}%'}</span>{day}</span>")
    if items:
        html = "".join(items)
        import time
        delay = -(time.time() % 120)          # clock-based position: the tape doesn't jump back on live refreshes
        st.markdown(f"<div class='tape'><div class='tape-inner' style='animation-delay:{delay:.1f}s'>{html}{html}</div>"
                    "</div>", unsafe_allow_html=True)


def page_header(title: str, desc: str = "", demo: bool = False) -> None:
    now = pd.Timestamp.now(tz="America/New_York")
    st.markdown(f"<div class='ph'><h1>{title}</h1><span class='sub'>{now:%a %b %d · %H:%M} ET"
                f"{' · DEMO DATA' if demo else ''}</span>{feed_pill(demo)}</div>", unsafe_allow_html=True)
    if desc:
        st.markdown(f"<div class='phd'>{desc}</div>", unsafe_allow_html=True)


def feed_pill(demo: bool) -> str:
    """Header badge: which quote feed is serving prices right now (from the last live refresh)."""
    try:
        if not st.session_state.get("live", False):
            return ""
        src = st.session_state.get("live_sources", {})
    except Exception:
        return ""
    label, level = dl.feed_badge(src, demo)
    col = {"live": config.UP_COLOR, "delayed": STATUS["warning"], "demo": "#8a8984"}[level]
    tip_ = ("Real-time quotes from your Alpaca / Finnhub keys; everything else falls back to yfinance."
            if level == "live" else "Yahoo Finance quotes can lag by up to ~15 minutes for some exchanges. Add free "
            "Alpaca or Finnhub keys (see README) for real-time US equity/ETF prices." if level == "delayed"
            else "Demo mode: simulated ticks.")
    return (f"<span title='{tip_}' style='margin-left:12px;font-size:.78rem;color:{config.TEXT_MUTED}'>"
            f"<span style='color:{col}'>●</span> {label}</span>")


def kpi(k: str, v: str, s: str = "", color: str = "") -> str:
    ask.record(k, v, s)
    c = f" style='color:{color}'" if color else ""
    return f"<div class='kpi'><div class='k'>{k}</div><div class='v'{c}>{v}</div><div class='s'>{s}</div></div>"


def kpi_row(items: list[str], cols: int | None = None) -> None:
    n = cols or len(items)
    st.markdown(f"<div class='grid' style='grid-template-columns:repeat({n},minmax(0,1fr)); margin-bottom:16px'>"
                f"{''.join(items)}</div>", unsafe_allow_html=True)


def pill(text: str, color: str) -> str:
    return f"<span class='pill' style='background:{color}22; color:{color}; border:1px solid {color}55'>{text}</span>"


def mini_bars(values: list[float], w: int = 220, h: int = 44, highlight_last: bool = True) -> str:
    v = np.asarray([x for x in values if x is not None and np.isfinite(x)], dtype=float)
    if len(v) == 0:
        return ""
    m = max(abs(v).max(), 1e-9)
    has_neg = (v < 0).any()
    zero = h / 2 if has_neg else h - 2
    bw = w / len(v)
    out = []
    for i, x in enumerate(v):
        bh = abs(x) / m * (h / 2 - 2 if has_neg else h - 4)
        y = zero - bh if x >= 0 else zero
        col = BULL if x >= 0 else BEAR
        op = 1 if (highlight_last and i == len(v) - 1) else 0.55
        out.append(f"<rect x='{i * bw + 1:.1f}' y='{y:.1f}' width='{max(bw - 3, 1):.1f}' height='{max(bh, 1):.1f}' "
                   f"rx='2' fill='{col}' opacity='{op}'/>")
    return f"<svg width='{w}' height='{h}' viewBox='0 0 {w} {h}'>{''.join(out)}</svg>"


def factor_bar(label: str, v: float) -> str:
    pct = min(abs(v), 1) * 50
    left = 50 if v >= 0 else 50 - pct
    col = BULL if v >= 0 else BEAR
    return (f"<div class='fbar'><span>{label}</span><div class='track'><div style='position:absolute;left:50%;top:-2px;"
            f"width:1px;height:10px;background:#555'></div><div class='fill' style='left:{left}%;width:{pct}%;"
            f"background:{col}'></div></div><span style='text-align:right'>{v:+.2f}</span></div>")


def opp_card(s, show_factors: bool = True, status: str = "") -> str:
    from analytics.signals import FACTOR_LABELS
    long = s.direction == "LONG"
    col = BULL if long else BEAR
    dec = 4 if s.entry < 10 else 2
    from analytics import ideas
    idea = ideas.build(s)
    why = "".join(f"<li>{w}</li>" for w in s.rationale[:4])
    facs = "".join(factor_bar(FACTOR_LABELS[k], v) for k, v in s.components.items()) if show_factors else ""
    pitch = "".join(f"<div class='pitch'><span class='pl'>{k}</span><span>{v}</span></div>" for k, v in [
        ("Catalyst", idea["catalyst"]), ("Variant view", idea["variant"]), ("Expression", idea["expression"]),
        ("Invalidation", idea["invalidation"]), ("Key risk", idea["key_risk"])])
    return (f"<div class='opp {'long' if long else 'short'}'><div class='top'><span class='asset'>{s.asset}</span>"
            f"{pill(('▲ ' if long else '▼ ') + s.direction, col)} {pill('TRADE IDEA', '#8a8984')} {status}"
            f"<span class='conf' style='color:{col}' title='Engine confidence 50-100'>{s.confidence:.0f}</span></div>"
            f"<div class='lv'><span>Entry <b>{s.entry:,.{dec}f}</b></span><span>Target <b>{s.target:,.{dec}f}</b></span>"
            f"<span>Stop <b>{s.stop:,.{dec}f}</b></span><span>Risk/Reward <b>1:{idea['rr']:.1f}</b></span>"
            f"<span>ATR <b>{s.atr:,.{dec}f}</b></span></div>{pitch}<ul class='why'>{why}</ul>{facs}</div>")


# ======================================================================================
# Plain-English explainers
# ======================================================================================
def explain(slug: str, expanded: bool = False) -> None:
    """'How to read this page' expander, driven by learn.PAGES[slug]."""
    import learn
    p = learn.PAGES.get(slug)
    if not p:
        return
    with st.expander(":material/menu_book: How to read this page", expanded=expanded):
        st.markdown(p["what"])
        a, b = st.columns(2)
        with a:
            st.markdown("**Reading the numbers**\n" + "\n".join(f"- {x}" for x in p["read"]))
        with b:
            st.markdown("**What to watch**\n" + "\n".join(f"- {x}" for x in p["watch"]))
            st.markdown("**Research it further**\n" + "\n".join(f"- {x}" for x in p["research"]))
        if p.get("interview"):
            st.markdown(f"<div class='tipbox'><b>Say it in an interview (example):</b> {p['interview']}</div>",
                        unsafe_allow_html=True)


def cached_badge(warnings: list[str], where=st) -> None:
    """Visible badge when a loader fell back to its last-known-good copy (live source failed or changed layout)."""
    stale = [w for w in dict.fromkeys(warnings or []) if "Using cached data from" in w]
    if stale:
        where.markdown("".join(f"<span class='pill' style='background:#e0a03022;color:#e0a030;border:1px solid "
                               f"#e0a03055;margin:0 6px 6px 0;display:inline-block'>⏱ {w}</span>" for w in stale[:4]),
                       unsafe_allow_html=True)


def tip(text: str) -> None:
    """One-line contextual hint under a chart or table."""
    st.markdown(f"<div class='tipline'>{text}</div>", unsafe_allow_html=True)
