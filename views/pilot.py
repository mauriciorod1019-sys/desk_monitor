"""Macro pilot: what is driving markets now, and scenarios to watch."""
from __future__ import annotations

from ui import *  # noqa: F401,F403
import pipeline
from analytics import narrative as nar
from views.events import _feed

ARROW = {"up": ("▲", BULL), "down": ("▼", BEAR), "mixed": ("◆", "#8a8984")}


def _ctx(demo: bool) -> tuple[dict, list[str]]:
    ctx, lines = {}, []
    path, effr, _ = pipeline.fed_path(demo)
    if not path.empty:
        ctx["fed_path"] = path
        m = path.iloc[0]
        lines.append(f"Fed funds futures: {m['call']} at {m['meeting']:%b %d} ({m['prob_move']:.0f}% odds of a {m['direction']}), "
                     f"implied {m['implied_rate']:.2f}% vs EFFR {effr:.2f}%")
    px = dl.fetch_daily_ohlcv(("CL=F", "DX-Y.NYB", "GC=F", "^VIX", "2YY=F", "10Y=F", "ES=F"), period="3mo", demo=demo)
    P = px.data or {}

    def ch20(t):
        c = P[t]["Close"].dropna()
        return (c.iloc[-1] / c.iloc[-21] - 1) * 100 if len(c) > 21 else None
    for t, key, name in (("CL=F", "oil_20d", "WTI"), ("DX-Y.NYB", "dxy_20d", "Dollar index"), ("GC=F", "gold_20d", "Gold"),
                         ("ES=F", "spx_20d", "S&P futures")):
        if t in P:
            ctx[key] = ch20(t)
            lines.append(f"{name} {ctx[key]:+.1f}% over 20 sessions")
    if "^VIX" in P:
        ctx["vix"] = float(P["^VIX"]["Close"].dropna().iloc[-1])
        lines.append(f"VIX {ctx['vix']:.1f}")
    if "2YY=F" in P and "10Y=F" in P:
        ctx["curve_bp"] = float((P["10Y=F"]["Close"].dropna().iloc[-1] - P["2YY=F"]["Close"].dropna().iloc[-1]) * 100)
        lines.append(f"2s10s {ctx['curve_bp']:+.0f}bp")
    f = dl.fetch_fred(("DFII10",), demo=demo)
    if f.data and "DFII10" in f.data:
        ctx["real10"] = float(f.data["DFII10"].dropna().iloc[-1])
        lines.append(f"10Y real yield {ctx['real10']:.2f}%")
    return ctx, lines


def render(demo: bool) -> None:
    page_header("Macro pilot", "The catalysts driving markets right now, then scenarios to watch with what each would "
                "mean by asset.", demo)
    explain("pilot")
    items, warns = _feed(demo)
    ctx, lines = _ctx(demo)
    ai = None
    if nar.ai_available():
        if st.button("Generate AI desk analysis (Claude)", type="primary"):
            with st.spinner("Claude is reading the tape..."):
                st.session_state["ai_pilot"] = nar.ai_pilot([h["title"] for h in items], lines)
        ai = st.session_state.get("ai_pilot")
    else:
        st.caption("Rule-based mode. Set the ANTHROPIC_API_KEY environment variable (and `pip install anthropic`) "
                   "to have Claude write the catalysts and scenarios from live headlines and data.")

    st.subheader("Catalysts")
    tip("A catalyst is a scheduled or emerging event that can re-price an asset. Ask for each: what's priced in already, and what would surprise?")
    if ai and ai.get("catalysts"):
        for c in ai["catalysts"]:
            tags = " ".join(f"<span class='tag' style='background:{ARROW.get(a.get('direction'), ARROW['mixed'])[1]}22;"
                            f"color:{ARROW.get(a.get('direction'), ARROW['mixed'])[1]}'>{a.get('asset')} "
                            f"{ARROW.get(a.get('direction'), ARROW['mixed'])[0]}</span>" for a in c.get("assets", []))
            st.markdown(f"<div class='scn'><h5>{c.get('title', '')}</h5><div>{tags}</div>"
                        f"<div class='muted' style='margin-top:6px'>{c.get('summary', '')}</div></div>", unsafe_allow_html=True)
    else:
        tagged = [h for h in items if h["tags"]][:6]
        for h in tagged:
            tags = " ".join(f"<span class='tag' style='background:#2a78d622;color:#86b6ef'>{x}</span>" for x in h["tags"])
            title = f"<a href='{h['link']}' target='_blank' style='color:inherit'>{h['title']}</a>" if h.get("link") else h["title"]
            st.markdown(f"<div class='scn'><h5>{title}</h5><div>{tags}</div><div class='muted' style='font-size:.75rem;"
                        f"margin-top:4px'>{h.get('publisher', '')} · {ago(h.get('time'))}</div></div>", unsafe_allow_html=True)
        if not tagged:
            st.info("No tagged headlines right now.")

    st.subheader("Scenarios to watch")
    tip("Scenarios are 'if-then' plans: decide in advance what you'd do if each one happens, so you react with a plan instead of emotion.")
    scns = (ai or {}).get("scenarios") or nar.rule_scenarios(ctx)
    cols = st.columns(2)
    for i, s in enumerate(scns):
        imp = s.get("implications", [])
        if imp and isinstance(imp[0], (list, tuple)):
            imp = [{"asset": a, "direction": d, "reason": r} for a, d, r in imp]
        il = "".join(f"<li><span style='color:{ARROW.get(x.get('direction'), ARROW['mixed'])[1]}'>"
                     f"{ARROW.get(x.get('direction'), ARROW['mixed'])[0]} {x.get('asset')}</span> - {x.get('reason', '')}</li>"
                     for x in imp)
        cols[i % 2].markdown(
            f"<div class='scn'><h5>{s.get('title', '')}</h5>{pill(str(s.get('likelihood', '')).upper(), '#86b6ef')}"
            f"<div style='margin:8px 0' class='muted'>{s.get('body', '')}</div>"
            f"<div style='font-size:.7rem;letter-spacing:.08em' class='muted'>IMPLICATIONS BY ASSET</div><ul class='why'>{il}</ul>"
            f"<div style='font-size:.78rem;margin-top:6px'><span class='muted'>What would confirm it:</span> {s.get('confirm', '')}</div>"
            f"</div>", unsafe_allow_html=True)
    with st.expander("Data the scenarios are built from"):
        st.markdown("\n".join(f"- {l}" for l in lines) or "-")
    if warns:
        with st.expander("Data warnings"):
            show_warnings(warns)
