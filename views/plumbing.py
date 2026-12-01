"""Shared 'market plumbing' panels: repo & funding (NY Fed), Fed balance sheet / TGA / RRP liquidity, Treasury
auction demand, and EIA crude inventories. Used on Nowcasts & Stress and Bonds & Credit."""
from __future__ import annotations

from ui import *  # noqa: F401,F403
from analytics import liquidity as lq


def _src_note(text: str) -> None:
    st.caption(text)


# ---------------------------------------------------------------- funding & repo
def funding_panel(demo: bool) -> None:
    from analytics import fixedincome as fi
    st.subheader("Funding & repo (NY Fed reference rates)")
    ny = dl.fetch_nyfed_rates(demo=demo)
    fr = dl.fetch_fred(("SOFR", "EFFR", "IORB"), demo=demo)
    cached_badge(ny.warnings + fr.warnings)
    F = fr.data or {}
    if ny.data:
        h = ny.data["history"]
        latest = ny.data["latest"]
        src = "NY Fed Markets API (official publisher, ~8am ET for the prior day)"
    elif {"SOFR", "EFFR"} <= set(F):                                    # fallback: FRED copies of the same rates
        h = pd.concat({"SOFR": F["SOFR"], "EFFR": F["EFFR"]}, axis=1).dropna()
        latest, src = pd.DataFrame(), "FRED (NY Fed unavailable - SOFR/EFFR only)"
    else:
        st.info("Funding rates unavailable right now.")
        show_warnings(ny.warnings + fr.warnings)
        return
    sp = lq.repo_spreads(h, F.get("IORB"))
    tiles = []
    for k in [c for c in ("SOFR", "TGCR", "BGCR", "EFFR", "OBFR") if c in h]:
        s = h[k].dropna()
        row = latest[latest["type"] == k] if len(latest) else pd.DataFrame()
        vol = f" · ${row['volume_bn'].iloc[0]:,.0f}bn" if len(row) and pd.notna(row["volume_bn"].iloc[0]) else ""
        tiles.append(kpi(k, f"{s.iloc[-1]:.2f}%", f"{(s.iloc[-1] - s.iloc[-2]) * 100:+.0f}bp 1d{vol} · {s.index[-1]:%b %d}"))
    kpi_row(tiles)
    tiles = []
    for col in [c for c in ("SOFR-EFFR", "TGCR-BGCR", "SOFR-IORB") if c in sp]:
        v = sp[col].dropna()
        if v.empty:
            continue
        med = v.iloc[-63:].median()
        flag = (col == "SOFR-IORB" and v.iloc[-1] >= 5) or (col == "SOFR-EFFR" and v.iloc[-1] - med >= 5) \
            or (col == "TGCR-BGCR" and v.iloc[-1] <= -3)
        tiles.append(kpi(col, f"{v.iloc[-1]:+.0f}bp", f"3m median {med:+.0f}bp · max {v.iloc[-63:].max():+.0f}bp",
                         BEAR if flag else ""))
    kpi_row(tiles)
    level, msg = fi.funding_flag(sp.rename(columns={}) if "SOFR-EFFR" in sp else pd.DataFrame())
    {"stress": st.error, "elevated": st.warning}.get(level, st.success)(msg)
    ff = sp.iloc[-260:]
    fig = go.Figure()
    for i, col in enumerate([c for c in ("SOFR-EFFR", "TGCR-BGCR", "SOFR-IORB") if c in ff]):
        fig.add_trace(go.Scatter(x=ff.index, y=ff[col], name=col, line=dict(width=2, color=S[i * 2]),
                                 hovertemplate="%{x|%b %d}: %{y:+.1f}bp<extra>" + col + "</extra>"))
    qe = ff.index[ff["quarter_end"]]
    if len(qe):
        top = float(ff.drop(columns="quarter_end").max().max())
        fig.add_trace(go.Scatter(x=qe, y=[top + 1] * len(qe), mode="markers", name="Quarter-end window",
                                 marker=dict(size=7, color="#8a8984", symbol="triangle-down"),
                                 hovertemplate="%{x|%b %d}: quarter-end window<extra></extra>"))
    fig.add_hline(y=0, line_color="#5a5955", line_width=1)
    st.plotly_chart(style(fig, 300, "Overnight funding spreads - 1 year", None, "bp"), **WIDE)
    tip("SOFR = cost of overnight cash against Treasuries (repo). TGCR = tri-party repo only; BGCR adds the "
        "dealer-cleared GCF segment, so TGCR−BGCR slipping more negative means dealer balance sheets are strained. "
        "SOFR above IORB (what the Fed pays on reserves) = cash is scarce. Quarter-end spikes are normal; spikes "
        "outside them are the warning.")
    _src_note(f"Source: {src}.")
    if ny.warnings or fr.warnings:
        with st.expander("Funding data warnings"):
            show_warnings(ny.warnings + fr.warnings)


# ---------------------------------------------------------------- liquidity
def liquidity_panel(demo: bool, compact: bool = False) -> None:
    st.subheader("Dollar liquidity: Fed balance sheet, Treasury cash and reverse repo" if not compact
                 else "Fed balance sheet & Treasury cash")
    fr = dl.fetch_fred(tuple(config.LIQUIDITY_FRED), demo=demo)
    tga = dl.fetch_tga(demo=demo)
    soma = dl.fetch_soma(demo=demo)
    warns = fr.warnings + tga.warnings + soma.warnings
    cached_badge(warns)
    F = fr.data or {}
    tiles = []
    so = lq.soma_runoff(soma.data) if soma.data is not None else {}
    if so:
        tiles.append(kpi("SOMA holdings", f"${so['total'] / 1e3:,.2f}tn",
                         f"{so['total_4w']:+,.0f}bn 4w · {so['total_13w']:+,.0f}bn 13w · {so['regime']}",
                         BEAR if so["total_4w"] < -10 else BULL if so["total_4w"] > 10 else ""))
    t = lq.tga_flow(tga.data) if tga.data is not None and len(tga.data) else {}
    if t:
        tiles.append(kpi("Treasury cash (TGA)", f"${t['last']:,.0f}bn",
                         f"{t['chg_1w']:+,.0f}bn 1w · {t['chg_1m']:+,.0f}bn 1m · {t['verdict']}",
                         BEAR if t["chg_1m"] > 50 else BULL if t["chg_1m"] < -50 else ""))
    if "RRPONTSYD" in F:
        r = F["RRPONTSYD"].dropna()
        tiles.append(kpi("ON reverse repo", f"${r.iloc[-1]:,.0f}bn", f"{lq.change(r, 30):+,.0f}bn 1m · as of {r.index[-1]:%b %d}"))
    if "WRESBAL" in F:
        w = F["WRESBAL"].dropna() / 1e3                              # FRED publishes WRESBAL in $ millions
        tiles.append(kpi("Bank reserves", f"${w.iloc[-1] / 1e3:,.2f}tn", f"{lq.change(w, 30):+,.0f}bn 1m · weekly",
                         BULL if lq.change(w, 30) > 0 else BEAR))
    net = None
    if {"WALCL", "RRPONTSYD"} <= set(F) and t:
        net = lq.net_liquidity(F["WALCL"], tga.data, F["RRPONTSYD"])
        if len(net):
            tiles.append(kpi("Net liquidity", f"${net['net'].iloc[-1] / 1e3:,.2f}tn",
                             f"{lq.change(net['net'], 30):+,.0f}bn 1m · Fed assets − TGA − RRP",
                             BULL if lq.change(net["net"], 30) > 0 else BEAR))
    if not tiles:
        st.info("Liquidity data unavailable right now.")
        show_warnings(warns)
        return
    kpi_row(tiles)
    if not compact:
        a, b = st.columns([1.4, 1])
        with a:
            if net is not None and len(net):
                n = net.iloc[-260:]
                n = n - n.iloc[0]                                  # change since the start of the window
                fig = go.Figure()
                for i, (col, name) in enumerate((("net", "Net liquidity"), ("fed_assets", "Fed assets"),
                                                 ("tga", "TGA (up = drain)"), ("rrp", "ON RRP (up = drain)"))):
                    fig.add_trace(go.Scatter(x=n.index, y=n[col], name=name, line=dict(width=2, color=S[i * 2]),
                                             hovertemplate="%{x|%b %d %Y}: %{y:+,.0f}bn<extra>" + name + "</extra>"))
                fig.add_hline(y=0, line_color="#5a5955", line_width=1)
                st.plotly_chart(style(fig, 300, f"Change since {n.index[0]:%b %Y} ($bn)", None, "$bn change"), **WIDE)
        with b:
            if soma.data is not None and len(soma.data):
                d = soma.data.iloc[-156:]
                fig = go.Figure()
                for i, (col, name) in enumerate((("treasuries", "Treasuries"), ("mbs_total", "Agency MBS"))):
                    if col in d:
                        fig.add_trace(go.Scatter(x=d.index, y=d[col], name=name, line=dict(width=2, color=S[i * 3]),
                                                 hovertemplate="%{x|%b %d %Y}: $%{y:,.0f}bn<extra>" + name + "</extra>"))
                st.plotly_chart(style(fig, 300, "SOMA portfolio - 3 years ($bn)", None, "$bn"), **WIDE)
    tip("Net liquidity = Fed assets − Treasury cash (TGA) − reverse repo: a desk shorthand for the cash sloshing "
        "around the system. TGA rising (tax dates, heavy bill issuance) pulls reserves out; RRP falling releases cash "
        "money funds had parked at the Fed. The Fed ended QT runoff in Dec-2025 and began reserve-management bill "
        "purchases - watch whether SOMA bills keep rising.")
    if warns:
        with st.expander("Liquidity data warnings"):
            show_warnings(warns)


# ---------------------------------------------------------------- auctions
def auctions_panel(demo: bool) -> None:
    st.subheader("Treasury auctions: demand at the latest 2Y / 5Y / 10Y / 30Y")
    res = dl.fetch_auctions(demo=demo)
    cached_badge(res.warnings)
    if res.data is None or len(res.data) == 0:
        st.info("Auction results unavailable right now.")
        show_warnings(res.warnings)
        return
    sc = lq.auction_scorecard(res.data)
    col = {"Strong": BULL, "Weak": BEAR}
    kpi_row([kpi(f"{r['term']} · {pd.Timestamp(r['auction_date']):%b %d}", f"{r['bid_to_cover']:.2f}x",
                 f"bid-to-cover {r['btc_vs_avg']:+.2f} vs last {r['n_prev']} · high yield {r['high_yield']:.3f}%"
                 + (f" · indirect {r['indirect_pct']:.0f}%" if pd.notna(r["indirect_pct"]) else "")
                 + f" · {r['verdict']}", col.get(r["verdict"], "")) for _, r in sc.iterrows()], max(len(sc), 1))
    with st.expander("All recent coupon auctions"):
        show = res.data.copy()
        show["auction_date"] = pd.to_datetime(show["auction_date"]).dt.strftime("%Y-%m-%d")
        show["issue_date"] = pd.to_datetime(show["issue_date"]).dt.strftime("%Y-%m-%d")
        st.dataframe(show.drop(columns=["cusip"], errors="ignore").style.format(
            {"high_yield": "{:.3f}%", "bid_to_cover": "{:.2f}x", "offering_bn": "${:,.0f}bn", "indirect_pct": "{:.1f}%"},
            na_rep="-"), hide_index=True, **WIDE)
    tip("Bid-to-cover = dollars bid per dollar sold; compare it with the same maturity's recent auctions, not across "
        "maturities. Indirect bidders (foreign central banks, asset managers) are 'real money' demand. The number "
        "desks really trade off is the TAIL - high yield vs the when-issued yield at 1pm - which needs a live WI "
        "quote this terminal doesn't have.")


# ---------------------------------------------------------------- EIA crude
def crude_panel(demo: bool) -> None:
    st.subheader("US crude inventories (EIA weekly)")
    res = dl.fetch_eia_crude(demo=demo)
    if res.data is None:
        msg = next((w for w in res.warnings if w.startswith("SKIPPED")), None)
        (st.info if msg else st.warning)((msg or "EIA data unavailable right now.").replace("SKIPPED: ", ""))
        return
    cached_badge(res.warnings)
    tiles = []
    for sid, name in config.EIA_SERIES.items():
        s = res.data.get(sid)
        if s is None or len(s) < 3:
            continue
        c = lq.crude_stocks(s)
        tiles.append(kpi(name, f"{c['last'] / 1e3:,.1f}m bbl",
                         f"{c['chg_1w'] / 1e3:+,.2f}m bbl w/w · {c['asof']:%b %d}"
                         + (f" · {c['vs_5y_pct']:+.1f}% vs 5y same-week" if np.isfinite(c.get('vs_5y_pct', np.nan)) else ""),
                         "" if sid == "WCSSTUS1" else BEAR if c["chg_1w"] > 0 else BULL))   # SPR = policy, not a signal
    kpi_row(tiles)
    s = res.data.get("WCESTUS1")
    if s is not None and len(s) > 10:
        s = s.iloc[-156:] / 1e3
        fig = go.Figure(go.Scatter(x=s.index, y=s, line=dict(width=2, color=S[0]), name="Commercial crude",
                                   hovertemplate="%{x|%b %d %Y}: %{y:,.1f}m bbl<extra></extra>"))
        st.plotly_chart(style(fig, 260, "Commercial crude stocks (ex-SPR)", None, "million barrels"), **WIDE)
    tip("A build (stocks up) is bearish crude, a draw bullish - but markets trade the surprise vs analyst estimates "
        "and the API industry figure the night before. Cushing matters most for WTI: it's the delivery point, so "
        "very low Cushing stocks squeeze the front of the futures curve.")
