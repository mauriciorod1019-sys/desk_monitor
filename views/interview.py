"""Interview Prep: question bank with model frameworks, live market cheat sheet, trader mental math, pitch builder
and a timed mock interview."""
from __future__ import annotations

import random
import time

from ui import *  # noqa: F401,F403
import curriculum as cur
import pipeline
import progress as pg
from analytics import coach

CATS = ["Fit", "Markets", "Cross-asset", "Technical", "Sales", "Math"]


def render(demo: bool) -> None:
    page_header("Interview Prep", "Practice the four things S&T interviews test: fit, live market knowledge, "
                "technical understanding and quick math - plus pitching a trade.", demo)
    explain("interview")
    t1, t5, t2, t3, t4 = st.tabs(["Question bank", "Chain reactions", "Mental math", "Pitch builder", "Mock interview"])
    with t1:
        _bank(demo)
    with t5:
        _chain(demo)
    with t2:
        _math(demo)
    with t3:
        _pitch(demo)
    with t4:
        _mock(demo)


# ------------------------------------------------------------------ live cheat sheet
def cheat_sheet(demo: bool) -> None:
    cl, _ = pipeline.closes(demo, ("^TNX", "DGS2", "^GSPC", "DX-Y.NYB", "CL=F", "^VIX", "BAMLH0A0HYM2", "DFEDTARU"), "1mo")
    def lv(k, f):
        s = cl.get(k)
        return (f.format(s.iloc[-1]), f"{(s.iloc[-1] - s.iloc[-2]):+.2f} 1d") if s is not None and len(s) > 1 else ("-", "")
    items = [kpi(n, *lv(k, f)) for n, k, f in (("US 10Y", "^TNX", "{:.2f}%"), ("US 2Y", "DGS2", "{:.2f}%"),
                                                ("S&P 500", "^GSPC", "{:,.0f}"), ("DXY", "DX-Y.NYB", "{:.2f}"),
                                                ("WTI", "CL=F", "${:.2f}"), ("VIX", "^VIX", "{:.1f}"),
                                                ("HY spread", "BAMLH0A0HYM2", "{:.2f}%"), ("Fed upper", "DFEDTARU", "{:.2f}%"))]
    kpi_row(items, 8)
    path, effr, _ = pipeline.fed_path(demo)
    if not path.empty:
        m = path.iloc[0]
        tip(f"Fed pricing for {m['meeting']:%b %d}: {m['call']} ({m['direction']} odds {m['prob_move']:.0f}%), "
            f"implied {m['implied_rate']:.2f}%. Quote these live numbers in market answers - interviewers check.")


# ------------------------------------------------------------------ question bank
def _order(d: dict, cats: list[str]) -> list:
    """Unpracticed first, then lowest last self-grade, then oldest practice."""
    qs = [q for q in cur.QUESTIONS if q[1] in cats]
    def key(q):
        h = d["answers"].get(q[0], [])
        return (1 if h else 0, h[-1]["grade"] if h else 0, h[-1]["date"] if h else "")
    return sorted(qs, key=key)


def _bank(demo: bool) -> None:
    d = pg.load(demo)
    cats = st.multiselect("Categories", CATS, default=CATS, key="qb_cats")
    qs = _order(d, cats or CATS)
    practiced = sum(1 for q in cur.QUESTIONS if d["answers"].get(q[0]))
    st.caption(f"{practiced}/{len(cur.QUESTIONS)} questions practiced. Unpracticed and low-scored questions come first.")
    if not qs:
        return
    labels = {q[0]: f"[{q[1]}] {q[2]}" + (f"  ·  last {d['answers'][q[0]][-1]['grade']}/5" if d["answers"].get(q[0]) else "")
              for q in qs}
    qid = st.selectbox("Question", [q[0] for q in qs], format_func=labels.get, key="qb_pick")
    q = next(x for x in cur.QUESTIONS if x[0] == qid)
    st.markdown(f"### {q[2]}")
    if q[1] == "Markets":
        cheat_sheet(demo)
    st.markdown("**1. Say it out loud first** (time yourself - aim for 45-90 seconds). **2. Then type the short version:**")
    ans = st.text_area("Your answer", key=f"qb_ans_{qid}", height=120, placeholder="Bullet points are fine")
    with st.expander("Show the framework / model answer"):
        st.markdown(q[3])
        st.markdown(f"**Expect the follow-up:** {q[4]}")
    c1, c2 = st.columns([2, 1])
    grade = c1.select_slider("Self-grade", options=[1, 2, 3, 4, 5], value=3, key=f"qb_g_{qid}",
                             help="1 = couldn't answer · 3 = OK but rambled · 5 = crisp, specific, would impress")
    if c2.button("Save attempt", key=f"qb_s_{qid}"):
        d = pg.load(demo)
        d["answers"].setdefault(qid, []).append({"date": pg.today(), "grade": int(grade), "text": ans})
        pg.save(demo, d)
        st.success("Saved. Next question moved to the top of the list.")
    hist = d["answers"].get(qid, [])
    if hist:
        st.caption("Your history: " + " · ".join(f"{h['date']}: {h['grade']}/5" for h in hist[-6:]))
        with st.expander("Your previous answers"):
            for h in hist[::-1][:5]:
                st.markdown(f"*{h['date']} · {h['grade']}/5*  \n{h['text'] or '-'}")
    tip("What makes a 5: a direct first sentence, one specific number or example, and a clear 'so what'. Rambling "
        "and hedging are what interviewers mark down most.")


# ------------------------------------------------------------------ mental math
def _math(demo: bool) -> None:
    st.markdown("Trader-style arithmetic: percentages, bond P&L, fractions (bond prices trade in 32nds), price moves. "
                "Answer as fast as you can without a calculator.")
    ss = st.session_state
    n = st.select_slider("Problems per drill", [5, 10, 20], value=10, key="mm_n")
    if st.button("Start a new drill", key="mm_start") or "mm_probs" not in ss:
        rng = random.Random()
        ss["mm_probs"] = [coach.math_problem(rng) for _ in range(n)]
        ss["mm_i"], ss["mm_res"], ss["mm_t0"] = 0, [], time.time()
        ss.pop("mm_saved", None)
    probs, i = ss["mm_probs"], ss["mm_i"]
    if i < len(probs):
        p = probs[i]
        st.markdown(f"**Problem {i + 1}/{len(probs)}** · <span class='muted'>{p['kind']}</span>", unsafe_allow_html=True)
        st.markdown(f"## {p['q']}")
        with st.form(f"mm_form_{i}", clear_on_submit=True):
            g = st.number_input("Answer", value=None, format="%.4f", key=f"mm_in_{i}")
            if st.form_submit_button("Submit"):
                ok = g is not None and coach.check_math(p, g)
                ss["mm_res"].append({"Problem": p["q"], "Your answer": g, "Answer": round(p["a"], 4),
                                     "Correct": "✅" if ok else "❌", "Shortcut": p["how"]})
                ss["mm_i"] = i + 1
                st.rerun()
    else:
        secs = time.time() - ss["mm_t0"]
        res = ss["mm_res"]
        correct = sum(r["Correct"] == "✅" for r in res)
        if not ss.get("mm_saved"):
            pg.append(demo, "math", {"date": pg.today(), "correct": correct, "n": len(res), "secs": round(secs, 1)})
            ss["mm_saved"] = True
        kpi_row([kpi("Score", f"{correct}/{len(res)}", "correct", BULL if correct / len(res) >= 0.8 else BEAR),
                 kpi("Time", f"{secs:.0f}s", f"{secs / len(res):.1f}s per problem"),
                 kpi("Target", "<10s each, 90%+", "what trading screens roughly reward")])
        st.dataframe(pd.DataFrame(res), hide_index=True, **WIDE)
        if st.button("Go again", key="mm_again"):
            ss.pop("mm_probs", None)
            st.rerun()
    hist = pg.load(demo)["math"][-10:]
    if hist:
        st.caption("Recent drills: " + " · ".join(f"{h['correct']}/{h['n']} in {h['secs']:.0f}s" for h in hist))
    tip("Also drill on Zetamac (arithmetic.zetamac.com) for 2-minute sprints. Speed comes from tricks: split "
        "multiplications (47×23 = 47×20 + 47×3), use 10% then scale for percentages, memorize eighths/sixteenths.")


# ------------------------------------------------------------------ pitch builder
def _pitch(demo: bool) -> None:
    st.markdown("Build a 60-second trade pitch from a live idea. The structure interviewers want: **idea -> why now -> "
                "what's priced vs your view -> levels -> what proves you wrong -> positioning.**")
    sigs, _, _ = pipeline.signals(demo)
    if not sigs:
        st.info("No live opportunities right now - write your own pitch below.")
        s = None
    else:
        s = st.selectbox("Start from a live opportunity", sigs, key="pb_sig",
                         format_func=lambda x: f"{x.asset} {x.direction} · confidence {x.confidence:.0f}")
    sc, _, _ = pipeline.surprises(demo)
    up = sc[sc["actual"].isna() & sc["expected"].notna()].sort_values("time").head(3) if len(sc) else sc
    cat = "; ".join(f"{r['region']} {r['event']} ({pd.Timestamp(r['time']):%a %b %d})" for _, r in up.iterrows()) if len(up) else ""
    dec = 4 if s and s.entry < 10 else 2
    draft = "" if s is None else (
        f"IDEA: {'Buy' if s.direction == 'LONG' else 'Sell'} {s.asset}.\n"
        f"WHY NOW: {s.rationale[0] if s.rationale else '...'}\n"
        f"SUPPORT: {'; '.join(s.rationale[1:3]) or '...'}\n"
        f"WHAT'S PRICED vs MY VIEW: <what does the market expect, and why are you different?>\n"
        f"CATALYST: {cat or '<next data release / central bank meeting>'}\n"
        f"LEVELS: entry {s.entry:,.{dec}f}, stop {s.stop:,.{dec}f}, target {s.target:,.{dec}f} "
        f"(risk 1 to make {config.TARGET_ATR / config.STOP_ATR:.0f}).\n"
        f"WRONG IF: <the one thing that kills the thesis - often the stop level or a data outcome>\n"
        f"POSITIONING: <who's already in this trade? check the COT page>")
    txt = st.text_area("Your pitch (edit the draft - make it yours)", value=draft, height=230,
                       key=f"pb_txt_{s.asset if s else 'own'}")
    words = len(txt.split())
    st.caption(f"{words} words ≈ {words / 2.5:.0f} seconds spoken (150 words/min). Aim for 60-90 seconds.")
    if st.button("Save to my pitch notes", key="pb_save"):
        d = pg.load(demo)
        d["notes"][f"pitch_{pg.today()}_{s.asset if s else 'own'}"] = txt
        pg.save(demo, d)
        st.success("Saved.")
    tip("The 'what's priced' line is what separates a good pitch from a great one: show you know the consensus and "
        "why you disagree. Then always give a stop - traders care more about your risk than your upside.")


# ------------------------------------------------------------------ mock interview
def _mock(demo: bool) -> None:
    st.markdown("A timed mini-superday: 6 questions across fit, markets, technical, sales and math. Say each answer "
                "out loud (record yourself on your phone), then grade yourself.")
    ss = st.session_state
    if st.button("Start a new mock", key="mk_start") or "mk_qs" not in ss:
        rng = random.Random()
        pick = []
        for c in ["Fit", "Markets", "Cross-asset", "Technical", "Sales", "Math"]:
            pool = [q for q in cur.QUESTIONS if q[1] == c and q not in pick]
            pick.append(rng.choice(pool))
        ss["mk_qs"], ss["mk_i"], ss["mk_g"], ss["mk_t"] = pick, 0, [], time.time()
    qs, i = ss["mk_qs"], ss["mk_i"]
    if i < len(qs):
        q = qs[i]
        st.progress(i / len(qs), text=f"Question {i + 1} of {len(qs)} · {q[1]}")
        st.markdown(f"### {q[2]}")
        if q[1] == "Markets":
            cheat_sheet(demo)
        with st.expander("Reveal framework (after you've answered)"):
            st.markdown(q[3])
        g = st.select_slider("How did you do?", [1, 2, 3, 4, 5], value=3, key=f"mk_g_{i}")
        if st.button("Next question", key=f"mk_next_{i}"):
            ss["mk_g"].append((q[0], q[1], g))
            ss["mk_i"] = i + 1
            st.rerun()
    else:
        mins = (time.time() - ss["mk_t"]) / 60
        avg = np.mean([g for *_, g in ss["mk_g"]])
        if not ss.get("mk_saved"):
            d = pg.load(demo)
            for qid, _, g in ss["mk_g"]:
                d["answers"].setdefault(qid, []).append({"date": pg.today(), "grade": int(g), "text": "(mock)"})
            pg.save(demo, d)
            ss["mk_saved"] = True
        kpi_row([kpi("Average", f"{avg:.1f}/5", "self-graded", BULL if avg >= 4 else STATUS["warning"] if avg >= 3 else BEAR),
                 kpi("Time", f"{mins:.0f} min", "a real first round is 30 min")])
        weak = [x for x in ss["mk_g"] if x[2] <= 3]
        if weak:
            st.markdown("**Work on next:** " + "; ".join(next(q[2] for q in cur.QUESTIONS if q[0] == qid)
                                                         for qid, *_ in weak))
        if st.button("Reset", key="mk_reset"):
            for k in ("mk_qs", "mk_saved"):
                ss.pop(k, None)
            st.rerun()


# ------------------------------------------------------------------ cross-asset chain reactions
def _chain(demo: bool) -> None:
    st.markdown("**Rapid-fire transmission drills.** Read the scenario, call the first-hour move in each market, then "
                "check. The skill being tested is the *chain* - say the 'because' out loud for each one.")
    d = pg.load(demo)
    done = {r["id"]: r for r in d.get("chain", [])}
    labels = {x["id"]: ("✅ " if x["id"] in done else "") + x["title"]
              + (f"  ·  last {done[x['id']]['score']}/{done[x['id']]['n']}" if x["id"] in done else "")
              for x in cur.CHAIN_DRILLS}
    order = sorted(cur.CHAIN_DRILLS, key=lambda x: (x["id"] in done, done.get(x["id"], {}).get("score", 0)))
    cid = st.selectbox("Scenario", [x["id"] for x in order], format_func=labels.get, key="ch_pick")
    sc = next(x for x in cur.CHAIN_DRILLS if x["id"] == cid)
    st.markdown(f"<div class='tipbox' style='font-size:1rem'><b>{sc['title']}.</b> {sc['scenario']}</div>",
                unsafe_allow_html=True)
    with st.form(f"chain_{cid}"):
        cols = st.columns(len(sc["moves"]))
        picks = {a: c.radio(a, cur.chain_options(a), index=None, key=f"ch_{cid}_{a}")
                 for c, a in zip(cols, sc["moves"])}
        go_ = st.form_submit_button("Check my chain", type="primary")
    if go_:
        if any(v is None for v in picks.values()):
            st.warning("Call every market first - 'little change' is a valid answer.")
            return
        score = sum(picks[a] == m[0] for a, m in sc["moves"].items())
        rows = "".join(text_row(f"{'✅' if picks[a] == m[0] else '❌'} {a}", m[0], f"you: {picks[a]}", sub=m[1])
                       for a, m in sc["moves"].items())
        st.markdown(card(f"{score}/{len(sc['moves'])} first-order calls right", rows), unsafe_allow_html=True)
        pg.append(demo, "chain", {"id": cid, "date": pg.today(), "score": score, "n": len(sc["moves"])})
        tip("Interviewers care more about the transmission ('hot CPI -> fewer cuts -> 2Y up -> dollar up') than the "
            "label. Where the answer is 'little change', name the two forces that cancel.")
    if done:
        tot = sum(r["score"] for r in d["chain"]); n = sum(r["n"] for r in d["chain"])
        st.caption(f"Chain-drill accuracy so far: {tot}/{n} ({tot / n:.0%}) across {len(d['chain'])} attempts · "
                   f"{len(done)}/{len(cur.CHAIN_DRILLS)} scenarios tried.")
