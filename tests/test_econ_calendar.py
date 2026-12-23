"""The event calendar: official dates, rule-based releases, and what the briefing shows from them. Offline."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

import briefing_snapshot as bs
import config
from analytics import econ_calendar as ec, headlines as hl, ideas

T = pd.Timestamp


def names(start, end, extras=None):
    return [f"{e['at']:%m-%d %H:%M} {e['event']}" for e in ec.build(T(start), T(end), extras)]


def test_the_morning_that_was_missed():
    """Dec 23, 2026: the briefing skipped PCE and GDP and pointed at the Jan 8 jobs report."""
    first = ec.next_events(T("2026-12-23 08:00"))[0]
    assert first["days"] == 0 and first["time"] == "08:30" and first["event"].startswith("PCE inflation (Nov)")
    assert all(x in first["event"] for x in ("GDP Q3 (3rd est.)", "Durable goods (Nov)", "Jobless claims"))


def test_released_events_drop_off_and_a_big_one_always_shows():
    ev = ec.next_events(T("2026-12-23 16:30"))
    assert "PCE" not in " ".join(e["event"] for e in ev) and "close early" in ev[0]["event"]
    assert len(ev) == 3 and ev[-1]["tier"] == 1 and ev[-1]["event"] == "Jobs report (Dec)"
    # 8:35 AM New York is 13:35 UTC: a cloud machine's clock must not change the answer
    assert "PCE" not in ec.next_events(T("2026-12-23 13:35", tz="UTC"))[0]["event"]
    assert "PCE" in ec.next_events(T("2026-12-23 13:25", tz="UTC"))[0]["event"]


def test_jobless_claims_move_for_holidays():
    claims = [x for x in names("2026-12-21", "2027-01-08") if "claims" in x]
    assert claims == ["12-23 08:30 Jobless claims", "12-31 08:30 Jobless claims", "01-07 08:30 Jobless claims"]


def test_gdp_estimates_and_reference_periods():
    ev = names("2027-01-01", "2027-12-31")
    for x in ("01-28 08:30 GDP Q4 (advance)", "02-25 08:30 GDP Q4 (2nd est.)", "03-31 08:30 GDP Q4 (3rd est.)",
              "04-29 08:30 GDP Q1 (advance)", "12-22 08:30 GDP Q3 (3rd est.)", "01-08 08:30 Jobs report (Dec)",
              "01-29 08:30 Employment cost index (Q4)", "01-07 08:30 Trade balance (Nov)", "02-17 14:00 FOMC minutes (Jan meeting)"):
        assert x in ev, x


def test_every_official_date_is_a_trading_weekday():
    closed = {e["at"].normalize() for e in ec.build(T("2026-12-01"), T("2027-12-31")) if e["event"] == "US markets closed"}
    for e in ec.build(T("2026-12-01"), T("2027-12-31")):
        assert e["at"].weekday() < 5, e
        if e["kind"] in ("fed", "auction") or "ISM" in e["event"]:
            assert e["at"].normalize() not in closed, e
    assert all(len(days) == 12 for *_, days in config.ECON_2027)


def test_ism_rule_skips_the_new_year_holiday():
    ev = names("2027-01-01", "2027-01-31")
    assert "01-04 10:00 ISM manufacturing (Dec)" in ev and "01-06 10:00 ISM services (Dec)" in ev


def test_announced_auction_replaces_the_tentative_one():
    rows = [{"type": "Note", "originalSecurityTerm": "2-Year", "competitiveAuctionCloseDate": "2026-12-28T00:00:00",
             "competitiveAuctionCloseTime": "11:30 AM", "offeringAmount": "69000000000"},
            {"type": "FRN", "originalSecurityTerm": "2-Year", "competitiveAuctionCloseDate": "2026-12-28",
             "competitiveAuctionCloseTime": "11:30 AM"},
            {"type": "Bill", "originalSecurityTerm": "13-Week"}, {"type": "Note", "originalSecurityTerm": "5-Year"}]
    live = ec.parse_auctions(rows)
    assert len(live) == 1 and not live[0]["tentative"]
    two = [x for x in names("2026-12-28", "2026-12-28 23:59", live) if "2-Year" in x]
    assert two == ["12-28 11:30 2-Year Treasury auction ($69bn)"]
    assert any("5-Year Treasury" in x for x in names("2026-12-28", "2026-12-28 23:59", live))


def test_fed_calendar_parsing():
    ev = ec.parse_fed([{"type": "Speeches", "title": "Speech - Chair A. Person", "month": "2027-01", "days": "11", "time": "2:15 p.m."},
                       {"type": "Testimony", "title": "Testimony - Vice Chair B. Person", "month": "2027-01", "days": "12, 13", "time": "10:00 a.m."},
                       {"type": "Speeches", "title": "Speech - No Time", "month": "2027-01", "days": "14", "time": ""},
                       {"type": "Stat", "title": "G.17", "month": "2027-01", "days": "15", "time": "9:15 a.m."}])
    assert [(f"{e['at']:%m-%d %H:%M}", e["tier"]) for e in ev] == [("01-11 14:15", 2), ("01-12 10:00", 3), ("01-13 10:00", 3)]


def test_only_real_releases_are_offered_as_causes():
    rel = ec.releases(T("2026-12-21"), T("2026-12-31"))
    assert rel[0] == ("2026-12-23", "08:30", "PCE inflation (Nov)")            # biggest first within the day
    assert not any(w in e for _, _, e in rel for w in ("auction", "close", "Fed speech"))
    pick = hl.pick([], T("2026-12-23 13:00", tz="UTC"), [], {}, {}, rel)
    assert next(p for p in pick if p.slot == "macro").topic == "Inflation"
    cats = " ".join(e for _, e in ideas.catalysts("SP500", T("2026-12-23")))
    assert "PCE inflation (Nov)" in cats and "Jobs report (Dec)" in cats and "claims" not in cats


def test_warns_before_a_schedule_runs_out():
    assert ec.coverage_warnings(T("2026-12-23")) == []
    assert any("Treasury auctions" in w for w in ec.coverage_warnings(T("2027-04-10")))


def test_agenda_groups_by_day_and_flags_tentative():
    days = ec.agenda(T("2026-12-23 08:00"))
    assert [f"{d['date']:%m-%d}" for d in days] == ["12-23", "12-24", "12-25", "12-28", "12-29", "12-30"]
    auctions = next(d for d in days if f"{d['date']:%m-%d}" == "12-28")["items"]
    assert auctions[0]["tentative"] and "2-Year" in auctions[0]["event"]


def test_email_shows_the_week_and_old_snapshots_still_render():
    from test_snapshot_render import SNAP
    assert "Next 7 days" not in bs.render(SNAP)
    out = bs.render({**SNAP, "agenda": [{"day": "Wed Dec 23", "items": ["08:30 PCE inflation (Nov)", "13:00 5-Year TIPS"]}]})
    assert "Next 7 days" in out and "08:30 PCE inflation (Nov); 13:00 5-Year TIPS" in out
