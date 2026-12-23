"""One test per finding from the Dec 23, 2026 data-trust audit. Offline."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd

import briefing_snapshot as bs
import config
import data_loader as dl
import pipeline
from analytics import briefing as br, macro, mood as md, rates, rotation as rot, sessions as ses, volatility as vol

D = pd.to_datetime


def bars(closes: dict, **cols) -> pd.DataFrame:
    df = pd.DataFrame({"Close": pd.Series({D(k): v for k, v in closes.items()}, dtype=float)})
    for c in ("Open", "High", "Low"):
        df[c] = df["Close"]
    df["Volume"] = 1.0
    for k, v in cols.items():
        df[k] = v
    return df


# 1. futures rolls -----------------------------------------------------------------------------------------------
def test_roll_uses_the_current_contracts_own_history():
    days = pd.bdate_range("2026-12-08", "2026-12-21")
    cont = bars({d: 7215.0 for d in days[:-1]} | {days[-1]: 7414.75})
    own = bars({d: 7372.0 for d in days[:-1]} | {days[-1]: 7414.75})
    out = dl.splice_contract(cont, own)
    assert round(ses.day_change(cont["Close"]), 2) == 2.77 and round(ses.day_change(out["Close"]), 2) == 0.58
    assert dl.splice_contract(cont, None) is None


def test_unknown_contract_shows_no_change_and_casts_no_vote():
    df = bars({"2026-12-18": 7215.0, "2026-12-21": 7414.75})
    df.attrs["roll_unknown"] = True
    q = {x.key: x for x in br.desk_quotes({"ES=F": df}, {})["US equities"]}["ES=F"]
    assert br.fmt_change(q) == "n/a" and "contract roll" in q.note
    assert br.risk_tone({"US equities": [q]})["votes"] == []


# 2. blank closes ------------------------------------------------------------------------------------------------
def test_blank_close_is_filled_from_that_exchanges_own_day():
    df = bars({"2026-12-18": 5150.0, "2026-12-21": 5290.34, "2026-12-23": 5218.78})     # Yahoo dropped Dec 22
    idx = pd.DatetimeIndex(["2026-12-22 09:00", "2026-12-22 15:25", "2026-12-23 13:00"], tz="Asia/Seoul").tz_convert("UTC")
    out, blank = dl.fill_blank_closes("^KS11", df, pd.Series([5200.0, 5167.21, 5218.0], index=idx))
    assert out.loc["2026-12-22", "Close"] == 5167.21 and out.loc["2026-12-23", "Close"] == 5218.78 and not blank
    assert round(ses.day_change(out["Close"]), 2) == 1.0                                 # not -1.35% over two sessions
    q = br.make_quote("^KS11", "KOSPI", "price", 1, out["Close"])
    assert q.note == "prior close from 5-minute bars"


def test_unfillable_blank_gives_no_one_day_change_anywhere():
    df = bars({"2026-12-18": 1.0, "2026-12-21": 100.0, "2026-12-22": np.nan, "2026-12-23": 103.0})
    df.loc["2026-12-22", "Open"] = 101.0
    out, blank = dl.fill_blank_closes("SPY", df, None)
    ses.note_gaps(out, blank)
    assert [f"{b:%m-%d}" for b in blank] == ["12-22"]
    assert np.isnan(rot.pct_change(out)) and br.fmt_change(br.make_quote("SPY", "SPY", "price", 2, out["Close"])) == "n/a"
    assert br.sector_moves({"XLK": out}) == []
    q = {"SPY": out}
    assert md.breadth({t: out for t in md.BREADTH}) is None and q


# 3. dates and old sessions --------------------------------------------------------------------------------------
def test_email_dates_every_number_and_mutes_old_sessions():
    today, before = bars({"2026-12-21": 100.0, "2026-12-22": 99.0}), bars({"2026-12-18": 100.0, "2026-12-21": 101.0})
    quotes = br.desk_quotes({"ES=F": today, "^GSPC": before}, {}, today=D("2026-12-22"))
    ref = br.session_ref(quotes)
    es, spx = quotes["US equities"]
    assert not br.is_old(es, ref) and br.is_old(spx, ref) and br.dated_note(spx) == "Dec 21"
    html = bs._tile({"label": "S&P 500", "level": "101", "change": "▲ +1.00%", "up": True, "old": True, "asof": "Dec 21"})
    assert "Dec 21" in html and bs.UP not in html


# 4. central banks -----------------------------------------------------------------------------------------------
def test_central_bank_rates_flag_a_passed_decision():
    cb = rates.central_bank_table({}, D("2026-12-23")).set_index("code")
    assert not cb["outdated"].any()
    assert cb.loc[["BOJ", "BOC", "RBNZ", "ECB"], "rate"].tolist() == [1.50, 2.75, 3.00, 2.75]
    later = rates.central_bank_table({"DFEDTARU": pd.Series([4.25], index=[D("2027-01-28")])}, D("2027-01-28")).set_index("code")
    assert later.loc["BOJ", "outdated"] and not later.loc["FED", "outdated"] and not later.loc["RBA", "outdated"]


# 5. dividends ---------------------------------------------------------------------------------------------------
def test_dividend_yahoo_has_not_applied_yet_is_applied_once():
    late = bars({"2026-12-18": 89.14, "2026-12-21": 87.26}, Dividends=[0.0, 0.891])
    late["Adj Close"] = late["Close"]                                                    # listed but not applied
    done = late.assign(**{"Adj Close": [89.14 - 0.891, 87.26]})                          # Yahoo's later version
    a, b = (ses.day_change(dl.adjust_dividends(x)["Close"]) for x in (late, done))
    assert round(ses.day_change(late["Close"]), 2) == -2.11 and round(a, 2) == round(b, 2) == -1.12


# 6. inflation ---------------------------------------------------------------------------------------------------
def test_yoy_matches_calendar_months_when_one_is_missing():
    idx = pd.date_range("2024-01-01", "2026-11-01", freq="MS")
    cpi = pd.Series(100 * 1.003 ** np.arange(len(idx)), index=idx).drop(D("2025-10-01"))
    y, want = macro.transform(cpi, "yoy"), (1.003 ** 12 - 1) * 100
    assert np.isnan(y[D("2026-10-01")]) and np.isnan(y[D("2025-10-01")] if D("2025-10-01") in y else np.nan)
    assert abs(y[D("2026-09-01")] - want) < 1e-9 and abs(y[D("2026-11-01")] - want) < 1e-9
    x = br.inflation({"CPIAUCNS": cpi, "CPIAUCSL": cpi})[0]
    assert abs(x["yoy"] - want) < 1e-9 and "n/a" in br.prior_text(x)
    assert macro.indicator(cpi, "yoy")["prev_note"] == " (Sep 2026)"


# 7. live quotes -------------------------------------------------------------------------------------------------
def test_live_quote_lands_on_the_exchanges_trading_day():
    nk = bars({"2026-12-21": 61438.76, "2026-12-22": 61013.6})
    out = dl.overlay_quote(nk, (60381.08, pd.Timestamp("2026-12-22 19:45"), None), "^N225")     # 9:45 AM Dec 23, Tokyo
    assert out.index[-1] == D("2026-12-23") and out.loc["2026-12-22", "Close"] == 61013.6
    assert ses.trade_day("ES=F", pd.Timestamp("2026-12-22 18:30")) == D("2026-12-23")
    assert ses.trade_day("ES=F", pd.Timestamp("2026-12-20 18:30")) == D("2026-12-21")           # Sunday evening
    assert ses.trade_day("SPY", pd.Timestamp("2026-12-22 15:59")) == D("2026-12-22")


def test_daily_fix_never_replaces_a_market_price():
    fx = bars({"2026-12-21": 1.07, "2026-12-22": 1.065})
    fix = lambda day: (1.069, pd.Timestamp(day) + pd.Timedelta(hours=10), dl.DAILY_FIX)
    assert dl.overlay_quote(fx, fix("2026-12-22"), "EURUSD=X")["Close"].iloc[-1] == 1.065
    assert dl.overlay_quote(fx, fix("2026-12-23"), "EURUSD=X")["Close"].iloc[-1] == 1.069


# 8. bonds curve -------------------------------------------------------------------------------------------------
def test_curve_needs_both_yields_on_the_same_day():
    two, ten = pd.Series([4.81, 4.86], index=D(["2026-12-18", "2026-12-21"])), pd.Series([5.02], index=[D("2026-12-21")])
    tnx = bars({"2026-12-21": 5.010, "2026-12-22": 5.011})
    c = br.curve(br.desk_quotes({"^TNX": tnx}, {"DGS2": two}), {"DGS2": two, "DGS10": ten})
    assert round(c["bp"]) == 16 and c["date"] == D("2026-12-21")
    assert config.UST_3M_FRED == "DGS3MO"


# 9. option days -------------------------------------------------------------------------------------------------
def test_sessions_left_skips_finished_sessions_and_holidays():
    t = pd.Timestamp
    assert ses.sessions_left(t("2026-12-22 16:30"), t("2026-12-23")) == 1
    assert ses.sessions_left(t("2026-12-22 10:00"), t("2026-12-23")) == 2
    assert ses.sessions_left(t("2026-12-23 16:30"), t("2026-12-31")) == 5                       # Christmas is closed
    assert ses.sessions_left(t("2026-12-23 16:30"), t("2026-12-23")) == 0
    leg = pd.DataFrame({"strike": [100.0], "bid": [0.99], "ask": [1.01], "lastPrice": [1.0]})
    q = vol.atm_straddle("X", leg, leg, 100, "2026-12-23", t("2026-12-22 16:30"))
    assert q.dte_trading == 1 and round(q.implied_vol, 3) == 0.398
    assert vol.atm_straddle("X", leg, leg, 100, "2026-12-23", t("2026-12-23 16:30")) is None


# 10. silent fallbacks -------------------------------------------------------------------------------------------
def test_old_yield_future_is_not_called_live():
    old = bars({"2026-11-02": 4.20, "2026-11-03": 4.25})
    q = br.desk_quotes({"2YY=F": old}, {}, today=D("2026-12-23"))["Rates"][0]
    assert "live" not in q.note and br.dated_note(q).startswith("Nov 03")
    fred = {"DGS2": pd.Series([4.81, 4.86], index=D(["2026-12-18", "2026-12-21"]))}
    q = br.desk_quotes({"2YY=F": old}, fred, today=D("2026-12-23"))["Rates"][0]
    assert br.fmt_level(q) == "4.86%" and "fallback" in q.note                                  # newer source wins


def test_old_fred_series_and_estimated_fed_funds_rate_warn():
    s = pd.Series([4.0, 4.1, 4.1], index=D(["2026-06-01", "2026-06-02", "2026-06-03"]))
    assert "days old" in dl.fred_age_warning("DGS2", s, D("2026-12-23"))
    assert dl.fred_age_warning("DGS2", s, D("2026-06-05")) is None
    orig = dl.fetch_fred, dl.fetch_daily_ohlcv
    try:
        dl.fetch_fred = lambda ids, demo=False: dl.LoadResult({"DFEDTARU": pd.Series([4.25], index=[D("2026-12-22")])})
        dl.fetch_daily_ohlcv = lambda tk, period="", demo=False: dl.LoadResult({t: bars({"2026-12-22": 95.8}) for t in tk})
        _, effr, warns = pipeline.fed_path(False)
    finally:
        dl.fetch_fred, dl.fetch_daily_ohlcv = orig
    assert round(effr, 2) == 4.13 and any("estimated from the target range" in w for w in warns)


# 11. labels -----------------------------------------------------------------------------------------------------
def test_labels_no_change_dates_and_headings():
    q = br.make_quote("2Y", "UST 2Y", "fred_yield", 2, pd.Series([4.81, 4.81], index=D(["2026-12-17", "2026-12-18"])))
    assert br.fmt_change(q) == "• 0.0 bp" and q.flat
    b = {"d1": dict.fromkeys(md.BREADTH, 0.1), "w1": dict.fromkeys(md.BREADTH, 0.1), "tech": "tech in line", "date": D("2026-12-21")}
    text = " ".join(md.breadth_reads(b).values())
    assert "today" not in text and "on Dec 21" in text
    from test_snapshot_render import SNAP
    assert "Market Close" in bs.render(SNAP, "Close") and "Open Briefing" in bs.render(SNAP, "Open")


def test_cpi_yearly_rate_is_unadjusted_and_monthly_is_adjusted():
    idx = pd.date_range("2025-01-01", periods=14, freq="MS")
    raw, sa = pd.Series(100.0, index=idx), pd.Series(200.0, index=idx)
    raw.iloc[-1], sa.iloc[-1] = 103.4, 200.4
    x = br.inflation({"CPIAUCNS": raw, "CPIAUCSL": sa})[0]
    assert round(x["yoy"], 1) == 3.4 and round(x["mom"], 1) == 0.2
    assert np.isnan(br.inflation({"CPIAUCNS": raw})[0]["mom"])          # adjusted index missing: n/a, not a wrong number
