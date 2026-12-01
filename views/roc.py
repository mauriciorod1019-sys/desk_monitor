"""Trend Reset (ROC) scanner page."""
from __future__ import annotations

from ui import *  # noqa: F401,F403
from analytics import journal as jr, roc

STATUS_COLOR = {"SETUP": BULL, "WATCH": STATUS["warning"], "UPTREND": INFO, "NO TREND": "#8a8984"}


def render(demo: bool, embedded: bool = False) -> None:
    if not embedded:
      page_header("Trend Reset (ROC)", "Rate of change = % performance over the last 50 sessions, rolling. Only trade names "
                "above a <b>rising</b> 200-day average. The setup: ROC was strongly positive and has <b>reset close to "
                "0</b> - the stock consolidated sideways while the uptrend held. That's the spot to get on for the next "
                "~3-month leg.", demo)
    explain("roc")
    c1, c2, c3, c4 = st.columns([1.4, 1, 1, 1.4])
    groups = c1.multiselect("Universe", list(config.ROC_UNIVERSE), default=list(config.ROC_UNIVERSE), key="roc_groups")
    peak_min = c2.slider("ROC was at least (%)", 5, 40, int(config.ROC_PEAK_MIN), key="roc_peak",
                         help=f"Max 50d ROC over the prior {config.ROC_PEAK_LOOKBACK} sessions")
    band = c3.slider("Reset band ± (%)", 1.0, 8.0, float(config.ROC_RESET_BAND), 0.5, key="roc_band")
    extra = c4.text_input("Add tickers", "", placeholder="e.g. PLTR, ANET", key="roc_extra")
    tickers = list(dict.fromkeys([t for g in groups for t in config.ROC_UNIVERSE[g]] +
                                 [x.strip().upper() for x in extra.split(",") if x.strip()]))
    if not tickers:
        st.info("Pick at least one universe.")
        return
    res = dl.fetch_daily_ohlcv(tuple(tickers), period="10y", demo=demo)
    daily = res.data or {}
    sc = roc.scan(daily, peak_min, band)
    if sc.empty:
        st.error("Not enough price history to scan.")
        show_warnings(res.warnings)
        return

    n = sc["status"].value_counts()
    kpi_row([kpi("Setups now", f"{n.get('SETUP', 0)}", "ROC reset near 0 inside a rising uptrend", BULL),
             kpi("Watchlist", f"{n.get('WATCH', 0)}", "uptrend, ROC cooling toward 0", STATUS["warning"]),
             kpi("In uptrend", f"{n.get('UPTREND', 0) + n.get('SETUP', 0) + n.get('WATCH', 0)}/{len(sc)}",
                 "above a rising 200-day average", INFO),
             kpi("No trend", f"{n.get('NO TREND', 0)}", "below or flat 200-day - ignored")])

    show = sc if st.toggle("Show names without a valid trend", value=False, key="roc_all") else sc[sc["status"] != "NO TREND"]
    view = show.rename(columns={"ticker": "Ticker", "status": "Status", "price": "Price", "roc": "ROC 50d %",
                                "roc_peak": f"Peak ROC ({config.ROC_PEAK_LOOKBACK}d) %", "days_since_peak": "Days since peak",
                                "pct_above_200d": "% above 200d", "sma200_slope": "200d slope %/mo",
                                "roc_5d_chg": "ROC 5d chg"})
    st.dataframe(view.style.format({"Price": "{:,.2f}", "ROC 50d %": "{:+.1f}", f"Peak ROC ({config.ROC_PEAK_LOOKBACK}d) %": "{:+.1f}",
                                    "Days since peak": "{:.0f}", "% above 200d": "{:+.1f}", "200d slope %/mo": "{:+.2f}",
                                    "ROC 5d chg": "{:+.1f}"}, na_rep="-")
                 .map(lambda v: f"color:{STATUS_COLOR.get(v, config.TEXT)};font-weight:700", subset=["Status"]),
                 hide_index=True, height=min(38 + 35 * len(view), 520), **WIDE)

    # ---------------- chart for one name
    pick = st.selectbox("Chart", list(show["ticker"]), key="roc_pick")
    d = daily[pick]
    ind = roc.indicators(d["Close"])
    ev = roc.events(d["Close"], peak_min, band)
    w = ind.iloc[-504:]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=w.index, y=w["close"], name="Price", line=dict(width=2, color=S[0])))
    fig.add_trace(go.Scatter(x=w.index, y=w["sma50"], name="50-day avg", line=dict(width=1.5, color=S[3])))
    fig.add_trace(go.Scatter(x=w.index, y=w["sma200"], name="200-day avg", line=dict(width=2, color=S[1])))
    evw = ev[ev["date"] >= w.index[0]] if not ev.empty else ev
    if not evw.empty:
        fig.add_trace(go.Scatter(x=evw["date"], y=evw["price"], mode="markers", name="Reset signal",
                                 marker=dict(size=11, color=BULL, symbol="triangle-up", line=dict(color="#111", width=1)),
                                 hovertemplate="%{x|%b %d %Y}: signal at %{y:,.2f}<extra></extra>"))
    st.plotly_chart(style(fig, 360, f"{pick}: price with 50- and 200-day averages (2 years)", None, "Price"), **WIDE)
    fig = go.Figure()
    fig.add_hrect(y0=-band, y1=band, fillcolor="rgba(31,184,102,0.12)", line_width=0)
    fig.add_hline(y=0, line_color="#8a8984", line_width=1)
    fig.add_hline(y=peak_min, line_color=STATUS["warning"], line_dash="dot", line_width=1,
                  annotation_text=f"peak threshold {peak_min}%", annotation_font_color=config.TEXT_MUTED)
    fig.add_trace(go.Scatter(x=w.index, y=w["roc"], name="ROC 50d", line=dict(width=2, color=S[2]),
                             hovertemplate="%{x|%b %d}: %{y:+.1f}%<extra></extra>"))
    st.plotly_chart(style(fig, 260, f"{pick}: 50-day rate of change (green band = reset zone ±{band}%)", None, "ROC (%)"), **WIDE)

    _fundamentals(pick, demo)

    # ---------------- does it work? historical study
    st.subheader("Does it work? 10-year history of this exact setup")
    per, pooled = roc.study(daily, peak_min, band)
    if not pooled.empty:
        all_base = per["base_avg"].mean()
        kpi_row([kpi("Signals tested", f"{len(pooled)}", f"{per['signals'].gt(0).sum()} names · no overlapping trades"),
                 kpi(f"Avg {config.ROC_HOLD_SESSIONS}-day return", f"{pooled['fwd_ret'].mean():+.1f}%",
                     f"vs {all_base:+.1f}% buying on any day", BULL if pooled['fwd_ret'].mean() > all_base else BEAR),
                 kpi("Hit rate", f"{(pooled['fwd_ret'] > 0).mean() * 100:.0f}%", f"vs {per['base_hit'].mean():.0f}% on any day"),
                 kpi("Median return", f"{pooled['fwd_ret'].median():+.1f}%", "half of signals did better"),
                 kpi("Avg worst drawdown", f"{pooled['max_drawdown'].mean():.1f}%", "deepest dip while holding", BEAR)])
        fig = go.Figure(go.Histogram(x=pooled["fwd_ret"], nbinsx=40, marker_color=S[0], opacity=0.85,
                                     hovertemplate="%{x:.0f}%: %{y} signals<extra></extra>"))
        fig.add_vline(x=0, line_color="#8a8984")
        fig.add_vline(x=pooled["fwd_ret"].mean(), line_color=BULL, annotation_text="setup avg",
                      annotation_font_color=config.TEXT)
        fig.add_vline(x=all_base, line_color=STATUS["warning"], line_dash="dot", annotation_text="any-day avg",
                      annotation_position="bottom right", annotation_font_color=config.TEXT_MUTED)
        st.plotly_chart(style(fig, 300, f"Distribution of {config.ROC_HOLD_SESSIONS}-session returns after a reset signal",
                              "Return (%)", "Signals", "closest"), **WIDE)
        with st.expander("By ticker"):
            st.dataframe(per.sort_values("avg_fwd", ascending=False).style.format(
                {"avg_fwd": "{:+.1f}%", "hit_rate": "{:.0f}%", "avg_mdd": "{:.1f}%", "base_avg": "{:+.1f}%",
                 "base_hit": "{:.0f}%"}, na_rep="-"), hide_index=True, **WIDE)
        st.caption("Read this before trusting it: these are large, liquid names that mostly survived and went up over the "
                   "decade (survivorship bias), there are no costs, and many signals cluster in the same market rallies. "
                   "Compare against the any-day baseline - the edge is the gap, not the raw return.")
    else:
        st.info("No completed historical signals with these settings - loosen the thresholds.")

    # ---------------- track live setups in the journal
    setups = sc[sc["status"] == "SETUP"]
    if not setups.empty:
        st.subheader("Track today's setups")
        st.caption(f"Logs each setup to your journal: entry = last close, stop = 200-day average (trend broken), "
                   f"target = 2R, held up to {config.ROC_HOLD_SESSIONS} sessions. Scored on the Performance page under 'ROC setups'.")
        if st.button(f"Log {len(setups)} setup(s) to the journal", type="primary", key="roc_log"):
            busy = jr.open_assets(demo, "roc")
            added = 0
            for _, r in setups.iterrows():
                if r["ticker"] in busy:
                    continue
                e, s_, t_ = roc.trade_levels(daily[r["ticker"]])
                jr.add(demo, {"source": "roc", "asset": r["ticker"], "ticker": r["ticker"], "direction": "LONG",
                              "confidence": round(min(100, 50 + r["roc_peak"])), "entry": e, "stop": s_, "target": t_,
                              "opened": daily[r["ticker"]].index[-1],
                              "rationale": f"ROC reset {r['roc']:+.1f}% after peak {r['roc_peak']:+.1f}%; "
                                           f"{r['pct_above_200d']:+.1f}% above rising 200d"})
                added += 1
            st.success(f"Logged {added} new setup(s)" + (f"; {len(setups) - added} already open." if added < len(setups) else "."))
    if res.warnings:
        with st.expander("Data warnings"):
            show_warnings(res.warnings)


def _fundamentals(ticker: str, demo: bool) -> None:
    """10-K fundamentals from SEC EDGAR for the charted name: is there a business reason behind the trend?"""
    if any(ch in ticker for ch in "^=-.") or ticker in ("SPY", "QQQ", "IWM", "XBI", "XLK", "SMH", "GLD", "TLT"):
        return
    res = dl.fetch_sec_facts(ticker, demo=demo)
    with st.expander(f"📄 {ticker} fundamentals from SEC filings (10-K)", expanded=False):
        if res.data is None or res.data.empty:
            st.caption("No SEC fundamentals for this ticker (foreign filer, ETF, or data unavailable).")
            show_warnings(res.warnings)
            return
        f = res.data
        items = []
        for col in ("Revenue", "Net income", "Diluted EPS"):
            if col in f and f[col].dropna().size >= 2:
                s = f[col].dropna()
                g = (s.iloc[-1] / s.iloc[-2] - 1) * 100 if s.iloc[-2] else np.nan
                v = f"${s.iloc[-1] / 1e9:,.1f}B" if col != "Diluted EPS" else f"${s.iloc[-1]:,.2f}"
                items.append(kpi(f"{col} FY{s.index[-1]}", v, f"{g:+.0f}% vs prior year" if np.isfinite(g) else "",
                                 BULL if g > 0 else BEAR))
        if "Revenue" in f and "Net income" in f:
            m = (f["Net income"] / f["Revenue"] * 100).dropna()
            if len(m):
                items.append(kpi("Net margin", f"{m.iloc[-1]:.1f}%", f"was {m.iloc[0]:.1f}% in FY{m.index[0]}"))
        if items:
            kpi_row(items, len(items))
        cols = [c for c in ("Revenue", "Net income", "Operating income") if c in f]
        fig = go.Figure()
        for i, c in enumerate(cols):
            fig.add_trace(go.Bar(x=[str(y) for y in f.index], y=f[c] / 1e9, name=c, marker_color=S[i],
                                 hovertemplate="FY%{x}: $%{y:,.2f}B<extra>" + c + "</extra>"))
        fig.update_layout(barmode="group", bargap=0.25)
        st.plotly_chart(style(fig, 280, "Annual results (USD billions)", "Fiscal year", None, "closest"), **WIDE)
        tip("Best trend-reset setups have the business behind them: revenue and earnings rising. A price uptrend "
            "with shrinking revenue is just the multiple expanding - more fragile when the market turns.")
        if res.warnings:
            st.caption(" · ".join(res.warnings))
