"""COT positioning: who holds the futures. Legacy, Traders in Financial Futures (TFF) and Disaggregated reports."""
from __future__ import annotations

from ui import *  # noqa: F401,F403
import pipeline
from analytics import cot as cotm


def _bar(long_pct: float, chg: float) -> str:
    if not np.isfinite(long_pct):
        return "<span class='muted'>-</span>"
    cc = "up" if chg >= 0 else "dn"
    return (f"<div><div class='cotbar'><div style='width:{long_pct:.1f}%;background:{BULL}'></div>"
            f"<div style='width:{100 - long_pct:.1f}%;background:{BEAR}'></div></div>"
            f"<div class='cotlbl'><span>{long_pct:.1f}% long</span><span class='{cc}'>{chg:+.1f}</span></div></div>")


def render(demo: bool) -> None:
    page_header("COT positioning", "Every Friday the CFTC publishes who holds futures, as of Tuesday. Each bar shows the "
                "share of a group's positions that are long (green) vs short (red); the number on the right is the "
                "weekly change in % long.", demo)
    explain("cot")
    report = st.radio("Report", list(cotm.REPORT_LABELS), horizontal=True, format_func=cotm.REPORT_LABELS.get,
                      key="cot_report")
    tip({"legacy": "Legacy splits everyone into speculators, hedgers and small traders - simple, and the longest history.",
         "tff": "TFF splits financial futures by WHO the trader is: leveraged funds (hedge funds) vs asset managers "
                "(real money) vs dealers (banks). Watch leveraged funds for crowding, asset managers for the slow trend.",
         "disagg": "Disaggregated splits commodities into managed money (speculators) vs producers and swap dealers "
                   "(hedgers). Managed-money extremes are the classic contrarian signal in oil, gold and copper."}[report])
    summ, raw, warns = pipeline.cot_summary(demo, report)
    if summ is None or summ.empty:
        st.error("CFTC data unavailable right now for this report.")
        show_warnings(warns)
        return
    groups = cotm.groups_in(raw, report)
    st.caption(f"Report as of Tuesday {pd.Timestamp(summ['date'].max()):%b %d, %Y}")
    cats = config.COT_REPORT_CATEGORIES[report]
    cat = st.radio("Category", ["All"] + cats, horizontal=True, key=f"cot_cat_{report}")
    grid = f"grid-template-columns: 190px repeat({len(groups)}, minmax(0,1fr))"
    hdr = (f"<div class='cotrow' style='{grid};border-top:none;font-size:.7rem;color:{config.TEXT_MUTED};"
           f"text-transform:uppercase;letter-spacing:.08em'><span>Market</span>"
           + "".join(f"<span title='{cotm.DESCRIPTIONS.get(g, '')}'>{g}</span>" for g in groups) + "</div>")
    body = ""
    for cat_name in cats:
        if cat != "All" and cat != cat_name:
            continue
        sel = [n for n in config.COT_MARKETS[cat_name] if n in set(summ["market"])]
        if not sel:
            continue
        body += f"<div style='margin-top:14px;font-size:.72rem;color:{config.TEXT_MUTED};letter-spacing:.1em'>{cat_name.upper()}</div>"
        for n in sel:
            r = summ[summ["market"] == n].iloc[0]
            tg = "".join(f"<span class='tag' style='background:{({'bull': BULL, 'bear': BEAR}.get(tone, INFO))}22;"
                         f"color:{({'bull': BULL, 'bear': BEAR}.get(tone, INFO))}'>{t}</span>" for t, tone in r["tags"])
            body += (f"<div class='cotrow' style='{grid}'><div><b>{n}</b><div>{tg}</div></div>"
                     + "".join(_bar(r[f"{g}_long_pct"], r[f"{g}_chg"]) for g in groups) + "</div>")
    st.markdown(card(f"Positioning by trader group · {cotm.REPORT_LABELS[report]}", hdr + body), unsafe_allow_html=True)

    st.subheader("History")
    mk = pipeline.cot_markets(report)
    pick = st.selectbox("Market", [n for n in mk if n in set(summ["market"])], key=f"cot_pick_{report}")
    h = cotm.history(raw, mk[pick], report)
    fig = go.Figure()
    for i, g in enumerate(h.columns):
        fig.add_trace(go.Scatter(x=h.index, y=h[g], name=g, line=dict(width=2, color=S[i]),
                                 hovertemplate="%{x|%b %d %Y}: %{y:+.1f}% of OI<extra>" + g + "</extra>"))
    fig.add_hline(y=0, line_color="#5a5955", line_width=1)
    st.plotly_chart(style(fig, 340, f"{pick}: net position (long − short) as % of open interest", None, "% of open interest"), **WIDE)
    r = summ[summ["market"] == pick].iloc[0]
    rows = "".join(text_row(g, f"{r[f'{g}_net_pctile']:.0f}th pct", f"{r[f'{g}_net_4w_chg']:+.1f} pts / 4w",
                            "up" if r[f"{g}_net_4w_chg"] >= 0 else "dn", sub=cotm.DESCRIPTIONS.get(g, ""))
                   for g in groups if np.isfinite(r.get(f"{g}_net_pctile", np.nan)))
    st.markdown(card(f"{pick}: how extreme is each group? (3-year percentile of net position)", rows), unsafe_allow_html=True)
    tip("95th+ percentile = the most long this group has been in 3 years (crowded). 5th or lower = most short. "
        "Extremes matter most when price stops moving in the crowd's favour.")
    if warns:
        with st.expander("Data warnings"):
            show_warnings(warns)
