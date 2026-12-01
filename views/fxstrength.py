"""Currency strength: 8 majors scored against each other."""
from __future__ import annotations

from ui import *  # noqa: F401,F403
import pipeline
from analytics import fx


def render(demo: bool, embedded: bool = False) -> None:
    if not embedded:
      page_header("Currency strength", "Each currency is compared with the other seven: its strength is the average move "
                "across its seven pairs. A currency can be on top without rising against every pair - it just does "
                "better than the others on average.", demo)
    explain("fx")
    sc, hourly, warns = pipeline.fx_strength(demo)
    if sc is None:
        st.error("No FX data available.")
        show_warnings(warns)
        return
    top, bot = sc.index[0], sc.index[-1]
    kpi_row([kpi("Strongest", top, f"{config.CCY_NAMES[top]} · score {sc.loc[top, 'score']:.0f}/100", "#86b6ef"),
             kpi("Weakest", bot, f"{config.CCY_NAMES[bot]} · score {sc.loc[bot, 'score']:.0f}/100", config.DOWN_COLOR),
             kpi("Widest gap", f"{top}/{bot}", f"{sc.loc[top, 'score'] - sc.loc[bot, 'score']:.0f} points between strongest and weakest")])

    paths = fx.strength_paths(hourly)
    rows = ""
    for i, (c, r) in enumerate(sc.iterrows(), 1):
        lab_col = {"STRONG": "#86b6ef", "WEAK": config.DOWN_COLOR, "NEUTRAL": "#8a8984"}[r["label"]]
        bar_w = r["score"]
        bar = (f"<div style='position:relative;height:6px;background:#262624;border-radius:3px'>"
               f"<div style='position:absolute;left:{max(bar_w - 4, 0)}%;width:8%;height:6px;border-radius:3px;"
               f"background:{lab_col}'></div></div>")
        cells = "".join(f"<div class='{'up' if r[h] >= 0 else 'dn'}' style='text-align:right'>{r[h]:+.2f}%</div>"
                        for h in fx.HORIZONS)
        sp = sparkline(paths[c].tolist(), paths[c].iloc[-1] >= 0, 110, 26) if c in paths else ""
        rows += (f"<div style='display:grid;grid-template-columns:28px 150px minmax(120px,1.4fr) 44px 80px repeat(4,70px) 120px;"
                 f"gap:10px;align-items:center;padding:9px 0;border-top:1px solid #262624;font-variant-numeric:tabular-nums'>"
                 f"<span class='muted'>{i}</span><span><b>{c}</b><span class='sub' style='display:block;color:{config.TEXT_MUTED};"
                 f"font-size:.72rem'>{r['name']}</span></span>{bar}<b style='color:{lab_col}'>{r['score']:.0f}</b>"
                 f"{pill(r['label'], lab_col)}{cells}<span>{sp}</span></div>")
    hdr = ("<div style='display:grid;grid-template-columns:28px 150px minmax(120px,1.4fr) 44px 80px repeat(4,70px) 120px;"
           f"gap:10px;font-size:.7rem;color:{config.TEXT_MUTED};text-transform:uppercase;letter-spacing:.08em'>"
           "<span>#</span><span>Currency</span><span>Composite score</span><span></span><span></span>"
           + "".join(f"<span style='text-align:right'>{h}</span>" for h in fx.HORIZONS) + "<span>5 days</span></div>")
    st.markdown(card("Ranking", hdr + rows), unsafe_allow_html=True)

    st.subheader("Pair strength matrix")
    tip('Read across a row: green cells = that currency is beating the column currency. The cleanest pair is usually the strongest row vs the weakest column.')
    gap, move = fx.pair_matrix(hourly, sc["score"])
    txt = [[("" if r == c else f"{gap.loc[r, c]:+.0f}<br><span style='font-size:10px'>{move.loc[r, c]:+.2f}%</span>")
            for c in gap.columns] for r in gap.index]
    fig = go.Figure(go.Heatmap(z=gap.values.astype(float), x=gap.columns, y=gap.index, zmin=-25, zmax=25,
                               colorscale=[[0, "#c0392b"], [0.5, "#1a1a19"], [1, "#2a78d6"]], text=txt,
                               texttemplate="%{text}", hovertemplate="%{y} vs %{x}: score gap %{z:+.0f}<extra></extra>",
                               colorbar=dict(thickness=10)))
    fig.update_yaxes(autorange="reversed")
    st.plotly_chart(style(fig, 460, "Row currency vs column currency: score gap (top) and actual 1-day move (bottom)",
                          hover="closest"), **WIDE)
    st.caption("Composite = weighted z-scores of the 1H/4H/1D/5D average moves (10/20/35/35%), mapped to 0-100. "
               "Blue cells: the row currency is stronger - the pair row/column has been rising.")
    warns += _reer(demo, sc)
    if warns:
        with st.expander("Data warnings"):
            show_warnings(warns)


def _reer(demo: bool, sc: pd.DataFrame) -> list[str]:
    """Spot momentum (the score above) vs real, trade-weighted valuation (BIS REER vs its 10-year average)."""
    from analytics import liquidity as lq
    st.subheader("Valuation: real effective exchange rates (BIS)")
    res = dl.fetch_bis_reer(demo=demo)
    cached_badge(res.warnings)
    if res.data is None or res.data.empty:
        st.info("BIS REER data unavailable right now.")
        return res.warnings
    v = lq.reer_valuation(res.data)
    if v.empty:
        return res.warnings
    quad = {(True, False): ("Momentum + value", BULL), (True, True): ("Strong but stretched", STATUS["warning"]),
            (False, False): ("Cheap, no momentum yet", "#86b6ef"), (False, True): ("Weak and expensive", BEAR)}
    rows = ""
    for _, r in v.iterrows():
        strong = sc.loc[r["ccy"], "score"] >= 50 if r["ccy"] in sc.index else None
        q, qc = quad.get((strong, r["z"] >= 0), ("-", "#8a8984")) if strong is not None else ("-", "#8a8984")
        cls = "up" if r["vs_avg_pct"] < 0 else "dn"            # below average = cheap (green), above = rich (red)
        rows += text_row(f"<b>{r['ccy']}</b> · {r['verdict']}", f"{r['vs_avg_pct']:+.1f}%",
                         f"z {r['z']:+.1f}", cls=cls,
                         sub=f"REER {r['reer']:.1f} (2020=100) · {r['chg_12m_pct']:+.1f}% in 12m · "
                             f"{r['pct']:.0f}th pct of 10y · momentum score "
                             f"{sc.loc[r['ccy'], 'score']:.0f} → <span style='color:{qc}'>{q}</span>"
                             if r["ccy"] in sc.index else f"REER {r['reer']:.1f}")
    a, b = st.columns([1.1, 1])
    with a:
        st.markdown(card(f"Real valuation vs 10-year average · as of {v['asof'].max():%b %Y}", rows),
                    unsafe_allow_html=True)
    with b:
        vv = v.sort_values("vs_avg_pct")
        fig = go.Figure(go.Bar(x=vv["vs_avg_pct"], y=vv["ccy"], orientation="h",
                               marker_color=[BEAR if x > 0 else BULL for x in vv["vs_avg_pct"]],
                               hovertemplate="%{y}: %{x:+.1f}% vs 10y average<extra></extra>"))
        fig.add_vline(x=0, line_color="#5a5955", line_width=1)
        st.plotly_chart(style(fig, 330, "% above (rich) / below (cheap) its 10-year real average", "%", None,
                              "closest"), **WIDE)
    tip("REER = the currency against a trade-weighted basket, adjusted for inflation differences. Far above its "
        "average = expensive in real terms (hurts exporters, mean-reversion risk); far below = cheap. It moves slowly "
        "and is monthly, so use it as the valuation backdrop to the momentum score above: momentum + value is the "
        "cleanest setup; strong-but-stretched is where reversals start.")
    return res.warnings
