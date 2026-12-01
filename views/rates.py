"""Interest rates: central-bank table and what the market is pricing for the Fed."""
from __future__ import annotations

from ui import *  # noqa: F401,F403
import pipeline
from analytics import rates as rt


def render(demo: bool, embedded: bool = False) -> None:
    if not embedded:
      page_header("Interest rates", "Where each central bank stands and what markets are pricing. Fed meeting odds come "
                "from 30-day fed funds futures (the method behind CME FedWatch); the 2-year yield vs the policy rate "
                "shows the direction the market expects over two years.", demo)
    explain("rates")
    cb, w1 = pipeline.cb_table(demo)
    rows = ""
    for _, r in cb.iterrows():
        src = "live · FRED" if r["source"].startswith("FRED") else "maintained in config"
        when = "today" if r["days"] == 0 else f"in {r['days']} days" if r["days"] > 0 else "date passed - update config"
        rows += (f"<div class='brow' style='grid-template-columns:70px minmax(0,2fr) 90px minmax(0,1.3fr) minmax(0,1.4fr)'>"
                 f"<b>{r['code']}</b><span>{r['bank']}<span class='sub'>{r['ccy']} · {src}</span></span>"
                 f"<span class='lvl'>{r['rate']:.2f}%</span><span class='muted'>{r['last_move']}</span>"
                 f"<span style='text-align:right'>{r['next']:%a %b %d}<span class='sub'>{when}</span></span></div>")
    st.markdown(card("Central banks · policy rate · last move · next decision", rows), unsafe_allow_html=True)

    st.subheader("Federal Reserve: market-implied path")
    tip("Each fed funds future = 100 minus the expected average rate that month. 'Cut 70%' means the market prices about 70% of a 25bp cut - cross-check with the Prediction markets tab.")
    path, effr, w2 = pipeline.fed_path(demo)
    if not path.empty:
        cols = st.columns(min(3, len(path)))
        for col, (_, m) in zip(cols, path.head(3).iterrows()):
            c = BEAR if m["direction"] == "hike" else BULL
            label = f"{m['call']} {m['prob_move']:.0f}%" if m["call"] != "Hold" else f"Hold {100 - m['prob_move']:.0f}%"
            col.markdown(kpi(f"{m['meeting']:%b %d, %Y}", label,
                             f"{m['direction']} odds {m['prob_move']:.0f}% · implied {m['implied_rate']:.2f}% "
                             f"({m['cum_change_bp']:+.0f}bp vs today)", c if m["call"] != "Hold" else ""),
                         unsafe_allow_html=True)
        fig = go.Figure(go.Scatter(x=[pd.Timestamp.today()] + list(path["meeting"]), y=[effr] + list(path["implied_rate"]),
                                   mode="lines+markers", line=dict(width=2, color=S[0], shape="hv"), marker=dict(size=8),
                                   hovertemplate="%{x|%b %d %Y}: %{y:.3f}%<extra></extra>", name="Implied rate"))
        fig.add_hline(y=effr, line_dash="dot", line_color="#8a8984", annotation_text=f"EFFR today {effr:.2f}%",
                      annotation_font_color=config.TEXT_MUTED)
        st.plotly_chart(style(fig, 320, "Implied effective fed funds rate after each FOMC meeting", None, "Rate (%)",
                              "closest"), **WIDE)
        st.caption("Odds assume moves in 25bp steps. Per-meeting probability = implied change ÷ 25bp, capped at 100%.")

    fred = dl.fetch_fred(("DFEDTARU", "DGS2"), demo=demo)
    two = dl.fetch_daily_ohlcv(("2YY=F",), period="1y", demo=demo)
    F = fred.data or {}
    s2 = two.data["2YY=F"]["Close"].dropna() if two.data and "2YY=F" in two.data else None
    if s2 is None or len(s2) < 30:              # short futures history -> cash 2Y from FRED
        s2 = F.get("DGS2")
    if s2 is not None and "DFEDTARU" in F:
        g = rt.two_year_gap(s2, F["DFEDTARU"]).iloc[-252:]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=g.index, y=g["2Y"], name="2Y yield", line=dict(width=2, color=S[0])))
        fig.add_trace(go.Scatter(x=g.index, y=g["policy_mid"], name="Fed funds (mid of range)",
                                 line=dict(width=2, color="#8a8984", dash="dash", shape="hv")))
        last = g["gap_bp"].iloc[-1]
        st.plotly_chart(style(fig, 320, f"2Y yield vs policy rate · gap {last:+.0f}bp → market leans "
                                        f"{'hikes' if last > 15 else 'cuts' if last < -15 else 'on hold'} over 2 years",
                              None, "Rate (%)"), **WIDE)
    warns = w1 + w2 + fred.warnings + two.warnings
    if warns:
        with st.expander("Data warnings"):
            show_warnings(warns)
