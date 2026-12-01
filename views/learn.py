"""Learn: glossary, a daily research routine, where every number comes from, and every page explainer in one place."""
from __future__ import annotations

from ui import *  # noqa: F401,F403
import learn


def render(demo: bool) -> None:
    page_header("Learn", "A plain-English companion to the terminal: what the jargon means, a daily routine to build "
                "the habit, and where every number comes from.", demo)
    t0, t1, t2, t3, t4, t5 = st.tabs(["🎧 For You", "Glossary", "Daily routine", "Page guides", "Data sources",
                                      "🗺️ Audio tour"])
    with t0:
        from views import foryou
        foryou.render_feed(demo)
    with t1:
        q = st.text_input("Search a term", key="learn_q", placeholder="e.g. breakeven, contango, ATR")
        for section, terms in learn.GLOSSARY.items():
            hits = {k: v for k, v in terms.items() if not q or q.lower() in (k + v).lower()}
            if not hits:
                continue
            rows = "".join(text_row(k, "", "", sub=v) for k, v in hits.items())
            st.markdown(card(section, rows), unsafe_allow_html=True)
    with t2:
        for when, what in learn.ROUTINE:
            st.markdown(card(when, f"<div style='padding:4px 0 8px'>{what}</div>"), unsafe_allow_html=True)
        tip("The habit that compounds: write your call BEFORE the data or the open, then grade it after. "
            "The Performance page does this automatically for the engine - do it by hand for your own views.")
    with t3:
        names = {"briefing": "Morning Briefing", "events": "  ↳ Catalysts tab (Briefing)", "worldmap": "World Map", "pilot": "Macro Pilot",
                 "rates": "Interest Rates", "indicators": "Indicators", "technicals": "Technicals & Seasonality", "seasonality": "  ↳ Seasonality tab", "bonds": "Bonds & Credit",
                 "fx": "Currency Strength", "cot": "COT Positioning", "roc": "  ↳ Trend Reset tab",
                 "predictions": "Prediction Markets", "nowcasts": "Nowcasts & Stress", "desk": "Vol · Regime · Execution",
                 "opportunities": "Trade Ideas", "performance": "Performance", "today": "Today",
                 "plan": "Game Plan", "interview": "Interview Prep"}
        pick = st.selectbox("Page", list(names), format_func=names.get, key="learn_page")
        explain(pick, expanded=True)
    with t4:
        df = pd.DataFrame(learn.SOURCES, columns=["Source", "What it provides", "Notes"])
        st.dataframe(df, hide_index=True, **WIDE)
        tip("Run `python check_sources.py` in your terminal any time something looks off - it tests every source live "
            "and tells you exactly which one failed.")
    with t5:
        _tour_tab()


def _tour_tab() -> None:
    import tour
    st.markdown(f"**A narrated walkthrough of the whole terminal - {len(tour.EPISODES)} episodes, {tour.n_steps()} "
                "steps, in plain English.** Switch on **🎧 Audio tour** in the sidebar: a player appears bottom-right. "
                "Press Play and it opens each page, clicks the right tab, highlights exactly what it's describing and "
                "reads it out loud. Pause, skip, replay or change the speed any time; it remembers where you stopped.")
    st.caption("Tip: on a Mac, pick a nicer voice in System Settings → Accessibility → Spoken Content → System voice "
               "(e.g. 'Ava (Premium)'). To take it on the bus, download the plain-text script below and run "
               "`say -f macro_terminal_tour.txt -o tour.aiff` in Terminal to turn it into an audio file.")
    md = tour.transcript_md()
    txt = "\n\n".join(f"{ep['title']}.\n\n" + "\n".join(s_["say"] for s_ in ep["steps"]) for ep in tour.EPISODES)
    a, b = st.columns(2)
    a.download_button("Download transcript (.md)", md, "macro_terminal_tour.md", key="tour_md")
    b.download_button("Download plain-text script (for `say`)", txt, "macro_terminal_tour.txt", key="tour_txt")
    for ep in tour.EPISODES:
        with st.expander(f"{ep['title']} · {len(ep['steps'])} steps"):
            for i, s_ in enumerate(ep["steps"], 1):
                st.markdown(f"**{i}.** {s_['say']}  \n<span style='color:#8a8984;font-size:.78rem'>"
                            f"{s_['page']}{' → ' + s_['tab'] if s_['tab'] else ''}"
                            f"{' → ' + s_['find'] if s_['find'] and not s_['find'].startswith('css:') else ''}</span>",
                            unsafe_allow_html=True)
