"""Idea Lab: fair expectations, no trading before the news, honest luck test, and a log that can't be edited. Offline."""
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd
import pytest

import config
import kalshi_history as kh
import release_history as rh
from analytics import idea_lab as lab
from analytics import sessions

NY = "America/New_York"
D = pd.Timestamp
NOW = D("2026-12-23 12:00", tz=NY)
WHY = "strong jobs data means fewer Fed cuts"
IDEA = lab.Idea("Payrolls", "odds", "both", "SHY", -1, 0)


def odds(*pairs):
    return pd.DataFrame([{"strike_type": "greater", "floor": f, "prob": p, "weak": ""} for f, p in pairs])


def calendar(n=1500):
    hol = sessions.us_holidays(D("2020-01-01").date(), D("2027-01-01").date())
    return pd.DatetimeIndex([D(d) for d in np.busday_offset("2020-01-02", range(n), roll="forward", holidays=hol)])


def world(n=60, effect=0.0, seed=1, side=None):
    """`n` monthly 8:30 releases and a market that moves `effect`% from open to close in the surprise's direction."""
    rng, idx = np.random.default_rng(seed), calendar()
    days = idx[30::21][:n]
    side = rng.choice([-1.0, 1.0], n) if side is None else np.asarray(side, float)
    rel = pd.DataFrame({"released": [(d + pd.Timedelta("08:30:00")).tz_localize(NY) for d in days], "number": side, "expected": 0.0,
                        "side": side})
    ret = rng.normal(0, 0.1, len(idx))
    ret[idx.isin(days)] += effect * side
    return rel, pd.DataFrame({"Open": 100.0, "Close": 100 * (1 + ret / 100)}, index=idx)


# --- expectations -------------------------------------------------------------------------------------------------
def test_dec_2026_cpi_was_in_line():
    e = lab.expected_from_odds(odds((3.5, .945), (3.6, .695), (3.7, .265), (3.8, .045)), 0.1)      # Kalshi, the night before
    assert 3.65 < e < 3.75                                                                          # and 3.7% was reported


def test_odds_that_do_not_bracket_the_middle_are_unusable():
    assert np.isnan(lab.expected_from_odds(odds((3.5, .4), (3.6, .2)), 0.1))
    assert np.isnan(lab.expected_from_odds(odds((3.5, .9), (3.6, .8)), 0.1))
    assert lab.expected_from_odds(odds((100000, .75), (150000, .25)), 1, 1000) == 125.5


def _dbs():
    rc, kc = rh.connect(":memory:"), kh.connect(":memory:")
    rows, prints = [], [150, 100, 120, 200]
    level, months = 1000, pd.date_range("2026-05-01", periods=6, freq="MS")
    rows += [("PAYEMS", f"{months[0]:%F}", "2026-07-03", level), ("PAYEMS", f"{months[1]:%F}", "2026-07-03", level)]
    for m, x, pub in zip(months[2:], prints, ("2026-08-07", "2026-09-04", "2026-10-02", "2026-11-06")):
        level += x
        rows.append(("PAYEMS", f"{m:%F}", pub, level))
    rc.executemany("INSERT INTO versions VALUES (?,?,?,?)", rows)
    ts = lambda s: int(D(s, tz=NY).timestamp())
    for f, before, after in ((100000, .8, .99), (200000, .2, .99)):
        t = f"E-{f}"
        kc.execute("INSERT INTO markets (ticker, series, event, strike_type, floor, open_ts, close_ts) VALUES (?,?,?,?,?,?,?)",
                   (t, "KXPAYROLLS", "E", "greater", f, ts("2026-10-10"), ts("2026-11-06 08:25")))
        for day, p in (("2026-11-06", before), ("2026-11-07", after)):          # the second is after the release
            kc.execute("INSERT INTO prices VALUES (?,?,?,?,?,?,?)", (t, ts(day), p - .01, p + .01, p, 5, 5))
    return rc, kc


def test_releases_use_first_prints_and_the_night_before_odds():
    rc, kc = _dbs()
    r = lab.releases("Payrolls", "odds", rc, kc)
    assert len(r) == 1 and r.loc[0, "number"] == 200 and abs(r.loc[0, "expected"] - 150.5) < 1e-6 and r.loc[0, "side"] == 1
    r = lab.releases("Payrolls", "recent", rc, kc)
    assert round(r["expected"].iloc[-1], 2) == round((150 + 100 + 120) / 3, 2) and r["side"].iloc[-1] == 1
    assert r["side"].iloc[:3].isna().all()


def test_ideas_say_above_or_below_since_a_high_unemployment_number_is_not_a_beat():
    t = lab.Idea("Unemployment rate", "odds", "both", "SPY", -1, 0).text()
    assert "is above what Kalshi's odds pointed to" in t and "falls (and rises when it is below)" in t


# --- entry and exit -----------------------------------------------------------------------------------------------
def test_entry_is_the_open_after_the_news():
    idx = pd.DatetimeIndex(["2026-12-03", "2026-12-04", "2026-12-07", "2026-12-08"])
    bars = pd.DataFrame({"Open": [100, 110, 120, 130.], "Close": [100, 111, 126, 130.]}, index=idx)
    r = lambda t: pd.DataFrame({"released": [D(t, tz=NY)], "number": [1], "expected": [0], "side": [1.0]})
    e, _ = lab.outcomes(r("2026-12-04 08:30"), bars, 0, D("2026-12-23"))
    assert e.loc[0, "entry"] == D("2026-12-04") and round(e.loc[0, "ret"], 3) == .909 and round(e.loc[0, "jump"], 6) == 10
    e, _ = lab.outcomes(r("2026-12-04 10:00"), bars, 0, D("2026-12-23"))          # out after the open: next session
    assert e.loc[0, "entry"] == D("2026-12-07") and round(e.loc[0, "ret"], 6) == 5
    e, _ = lab.outcomes(r("2026-12-04 08:30"), bars, 1, D("2026-12-23"))
    assert e.loc[0, "exit"] == D("2026-12-07")


def test_good_friday_jobs_report_trades_on_monday():
    assert lab._session(D("2023-04-07"), 0) == D("2023-04-10")


def test_unfinished_and_missing_days_are_left_out_and_counted():
    rel, bars = world(10)
    first = rel["released"].dt.tz_localize(None).dt.normalize()
    e, left = lab.outcomes(rel, bars.drop(first[3]), 0, first[9])
    assert len(e) == 8 and left == {"no price for that day": 1, "not finished yet": 1}


# --- the test -----------------------------------------------------------------------------------------------------
def result(rel, bars, idea=IDEA, tries=1):
    con = lab.connect(":memory:")
    lab.lock_and_test(con, idea, WHY, rel, bars, NOW)
    r = lab.load(con)[0]
    return r if tries == 1 else {**r, **lab.judge(idea, r["trades"].drop(columns=["pos", "net", "reaction"]), r["luck"], tries)}


def test_a_planted_effect_passes_and_the_opposite_idea_fails():
    rel, bars = world(effect=-0.2)
    assert result(rel, bars)["verdict"] == "Pass"
    assert result(rel, bars, lab.Idea("Payrolls", "odds", "both", "SHY", 1, 0))["verdict"] == "Fail"


def test_random_markets_rarely_pass():
    passed = sum(result(*world(seed=s))["verdict"] == "Pass" for s in range(150))
    assert passed <= 14                                         # 5% of 150 is 7.5; 14 leaves room for chance


def test_a_rising_market_does_not_make_buying_look_clever():
    rel, bars = world(side=[1, -1] * 30)
    bars["Close"] += 0.3
    r = result(rel, bars, lab.Idea("Payrolls", "odds", "above", "SPY", 1, 0))
    assert r["avg"] > 0.2 and r["luck"] > 0.05 and r["verdict"] == "Fail"


def test_moving_releases_by_a_day_loses_the_effect():
    rel, bars = world(effect=-0.2)
    rel["released"] += pd.Timedelta(days=1)
    assert result(rel, bars)["verdict"] == "Fail"


def test_small_samples_are_not_judged_and_more_tries_raise_the_bar():
    assert result(*world(20, effect=-0.5))["verdict"] == "Not enough data"
    rel, bars = world(effect=-0.2)
    assert [round(result(rel, bars, tries=t)["bar"], 4) for t in (1, 20)] == [0.05, 0.0025]


def test_in_line_releases_are_not_traded():
    rel, bars = world(side=[1, 0, -1, 0] * 15)
    assert result(rel, bars)["n"] == 30


def test_costs_come_off_every_trade():
    rel, bars = world()
    bars["Close"] = 100.0
    assert abs(result(rel, bars)["avg"] + config.IDEA_COST_PCT) < 1e-9


# --- the log ------------------------------------------------------------------------------------------------------
def test_locked_ideas_cannot_be_changed_deleted_or_retested():
    con, (rel, bars) = lab.connect(":memory:"), world()
    lab.lock_and_test(con, IDEA, WHY, rel, bars, NOW)
    for sql in ("UPDATE ideas SET luck = 0", "DELETE FROM ideas"):
        with pytest.raises(sqlite3.DatabaseError):
            con.execute(sql)
    with pytest.raises(lab.LabError, match="idea 1"):
        lab.lock_and_test(con, IDEA, WHY, rel, bars, NOW)
    with pytest.raises(lab.LabError, match="why"):
        lab.lock_and_test(con, lab.Idea("Payrolls", "odds", "both", "TLT", -1, 0), "because", rel, bars, NOW)
    assert len(lab.load(con)) == 1


def test_each_idea_on_a_release_raises_the_bar_for_all_of_them():
    con, (rel, bars) = lab.connect(":memory:"), world()
    for m in ("SHY", "TLT"):
        lab.lock_and_test(con, lab.Idea("Payrolls", "odds", "both", m, -1, 0), WHY, rel, bars, NOW)
    lab.lock_and_test(con, lab.Idea("GDP growth", "odds", "both", "SHY", -1, 0), WHY, rel, bars, NOW)
    assert [(r["idea"].release, r["bar"]) for r in lab.load(con)] == [("GDP growth", .05), ("Payrolls", .025), ("Payrolls", .025)]


def test_later_releases_are_scored_apart():
    con, (rel, bars) = lab.connect(":memory:"), world()
    cut = rel["released"].iloc[49] + pd.Timedelta(days=2)
    lab.lock_and_test(con, IDEA, WHY, rel, bars, cut)
    r = lab.load(con)[0]
    assert r["n"] == 50 and len(lab.since_locked(r, rel, bars, NOW)) == 10
