"""Seasonality heatmaps: average move by calendar month."""
from __future__ import annotations

from ui import *  # noqa: F401,F403
from analytics import seasonality as sea


def render(demo: bool, embedded: bool = False) -> None:
    if not embedded:
      page_header("Seasonality", "Each cell is the average return for that calendar month over the chosen window. Hover for "
                "the share of years the month finished higher. A record of the past, not a forecast - always check the "
                "sample size and hit rate.", demo)
    explain("seasonality")
    tip("Green = month historically up on average. Check the hit rate too: a big average driven by one crazy year is less reliable than a modest average that's positive 75% of the time.")
    a, b = st.columns([2, 1])
    group = a.radio("Universe", list(config.SEASONALITY), horizontal=True, key="sea_group")
    win = b.radio("Window", ["10 years", "20 years", "All history"], horizontal=True, key="sea_win")
    years = {"10 years": 10, "20 years": 20, "All history": None}[win]
    assets = config.SEASONALITY[group]
    res = dl.fetch_monthly(tuple(t for t, _ in assets.values()), demo=demo)
    if res.data is None or res.data.empty:
        st.error("No monthly history available.")
        show_warnings(res.warnings)
        return
    closes = {lbl: (res.data[t], inv) for lbl, (t, inv) in assets.items() if t in res.data}
    means, hits = sea.heatmap(closes, years)
    cur = pd.Timestamp.today().month
    txt = means.map(lambda v: f"{v:+.1f}" if np.isfinite(v) else "")
    custom = np.dstack([hits.values])
    m = np.nanmax(np.abs(means.values)) or 1
    fig = go.Figure(go.Heatmap(z=means.values, x=sea.MONTHS, y=means.index, zmid=0, zmin=-m, zmax=m,
                               colorscale=[[0, "#c0392b"], [0.5, "#1a1a19"], [1, "#199e70"]], text=txt.values,
                               texttemplate="%{text}", customdata=custom, xgap=3, ygap=3,
                               hovertemplate="%{y} · %{x}<br>avg %{z:+.2f}%<br>up in %{customdata[0]:.0f}% of years<extra></extra>",
                               colorbar=dict(thickness=10, title="avg %")))
    fig.add_shape(type="rect", x0=cur - 1.5, x1=cur - 0.5, y0=-0.5, y1=len(means) - 0.5, line=dict(color="#f0efec", width=1.5))
    fig.update_yaxes(autorange="reversed")
    st.plotly_chart(style(fig, 70 + 42 * len(means), f"Average monthly return (%) · {win} · current month outlined",
                          hover="closest"), **WIDE)

    pick = st.selectbox("Month-by-month detail", list(closes), key="sea_pick")
    s, inv = closes[pick]
    p = sea.profile(sea.monthly_returns(s, inv), years)
    fig = go.Figure(go.Bar(x=p.index, y=p["mean"], marker_color=[BULL if v >= 0 else BEAR for v in p["mean"]],
                           customdata=np.c_[p["hit_up"], p["n"]], text=[f"{h:.0f}% up" for h in p["hit_up"]],
                           textposition="outside",
                           hovertemplate="%{x}: avg %{y:+.2f}%<br>up %{customdata[0]:.0f}% of %{customdata[1]} years<extra></extra>"))
    fig.add_hline(y=0, line_color="#5a5955", line_width=1)
    st.plotly_chart(style(fig, 330, f"{pick}: average return by month · label = share of years up", None, "Avg return (%)",
                          "closest"), **WIDE)
    if res.warnings:
        with st.expander("Data warnings"):
            show_warnings(res.warnings)
