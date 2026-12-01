"""Performance: the scored journal - every call, win or lose."""
from __future__ import annotations

from ui import *  # noqa: F401,F403
import pipeline
from analytics import journal as jr


def render(demo: bool) -> None:
    page_header("Performance", "Every opportunity is tracked to its stop, its target, or 10 sessions - whichever comes "
                "first - and scored in R (1R = the amount risked). Nothing is cherry-picked: the good calls and the bad "
                "ones are all here.", demo)
    explain("performance")
    sigs, daily, _ = pipeline.signals(demo)
    pipeline.sync_journal(demo, sigs, daily)
    log = jr.load(demo)
    opts = ["Live engine", "Backtest", "ROC setups", "My calls", "All"]
    live_closed = int(((log["source"] == "engine") & (log["status"] != "open")).sum())
    live_open = int(((log["source"] == "engine") & (log["status"] == "open")).sum())
    src = st.radio("Track record", opts, horizontal=True, key="perf_src", index=0 if live_closed else 1,
                   help="Backtest = price-only factors replayed over the last ~2 years with no look-ahead.")
    sel = {"Live engine": ["engine"], "Backtest": ["backtest"], "ROC setups": ["roc"], "My calls": ["manual"],
           "All": ["engine", "backtest", "roc", "manual"]}[src]
    df = log[log["source"].isin(sel)]
    s = jr.stats(df)
    if src != "Live engine" and live_open:
        st.caption(f"Live engine: {live_open} open, {live_closed} closed so far - its record builds as calls hit stops/targets.")
    if s.get("n", 0) == 0:
        st.info("No closed trades yet for this view. Live calls close at their stop, target, or after 10 sessions.")
        return

    pf = s["profit_factor"]
    kpi_row([kpi("Directional accuracy", f"{s['directional_accuracy']:.1f}%", "ended in the called direction",
                 BULL if s["directional_accuracy"] >= 50 else BEAR),
             kpi("Profit factor", "∞" if not np.isfinite(pf) else f"{pf:.2f}", "gross R won ÷ gross R lost",
                 BULL if pf >= 1 else BEAR),
             kpi("Cumulative R", f"{s['cum_r']:+.1f}R", f"{s['n']} closed trades", BULL if s["cum_r"] >= 0 else BEAR),
             kpi("Realized R:R", f"{s['realized_rr']:.2f}x" if np.isfinite(s["realized_rr"]) else "-", "avg win ÷ avg loss"),
             kpi("Target hit rate", f"{s['win_rate']:.1f}%", "reached the 2R target", "#86b6ef")])
    kpi_row([kpi("Avg win", f"{s['avg_win']:+.2f}R", color=BULL), kpi("Avg loss", f"{s['avg_loss']:+.2f}R", color=BEAR),
             kpi("Target R:R", f"{s['target_rr']:.2f}"), kpi("Avg duration", f"{s['avg_days']:.1f} days")], 4)

    _rigor(df)

    best = jr.best_configs(df)
    if not best.empty:
        st.markdown(f"<div style='font-size:.72rem;letter-spacing:.1em;color:{config.TEXT_MUTED};margin-top:6px'>"
                    "MOST RELIABLE CONFIGURATIONS · asset × confidence bucket where the engine was most often right</div>",
                    unsafe_allow_html=True)
        kpi_row([kpi(r["asset"], f"{r['accuracy']:.0f}%", f"confidence {r['bucket']} · {r['n']} trades · {r['cum_r']:+.1f}R",
                     BULL if r["accuracy"] >= 50 else BEAR) for _, r in best.head(4).iterrows()], 4)

    eq = s["equity"]
    fig = go.Figure(go.Scatter(x=eq.index, y=eq.values, line=dict(width=2, color=BULL), fill="tozeroy",
                               fillcolor="rgba(31,184,102,0.10)", hovertemplate="%{x|%b %d %Y}: %{y:+.1f}R<extra></extra>"))
    fig.add_hline(y=0, line_color="#5a5955", line_width=1)
    st.plotly_chart(style(fig, 360, "Equity curve - cumulative R", None, "Cumulative R", "closest"), **WIDE)

    by = st.radio("Break down by", ["asset", "direction", "confidence"], horizontal=True, key="perf_by")
    c = df[df["status"].isin(["win", "loss", "expired"])].copy()
    if by == "confidence":
        c["confidence"] = pd.cut(c["confidence"], [0, 60, 70, 80, 90, 101], right=False,
                                 labels=["<60", "60-69", "70-79", "80-89", "90+"])
    g = c.groupby(by, observed=True)["r_multiple"].agg(trades="count", accuracy=lambda x: (x > 0).mean() * 100,
                                                       cum_r="sum", avg_r="mean").reset_index()
    st.dataframe(g.style.format({"accuracy": "{:.0f}%", "cum_r": "{:+.1f}", "avg_r": "{:+.2f}"}), hide_index=True, **WIDE)

    with st.expander("All trades"):
        cols = ["source", "asset", "direction", "confidence", "opened", "closed", "status", "entry", "stop", "target",
                "exit_price", "r_multiple", "rationale"]
        st.dataframe(df.sort_values("opened", ascending=False)[cols], hide_index=True, **WIDE)
        st.download_button("Download journal (.csv)", df[cols].to_csv(index=False), "journal.csv")
    st.caption("Win = target hit (+2R). Loss = stop hit (−1R; if stop and target trade the same day, the stop is assumed "
               f"first). Expired = closed at the 10th session's close ({config.ROC_HOLD_SESSIONS}th for ROC setups). Directional accuracy counts any trade that ended "
               "with positive R.")
    tip('Expectancy (average R per trade) is the number that matters. +0.2R over 50+ effective trades is a real edge; '
        'judge significance on N_eff, not the raw count - overlapping macro calls are not independent.')


def _rigor(df: pd.DataFrame) -> None:
    from analytics import scoring
    sc = scoring.scorecard(df)
    if not sc.get("n"):
        return
    b, e, k = sc["brier"], sc["expectancy"], sc["skill"]
    st.markdown(f"<div style='font-size:.72rem;letter-spacing:.1em;color:{config.TEXT_MUTED};margin-top:6px'>"
                "STATISTICAL HONESTY · calibration, payoff and a significance test that doesn't double-count "
                "overlapping calls</div>", unsafe_allow_html=True)
    be = e.get("breakeven_win_pct", np.nan)
    kpi_row([
        kpi("Brier score", f"{b['brier']:.3f}", f"vs 0.250 for always saying 50/50 · skill {b['skill']:+.0%}",
            BULL if b["skill"] > 0 else BEAR),
        kpi("Expectancy", f"{e['expectancy']:+.2f}R", f"per trade · median {e['median_r']:+.2f}R",
            BULL if e["expectancy"] > 0 else BEAR),
        kpi("Win % vs break-even", f"{e['win_pct']:.0f}%", f"break-even {be:.0f}% at this payoff" if np.isfinite(be)
            else "payoff undefined", BULL if np.isfinite(be) and e["win_pct"] > be else BEAR),
        kpi("Effective sample", f"{k['n_eff']:.1f}", f"of {k['n']} calls · {k['m']:.1f} overlap at once · "
            f"ρ {k['rho']:.2f} ({k['rho_source']})" if np.isfinite(k.get("rho", np.nan)) else f"of {k['n']} calls"),
        kpi("Luck check (p)", f"{k['p_adj']:.2f}", f"N_eff-adjusted · naive {k['p_naive']:.2f}",
            BULL if k["p_adj"] < 0.05 else "")], 5)
    a, c = st.columns([1, 1.25])
    with a:
        cal = sc["calibration"]
        if len(cal):
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=[0.5, 1], y=[0.5, 1], mode="lines", name="Perfectly calibrated",
                                     line=dict(color="#5a5955", dash="dot", width=1), hoverinfo="skip"))
            fig.add_trace(go.Scatter(x=cal["stated"], y=cal["actual"], mode="markers+text", name="Engine",
                                     text=[f"n={n}" for n in cal["n"]], textposition="top center",
                                     marker=dict(size=[8 + min(n, 40) / 2 for n in cal["n"]], color=S[0]),
                                     customdata=cal[["bucket", "n"]].to_numpy(),
                                     hovertemplate="confidence %{customdata[0]}<br>stated %{x:.0%} · actual %{y:.0%}"
                                                   "<br>%{customdata[1]} calls<extra></extra>"))
            fig.update_xaxes(tickformat=".0%", range=[0.45, 1.02])
            fig.update_yaxes(tickformat=".0%", range=[0, 1.05])
            st.plotly_chart(style(fig, 300, "Calibration: stated confidence vs how often right", "Stated",
                                  "Actually right", "closest"), **WIDE)
    with c:
        need = k.get("calls_needed", np.inf)
        rows = "".join(text_row(a_, b_, "", sub=c_) for a_, b_, c_ in [
            ("Brier", f"{b['brier']:.3f}", "Mean of (confidence − outcome)². 0 = perfect, 0.25 = coin-flip forecaster. "
                                          + ("Overconfident: " if b["reliability"] > 0.03 else "Underconfident: "
                                             if b["reliability"] < -0.03 else "Well calibrated: ")
                                          + f"stated {b['avg_prob']:.0%} on average, right {b['hit_rate']:.0%}."),
            ("Expectancy", f"{e['expectancy']:+.2f}R", f"{e['win_pct']:.0f}% × {e['avg_win_r']:+.2f}R + "
                                                       f"{100 - e['win_pct']:.0f}% × {e['avg_loss_r']:+.2f}R. "
                                                       "This - not win rate - is what pays."),
            ("N_eff", f"{k['n_eff']:.1f}", f"Calls overlap in time and share macro drivers (one dollar view = several "
                                           f"FX calls), so {k['n']} calls carry the information of ~{k['n_eff']:.0f} "
                                           f"independent ones. Binding constraint: {k['method']}."),
            ("To prove skill", "∞" if not np.isfinite(need) else f"~{need:,.0f} calls",
             "Calls needed at this hit rate and overlap for p < 0.05.")])
        st.markdown(card("What these mean", rows), unsafe_allow_html=True)
