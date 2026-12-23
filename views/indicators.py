"""Macro indicators by region (FRED)."""
from __future__ import annotations

from ui import *  # noqa: F401,F403
from analytics import macro


def render(demo: bool) -> None:
    page_header("Indicators", "Latest official macro prints by region with the prior reading and a 12-period history. "
                "Sources: FRED (St. Louis Fed) plus DBnomics for fresher international series. Surprises vs "
                "economists' consensus live on the Briefing → Catalysts tab.", demo)
    explain("indicators")
    regions = list(config.INDICATORS)
    region = st.radio("Region", regions, horizontal=True, format_func=lambda r: config.REGIONS[r]["name"], key="ind_reg")
    specs = config.INDICATORS[region]
    cats = ["All"] + sorted({c for *_, c in specs})
    cat = st.radio("Category", cats, horizontal=True, key="ind_cat")
    res = dl.fetch_fred(tuple(dict.fromkeys(s for s, *_ in specs)), demo=demo)
    data = res.data or {}
    cards = []
    for sid, name, how, unit, c in specs:
        if cat != "All" and c != cat:
            continue
        x = macro.indicator(data.get(sid), how)
        if x is None:
            cards.append(f"<div class='bcard'><h4>{name}</h4><div class='muted'>Unavailable from FRED ({sid}).</div></div>")
            continue
        if x["discontinued"]:
            cards.append(f"<div class='bcard'><h4>{name}</h4><div class='muted'>Discontinued at source - FRED stopped "
                         f"updating {sid} (last print {macro.period_label(x['period'], x['freq'])}: {x['value']:.1f}{unit}). "
                         f"Swap in a current series ID in config.INDICATORS.</div></div>")
            continue
        fmt = (lambda v: f"{v:,.0f}{unit}") if unit == "K" else (lambda v: f"{v:,.1f}{unit}") if unit else (lambda v: f"{v:,.1f}")
        d = x["change"]
        arrow = "▲" if d > 0 else "▼" if d < 0 else "■"
        cls = "up" if d > 0 else "dn" if d < 0 else "muted"
        stale = f" · <span style='color:{STATUS['warning']}'>stale - series may be discontinued</span>" if x["stale"] else ""
        cards.append(
            f"<div class='bcard'><div style='display:flex;justify-content:space-between'><h4>{name}</h4>"
            f"<span class='pill {cls}' style='border:1px solid #333'>{arrow} {'UP' if d > 0 else 'DOWN' if d < 0 else 'FLAT'}</span></div>"
            f"<div style='display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;margin:6px 0'>"
            f"<div><div class='muted' style='font-size:.68rem'>ACTUAL</div><div style='font-size:1.35rem;font-weight:700' "
            f"class='{cls}'>{fmt(x['value'])}</div></div>"
            f"<div><div class='muted' style='font-size:.68rem'>PREVIOUS</div><div style='font-size:1.05rem'>{fmt(x['prev'])}{x['prev_note']}</div></div>"
            f"<div><div class='muted' style='font-size:.68rem'>CHANGE</div><div style='font-size:1.05rem' class='{cls}'>{d:+,.2f}</div></div></div>"
            f"{mini_bars(x['hist'], 300, 46)}"
            f"<div class='muted' style='font-size:.72rem;margin-top:4px'>Period: {macro.period_label(x['period'], x['freq'])}"
            f" · {sid}{stale}</div></div>")
    for i in range(0, len(cards), 3):
        cols = st.columns(3)
        for col, h in zip(cols, cards[i:i + 3]):
            col.markdown(h, unsafe_allow_html=True)
    warns = list(res.warnings) + _dbnomics(region, cat, demo)
    if warns:
        with st.expander("Data warnings"):
            show_warnings(warns)


def pick_freshest(data: dict, candidates: list[str]) -> tuple[str | None, pd.Series | None]:
    """Of several candidate series IDs, use the one with the most recent observation."""
    best = (None, None)
    for c in candidates:
        s = data.get(c)
        if s is not None and not s.dropna().empty and (best[1] is None or s.dropna().index[-1] > best[1].dropna().index[-1]):
            best = (c, s)
    return best


def _dbnomics(region: str, cat: str, demo: bool) -> list[str]:
    specs = [x for x in config.DBNOMICS_INDICATORS.get(region, []) if cat == "All" or x[4] == cat]
    if not specs:
        return []
    ids = tuple(dict.fromkeys(i for _, cands, *_ in specs for i in cands))
    res = dl.fetch_dbnomics(ids, demo=demo)
    st.subheader("International sources (DBnomics)")
    tip("DBnomics mirrors national statistics agencies (Eurostat, ONS, Japan's Statistics Bureau, OECD). When FRED's "
        "copy of a foreign series goes stale, these usually have the latest print. Each card shows which source won.")
    cols = st.columns(3)
    for k, (name, cands, how, unit, _) in enumerate(specs):
        sid, s = pick_freshest(res.data or {}, cands)
        x = macro.indicator(s, how) if s is not None else None
        col = cols[k % 3]
        if x is None:
            col.markdown(f"<div class='bcard'><h4>{name}</h4><div class='muted'>Unavailable from DBnomics.</div></div>",
                         unsafe_allow_html=True)
            continue
        d = x["change"]
        cls = "up" if d > 0 else "dn" if d < 0 else "muted"
        col.markdown(f"<div class='bcard'><h4>{name}</h4><div style='display:flex;gap:18px;align-items:baseline'>"
                     f"<span style='font-size:1.35rem;font-weight:700' class='{cls}'>{x['value']:.1f}{unit}</span>"
                     f"<span class='muted'>prev {x['prev']:.1f}{unit}{x['prev_note']} · {d:+.2f}</span></div>{mini_bars(x['hist'], 300, 46)}"
                     f"<div class='muted' style='font-size:.72rem;margin-top:4px'>{macro.period_label(x['period'], x['freq'])}"
                     f" · {sid}{' · stale' if x['stale'] else ''}</div></div>", unsafe_allow_html=True)
    return res.warnings
