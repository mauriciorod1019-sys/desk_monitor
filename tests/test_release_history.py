"""US data as first published: no look-ahead, growth rates from one release, safe refreshes. Offline."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import pytest
import requests

import release_history as rh

# Nonfarm payrolls as FRED's archive has them: (month, published, thousands of jobs)
PAYROLLS = [("2025-04-01", "2025-06-06", "159561"), ("2025-05-01", "2025-06-06", "159700"),
            ("2025-05-01", "2025-07-03", "159577"), ("2025-06-01", "2025-07-03", "159724"),
            ("2025-05-01", "2026-02-11", "158498"), ("2025-06-01", "2026-02-11", "158478")]


def api(rows, page=100000):
    def get(series, offset):
        return {"count": len(rows), "observations": [{"date": d, "realtime_start": p, "value": v}
                                                     for d, p, v in rows[offset:offset + page]]}
    return get


def db(rows, series="PAYEMS", **k):
    con = rh.connect(":memory:")
    assert rh.update(con, [series], get=api(rows, **k)) == []
    return con


def test_june_2025_payrolls_first_print_and_revision():
    f = rh.first_prints(db(PAYROLLS), "PAYEMS").set_index("period")
    r = f.loc["2025-06-01"]
    assert (r["first"], r["today"]) == (147, -20)
    assert r["released"] == pd.Timestamp("2025-07-03 08:30", tz="America/New_York")
    assert list(f.index) == [pd.Timestamp("2025-06-01")]          # April and May came with the archive's first copy


def test_as_known_waits_for_the_release_time():
    con = db(PAYROLLS)
    june = pd.Timestamp("2025-06-01")
    for when, known in (("2025-07-03", False), ("2025-07-03 08:29", False), ("2025-07-03 08:30", True),
                        ("2025-07-03 12:29+00:00", False), ("2025-07-03 12:30+00:00", True)):
        assert (june in rh.as_known(con, "PAYEMS", when).index) == known, when
    assert rh.as_known(con, "PAYEMS", "2025-12-31")[june] == 159724
    assert rh.as_known(con, "PAYEMS", "2026-03-01")[june] == 158478


def test_unpublished_month_stays_blank():
    rows = [(f"2025-0{m}-01", "2025-09-11", "100") for m in range(1, 9)] + [
            ("2025-09-01", "2025-10-24", "101"), ("2025-10-01", "2025-12-18", "."),
            ("2025-11-01", "2025-12-18", "102")]
    f = rh.first_prints(db(rows, "CPIAUCSL"), "CPIAUCSL").set_index("period")
    assert pd.Timestamp("2025-10-01") not in f.index and pd.isna(f.loc["2025-11-01", "first"])


def test_history_added_late_is_not_called_a_first_print():
    rows = [("2025-05-01", "2025-06-06", "3"), ("2010-01-01", "2025-07-03", "9"), ("2025-06-01", "2025-07-03", "4")]
    assert list(rh.first_prints(db(rows, "UNRATE"), "UNRATE")["period"]) == [pd.Timestamp("2025-06-01")]


def test_long_histories_come_in_pages():
    assert db(PAYROLLS, page=4).execute("SELECT COUNT(*) FROM versions").fetchone()[0] == 6


def test_bad_answers_keep_the_saved_copy():
    con = db(PAYROLLS)

    def down(series, offset):
        raise RuntimeError("HTTP 500")
    for get in (api(PAYROLLS[:2]), api([]), down):
        assert len(rh.update(con, ["PAYEMS"], get=get)) == 1
        assert con.execute("SELECT COUNT(*) FROM versions").fetchone()[0] == 6


def test_errors_never_show_the_key(monkeypatch):
    import config
    import data_loader
    monkeypatch.setattr(config, "secret", lambda name: "SECRETKEY")

    def fail(url, params, **k):
        r = requests.Response()
        r.status_code = 400
        raise requests.HTTPError(f"400 for {url}?api_key={params['api_key']}", response=r)
    monkeypatch.setattr(data_loader, "_get_retry", fail)
    with pytest.raises(RuntimeError) as e:
        rh._get("PAYEMS", 0)
    assert str(e.value) == "HTTP 400" and e.value.__suppress_context__
    assert "SECRETKEY" not in " ".join(rh.update(rh.connect(":memory:"), ["PAYEMS"]))
