"""Offline tests for the Market mood section: python tests/test_mood.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from analytics import mood as md
from analytics.briefing import Quote

DAYS = pd.to_datetime(["2026-11-20", "2026-11-23", "2026-11-24", "2026-11-25", "2026-11-27", "2026-11-30", "2026-12-01"])


def px(vals, idx=DAYS):
    return pd.DataFrame({"Close": [float(v) for v in vals]}, index=idx)


def row(key="ES=F", label="risk-on", d1=1.0, w1=1.0, unit="%", level="1", **k):
    return md.Row(key, key, level, label, d1, w1, unit, **k)


def test_one_week_uses_the_same_start_date_for_every_market():
    assert md.week_start(DAYS[-1], DAYS) == pd.Timestamp("2026-11-23")
    assert md.week_start(pd.Timestamp("2026-12-02"), DAYS) == pd.Timestamp("2026-11-24")      # before the open
    idx = DAYS.insert(4, pd.Timestamp("2026-11-26"))                   # VIX has a Thanksgiving row, stocks don't
    q = Quote("^VIX", "VIX", "vol", 2, 20.0, -1.0, "pts", idx[-1], [])
    r = md._signal("VIX", 1, q, "20.00", {"^VIX": px([40, 30, 28, 27, 26, 24, 21, 20], idx)}, {}, DAYS)
    assert r.w1 == 20 - 30


def test_hy_estimate_week_change_and_gap_label():
    q = Quote("BAMLH0A0HYM2", "HY spread (est.)", "fred_spread", 0, 3.53, -7.0, "bp", DAYS[-2], [])
    s = pd.Series([3.76, 3.63, 3.72, 3.77, 3.68, 3.60], index=DAYS[:-1])
    r = md._signal("HY spreads", 1, q, "353 bp", {"HYG": px([1] * 7)}, {q.key: s}, DAYS)
    assert round(r.w1, 1) == -10.0 and r.d1_label == "1D"
    r = md._signal("HY spreads", 1, q, "353 bp", {"HYG": px([1] * 7)}, {q.key: s.iloc[:-1]}, DAYS)
    assert r.d1_label == "Since Nov 27"


def test_ten_year_watch_needs_more_than_8bp_either_way():
    def label(move_bp):
        return md.rates({"^TNX": px([4.9] * 5 + [4.0, 4.0 + move_bp / 100])}, {}, DAYS)[0].label
    assert [label(x) for x in (8, -8, 8.1, -8.1, 0)] == ["neutral", "neutral", "WATCH", "WATCH", "neutral"]


def test_curve_never_mixes_dates_and_fred_is_the_backup():
    fred = {"DGS10": pd.Series([4.85, 4.94, 4.99], index=DAYS[3:6]), "DGS2": pd.Series([4.61, 4.69], index=DAYS[3:5])}
    ten, x = md.rates({"^TNX": px([4.9] * 6 + [5.05])}, fred, DAYS)
    assert round(x["curve"]["bp"]) == 25 and x["curve"]["date"] == DAYS[4] and round(x["curve"]["d1"]) == 1
    assert round(x["y2"]["d1"]) == 8 and ten.level == "5.05%"
    ten, _ = md.rates({}, fred, DAYS)
    assert ten.level == "4.99%" and ten.note == "FRED, Nov 30"


def test_reversal_tag_uses_the_numbers_shown():
    assert row(d1=1, w1=-1).reversal and row(d1=-1, w1=1).reversal
    assert not row(d1=1, w1=1).reversal and not row(d1=1, w1=None).reversal
    assert not row(d1=0.004, w1=-1).reversal                           # shows as 0.00%


def test_breadth_math_leaders_and_shared_dates():
    d = {"RSP": px([100, 100, 1, 1, 1, 110, 111]), "SPY": px([100, 100, 1, 1, 1, 100, 102]),
         "IWM": px([100, 100, 1, 1, 1, 100, 99]), "QQQ": px([100, 100, 1, 1, 1, 100, 103])}
    b = md.breadth(d)
    assert (b["lead_d1"], b["lead_w1"], b["tech"], b["tech_gap"]) == ("SPY leading", "RSP leading", "tech leading", 1.0)
    assert round(b["w1"]["IWM"], 6) == -1.0 and b["week_from"] == DAYS[1]
    late = {**d, "IWM": d["IWM"].iloc[:-1]}                            # one ETF is missing today's bar
    assert md.breadth({**late, "QQQ": d["QQQ"]}) is not None and md.breadth(late)["date"] == DAYS[-2]
    assert md.breadth({k: v for k, v in d.items() if k != "RSP"}) is None


def test_one_line_matches_the_requested_example():
    votes = [row(k) for k in ("ES=F", "^VIX", "HG=F", "USDJPY=X")]
    hy = row("BAMLH0A0HYM2", d1=-7, w1=12, unit="bp")
    ten = row("10Y", "WATCH", 12.9, 13.4, "bp", "5.05%")
    b = {"tech": "tech leading"}
    assert md.one_line("Risk-on", votes + [hy, ten], b) == (
        "Risk-on across the board, tech leading, but 10Y +13bp to 5.05% is the thing to watch; "
        "HY still wider on the 1-week, so this looks like a bounce.")
    hy.w1 = -10
    s = md.one_line("Risk-on", votes + [hy, ten], b)
    assert "bounce" not in s and "credit confirms" in s
    hy.d1_label = "Since Nov 27"
    assert "1-day" not in md.one_line("Risk-on", votes + [hy, ten], b)


def test_one_line_handles_partial_mixed_and_missing_data():
    s = md.one_line("Risk-on", [row("a"), row("b"), row("c", "neutral")], None)
    assert s == "Risk-on (2 of 3 voting signals)."
    assert "1 risk-on and 1 risk-off" in md.one_line("Mixed", [row("a"), row("b", "risk-off")], None)
    assert md.one_line("Mixed", [], None) == "No signal data right now."


def test_vote_thresholds_match_the_tone_engine():
    from analytics import briefing as br
    for key, floor in md.VOTE_MIN.items():
        for move, voted in ((floor * 0.99, False), (floor, True)):
            q = Quote(key, key, "price", 2, 1.0, move, "%", DAYS[-1], [])
            tone = br.risk_tone({"x": [q]})
            assert (tone["votes"][0][1] != 0) == voted, (key, move)


def test_reasons_are_plain_and_match_the_label():
    vix = row("^VIX", "risk-on", -2.38, -7, "pts")
    assert md.why(vix).startswith("Down 2.38 pts.") and "fear is easing" in md.why(vix)
    assert "less than the ±0.25%" in md.why(row("ES=F", "neutral", 0.1, 1))
    assert "isn't counted" in md.why(row("10Y", "WATCH", 12.7, 13, "bp")) and "never vote" in md.why(row("10Y", "neutral", 3, 1, "bp"))
    hy = row("BAMLH0A0HYM2", "risk-off", 5, 9, "bp")
    assert "more worried about defaults" in md.why(hy) and md.why(hy).startswith("Up 5.0 bp.")
    hy.d1_label = "Since Nov 30"
    assert md.why(hy).startswith("Up 5.0 bp since Nov 30.")


def test_breadth_reads():
    b = {"d1": {"RSP": 0.42, "SPY": -0.06, "IWM": -0.05, "QQQ": -0.60}, "w1": {"RSP": 2.59, "SPY": 2.76, "IWM": 3.08, "QQQ": 2.0},
         "tech": "tech lagging"}
    r = md.breadth_reads(b)
    assert "so the move is broad" in r["RSP"] and "opposite of the past week" in r["RSP"]
    assert r["IWM"].startswith("Small caps are moving with the S&P")
    assert "away from tech" in r["QQQ"]


def test_2s10s_never_mixes_dates():
    from analytics import briefing as br
    two = Quote("2YY=F", "UST 2Y", "fred_yield", 2, 4.69, 8, "bp", pd.Timestamp("2026-11-27"), [])
    ten = Quote("10Y=F", "UST 10Y", "yield", 2, 5.05, 12, "bp", pd.Timestamp("2026-12-01"), [])
    fred = {"DGS10": pd.Series([4.94], index=[pd.Timestamp("2026-11-27")]),
            "DGS2": pd.Series([4.69], index=[pd.Timestamp("2026-11-27")])}
    c = br.curve({"Rates": [two, ten]}, fred)
    assert not c["live"] and round(c["bp"]) == 25 and "Nov 27" in br.curve_note(c)
    assert br.curve({"Rates": [two, ten]}) is None
    two.asof = pd.Timestamp("2026-12-01")
    c = br.curve({"Rates": [two, ten]}, fred)
    assert c["live"] and round(c["bp"]) == 36 and br.curve_note(c) == "10Y minus 2Y, both Dec 01"


def test_premarket_movers_filters_and_ranks(monkeypatch=None):
    import data_loader as dl
    import yfinance as yf
    q = lambda s, pct, px=50.0, cap=5e9, kind="EQUITY": {"symbol": s, "shortName": s, "preMarketChangePercent": pct,
                                                          "preMarketPrice": px, "marketCap": cap, "quoteType": kind,
                                                          "preMarketTime": 1796221740}
    fake = [q("GTLB", 23.5), q("PENNY", 40, px=3), q("TINY", 30, cap=1e9), q("ETF", 25, kind="ETF"), q("NTAP", -6.0),
            {"symbol": "NOPRE", "marketCap": 9e9, "quoteType": "EQUITY"}]
    old_screen, old_earn = yf.screen, dl._earnings_premarket
    yf.screen = lambda name, count=250: {"quotes": fake}
    dl._earnings_premarket = lambda skip: ([], [])
    try:
        rows, warns = dl._premarket_movers(5)
    finally:
        yf.screen, dl._earnings_premarket = old_screen, old_earn
    assert sorted(r["symbol"] for r in rows) == ["GTLB", "NTAP"] and all(r["phase"] == "pre" for r in rows) and not warns


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
