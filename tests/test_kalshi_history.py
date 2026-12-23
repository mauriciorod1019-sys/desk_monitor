"""Kalshi price history: both record formats, top-ups, and no look-ahead. Offline, from real record shapes."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

import kalshi_history as kh

ET = "America/New_York"


def ts(s):
    return int(pd.Timestamp(s, tz=ET).timestamp())


def market(ticker, close, result="", settled=None, opened="2026-12-01 10:00"):
    iso = lambda s: pd.Timestamp(s, tz=ET).tz_convert("UTC").isoformat()
    return {"ticker": ticker, "event_ticker": ticker.rsplit("-", 1)[0], "title": "q", "subtitle": "Hike 25bps",
            "open_time": iso(opened), "close_time": iso(close), "result": result, "strike_type": "custom",
            **({"settlement_ts": iso(settled)} if settled else {})}


def live(day, bid, ask, vol="5.00"):
    return {"end_period_ts": ts(day), "price": {"close_dollars": str(bid)}, "volume_fp": vol, "open_interest_fp": "9.00",
            "yes_bid": {"close_dollars": str(bid)}, "yes_ask": {"close_dollars": str(ask)}}


def old(day, bid, ask):
    return {"end_period_ts": ts(day), "price": {"close": str(bid)}, "volume": "5.00", "open_interest": "9.00",
            "yes_bid": {"close": str(bid)}, "yes_ask": {"close": str(ask)}}


class Api:
    def __init__(self):
        self.hist = [market("A-1-X", "2026-12-09 13:59", "yes", "2026-12-09 14:05")]
        self.live = [market("A-2-X", "2027-01-27 13:59")]
        self.candles = {"A-1-X": [old("2026-12-08", 0.6, 0.62), old("2026-12-09", 0.7, 0.72), old("2026-12-10", 0.99, 1.0)],
                        "A-2-X": [live("2026-12-09", 0.3, 0.32), live("2026-12-10", 0.4, 0.42)]}
        self.calls = []

    def __call__(self, path, **q):
        self.calls.append((path, q))
        if path == "/historical/markets":
            return {"markets": self.hist, "cursor": ""}
        if path == "/markets":
            return {"markets": self.live, "cursor": ""}
        pick = lambda t: [c for c in self.candles[t] if q["start_ts"] <= c["end_period_ts"]]
        if path == "/markets/candlesticks":
            return {"markets": [{"market_ticker": t, "candlesticks": pick(t)} for t in q["market_tickers"].split(",")]}
        return {"candlesticks": pick(path.split("/")[3])}


def run(api, con, now):
    return kh.update(con, ["A"], get=api, now=ts(now), say=lambda *_: None)


def test_both_formats_are_saved_and_unfinished_days_are_not():
    api, con = Api(), kh.connect(":memory:")
    assert run(api, con, "2026-12-09 15:00") == []
    assert con.execute("SELECT ticker, bid, ask, volume, open_interest FROM prices ORDER BY 1, end_ts").fetchall() == [
        ("A-1-X", 0.6, 0.62, 5, 9), ("A-1-X", 0.7, 0.72, 5, 9), ("A-2-X", 0.3, 0.32, 5, 9)]


def test_top_up_adds_new_days_and_skips_finished_markets():
    api, con = Api(), kh.connect(":memory:")
    run(api, con, "2026-12-11 09:00")
    n = con.execute("SELECT COUNT(*) FROM prices").fetchone()[0]
    api.calls.clear()
    api.candles["A-2-X"].append(live("2026-12-12", 0.5, 0.52))
    run(api, con, "2026-12-12 09:00")
    assert con.execute("SELECT COUNT(*) FROM prices").fetchone()[0] == n + 1
    assert not any("A-1-X" in p for p, _ in api.calls)
    assert [q["start_ts"] for p, q in api.calls if p == "/markets/candlesticks"] == [ts("2026-12-10")]


def test_a_market_that_settles_later_gets_its_outcome():
    api, con = Api(), kh.connect(":memory:")
    run(api, con, "2026-12-11 09:00")
    api.live = [market("A-2-X", "2027-01-27 13:59", "no", "2027-01-27 14:05")]
    run(api, con, "2027-01-29 09:00")
    assert con.execute("SELECT result, complete FROM markets WHERE ticker = 'A-2-X'").fetchone() == ("no", 1)


def test_odds_never_look_ahead():
    api, con = Api(), kh.connect(":memory:")
    run(api, con, "2026-12-11 09:00")
    d = kh.odds_asof(con, "A", "2026-12-09 14:00").set_index("ticker")          # decision time
    assert d.loc["A-1-X", "prob"] == 0.71 and d.loc["A-1-X", "through"] == pd.Timestamp("2026-12-09", tz=ET)
    assert not {"result", "settled_value", "settled_ts"} & set(d.columns)
    assert list(kh.odds_asof(con, "A", "2026-12-10 09:00")["ticker"]) == ["A-2-X"]      # the other has settled


def test_weak_prices_say_why():
    api, con = Api(), kh.connect(":memory:")
    for candle, why, has_prob, traded in ((live("2026-12-09", 0.3, 0.32), "", True, True),
                                          (live("2026-12-09", 0.2, 0.5), "wide bid-ask", True, True),
                                          (live("2026-12-09", 0.3, 0.32, "0.00"), "", True, False),
                                          (live("2026-12-09", 0, 1), "no quotes", False, True)):
        con.execute("DELETE FROM prices")
        api.candles["A-2-X"] = [candle]
        run(api, con, "2026-12-09 15:00")
        r = kh.odds_asof(con, "A", "2026-12-09 15:00").set_index("ticker").loc["A-2-X"]
        assert r["weak"] == why and pd.notna(r["prob"]) == has_prob and r["traded"] == traded
    assert "old price" in kh.odds_asof(con, "A", "2026-12-20").set_index("ticker").loc["A-2-X", "weak"]


def test_failed_requests_are_reported_and_retried():
    api, con = Api(), kh.connect(":memory:")

    def flaky(path, **q):
        if "candlesticks" in path:
            raise ConnectionError
        return api(path, **q)
    assert "2 markets" in kh.update(con, ["A"], get=flaky, now=ts("2026-12-11"), say=lambda *_: None)[0]
    assert run(api, con, "2026-12-11 09:00") == []
    assert con.execute("SELECT COUNT(*) FROM prices").fetchone()[0] == 5


def test_requests_stay_within_kalshi_limits():
    now = ts("2026-12-11")
    b = kh.batches([(str(i), now - (i % 400) * kh.DAY) for i in range(500)], now)
    assert sum(map(len, b)) == 500
    assert all(len(g) <= 100 and len(g) * ((now - min(s for _, s in g)) // kh.DAY + 2) <= 10000 for g in b)


def test_strikes_are_the_number_in_the_question():
    assert kh.parse_market({**market("A-1-X", "2026-12-09"), "floor_strike": 4.099999}, "A")[6] == 4.1
