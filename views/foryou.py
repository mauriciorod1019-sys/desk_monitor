"""For You: a personal learning feed (podcasts + YouTube) that learns from whether you finish and enjoy things."""
from __future__ import annotations

import random

from ui import *  # noqa: F401,F403
import pipeline
import progress as pg
from analytics import recommender as rec
from content_sources import ARENAS, DEFAULT_INTEREST

FIN = ["Yes", "Partly", "No"]
ENJ = ["Loved it", "It was OK", "Not for me"]


def _content(d: dict) -> dict:
    C = d.setdefault("content", {})
    for k, v in {"model": None, "opened": {}, "rated": [], "hidden": [], "saved": {}, "interest": {}, "custom": []}.items():
        C.setdefault(k, v)
    if not C["model"]:
        C["model"] = rec.empty_model()
    return C


def _interest(C: dict) -> dict:
    out = {**DEFAULT_INTEREST, **C["interest"]}
    if C["custom"]:
        out["Your topics"] = 5
    return out


# ------------------------------------------------------------------ persistence callbacks
def _open(demo: bool, item: dict) -> None:
    d = pg.load(demo)
    C = _content(d)
    C["opened"][item["id"]] = {**{k: v for k, v in item.items() if k not in ("score", "why")}, "opened": pg.today()}
    pg.save(demo, d)
    st.session_state[f"fy_open_{item['id']}"] = True


def _rate(demo: bool, iid: str) -> None:
    fin, enj = st.session_state.get(f"fy_f_{iid}"), st.session_state.get(f"fy_e_{iid}")
    if not fin or not enj:
        st.session_state["fy_msg"] = "Pick both: did you finish it, and did you enjoy it?"
        return
    d = pg.load(demo)
    C = _content(d)
    item = C["opened"].pop(iid, None)
    if item is None:
        return
    r = rec.reward(fin, enj)
    C["model"] = rec.update(C["model"], item, r)
    C["rated"].append({**item, "finished": fin, "enjoyed": enj, "reward": r, "rated": pg.today()})
    if fin in ("Yes", "Partly"):                                 # counts toward today's "Listen" routine item
        day = pg.today()
        d["daily"][day] = sorted(set(d["daily"].get(day, [])) | {"listen"})
    pg.save(demo, d)
    st.session_state["fy_msg"] = f"Got it - {enj.lower()}. Your feed has been updated."


def _drop(demo: bool, iid: str) -> None:
    d = pg.load(demo)
    _content(d)["opened"].pop(iid, None)
    pg.save(demo, d)


def _nope(demo: bool, item: dict) -> None:
    d = pg.load(demo)
    C = _content(d)
    C["model"] = rec.update(C["model"], item, 0.15)            # mild negative: not interested, didn't try it
    C["hidden"].append(item["id"])
    pg.save(demo, d)


def _save(demo: bool, item: dict) -> None:
    d = pg.load(demo)
    _content(d)["saved"][item["id"]] = {k: v for k, v in item.items() if k not in ("score", "why")}
    pg.save(demo, d)


# ------------------------------------------------------------------ page section
def render_feed(demo: bool) -> None:
    d = pg.load(demo)
    C = _content(d)
    if "fy_msg" in st.session_state:
        st.success(st.session_state.pop("fy_msg"))
    st.markdown("Fresh podcast episodes and videos from across the internet in every area you care about. "
                "**Click ▶ to open something; when you come back, tell it whether you finished and enjoyed it.** "
                "Every answer retunes what it suggests next.")
    _pending(demo, C)
    _settings(demo, C)
    interest = _interest(C)
    fmts = C.get("formats") or ["Podcast", "Video"]
    max_min = C.get("max_minutes") or 240
    liked = tuple(k for k, (a, b) in C["model"]["source"].items()
                  if a + b > 2.5 and a / (a + b) > 0.6 and (k.startswith("pod:") or k.startswith("yt:UC")))[:6]
    with st.spinner("Finding things for you..."):
        items, warns = pipeline.gather_feed(demo, interest, tuple(C["custom"]), liked)
    items = [i for i in items if i["format"] in fmts and (i.get("minutes") or 0) <= max_min]
    from views.today import current_week
    w = current_week()
    plan_kws = rec.tokens(w["theme"]) if w else set()
    exclude = set(C["hidden"]) | set(C["opened"]) | {r["id"] for r in C["rated"]}
    c1, c2, c3 = st.columns([1.6, 1, 1])
    arena_pick = c1.selectbox("Show", ["All arenas"] + [a for a in interest if interest[a] > 0], key="fy_arena")
    n = c2.select_slider("How many", [6, 12, 18, 24], value=12, key="fy_n")
    if c3.button("🔀 Shuffle / explore", key="fy_shuffle"):
        st.session_state["fy_seed"] = random.randint(0, 10**6)
    pool = items if arena_pick == "All arenas" else [i for i in items if i["arena"] == arena_pick]
    feed = rec.rank(pool, C["model"], interest, plan_kws, exclude, n=n, seed=st.session_state.get("fy_seed", 1))
    if not feed:
        st.info("Nothing new to suggest with these settings - add topics or widen your filters.")
    cols = st.columns(2)
    for k, it in enumerate(feed):
        with cols[k % 2]:
            _card(demo, it)
    _taste(C)
    if warns:
        with st.expander("Source notes"):
            show_warnings(warns)
    tip("How it learns: each rating updates how much you like that arena, that show/channel, and the topics in the "
        "title. It mixes in one 'exploring' pick so you keep discovering new things. 'Not for me' without watching "
        "counts as a mild no.")


def _card(demo: bool, it: dict) -> None:
    age = pd.Timestamp.now(tz="UTC") - pd.to_datetime(it.get("published"), errors="coerce", utc=True)
    age_s = "" if pd.isna(age) else ("today" if age.days < 1 else f"{age.days}d ago")
    mins = f"{it['minutes']:.0f} min" if it.get("minutes") else ""
    icon = "🎧" if it["format"] == "Podcast" else "▶️"
    with st.container(border=True):
        if it.get("thumb"):
            a, b = st.columns([1, 3.2])
            a.image(it["thumb"], width=120)
            box = b
        else:
            box = st
        box.markdown(f"**{icon} {it['title']}**  \n<span class='muted' style='font-size:.8rem'>{it['source']} · "
                     f"{' · '.join(x for x in (it['format'], mins, age_s) if x)}</span>", unsafe_allow_html=True)
        box.markdown(pill(it["arena"], INFO) + f" <span class='muted' style='font-size:.75rem'>Why: "
                     f"{'; '.join(it['why'][:2])}</span>", unsafe_allow_html=True)
        if it.get("description"):
            box.caption(it["description"][:180] + ("..." if len(it["description"]) > 180 else ""))
        b1, b2, b3 = st.columns([1.3, 1, 1])
        if st.session_state.get(f"fy_open_{it['id']}"):
            b1.link_button("Open ↗", it["url"], type="primary")
        else:
            b1.button("▶ Watch / listen", key=f"fy_w_{it['id']}", on_click=_open, args=(demo, it))
        b2.button("👎 Not for me", key=f"fy_n_{it['id']}", on_click=_nope, args=(demo, it))
        b3.button("🔖 Save", key=f"fy_s_{it['id']}", on_click=_save, args=(demo, it))


def _pending(demo: bool, C: dict) -> None:
    if not C["opened"]:
        return
    st.markdown(f"#### Did you finish these? · {len(C['opened'])} waiting")
    for iid, it in list(C["opened"].items()):
        with st.container(border=True):
            st.markdown(f"**{it['title']}**  \n<span class='muted' style='font-size:.8rem'>{it['source']} · opened "
                        f"{it.get('opened', '')}</span>", unsafe_allow_html=True)
            c1, c2, c3, c4 = st.columns([1.4, 1.8, 0.8, 0.9])
            c1.radio("Finished?", FIN, index=None, horizontal=True, key=f"fy_f_{iid}")
            c2.radio("Enjoyed it?", ENJ, index=None, horizontal=True, key=f"fy_e_{iid}")
            c3.button("Save rating", key=f"fy_r_{iid}", on_click=_rate, args=(demo, iid), type="primary")
            c4.link_button("Open again ↗", it["url"])
            st.button("Didn't get to it - remove", key=f"fy_d_{iid}", on_click=_drop, args=(demo, iid))
    st.divider()


def _settings(demo: bool, C: dict) -> None:
    with st.expander("⚙️ Tune your feed: arenas, topics, formats"):
        st.caption("0 = hide, 5 = show me lots. The feed also learns from your ratings, so these are just your "
                   "starting point.")
        interest = {**DEFAULT_INTEREST, **C["interest"]}
        cols = st.columns(3)
        new = {a: cols[i % 3].slider(a, 0, 5, int(interest.get(a, 3)), key=f"fy_i_{a}") for i, a in enumerate(ARENAS)}
        topics = st.text_input("Your own topics (comma-separated) - searched live",
                               value=", ".join(C["custom"]), placeholder="e.g. Japan bonds, sneaker resale, laundromat "
                               "business, Red Sox pitching", key="fy_topics")
        c1, c2 = st.columns(2)
        fmts = c1.multiselect("Formats", ["Podcast", "Video"], default=C.get("formats") or ["Podcast", "Video"],
                              key="fy_fmts")
        mx = c2.select_slider("Max length (minutes)", [15, 30, 45, 60, 90, 120, 240],
                              value=C.get("max_minutes") or 240, key="fy_max")
        if st.button("Save settings", key="fy_save_set"):
            d = pg.load(demo)
            CC = _content(d)
            CC["interest"] = new
            CC["custom"] = [t.strip() for t in topics.split(",") if t.strip()][:8]
            CC["formats"], CC["max_minutes"] = fmts or ["Podcast", "Video"], mx
            pg.save(demo, d)
            st.success("Saved - refreshing your feed.")
            st.rerun()
        st.caption("Want YouTube keyword search across ALL of YouTube (not just followed channels)? Add a free "
                   "YOUTUBE_API_KEY in config.py - see the README.")


def _taste(C: dict) -> None:
    t = rec.taste(C["model"])
    with st.expander(f"🧠 What it has learned about you · {t['n']} ratings"):
        if not t["n"]:
            st.caption("Nothing yet - rate a few things and this fills in.")
            return
        if t["arenas"]:
            rows = "".join(f"<div class='fbar' style='grid-template-columns:230px 1fr 44px'><span>{a}</span>"
                           f"<div class='track'><div class='fill' style='left:0;width:{v * 100:.0f}%;background:{INFO}'>"
                           f"</div></div><span style='text-align:right'>{v * 100:.0f}%</span></div>"
                           for a, v in t["arenas"].items())
            st.markdown(card("How much you enjoy each arena", rows), unsafe_allow_html=True)
        if t["liked"]:
            st.markdown("**Topics you like:** " + ", ".join(t["liked"]))
        if t["disliked"]:
            st.markdown("**Topics you skip:** " + ", ".join(t["disliked"]))
        if t["median_minutes"]:
            st.markdown(f"**Sweet-spot length:** about {t['median_minutes']:.0f} minutes")
        hist = pd.DataFrame(C["rated"][::-1])
        if len(hist):
            st.dataframe(hist[["rated", "title", "source", "arena", "finished", "enjoyed"]], hide_index=True, **WIDE)
        if C["saved"]:
            st.markdown("**Saved for later:** " + " · ".join(f"[{v['title']}]({v['url']})" for v in C["saved"].values()))
