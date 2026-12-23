"""Offline tests for Ask the terminal. No model needed."""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import requests

import ask
import navmap

FACTS = "UST 10Y: 5.01%, +0.1 bp (Dec 22)\nGold: 3,615.7, -0.56%\n2s10s curve: +16 bp"
ROW = {"label": "UST 2Y", "level": "4.86%", "change": "+5.0 bp", "note": "fallback: FRED end-of-day (Dec 21)"}
SNAP = {
    "generated_label": "Tuesday, Dec 22 · 04:32 PM ET",
    "mood": {"label": "Mixed", "read": "Mixed.", "signals": [
        {"name": "Copper", "level": "5.479", "label": "risk-on", "d1": "+1.17%", "w1": "+4.50%", "note": ""}]},
    "breadth": None, "overnight": [{"label": "Nikkei 225", "asof": "Dec 21"}], "us": [], "on_deck": [], "headlines": [], "movers": [],
    "rates_credit": {"cpi": None, "curve_2s10s": "+16 bp"}, "rotation": {},
    "desks": {"Rates": [ROW, {"label": "UST 10Y", "level": "5.01%", "change": "+0.1 bp", "note": ""}],
              "Credit": [{"label": "HY spread (est.)", "level": "360 bp", "change": "+2.8 bp",
                          "note": "est. live · official 357 bp (Dec 21)"}],
              "Volatility": [{"label": "VIX", "level": "17.00", "change": "+0.35", "note": ""}],
              "Asia": [{"label": "Nikkei 225", "level": "61,439", "change": "+1.58%", "note": ""},
                       {"label": "KOSPI", "level": "5,290.3", "change": "+2.72%", "note": ""}]}}


def test_numbers_not_in_the_facts_are_flagged():
    assert ask.unsupported("The 10Y is 5.01% as of Dec 22; gold is $3,615.70.", FACTS) == []
    assert ask.unsupported("The curve is +15 bp.", FACTS) == [15.0]
    assert ask.unsupported("Gold fell 0.56% to 3,616.", FACTS) == [3616.0]
    assert ask.unsupported("The 2s10s curve and the 10Y.", FACTS) == []


def test_earlier_answers_do_not_count_as_evidence():
    sent = [{"role": "user", "content": "FACTS 5.01"}, {"role": "assistant", "content": "It is 9.99"}]
    assert ask.check("It is 9.99", sent, None) == ["9.99 is not in the terminal's data"]


def test_wrong_or_missing_dates_are_flagged():
    assert ask.date_problems("The 2-year yield is 4.86%, dated Tuesday, Dec 22.", SNAP)
    assert ask.date_problems("The 2-year yield is 4.86%.", SNAP)
    assert not ask.date_problems("The 2-year yield is 4.86%, from December 21.", SNAP)
    assert not ask.date_problems("The 10-year finished at 5.01%.", SNAP)
    assert not ask.date_problems("The 2s10s curve is +17 bp as of Dec 18.", SNAP)
    assert ask.date_problems("The VIX is 17.00 as of Dec 18.", SNAP)


def test_rows_carry_their_real_date():
    by = {r["label"]: r for r in ask.rows(SNAP)}
    assert by["2-year Treasury yield (UST 2Y)"]["asof"] == "Dec 21"
    assert by["Nikkei 225"]["asof"] == "Dec 21"
    assert by["KOSPI"]["asof"] is None                       # not recorded, so never claimed as today
    assert "357 bp as of Dec 21" in by["High-yield (HY) spread"]["extra"]
    new = copy.deepcopy(SNAP)
    new["desks"]["Asia"][1]["asof"] = "Dec 18"               # snapshots now store each row's date
    assert {r["label"]: r for r in ask.rows(new)}["KOSPI"]["asof"] == "Dec 18"


def test_facts_survive_missing_sections():
    text = ask.snapshot_facts(SNAP)
    assert "CPI year over year: not available" in text and "OLD: not from Dec 22" in text
    assert "could not be loaded" in ask.prefix(None)[0]["content"]


def test_page_block_hides_the_journal_and_strips_html():
    rec = [("Win rate", "61%", "13 trades")]
    for slug in ask.PRIVATE_PAGES:
        assert "61%" not in ask.page_block(slug, rec) and "private" in ask.page_block(slug, rec)
    assert "- Win rate: 61% (13 trades)" in ask.page_block("bonds", rec)
    assert "charts or tables" in ask.page_block("bonds", [])
    assert ask.plain("<b>5.01%</b>&nbsp;<i>up</i>") == "5.01% up"
    assert ask.PRIVATE_PAGES <= {i[3] for g in navmap.GROUPS.values() for i in g}


def test_term_notes_only_match_the_question():
    assert "Real yield" in ask.terms("What is the 10-year real yield right now?")
    assert ask.terms("hello") == ""
    assert ask.terms("Is that high compared with a month ago?") == ""       # used to pull in the seasonality note
    assert "Seasonality" in ask.terms("What does seasonality mean?")


def test_opening_reuses_the_same_facts_on_every_page():
    a, b = ask.opening(SNAP, "PAGE A"), ask.opening(SNAP, "PAGE B")
    assert a[:3] == b[:3] and a[3] != b[3]                   # shared start is what keeps page changes fast
    assert [m["role"] for m in a] == ["system", "user", "assistant", "user", "assistant"]


def test_unanswered_questions_are_not_replayed():
    chat = {"prefix": [], "turns": [{"sent": "Q1", "a": ""}, {"sent": "Q2", "a": "A2"}]}
    assert [m["content"] for m in ask.messages(chat, "Q3")] == ["Q2", "A2", "Q3"]


def test_model_problems_are_explained(monkeypatch):
    def down(*a, **k):
        raise requests.ConnectionError()
    monkeypatch.setattr(requests, "get", down)
    monkeypatch.setattr(requests, "post", down)
    assert "isn't running" in ask.problem()
    status = {"error": ""}
    assert list(ask.stream([], status)) == [] and status["error"]


def test_missing_model_is_explained(monkeypatch):
    class R:
        def raise_for_status(self): pass
        def json(self): return {"models": [{"name": "other:1b"}]}
    monkeypatch.setattr(requests, "get", lambda *a, **k: R())
    assert "ollama pull" in ask.problem()


def test_slow_answer_stops_and_keeps_partial_text(monkeypatch):
    class R:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def raise_for_status(self): pass
        def iter_lines(self):
            for w in ("one ", "two ", "three "):
                yield json.dumps({"message": {"content": w}}).encode()
    monkeypatch.setattr(requests, "post", lambda *a, **k: R())
    monkeypatch.setattr(ask.config, "ASK_TIMEOUT", -1)
    status = {"error": ""}
    assert list(ask.stream([], status)) == ["one "] and "Stopped" in status["error"]


def test_answers_cannot_render_maths_or_images():
    assert ask.safe_md("$5 ![x](http://a.b/c)") == "\\$5 [x](http://a.b/c)"


def test_likely_lines_point_at_the_number_asked_for():
    page = "- US 10Y: 5.011% (x)\n- 10Y real yield: 2.87% (y)\n- Bank reserves: $3.00tn (z)\nnot a line"
    assert ask.likely("What is the 10-year real yield?", page).split("\n")[0] == "- 10Y real yield: 2.87% (y)"
    assert ask.likely("How much are bank reserves?", page) == "- Bank reserves: $3.00tn (z)"
    assert ask.likely("Is that high compared with a month ago?", page) == ""
    assert "LINES THAT MAY HELP" not in ask.question("hello", seen=page)
    curve = "Yield curve (2s10s): +16 bp\n- 2-year Treasury yield (UST 2Y): 4.86%\n- 10-year Treasury yield (UST 10Y): 5.01%"
    assert ask.likely("Is the yield curve inverted, and by how much?", curve).startswith("Yield curve (2s10s): +16 bp")
    vix = "- 3-month VIX (VIX 3M): 20.29\n- VIX: 17.39\n- MOVE: 86.7"
    assert "- VIX: 17.39" in ask.likely("The VIX is below the 3-month VIX. What does that tell me?", vix)


def test_wrong_direction_is_flagged():
    src = "RSP 1-day -0.12%, SPY 1-day +0.56%, mixed -1.00% and +1.00%"
    assert ask.wrong_way("RSP rose only 0.12% while SPY rose 0.56%", src) == ["it says rose 0.12, but the terminal shows -0.12"]
    assert ask.wrong_way("SPY fell 0.56%", src) and not ask.wrong_way("RSP is down -0.12%, up 1.00%", src)
    assert not ask.wrong_way("up 3 of 5 signals, up to 7%", src)


def test_page_change_during_a_load_is_picked_up(monkeypatch):
    import threading
    gate, seen, ld = threading.Event(), [], ask.Loader()
    ld.at = 1e12                                             # facts are fresh: no rebuild
    monkeypatch.setattr(ask, "prime", lambda pre: (seen.append(pre[3]["content"][:6]), gate.wait(5)))
    ld.start(900, "PAGE A")
    ld.start(900, "PAGE B")
    gate.set()
    ld.wait()
    assert seen[-1] == "PAGE B" and not ld.busy
