"""Game Plan: the 13-week path to a Boston S&T seat before March 1, the resource library, a networking tracker and
your project story."""
from __future__ import annotations

from ui import *  # noqa: F401,F403
import curriculum as cur
import progress as pg
from analytics import coach
from views.today import _cb_plan, current_week, link_text

TRACK_COLORS = {"Markets": "#2a78d6", "Interview": "#1fb866", "Career": "#f5a623", "Licensing": "#9b6bd6",
                "Build": "#e5484d"}

MD_COLORS = {"Markets": "blue", "Interview": "green", "Career": "orange", "Licensing": "violet", "Build": "red"}

RESUME = ("Built **Macro Terminal**, a Python/Streamlit cross-asset market terminal (19 pages) pulling 15+ free "
          "official data sources (FRED, US Treasury, ECB, CFTC, SEC EDGAR, Kalshi, Cboe) - with a rules-based "
          "signal engine (trend, momentum, positioning, carry, macro surprises), ATR-based trade scoring, and a "
          "self-graded journal tracking the hit rate of my own market calls.")
DEMO_SCRIPT = [
    ("0:00-0:20", "Why I built it", "\"I wanted a Bloomberg-style morning routine I could run myself, and a way to "
                                    "prove I can make calls - so every call I make is logged and graded automatically.\""),
    ("0:20-0:50", "Morning Briefing", "Walk desk by desk: rates -> dollar -> equities -> commodities -> credit. Quote "
                                      "today's 2Y and 10Y and say what moved them."),
    ("0:50-1:20", "One deep page", "Pick the one that fits the desk you're interviewing for: Prediction Markets vs "
                                   "futures for rates, COT for macro/commodities, Vol for equity derivatives."),
    ("1:20-1:45", "Your track record", "Today page: X calls, Y% hit rate, the luck check. Say what you learned "
                                       "(e.g. your high-conviction calls on rates hit more than FX)."),
    ("1:45-2:00", "Close", "\"It's taught me to think in terms of what's priced versus what I expect - which is what "
                           "I want to do every day on a desk.\""),
]


def render(demo: bool) -> None:
    _render(demo)
    backup(demo)


def _render(demo: bool) -> None:
    page_header("Game Plan", "Thirteen weeks from Nov 30 to Feb 28: build market fluency, interview readiness and a "
                "real track record, while working your network for a winter seat and a full-time role next fall.", demo)
    explain("plan")
    d = pg.load(demo)
    tasks = [t for w in cur.PLAN for t in w["tasks"]]
    rd = coach.readiness(d, len(cur.QUESTIONS), len(tasks))
    t1, t2, t3, t4 = st.tabs(["13-week plan", "Resource library", "Networking tracker", "Your story & demo"])
    with t1:
        _overview(d, rd, tasks)
        w_now = current_week()
        for w in cur.PLAN:
            done = sum(t["id"] in d["plan"] for t in w["tasks"])
            label = (f"Week {w['n']} · {w['start']:%b %d}-{w['end']:%b %d} · {w['theme']}  —  {done}/{len(w['tasks'])}"
                     + ("  ← this week" if w_now and w is w_now else ""))
            with st.expander(label, expanded=bool(w_now and w is w_now)):
                st.markdown(f"*Why this week:* {w['why']}")
                for t in w["tasks"]:
                    k = f"gp_{t['id']}"
                    st.checkbox(f":{MD_COLORS[t['track']]}[**{t['track']}**] {t['text']}",
                                value=t["id"] in d["plan"], key=k, on_change=_cb_plan, args=(demo, t["id"], k))
                    lt = link_text(t["link"])
                    if lt:
                        st.caption(lt)
                st.markdown(f"**Deliverable:** {w['deliverable']}")
    with t2:
        _library()
    with t3:
        _network(demo, d)
    with t4:
        _story(d)


def _overview(d: dict, rd: dict, tasks: list) -> None:
    left = (cur.DEPARTURE - pd.Timestamp(pg.today())).days
    by_track = {}
    for t in tasks:
        a = by_track.setdefault(t["track"], [0, 0])
        a[1] += 1
        a[0] += t["id"] in d["plan"]
    kpi_row([kpi("Interview readiness", f"{rd['total']:.0f}/100", "average of the five areas below", INFO),
             kpi("Plan progress", f"{len(d['plan'])}/{len(tasks)}", "tasks completed"),
             kpi("Days to departure", f"{left}", f"leave for baseball {cur.DEPARTURE:%b %d}")])
    a, b = st.columns(2)
    with a:
        rows = "".join(f"<div class='fbar' style='grid-template-columns:150px 1fr 44px'><span>{k}</span><div class='track'>"
                       f"<div class='fill' style='left:0;width:{v:.0f}%;background:{INFO}'></div></div>"
                       f"<span style='text-align:right'>{v:.0f}</span></div><div class='muted' style='font-size:.72rem;"
                       f"margin:-2px 0 6px 0'>{why}</div>" for k, (v, why) in rd["areas"].items())
        st.markdown(card("Readiness by area (0-100)", rows), unsafe_allow_html=True)
    with b:
        rows = "".join(f"<div class='fbar' style='grid-template-columns:150px 1fr 44px'><span>{k}</span><div class='track'>"
                       f"<div class='fill' style='left:0;width:{x / n * 100:.0f}%;background:{TRACK_COLORS[k]}'></div>"
                       f"</div><span style='text-align:right'>{x}/{n}</span></div>" for k, (x, n) in by_track.items())
        st.markdown(card("Plan progress by track", rows), unsafe_allow_html=True)
    tip("Readiness only counts what you've actually done in the app (quizzes, drills, practiced answers, graded calls, "
        "plan tasks). It's a coach, not a judgment - the lowest bar is where tomorrow's 20 minutes should go.")


def _library() -> None:
    types = sorted({r[1] for r in cur.RESOURCES.values()})
    pick = st.multiselect("Type", types, default=[], placeholder="All types", key="lib_type")
    for rid, (name, typ, url, cost, what, how) in cur.RESOURCES.items():
        if pick and typ not in pick:
            continue
        title = f"[{name}]({url})" if url else name
        st.markdown(f"**{title}** · <span class='muted'>{typ} · {cost}</span>  \n{what}  \n💡 *How to use it:* {how}",
                    unsafe_allow_html=True)
    tip("Books have no link on purpose - pick whatever format you like (library, Kindle, used). Podcasts/YouTube links "
        "go to the show; a few go to a search page where the exact channel URL couldn't be verified.")


STAGES = ["To contact", "Emailed", "Replied", "Call scheduled", "Talked", "Follow-up sent", "Referral / intro", "Offer"]


def _network(demo: bool, d: dict) -> None:
    st.markdown("Track every outreach. Rule of thumb: **5 new emails a week, follow up after 5 business days, thank-you "
                "within 24 hours, and ask every contact for one more name.**")
    cols = ["Name", "Firm", "Role", "How I know them", "Stage", "Last contact", "Next step", "Next date", "Notes"]
    df = pd.DataFrame(d["contacts"], columns=cols) if d["contacts"] else pd.DataFrame(columns=cols)
    for c in ("Last contact", "Next date"):
        df[c] = pd.to_datetime(df[c], errors="coerce")
    ed = st.data_editor(df, num_rows="dynamic", hide_index=True, key="net_ed", **WIDE,
                        column_config={"Stage": st.column_config.SelectboxColumn(options=STAGES),
                                       "Last contact": st.column_config.DateColumn(),
                                       "Next date": st.column_config.DateColumn()})
    if st.button("Save tracker", key="net_save"):
        out = ed.copy()
        for c in ("Last contact", "Next date"):
            out[c] = pd.to_datetime(out[c], errors="coerce").dt.strftime("%Y-%m-%d")
        d = pg.load(demo)
        d["contacts"] = out.where(out.notna(), None).to_dict("records")
        pg.save(demo, d)
        st.success(f"Saved {len(out)} contacts.")
    if len(df):
        due = df[pd.to_datetime(df["Next date"], errors="coerce") <= pd.Timestamp(pg.today())]
        if len(due):
            st.warning(f"{len(due)} follow-up(s) due: " + ", ".join(f"{r['Name']} ({r['Firm']})" for _, r in due.iterrows()))
        st.caption(" · ".join(f"{s}: {(df['Stage'] == s).sum()}" for s in STAGES if (df["Stage"] == s).any()))


def _story(d: dict) -> None:
    st.markdown("#### Résumé bullet (draft - edit to taste)")
    st.code(RESUME.replace("**", ""), language=None)
    st.markdown("#### 2-minute interview demo")
    for t, what, say in DEMO_SCRIPT:
        st.markdown(f"**{t} · {what}** — {say}")
    closed = [c for c in d["calls"] if c["status"] == "closed"]
    if closed:
        hr = np.mean([c["hit"] for c in closed]) * 100
        st.info(f"Your line for the track-record part right now: \"I've logged {len(closed)} graded calls with a "
                f"{hr:.0f}% hit rate.\" Keep adding calls - 30+ makes it a real statistic.")
    tip("Interviewers remember stories, not features. Lead with why you built it and what it taught you; show one "
        "page deeply rather than ten pages quickly.")


def backup(demo: bool) -> None:
    """Download / restore everything you've logged (calls, plan, drills, contacts...) as one JSON file."""
    with st.expander("💾 Backup & restore your progress"):
        st.caption("Your progress lives in a local SQLite database (data/macro_terminal.db). Download a JSON backup "
                   "now and then - and before moving the app to a new machine or the cloud.")
        note = pg.migration_note(demo)
        if note:
            st.caption(f"Storage: {note}")
        st.download_button("Download backup (.json)", pg.export_json(demo),
                           f"macro_terminal_backup_{pg.today()}.json", "application/json", key="pg_backup")
        up = st.file_uploader("Restore from a backup", type="json", key="pg_restore")
        if up is not None and st.button("Restore (overwrites matching sections)", key="pg_restore_go"):
            try:
                n = pg.import_json(demo, up.getvalue().decode())
                st.success(f"Restored {n} sections.")
            except ValueError as e:
                st.error(f"That file isn't a valid backup: {e}")
