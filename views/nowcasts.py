"""Nowcasts (GDPNow, St. Louis Fed news index, Cleveland Fed inflation), financial stress (NFCI, STLFSI, VIX curve), and
market plumbing: NY Fed repo rates, Fed balance sheet / TGA / RRP liquidity, Treasury auctions, EIA crude stocks."""
from __future__ import annotations

from ui import *  # noqa: F401,F403


def _last(s: pd.Series | None):
    s = s.dropna() if s is not None else None
    return (float(s.iloc[-1]), float(s.iloc[-2]) if len(s) > 1 else np.nan, s.index[-1]) if s is not None and len(s) else None


def render(demo: bool) -> None:
    page_header("Nowcasts & Stress", "Where the economy is tracking before the official data comes out, and how stressed "
                "financial markets are right now.", demo)
    explain("nowcasts")
    fred = dl.fetch_fred(tuple(config.NOWCAST_FRED), demo=demo)
    F = fred.data or {}
    warns = list(fred.warnings)

    st.subheader("Growth & inflation nowcasts")
    items = []
    for sid, label in (("GDPNOW", "Atlanta Fed GDPNow"), ("STLENI", "St. Louis Fed news index")):
        x = _last(F.get(sid))
        if x:
            v, p, d = x
            items.append(kpi(label, f"{v:.1f}%", f"real GDP, annualized · Q{(d.month - 1) // 3 + 1} {d.year}"
                             + (f" · prev qtr {p:.1f}%" if np.isfinite(p) else ""), BULL if v >= 2 else BEAR if v < 1 else ""))
    cle = dl.fetch_cleveland_nowcast(demo=demo)
    cached_badge(cle.warnings)
    warns += cle.warnings
    C = cle.data or {}
    if "mom" in C and len(C["mom"]):
        r = C["mom"].iloc[0]
        items.append(kpi(f"Cleveland Fed · {r.iloc[0]}", f"{r['Core CPI']:.2f}% m/m", f"core CPI · headline {r['CPI']:.2f}%"
                         f" · core PCE {r.get('Core PCE', np.nan):.2f}%"))
    if "yoy" in C and len(C["yoy"]):
        r = C["yoy"].iloc[0]
        items.append(kpi("Cleveland Fed · YoY", f"{r['CPI']:.2f}%", f"CPI y/y · core {r['Core CPI']:.2f}%"))
    if items:
        kpi_row(items, len(items))
    tip("A core CPI nowcast of 0.2% m/m ≈ 2.4% annualized (on target-ish); 0.3%+ ≈ 3.6%+ (too hot for the Fed). Compare "
        "it with the consensus on the Briefing → Catalysts tab before the print.")
    if "GDPNOW" in F:
        g = F["GDPNOW"].dropna().iloc[-16:]
        fig = go.Figure(go.Bar(x=g.index, y=g.values, marker_color=[BULL if v >= 0 else BEAR for v in g.values],
                               hovertemplate="%{x|%b %Y}: %{y:.1f}%<extra></extra>"))
        st.plotly_chart(style(fig, 260, "GDPNow final estimate by quarter", None, "% annualized", "closest"), **WIDE)

    st.subheader("Financial stress")
    a, b = st.columns(2)
    for col, sid, label, note in ((a, "NFCI", "Chicago Fed NFCI", "below 0 = looser than average"),
                                  (b, "STLFSI4", "St. Louis Fed Financial Stress", "0 = normal; higher = more stress")):
        s = F.get(sid)
        if s is None or s.dropna().empty:
            col.info(f"{label} unavailable.")
            continue
        s = s.dropna().iloc[-260:]
        v = float(s.iloc[-1])
        col.markdown(kpi(label, f"{v:+.2f}", f"{note} · week of {s.index[-1]:%b %d}",
                         BEAR if v > 0 else BULL), unsafe_allow_html=True)
        fig = go.Figure(go.Scatter(x=s.index, y=s.values, line=dict(width=2, color=S[0]),
                                   hovertemplate="%{x|%b %d %Y}: %{y:.2f}<extra></extra>"))
        fig.add_hline(y=0, line_color="#5a5955", line_width=1)
        col.plotly_chart(style(fig, 220, None, None, None, "closest"), **WIDE)

    from views import plumbing
    plumbing.funding_panel(demo)
    plumbing.liquidity_panel(demo)
    plumbing.auctions_panel(demo)

    st.subheader("VIX futures curve")
    vx = dl.fetch_vx_curve(demo=demo)
    cached_badge(vx.warnings)
    warns += vx.warnings
    spot_r = dl.fetch_daily_ohlcv(("^VIX",), period="3mo", demo=demo)
    spot = float(spot_r.data["^VIX"]["Close"].dropna().iloc[-1]) if spot_r.data and "^VIX" in spot_r.data else None
    if vx.data is not None and len(vx.data) >= 2:
        d = vx.data
        x = (["Spot"] if spot else []) + [f"{c} ({e:%b %d})" for c, e in zip(d["contract"], d["expiry"])]
        y = ([spot] if spot else []) + list(d["price"])
        fig = go.Figure(go.Scatter(x=x, y=y, mode="lines+markers", line=dict(width=2, color=S[1]), marker=dict(size=8),
                                   hovertemplate="%{x}: %{y:.2f}<extra></extra>"))
        st.plotly_chart(style(fig, 280, "VIX spot and futures settlements", None, "VIX level", "closest"), **WIDE)
        f1, f2 = float(d["price"].iloc[0]), float(d["price"].iloc[1])
        slope = (f2 / f1 - 1) * 100
        state = "Contango (calm)" if slope > 0 else "Backwardation (stress)"
        items = [kpi("Front month", f"{f1:.2f}", d["contract"].iloc[0]),
                 kpi("2nd month", f"{f2:.2f}", d["contract"].iloc[1]),
                 kpi("Roll slope", f"{slope:+.1f}%", state, BULL if slope > 0 else BEAR)]
        if spot:
            items.append(kpi("Front vs spot", f"{(f1 / spot - 1) * 100:+.1f}%", f"spot VIX {spot:.2f}"))
        kpi_row(items, len(items))
        tip("Upward slope (contango) is normal - investors pay up for protection further out. When the front month "
            "trades ABOVE later months, fear is immediate: that's when hedges pay.")
    else:
        st.info("VIX futures settlements unavailable right now.")
    plumbing.crude_panel(demo)
    if warns:
        with st.expander("Data warnings"):
            show_warnings(warns)

