"""Today: your daily driver - routine, morning-numbers quiz, scored market calls, release predictions, week in review."""
from __future__ import annotations

import random

from ui import *  # noqa: F401,F403
import curriculum as cur
import pipeline
import progress as pg
from analytics import coach
from views.events import _fmt


def current_week(day: pd.Timestamp | None = None) -> dict | None:
    day = (day or pd.Timestamp.now(tz="America/New_York").tz_localize(None)).normalize()
    for w in cur.PLAN:
        if w["start"] <= day <= w["end"]:
            return w
    return cur.PLAN[0] if day < cur.PLAN[0]["start"] else None


def _cb_daily(demo, day, item, key):
    pg.daily_toggle(demo, day, item, st.session_state[key])


def _cb_plan(demo, tid, key):
    pg.toggle(demo, "plan", tid, st.session_state[key])


def link_text(link: str) -> str:
    if link in cur.RESOURCES:
        name, _, url, *_ = cur.RESOURCES[link]
        return f"[{name}]({url})" if url else f"*{name}*"
    pages = {"today": "Today", "rates": "Interest Rates", "bonds": "Bonds", "fx": "Currency Strength", "cot": "COT",
             "roc": "Trend Reset (ROC)", "desk": "Vol · Regime · Execution", "nowcasts": "Nowcasts & Stress",
             "opportunities": "Opportunities", "briefing": "Morning Briefing", "interview": "Interview Prep",
             "performance": "Performance", "learn": "Learn & Glossary", "predictions": "Prediction Markets"}
    return f"→ {pages[link]} page" if link in pages else ""


def render(demo: bool) -> None:
    page_header("Today", "Your daily driver: the routine, a recall quiz on the numbers that matter, your scored market "
                "calls and release predictions, and a Friday week-in-review.", demo)
    explain("today")
    d = pg.load(demo)
    day = pg.today()
    w = current_week()
    done_today = set(d["daily"].get(day, []))
    closed = [c for c in d["calls"] if c["status"] == "closed"]
    hr = np.mean([c["hit"] for c in closed]) * 100 if closed else None
    left = (cur.DEPARTURE - pd.Timestamp(day)).days
    rd = coach.readiness(d, len(cur.QUESTIONS), sum(len(x["tasks"]) for x in cur.PLAN))
    kpi_row([kpi("Streak", f"{pg.streak(d)} day{'' if pg.streak(d) == 1 else 's'}", "days in a row with routine work", BULL if pg.streak(d) >= 3 else ""),
             kpi("Routine today", f"{len(done_today)}/{len(cur.DAILY)}", "items checked off"),
             kpi("Call hit rate", f"{hr:.0f}%" if hr is not None else "-", f"{len(closed)} graded calls · 50% = coin flip",
                 (BULL if hr >= 50 else BEAR) if hr is not None else ""),
             kpi("Interview readiness", f"{rd['total']:.0f}/100", "see Game Plan for the breakdown", INFO),
             kpi("Days to departure", f"{left}", f"until {cur.DEPARTURE:%b %d}", STATUS["warning"] if left < 21 else "")])
    if w:
        st.markdown(card(f"Week {w['n']} of {cur.WEEKS} · {w['start']:%b %d}-{w['end']:%b %d} · {w['theme']}",
                         f"<div style='padding:4px 0 8px'>{w['why']}<br><b>This week's deliverable:</b> "
                         f"{w['deliverable']}</div>"), unsafe_allow_html=True)

    a, b = st.columns([1, 1.15])
    with a:
        st.subheader("Daily routine")
        for item, text, how in cur.DAILY:
            k = f"d_{day}_{item}"
            st.checkbox(text, value=item in done_today, key=k, help=how, on_change=_cb_daily, args=(demo, day, item, k))
        if w:
            st.subheader(f"This week's plan · {sum(t['id'] in d['plan'] for t in w['tasks'])}/{len(w['tasks'])} done")
            for t in w["tasks"]:
                k = f"p_{t['id']}"
                st.checkbox(f"**{t['track']}** · {t['text']}", value=t["id"] in d["plan"], key=k,
                            on_change=_cb_plan, args=(demo, t["id"], k))
                lt = link_text(t["link"])
                if lt:
                    st.caption(lt)
    with b:
        _quiz(demo, d)
        _qotd(d, w)
    st.divider()
    _wrap(demo, d)
    st.divider()
    _calls(demo, d)
    st.divider()
    _predictions(demo, d)
    st.divider()
    _review(demo, d, w)


# ------------------------------------------------------------------ morning numbers quiz
def _quiz(demo: bool, d: dict) -> None:
    st.subheader("Morning numbers quiz")
    tip("Write the numbers in your notebook first, then test your recall here. Interviewers expect you to know these "
        "within a few bp / a few %. Tolerances are shown after you submit.")
    keys = tuple(dict.fromkeys(src for _, _, src, *_ in cur.QUIZ_ITEMS))
    cl, warns = pipeline.closes(demo, keys, "1mo")
    levels = {k: (float(s.iloc[-1]), s.index[-1]) for k, s in cl.items() if len(s)}
    if "quiz_seed" not in st.session_state:
        st.session_state["quiz_seed"] = random.randint(0, 10**6)
    items = coach.build_quiz(levels, cur.QUIZ_ITEMS, 6, st.session_state["quiz_seed"])
    if not items:
        st.info("Quiz needs market data - unavailable right now.")
        return
    with st.form("quiz_form"):
        guesses = {it[0]: st.number_input(it[1], value=None, format="%.3f", key=f"qz_{it[0]}",
                                          placeholder="your number") for it in items}
        sent = st.form_submit_button("Check my numbers")
    if sent:
        rows, score = [], 0
        for qid, label, src, tol, unit, why in items:
            val, asof = levels[src]
            g = guesses[qid]
            ok, t = coach.quiz_answer(val, g, tol, unit) if g is not None else (False, abs(val) * tol if unit == "rel" else tol)
            score += ok
            rows.append({"": "✅" if ok else "❌", "Item": label, "Your answer": "-" if g is None else f"{g:,.3f}",
                         "Actual": f"{val:,.3f}", "Allowed ±": f"{t:,.3f}", "As of": f"{asof:%b %d}", "Why it matters": why})
        pg.append(demo, "quiz", {"date": pg.today(), "score": score, "n": len(items)})
        st.markdown(f"**{score}/{len(items)} correct.** " + ("Sharp. " if score == len(items) else
                    "Re-read the misses on the Briefing and say each number out loud with its one-line driver."))
        st.dataframe(pd.DataFrame(rows), hide_index=True, **WIDE)
        st.session_state["quiz_seed"] = random.randint(0, 10**6)
    hist = d["quiz"][-14:]
    if hist:
        st.caption("Recent scores: " + " · ".join(f"{x['score']}/{x['n']}" for x in hist))


def question_of_day(d: dict, day: str) -> tuple:
    """Least-practiced question first; rotates daily among the weakest few so it's not always the same one."""
    from views.interview import _order
    qs = _order(d, ["Fit", "Markets", "Technical", "Sales", "Math"])
    return qs[pd.Timestamp(day).day_of_year % min(5, len(qs))]


def _qotd(d: dict, w: dict | None) -> None:
    q = question_of_day(d, pg.today())
    st.markdown(card("Question of the day", f"<div style='padding:4px 0 2px;font-size:1.02rem'><b>{q[2]}</b></div>"
                     f"<div class='muted' style='font-size:.8rem;padding-bottom:8px'>{q[1]} · say it out loud, then "
                     f"practice and self-grade it on Interview Prep</div>"), unsafe_allow_html=True)
    if w:
        res = list(dict.fromkeys(t["link"] for t in w["tasks"] if t["link"] in cur.RESOURCES))
        if res:
            rows = "".join(f"<div class='crow' style='grid-template-columns:1fr auto'><div>"
                           + (f"<a href='{cur.RESOURCES[r][2]}' target='_blank'>{cur.RESOURCES[r][0]}</a>"
                              if cur.RESOURCES[r][2] else cur.RESOURCES[r][0])
                           + f"<span class='sub'>{cur.RESOURCES[r][5]}</span></div><div class='muted'>"
                           f"{cur.RESOURCES[r][1]}</div></div>" for r in res)
            st.markdown(card(f"This week's listen / watch / read", rows), unsafe_allow_html=True)


# ------------------------------------------------------------------ market calls
def _calls(demo: bool, d: dict) -> None:
    st.subheader("My market calls")
    tip("Make a directional call, then the app grades it automatically against real closing prices when the horizon "
        "ends. Over 30+ calls your hit rate becomes a real track record - something you can talk about in interviews.")
    tickers = tuple(coach.CALL_ASSETS.values())
    cl, warns = pipeline.closes(demo, tickers, "6mo")
    changed = False
    for i, c in enumerate(d["calls"]):
        g = coach.grade_call(c, cl.get(c["ticker"]))
        if g != c:
            d["calls"][i], changed = g, True
    if changed:
        pg.save(demo, d)
    lv = {a: cl[t].dropna().iloc[-1] for a, t in coach.CALL_ASSETS.items() if t in cl and not cl[t].dropna().empty}
    st.caption("Latest levels (set your invalidation against these): "
               + " · ".join(f"{a} {v:,.4g}" for a, v in lv.items()))
    with st.form("call_form", clear_on_submit=True):
        st.markdown("**Pitch a trade** - all four institutional fields are required, like a real desk pitch")
        c1, c2, c3, c4 = st.columns([1.4, 0.8, 1, 0.9])
        asset = c1.selectbox("Market", list(coach.CALL_ASSETS))
        direction = c2.radio("Direction", ["Up", "Down"], horizontal=True)
        horizon = c3.selectbox("Horizon", list(coach.HORIZONS), index=1)
        conv = c4.slider("Conviction", 1, 5, 3)
        catalyst = st.text_area("1 · Catalyst & variant view", height=70,
                                placeholder="What moves it, when, and why the market has it wrong. e.g. 'Dec 10 CPI: "
                                            "Cleveland nowcast is 0.1 above consensus - market under-prices a hot print'")
        e1, e2 = st.columns([1, 1])
        expression = e1.selectbox("2 · Trade expression", coach.EXPRESSIONS)
        stop = e2.number_input("3 · Invalidation / stop level", value=0.0, format="%.4f",
                               help="The price where your thesis is WRONG (not just where you're down). Up call: "
                                    "below today's level. Down call: above it.")
        risk = st.text_input("4 · Key cross-asset risk", placeholder="e.g. a hawkish Fed repricing lifts real yields")
        reason = st.text_input("Anything else? (optional notes)", placeholder="e.g. COT crowded short -> squeeze")
        if st.form_submit_button("Log pitch", type="primary"):
            s = cl.get(coach.CALL_ASSETS[asset])
            if s is None or s.dropna().empty:
                st.error("No price for that market right now - try again later.")
            else:
                entry = float(s.dropna().iloc[-1])
                pitch = {"catalyst": catalyst, "expression": expression, "stop": stop or None, "risk": risk}
                errs = coach.validate_pitch(direction, entry, {**pitch, "stop": stop or np.nan})
                if errs:
                    st.error("Not logged - tighten the pitch:\n\n" + "\n".join(f"- {e}" for e in errs))
                else:
                    pg.append(demo, "calls", coach.new_call(asset, coach.CALL_ASSETS[asset], direction, horizon, conv,
                                                            reason or catalyst, s, pitch=pitch))
                    rr = abs(entry - stop)
                    st.success(f"Logged: {asset} {direction} over {horizon} via {expression}. Entry {entry:,.4g}, "
                               f"invalidation {stop:,.4g} ({rr / entry * 100:.2f}% away). A close through it grades "
                               "the call as a miss immediately.")
                    d = pg.load(demo)
    calls = d["calls"]
    if not calls:
        st.caption("No calls yet - make your first one above.")
        return
    stt = coach.call_stats(calls)
    if stt["n_closed"]:
        p = stt.get("p_value")
        verdict = ("Too few calls to judge yet" if stt["n_closed"] < 10 else
                   "Likely real skill (p < 5%)" if p < 0.05 else "Not yet distinguishable from luck")
        kpi_row([kpi("Graded calls", f"{stt['n_closed']}", f"{stt['n_open']} still open · {stt.get('invalidated', 0)} "
                     "stopped out"),
                 kpi("Hit rate", f"{stt['hit_rate']:.0f}%", "vs 50% for a coin flip", BULL if stt["hit_rate"] >= 50 else BEAR),
                 kpi("Luck check", f"p = {p:.2f}", f"{verdict} · N_eff {stt.get('n_eff', stt['n_closed']):.1f}",
                     BULL if p < 0.05 and stt["n_closed"] >= 10 else ""),
                 kpi("Full pitches", f"{stt.get('pitched', 0)}/{stt['n_closed']}", "graded calls with all 4 fields")])
        tip("The p-value is the chance a coin-flipper would do at least this well - computed on the effective number of "
            "independent calls (calls open together on related markets count as partly the same bet). Below 0.05 with "
            "20+ calls is strong evidence of skill.")
    df = pd.DataFrame(calls)
    op = df[df["status"] == "open"]
    if len(op):
        cols = ["made", "asset", "direction", "horizon", "conviction", "entry"] + \
               [c for c in ("stop", "expression", "catalyst", "risk") if c in op] + ["due"]
        show = op[cols].copy()
        if "mark_pct" in op:
            show.insert(6, "Move so far %", op["mark_pct"].round(2))
        st.markdown("**Open calls**")
        st.dataframe(show, hide_index=True, **WIDE)
    cd = df[df["status"] == "closed"]
    if len(cd):
        st.markdown("**Graded calls**")
        inv = cd["invalidated"].fillna(False).astype(bool) if "invalidated" in cd else pd.Series(False, index=cd.index)
        cd = cd.assign(result=np.where(cd["hit"], "✅ hit", np.where(inv, "🛑 invalidated", "❌ miss")))
        cols = ["made", "asset", "direction", "horizon", "conviction", "entry", "exit", "change_pct", "result"] + \
               [c for c in ("expression", "catalyst", "risk") if c in cd] + ["reason"]
        st.dataframe(cd[cols].iloc[::-1], hide_index=True, **WIDE)
        if "by_conviction" in stt and len(stt["by_conviction"]) > 1:
            bc = stt["by_conviction"]
            st.caption("Hit rate by conviction: " + " · ".join(f"{k}: {v['hit'] * 100:.0f}% ({v['n']})"
                                                             for k, v in bc.iterrows())
                       + " - if high-conviction calls aren't hitting more often, your conviction isn't calibrated yet.")


# ------------------------------------------------------------------ release predictions
def _predictions(demo: bool, d: dict) -> None:
    st.subheader("Data release predictions")
    tip("Before a release, call it Above / In line / Below the economists' consensus. That's exactly what desks do "
        "before CPI or payrolls. Graded automatically once the actual number is published.")
    sc, _, w = pipeline.surprises(demo, back=10)
    changed = False
    for i, p in enumerate(d["predictions"]):
        g = coach.grade_prediction(p, sc)
        if g != p:
            d["predictions"][i], changed = g, True
    if changed:
        pg.save(demo, d)
    have = {p["id"] for p in d["predictions"]}
    now = pd.Timestamp.now(tz="America/New_York").tz_localize(None)
    up = sc[(sc["actual"].isna()) & sc["expected"].notna() & (sc["time"] >= now - pd.Timedelta(hours=2))] \
        if len(sc) else sc
    up = up.sort_values("time").head(8) if len(up) else up
    if len(up):
        for _, r in up.iterrows():
            pid = f"{r['event']}|{r['region']}|{pd.Timestamp(r['time']):%Y-%m-%d}"
            c1, c2, c3 = st.columns([2.2, 1.6, 0.8])
            c1.markdown(f"**{r['region']} · {r['event']}**  \n<span class='muted'>{pd.Timestamp(r['time']):%a %b %d %H:%M}"
                        f" · consensus {_fmt(r['expected'])} · last {_fmt(r['last'])}</span>",
                        unsafe_allow_html=True)
            if pid in have:
                mine = next(p for p in d["predictions"] if p["id"] == pid)
                c2.markdown(f"Your call: **{mine['call']}**")
                continue
            ch = c2.radio("call", ["Above", "In line", "Below"], horizontal=True, key=f"pr_{pid}",
                          label_visibility="collapsed", index=None)
            if c3.button("Save", key=f"prs_{pid}") and ch:
                pg.append(demo, "predictions", coach.new_prediction(r.to_dict(), ch))
                st.rerun()
    else:
        st.caption("No upcoming releases with a consensus in the next few days.")
    done = [p for p in d["predictions"] if p["status"] == "closed"]
    if done:
        hits = np.mean([p["hit"] for p in done]) * 100
        st.markdown(f"**Your release record: {sum(p['hit'] for p in done)}/{len(done)} ({hits:.0f}%).** "
                    "Random guessing between three outcomes gets about 33%.")
        st.dataframe(pd.DataFrame(done)[["event", "region", "expected", "call", "actual", "outcome", "hit"]].iloc[::-1],
                     hide_index=True, **WIDE)


# ------------------------------------------------------------------ week in review
def _review(demo: bool, d: dict, w: dict | None) -> None:
    st.subheader("Week in review")
    tip("Every Friday: what moved, why, what you got right and wrong. These become your answers to 'what's the most "
        "interesting thing in markets right now?' - and your proof of work.")
    tick = tuple(t for t, _ in config.TAPE)
    cl, _ = pipeline.closes(demo, tick, "1mo")
    rows = []
    for t, label in config.TAPE:
        s = cl.get(t)
        if s is not None and len(s) >= 6:
            rows.append((label, (s.iloc[-1] / s.iloc[-6] - 1) * 100, s.iloc[-1]))
    rows.sort(key=lambda x: -abs(x[1]))
    _, sidx, _ = pipeline.surprises(demo)
    wk = pd.Timestamp(pg.today()) - pd.Timedelta(days=7)
    calls_wk = [c for c in d["calls"] if c["status"] == "closed" and pd.Timestamp(c["exit_date"]) >= wk]
    key = f"{pd.Timestamp(pg.today()):%G-W%V}"
    notes = st.text_area("Your notes: the 1-2 stories that mattered, what you learned, what you'd do differently",
                         value=d["reviews"].get(key, ""), height=120, key="rev_notes")
    md = [f"# Week in review - {pd.Timestamp(pg.today()):%b %d, %Y}", ""]
    if w:
        md += [f"**Plan week {w['n']}:** {w['theme']} - {sum(t['id'] in d['plan'] for t in w['tasks'])}/{len(w['tasks'])}"
               " tasks done", ""]
    md += ["## Biggest 5-day moves"] + [f"- {l}: {ch:+.2f}% (now {v:,.2f})" for l, ch, v in rows[:6]] + [""]
    if len(sidx):
        md += ["## Data surprises (avg score, -1 to +1)"] + [f"- {r['region']}: {r['score']:+.2f} ({r['n']} releases)"
                                                            for _, r in sidx.iterrows()] + [""]
    md += ["## My calls graded this week"] + ([f"- {c['asset']} {c['direction']} ({c['horizon']}): "
                                              f"{'HIT' if c['hit'] else 'MISS'} {c['change_pct']:+.2f}% - {c['reason']}"
                                              for c in calls_wk] or ["- none"]) + ["", "## Notes", notes or "-"]
    text = "\n".join(md)
    c1, c2 = st.columns(2)
    if c1.button("Save notes", key="rev_save"):
        d = pg.load(demo)
        d["reviews"][key] = notes
        pg.save(demo, d)
        st.success("Saved.")
    c2.download_button("Download week-in-review (.md)", text, file_name=f"week_in_review_{key}.md", key="rev_dl")
    with st.expander("Preview"):
        st.markdown(text)


# ------------------------------------------------------------------ 60-second market wrap drill
WRAP_SECTIONS = ["Equities", "2s10s & real yields", "DXY & JPY", "Credit", "Commodities", "#1 catalyst today"]

TIMER_HTML = """
<div id="w" style="font-family:-apple-system,Segoe UI,sans-serif;color:#e8e6e1;display:flex;align-items:center;gap:18px">
  <div id="t" style="font-size:44px;font-weight:700;font-variant-numeric:tabular-nums;min-width:110px">1:00</div>
  <div style="flex:1">
    <div style="height:10px;background:#2b2b29;border-radius:6px;overflow:hidden">
      <div id="bar" style="height:100%;width:100%;background:#1fb866;transition:width .25s linear"></div></div>
    <div id="cue" style="font-size:13px;color:#8a8984;margin-top:6px">Press start, then talk. ~10 seconds per section.</div>
  </div>
  <button id="go" style="background:#1fb866;color:#0e0e0d;border:0;border-radius:8px;padding:10px 18px;font-weight:700;
          cursor:pointer">Start</button>
</div>
<script>
const S = __SECTIONS__; let end = null, iv = null;
const t = document.getElementById('t'), bar = document.getElementById('bar'), cue = document.getElementById('cue'),
      go = document.getElementById('go');
function tick() {
  const left = Math.max(0, (end - Date.now()) / 1000), el = 60 - left;
  t.textContent = '0:' + String(Math.ceil(left)).padStart(2, '0');
  bar.style.width = (left / 60 * 100) + '%';
  bar.style.background = left > 20 ? '#1fb866' : left > 10 ? '#e0a030' : '#e66767';
  cue.textContent = left > 0 ? 'Now: ' + S[Math.min(S.length - 1, Math.floor(el / 10))] : 'Time! Rate yourself below.';
  if (left <= 0) { clearInterval(iv); iv = null; go.textContent = 'Again'; }
}
go.onclick = () => { end = Date.now() + 60000; if (iv) clearInterval(iv); iv = setInterval(tick, 200); go.textContent = 'Restart'; tick(); };
</script>
"""


def _wrap_key(demo: bool) -> list[tuple[str, str]]:
    """Live answer key for the wrap - revealed after the drill."""
    from analytics import briefing as br, fixedincome as fi
    px = dl.fetch_daily_ohlcv(("ES=F", "NQ=F", "DX-Y.NYB", "USDJPY=X", "CL=F", "GC=F", "HG=F"), period="1mo", demo=demo)
    fr = dl.fetch_fred(("DGS2", "DGS10", "DFII10", "BAMLH0A0HYM2"), demo=demo)
    P, F = px.data or {}, fr.data or {}

    def chg(t):
        c = P[t]["Close"].dropna() if t in P else None
        return (c.iloc[-1], (c.iloc[-1] / c.iloc[-2] - 1) * 100) if c is not None and len(c) > 1 else (np.nan, np.nan)

    def lvl(k):
        s = F.get(k)
        return (s.dropna().iloc[-1], (s.dropna().iloc[-1] - s.dropna().iloc[-2]) * 100) if s is not None and len(s.dropna()) > 1 else (np.nan, np.nan)
    es, nq, dx, jy, cl, gc, hg = (chg(t) for t in ("ES=F", "NQ=F", "DX-Y.NYB", "USDJPY=X", "CL=F", "GC=F", "HG=F"))
    out = [("Equities", f"S&P fut {es[0]:,.0f} ({es[1]:+.2f}%), Nasdaq fut {nq[0]:,.0f} ({nq[1]:+.2f}%)")]
    if {"DGS2", "DGS10"} <= set(F):
        cs = fi.curve_structure(F["DGS2"], F["DGS10"], F["DGS10"]).iloc[-2:]["2s10s"]
        r10 = lvl("DFII10")
        out.append(("2s10s & real yields", f"2s10s {cs.iloc[-1]:+.0f}bp ({cs.iloc[-1] - cs.iloc[-2]:+.1f}bp), 10Y real "
                                           f"{r10[0]:.2f}% ({r10[1]:+.1f}bp)"))
    out.append(("DXY & JPY", f"DXY {dx[0]:.2f} ({dx[1]:+.2f}%), USD/JPY {jy[0]:.2f} ({jy[1]:+.2f}%)"))
    hy = lvl("BAMLH0A0HYM2")
    out.append(("Credit", f"HY OAS {hy[0] * 100:.0f}bp ({hy[1]:+.0f}bp)"))
    out.append(("Commodities", f"WTI ${cl[0]:.2f} ({cl[1]:+.2f}%), gold ${gc[0]:,.0f} ({gc[1]:+.2f}%), copper "
                               f"${hg[0]:.2f} ({hg[1]:+.2f}%)"))
    ev = br.next_events(n=1)
    if ev:
        e = ev[0]
        when = "today" if e["days"] == 0 else f"in {e['days']}d"
        out.append(("#1 catalyst today", f"{e['event']} - {e['date']:%a %b %d} {e['time']} ET ({when})"))
    else:
        out.append(("#1 catalyst today", "No scheduled macro event - check the Catalysts tab"))
    return out


def _wrap(demo: bool, d: dict) -> None:
    st.subheader("60-second market wrap")
    tip("The 'walk me through the markets this morning' question, under time pressure. Hit each section in ~10 seconds: "
        "level, move, and the ONE reason. Then reveal the live numbers and grade yourself honestly.")
    a, b = st.columns([1.25, 1])
    with a:
        import json as _json
        import streamlit.components.v1 as components
        components.html(TIMER_HTML.replace("__SECTIONS__", _json.dumps(WRAP_SECTIONS)), height=84)
        st.markdown(" | ".join(f"**{x}**" for x in WRAP_SECTIONS))
        with st.expander("Reveal the live answer key (after you've talked)"):
            for k, v in _wrap_key(demo):
                st.markdown(f"- **{k}:** {v}")
    with b:
        with st.form("wrap_log", clear_on_submit=True):
            hit = st.multiselect("Sections I covered with a level AND a reason", WRAP_SECTIONS)
            c1, c2 = st.columns(2)
            in_time = c1.radio("Finished inside 60s?", ["Yes", "No"], horizontal=True)
            clarity = c2.slider("Clarity (1-5)", 1, 5, 3)
            if st.form_submit_button("Log this wrap"):
                pg.append(demo, "drills", {"kind": "wrap", "date": pg.today(), "sections": hit,
                                           "covered": len(hit), "in_time": in_time == "Yes", "clarity": clarity})
                st.success(f"Logged: {len(hit)}/{len(WRAP_SECTIONS)} sections, clarity {clarity}/5.")
                d = pg.load(demo)
        wr = [x for x in d.get("drills", []) if x.get("kind") == "wrap"]
        if wr:
            last5 = wr[-5:]
            st.caption(f"{len(wr)} wraps logged · last 5: avg {np.mean([x['covered'] for x in last5]):.1f}/"
                       f"{len(WRAP_SECTIONS)} sections, {np.mean([x['in_time'] for x in last5]):.0%} on time, clarity "
                       f"{np.mean([x['clarity'] for x in last5]):.1f}/5")
