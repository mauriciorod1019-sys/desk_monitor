"""Offline tests for the five headline slots and mover charts: python tests/test_headlines.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from analytics import headlines as hl

NOW = pd.Timestamp("2026-12-01 17:00", tz="UTC")


def story(title, pub="Reuters", hours=2):
    return {"title": title, "publisher": pub, "link": "https://x", "time": NOW - pd.Timedelta(hours=hours)}


def picks(*stories, now=NOW, **kw):
    return {p.slot: p for p in hl.pick([s if isinstance(s, dict) else story(s) for s in stories], now, **kw)}


def test_each_slot_gets_its_kind_of_story():
    p = picks("AI stocks rebound, yields rise ahead of jobs data",
              "Pfizer agrees to buy drug developer for $13 billion",
              "Trump weighs government stake in Nvidia",
              "Biotech shares climb after policy shift",
              "Yen jumps as Bank of Japan signals rate hike")
    assert [x.topic for x in p.values()] == ["Jobs", "M&A", "Big holder / block", "Biotech / healthcare", "Japan / yen"]
    assert list(p) == list(hl.SLOTS) and all(x.why and x.watch for x in p.values())
    assert "PFE" in p["stock"].watch and "NVDA" in p["flow"].watch


def test_old_untrusted_and_skipped_stories_never_qualify():
    bad = [story("Stocks fall as yields rise", hours=25), story("Stocks fall as yields rise", pub="Random Blog"),
           "Bitcoin rises after Fed comments", "Senate fight over Fed nominee", "Should you retire before the Fed cuts rates?",
           "Cramer says stick with this industrial AI stock"]
    assert all(x.empty for x in picks(*bad).values())


def test_politics_or_crypto_with_an_equity_angle_can_qualify():
    assert not picks("Stocks slide as election raises tariff worries")["macro"].empty
    assert hl.usable(story("Crypto stocks tumble"), NOW)


def test_wildcard_needs_a_market_link():
    assert picks("North Korea's Kim holds talks with China's Xi in state visit")["wild"].empty
    assert picks("Huang says he did not know of Chinese spy")["wild"].empty
    assert picks("China restricts exports of humanoid robots")["wild"].topic == "China"


def test_single_stock_slot_excludes_movers_unlisted_and_small_press_releases():
    mv = [{"symbol": "PFE", "name": "Pfizer Inc."}]
    deal = "Pfizer agrees to buy drug developer for $13 billion"
    assert not picks(deal)["stock"].empty and picks(deal, movers=mv)["stock"].empty
    assert picks("Dangote refinery shares jump in Africa IPO debut")["stock"].empty
    small = story("Polyrizon Acquires Controlling Stake in Aviation Company", pub="GlobeNewswire")
    p = picks(small, lookup={"Polyrizon": "PLRZ"})
    assert p["stock"].empty and p["flow"].empty


def test_deal_names_and_tickers():
    t = "Targa Resources to Acquire Kinetik Holdings for $13.3 Billion"
    assert hl.deal_names(t) == ["Targa Resources", "Kinetik Holdings"]
    assert hl.tickers(t, {"Targa Resources": "TRGP", "Kinetik Holdings": "KNTK"}) == ["TRGP", "KNTK"]
    assert hl.tickers("Morgan Stanley upgrades Broadcom", {}, skip_brokers=True) == ["AVGO"]


def test_unconfirmed_deal_is_labelled():
    assert "Not a confirmed deal" in picks("Tesla shares rise on report of SpaceX takeover")["stock"].why


def test_no_repeats_and_wider_coverage_wins():
    same = "AI stocks rebound, yields rise ahead of jobs data"
    p = picks(same)
    assert not p["macro"].empty and p["sector"].empty
    p = picks(story("Treasury yields climb before inflation report", "Barron's"),
              story("Tariffs hit Wall Street stocks as new import duties start", "Barron's"),
              story("New import duties start: tariffs hit Wall Street stocks", "MarketWatch"),
              story("Wall Street stocks hit by tariffs as import duties start", "CNBC"))
    assert p["macro"].topic == "Tariffs" and p["macro"].sources == 3


def test_calendar_fills_empty_slots_only_on_the_day():
    assert hl.third_friday(2026, 12) == pd.Timestamp("2026-12-18")
    opex = picks(now=pd.Timestamp("2026-12-18 14:00", tz="UTC"))["flow"]
    assert opex.scheduled and "quarterly" in opex.title and picks()["flow"].empty
    cal = [("2026-12-01", "08:30", "CPI (Nov)")]
    assert picks(macro=cal)["macro"].topic == "Inflation"


def test_watch_list_has_no_duplicates():
    w = picks("US Futures Rally as Nvidia Surge Ripples Across the AI Complex")["sector"].watch.split(", ")
    assert len(w) == len(set(w)) and "NVDA" in w


def test_chart_uses_only_this_session_and_previous_close():
    from views import briefing as vb
    old = pd.Series([1.0, 999.0], pd.date_range("2026-11-30 15:50", periods=2, freq="5min", tz="America/New_York"))
    new = pd.Series([11.0, 12.0], pd.date_range("2026-12-01 09:30", periods=2, freq="5min", tz="America/New_York"))
    m = {"symbol": "X", "price": 12.0, "pct": 20.0, "session": pd.Timestamp("2026-12-01")}
    svg = vb._mover_chart(pd.concat([old, new]), m)
    assert "Previous close 10.00" in svg and "Dec 01 09:30" in svg and svg.count("<polyline") == 1
    assert "Prev close 10.00" in svg and svg.count("class='pt'") == 2 and "12.00 at 9:35 AM" in svg and "999" not in svg
    assert "No chart data" in vb._mover_chart(old, m) and "No chart data" in vb._mover_chart(None, m)
    pre = pd.Series([10.5, 11.0], pd.date_range("2026-12-01 08:00", periods=2, freq="5min", tz="America/New_York"))
    late = pd.Series([50.0], pd.date_range("2026-12-01 16:30", periods=1, tz="America/New_York"))
    svg = vb._mover_chart(pd.concat([pre, new.iloc[:1], late]), m)      # 1 regular bar: pre-market fills the chart
    assert "class='open'" in svg and svg.count("class='pt'") == 3 and "50.00" not in svg and "8:00 AM" in svg
    assert "class='open'" not in vb._mover_chart(pre, m)


def test_previous_close_label_avoids_the_line():
    from views import briefing as vb
    idx = pd.date_range("2026-12-01 09:30", periods=40, freq="5min", tz="America/New_York")
    m = {"symbol": "X", "price": 12.0, "pct": 20.0, "session": pd.Timestamp("2026-12-01")}
    label = lambda vals: vb._mover_chart(pd.Series(vals, idx), m).split(">Prev close")[0].rsplit("text-anchor=", 1)[1]
    assert label([10 + i / 20 for i in range(40)]) == "'end'"          # starts on the previous close
    assert label([12 - i / 20 for i in range(40)]) == "'start'"        # ends on it


def test_demo_fills_every_slot_and_chart():
    import data_loader as dl
    from views import briefing as vb
    mv = dl.fetch_movers(5, demo=True).data
    ps = hl.pick(dl.fetch_headline_pool(demo=True).data["stories"], pd.Timestamp.now(tz="UTC"), mv)
    assert all(not p.empty for p in ps), [p.slot for p in ps if p.empty]
    charts = dl.fetch_mover_charts((), demo=True).data
    for m in vb._with_catalysts(mv, {}, {}):
        assert "<svg" in vb._mover_row({**m, "chart": charts[m["symbol"]]})


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
