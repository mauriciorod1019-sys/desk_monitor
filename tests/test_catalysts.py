"""Offline tests for mover catalysts: python -m pytest tests/test_catalysts.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from analytics import catalysts as cat

START, END = cat.window("2026-12-01", "2026-11-30")


def story(title, when="2026-12-01 14:00", pub="Reuters"):
    return {"title": title, "publisher": pub, "link": "https://x", "time": pd.Timestamp(when, tz="UTC"), "summary": ""}


def run(titles=(), pct=10.0, sym="FRVO", name="Fervo Energy Company", etf=None, macro=(), **ev):
    news = [t if isinstance(t, dict) else story(t) for t in titles]
    return cat.explain({"symbol": sym, "name": name, "pct": pct}, {"news": news, **ev}, START, END, etf, macro)


def test_window_uses_real_previous_session():
    s, e = cat.window("2026-11-27", "2026-11-25")                      # Thanksgiving on the 26th
    assert (s.day, s.hour, e.day, e.hour) == (25, 16, 27, 16)
    assert cat.window("2026-11-30")[0].day == 27                       # Monday -> Friday


def test_reported_needs_move_and_cause():
    c = run(["Cerebras stock soars 20% on news of team-up with Nvidia"], sym="CBRS", name="Cerebras Systems Inc.")
    assert (c.level, c.category) == (cat.REPORTED, "Deal / contract")
    c = run(["Vaxcyte Stock Sinks After Vaccine Trial Results"], pct=-24, sym="PCVX", name="Vaxcyte, Inc.")
    assert (c.level, c.category) == (cat.REPORTED, "Clinical / FDA")
    c = run(["Hut 8 shares surge after signing 18-year, $7.2 billion frontier AI lease"], sym="HUT", name="Hut 8 Corp.")
    assert (c.level, c.category) == (cat.REPORTED, "Deal / contract")


def test_question_headline_is_not_an_explanation():
    c = run(["Why is Fervo Energy stock surging today?"])
    assert c.level == cat.UNCLEAR and c.link == "https://x" and "doesn't say why" in c.reason


def test_rejects_wrong_company_time_day_direction_and_ads():
    bad = ["Cipher Digital soars 17% as bitcoin rebounds",
           story("Fervo Energy jumps after power deal", "2026-11-30 15:00"),        # before the previous close
           "Fervo Energy stock jumped Monday after power deal",
           "Fervo Energy falls after power deal",
           "Fervo Energy Shareholder Alert: shares fell, class action filed after drop"]
    c = run(bad)
    assert c.level == cat.UNCLEAR and not c.stories and c.link is None


def test_after_close_recap_counts_but_after_hours_news_does_not():
    recap = story("Fervo Energy jumps after power deal", "2026-12-01 22:00")
    late = story("Fervo Energy jumps in after-hours trading after earnings", "2026-12-01 22:00")
    result = story("Fervo Energy posts quarterly earnings", "2026-12-01 21:30")
    assert run([recap]).level == cat.REPORTED
    assert run([late, result]).level == cat.UNCLEAR
    after = [{"time": pd.Timestamp("2026-12-01 16:05", tz=cat.ET), "estimate": 1.0, "actual": 2.0}]
    assert run(earnings=after).level == cat.UNCLEAR


def test_earnings_and_ratings_are_likely_not_reported():
    e = [{"time": pd.Timestamp("2026-12-01 07:00", tz=cat.ET), "estimate": -0.14, "actual": 0.12}]
    c = run(earnings=e)
    assert (c.category, c.level) == ("Earnings", cat.LIKELY) and "0.12 vs -0.14" in c.reason
    r = [{"time": pd.Timestamp("2026-12-01 12:00"), "firm": "Broker", "to": "Buy", "action": "up", "target": 20.0,
          "prior_target": 15.0}]
    assert run(ratings=r).category == "Analyst call"
    assert run(ratings=r, pct=-10).level == cat.UNCLEAR                # an upgrade doesn't explain a fall


def test_short_tickers_and_names():
    assert not cat.mentions("What will be next for markets", "BE", "Bloom Energy Corporation")
    assert cat.mentions("Fuel cell maker (BE) wins order", "BE", "")
    assert cat.mentions("Bloom Energy rallies", "BE", "Bloom Energy Corporation")
    assert not cat.mentions("American stocks rise", "AAL", "American Airlines Group Inc.")


def test_sector_fallback_and_macro_context():
    macro = [("2026-12-01", "08:30", "CPI (Nov)")]
    c = run(etf={"XLU": 2.0}, sector="Utilities", macro=macro)
    assert (c.category, c.level) == ("Macro / sector", cat.POSSIBLE) and "CPI" in c.reason
    c = run(etf={"XLU": -0.2}, sector="Utilities", macro=macro)
    assert c.level == cat.UNCLEAR and "stock-specific" in c.sector


def test_big_move_is_not_blamed_on_a_small_sector_move():
    c = run(pct=24, etf={"XLK": 1.7}, sector="Technology")
    assert c.level == cat.UNCLEAR and "too small" in c.sector


def test_other_companys_move_is_not_this_stocks_reason():
    c = run(["American Bitcoin shares rise following Hut 8 deal worth $460 million"], sym="HUT", name="Hut 8 Corp.")
    assert c.level == cat.POSSIBLE


def test_agreement_beats_one_outlier_and_is_disclosed():
    c = run(["Cipher Digital Rises 15% As Mining Takeover Fuels Rebound",
             "Cipher Digital Soars 17% as Bitcoin Rebound Lifts Crypto Stocks",
             "Cipher Digital jumps as bitcoin bounces"], sym="CIFR", name="Cipher Digital Inc.")
    assert c.category == "Macro / sector" and c.others == ["M&A"]


def test_specific_headline_beats_vague_one():
    vague = {**story("Vaxcyte Crashes On Comparison To Pfizer"), "summary": "vaccine test results"}
    c = run([vague, "Vaxcyte Stock Sinks After Vaccine Trial Results"], pct=-24, sym="PCVX", name="Vaxcyte, Inc.")
    assert "Trial Results" in c.reason


def test_weak_match_cannot_contradict_the_move():
    bad = "Fervo Energy Director Resigns, Nasdaq Compliance at Risk"
    up, down = run([bad], pct=16), run([bad], pct=-16)
    assert up.level == cat.UNCLEAR and up.stories                      # still listed under read more
    assert down.level == cat.POSSIBLE and down.category == "Management"
    assert run(["Fervo Energy CEO wins contract"], pct=-16).level == cat.UNCLEAR


def test_filing_is_context_only():
    c = run(filings=[{"date": pd.Timestamp("2026-11-30").date(), "type": "8-K", "link": "https://s"}])
    assert c.level == cat.UNCLEAR and c.events[0]["kind"] == "filing"


def test_html_is_escaped():
    from views import briefing as vb
    assert vb._link("<script>$5\n\nx", "javascript:alert(1)") == "&lt;script&gt;&#36;5 x"
    assert "&quot;" in vb._link("x", 'https://a/"onclick=')


def test_demo_rows_render_every_level():
    import data_loader as dl
    from views import briefing as vb
    ms = vb._with_catalysts(dl.fetch_movers(5, demo=True).data,
                            dl.fetch_mover_evidence((), demo=True).data, {})
    assert {m["catalyst"].level for m in ms} == {cat.REPORTED, cat.LIKELY, cat.POSSIBLE, cat.UNCLEAR}
    assert all("<details>" in vb._mover_row(m) for m in ms)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
