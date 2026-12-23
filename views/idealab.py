"""Idea Lab: write an idea, lock it, test it on past releases, keep the result. Rules are in docs/designs/idea-lab.md."""
from __future__ import annotations

from ui import *  # noqa: F401,F403
import kalshi_history as kh
import release_history as rh
from analytics import idea_lab as lab

VERDICT = {"Pass": BULL, "Fail": BEAR, "Not enough data": "#e0a030"}


def _stamp() -> tuple:
    """Changes when either history file does, so cached releases are recalculated after an update."""
    return tuple(p.stat().st_mtime if p.exists() else 0 for p in (kh.DB, rh.DB))


@st.cache_data(show_spinner="Reading past releases...")
def _releases(name: str, versus: str, stamp: tuple) -> pd.DataFrame:
    return lab.releases(name, versus, rh.connect(), kh.connect())


def _bars(ticker: str) -> pd.DataFrame:
    r = dl.fetch_daily_ohlcv((ticker,), period="max")
    if not r.data or ticker not in r.data:
        raise lab.LabError(f"Yahoo has no prices for {ticker} right now. Try again in a few minutes.")
    return r.data[ticker]


def _update() -> None:
    with st.spinner("Adding new releases and odds. The very first download takes about 10 minutes."):
        problems = rh.update(rh.connect()) + kh.update(kh.connect(), say=lambda *_: None)
    for p in problems:
        st.warning(p)
    if not problems:
        st.success("History is up to date.")


def _form(now: pd.Timestamp) -> None:
    a, b, c = st.columns(3)
    release = a.selectbox("Release", list(config.IDEA_RELEASES), key="lab_release")
    versus = b.selectbox("Compared with", list(lab.VERSUS), format_func=lambda k: lab.VERSUS[k], key="lab_versus")
    when = c.selectbox("When the number is", list(lab.WHEN), format_func=lambda k: lab.WHEN[k], key="lab_when")
    a, b, c = st.columns(3)
    market = a.selectbox("Market", list(config.IDEA_MARKETS), format_func=lambda k: f"{k} · {config.IDEA_MARKETS[k]}", key="lab_market")
    direction = b.selectbox("It then", [1, -1], format_func=lambda d: "rises" if d > 0 else "falls", key="lab_direction")
    hold = c.selectbox("Hold from the 9:30 open to", list(lab.HOLD), format_func=lambda k: lab.HOLD[k], key="lab_hold")
    idea = lab.Idea(release, versus, when, market, direction, hold)
    st.markdown(f"**Your idea:** {idea.text()}")

    rel, bars = _releases(release, versus, _stamp()), _bars(market)
    past = rel[(rel["released"] <= now) & (rel["released"] >= bars.index[0].tz_localize(lab.NY))].dropna(subset=["side"])
    n = int((lab.positions(idea, past["side"]) != 0).sum())
    line = int((past["side"] == 0).sum())
    st.caption((f"{n} past releases since {past['released'].min():%b %Y} fit" if n else "No past releases fit") + (f"; {line} came in line with expectations and aren't traded" if line else "")
               + f". An idea needs {config.IDEA_MIN_EVENTS} to pass" + ("." if n >= config.IDEA_MIN_EVENTS else ", so this one can't pass yet."))
    why = st.text_area("Why should this work?", key="lab_why", placeholder="One or two sentences, written before you see the result.")
    if st.button("Lock and test", type="primary", key="lab_go", help="The idea and its result are saved for good. They can't be edited or deleted."):
        with st.spinner("Testing..."):
            st.session_state["lab_show"] = lab.lock_and_test(lab.connect(), idea, why, rel, bars, now)


def _table(t: pd.DataFrame) -> None:
    show = pd.DataFrame({"Released": t["released"].dt.strftime("%Y-%m-%d"), "Number": t["number"], "Expected": t["expected"],
                         "Position": np.where(t["pos"] > 0, "Long", "Short"), "Exit": t["exit"].dt.strftime("%Y-%m-%d"),
                         "Jump at the open": t["jump"], "Market move": t["ret"], "Result after costs": t["net"]})
    st.dataframe(show.iloc[::-1].style.format({"Number": "{:,.1f}", "Expected": "{:,.2f}", "Jump at the open": "{:+.2f}%",
                                               "Market move": "{:+.2f}%", "Result after costs": "{:+.2f}%"}), hide_index=True, **WIDE)


def _result(r: dict, now: pd.Timestamp) -> None:
    st.subheader(f"Idea {r['id']}: {r['verdict']}")
    st.markdown(r["idea"].text())
    st.caption(f"Why: {r['why']} · Locked {r['locked_at'].tz_convert(lab.NY):%b %d, %Y %I:%M %p} ET")
    pct = lambda v, d=3: "n/a" if pd.isna(v) else f"{v:+.{d}f}%"
    kpi_row([kpi("Verdict", r["verdict"], f"{r['tries']} idea{'s' if r['tries'] != 1 else ''} tried on {r['idea'].release}", VERDICT[r["verdict"]]),
             kpi("Made money", f"{r['right']} of {r['n']}", "trades, after costs"),
             kpi("Average trade", pct(r["avg"]), f"after {config.IDEA_COST_PCT:.2f}% costs", BULL if r["avg"] > 0 else BEAR),
             kpi("The reaction", pct(r["reaction"]), "prior close to open; not tradable")], 4)
    st.markdown("\n".join(f"- {'✅' if ok else '❌'} {name}: **{value}**" for name, ok, value in r["checks"]))
    if r["left_out"]:
        st.caption("Left out: " + ", ".join(f"{v} with {k}" if k.startswith("no ") else f"{v} {k}" for k, v in r["left_out"].items()) + ".")
    with st.expander("Every past trade"):
        _table(r["trades"])
    try:
        i = r["idea"]
        live = lab.since_locked(r, _releases(i.release, i.versus, _stamp()), _bars(i.market), now)
    except lab.LabError as e:
        st.caption(f"Results since locking aren't available: {e}")
        return
    if live.empty:
        st.caption("Since locking: no finished trades yet. New releases are added here after you press Update history.")
    else:
        st.markdown(f"**Since locking:** {int((live['net'] > 0).sum())} of {len(live)} made money, {live['net'].mean():+.3f}% a trade")
        _table(live)


def render(demo: bool) -> None:
    page_header("Idea Lab", "Write an idea, lock it, then see how it did on past US data releases. Every idea stays in the log, "
                "including the ones that fail.", demo)
    explain("ideas")
    if demo:
        st.info("Idea Lab uses the real history saved on this Mac, so it isn't available with demo data.")
        return
    now = pd.Timestamp.now(tz=lab.NY)
    if st.button("Update history", key="lab_update", help="Adds new data releases and Kalshi odds. Usually takes about 20 seconds."):
        _update()
    try:
        _form(now)
    except lab.LabError as e:
        st.warning(str(e))
    log = lab.load(lab.connect())
    if not log:
        st.info("No ideas yet. Your first one appears here once you lock it.")
        return
    st.divider()
    ids = [r["id"] for r in log]
    if st.session_state.get("lab_show") not in ids:
        st.session_state["lab_show"] = ids[0]
    st.selectbox("Show idea", ids, key="lab_show", format_func=lambda i: f"{i} · {next(r['idea'].text() for r in log if r['id'] == i)}")
    _result(next(r for r in log if r["id"] == st.session_state["lab_show"]), now)
    st.subheader("Log")
    st.dataframe(pd.DataFrame([{"#": r["id"], "Locked": r["locked_at"].strftime("%Y-%m-%d"), "Verdict": r["verdict"],
                                "Made money": f"{r['right']} of {r['n']}", "Average trade": f"{r['avg']:+.3f}%" if r["n"] else "n/a",
                                "Luck": f"{r['luck'] * 100:.1f}%" if np.isfinite(r["luck"]) else "n/a",
                                "Idea": r["idea"].text()} for r in log]), hide_index=True, **WIDE)
    tip("A Pass means worth watching, not trade it. Verdicts are recalculated as you add ideas, because each try makes a lucky one likelier.")
