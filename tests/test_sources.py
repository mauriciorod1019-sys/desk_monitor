"""Offline tests: every external-format parser against sample payloads shaped like the documented responses."""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sources as src                          # noqa: E402
from analytics import cot, surprise            # noqa: E402
from analytics import signals as sg            # noqa: E402


def test_to_number():
    assert src.to_number("220K") == 220_000
    assert src.to_number("2.6%") == 2.6
    assert src.to_number("-0.3%") == -0.3
    assert src.to_number("$1.2B") == 1.2e9
    assert src.to_number("1,234.5") == 1234.5
    assert np.isnan(src.to_number("")) and np.isnan(src.to_number("—")) and np.isnan(src.to_number(None))


def test_kalshi_dollars_and_legacy_cents():
    payload = {"markets": [
        {"ticker": "KXFED-26DEC-T3.75", "event_ticker": "KXFED-26DEC", "title": "Fed upper bound after Dec?",
         "yes_sub_title": "Above 3.75%", "yes_bid_dollars": "0.2600", "yes_ask_dollars": "0.2800",
         "last_price_dollars": "0.2700", "volume_fp": "12345.00", "open_interest_fp": "5000.00",
         "close_time": "2026-12-09T19:00:00Z", "status": "active"},
        {"ticker": "OLD", "event_ticker": "E", "title": "legacy", "yes_bid": 40, "yes_ask": 0, "last_price": 41,
         "volume": 10}], "cursor": ""}
    df = src.parse_kalshi_markets(payload, "KXFED")
    assert abs(df.loc[0, "prob"] - 0.27) < 1e-9 and df.loc[0, "outcome"] == "Above 3.75%"
    assert df.loc[0, "volume"] == 12345
    assert abs(df.loc[1, "prob"] - 0.41) < 1e-9          # no ask -> falls back to last price, cents -> dollars
    assert src.parse_kalshi_markets({}, "X").empty


def test_dbnomics_monthly_quarterly_na():
    m = {"series": {"docs": [{"period": ["2026-07", "2026-08", "2026-09"], "value": [2.1, "NA", 2.3]}]}}
    s = src.parse_dbnomics(m)
    assert len(s) == 2 and s.index[-1] == pd.Timestamp("2026-09-01") and s.iloc[-1] == 2.3
    q = {"series": {"docs": [{"period": ["2026-Q1", "2026-Q2"], "value": [1.0, 2.0]}]}}
    assert src.parse_dbnomics(q).index[-1] == pd.Timestamp("2026-04-01")
    assert src.parse_dbnomics({"series": {"docs": []}}) is None


def _raw_cot(report):
    base = {"report_date_as_yyyy_mm_dd": ["2026-11-10T00:00:00.000", "2026-11-17T00:00:00.000",
                                          "2026-11-24T00:00:00.000"] * 1,
            "cftc_contract_market_code": ["099741"] * 3, "open_interest_all": ["800000", "810000", "820000"]}
    if report == "tff":
        base |= {"lev_money_positions_long": ["100", "120", "150"], "lev_money_positions_short": ["200", "190", "150"],
                 "asset_mgr_positions_long": ["500", "510", "520"], "asset_mgr_positions_short": ["100", "100", "90"],
                 "dealer_positions_long_all": ["50", "50", "50"], "dealer_positions_short_all": ["60", "60", "60"],
                 "nonrept_positions_long_all": ["30", "30", "30"], "nonrept_positions_short_all": ["20", "20", "20"]}
    else:   # disaggregated (note the double underscore the CFTC really uses)
        base |= {"m_money_positions_long_all": ["10", "20", "30"], "m_money_positions_short_all": ["30", "20", "10"],
                 "prod_merc_positions_long_all": ["5", "5", "5"], "prod_merc_positions_short_all": ["9", "9", "9"],
                 "swap_positions_long_all": ["4", "4", "4"], "swap__positions_short_all": ["2", "2", "2"],
                 "nonrept_positions_long_all": ["1", "1", "1"], "nonrept_positions_short_all": ["1", "1", "1"]}
    return pd.DataFrame(base)


def test_cot_tff_and_disagg_normalize_and_summarize():
    tff = src.normalize_cot(_raw_cot("tff"), "tff")
    assert {"Leveraged funds_long", "Asset managers_short", "Dealers_long"} <= set(tff.columns)
    s = cot.summarize(tff, {"Euro": "099741"}, "tff").iloc[0]
    assert abs(s["Leveraged funds_long_pct"] - 50.0) < 1e-9 and s["Leveraged funds_chg"] > 0
    dis = src.normalize_cot(_raw_cot("disagg"), "disagg")
    assert "Swap dealers_short" in dis.columns              # double-underscore column found
    h = cot.history(dis, "099741", "disagg")
    assert list(h.columns)[:2] == ["Managed money", "Producers"]


def test_treasury_csv():
    text = ('Date,"1 Mo","1.5 Month","2 Mo","3 Mo","6 Mo","1 Yr","2 Yr","3 Yr","5 Yr","7 Yr","10 Yr","20 Yr","30 Yr"\n'
            "11/26/2026,3.95,3.94,3.93,3.90,3.80,3.66,3.50,3.49,3.61,3.81,4.03,4.57,4.64\n"
            "11/25/2026,3.96,3.95,3.94,3.91,3.81,3.67,3.52,3.51,3.63,3.83,4.05,4.59,4.66\n")
    df = src.parse_treasury_csv(text)
    assert df.index[-1] == pd.Timestamp("2026-11-26") and df.loc["2026-11-26", "10Y"] == 4.03
    assert "1.5 Month" not in df.columns and "2Y" in df.columns


def test_ecb_csv():
    text = ("KEY,FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE\n"
            "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y,B,U2,2026-11-25,2.01\n"
            "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y,B,U2,2026-11-25,2.66\n"
            "YC.B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y,B,U2,2026-11-26,2.64\n")
    df = src.parse_ecb_csv(text)
    assert df.loc["2026-11-26", "10Y"] == 2.64 and df.loc["2026-11-25", "2Y"] == 2.01


def test_valet():
    payload = {"observations": [{"d": "2026-11-25", "BD.CDN.2YR.DQ.YLD": {"v": "2.55"}, "BD.CDN.10YR.DQ.YLD": {"v": "3.24"}},
                                {"d": "2026-11-26", "BD.CDN.2YR.DQ.YLD": {"v": "2.57"}, "BD.CDN.10YR.DQ.YLD": {"v": ""}}]}
    df = src.parse_valet(payload, {"2Y": "BD.CDN.2YR.DQ.YLD", "10Y": "BD.CDN.10YR.DQ.YLD"})
    assert df.loc["2026-11-26", "2Y"] == 2.57 and np.isnan(df.loc["2026-11-26", "10Y"])


def test_mof_csv_gregorian_and_era():
    text = ("Interest Rate (Japanese Government Bonds),,,\n"
            "Date,1Y,2Y,10Y,40Y\n2026/11/25,0.85,1.05,1.84,-\n2026/11/26,0.86,1.06,1.86,3.51\n")
    df = src.parse_mof_csv(text)
    assert df.loc["2026-11-26", "10Y"] == 1.86 and np.isnan(df.loc["2026-11-25", "40Y"])
    era = "基準日,1年,10年\nR8.11.26,0.86,1.86\n"
    assert src.parse_mof_csv(era).index[0] == pd.Timestamp("2026-11-26")


def test_cboe_vx_html():
    html = ("<h3>Futures Prices for November 26, 2026</h3><table><tr><td>VX48/Z6 - 2026-12-02</td><td>16.10</td></tr>"
            "<tr><td>VX/Z6 - 2026-12-16</td><td>16.8500</td></tr><tr><td>VX/F7 - 2027-01-20</td><td>18.2</td></tr>"
            "<tr><td>VXM/Z6 - 2026-12-16</td><td>16.85</td></tr></table>"
            "<h3>Futures Prices for November 25, 2026</h3><table><tr><td>VX/Z6 - 2026-12-16</td><td>17.00</td></tr></table>")
    df = src.parse_cboe_vx(html)
    assert list(df["contract"]) == ["Z6", "F7"]             # monthlies only, weeklies & minis excluded
    assert df.loc[0, "price"] == 16.85                        # newest table wins


def test_cleveland_tables():
    mom = pd.DataFrame({"Month": ["November 2026"], "CPI": ["0.21"], "Core CPI": [0.24], "PCE": [0.19],
                        "Core PCE": [0.22], "Updated": ["11/26"]})
    yoy = mom.assign(CPI=[2.98])
    q = pd.DataFrame({"Quarter": ["2026:Q4"], "CPI": [2.9], "Core CPI": [3.1], "PCE": [2.6], "Core PCE": [2.9]})
    out = src.parse_cleveland_tables([pd.DataFrame({"x": [1]}), mom, yoy, q])
    assert out["mom"]["CPI"].iloc[0] == 0.21 and out["yoy"]["CPI"].iloc[0] == 2.98 and "quarter" in out


def test_gdelt():
    payload = {"articles": [{"url": "https://x.com/a", "title": " Rupee hits record low ", "seendate": "20261127T120000Z",
                             "domain": "x.com", "language": "English", "sourcecountry": "India"},
                            {"url": "u", "title": "", "seendate": "bad"}]}
    out = src.parse_gdelt(payload)
    assert len(out) == 1 and out[0]["country"] == "India" and out[0]["time"].hour == 12


def test_google_news_rss_fallback_parser():
    xml = ("<?xml version='1.0'?><rss version='2.0'><channel><title>x</title>"
           "<item><title>Yen slides as BOJ holds - Reuters</title><link>https://news.google.com/rss/articles/abc</link>"
           "<pubDate>Fri, 27 Nov 2026 14:05:00 GMT</pubDate><source url='https://www.reuters.com'>Reuters</source></item>"
           "<item><title> - X</title></item></channel></rss>")
    out = src.parse_google_news_rss(xml, "Japan")
    assert len(out) == 1 and out[0]["title"] == "Yen slides as BOJ holds" and out[0]["publisher"] == "Reuters"
    assert out[0]["country"] == "Japan" and out[0]["time"].hour == 14


def test_forgiving_rss_parser_google_and_bing():
    google = ("<rss><channel><item><title>Yen slides as BOJ holds - Reuters</title>"
              "<link>https://news.google.com/rss/articles/abc</link><pubDate>Fri, 27 Nov 2026 14:05:00 GMT</pubDate>"
              "<description>&lt;a href=&quot;x&quot;&gt;Yen&lt;/a&gt; & stuff</description>"
              "<source url='https://www.reuters.com'>Reuters</source></item></channel></rss>")
    g = src.parse_rss_items(google, "Japan")
    assert g[0]["title"] == "Yen slides as BOJ holds" and g[0]["publisher"] == "Reuters" and g[0]["time"].day == 27
    bing = ('<rss xmlns:News="https://www.bing.com/news/search?q=x&amp;format=rss"><channel><item>'
            "<title><![CDATA[Japan's economy &amp; the BOJ]]></title>"
            "<link>http://www.bing.com/news/apiclick.aspx?ref=FexRss&amp;aid=&amp;tid=1&amp;url=https%3a%2f%2fwww.nikkei.com%2fa&amp;c=1</link>"
            "<pubDate>Fri, 27 Nov 2026 09:00:00 GMT</pubDate><News:Source>Nikkei Asia</News:Source></item></channel></rss>")
    b = src.parse_rss_items(bing, "Japan")
    assert b[0]["title"] == "Japan's economy & the BOJ" and b[0]["publisher"] == "Nikkei Asia"
    assert b[0]["link"] == "https://www.nikkei.com/a"
    assert src.parse_rss_items("<html>consent page</html>") == []


def test_sec_facts_survive_xbrl_tag_switch():
    """Apple reported 'Revenues' until 2018, then RevenueFromContractWithCustomer...: newest years must come through."""
    def fact(end, val, filed):
        return {"form": "10-K", "start": f"{end - 1}-10-01", "end": f"{end}-09-30", "val": val, "filed": filed}
    payload = {"facts": {"us-gaap": {
        "Revenues": {"units": {"USD": [fact(2016, 215e9, "2016-10-26"), fact(2017, 229e9, "2017-11-03")]}},
        "RevenueFromContractWithCustomerExcludingAssessedTax": {"units": {"USD": [
            fact(2018, 266e9, "2018-11-05"), fact(2025, 416e9, "2025-10-31"), fact(2026, 430e9, "2026-10-30")]}}}}}
    df = src.parse_sec_facts(payload, years=10)
    assert df.loc[2026, "Revenue"] == 430e9 and df.loc[2017, "Revenue"] == 229e9 and df.index[-1] == 2026


def test_sec_facts_dedupes_comparatives():
    rev = [  # FY2025 10-K re-reports FY2024 and FY2023 as comparatives, plus a quarterly figure to ignore
        {"start": "2023-01-01", "end": "2023-12-31", "val": 90, "fy": 2023, "fp": "FY", "form": "10-K", "filed": "2024-02-01"},
        {"start": "2024-01-01", "end": "2024-12-31", "val": 100, "fy": 2024, "fp": "FY", "form": "10-K", "filed": "2025-02-01"},
        {"start": "2024-01-01", "end": "2024-12-31", "val": 101, "fy": 2025, "fp": "FY", "form": "10-K", "filed": "2026-02-01"},
        {"start": "2025-01-01", "end": "2025-12-31", "val": 120, "fy": 2025, "fp": "FY", "form": "10-K", "filed": "2026-02-01"},
        {"start": "2025-10-01", "end": "2025-12-31", "val": 33, "fy": 2025, "fp": "FY", "form": "10-K", "filed": "2026-02-01"},
        {"start": "2025-01-01", "end": "2025-03-31", "val": 25, "fy": 2025, "fp": "Q1", "form": "10-Q", "filed": "2025-05-01"}]
    payload = {"facts": {"us-gaap": {"Revenues": {"units": {"USD": rev}},
                                     "CashAndCashEquivalentsAtCarryingValue": {"units": {"USD": [
                                         {"end": "2025-12-31", "val": 7, "form": "10-K", "filed": "2026-02-01"}]}}}}}
    df = src.parse_sec_facts(payload)
    assert list(df.index) == [2023, 2024, 2025]
    assert df.loc[2024, "Revenue"] == 101 and df.loc[2025, "Revenue"] == 120 and df.loc[2025, "Cash"] == 7


def test_surprise_scores_and_inverse():
    cal = pd.DataFrame({"Event": ["Nonfarm Payrolls", "Unemployment Rate", "Initial Jobless Claims", "CPI y/y", "Fed speaks"],
                        "Region": ["US", "US", "US", "EU", "US"],
                        "Event Time": pd.date_range("2026-11-20", periods=5),
                        "Actual": ["250K", "4.4%", "210K", "2.2%", ""],
                        "Expected": ["200K", "4.3%", "225K", "2.4%", ""], "Last": ["180K", "4.3%", "220K", "2.3%", ""]})
    sc = surprise.score_calendar(cal)
    v = dict(zip(sc["event"], sc["verdict"]))
    assert v["Nonfarm Payrolls"] == "Beat"
    assert v["Unemployment Rate"] == "Miss"                # higher unemployment = bad news
    assert v["Initial Jobless Claims"] == "Beat"           # fewer claims than expected = good news
    assert v["CPI y/y"] == "Cooler" and v["Fed speaks"] == ""   # inflation gets Hotter/Cooler labels
    idx = surprise.region_index(sc)
    assert set(idx["region"]) == {"US", "EU"} and surprise.by_currency(idx)["EUR"] < 0


def test_macro_surprise_factor_in_engine():
    v = sg.f_macro_surprise({"EUR": 0.5, "USD": -0.3}, "EUR", "USD")
    assert abs(v[0] - 0.8) < 1e-9 and "EUR" in v[1]
    assert sg.f_macro_surprise({}, "EUR", "USD") is None


def test_prediction_ladder_median_and_decision():
    from analytics import predictions as pr
    import demo_data
    df = demo_data.kalshi()
    cpi = pr.events(df, "KXCPIYOY")[0]
    m = pr.implied_median(cpi)                        # 0.81 @2.8, 0.48 @3.0 -> crosses 50% just below 3.0
    assert 2.9 < m < 3.0
    dec = pr.fed_decision(pr.events(df, "KXFEDDECISION")[0])
    assert abs(sum(dec.values()) - 1) < 1e-9 and dec["cut"] > 0.7
    assert pr.threshold("Above 3.75%") == 3.75 and pr.threshold("Hold") is None


def test_inspector_kb_consistent():
    import inspector
    from inspector_kb import E
    titles = [e["title"] for e in E]
    assert len(titles) == len(set(titles)), "duplicate titles"
    for e in E:
        assert e["keys"] and e["what"] and e["why"], e["title"]
        assert set(e["pages"]) <= set(inspector.PAGE_NAMES), (e["title"], e["pages"].keys())
        missing = [r for r in e["related"] if r not in titles]
        assert not missing, (e["title"], missing)
    import re as _re
    import shutil
    import subprocess
    from inspector_numbers import N, QUOTES
    for sp in N:                                   # every number spec compiles, has bands and a known entry
        _re.compile(sp["label"])
        assert sp["bands"] and (sp["entry"] is None or sp["entry"] in titles), sp["label"]
    js = inspector.JS
    if shutil.which("node"):                       # real JavaScript syntax check when node is installed
        stub = _re.sub(r"__\w+__", "[]", js)
        r = subprocess.run(["node", "-e", "new Function(require('fs').readFileSync(0, 'utf8'))"], input=stub,
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[:300]


def test_fixed_income_analytics():
    from analytics import fixedincome as fi
    idx = pd.bdate_range("2024-01-01", periods=800)
    y2, y5, y10, y30 = (pd.Series(v, index=idx) for v in (np.full(800, 4.0), np.full(800, 3.9), np.full(800, 4.2),
                                                          np.full(800, 4.6)))
    cs = fi.curve_structure(y2, y5, y10, y30).iloc[-1]
    assert round(cs["2s10s"]) == 20 and round(cs["5s30s"]) == 70 and round(cs["2s5s10s"]) == -40   # 2*3.9-4.0-4.2
    assert fi.curve_label(+5, -10, -2) == "bull steepener" and fi.curve_label(-5, +8, +2) == "bear flattener"
    # decomposition is an exact identity: nominal = real + breakeven
    rng = np.random.default_rng(1)
    nom = pd.Series(4 + rng.normal(0, .05, 800).cumsum(), index=idx)
    real = pd.Series(1.8 + rng.normal(0, .05, 800).cumsum(), index=idx)
    d = fi.real_decomposition(nom, real)
    assert np.allclose(d["real_bp"] + d["breakeven_bp"], d["nominal_bp"]) and list(d["window"])[0] == "1 day"
    # context: last value = max of an upward ramp -> 100th-ish percentile, positive z; partial-history flag
    c = fi.context(pd.Series(np.arange(800, dtype=float), index=idx))
    assert c["pct1y"] > 99 and c["z1y"] > 1.5 and c["full3y"] is True
    assert fi.context(pd.Series(np.arange(300, dtype=float), index=idx[:300]))["full3y"] is False
    # funding: quarter-end windows detected; a spike above IORB outside quarter-end = stress
    qe = fi.is_quarter_end_window(pd.DatetimeIndex(["2026-09-29", "2026-09-30", "2026-10-01", "2026-10-15"]))
    assert list(qe) == [True, True, True, False]
    sofr = pd.Series(3.88, index=idx[-100:]); effr = pd.Series(3.88, index=idx[-100:]); iorb = pd.Series(3.90, index=idx[-100:])
    assert fi.funding_flag(fi.funding_spreads(sofr, effr, iorb))[0] == "normal"
    sofr.iloc[-1] = 3.97
    assert fi.funding_flag(fi.funding_spreads(sofr, effr, iorb))[0] == "stress"
    assert fi.credit_regime(2.0) == "Stressed" and fi.credit_regime(-2.0) == "Very tight"
    # demo world is coherent: real = nominal - breakeven, spreads positive, HY wider than IG
    import demo_data as dd
    assert (dd.fred_series("BAMLH0A0HYM2") > dd.fred_series("BAMLC0A0CM")).all()
    assert abs((dd.fred_series("DGS10") - dd.fred_series("DFII10") - dd.fred_series("T10YIE")).abs().mean()) < 0.02


def test_scoring_regime_ideas():
    from analytics import ideas, regime as rg, scoring
    # Brier: always 50% -> 0.25; perfect -> 0
    assert scoring.brier(pd.Series([.5] * 4), pd.Series([1, 0, 1, 0]))["brier"] == 0.25
    assert scoring.brier(pd.Series([1., 0.]), pd.Series([1, 0]))["brier"] == 0
    e = scoring.expectancy(pd.Series([2, -1, -1, 2, -1]))
    assert abs(e["expectancy"] - 0.2) < 1e-12 and abs(e["breakeven_win_pct"] - 100 / 3) < 1e-9
    # N_eff: two bursts of 10 simultaneous calls whose outcomes move together (one dollar view, twice) = ~2 calls
    op = pd.Timestamp("2026-01-01")
    later = op + pd.Timedelta(days=150)
    same = pd.DataFrame({"opened": [op] * 10 + [later] * 10,
                         "closed": [op + pd.Timedelta(days=10)] * 10 + [later + pd.Timedelta(days=10)] * 10,
                         "hit": [1.0] * 10 + [0.0] * 10})
    ne = scoring.effective_n(same)
    assert ne["rho"] > 0.99 and ne["n_eff"] < 2.5
    stag = pd.DataFrame({"opened": [op + pd.Timedelta(days=30 * i) for i in range(20)],
                         "closed": [op + pd.Timedelta(days=30 * i + 10) for i in range(20)],
                         "hit": [1.0, 0.0, 0.0, 1.0] * 5})
    assert scoring.effective_n(stag)["n_eff"] >= 19
    t = scoring.skill_test(pd.DataFrame({"opened": stag["opened"], "closed": stag["closed"], "hit": [1.0, 1.0, 1.0, 1.0, 0.0] * 4}))
    assert t["p_adj"] < 0.05 and t["p_adj"] >= t["p_naive"] - 0.02     # continuous tail ~ discrete one at N_eff = N
    # regime: a crash week (stocks -8%, VIX +15, credit +120bp) after a calm year is Risk-Off
    idx = pd.bdate_range("2025-01-01", periods=300)
    rng = np.random.default_rng(0)
    eq = pd.Series(100 * np.exp(np.cumsum(rng.normal(0.0004, 0.008, 300))), index=idx)
    vix = pd.Series(15 + rng.normal(0, 0.6, 300), index=idx)
    y2 = pd.Series(4 + rng.normal(0, 0.02, 300).cumsum(), index=idx)
    y10 = pd.Series(4.3 + rng.normal(0, 0.02, 300).cumsum(), index=idx)
    hy = pd.Series(3 + rng.normal(0, 0.01, 300).cumsum(), index=idx)
    eq.iloc[-5:] *= np.linspace(0.98, 0.92, 5); vix.iloc[-5:] += np.linspace(3, 15, 5); hy.iloc[-5:] += np.linspace(.3, 1.2, 5)
    s = rg.summary(rg.classify(rg.features(eq, vix, y2, y10, hy)))
    assert s["state"] == rg.STATES[2] and s["turb_pct"] > 95 and s["method"] == "mahalanobis"
    # collinear inputs -> ill-conditioned covariance -> z-score fallback, still classifies
    X = rg.features(eq, vix, y2, y10, hy)
    X["credit"] = X["equity"] * 2.0
    assert set(rg.classify(X)["method"]) == {"z-score fallback"}
    # trade idea: catalysts inside the horizon, R/R from the levels, FX expression
    from analytics.signals import Signal
    sig = Signal("EURUSD", "EURUSD=X", "LONG", 72, .4, 1.10, 1.09, 1.12, .0067, pd.Timestamp("2026-12-01"),
                 {"trend": .8, "positioning": -.5}, ["x"])
    i = ideas.build(sig, today=pd.Timestamp("2026-12-01"))
    assert abs(i["rr"] - 2.0) < 1e-9 and "Spot EUR/USD" in i["expression"] and "Dec" in i["catalyst"]
    assert "Against the crowd" in i["variant"] and "close below 1.0900" in i["invalidation"]
    assert ideas.catalysts("EURUSD", pd.Timestamp("2026-12-01"))[0][1] == "Jobs report (Nov)"
    for a, tk in (("COPPER", "HG=F"), ("NASDAQ", "NQ=F")):         # six letters but not currency pairs
        assert "Spot" not in ideas.expression(Signal(a, tk, "LONG", 70, .3, 10, 9, 12, .5, pd.Timestamp("2026-12-01")))
    # surprise index weights CPI above a minor release
    sc = pd.DataFrame({"event": ["CPI y/y", "Some survey"], "region": ["US", "US"], "surprise": [1.0, -1.0]})
    assert surprise.region_index(sc)["score"].iloc[0] > 0


def test_trade_pitch_and_chain_drills():
    import curriculum as cur
    from analytics import coach
    ok = {"catalyst": "Dec 10 CPI: nowcast below consensus", "expression": "Futures", "stop": 95.0, "risk": "real yields up"}
    assert coach.validate_pitch("Up", 100, ok) == []
    assert any("BELOW" in e for e in coach.validate_pitch("Up", 100, {**ok, "stop": 105.0}))
    assert any("ABOVE" in e for e in coach.validate_pitch("Down", 100, ok))
    assert len(coach.validate_pitch("Up", 100, {"stop": np.nan})) == 4
    # a close through the invalidation level ends the call as a miss on that day, before the horizon
    idx = pd.bdate_range("2026-11-02", periods=12)
    path = pd.Series([100, 99, 96, 94, 97, 101, 103, 104, 105, 106, 107, 108], index=idx, dtype=float)
    c = coach.new_call("S&P 500", "ES=F", "Up", "1 week", 3, "x", path.iloc[:1], now=pd.Timestamp("2026-11-02 09:00"),
                       pitch=ok)
    g = coach.grade_call(c, path)
    assert g["status"] == "closed" and g["invalidated"] and not g["hit"] and g["exit_date"] == "2026-11-05"
    g2 = coach.grade_call({**c, "stop": 90.0}, path)                  # never breached -> graded at the horizon
    assert g2["status"] == "closed" and not g2["invalidated"] and g2["hit"]
    assert coach.call_stats([g, g2])["invalidated"] == 1
    # chain drills: every answer is one of the offered options, 6-8 scenarios, all in the question bank
    assert 6 <= len(cur.CHAIN_DRILLS) <= 8
    for d in cur.CHAIN_DRILLS:
        for a, (ans, why) in d["moves"].items():
            assert ans in cur.chain_options(a) and len(why) > 20, (d["id"], a)
    ids = {q[0] for q in cur.QUESTIONS if q[1] == "Cross-asset"}
    assert ids == {d["id"] for d in cur.CHAIN_DRILLS}


def test_progress_sqlite_migration_and_concurrency(tmp_path=None):
    import json
    import sqlite3
    import tempfile
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path
    import progress
    old_dir = progress.DATA_DIR
    progress.DATA_DIR = Path(tmp_path or tempfile.mkdtemp())
    try:
        # 1) an existing progress.json is imported once, then renamed as a backup
        legacy = progress.legacy_path(False)
        legacy.write_text(json.dumps({"calls": [{"id": "a"}], "plan": {"w1": "2026-12-01"}, "notes": {"x": "y"}}))
        d = progress.load(False)
        assert d["calls"] == [{"id": "a"}] and d["plan"] == {"w1": "2026-12-01"} and d["chain"] == []
        assert not legacy.exists() and legacy.with_name("progress.json.migrated").exists()
        assert "imported 3 sections" in progress.migration_note(False)
        con = sqlite3.connect(progress.path(False))
        assert con.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        con.close()
        # 2) save() only writes changed sections: a stale copy can't clobber another tab's append
        stale = progress.load(False)
        progress.append(False, "calls", {"id": "b"})                    # another tab
        stale["notes"]["x"] = "z"                                       # this tab edits a different section
        progress.save(False, stale)
        now = progress.load(False)
        assert [c["id"] for c in now["calls"]] == ["a", "b"] and now["notes"]["x"] == "z"
        # 3) concurrent appends from many threads never lose a row
        with ThreadPoolExecutor(8) as ex:
            list(ex.map(lambda i: progress.append(False, "drills", {"i": i}), range(40)))
        assert sorted(x["i"] for x in progress.load(False)["drills"]) == list(range(40))
        # 4) JSON export / import round-trip
        dump = progress.export_json(False)
        progress.reset(False)
        assert progress.load(False)["calls"] == []
        assert progress.import_json(False, dump) >= 10 and len(progress.load(False)["drills"]) == 40
    finally:
        progress.DATA_DIR = old_dir


def test_schema_guards_and_last_known_good_cache():
    import tempfile
    from pathlib import Path
    import lkg
    old = lkg.CACHE_DIR
    lkg.CACHE_DIR = Path(tempfile.mkdtemp())
    try:
        good = pd.DataFrame({"contract": ["VX/F7", "VX/G7"], "expiry": pd.to_datetime(["2027-01-20", "2027-02-17"]),
                             "price": [17.2, 18.1]})
        # validators reject the usual failure shapes
        for bad in (good.iloc[:1], good.assign(price=[17.2, 1700.0]), good.drop(columns="expiry"),
                    good.assign(price=["n/a", "18"])):
            try:
                src.validate_vx(bad)
                raise AssertionError("bad VX frame passed validation")
            except lkg.SchemaError:
                pass
        src.validate_vx(good)
        # fresh good data is saved and passed through untouched
        d, w = lkg.guard("vx", good, [], src.validate_vx)
        assert d is good and w == []
        # a broken fetch falls back to the last good copy with a dated warning
        d, w = lkg.guard("vx", None, ["Cboe: ReadTimeout"], src.validate_vx)
        assert d.equals(good) and w[0] == "Cboe: ReadTimeout" and lkg.is_stale(w)
        assert lkg.is_stale(w).startswith("Using cached data from 20")
        # a layout change (parses, but wrong shape) is caught by the schema check and also falls back
        d, w = lkg.guard("vx", good.iloc[:1], [], src.validate_vx)
        assert d.equals(good) and any("schema check failed" in x for x in w)
        # check_sources mode: never serve the cache
        import os
        os.environ["MT_NO_LKG"] = "1"
        try:
            assert lkg.guard("vx", None, ["down"], src.validate_vx)[0] is None
        finally:
            os.environ.pop("MT_NO_LKG")
        # no cache yet -> None plus the reason
        d, w = lkg.guard("never_seen", None, ["down"], src.validate_vx)
        assert d is None and w == ["down"]
        # Cleveland / curves / series validators
        src.validate_cleveland({"mom": pd.DataFrame({"Month": ["Nov"], "CPI": [0.3], "Core CPI": [0.25]})})
        src.validate_curves({"US Treasury": pd.DataFrame({"2Y": [3.9], "10Y": [4.2]})})
        src.validate_series(pd.Series([1.0], index=pd.to_datetime(["2026-11-27"])))
        for fn, bad in ((src.validate_cleveland, {"mom": pd.DataFrame({"CPI": ["x"], "Core CPI": ["y"]})}),
                        (src.validate_curves, {"US Treasury": pd.DataFrame({"2Y": [390.0]})}),
                        (src.validate_series, pd.Series([], dtype=float))):
            try:
                fn(bad)
                raise AssertionError(f"{fn.__name__} accepted bad data")
            except lkg.SchemaError:
                pass
    finally:
        lkg.CACHE_DIR = old


def test_v7_quote_provider_parsers_and_chain():
    import data_loader as dl
    # Alpaca snapshots (both the bare-dict and {"snapshots": ...} shapes)
    snap = {"SPY": {"latestTrade": {"t": "2026-11-27T18:59:58.1Z", "p": 601.25},
                    "minuteBar": {"t": "2026-11-27T18:59:00Z", "c": 601.2},
                    "prevDailyBar": {"c": 598.0}},
            "BRK.B": {"latestTrade": {}, "minuteBar": {"t": "2026-11-27T18:58:00Z", "c": 470.1}, "prevDailyBar": {"c": 468}}}
    a = src.parse_alpaca_snapshots(snap)
    assert a["SPY"][0] == 601.25 and a["SPY"][2] == 598.0 and a["SPY"][1].hour == 13       # UTC 18:59 -> 13:59 ET
    assert a["BRK-B"][0] == 470.1 and src.parse_alpaca_snapshots({"snapshots": snap})["SPY"][0] == 601.25
    bars = src.parse_alpaca_bars({"bars": {"SPY": [{"t": "2026-11-27T14:30:00Z", "o": 1, "h": 2, "l": 0.5, "c": 1.5,
                                                    "v": 100}]}, "next_page_token": None})
    assert list(bars["SPY"].columns) == ["Open", "High", "Low", "Close", "Volume"] and bars["SPY"].index[0].hour == 9
    # Finnhub: zeros mean unknown symbol
    f = src.parse_finnhub_quote({"c": 88.4, "d": 0.2, "dp": 0.2, "h": 89, "l": 88, "o": 88.2, "pc": 88.2, "t": 1795800000})
    assert f[0] == 88.4 and f[2] == 88.2 and src.parse_finnhub_quote({"c": 0, "t": 0}) is None
    # Frankfurter + FX conversion for Yahoo pair formats
    rates, d = src.parse_frankfurter({"amount": 1.0, "base": "USD", "date": "2026-11-27",
                                      "rates": {"EUR": 0.8, "JPY": 150.0, "GBP": 0.75}})
    assert abs(src.fx_from_rates("EURUSD=X", rates) - 1.25) < 1e-12 and src.fx_from_rates("JPY=X", rates) == 150.0
    assert abs(src.fx_from_rates("EURJPY=X", rates) - 187.5) < 1e-9 and src.fx_from_rates("XAUUSD=X", rates) is None
    assert src.is_us_equity("SPY") and src.is_us_equity("BRK-B") and not src.is_us_equity("ES=F")
    assert not src.is_us_equity("^GSPC") and not src.is_us_equity("EURUSD=X")
    # Chain routing with stubbed providers: Alpaca first, Finnhub for the rest, yfinance for non-equities,
    # Frankfurter only for FX nothing else priced
    now = pd.Timestamp("2026-11-27 13:59")
    orig = (dl.provider_status, dl.fetch_alpaca_snapshots, dl.fetch_finnhub_quotes, dl.fetch_frankfurter)
    try:
        dl.provider_status = lambda: {"Alpaca": True, "Finnhub": True, "EIA": False}
        dl.fetch_alpaca_snapshots = lambda syms: ({"SPY": (601.0, now, 598.0)}, [])
        dl.fetch_finnhub_quotes = lambda syms: ({s: (10.0, now, 9.9) for s in syms}, [])
        dl.fetch_frankfurter = lambda demo=False: dl.LoadResult(({"USD": 1.0, "EUR": 0.8}, pd.Timestamp("2026-11-27")))
        q, srcs, w = dl.quote_chain(("SPY", "TLT", "ES=F", "EURUSD=X"),
                                    lambda rest: {"ES=F": (6000.0, now, None)} if "ES=F" in rest else {})
        assert srcs["SPY"].startswith("Alpaca") and srcs["TLT"] == "Finnhub (real-time)"
        assert srcs["ES=F"] == "yfinance (delayed)" and srcs["EURUSD=X"].startswith("Frankfurter")
        assert abs(q["EURUSD=X"][0] - 1.25) < 1e-12
        label, level = dl.feed_badge(srcs)
        assert level == "live" and "Alpaca/Finnhub" in label and "2 real-time, 2 delayed" in label
        assert dl.feed_badge({"ES=F": "yfinance (delayed)"}) == ("Delayed feed (yfinance)", "delayed")
        dl.provider_status = lambda: {"Alpaca": False, "Finnhub": False, "EIA": False}
        q, srcs, _ = dl.quote_chain(("SPY",), lambda rest: {"SPY": (600.0, now, None)})
        assert srcs == {"SPY": "yfinance (delayed)"}                    # no keys -> straight to yfinance
    finally:
        dl.provider_status, dl.fetch_alpaca_snapshots, dl.fetch_finnhub_quotes, dl.fetch_frankfurter = orig


def test_v7_plumbing_parsers_analytics_and_demo():
    from analytics import liquidity as lq
    import demo_data as dd
    # NY Fed reference rates (refRates list) -> history pivot -> spreads
    pl = {"refRates": [{"effectiveDate": "2026-11-26", "type": "SOFR", "percentRate": 3.91, "volumeInBillions": 2750,
                        "percentPercentile1": 3.85, "percentPercentile99": 4.0},
                       {"effectiveDate": "2026-11-26", "type": "EFFR", "percentRate": 3.88, "volumeInBillions": 95},
                       {"effectiveDate": "2026-11-26", "type": "TGCR", "percentRate": 3.89},
                       {"effectiveDate": "2026-11-26", "type": "BGCR", "percentRate": 3.90},
                       {"effectiveDate": "2026-11-26", "rateName": "Overnight Bank Funding Rate", "percentRate": 3.87}]}
    r = src.parse_nyfed_rates(pl)
    assert set(r["type"]) == {"SOFR", "EFFR", "TGCR", "BGCR", "OBFR"} and r.loc[r.type == "SOFR", "volume_bn"].iloc[0] == 2750
    h = src.nyfed_history_frame([r, None])
    sp = lq.repo_spreads(h, pd.Series([3.90], index=pd.to_datetime(["2026-11-20"])))
    assert round(sp["SOFR-EFFR"].iloc[0]) == 3 and round(sp["TGCR-BGCR"].iloc[0]) == -1 and round(sp["SOFR-IORB"].iloc[0]) == 1
    assert src.nyfed_history_frame([None]).empty
    # SOMA summary: strings in dollars -> $bn, oldest first
    soma = {"soma": {"summary": [{"asOfDate": "2026-11-18", "mbs": "2000000000000", "cmbs": "8000000000",
                                  "tips": "280000000000", "frn": "18000000000", "notesbonds": "3900000000000",
                                  "bills": "300000000000", "agencies": "2000000000", "total": "6508000000000"},
                                 {"asOfDate": "2026-11-11", "mbs": "2005000000000", "cmbs": "8000000000",
                                  "tips": "280000000000", "frn": "18000000000", "notesbonds": "3900000000000",
                                  "bills": "290000000000", "agencies": "2000000000", "total": "6503000000000"}]}}
    so = src.parse_soma_summary(soma)
    assert so.index[0] < so.index[1] and so["total"].iloc[-1] == 6508 and so["treasuries"].iloc[-1] == 4498
    # TGA: post-2022 layout (closing balance row, value in open_today_bal) and legacy close_today_bal
    tga = src.parse_tga({"data": [
        {"record_date": "2026-11-26", "account_type": "Treasury General Account (TGA) Opening Balance",
         "open_today_bal": "880000", "close_today_bal": "null"},
        {"record_date": "2026-11-26", "account_type": "Treasury General Account (TGA) Closing Balance",
         "open_today_bal": "861929", "close_today_bal": "null"},
        {"record_date": "2021-09-01", "account_type": "Federal Reserve Account", "close_today_bal": "350000"}]})
    assert tga.loc["2026-11-26"] == 861.929 and tga.loc["2021-09-01"] == 350.0 and len(tga) == 2
    # Auctions: either high-yield field name; future (un-auctioned) rows dropped; reopenings mapped by original term
    au = src.parse_auctions({"data": [
        {"record_date": "2026-11-24", "auction_date": "2026-11-24", "issue_date": "2026-11-30", "security_type": "Note",
         "security_term": "2-Year", "high_yield": "3.851", "bid_to_cover_ratio": "2.61", "offering_amt": "69000000000",
         "indirect_bidder_accepted": "45000000000", "comp_accepted": "69000000000", "cusip": "X1"},
        {"record_date": "2026-11-16", "auction_date": "2026-11-12", "security_type": "Bond", "security_term": "29-Year 9-Month",
         "original_security_term": "30-Year", "accepted_comp_bid_rate_amt": "4.781", "bid_to_cover_ratio": "2.38"},
        {"record_date": "2026-12-01", "security_type": "Note", "security_term": "10-Year",
         "high_yield": "null", "bid_to_cover_ratio": "null"}]}, ["2-Year", "5-Year", "10-Year", "30-Year"])
    assert list(au["term"]) == ["2-Year", "30-Year"] and au.loc[0, "high_yield"] == 3.851
    assert abs(au.loc[0, "indirect_pct"] - 45 / 69 * 100) < 1e-9 and au.loc[1, "high_yield"] == 4.781
    td = src.parse_treasurydirect([
        {"cusip": "91282CPA3", "securityType": "Note", "securityTerm": "2-Year", "originalSecurityTerm": "2-Year",
         "auctionDate": None, "announcementDate": "2026-11-19T00:00:00",
         "competitiveAuctionCloseDate": "2026-11-24T00:00:00", "issueDate": "2026-11-30T00:00:00", "highYield": "4.790",
         "bidToCoverRatio": "2.580000", "offeringAmount": "69000000000", "indirectBiddersCompetitiveParAwarded": "41400000000",
         "subtotalCompetitiveParAwardedInsideOfOfferingAmount": "69000000000", "grandTotalParAwarded": "80000000000"},
        {"securityType": "Note", "securityTerm": "9-Year 10-Month", "originalSecurityTerm": "10-Year",
         "competitiveAuctionCloseDate": "2026-12-09T00:00:00", "highYield": "", "bidToCoverRatio": ""}],    # announced, not yet held
        ["2-Year", "10-Year"])
    assert len(td) == 1 and td.loc[0, "high_yield"] == 4.79 and td.loc[0, "auction_date"] == pd.Timestamp("2026-11-24")
    assert abs(td.loc[0, "indirect_pct"] - 60.0) < 1e-9 and td.loc[0, "offering_bn"] == 69
    nd = src.parse_auctions({"data": [{"security_term": "2-Year", "auction_date": "null", "record_date": "null",
                                       "high_yield": "4.1", "bid_to_cover_ratio": "2.5"},
                                      {"security_term": "2-Year", "auction_date": "2026-11-24", "record_date": "2026-11-30",
                                       "high_yield": "4.2", "bid_to_cover_ratio": "2.6"}]}, ["2-Year"])
    assert len(nd) == 1 and nd.loc[0, "auction_date"] == pd.Timestamp("2026-11-24")
    assert len(lq.auction_scorecard(pd.concat([nd, nd.assign(auction_date=pd.NaT)]))) == 1
    sc = lq.auction_scorecard(dd.auctions())
    assert list(sc["term"]) == ["2-Year", "5-Year", "10-Year", "30-Year"] and set(sc["verdict"]) <= {"Strong", "Weak", "In line"}
    # BIS SDMX CSV (labelled columns like "REF_AREA:Reference area")
    csv = ("FREQ:Frequency,EER_TYPE:Type,EER_BASKET:Basket,REF_AREA:Reference area,TIME_PERIOD:Time period or range,"
           "OBS_VALUE:Observation Value\n"
           "M: Monthly,R: Real,B: Broad,US: United States,2026-09,112.1\n"
           "M: Monthly,R: Real,B: Broad,US: United States,2026-10,112.8\n"
           "M: Monthly,R: Real,B: Broad,XM: Euro area,2026-10,96.2\n")
    b = src.parse_bis_csv(csv, {"USD": "US", "EUR": "XM"})
    assert b.loc["2026-10-01", "USD"] == 112.8 and b.loc["2026-10-01", "EUR"] == 96.2 and len(b) == 2
    v = lq.reer_valuation(dd.bis_reer())
    assert v.iloc[0]["z"] >= v.iloc[-1]["z"] and set(v["verdict"]) <= {"Expensive", "Cheap", "Fair"}
    assert v.set_index("ccy").loc["USD", "vs_avg_pct"] > v.set_index("ccy").loc["JPY", "vs_avg_pct"]
    # EIA v2
    e = src.parse_eia({"response": {"data": [{"period": "2026-11-21", "series": "WCESTUS1", "value": "430100"},
                                             {"period": "2026-11-14", "series": "WCESTUS1", "value": "431900"},
                                             {"period": "2026-11-21", "series": "WCSSTUS1", "value": "414000"}]}})
    assert e["WCESTUS1"].iloc[-1] == 430100 and e["WCESTUS1"].index.is_monotonic_increasing
    assert lq.crude_stocks(e["WCESTUS1"])["chg_1w"] == -1800 and lq.crude_stocks(e["WCSSTUS1"]) == {}
    c = lq.crude_stocks(dd.eia_stocks()["WCESTUS1"])
    assert np.isfinite(c["chg_1w"]) and np.isfinite(c["vs_5y_pct"])
    # liquidity analytics on the demo world
    nl = lq.net_liquidity(dd.fred_series("WALCL"), dd.tga(), dd.fred_series("RRPONTSYD"))
    last = nl.iloc[-1]
    assert abs(last["net"] - (last["fed_assets"] - last["tga"] - last["rrp"])) < 1e-6 and 5000 < last["fed_assets"] < 8000
    ro = lq.soma_runoff(dd.soma_summary())
    assert ro["regime"] in ("Runoff (QT)", "Growing (purchases)", "Roughly flat") and ro["bills_13w"] > 0
    assert lq.tga_flow(dd.tga())["verdict"] in ("draining liquidity", "injecting liquidity", "roughly neutral")
    # every demo feed passes its own production schema check (demo stays a faithful stand-in)
    src.validate_nyfed(dd.nyfed_rates()); src.validate_soma(dd.soma_summary()); src.validate_tga(dd.tga())
    src.validate_auctions(dd.auctions()); src.validate_reer(dd.bis_reer()); src.validate_eia(dd.eia_stocks())
    assert dd.fred_series("BAMLH0A3HYC").iloc[-1] > dd.fred_series("BAMLH0A0HYM2").iloc[-1]   # CCC wider than HY
    assert dd.nyfed_rates()["history"].equals(dd.nyfed_rates()["history"])                    # deterministic


def test_audio_tour_script_and_player():
    import json
    import shutil
    import subprocess
    import navmap
    import tour
    import tour_player
    slugs = {u for g in navmap.GROUPS.values() for *_, u in g}
    assert len(tour.EPISODES) >= 13 and tour.n_steps() >= 90
    covered = {s["page"] for ep in tour.EPISODES for s in ep["steps"]}
    assert covered == slugs, f"tour misses pages: {slugs - covered}"          # every page in the terminal is toured
    for ep in tour.EPISODES:
        for st_ in ep["steps"]:
            assert st_["page"] in slugs and st_["where"] in ("main", "sidebar") and 20 <= len(st_["say"]) <= 420, st_
    md = tour.transcript_md()
    assert md.count("## ") == len(tour.EPISODES) and "Bonds & Credit" in md
    code = tour_player.JS.replace("__EPS__", json.dumps(tour.EPISODES)).replace("__ON__", "true")
    if shutil.which("node"):
        r = subprocess.run(["node", "-e", "new Function(require('fs').readFileSync(0, 'utf8'))"], input=code,
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[:300]


def test_coach_calls_predictions_math_and_plan():
    import random
    import curriculum as cur
    import progress
    from analytics import coach
    idx = pd.bdate_range("2026-11-02", periods=20)
    up = pd.Series(np.linspace(100, 110, 20), index=idx)
    c = coach.new_call("S&P 500", "^GSPC", "Down", "1 week", 2, "x", up.iloc[:10], now=pd.Timestamp("2026-11-13 09:00"))
    assert c["due"] == "2026-11-20" and coach.grade_call(c, up.iloc[:12])["status"] == "open"   # not due yet
    g = coach.grade_call(c, up)
    assert g["status"] == "closed" and g["hit"] is False and g["change_pct"] > 0
    st_ = coach.call_stats([g, {**g, "hit": True, "asset": "Gold"}])
    assert st_["hit_rate"] == 50 and 0 < st_["p_value"] <= 1
    scored = surprise.score_calendar(pd.DataFrame({"Event": ["CPI y/y"], "Region": ["US"],
                                                   "Event Time": [pd.Timestamp("2026-12-10 08:30")],
                                                   "Actual": ["3.1%"], "Expected": ["2.9%"], "Last": ["3.0%"]}))
    p = coach.new_prediction({"event": "CPI y/y", "region": "US", "time": pd.Timestamp("2026-12-10 08:30"),
                              "expected": 2.9, "last": 3.0}, "Above")
    gp = coach.grade_prediction(p, scored)
    assert gp["status"] == "closed" and gp["outcome"] == "Above" and gp["hit"]
    rng = random.Random(7)
    for _ in range(200):
        m = coach.math_problem(rng)
        assert coach.check_math(m, m["a"]) and not coach.check_math(m, m["a"] + 1)
    ok, tol = coach.quiz_answer(4.20, 4.27, 0.10, "%")
    assert ok and not coach.quiz_answer(6000, 6200, 0.015, "rel")[0]
    ids = [t["id"] for w in cur.PLAN for t in w["tasks"]]
    assert len(ids) == len(set(ids)) and len(cur.PLAN) == cur.WEEKS
    assert cur.PLAN[-1]["end"] < cur.DEPARTURE
    links = {t["link"] for w in cur.PLAN for t in w["tasks"]} - {""}
    pages = {"today", "rates", "bonds", "fx", "cot", "roc", "desk", "nowcasts", "opportunities", "briefing",
             "interview", "performance", "learn", "predictions"}
    assert links <= set(cur.RESOURCES) | pages, links - set(cur.RESOURCES) - pages
    d = {"daily": {"2026-11-25": ["a"], "2026-11-26": ["a"], "2026-11-27": ["b"]}}
    assert progress.streak(d, "2026-11-27") == 3 and progress.streak(d, "2026-11-28") == 3
    assert progress.streak(d, "2026-11-30") == 0
    r = coach.readiness({"quiz": [], "math": [], "answers": {}, "calls": [], "plan": {}}, 10, 70)
    assert r["total"] == 0 and len(r["areas"]) == 5


def test_content_parsers():
    pod = {"resultCount": 2, "results": [
        {"wrapperType": "podcastEpisode", "kind": "podcast-episode", "trackId": 1000776099808, "collectionId": 1056200096,
         "collectionName": "Odd Lots", "trackName": "Inside the Treasury Basis Trade ",
         "trackViewUrl": "https://podcasts.apple.com/us/podcast/x/id1056200096?i=1000776099808",
         "releaseDate": "2026-11-26T10:00:00Z", "trackTimeMillis": 2940000, "description": "<p>Hedge funds and <b>repo</b></p>",
         "artworkUrl160": "https://img/160.jpg"},
        {"wrapperType": "track", "kind": "podcast", "collectionId": 1}]}
    eps = src.parse_itunes_episodes(pod, "Markets & macro", "treasury")
    assert len(eps) == 1 and eps[0]["minutes"] == 49 and eps[0]["description"] == "Hedge funds and repo"
    assert eps[0]["id"] == "pod:1000776099808" and eps[0]["source_id"] == "pod:1056200096"
    assert src.parse_itunes_shows({"results": [{"wrapperType": "track", "kind": "podcast", "collectionId": 5,
                                                "collectionName": "X"}]}) == [(5, "X")]
    rss = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:media="http://search.yahoo.com/mrss/"
      xmlns="http://www.w3.org/2005/Atom">
 <title>Joseph Wang</title><yt:channelId>UCabcdefghijklmnopqrstuv</yt:channelId>
 <entry><id>yt:video:AAA</id><yt:videoId>AAA111</yt:videoId><yt:channelId>UCabcdefghijklmnopqrstuv</yt:channelId>
  <title>How QT Really Works</title><link rel="alternate" href="https://www.youtube.com/watch?v=AAA111"/>
  <author><name>Joseph Wang</name></author><published>2026-11-20T15:00:00+00:00</published>
  <media:group><media:title>How QT Really Works</media:title><media:thumbnail url="https://i.ytimg.com/vi/AAA111/hq.jpg"/>
   <media:description>Reserves, repo and the Fed balance sheet.</media:description></media:group></entry>
 <entry><yt:videoId>SHORT1</yt:videoId><title>quick take</title><link rel="alternate" href="https://www.youtube.com/shorts/SHORT1"/>
  <published>2026-11-21T15:00:00+00:00</published></entry>
</feed>"""
    v = src.parse_youtube_rss(rss, "Markets & macro")
    assert v[0]["id"] == "yt:AAA111" and v[0]["source"] == "Joseph Wang" and v[0]["format"] == "Video"
    assert v[0]["source_id"] == "yt:UCabcdefghijklmnopqrstuv" and v[1]["format"] == "Short"
    html = '<meta itemprop="identifier" content="x"><script>var y={"externalId":"UC1234567890abcdefghijKL"}</script>'
    assert src.youtube_channel_id(html) == "UC1234567890abcdefghijKL"
    assert src.youtube_channel_id('<link rel="canonical" href="https://www.youtube.com/channel/UCzzzzzzzzzzzzzzzzzzzzzz">') \
        == "UCzzzzzzzzzzzzzzzzzzzzzz"
    ys = {"items": [{"id": {"kind": "youtube#video", "videoId": "V1"},
                     "snippet": {"title": "Sales &amp; Trading: a day on the desk", "channelTitle": "C", "channelId": "UCc",
                                 "publishedAt": "2026-11-01T00:00:00Z", "description": "desk life",
                                 "thumbnails": {"medium": {"url": "https://i/m.jpg"}}}}]}
    y = src.parse_youtube_search(ys, "Sales & trading / Wall Street careers")
    assert y[0]["title"] == "Sales & Trading: a day on the desk" and y[0]["url"].endswith("V1")


def test_recommender_learns_from_feedback():
    import random
    import demo_data
    from analytics import recommender as rec
    from content_sources import ARENAS, DEFAULT_INTEREST
    items = [{**i, "arena": rec.tag_arena(i, ARENAS)} for i in demo_data.content_items()]
    interest = {a: 3 for a in DEFAULT_INTEREST}                 # neutral starting interests
    model = rec.empty_model()
    assert rec.reward("Yes", "Loved it") == 1.0 and rec.reward("No", "Not for me") < 0.05
    assert rec.reward("Partly", "Loved it") > rec.reward("Yes", "It was OK") > rec.reward("Yes", "Not for me")

    def share(m, arena, trials=20):
        hits = 0
        for s in range(trials):
            feed = rec.rank(items, m, interest, set(), set(), n=12, seed=s)
            hits += sum(f["arena"] == arena for f in feed)
        return hits / (12 * trials)
    before_m, before_g = share(model, "Markets & macro"), share(model, "Golf")
    rng = random.Random(0)                                     # simulated user: loves macro, hates golf
    for _ in range(40):
        it = rng.choice(items)
        r = 1.0 if it["arena"] == "Markets & macro" else 0.0 if it["arena"] == "Golf" else 0.4
        model = rec.update(model, it, r)
    after_m, after_g = share(model, "Markets & macro"), share(model, "Golf")
    assert after_m > before_m and after_g <= before_g, (before_m, after_m, before_g, after_g)
    t = rec.taste(model)
    assert list(t["arenas"])[0] == "Markets & macro"
    # diversity: never more than 2 per source; exclusions respected; interest 0 hides an arena
    feed = rec.rank(items, model, {**interest, "Golf": 0}, set(), {items[0]["id"]}, n=12, seed=3)
    from collections import Counter
    assert max(Counter(f["source"] for f in feed).values()) <= 2
    assert items[0]["id"] not in {f["id"] for f in feed} and all(f["arena"] != "Golf" for f in feed)
    assert all(f["why"] for f in feed)


def test_live_overlay():
    import data_loader as dl
    idx = pd.bdate_range("2026-11-23", periods=5)
    df = pd.DataFrame({"Open": [1, 2, 3, 4, 5.], "High": [1, 2, 3, 4, 5.2], "Low": [1, 2, 3, 4, 4.9],
                       "Close": [1, 2, 3, 4, 5.], "Volume": 1}, index=idx)
    same = dl.overlay_quote(df, (5.5, pd.Timestamp("2026-11-27 14:31"), None))
    assert same["Close"].iloc[-1] == 5.5 and same["High"].iloc[-1] == 5.5 and len(same) == 5
    assert df["Close"].iloc[-1] == 5.0                                  # original (cached) frame untouched
    new_day = dl.overlay_quote(df, (5.5, pd.Timestamp("2026-11-30 09:31"), None))
    assert len(new_day) == 6 and new_day.index[-1] == pd.Timestamp("2026-11-30")
    assert dl.overlay_quote(df, (5.5, pd.Timestamp("2026-11-20 09:31"), None)).equals(df)   # stale quote ignored
    assert abs(dl.overlay_quote(df, (None, None, 0.01))["Close"].iloc[-1] - 5.05) < 1e-9      # demo tick
    assert dl.overlay_quote(df, None).equals(df) and dl.overlay_quote(df, (float("nan"), pd.Timestamp("2026-11-27"), None)).equals(df)
    assert dl.live_on() is False                                        # outside Streamlit: live mode never kicks in


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("PASS", name)
            except Exception as e:
                fails += 1
                print("FAIL", name, type(e).__name__, e)
    sys.exit(1 if fails else 0)


def test_form4_parser_keeps_only_open_market_trades():
    import data_loader as dl
    xml = """<ownershipDocument><reportingOwner><reportingOwnerId><rptOwnerName>DOE JANE</rptOwnerName></reportingOwnerId>
    <reportingOwnerRelationship><isDirector>1</isDirector></reportingOwnerRelationship></reportingOwner>
    <nonDerivativeTable>
    <nonDerivativeTransaction><transactionDate><value>2026-12-01</value></transactionDate>
      <transactionCoding><transactionCode>P</transactionCode></transactionCoding>
      <transactionAmounts><transactionShares><value>100</value></transactionShares>
      <transactionPricePerShare><value>50</value></transactionPricePerShare></transactionAmounts></nonDerivativeTransaction>
    <nonDerivativeTransaction><transactionDate><value>2026-12-01</value></transactionDate>
      <transactionCoding><transactionCode>A</transactionCode></transactionCoding>
      <transactionAmounts><transactionShares><value>999</value></transactionShares>
      <transactionPricePerShare><value>0</value></transactionPricePerShare></transactionAmounts></nonDerivativeTransaction>
    </nonDerivativeTable></ownershipDocument>"""
    rows = dl._parse_form4(xml)
    assert len(rows) == 1 and rows[0]["side"] == "buy" and rows[0]["value"] == 5000 and rows[0]["role"] == "Director"


def test_news_sentiment_skips_cleanly_without_key(monkeypatch):
    import config
    import data_loader as dl
    monkeypatch.setattr(config, "secret", lambda name, default="": "")
    r = dl.fetch_news_sentiment.__wrapped__(("AAPL",))
    assert r.data == {} and "ALPHAVANTAGE_API_KEY" in r.warnings[0]
