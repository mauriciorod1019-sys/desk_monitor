"""Bonds & Credit: live US curve, curve structure (2s10s, 5s30s, 2s5s10s fly), real yields vs breakevens, credit
spreads (HY/IG OAS + HYG/LQD), real yields vs gold, global 10Y yields and official curves."""
from __future__ import annotations

from ui import *  # noqa: F401,F403
from analytics import briefing as br
from analytics import fixedincome as fi


def render(demo: bool) -> None:
    page_header("Bonds & Credit", "A government yield is the rent on risk-free money. The 2Y tracks the central bank, the 10Y "
                "growth and inflation expectations, the 30Y long-run confidence. When the 2Y rises above the 10Y the "
                "curve inverts - historically a recession signal 12-18 months out.", demo)
    explain("bonds")
    # Each tenor: try sources in order, use the first with enough history (yield futures can return short history)
    candidates = {"3M": [config.UST_3M_FRED], "2Y": ["2YY=F", "DGS2"], "5Y": ["^FVX"], "10Y": ["10Y=F", "^TNX", "DGS10"],
                  "30Y": ["^TYX"]}
    yahoo = tuple(dict.fromkeys([t for v in candidates.values() for t in v if not t.startswith("DGS")] + ["GC=F"]
                                + list(config.CREDIT_ETFS)))
    px = dl.fetch_daily_ohlcv(yahoo, period="2y", demo=demo)
    fred = dl.fetch_fred(tuple(dict.fromkeys(tuple(config.REAL_YIELDS) + (config.UST_3M_FRED,) + tuple(config.UST_CURVE_FRED.values())
                                            + tuple(config.CREDIT_OAS) + tuple(config.INFLATION_EXPECT)
                                            + tuple(config.GLOBAL_10Y.values()))), demo=demo)
    P, F = px.data or {}, fred.data or {}
    cached_badge(fred.warnings)

    curve, used = {}, {}
    for lbl, srcs in candidates.items():
        for src in srcs:
            s = F.get(src) if src.startswith("DGS") else (P[src]["Close"] if src in P else None)
            if s is None:
                continue
            s = s.dropna()
            if len(s) >= 30:
                curve[lbl] = s / 10 if s.median() > 20 else s
                used[lbl] = src
                break
    if not curve:
        st.error("No US yield data available.")
        return
    cdf = pd.DataFrame(curve).sort_index().dropna()            # only days every maturity has, so no point mixes dates
    if cdf.empty:
        st.error("The yield sources have no dates in common.")
        return
    both = f"{cdf.index[-1]:%b %d}"

    tiles = []
    for lbl in ["2Y", "10Y", "30Y"]:
        if lbl in cdf:
            s = curve[lbl]
            ch = (s.iloc[-1] - s.iloc[-2]) * 100
            src = {"2YY=F": "futures", "10Y=F": "futures", "DGS2": "FRED cash", "DGS10": "FRED cash"}.get(used[lbl], used[lbl])
            src += f", {s.index[-1]:%b %d}"
            tiles.append(kpi(f"US {lbl}", f"{s.iloc[-1]:.3f}%", f"{ch:+.1f}bp 1d · {(s.iloc[-1] - s.iloc[-22]) * 100:+.0f}bp 1m · {src}",
                             BULL if ch >= 0 else BEAR))
    if {"2Y", "10Y"} <= set(cdf):
        sp = (cdf["10Y"] - cdf["2Y"]).dropna() * 100
        tiles.append(kpi("10Y − 2Y", f"{sp.iloc[-1]:+.0f}bp", ("inverted" if sp.iloc[-1] < 0 else "positively sloped") + f" · both {both}"))
    if "DFII10" in F and F["DFII10"].dropna().size >= 2:
        r = F["DFII10"].dropna()
        tiles.append(kpi("10Y real yield", f"{r.iloc[-1]:.2f}%", f"{(r.iloc[-1] - r.iloc[-2]) * 100:+.1f}bp · as of {r.index[-1]:%b %d}"))
    kpi_row(tiles)

    a, b = st.columns([1, 1.4])
    with a:
        order = [l for _, l in config.US_CURVE if l in cdf]
        x = order
        fig = go.Figure()
        for i, (lag, name) in enumerate([(0, "Latest"), (5, "1 week ago"), (21, "1 month ago")]):
            if len(cdf) > lag:
                name += f" ({cdf.index[-1 - lag]:%b %d})"
                fig.add_trace(go.Scatter(x=x, y=[cdf[l].iloc[-1 - lag] for l in x], name=name, mode="lines+markers",
                                         line=dict(width=2, color=S[i]), marker=dict(size=8),
                                         hovertemplate="%{x}: %{y:.3f}%<extra>" + name + "</extra>"))
        st.plotly_chart(style(fig, 360, "US Treasury curve", "Maturity", "Yield (%)", "closest"), **WIDE)
    with b:
        opts = order + (["10Y − 2Y"] if {"2Y", "10Y"} <= set(cdf) else [])
        pick = st.radio("Series", opts, horizontal=True, index=opts.index("10Y") if "10Y" in opts else 0, key="bond_pick")
        s = ((cdf["10Y"] - cdf["2Y"]) * 100).dropna() if pick == "10Y − 2Y" else curve[pick]
        fig = go.Figure(go.Scatter(x=s.index, y=s, line=dict(width=2, color=S[2]), fill="tozeroy" if pick != "10Y − 2Y" else None,
                                   fillcolor="rgba(25,158,112,0.10)", hovertemplate="%{x|%b %d}: %{y:.2f}<extra></extra>"))
        if pick == "10Y − 2Y":
            fig.add_hline(y=0, line_color="#5a5955", line_width=1)
        else:
            fig.update_yaxes(range=[s.min() * 0.97, s.max() * 1.02])
        st.plotly_chart(style(fig, 360, f"US {pick} - 2 years", None, "bp" if pick == "10Y − 2Y" else "Yield (%)"), **WIDE)

    _structure(F)
    _real_rates(F)
    st.subheader("Credit spreads")
    credit_panel(F, P, full=True)
    from views import plumbing
    plumbing.auctions_panel(demo)
    plumbing.liquidity_panel(demo, compact=True)

    st.subheader("Real yields and gold")
    st.caption("Real yield = nominal yield minus expected inflation (TIPS). Gold pays no income, so higher real yields "
               "raise the cost of holding it - the classic inverse relationship gold traders watch.")
    a, b = st.columns(2)
    if "DFII10" in F:
        r = F["DFII10"].dropna().iloc[-504:]
        fig = go.Figure(go.Scatter(x=r.index, y=r, line=dict(width=2, color=S[0]), name="10Y real",
                                   hovertemplate="%{x|%b %d}: %{y:.2f}%<extra></extra>"))
        if "DFII5" in F:
            r5 = F["DFII5"].dropna().iloc[-504:]
            fig.add_trace(go.Scatter(x=r5.index, y=r5, line=dict(width=2, color=S[3]), name="5Y real",
                                     hovertemplate="%{x|%b %d}: %{y:.2f}%<extra></extra>"))
        a.plotly_chart(style(fig, 300, "US real yields (TIPS)", None, "Real yield (%)"), **WIDE)
    if "GC=F" in P:
        g = P["GC=F"]["Close"].dropna()
        fig = go.Figure(go.Scatter(x=g.index, y=g, line=dict(width=2, color=S[3]), name="Gold",
                                   hovertemplate="%{x|%b %d}: $%{y:,.0f}<extra></extra>"))
        b.plotly_chart(style(fig, 300, "Gold (front-month futures)", None, "USD / oz"), **WIDE)

    st.subheader("Global 10-year yields")
    rows = []
    for country, sid in config.GLOBAL_10Y.items():
        s = F.get(sid)
        if s is None or s.dropna().size < 13:
            continue
        s = s.dropna()
        rows.append({"Market": country, "10Y": s.iloc[-1], "1m chg (bp)": (s.iloc[-1] - s.iloc[-2]) * 100,
                     "1y chg (bp)": (s.iloc[-1] - s.iloc[-13]) * 100, "As of": f"{s.index[-1]:%b %Y}"})
    if rows:
        g = pd.DataFrame(rows).sort_values("10Y", ascending=False)
        us_live = cdf["10Y"].dropna().iloc[-1] if "10Y" in cdf else None
        st.dataframe(g.style.format({"10Y": "{:.2f}%", "1m chg (bp)": "{:+.0f}", "1y chg (bp)": "{:+.0f}"}),
                     hide_index=True, **WIDE)
        st.caption("Monthly OECD averages via FRED - longest history. For DAILY official curves see below."
                   + (f" Live US 10Y: {us_live:.3f}%." if us_live else ""))
    w = _official_curves(demo, P)
    if px.warnings or fred.warnings or w:
        with st.expander("Data warnings"):
            show_warnings(px.warnings + fred.warnings + w)


def _ago(df: pd.DataFrame, days: int) -> pd.Series | None:
    t = df.index[-1] - pd.Timedelta(days=days)
    d = df[df.index <= t]
    return d.iloc[-1] if len(d) else None


def _official_curves(demo: bool, P: dict) -> list[str]:
    st.subheader("Official daily curves")
    tip("Straight from the issuers: US Treasury par curve, ECB euro-area AAA curve, Bank of Canada benchmarks and "
        "Japan's Ministry of Finance. These are end-of-day official fixings - the numbers economists and the press quote.")
    res = dl.fetch_global_curves(demo=demo)
    cached_badge(res.warnings)
    C = {k: v.dropna(how="all") for k, v in (res.data or {}).items() if v is not None and len(v.dropna(how="all"))}
    if not C:
        st.info("Official curves unavailable right now.")
        return res.warnings
    rows = []
    for name, df in C.items():
        last = df.iloc[-1]
        prev = df.iloc[-2] if len(df) > 1 else last
        r = {"Curve": name, "As of": f"{df.index[-1]:%b %d}"}
        for t in ("2Y", "10Y", "30Y"):
            r[t] = last.get(t, np.nan)
        r["10Y 1d (bp)"] = (last.get("10Y", np.nan) - prev.get("10Y", np.nan)) * 100
        m = _ago(df, 30)
        r["10Y 1m (bp)"] = (last.get("10Y", np.nan) - m.get("10Y", np.nan)) * 100 if m is not None else np.nan
        r["2s10s (bp)"] = (last.get("10Y", np.nan) - last.get("2Y", np.nan)) * 100
        rows.append(r)
    tbl = pd.DataFrame(rows)
    st.dataframe(tbl.style.format({"2Y": "{:.2f}%", "10Y": "{:.2f}%", "30Y": "{:.2f}%", "10Y 1d (bp)": "{:+.1f}",
                                   "10Y 1m (bp)": "{:+.0f}", "2s10s (bp)": "{:+.0f}"}, na_rep="-"),
                 hide_index=True, **WIDE)
    if "US Treasury" in C:
        ust = C["US Treasury"]["2Y"].dropna()
        fut = P.get("2YY=F")
        if fut is not None and len(ust) and not fut["Close"].dropna().empty:
            f = float(fut["Close"].dropna().iloc[-1])
            tip(f"Official Treasury 2Y {ust.iloc[-1]:.3f}% vs 2Y yield futures {f:.3f}% ({(f - ust.iloc[-1]) * 100:+.0f}bp). "
                "2YY=F is a thinly traded micro yield future; it should sit within a few bp of the cash 2Y, so a "
                "bigger gap usually means a stale futures quote. Quote the official number when someone asks "
                "'where's the 2-year?'")
    pick = st.radio("Curve shape", list(C), horizontal=True, key="bond_official")
    df = C[pick]
    order = sorted(df.columns, key=lambda t: (t[-1] != "M", float(t[:-1]) if t[:-1].replace(".", "").isdigit() else 99))
    fig = go.Figure()
    for (lbl, row), col, dash in ((("Today", df.iloc[-1]), S[0], "solid"), (("1 week ago", _ago(df, 7)), S[2], "dot"),
                                  (("1 month ago", _ago(df, 30)), S[4], "dash")):
        if row is None:
            continue
        fig.add_trace(go.Scatter(x=order, y=[row.get(t, np.nan) for t in order], name=lbl, mode="lines+markers",
                                 line=dict(width=2, color=col, dash=dash), connectgaps=True,
                                 hovertemplate="%{x}: %{y:.2f}%<extra>" + lbl + "</extra>"))
    st.plotly_chart(style(fig, 320, f"{pick} yield curve", "Maturity", "Yield (%)"), **WIDE)
    tip("Compare the lines: whole curve up = rates repricing; front end up most = central bank expected to hike/hold; "
        "long end up most = inflation or debt-supply worries (term premium).")
    return res.warnings


# ---------------------------------------------------------------- curve structure
def _structure(F: dict) -> None:
    st.subheader("Curve structure: slopes and the butterfly")
    need = [config.UST_CURVE_FRED[t] for t in ("2Y", "5Y", "10Y")]
    if not all(k in F for k in need):
        st.info("Curve-structure series unavailable right now.")
        return
    cs = fi.curve_structure(*(F[config.UST_CURVE_FRED[t]] for t in ("2Y", "5Y", "10Y")),
                            F.get(config.UST_CURVE_FRED["30Y"]))
    y = pd.concat({t: F[sid] for t, sid in config.UST_CURVE_FRED.items() if sid in F}, axis=1).ffill().dropna()
    tiles = []
    names = {"2s10s": "10Y minus 2Y", "5s30s": "30Y minus 5Y", "2s5s10s": "2×5Y − 2Y − 10Y"}
    for col in cs.columns:
        c = fi.context(cs[col], (1,))
        d1 = c["chg_1w"]
        if col == "2s10s":
            lab = fi.curve_label(d1, (y["2Y"].iloc[-1] - y["2Y"].iloc[-6]) * 100, (y["10Y"].iloc[-1] - y["10Y"].iloc[-6]) * 100)
        elif col == "5s30s" and "30Y" in y:
            lab = fi.curve_label(d1, (y["5Y"].iloc[-1] - y["5Y"].iloc[-6]) * 100, (y["30Y"].iloc[-1] - y["30Y"].iloc[-6]) * 100)
        else:
            lab = "belly cheapening" if d1 > 0.5 else "belly richening" if d1 < -0.5 else "stable"
        tiles.append(kpi(f"{col} ({names[col]})", f"{c['last']:+.0f}bp",
                         f"{d1:+.1f}bp 1w · {lab} · 1Y z {c['z1y']:+.1f}"))
    tiles.append(kpi("Data", f"{cs.index[-1]:%b %d}", "FRED constant-maturity yields (official, 1-day lag)"))
    kpi_row(tiles)
    a, b = st.columns([1.6, 1])
    with a:
        pick = st.radio("Show", list(cs.columns), horizontal=True, key="bond_struct")
        ser = cs[pick].iloc[-504:]
        fig = go.Figure(go.Scatter(x=ser.index, y=ser, line=dict(width=2, color=S[0]), name=pick,
                                   hovertemplate="%{x|%b %d %Y}: %{y:+.0f}bp<extra></extra>"))
        fig.add_hline(y=0, line_color="#5a5955", line_width=1)
        st.plotly_chart(style(fig, 300, f"{pick} - 2 years", None, "bp"), **WIDE)
    with b:
        st.markdown(card("How to read it", "".join(text_row(k, "", "", sub=v) for k, v in [
            ("2s10s", "The classic slope. Negative = inverted: the market expects the Fed to cut later."),
            ("5s30s", "The long end. Steepening here often = term premium / supply worries, not the Fed."),
            ("2s5s10s fly", "Positive = the 5Y belly is cheap vs the wings. The belly is where Fed-path repricing "
                            "hits hardest, so the fly moves when cut expectations shift."),
            ("Bull / bear", "Bull = yields falling (prices up), bear = yields rising. A bull steepener is the "
                            "classic 'Fed is about to cut' move.")])), unsafe_allow_html=True)


# ---------------------------------------------------------------- real yields vs breakevens
def _real_rates(F: dict) -> None:
    st.subheader("What moved the 10Y: real yields or inflation expectations?")
    if not {"DGS10", "DFII10"} <= set(F):
        st.info("TIPS / nominal 10Y data unavailable right now.")
        return
    dec = fi.real_decomposition(F["DGS10"], F["DFII10"])
    if dec.empty:
        return
    a, b = st.columns([1.3, 1])
    with a:
        fig = go.Figure()
        for col, name, c in (("real_bp", "Real yield (TIPS)", S[0]), ("breakeven_bp", "Breakeven inflation", S[3])):
            fig.add_trace(go.Bar(x=dec["window"], y=dec[col], name=name, marker_color=c,
                                 hovertemplate="%{x}: %{y:+.1f}bp<extra>" + name + "</extra>"))
        fig.add_trace(go.Scatter(x=dec["window"], y=dec["nominal_bp"], name="Nominal 10Y (total)", mode="markers",
                                 marker=dict(size=11, color="#e8e6e1", symbol="diamond"),
                                 hovertemplate="%{x}: %{y:+.1f}bp<extra>Nominal 10Y</extra>"))
        fig.add_hline(y=0, line_color="#5a5955", line_width=1)
        fig.update_layout(barmode="relative", bargap=0.35)
        st.plotly_chart(style(fig, 320, "10Y change = real yield + breakeven", None, "bp", "closest"), **WIDE)
    with b:
        rows = "".join(text_row(r["window"], f"{r['nominal_bp']:+.1f}bp",
                                f"{r['real_bp']:+.1f} real · {r['breakeven_bp']:+.1f} BE",
                                sub=(f"driven by {r['driver']}" if r['driver'] != "too small to call" else "move too small to call")) for _, r in dec.iterrows())
        st.markdown(card("10Y nominal move, split", rows), unsafe_allow_html=True)
        tip("Real yields up = tighter financial conditions (bad for gold, long-duration tech). Breakevens up = "
            "inflation fears. Same 10Y move, very different trade.")
    series = {k: F[k] for k in ("T10YIE", "T5YIFR") if k in F}
    if series:
        fig = go.Figure()
        for i, (k, v) in enumerate(series.items()):
            v = v.dropna().iloc[-504:]
            fig.add_trace(go.Scatter(x=v.index, y=v, name=config.INFLATION_EXPECT[k], line=dict(width=2, color=S[i * 3]),
                                     hovertemplate="%{x|%b %d}: %{y:.2f}%<extra>" + config.INFLATION_EXPECT[k] + "</extra>"))
        fig.add_hrect(y0=2.0, y1=2.5, fillcolor="rgba(140,140,140,0.10)", line_width=0,
                      annotation_text="'anchored' zone", annotation_position="top left")
        st.plotly_chart(style(fig, 280, "Market inflation expectations", None, "%"), **WIDE)
        tip("5Y5Y forward = expected average inflation from 5 to 10 years out - the Fed's favourite gauge of whether "
            "long-run expectations are anchored. It should barely move; when it does, the Fed notices.")


# ---------------------------------------------------------------- credit
def credit_panel(F: dict, P: dict, full: bool = False) -> None:
    """HY / IG OAS with 1Y and 3Y z-scores and percentiles, plus the live HYG/LQD ratio. Used on Briefing too."""
    tiles = []
    for sid, name in config.CREDIT_OAS.items():
        s = F.get(sid)
        if s is None or s.dropna().size < 30:
            continue
        c = fi.context(s * 100)
        chg = c["chg_1d"]
        z3 = c["z3y"] if c["full3y"] else np.nan
        short = {"BAMLH0A0HYM2": "HY", "BAMLC0A0CM": "IG", "BAMLH0A3HYC": "CCC"}.get(sid, sid)
        tiles.append(kpi(f"{short} OAS", f"{c['last']:.0f}bp",
                         f"{chg:+.0f}bp 1d · {c['chg_1m']:+.0f}bp 1m · 1Y z {c['z1y']:+.1f} · "
                         f"3Y pct {c['pct3y']:.0f}% · {fi.credit_regime(c['z1y'])}",
                         BEAR if chg > 0 else BULL if chg < 0 else ""))
    r = None
    if all(t in P for t in config.CREDIT_ETFS):
        r = fi.ratio(P["HYG"]["Close"], P["LQD"]["Close"])
        if len(r) > 21:
            ch = (r.iloc[-1] / r.iloc[-2] - 1) * 100
            tiles.append(kpi("HYG / LQD", f"{r.iloc[-1]:.4f}", f"{ch:+.2f}% 1d · {(r.iloc[-1] / r.iloc[-22] - 1) * 100:+.2f}% 1m "
                             "· live proxy", BULL if ch > 0 else BEAR if ch < 0 else ""))
    if not tiles:
        st.info("Credit spread data unavailable right now.")
        return
    kpi_row(tiles)
    if not full:
        return
    a, b = st.columns([1.4, 1])
    with a:
        fig = go.Figure()
        for i, (sid, name) in enumerate(config.CREDIT_OAS.items()):
            if sid in F:
                v = (F[sid].dropna() * 100).iloc[-756:]
                fig.add_trace(go.Scatter(x=v.index, y=v, name=name, line=dict(width=2, color=S[i * 2]),
                                         hovertemplate="%{x|%b %d %Y}: %{y:.0f}bp<extra>" + name + "</extra>"))
        st.plotly_chart(style(fig, 300, "Option-adjusted spreads - 3 years", None, "bp over Treasuries"), **WIDE)
    with b:
        if r is not None and len(r) > 21:
            rr = r.iloc[-504:]
            fig = go.Figure(go.Scatter(x=rr.index, y=rr, line=dict(width=2, color=S[1]), name="HYG/LQD",
                                       hovertemplate="%{x|%b %d}: %{y:.4f}<extra></extra>"))
            st.plotly_chart(style(fig, 300, "HYG / LQD ratio (live)", None, "ratio"), **WIDE)
    tip("OAS = extra yield over Treasuries for default risk. Read the z-score: 0 = average for the last year, +2 = "
        "unusually wide (stress), -1.5 = very tight (complacent - little cushion if growth wobbles). FRED's OAS is "
        "end-of-day with a 1-day lag; HYG/LQD moves intraday, so it's your live read (rising = risk appetite).")


def real_rates_strip(F: dict) -> None:
    """Compact real-yield vs breakeven read for the Briefing: 10Y real, 10Y breakeven, 5Y5Y, and what drove the 10Y."""
    if not {"DGS10", "DFII10"} <= set(F):
        return
    tiles = []
    for sid, name in (("DFII10", "10Y real yield"), ("T10YIE", "10Y breakeven"), ("T5YIFR", "5Y5Y fwd inflation")):
        s = F.get(sid)
        if s is None or s.dropna().size < 260:
            continue
        c = fi.context(s * 100, (1, 3))
        tiles.append(kpi(name, f"{s.dropna().iloc[-1]:.2f}%", f"{c['chg_1d']:+.1f}bp 1d · {c['chg_1m']:+.0f}bp 1m · "
                         f"1Y z {c['z1y']:+.1f} · 3Y pct {c['pct3y']:.0f}%"))
    dec = fi.real_decomposition(F["DGS10"], F["DFII10"], {"1 week": 5, "1 month": 21})
    if len(dec):
        r = dec.iloc[-1]
        tiles.append(kpi("10Y move, 1 month", f"{r['nominal_bp']:+.0f}bp", f"{r['real_bp']:+.0f} real · "
                         f"{r['breakeven_bp']:+.0f} breakeven · driven by {r['driver']}"))
    if tiles:
        kpi_row(tiles)
