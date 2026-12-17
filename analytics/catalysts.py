"""Why is it moving? Match each big mover to the best-supported catalyst. Pure logic: no HTTP, no Streamlit.

Rules that keep it honest:
  * Evidence must fall between the previous close and this session's close. Later articles only count as recaps
    of the move, so after-hours earnings can't "explain" the regular session that came before them.
  * A headline must name the company and agree with the direction of the move. The reason shown is the
    publisher's own headline, never generated text.
  * Every answer carries an evidence level, and "No clear catalyst" is a valid answer:
      REPORTED  a headline ties the move to a cause       LIKELY   earnings / rating change, matched on timing only
      POSSIBLE  company news or a sector move, no link    UNCLEAR  nothing found that states a cause
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

ET = "America/New_York"
REPORTED, LIKELY, POSSIBLE, UNCLEAR = "Reported", "Likely", "Possible", "Unclear"
LEVEL_HELP = {REPORTED: "a headline links the move to this", LIKELY: "timing fits; no headline confirms it",
              POSSIBLE: "related news or sector move; no confirmed link", UNCLEAR: "no stated cause found"}
SECTOR_TO_ETF = {"Technology": "XLK", "Communication Services": "XLC", "Consumer Cyclical": "XLY",
                 "Financial Services": "XLF", "Industrials": "XLI", "Healthcare": "XLV", "Consumer Defensive": "XLP",
                 "Energy": "XLE", "Basic Materials": "XLB", "Real Estate": "XLRE", "Utilities": "XLU"}
SECTOR_MIN_MOVE = 1.0               # % move in the sector ETF before we call it a sector story
SECTOR_MAX_RATIO = 5                # a stock moving more than 5x its sector isn't explained by the sector

_UP = re.compile(r"\b(soar\w*|jump\w*|surg\w+|rall(?:y|ies|ied|ying)|climb\w*|gain(?:s|ed|ing)?|ris(?:e|es|ing)|rose|"
                 r"rocket\w*|skyrocket\w*|spik\w+|pop(?:s|ped|ping)?|leap\w*|higher|up)\b", re.I)
_DOWN = re.compile(r"\b(sink\w*|sank|crash\w*|plung\w+|tumbl\w+|fall(?:s|ing)?|fell|drop(?:s|ped|ping)?|slid(?:e|es|ing)?|"
                   r"slump\w*|plummet\w*|tank(?:s|ed|ing)|declin\w+|lower|down|sell-?off)\b", re.I)
_CAUSE = re.compile(r"\b(on|after|as|following|amid|over|due to|thanks to|because|driven by)\s+"
                    r"(?!(?:mon|tues|wednes|thurs|fri)day|today|heavy volume|high volume)\w", re.I)
_JUNK = re.compile(r"class[ -]action|shareholder (?:alert|notice|rights)|investor (?:alert|notice)|law (?:firm|offices?)|"
                   r"securities fraud|lead plaintiff|\bLLP\b|investigat\w+ claims|stocks? to (?:buy|watch)|"
                   r"better buy|history says|^\s*\d+ .*stocks\b", re.I)
# Clearly good or bad news. Used only to stop weak matches from contradicting the direction of the move.
_BAD_NEWS = re.compile(r"at risk|resigns?|steps down|downgrad\w+|lawsuit|\bsue[sd]?\b|probe|investigat\w+|delist\w*|"
                       r"non-?compliance|deficiency|miss(?:es|ed)\b|cuts? (?:its )?(?:forecast|outlook|guidance)|recall|"
                       r"halts?|fails?\b|rejects?|bankruptcy|(?:share|stock|public|secondary) offering", re.I)
_GOOD_NEWS = re.compile(r"upgrad\w+|beats?\b|raises? (?:its )?(?:forecast|outlook|guidance)|approv(?:al|ed|es)|\bwins?\b|"
                        r"awarded|record (?:profit|revenue|sales)|buyback|share repurchase", re.I)
_AFTER_HOURS = re.compile(r"after[- ]hours|extended trading|post-?market|pre-?market|after the (?:close|bell)", re.I)
_DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday")
_GOOD_PUBS = re.compile(r"reuters|bloomberg|wall street journal|wsj|barron|marketwatch|cnbc|associated press|"
                        r"financial times|investor's business daily|dow jones|yahoo finance$|investing\.com|mt newswires",
                        re.I)

# First match wins, so specific causes sit above broad ones.
_CATEGORIES = [
    ("Analyst call", r"upgrad\w+|downgrad\w+|price target|initiat\w+ (?:coverage|at)|\banalysts? (?:cut|rais|lift|lower)\w*"),
    ("Clinical / FDA", r"\bFDA\b|clinical|\btrial\b|phase (?:1|2|3|i{1,3})\b|vaccine|drug approval"),
    ("Earnings", r"earnings|quarterly|\bEPS\b|\bQ[1-4]\b|guidance|(?:profit|revenue|sales) (?:beat|miss|forecast|outlook)|"
                 r"(?:cuts|raises|lowers|lifts) (?:its )?(?:forecast|outlook)|\bresults\b"),
    ("M&A", r"acqui\w+|merger|takeover|buyout|\bbid for\b|go(?:ing)? private|to buy\b"),
    ("Share sale / debt", r"(?:stock|share|public|secondary|note|debt) offering|convertible|raises \$|share sale|buyback"),
    ("Deal / contract", r"partner\w*|\bdeals?\b|contract|agreement|\blease\b|team[- ]?(?:s )?up|tie-?up|\border\b|"
                        r"collaborat\w+|joint venture|\bplans? to use\b|supply|fuel cells for"),
    ("Legal / regulatory", r"lawsuit|\bsues?\b|antitrust|\bSEC\b|\bDOJ\b|probe|tariff|regulator\w*|export (?:ban|curb)\w*"),
    ("Macro / sector", r"\bFed\b|inflation|\bCPI\b|jobs report|payrolls|interest rates?|treasury yields?|bitcoin|crypto|"
                       r"oil prices?|\bOPEC\b|sector|peers"),
    ("Management", r"\bCEO\b|\bCFO\b|steps down|resign\w*|appoint\w*"),
    ("Product", r"launch\w*|unveil\w*|new product"),
]
_CATEGORIES = [(n, re.compile(p, re.I)) for n, p in _CATEGORIES]

_SUFFIX = re.compile(r"[,.]|\b(incorporated|inc|corporation|corp|company|co|limited|ltd|plc|holdings?|group|n\.?v|s\.?a|"
                     r"ag|adr|ads|class [a-c]|common stock|the)\b", re.I)
_GENERIC = {"american", "first", "united", "general", "advanced", "national", "global", "international", "energy",
            "digital", "applied", "new", "north", "south", "west", "east", "royal", "standard", "health", "capital",
            "super", "circle", "block", "snap", "target", "match", "gap", "best", "open", "rocket", "summit"}


@dataclass
class Catalyst:
    category: str
    level: str
    reason: str
    source: str = ""
    link: str | None = None
    time: pd.Timestamp | None = None
    others: list[str] = field(default_factory=list)     # different causes given by other headlines
    sector: str = ""                                    # "vs sector" line: company-specific or whole group?
    stories: list[dict] = field(default_factory=list)   # in-window headlines about the company, best first
    events: list[dict] = field(default_factory=list)    # dated facts: earnings, ratings, filings, macro releases


# ---------------------------------------------------------------------------------- matching helpers
def clean_name(name: str) -> str:
    return re.sub(r"\s+", " ", _SUFFIX.sub(" ", name or "")).strip(" &-")


def mentions(title: str, symbol: str, name: str) -> bool:
    """Does the headline name this company? Short tickers (BE, ALL) only count when written as a ticker."""
    sym = re.escape(symbol)
    if re.search(rf"\(\s*{sym}\s*\)|[:$]\s*{sym}\b", title):
        return True
    if len(symbol) >= 4 and re.search(rf"\b{sym}\b", title):
        return True
    full = clean_name(name)
    if len(full) < 3:
        return False
    if re.search(rf"\b{re.escape(full)}\b", title, re.I):
        return True
    first = full.split()[0]
    return len(first) >= 4 and first.lower() not in _GENERIC and bool(re.search(rf"\b{re.escape(first)}\b", title))


def category(text: str) -> str:
    return next((n for n, rx in _CATEGORIES if rx.search(text or "")), "")


def window(session, prev_session=None) -> tuple[pd.Timestamp, pd.Timestamp]:
    """(previous close, this session's close) in ET. Pass prev_session from price data so holidays are right."""
    day = pd.Timestamp(session).tz_localize(None).normalize()
    prev = pd.Timestamp(prev_session).tz_localize(None).normalize() if prev_session is not None else day - pd.offsets.BDay(1)
    at4 = pd.Timedelta(hours=16)
    return (prev + at4).tz_localize(ET), (day + at4).tz_localize(ET)


def _utc(t) -> pd.Timestamp | None:
    if t is None or pd.isna(t):
        return None
    t = pd.Timestamp(t)
    return t.tz_localize("UTC") if t.tzinfo is None else t


def score_story(story: dict, symbol: str, name: str, up: bool, start: pd.Timestamp, end: pd.Timestamp) -> dict | None:
    """Grade one headline. None = not usable (wrong company, wrong time, another day's move, or spam)."""
    title, t = story.get("title") or "", _utc(story.get("time"))
    if t is None or t < start or _JUNK.search(title) or not mentions(title, symbol, name):
        return None
    other_days = [d for d in _DAYS if d != _DAYS[min(end.weekday(), 4)]]
    if any(re.search(rf"\b{d}\b", title, re.I) for d in other_days):
        return None
    ups, downs = list(_UP.finditer(title)), list(_DOWN.finditer(title))
    with_move, against = (ups, downs) if up else (downs, ups)
    if t > end and (not with_move or t > end + pd.Timedelta(hours=12) or _AFTER_HOURS.search(title)):
        return None
    if against and not with_move:
        return None
    question = title.rstrip().endswith("?") or bool(re.match(r"\s*(why|here'?s why|what)\b", title, re.I))
    # The company must come before the move word: "X shares rise following Hut 8 deal" is about X, not Hut 8.
    subject = bool(with_move) and mentions(title[:with_move[0].start()], symbol, name)
    caused = subject and not question and bool(_CAUSE.search(title, with_move[0].end()))
    in_title = category(title)
    cat = in_title or category(story.get("summary") or "")
    score = 4 * caused + 2 * subject + 2 * bool(in_title) - 2 * question + bool(_GOOD_PUBS.search(story.get("publisher") or ""))
    score -= 2 * (";" in title or "|" in title)         # round-ups covering several companies
    return {**story, "time": t, "category": cat, "in_title": bool(in_title), "caused": caused, "moves": subject,
            "question": question, "score": score}


# ---------------------------------------------------------------------------------- dated events
def _events(ev: dict, start: pd.Timestamp, end: pd.Timestamp, macro: list[tuple[str, str, str]]) -> list[dict]:
    out = []
    for e in ev.get("earnings") or []:
        t = _utc(e.get("time"))
        if t is not None and start <= t <= end:
            act, est = e.get("actual"), e.get("estimate")
            has = act is not None and pd.notna(act)
            txt = f"Reported EPS {act:.2f}" if has else "Earnings date (no reported EPS yet)"
            if has and est is not None and pd.notna(est):
                txt += f" vs {est:.2f} expected"
            out.append({"kind": "earnings", "text": txt, "time": t, "confirmed": has})
    for r in ev.get("ratings") or []:
        t = _utc(r.get("time"))
        if t is None or not start <= t <= end:
            continue
        act = r.get("action") or ""
        verb = {"up": "upgraded", "down": "downgraded", "init": "started coverage", "main": "kept its rating",
                "reit": "reiterated its rating"}.get(act, "updated its rating")
        txt = f"{r.get('firm') or 'Analyst'} {verb}" + (f" ({r['to']})" if r.get("to") else "")
        new, old = r.get("target") or 0, r.get("prior_target") or 0
        if new > 0:
            txt += f", target ${new:,.0f}" + (f" from ${old:,.0f}" if old > 0 and old != new else "")
        out.append({"kind": "rating", "text": txt, "time": t, "action": act})
    for f in ev.get("filings") or []:                   # date only: can't tell before from after the close
        d = pd.Timestamp(f["date"]).normalize() if f.get("date") else None
        if d is not None and start.tz_localize(None).normalize() <= d <= end.tz_localize(None).normalize():
            out.append({"kind": "filing", "text": f"SEC {f.get('type', 'filing')} dated {d:%b %d} (filing time not given)",
                        "link": f.get("link"), "time": None})
    for day, hhmm, what in macro:
        t = pd.Timestamp(f"{day} {hhmm}").tz_localize(ET)
        if start <= t <= end:
            out.append({"kind": "macro", "text": f"Scheduled macro release: {what}, {hhmm} ET", "time": t})
    return out


def _sector_line(sector: str, etf_moves: dict[str, float], pct: float) -> tuple[str, bool]:
    etf = SECTOR_TO_ETF.get(sector or "")
    if etf not in etf_moves:
        return "", False
    mv = etf_moves[etf]
    same = abs(mv) >= SECTOR_MIN_MOVE and (mv > 0) == (pct > 0)
    explains = same and abs(pct) <= SECTOR_MAX_RATIO * abs(mv)
    verdict = ("the sector is making a similar move" if explains else
               "same direction, but too small to explain this move on its own" if same else
               "the sector isn't making a similar move, so this looks stock-specific")
    return f"{sector} ({etf}) {mv:+.1f}%: {verdict}", explains


def explain(mover: dict, ev: dict, start: pd.Timestamp, end: pd.Timestamp, etf_moves: dict[str, float] | None = None,
            macro: list[tuple[str, str, str]] = ()) -> Catalyst:
    """Best-supported catalyst for one mover. `ev` = {news, earnings, ratings, filings, sector}; any may be missing."""
    pct, name = float(mover["pct"]), mover.get("long_name") or mover.get("name") or ""
    up, seen, stories = pct >= 0, set(), []
    for raw in ev.get("news") or []:
        key = re.sub(r"\W+", "", (raw.get("title") or "").lower())
        s = None if key in seen else score_story(raw, mover["symbol"], name, up, start, end)
        seen.add(key)
        if s:
            stories.append(s)
    stories.sort(key=lambda s: (-s["score"], s["time"]))            # tie: the earliest report is closest to the cause
    events = _events(ev, start, end, list(macro))
    sector, sector_same = _sector_line(ev.get("sector") or "", etf_moves or {}, pct)
    common = {"sector": sector, "stories": stories, "events": events}

    def from_story(s: dict, cat: str, level: str) -> Catalyst:
        return Catalyst(cat, level, s["title"], s.get("publisher") or "", s.get("link"), s["time"], **common)

    told = [s for s in stories if s["caused"]]
    if told:                                            # the cause most headlines agree on, then the best headline
        votes: dict[str, int] = {}
        for s in told:
            if s["category"]:
                votes[s["category"]] = votes.get(s["category"], 0) + 1
        best = max(told, key=lambda s: (votes.get(s["category"], 0), s["score"]))     # max keeps the first on ties
        common["others"] = [c for c in sorted(votes, key=lambda c: -votes[c]) if c != best["category"]]
        return from_story(best, best["category"] or "Company news", REPORTED)
    earn = next((e for e in events if e["kind"] == "earnings" and e["confirmed"]), None)
    if earn:
        return Catalyst("Earnings", LIKELY, earn["text"], "Yahoo earnings calendar", None, earn["time"], **common)
    call = next((e for e in events if e["kind"] == "rating" and e["action"] == ("up" if up else "down")), None)
    if call:
        return Catalyst("Analyst call", LIKELY, call["text"], "Yahoo analyst ratings", None, call["time"], **common)
    against, backs = (_BAD_NEWS, _GOOD_NEWS) if up else (_GOOD_NEWS, _BAD_NEWS)
    news = next((s for s in stories if s["in_title"] and not s["question"]
                 and (backs.search(s["title"]) or not against.search(s["title"]))), None)
    if news:
        return from_story(news, news["category"], POSSIBLE)
    if sector_same:
        mac = next((e["text"] for e in events if e["kind"] == "macro"), "")
        return Catalyst("Macro / sector", POSSIBLE, "No company headline gives a cause, but its sector moved the same way."
                        + (f" {mac}." if mac else ""), **common)
    asks = next((s for s in stories if s["moves"]), None)
    if asks:
        return Catalyst("No clear catalyst", UNCLEAR, "This article covers the move, but its headline doesn't say why: "
                        + asks["title"], asks.get("publisher") or "", asks.get("link"), asks["time"], **common)
    return Catalyst("No clear catalyst", UNCLEAR, "No headline from this session gives a cause. It could be flows, "
                    "positioning or news these sources missed.", **common)
