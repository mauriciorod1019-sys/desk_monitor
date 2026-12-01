"""For You recommender: learns what you like from (finished?, enjoyed?) feedback.

How it scores each candidate (all parts 0..1, then weighted):
  interest   your own 0-5 slider for the arena (what you SAY you want)
  arena      Thompson sample from a Beta(likes, dislikes) per arena (what you ACTUALLY enjoy) - sampling instead
             of using the average keeps exploring arenas you haven't rated much
  source     Beta mean for that show/channel (shows you finish and like rise; ones you drop fade)
  topics     learned keyword weights from titles/descriptions of things you rated
  length     how well the length fits what you tend to finish
  fresh      newer is better (half-life ~3 weeks)
  plan       boost when it matches this week's Game Plan theme
Then a diversity pass: max 2 per show/channel and at least 4 arenas on the first page, plus one
"explore" slot from your least-seen arena so the feed never collapses into one topic.
"""
from __future__ import annotations

import math
import random
import re

import numpy as np
import pandas as pd

WEIGHTS = {"interest": 0.25, "arena": 0.20, "source": 0.15, "topics": 0.15, "length": 0.05, "fresh": 0.10, "plan": 0.10}
STOP = set("""the a an and or of to in on for with at by from is are was were be been this that these those it its as
into about how why what when who you your our we they their my me i his her he she them not no but if so do does
did can will just more most than then there here new episode ep part full interview show podcast video live
week today 2024 2025 2026 2027 with vs via""".split())


def tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z][a-z&'-]{2,}", str(text).lower())
    w = [x for x in words if x not in STOP]
    return set(w) | {f"{a} {b}" for a, b in zip(w, w[1:])}


def empty_model() -> dict:
    return {"arena": {}, "source": {}, "kw": {}, "len": {"done": [], "dropped": []}, "n": 0}


def reward(finished: str, enjoyed: str) -> float:
    """finished: Yes / Partly / No ; enjoyed: Loved it / It was OK / Not for me."""
    e = {"Loved it": 1.0, "It was OK": 0.5, "Not for me": 0.0}[enjoyed]
    f = {"Yes": 1.0, "Partly": 0.6, "No": 0.3}[finished]
    return round(0.7 * e + 0.3 * f * (0.4 + 0.6 * e), 3)       # enjoyment matters most; finishing amplifies it


def update(model: dict, item: dict, r: float, lr: float = 0.25) -> dict:
    m = model
    for key, k in (("arena", item["arena"]), ("source", item.get("source_id") or item.get("source", ""))):
        ab = m[key].setdefault(k, [1.0, 1.0])
        ab[0] += r
        ab[1] += 1 - r
    for t in tokens(item["title"] + " " + item.get("description", "")[:200]):
        m["kw"][t] = float(np.clip(m["kw"].get(t, 0.0) * 0.97 + lr * (r - 0.5), -1, 1))
    if item.get("minutes"):
        m["len"]["done" if r >= 0.5 else "dropped"].append(float(item["minutes"]))
    m["n"] += 1
    if len(m["kw"]) > 3000:                                     # keep the model small
        m["kw"] = dict(sorted(m["kw"].items(), key=lambda kv: -abs(kv[1]))[:2000])
    return m


def tag_arena(item: dict, arenas: dict) -> str:
    """Re-check the arena from keywords (an item found by a 'macro' search may really be about careers)."""
    text = (item["title"] + " " + item.get("description", "")).lower()
    best, hits = item["arena"], 0
    for a, spec in arenas.items():
        h = sum(1 for k in spec["keywords"] if k in text)
        if h > hits + (1 if a != item["arena"] else 0):
            best, hits = a, h
    return best


def score(item: dict, model: dict, interest: dict[str, int], plan_kws: set[str], rng: random.Random,
          now: pd.Timestamp | None = None) -> tuple[float, list[str]]:
    now = now or pd.Timestamp.now(tz="UTC")
    why = []
    s_int = interest.get(item["arena"], 0) / 5
    a, b = model["arena"].get(item["arena"], [1.0, 1.0])
    s_arena = rng.betavariate(a, b)
    if a + b > 4:
        why.append(f"you rate {item['arena']} {a / (a + b) * 100:.0f}% positive")
    src = item.get("source_id") or item.get("source", "")
    sa, sb = model["source"].get(src, [1.0, 1.0])
    s_src = sa / (sa + sb)
    if sa + sb > 2.5 and s_src > 0.6:
        why.append(f"you've enjoyed {item['source']} before")
    toks = tokens(item["title"] + " " + item.get("description", "")[:200])
    kw = [model["kw"][t] for t in toks if t in model["kw"]]
    s_kw = 0.5 + 0.5 * float(np.tanh(np.mean(sorted(kw, reverse=True)[:5]) * 2)) if kw else 0.5
    liked = [t for t in toks if model["kw"].get(t, 0) > 0.15]
    if liked:
        why.append("topics you like: " + ", ".join(sorted(liked, key=lambda t: -model["kw"][t])[:3]))
    done = model["len"]["done"]
    if item.get("minutes") and len(done) >= 3:
        med = float(np.median(done))
        s_len = math.exp(-abs(math.log(max(item["minutes"], 1) / max(med, 1))))
    else:
        s_len = 0.5
    pub = pd.to_datetime(item.get("published"), errors="coerce", utc=True)
    age = (now - pub).days if pd.notna(pub) else 60
    s_fresh = 0.5 ** (max(age, 0) / 21)
    if age <= 3:
        why.append("new this week")
    s_plan = 1.0 if plan_kws and (toks & plan_kws) else 0.0
    if s_plan:
        why.append("matches this week's Game Plan theme")
    total = (WEIGHTS["interest"] * s_int + WEIGHTS["arena"] * s_arena + WEIGHTS["source"] * s_src
             + WEIGHTS["topics"] * s_kw + WEIGHTS["length"] * s_len + WEIGHTS["fresh"] * s_fresh + WEIGHTS["plan"] * s_plan)
    if not why:
        why.append(f"from your {item['arena']} interests" if s_int >= 0.6 else "exploring something new for you")
    return float(total), why


def rank(items: list[dict], model: dict, interest: dict[str, int], plan_kws: set[str], exclude: set[str],
         n: int = 12, seed: int | None = None, per_source: int = 2, max_arena_share: float = 0.4) -> list[dict]:
    rng = random.Random(seed)
    cands = []
    for it in items:
        if it["id"] in exclude or interest.get(it["arena"], 0) == 0:
            continue
        sc, why = score(it, model, interest, plan_kws, rng)
        cands.append({**it, "score": sc, "why": why})
    cands.sort(key=lambda x: -x["score"])
    n_arenas = len({c["arena"] for c in cands})
    cap = max(2, int(np.ceil(n * max_arena_share))) if n_arenas > 1 else n
    out, per_src, per_ar = [], {}, {}

    def ok(c):
        return per_src.get(c["source"], 0) < per_source and per_ar.get(c["arena"], 0) < cap and c not in out

    def take(c, why=None):
        out.append({**c, "why": why or c["why"]})
        per_src[c["source"]] = per_src.get(c["source"], 0) + 1
        per_ar[c["arena"]] = per_ar.get(c["arena"], 0) + 1

    for c in cands:                                   # diversity: cap per show/channel and per arena
        if len(out) >= n - 1:
            break
        if ok(c):
            take(c)
    # explore slot: best item from the active arena you've rated least
    seen = {a: sum(model["arena"].get(a, [1, 1])) for a in interest if interest[a] > 0}
    for a in sorted(seen, key=seen.get):
        pick = next((c for c in cands if c["arena"] == a and ok(c)), None)
        if pick:
            take(pick, ["exploring: you haven't rated much " + a + " yet"] + pick["why"][:1])
            break
    for c in cands:                                   # top up if caps left the page short
        if len(out) >= n:
            break
        if per_src.get(c["source"], 0) < per_source and c not in out:
            take(c)
    return out[:n]


def taste(model: dict) -> dict:
    ar = {a: ab[0] / sum(ab) for a, ab in model["arena"].items() if sum(ab) > 2.5}
    kw = sorted(model["kw"].items(), key=lambda kv: -kv[1])
    return {"arenas": dict(sorted(ar.items(), key=lambda kv: -kv[1])),
            "liked": [k for k, v in kw[:12] if v > 0.1], "disliked": [k for k, v in kw[::-1][:8] if v < -0.1],
            "median_minutes": float(np.median(model["len"]["done"])) if model["len"]["done"] else None,
            "n": model["n"]}
