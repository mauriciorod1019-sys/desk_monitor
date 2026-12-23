"""World map: currency strength by region, with a drill-down panel per region."""
from __future__ import annotations

from ui import *  # noqa: F401,F403
import pipeline
from analytics import macro, narrative as nar, sessions
from views.events import _feed


def render(demo: bool, embedded: bool = False) -> None:
    if not embedded:
      page_header("World map", "Regions coloured by currency strength (blue = strong, red = weak). Pick a region for its "
                "currency, central bank, rates, macro snapshot, equity market and latest headlines.", demo)
    explain("worldmap")
    sc, _, w1 = pipeline.fx_strength(demo)
    cb, w2 = pipeline.cb_table(demo)
    locs, z, txt = [], [], []
    for code, r in config.REGIONS.items():
        score = float(sc.loc[r["ccy"], "score"]) if sc is not None and r["ccy"] in sc.index else 50
        for iso in r["iso"]:
            locs.append(iso)
            z.append(score)
            txt.append(f"{r['name']} · {r['ccy']} strength {score:.0f}")
    fig = go.Figure(go.Choropleth(locations=locs, z=z, text=txt, zmin=30, zmax=70, hoverinfo="text",
                                  colorscale=[[0, "#c0392b"], [0.5, "#3a3a38"], [1, "#2a78d6"]], marker_line_color="#111214",
                                  marker_line_width=0.5, colorbar=dict(thickness=10, title="FX score")))
    fig.update_geos(showframe=False, showcoastlines=False, showland=True, landcolor="#1c1d1f", bgcolor="rgba(0,0,0,0)",
                    projection_type="natural earth", showocean=True, oceancolor="#101113", showcountries=True,
                    countrycolor="#26272a")
    a, b = st.columns([1.6, 1])
    a.plotly_chart(style(fig, 470, hover="closest").update_layout(margin=dict(l=0, r=0, t=10, b=0)), **WIDE)
    with b:
        region = st.selectbox("Region", list(config.REGIONS), format_func=lambda r: config.REGIONS[r]["name"], key="map_reg")
        R = config.REGIONS[region]
        ccy = R["ccy"]
        rows = ""
        if sc is not None and ccy in sc.index:
            s = sc.loc[ccy]
            rank = list(sc.index).index(ccy) + 1
            rows += text_row(f"{ccy} strength", f"{s['score']:.0f}/100", f"#{rank} of 8", sub=s["label"].title())
        bank = cb[cb["ccy"] == ccy]
        if not bank.empty:
            k = bank.iloc[0]
            rows += text_row(k["code"] + " policy rate", f"{k['rate']:.2f}%", k["last_move"],
                             sub=f"next decision {k['next']:%b %d} ({k['days']}d)" if k["days"] >= 0 else
                             f"{k['next']:%b %d} decision has passed" + (" - rate may be out of date" if k["outdated"] else ""))
        idx = dl.fetch_daily_ohlcv((R["index"],), period="3mo", demo=demo)
        if idx.data and R["index"] in idx.data and idx.data[R["index"]]["Close"].dropna().size >= 2:
            c = idx.data[R["index"]]["Close"].dropna()
            ch = sessions.day_change(idx.data[R["index"]]["Close"])
            rows += text_row("Equity index", f"{c.iloc[-1]:,.0f}", "n/a" if pd.isna(ch) else f"{ch:+.2f}%",
                             "" if pd.isna(ch) else "up" if ch >= 0 else "dn", sub=f"{R['index']} · {c.index[-1]:%b %d}")
        specs = config.INDICATORS.get(region, [])
        fred = dl.fetch_fred(tuple(dict.fromkeys(s for s, *_ in specs)), demo=demo) if specs else None
        for sid, name, how, unit, _ in specs[:5]:
            x = macro.indicator((fred.data or {}).get(sid), how) if fred else None
            if x and unit != "K" and not x["discontinued"]:
                rows += text_row(name, f"{x['value']:.1f}{unit}", f"prev {x['prev']:.1f}{x['prev_note']}",
                                 sub=macro.period_label(x["period"], x["freq"]))
        st.markdown(card(R["name"], rows), unsafe_allow_html=True)
    items, w3 = _feed(demo)
    hs = nar.region_headlines(items, region)
    rows = "".join(f"<div class='feed'><div class='tm'>{ago(h['time'])}</div><div>{h['title']}"
                   f"<div class='muted' style='font-size:.72rem'>{h.get('publisher', '')}</div></div></div>" for h in hs)
    st.markdown(card(f"Latest {R['name']} headlines", rows or "<div class='muted'>No region-specific headlines right now.</div>"),
                unsafe_allow_html=True)
    q = config.GDELT_TOPIC + " (" + " OR ".join(f"sourcecountry:{c}" for c in config.GDELT_COUNTRY.get(region, [])) \
        + ") sourcelang:english"
    g = dl.fetch_gdelt(q, 40, "2d", demo=demo, fallback_q=f"{R['name']} economy OR markets OR \"central bank\"",
                       country=R["name"])
    rows = "".join(f"<div class='feed'><div class='tm'>{ago(h['time'])}</div><div>"
                   + (f"<a href='{h['link']}' target='_blank'>{h['title']}</a>" if h.get("link") else h["title"])
                   + f"<div class='muted' style='font-size:.72rem'>{h.get('publisher', '')} · {h.get('country', '')}</div></div></div>"
                   for h in (g.data or [])[:15])
    src = next((x for x in ("Bing News", "Google News") if any(f"showing {x}" in w for w in g.warnings)), "GDELT")
    st.markdown(card(f"Local press · {R['name']} ({src})", rows or "<div class='muted'>No local-press articles found.</div>"),
                unsafe_allow_html=True)
    tip("GDELT reads news sites worldwide, so this shows what the local press in that region is writing about its "
        "economy - often a day ahead of the big wire services.")
    warns = w1 + w2 + w3 + g.warnings
    if warns:
        with st.expander("Data warnings"):
            show_warnings(warns)
