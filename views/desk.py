"""Desk Tools page: implied move, cross-asset regime, block execution and desk summary."""
from __future__ import annotations

from ui import *  # noqa: F401,F403


def render(demo: bool) -> None:
    page_header("Vol · Regime · Execution", "Implied vs realized moves, cross-asset correlation regimes, block execution "
                "costs and the desk summary.", demo)
    explain("desk")
    c1, c2 = st.columns([1, 2])
    basket_name = c1.selectbox("Basket", list(config.BASKETS), index=2)
    extra = c2.text_input("Add tickers (comma-separated)", "", placeholder="e.g. BIIB, ^FVX")
    tickers = list(dict.fromkeys(config.BASKETS[basket_name] + [t.strip().upper() for t in extra.split(",") if t.strip()]))
    load_list = tuple(dict.fromkeys(tickers + [config.RATES_TICKER]))

    daily_res = dl.fetch_daily_ohlcv(load_list, demo=demo)
    if not daily_res.ok:
        show_warnings(daily_res.warnings)
        st.error("No price data loaded. Wait for the rate limit to clear and Refresh, or switch on Demo mode.")
        return
    daily = daily_res.data
    closes = dl.close_panel(daily)
    tickers = [t for t in tickers if t in daily]
    rets = cor.daily_returns(closes)
    st.caption(f"Data as of {closes.index[-1]:%a %b %d, %Y} · RV {config.RV_SHORT}/{config.RV_LONG}d · "
               f"Corr {config.CORR_SHORT}/{config.CORR_LONG}d · Rate shock ±{config.TNX_SHOCK_BP:g}bp")
    if daily_res.warnings:
        with st.expander(f"{len(daily_res.warnings)} data warning(s)"):
            show_warnings(daily_res.warnings)

    tab_vol, tab_corr, tab_exec, tab_note = st.tabs(
        ["Catalyst & Implied Move", "Cross-Asset Regime", "Liquidity & Block Execution", "Desk Summary"])
    optionable = [t for t in tickers if t not in config.NO_OPTIONS]
    summary: dict = {}

    # --------------------------------------------------------------------------------------
    # 1. Catalyst & implied move
    # --------------------------------------------------------------------------------------
    with tab_vol:
        c1, c2 = st.columns([1, 1])
        tk = c1.selectbox("Ticker", optionable, index=optionable.index("XBI") if "XBI" in optionable else 0)
        exp_res = dl.fetch_option_expiries(tk, demo=demo)
        show_warnings(exp_res.warnings)
        expiries = exp_res.data or []
        expiry = c2.selectbox("Expiration", expiries, index=0, help="Defaults to the nearest expiry.") if expiries else None
        q, w = front_straddle(tk, expiry, demo) if expiry else (None, [])
        show_warnings(w)
        if q is None and expiry:
            st.error("Could not price an ATM straddle for this expiry - try the next expiration.")
        elif q is not None:
            show_warnings(q.warnings)
            a = vol.assess(q, closes[tk])
            summary["vol"] = (q, a)
            m = st.columns(4)
            m[0].metric("Spot", f"{q.spot:,.2f}")
            m[1].metric("ATM strikes (C / P)", f"{q.call_strike:g} / {q.put_strike:g}")
            info_metric(m[2], "ATM straddle", f"{q.straddle:,.2f}",
                        f"C {q.call_price:.2f} ({q.call_source}) + P {q.put_price:.2f} ({q.put_source})")
            info_metric(m[3], "Implied move", f"±{q.implied_move_pct:.2%}", f"to {q.expiry} · {q.dte_trading} trading day(s)")
            m = st.columns(4)
            m[0].metric("Implied vol (from straddle)", f"{a['iv']:.1%}")
            m[1].metric(f"Realized vol {config.RV_SHORT}d", f"{a['rv20']:.1%}")
            m[2].metric(f"Realized vol {config.RV_LONG}d", f"{a['rv60']:.1%}")
            m[3].metric("IV / RV (blended)", f"{a['blended_ratio']:.2f}x")

            st.markdown(f"Front-month vol looks {badge(a['verdict'], VERDICT_COLOR[a['verdict']])}", unsafe_allow_html=True)
            for line in a["rationale"]:
                st.markdown(f"- {line}")

            g1, g2 = st.columns(2)
            with g1:
                hm = a["horizon_moves"] * 100
                fig = go.Figure(go.Histogram(x=hm, nbinsx=50, marker_color=S[0], opacity=0.85, name=f"{q.dte_trading}d |move|",
                                             hovertemplate="|move| %{x:.2f}%: %{y} obs<extra></extra>"))
                fig.add_vline(x=q.implied_move_pct * 100, line_color=STATUS["warning"], line_width=2,
                              annotation_text=f"Implied ±{q.implied_move_pct:.2%}", annotation_font_color=config.TEXT)
                fig.add_vline(x=np.percentile(hm, config.EVENT_PCTILE), line_color=config.TEXT_MUTED, line_dash="dot",
                              annotation_text=f"p{config.EVENT_PCTILE}", annotation_position="bottom right",
                              annotation_font_color=config.TEXT_MUTED)
                st.plotly_chart(style(fig, 340, f"Realized {q.dte_trading}-day absolute moves, past ~2y vs implied",
                                      "Absolute move (%)", "Observations", "closest"), **WIDE)
            with g2:
                rv = pd.DataFrame({f"RV{config.RV_SHORT}": vol.realized_vol(closes[tk], config.RV_SHORT),
                                   f"RV{config.RV_LONG}": vol.realized_vol(closes[tk], config.RV_LONG)}).iloc[-252:] * 100
                fig = go.Figure()
                for i, c in enumerate(rv.columns):
                    fig.add_trace(go.Scatter(x=rv.index, y=rv[c], name=c, line=dict(width=2, color=S[i + 1]),
                                             hovertemplate="%{y:.1f}%"))
                fig.add_hline(y=a["iv"] * 100, line_color=STATUS["warning"], line_width=2,
                              annotation_text=f"Front IV {a['iv']:.1%}", annotation_font_color=config.TEXT)
                st.plotly_chart(style(fig, 340, "Realized vol (1y) vs current front-month implied", None,
                                      "Annualized vol (%)"), **WIDE)

            st.subheader("Implied-move term structure")
            tip('Implied move = what options say the stock moves by each expiry. A jump in the line around an earnings date shows how big a move the event is priced for.')
            qs = [front_straddle(tk, e, demo)[0] for e in expiries[:config.MAX_EXPIRIES_TERM]]
            tsd = vol.term_structure([x for x in qs if x is not None])
            if not tsd.empty:
                g1, g2 = st.columns(2)
                fig = go.Figure(go.Bar(x=tsd["expiry"], y=tsd["implied_move_pct"] * 100, marker_color=S[0],
                                       text=[f"±{v:.1%}" for v in tsd["implied_move_pct"]], textposition="outside",
                                       hovertemplate="%{x}: ±%{y:.2f}%<extra></extra>"))
                g1.plotly_chart(style(fig, 320, "Implied move to each expiry", "Expiry", "Implied move (%)", "closest"),
                                **WIDE)
                fig = go.Figure()
                fig.add_trace(go.Scatter(x=tsd["expiry"], y=tsd["implied_vol"] * 100, name="Implied vol (spot)",
                                         mode="lines+markers", line=dict(width=2, color=S[0]), marker=dict(size=8)))
                fig.add_trace(go.Scatter(x=tsd["expiry"], y=tsd["forward_vol"] * 100, name="Forward vol between expiries",
                                         mode="lines+markers", line=dict(width=2, color=S[1]), marker=dict(size=8)))
                g2.plotly_chart(style(fig, 320, "Vol term structure - a forward-vol spike flags the catalyst window",
                                      "Expiry", "Annualized vol (%)"), **WIDE)

        st.subheader("Basket scan: front-month rich / cheap")
        tip("RICH = options cost more than recent moves justify (sellers favored). CHEAP = options underprice how much the stock has been moving (buyers favored). It's a starting point, not a trade.")
        run_scan = demo or st.button("Scan basket option chains", help="One option-chain request per ticker.")
        if run_scan or st.session_state.get("scan_done"):
            st.session_state["scan_done"] = True
            rows, scan_w = [], []
            for t in optionable:
                er = dl.fetch_option_expiries(t, demo=demo)
                if not er.data:
                    scan_w += er.warnings
                    continue
                sq, sw = front_straddle(t, er.data[0], demo)
                scan_w += sw
                if sq is None:
                    continue
                sa = vol.assess(sq, closes[t])
                rows.append({"Ticker": t, "Expiry": sq.expiry, "DTE": sq.dte_trading, "Implied move": sq.implied_move_pct,
                             "IV": sa["iv"], "RV20": sa["rv20"], "RV60": sa["rv60"], "IV/RV": sa["blended_ratio"],
                             "Move pctile": sa["horizon_pctile"], "Verdict": sa["verdict"]})
            if rows:
                scan = pd.DataFrame(rows).sort_values("IV/RV", ascending=False)
                summary["scan"] = scan
                st.dataframe(scan.style.format({"Implied move": "±{:.2%}", "IV": "{:.1%}", "RV20": "{:.1%}", "RV60": "{:.1%}",
                                                "IV/RV": "{:.2f}x", "Move pctile": "{:.0f}"})
                             .map(lambda v: f"color:{VERDICT_COLOR.get(v, config.TEXT)};font-weight:600", subset=["Verdict"]),
                             hide_index=True, **WIDE)
            if scan_w:
                with st.expander(f"{len(set(scan_w))} scan warning(s)"):
                    show_warnings(scan_w)

    # --------------------------------------------------------------------------------------
    # 2. Cross-asset regime
    # --------------------------------------------------------------------------------------
    with tab_corr:
        summary["macro_regime"] = _macro_regime(demo)
        basket_rets = rets[[t for t in tickers if t in rets]]
        sb = cor.stock_bond_regime(rets)
        shifts = cor.regime_shifts(basket_rets)
        summary["regime"], summary["shifts"] = sb, shifts

        m = st.columns(4)
        if sb:
            m[0].metric("SPY/TLT corr 20d", f"{sb['corr20']:+.2f}")
            m[1].metric("SPY/TLT corr 60d", f"{sb['corr60']:+.2f}")
            m[2].markdown(f"<div class='desk-h'>Stock-bond regime</div><br>{badge(sb['label'], S[0])}", unsafe_allow_html=True)
        m[3].metric("Pairs with |Δcorr| ≥ " + f"{config.REGIME_SHIFT_THRESHOLD:.2f}", int(shifts["flag"].sum()) if not shifts.empty else 0)

        view = st.radio("Matrix", [f"{config.CORR_SHORT}d", f"{config.CORR_LONG}d", f"Shift ({config.CORR_SHORT}d − {config.CORR_LONG}d)"],
                        horizontal=True)
        c20, c60 = cor.corr_matrix(basket_rets, config.CORR_SHORT), cor.corr_matrix(basket_rets, config.CORR_LONG)
        g1, g2 = st.columns([1.35, 1])
        with g1:
            if view.startswith("Shift"):
                st.plotly_chart(heatmap(c20 - c60, "Correlation regime shift (short − long window)"), **WIDE)
            else:
                st.plotly_chart(heatmap(c20 if view.startswith(str(config.CORR_SHORT)) else c60,
                                        f"{view} correlation of daily returns (^TNX in bp changes)"), **WIDE)
        with g2:
            st.markdown("**Largest regime shifts**")
            top = shifts.head(10)
            st.dataframe(top[["pair", f"corr_{config.CORR_SHORT}d", f"corr_{config.CORR_LONG}d", "shift"]]
                         .style.format({f"corr_{config.CORR_SHORT}d": "{:+.2f}", f"corr_{config.CORR_LONG}d": "{:+.2f}", "shift": "{:+.2f}"})
                         .map(diverging_cell, subset=["shift"]),
                         hide_index=True, **WIDE, height=390)

        if not shifts.empty:
            pair = st.selectbox("Rolling correlation for pair", shifts["pair"].head(15))
            a_, b_ = pair.split(" / ")
            rp = cor.rolling_pair(basket_rets, a_, b_).iloc[-252:]
            fig = go.Figure()
            for i, c in enumerate(rp.columns):
                fig.add_trace(go.Scatter(x=rp.index, y=rp[c], name=f"{c} rolling", line=dict(width=2, color=S[i]),
                                         hovertemplate="%{y:+.2f}"))
            fig.add_hline(y=0, line_color="#5a5955", line_width=1)
            fig.update_yaxes(range=[-1, 1])
            st.plotly_chart(style(fig, 300, f"{pair}: rolling correlation (1y)", None, "Correlation"), **WIDE)

        st.subheader(f"Rate-shock days: 10Y moves of ±{config.TNX_SHOCK_BP:g}bp or more")
        tip("This answers 'what happens to my stocks when bonds sell off hard?'. Negative ret_per_+10bp = the asset falls when the 10Y jumps - rate-sensitive (long duration) like biotech and tech.")
        shock, meta = cor.rate_shock_study(rets[[t for t in tickers if t in rets] + ([config.RATES_TICKER] if config.RATES_TICKER not in tickers else [])])
        summary["shock"] = (shock, meta)
        if shock.empty:
            st.warning("^TNX data unavailable - rate-shock study skipped.", icon=":material/warning:")
        else:
            m = st.columns(4)
            m[0].metric("Yield-up shock days", meta["n_up"])
            m[1].metric("Yield-down shock days", meta["n_down"])
            m[2].metric("Sample days", meta["n_days"])
            info_metric(m[3], "Last 10Y move", f"{meta['last_move_bp']:+.1f} bp",
                        "SHOCK DAY" if abs(meta["last_move_bp"]) >= config.TNX_SHOCK_BP else "normal day")
            g1, g2 = st.columns([1.3, 1])
            with g1:
                fig = go.Figure()
                fig.add_trace(go.Bar(x=shock.index, y=shock["avg_yield_up"], name=f"10Y ≥ +{config.TNX_SHOCK_BP:g}bp",
                                     marker_color=S[7], hovertemplate="%{x}: %{y:+.2f}%<extra>yields up</extra>"))
                fig.add_trace(go.Bar(x=shock.index, y=shock["avg_yield_down"], name=f"10Y ≤ −{config.TNX_SHOCK_BP:g}bp",
                                     marker_color=S[0], hovertemplate="%{x}: %{y:+.2f}%<extra>yields down</extra>"))
                fig.update_layout(barmode="group", bargap=0.25, bargroupgap=0.08)
                st.plotly_chart(style(fig, 360, "Average daily return on rate-shock days", None, "Avg return (%)", "closest"),
                                **WIDE)
            with g2:
                st.dataframe(shock.style.format({c: "{:+.2f}" for c in ["avg_all_days", "avg_yield_up", "avg_yield_down", "ret_per_+10bp"]}
                                                | {"hit_up_%": "{:.0f}", "hit_down_%": "{:.0f}"}, na_rep="-"),
                             **WIDE, height=360)
            st.caption("hit_% = share of shock days the asset closed up. ret_per_+10bp = OLS slope of daily return on the 10Y "
                       "bp change, scaled to a +10bp move (empirical rate duration).")

    # --------------------------------------------------------------------------------------
    # 3. Liquidity & block execution
    # --------------------------------------------------------------------------------------
    with tab_exec:
        tradeable = [t for t in tickers if t not in config.NO_OPTIONS and daily[t]["Volume"].iloc[-20:].sum() > 0]
        c1, c2 = st.columns([1, 2])
        et = c1.selectbox("Ticker", tradeable, index=tradeable.index("XBI") if "XBI" in tradeable else 0, key="exec_t")
        bars_res = dl.fetch_intraday(et, demo=demo)
        show_warnings(bars_res.warnings)
        if bars_res.data is None or bars_res.data.empty:
            st.error("No intraday bars available - the execution estimator needs the 5-minute volume curve.")
        else:
            curve = ex.volume_curve(bars_res.data)
            d = daily[et]
            adv_sh, px = ex.adv(d), float(d["Close"].iloc[-1])
            sig = ex.daily_vol_bps(d)
            cs = ex.corwin_schultz_half_spread_bps(d)
            cs_txt = f" · Corwin-Schultz half-spread {cs:.1f} bp" if np.isfinite(cs) else ""
            c2.caption(f"Volume curve from {curve.attrs['n_sessions']} sessions of 5-minute bars · ADV({config.ADV_WINDOW}d) "
                       f"{adv_sh:,.0f} sh (${adv_sh * px / 1e6:,.0f}M) · daily σ {sig:.0f} bp{cs_txt}")

            g1, g2 = st.columns([1.4, 1])
            with g1:
                fig = go.Figure(go.Bar(
                    x=curve.index, y=curve["pct_of_day"] * 100, marker_color=S[0], name="Avg % of day",
                    error_y=dict(type="data", symmetric=False, color=config.TEXT_MUTED, thickness=1,
                                 array=(curve["pct_p75"] - curve["pct_of_day"]).clip(lower=0) * 100,
                                 arrayminus=(curve["pct_of_day"] - curve["pct_p25"]).clip(lower=0) * 100),
                    customdata=np.c_[curve["avg_volume"], curve["cum_pct"] * 100],
                    hovertemplate="%{x} ET<br>%{y:.1f}% of day (IQR bars)<br>avg %{customdata[0]:,.0f} sh"
                                  "<br>cumulative %{customdata[1]:.0f}%<extra></extra>"))
                st.plotly_chart(style(fig, 340, "Time-of-day volume curve (% of daily volume per 30-min bucket)",
                                      "Bucket start (ET)", "% of daily volume", "closest"), **WIDE)
            with g2:
                fig = go.Figure(go.Scatter(x=curve.index, y=curve["ret_sd_bps"], mode="lines+markers",
                                           line=dict(width=2, color=S[1]), marker=dict(size=8), name="5m return σ",
                                           hovertemplate="%{x}: %{y:.1f} bp<extra></extra>"))
                st.plotly_chart(style(fig, 340, "Intraday volatility by bucket (σ of 5m returns)", "Bucket start (ET)",
                                      "bp per 5 min", "closest"), **WIDE)

            st.subheader("Institutional block order estimator")
            tip("Trading 10% of a stock's daily volume costs much more than 1% - but not 10x more (square-root law). Spreading an order over more time cuts impact but adds the risk that price drifts away from you.")
            with st.form("block"):
                f = st.columns(6)
                mode = f[0].radio("Size in", ["Shares", "$ Notional"], horizontal=True)
                default_sh = int(round(adv_sh * 0.05, -2))
                size = f[1].number_input("Order size", min_value=1.0,
                                         value=float(default_sh if mode == "Shares" else round(default_sh * px, -3)), step=1000.0,
                                         format="%.0f")
                part = f[2].slider("Participation (% of bucket volume)", 1, 30, int(config.DEFAULT_PARTICIPATION * 100)) / 100
                start = f[3].selectbox("Start time (ET)", list(curve.index), index=0)
                hs = f[4].number_input("Half-spread (bp)", min_value=0.1,
                                       value=float(round(cs, 1)) if np.isfinite(cs) and cs < 50 else config.DEFAULT_HALF_SPREAD_BPS,
                                       step=0.1, help="Default: Corwin-Schultz estimate from daily highs/lows.")
                yk = f[5].number_input("Impact coefficient Y", min_value=0.1, max_value=2.0, value=config.IMPACT_COEFF, step=0.1)
                st.form_submit_button("Estimate execution", type="primary")
            shares = size if mode == "Shares" else size / px
            b = ex.estimate_block(shares, px, adv_sh, curve, sig, hs, part, start, yk)
            summary["exec"] = (et, b)
            show_warnings(b.warnings)

            m = st.columns(5)
            info_metric(m[0], "Order", f"{b.shares:,.0f} sh", f"${b.notional / 1e6:,.2f}M")
            m[1].metric("% of ADV", f"{b.pct_adv:.1%}")
            hrs = b.duration_minutes / 60
            info_metric(m[2], "Est. duration", f"{hrs:.1f} hrs", f"done {b.finish} ET")
            info_metric(m[3], "Expected cost", f"{b.total_cost_bps:.1f} bp", f"${b.total_cost_usd:,.0f}")
            info_metric(m[4], "Timing risk (1σ)", f"{b.timing_risk_bps:.0f} bp", f"${b.notional * b.timing_risk_bps / 1e4:,.0f}")

            g1, g2 = st.columns([1.6, 1])
            with g1:
                sch = b.schedule[b.schedule["filled"] > 0]
                fig = go.Figure()
                fig.add_trace(go.Bar(x=sch["label"], y=sch["filled"], name="Shares filled", marker_color=S[0],
                                     customdata=np.c_[sch["expected_mkt_volume"], sch["cum_pct"]],
                                     hovertemplate="%{x}<br>fill %{y:,.0f} sh<br>mkt vol %{customdata[0]:,.0f} sh"
                                                   "<br>cumulative %{customdata[1]:.0f}%<extra></extra>"))
                st.plotly_chart(style(fig, 330, f"POV schedule at {part:.0%} participation (shares per 30-min bucket)",
                                      "Session · bucket (ET)", "Shares", "closest"), **WIDE)
            with g2:
                cost = pd.DataFrame({"Component": ["Half-spread", "Square-root impact (daily formula)",
                                                   f"Intraday timing adj. (×{b.u_factor:.2f})", "Expected total",
                                                   "Timing risk (1σ, not in total)"],
                                     "bp": [b.half_spread_bps, b.impact_base_bps, b.impact_bps - b.impact_base_bps,
                                            b.total_cost_bps, b.timing_risk_bps]})
                cost["$"] = cost["bp"] * b.notional / 1e4
                st.dataframe(cost.style.format({"bp": "{:.1f}", "$": "${:,.0f}"}), hide_index=True, **WIDE)
                st.caption("Impact = Y·σ·√(Q/ADV) (square-root law), then scaled by where in the day you trade: the "
                           "open is more volatile and the U-shaped volume curve is thin midday, so the same shares "
                           "cost more there. ×1.00 = an average-bucket schedule.")
                st.markdown("**Liquidity bottlenecks** (thinnest buckets)")
                bn = b.bottlenecks.reset_index().rename(columns={"bucket": "Bucket", "pct_of_day": "% of day",
                                                                 "capacity_shares": "Capacity (sh)", "vs_peak": "vs peak"})
                st.dataframe(bn.style.format({"% of day": "{:.1%}", "Capacity (sh)": "{:,.0f}", "vs peak": "{:.0%}"}),
                             hide_index=True, **WIDE)
            st.caption("Impact = Y·σ_daily·√(Q/ADV) (square-root law). Timing risk = σ_daily·√(T/3), the 1σ price drift "
                       "while working a linear schedule over T sessions. Estimates are pre-trade and indicative.")

    # --------------------------------------------------------------------------------------
    # 4. Desk summary
    # --------------------------------------------------------------------------------------
    with tab_note:
        L = [f"## Desk color - {closes.index[-1]:%a %b %d, %Y}", ""]
        if demo:
            L += ["_Synthetic demo data - illustrative only._", ""]
        L.append("**Volatility**")
        if "vol" in summary:
            q, a = summary["vol"]
            L.append(f"- {q.ticker} {q.expiry} straddle prices ±{q.implied_move_pct:.2%} ({q.dte_trading}d); IV {a['iv']:.1%} vs "
                     f"RV20 {a['rv20']:.1%} → **{a['verdict']}** ({a['blended_ratio']:.2f}x).")
        if "scan" in summary and not summary["scan"].empty:
            sc = summary["scan"]
            hi, lo = sc.iloc[0], sc.iloc[-1]
            L.append(f"- Richest front-month vol in the basket: **{hi['Ticker']}** ({hi['IV/RV']:.2f}x IV/RV, ±{hi['Implied move']:.1%}); "
                     f"cheapest: **{lo['Ticker']}** ({lo['IV/RV']:.2f}x).")
        L += ["", "**Cross-asset regime**"]
        mr = summary.get("macro_regime")
        if mr:
            L.append(f"- 3-state model: **{mr['state']}** for {mr['days_in_state']} sessions; turbulence at the "
                     f"{mr['turb_pct']:.0f}th percentile, led by {', '.join(mr['drivers'][:2])}.")
        if summary.get("regime"):
            sb = summary["regime"]
            L.append(f"- Stock-bond correlation {sb['corr20']:+.2f} (20d) / {sb['corr60']:+.2f} (60d): {sb['label']}.")
        sh = summary.get("shifts")
        if sh is not None and not sh.empty:
            for _, r in sh.head(3).iterrows():
                L.append(f"- {r['pair']}: {r[f'corr_{config.CORR_LONG}d']:+.2f} → {r[f'corr_{config.CORR_SHORT}d']:+.2f} "
                         f"({r['shift']:+.2f}) {'**regime shift**' if r['flag'] else ''}")
        shock, meta = summary.get("shock", (pd.DataFrame(), {}))
        if not shock.empty:
            s_ = shock["ret_per_+10bp"].drop(index=[t for t in shock.index if t.startswith("^")]).dropna().sort_values()
            L.append(f"- Most rate-sensitive (per +10bp in the 10Y): **{s_.index[0]}** {s_.iloc[0]:+.2f}%; "
                     f"least: **{s_.index[-1]}** {s_.iloc[-1]:+.2f}%. Last 10Y move {meta['last_move_bp']:+.1f}bp.")
        L += ["", "**Execution**"]
        if "exec" in summary:
            et_, b = summary["exec"]
            L.append(f"- {et_}: {b.shares:,.0f} sh (${b.notional / 1e6:,.1f}M, {b.pct_adv:.1%} ADV) at {b.participation:.0%} POV "
                     f"≈ {b.duration_minutes / 60:.1f} trading hrs, est. cost {b.total_cost_bps:.1f}bp (${b.total_cost_usd:,.0f}), "
                     f"timing risk ±{b.timing_risk_bps:.0f}bp. Thinnest bucket: {b.bottlenecks.index[0]} ET.")
        L += ["", "**Trade idea (fill in)**", "- View:", "- Expression:", "- Risk / invalidation:", ""]
        note = "\n".join(L)
        st.markdown(note)
        st.download_button("Download desk note (.md)", note, file_name=f"desk_note_{closes.index[-1]:%Y-%m-%d}.md")


def _macro_regime(demo: bool) -> dict:
    """3-state Mahalanobis regime (Risk-On / Transitional / Risk-Off) from equities, VIX, 2s10s and HY credit."""
    from analytics import regime as rg
    px = dl.fetch_daily_ohlcv(("^GSPC", "^VIX"), period="3y", demo=demo)
    fr = dl.fetch_fred(("DGS2", "DGS10", "BAMLH0A0HYM2"), demo=demo)
    P, F = px.data or {}, fr.data or {}
    st.markdown("<div class='desk-h'>3-state macro regime</div>", unsafe_allow_html=True)
    if not ({"^GSPC", "^VIX"} <= set(P) and {"DGS2", "DGS10", "BAMLH0A0HYM2"} <= set(F)):
        st.info("Regime inputs unavailable right now.")
        show_warnings(px.warnings + fr.warnings)
        return {}
    X = rg.features(P["^GSPC"]["Close"], P["^VIX"]["Close"], F["DGS2"], F["DGS10"], F["BAMLH0A0HYM2"])
    r = rg.classify(X)
    s = rg.summary(r)
    if not s:
        st.info(f"Not enough overlapping history yet ({len(X)} days; need {rg.MIN_OBS}+).")
        return {}
    col = {rg.STATES[0]: BULL, rg.STATES[1]: STATUS["warning"], rg.STATES[2]: BEAR}
    names = {c: rg.FEATURES[c][0] for c in rg.FEATURES}
    kpi_row([kpi("Regime", s["state"], f"{s['days_in_state']} sessions in this state", col[s["state"]]),
             kpi("Turbulence (Mahalanobis d²)", f"{s['d2']:.1f}", f"{s['turb_pct']:.0f}th pct of χ²(4) · stress line "
                 f"{s['threshold_95']:.1f}", BEAR if s["turb_pct"] >= 95 else ""),
             kpi("Risk direction", f"{s['direction']:+.2f}", "+ = risk-on, − = risk-off (avg signed z)",
                 BULL if s["direction"] > 0.25 else BEAR if s["direction"] < -0.25 else ""),
             kpi("Main drivers", ", ".join(names[d].split(" ")[0] for d in s["drivers"][:2]),
                 " · ".join(f"{names[c].split(' ')[0]} z {s['z'][c]:+.1f}" for c in rg.FEATURES)),
             kpi("Method", "Mahalanobis" if s["method"] == "mahalanobis" else "Z-score fallback",
                 "rolling 1y covariance" if s["method"] == "mahalanobis" else "covariance ill-conditioned")], 5)
    rr = r.iloc[-504:]
    fig = go.Figure()
    for st_ in rg.STATES:
        m = rr["state"] == st_
        fig.add_trace(go.Scatter(x=rr.index[m], y=rr["d2"][m], mode="markers", name=st_,
                                 marker=dict(size=5, color=col[st_]),
                                 hovertemplate="%{x|%b %d %Y}: d² %{y:.1f}<extra>" + st_ + "</extra>"))
    fig.add_hline(y=s["threshold_95"], line_dash="dot", line_color="#8a8984",
                  annotation_text="95% turbulence line", annotation_position="top left")
    st.plotly_chart(style(fig, 280, "Turbulence over time, coloured by regime", None, "Mahalanobis d²", "closest"), **WIDE)
    sh = s["share_1y"]
    tip(f"Last year: {sh[rg.STATES[0]]:.0f}% risk-on, {sh[rg.STATES[1]]:.0f}% transitional, {sh[rg.STATES[2]]:.0f}% "
        "risk-off. Turbulence measures how UNUSUAL today's combination of moves is given how these markets normally "
        "co-move - stocks falling while credit tightens is odd even if both moves are small. Direction tells you which "
        "way. Uses only past data at each date (no look-ahead).")
    return s
