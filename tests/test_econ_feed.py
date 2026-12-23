"""Yahoo's economic calendar: every day arrives, and a missing forecast is never dressed up as a surprise. Offline."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd

import data_loader as dl
import pipeline
from views import events as ev


class FakeYahoo:
    """Like the real one: 100 rows at most, newest first, end date included."""
    per_day, bad = 60, None

    def get_economic_events_calendar(self, start, end, limit, offset=0):
        if start == self.bad:
            raise ConnectionError("down")
        rows = [(f"Event {d:%m%d}-{i}", "US", d + pd.Timedelta(minutes=i // 20), "Nov", 1.0, np.nan, 2.0)
                for d in pd.date_range(start, end, tz="UTC") for i in range(self.per_day) if d < pd.Timestamp(end, tz="UTC") or i == 0]
        df = pd.DataFrame(rows, columns=["Event", "Region", "Event Time", "For", "Actual", "Expected", "Last"])
        return df.sort_values("Event Time", ascending=False).iloc[offset:offset + min(limit, 100)].set_index("Event")


def fetch(monkeypatch, per_day=60, bad=None):
    import yfinance as yf
    monkeypatch.setattr(FakeYahoo, "per_day", per_day)
    monkeypatch.setattr(FakeYahoo, "bad", bad)
    monkeypatch.setattr(yf, "Calendars", FakeYahoo)
    dl.fetch_econ_calendar.clear()
    return dl.fetch_econ_calendar(5, back=2)


def test_a_week_over_100_rows_keeps_its_earliest_days(monkeypatch):
    today = pd.Timestamp.now(tz="America/New_York").tz_localize(None).normalize()
    for per_day in (60, 250):
        df = fetch(monkeypatch, per_day).data
        n = df.groupby(df["Event Time"].dt.strftime("%m-%d")).size()
        assert all(n[f"{today + pd.Timedelta(days=d):%m-%d}"] == per_day for d in range(-2, 6)), per_day
        assert not df.duplicated(["Event", "Event Time"]).any()


def test_one_failed_day_is_named_and_the_rest_kept(monkeypatch):
    today = pd.Timestamp.now(tz="America/New_York").tz_localize(None).normalize()
    r = fetch(monkeypatch, bad=f"{today:%Y-%m-%d}")
    assert len(r.data) > 300 and f"{today:%b %d}" in r.warnings[0]


def test_missing_forecasts_are_disclosed_and_score_nothing(monkeypatch):
    fetch(monkeypatch)
    dl.fetch_econ_calendar.clear()
    sc, idx, warns = pipeline.surprises(False)
    dl.fetch_econ_calendar.clear()
    assert idx.empty and sc["surprise"].isna().all() and any("not publishing" in w for w in warns)


def test_release_text_labels_prior_as_prior():
    n = np.nan
    assert ev.release_text({"actual": 4.9, "expected": 4.8, "last": 5}) == "4.9 vs 4.8"
    assert ev.release_text({"actual": 4.9, "expected": n, "last": 5}) == "4.9, prior 5"
    assert ev.release_text({"actual": n, "expected": n, "last": 5}) == "prior 5"


def test_key_releases_drop_minor_and_foreign_noise():
    t = pd.Timestamp("2026-12-23 08:30")
    sc = pd.DataFrame([("CPI MM", "US", t, 1.0), ("Cold Pork Belly Stocks*", "US", t, 1.0), ("CPI YY", "QA", t, 1.0),
                       ("GDP Final", "US", t, np.nan), ("Retail Sales MM", "US", t - pd.Timedelta(days=5), np.nan)],
                      columns=["event", "region", "time", "actual"])
    rel, nxt = ev.key_releases(sc, t - pd.Timedelta(hours=1))
    assert list(rel["event"]) == ["CPI MM"] and list(nxt["event"]) == ["GDP Final"]
