"""Offline tests on synthetic data: python tests/test_desk.py  (or pytest)."""
import os, sys, warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd

import config
import data_loader as dl
from analytics import correlations as cor, execution as ex, volatility as vol


def test_straddle_math():
    calls = pd.DataFrame({"strike": [95, 100, 105], "bid": [6, 2.0, 0.5], "ask": [6.4, 2.2, 0.6], "lastPrice": [6.2, 2.1, .55]})
    puts = pd.DataFrame({"strike": [95, 100, 105], "bid": [0.4, 0, 5], "ask": [0.5, 0, 5.4], "lastPrice": [.45, 1.9, 5.2]})
    q = vol.atm_straddle("X", calls, puts, 100.4, "2026-12-04", pd.Timestamp("2026-11-24"))
    assert q.call_strike == 100 and q.call_source == "mid" and q.put_source == "last"
    assert abs(q.straddle - 4.0) < 1e-9 and abs(q.implied_move_pct - 4.0 / 100.4) < 1e-9
    assert any("lastPrice" in w for w in q.warnings)


def test_pipeline():
    d = dl.fetch_daily_ohlcv(tuple(config.BASKETS["Combined"]), demo=True).data
    closes = dl.close_panel(d)
    rets = cor.daily_returns(closes)
    sh = cor.regime_shifts(rets)
    assert len(sh) == len(rets.columns) * (len(rets.columns) - 1) // 2
    assert sh["shift"].abs().is_monotonic_decreasing
    shock, meta = cor.rate_shock_study(rets)
    assert meta["n_up"] > 0 and "SPY" in shock.index
    curve = ex.volume_curve(dl.fetch_intraday("XBI", demo=True).data)
    assert len(curve) == 13 and abs(curve["pct_of_day"].sum() - 1) < 1e-9
    b = ex.estimate_block(1e6, 100, 5e6, curve, 150, 2, 0.1)
    assert abs(b.schedule["filled"].sum() - 1e6) < 1e-6          # fully filled
    assert abs(b.impact_base_bps - config.IMPACT_COEFF * 150 * np.sqrt(0.2)) < 1e-9     # textbook square-root law
    assert abs(b.impact_bps - b.impact_base_bps * b.u_factor) < 1e-9 and 0.5 <= b.u_factor <= 2.5
    # U-shape: starting in the volatile open costs more than starting midday for the same order
    early = ex.estimate_block(2e5, 100, 5e6, curve, 150, 2, 0.1, curve.index[0])
    mid = ex.estimate_block(2e5, 100, 5e6, curve, 150, 2, 0.1, curve.index[len(curve) // 2])
    if curve["ret_sd_bps"].iloc[0] > curve["ret_sd_bps"].median():
        assert early.u_factor > mid.u_factor


def test_briefing():
    from analytics import briefing as br
    s = pd.Series([4.00, 4.05], index=pd.bdate_range("2026-11-20", periods=2))
    q = br.make_quote("^TNX", "UST 10Y", "yield", 2, s)
    assert q.unit == "bp" and abs(q.change - 5.0) < 1e-9 and br.fmt_level(q) == "4.05%"
    q = br.make_quote("^TNX", "UST 10Y", "yield", 2, s * 10)          # old x10 quoting normalized
    assert br.fmt_level(q) == "4.05%"
    q = br.make_quote("HY", "HY", "fred_spread", 0, pd.Series([3.00, 2.95], index=s.index))
    assert br.fmt_level(q) == "295 bp" and abs(q.change + 5) < 1e-9
    new = {"content": {"title": "A", "pubDate": "2026-11-24T12:00:00Z", "provider": {"displayName": "Reuters"},
                       "canonicalUrl": {"url": "https://x"}}}
    old = {"title": "B", "publisher": "AP", "link": "https://y", "providerPublishTime": 1795000000}
    a, b = dl._norm_news(new), dl._norm_news(old)
    assert a["publisher"] == "Reuters" and a["link"] == "https://x" and b["publisher"] == "AP" and pd.notna(b["time"])
    fred = dl.fetch_fred(("CPIAUCSL", "DGS2", "BAMLH0A0HYM2"), demo=True).data
    assert len(br.inflation(fred)) == 1
    px = dl.fetch_daily_ohlcv(("ES=F", "^VIX", "HG=F", "USDJPY=X", "^TNX"), period="3mo", demo=True).data
    tone = br.risk_tone(br.desk_quotes(px, fred))
    assert tone["label"] in ("Risk-on", "Risk-off", "Mixed") and len(tone["votes"]) == 5
    txt = br.script(dl.fetch_news(("SPY",), 5, demo=True).data, dl.fetch_movers(5, demo=True).data,
                    br.desk_quotes(px, fred), br.inflation(fred), tone, br.next_events(pd.Timestamp("2026-11-24")), [])
    assert "Rates:" in txt and "On deck: Jobs report (Nov)" in txt


def test_nowcasts_and_fallback():
    from analytics import briefing as br
    d = pd.bdate_range("2026-11-19", periods=4)                       # Thu Fri Mon Tue
    off = pd.Series([3.10, 3.00], index=d[:2])                         # official HY OAS through Fri, in %
    px = lambda vals: pd.DataFrame({"Close": vals}, index=d)
    daily = {"HYG": px([80, 80, 80.4, 80.8]), "IEI": px([118] * 4)}   # HYG +1% since Fri, Treasuries flat
    est, last, d0 = br.nowcast("BAMLH0A0HYM2", off, daily)
    assert d0 == d[1] and abs(est - (3.00 - 0.01 / 3.5 * 100)) < 1e-9  # ~ -28.6bp tighter
    be = pd.Series([2.20, 2.25], index=d[:2])
    est_be, *_ = br.nowcast("T10YIE", be, {"TIP": px([110, 110, 110, 110 * 1.0068]), "IEF": px([95] * 4)})
    assert abs(est_be - 2.35) < 1e-9                                   # +10bp breakeven
    # 2YY=F missing -> falls back to FRED DGS2 and says so
    fred = {"DGS2": pd.Series([3.90, 3.95], index=d[:2])}
    q = {x.key: x for x in br.desk_quotes({}, fred)["Rates"]}
    assert "2YY=F" in q and "fallback" in q["2YY=F"].note and br.fmt_level(q["2YY=F"]) == "3.95%"
    # 2YY=F present -> live futures
    q = {x.key: x for x in br.desk_quotes({"2YY=F": px([3.9, 3.92, 3.94, 3.97])}, fred)["Rates"]}
    assert q["2YY=F"].note == "futures · live" and abs(q["2YY=F"].change - 3.0) < 1e-6


def test_app():
    from streamlit.testing.v1 import AppTest
    import navmap
    navmap.PREFS.unlink(missing_ok=True)
    sys.argv = ["app.py", "--demo"]
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=240).run()
    assert not at.exception, at.exception
    assert at.sidebar.radio(key="mode").value == "Desk View"
    at.sidebar.radio(key="mode").set_value("Study Mode").run()          # Study Mode must render cleanly too
    assert not at.exception, at.exception
    assert navmap.saved_mode("Desk View") == "Study Mode"              # remembered across browser refreshes
    at.sidebar.toggle(key="tour").set_value(True).run()                 # audio tour on: renders, live refresh paused
    assert not at.exception, at.exception
    at2 = AppTest.from_file(str(ROOT / "app.py"), default_timeout=240).run()
    assert at2.sidebar.radio(key="mode").value == "Study Mode"
    navmap.PREFS.unlink(missing_ok=True)


def test_navigation_modes():
    import navmap
    desk, study = navmap.visible("Desk View"), navmap.visible("Study Mode")
    assert "Prep & Learn" not in desk and "Prep & Learn" in study
    slugs = [u for g in study.values() for *_, u in g]
    assert len(slugs) == len(set(slugs)) and not {"events", "roc", "seasonality", "map", "predictions"} & set(slugs)
    assert sum(len(v) for v in desk.values()) <= 12                     # consolidated terminal
    import importlib
    for g in study.values():
        for m, *_ in g:
            assert hasattr(importlib.import_module(f"views.{m}"), "render"), m


# --------------------------------------------------------------------------------------
# Terminal (v3)
# --------------------------------------------------------------------------------------
def test_fx_strength_math():
    from analytics import fx
    assert len(fx.pairs()) == 28 and "EURUSD=X" in fx.pair_tickers() and "USDJPY=X" in fx.pair_tickers()
    idx = pd.date_range("2026-11-20", periods=130, freq="h")
    # only USD moves: every USDxxx pair +1% over the window, every xxxUSD pair -1% -> USD must rank first
    data = {}
    for t, b, q in fx.pairs():
        path = np.ones(130)
        if b == "USD":
            path = np.linspace(1, 1.01, 130)
        elif q == "USD":
            path = np.linspace(1, 1 / 1.01, 130)
        data[t] = path
    s = fx.strength(pd.DataFrame(data, index=idx))
    assert s.index[0] == "USD" and s.loc["USD", "label"] == "STRONG"


def test_fed_path_math():
    from analytics import rates
    today = pd.Timestamp("2026-11-27")
    cons = dict(rates.ff_contracts(12, today))
    # market prices exactly one 25bp hike effective Dec 10 (meeting Dec 9): Dec avg = 3.88*9/31 + 4.13*22/31
    prices = {}
    for t, m in cons.items():
        if (m.year, m.month) == (2026, 11):
            avg = 3.88
        elif (m.year, m.month) == (2026, 12):
            avg = 3.88 * 9 / 31 + 4.13 * 22 / 31
        else:
            avg = 4.13
        prices[t] = 100 - avg
    p = rates.fed_path(prices, 3.88, today)
    first = p.iloc[0]
    assert first["meeting"] == pd.Timestamp("2026-12-09") and first["call"] == "Hike"
    assert abs(first["implied_rate"] - 4.13) < 1e-9 and abs(first["prob_move"] - 100) < 1e-6
    assert (p["call"].iloc[1:] == "Hold").all()


def test_seasonality_and_cot():
    from analytics import cot, seasonality as sea
    idx = pd.date_range("2010-01-31", periods=180, freq="ME")
    up_in_nov = pd.Series(100 * np.cumprod([1.05 if d.month == 11 else 1.0 for d in idx]), index=idx)
    mean, hit, n = sea.current_month_bias(up_in_nov, month=11, years=10)
    assert hit == 100 and abs(mean - 5) < 1e-9 and n == 10
    df = dl.fetch_cot(("099741",), demo=True).data
    s = cot.summarize(df, {"Euro": "099741"}).iloc[0]
    assert 0 <= s["Speculators_long_pct"] <= 100 and 0 <= s["Speculators_net_pctile"] <= 100


def test_discontinued_flag():
    from analytics import macro
    old = pd.Series(range(30), index=pd.date_range("2022-01-01", periods=30, freq="MS"), dtype=float)
    new = pd.Series(range(30), index=pd.date_range(end=pd.Timestamp.today() - pd.DateOffset(months=1), periods=30, freq="MS"), dtype=float)
    assert macro.indicator(old, "level")["discontinued"] and not macro.indicator(new, "level")["discontinued"]


def test_trade_scoring():
    from analytics.signals import simulate_exit
    d = pd.DataFrame({"High": [100, 101, 103.5, 104], "Low": [99, 99.5, 100, 101], "Close": [100, 100.5, 103, 103]},
                     index=pd.bdate_range("2026-11-02", periods=4))
    assert simulate_exit(d, 0, "LONG", 100, 98.5, 103) == ("win", 2, 2.0)        # target first
    d2 = d.assign(Low=[99, 98, 100, 101], High=[100, 104, 103.5, 104])
    assert simulate_exit(d2, 0, "LONG", 100, 98.5, 103)[0] == "loss"             # same bar: stop assumed first
    assert simulate_exit(d, 0, "SHORT", 100, 101.5, 97)[0] == "loss"


def test_short_yield_history_regression():
    """Live bug (Nov 27): Yahoo returned 1 row of 2Y/10Y yield futures history and Bonds crashed."""
    from streamlit.testing.v1 import AppTest

    def app():
        import sys
        sys.path.insert(0, str(__import__("pathlib").Path.cwd()))
        import data_loader as dl
        import demo_data
        orig = demo_data.daily_ohlcv

        def short(t, days=504):
            df = orig(t, days)
            return df.iloc[-1:] if t in ("2YY=F", "10Y=F", "^GSPC") else df
        demo_data.daily_ohlcv = short
        dl.fetch_daily_ohlcv.clear()
        from ui import inject_css
        inject_css()
        from views import bonds, rates, worldmap
        bonds.render(True); rates.render(True); worldmap.render(True)
        demo_data.daily_ohlcv = orig
        dl.fetch_daily_ohlcv.clear()
    import os
    os.chdir(ROOT)
    at = AppTest.from_function(app, default_timeout=240).run()
    assert not at.exception, at.exception


def test_roc_setup_logic():
    from analytics import roc
    idx = pd.bdate_range("2020-01-01", periods=500)
    # uptrend with a strong last leg (50d ROC ~ +19%), then 60 flat days (ROC resets toward 0), then up again
    px = np.r_[np.linspace(100, 150, 300), np.linspace(150, 220, 100), np.full(60, 220.0), np.linspace(220, 250, 40)]
    ind = roc.indicators(pd.Series(px, index=idx))
    cond = roc.conditions(ind, 15, 3)
    flat_end = idx[459]
    assert ind.loc[flat_end, "roc"] < 3 and ind.loc[flat_end, "roc_peak"] > 15
    assert cond.loc[flat_end, "setup"]                         # uptrend held, ROC reset -> setup
    assert not cond.loc[idx[300], "setup"]                     # mid-rally ROC is high, not a reset
    ev = roc.events(pd.Series(px, index=idx), 15, 3, hold=30)
    assert len(ev) >= 1 and ev["fwd_ret"].dropna().iloc[0] > 0
    down = pd.Series(np.linspace(200, 100, 500), index=idx)    # falling 200d -> never a setup
    assert not roc.conditions(roc.indicators(down), 15, 3)["setup"].any()


def test_all_pages_render():
    from streamlit.testing.v1 import AppTest
    pages = ["briefing", "events", "worldmap", "pilot", "rates", "indicators", "seasonality", "bonds", "fxstrength",
             "cot", "roc", "technicals", "ratesfed", "fxhub", "desk", "opportunities", "performance", "predictions", "nowcasts", "learn", "today", "plan",
             "interview"]

    def app(p):
        import sys
        sys.path.insert(0, str(__import__("pathlib").Path.cwd()))
        import importlib
        from ui import inject_css, inject_terminal_css
        inject_css(); inject_terminal_css()
        importlib.import_module(f"views.{p}").render(True)
    import os
    os.chdir(ROOT)
    for p in pages:
        at = AppTest.from_function(app, args=(p,), default_timeout=240).run()
        assert not at.exception, (p, at.exception)


def test_page_interactions():
    """Flip every report/region/curve selector so each branch renders without errors."""
    from streamlit.testing.v1 import AppTest

    def app(p):
        import sys
        sys.path.insert(0, str(__import__("pathlib").Path.cwd()))
        import importlib
        importlib.import_module(f"views.{p}").render(True)
    import os
    os.chdir(ROOT)
    at = AppTest.from_function(app, args=("cot",), default_timeout=240).run()
    for rep in ("tff", "disagg", "legacy"):
        at.radio(key="cot_report").set_value(rep).run()
        assert not at.exception, (rep, at.exception)
        assert any("Leveraged funds" in m.value for m in at.markdown) if rep == "tff" else True
    at = AppTest.from_function(app, args=("indicators",), default_timeout=240).run()
    for r in ("EU", "UK", "JP", "CA"):
        at.radio(key="ind_reg").set_value(r).run()
        assert not at.exception, (r, at.exception)
    at = AppTest.from_function(app, args=("bonds",), default_timeout=240).run()
    for c in at.radio(key="bond_official").options:
        at.radio(key="bond_official").set_value(c).run()
        assert not at.exception, (c, at.exception)
    at = AppTest.from_function(app, args=("worldmap",), default_timeout=240).run()
    for r in ("EU", "JP"):
        at.selectbox(key="map_reg").set_value(r).run()
        assert not at.exception, (r, at.exception)
    at = AppTest.from_function(app, args=("learn",), default_timeout=240).run()
    at.text_input(key="learn_q").input("contango").run()
    assert not at.exception
    for pg in ("cot", "predictions", "nowcasts", "bonds"):
        at.selectbox(key="learn_page").set_value(pg).run()
        assert not at.exception, (pg, at.exception)
    for key in ("bond_struct",):                                       # new curve-structure selector
        at = AppTest.from_function(app, args=("bonds",), default_timeout=240).run()
        for c in at.radio(key=key).options:
            at.radio(key=key).set_value(c).run()
            assert not at.exception, (c, at.exception)
    _study_mode_forms(app)


def _study_mode_forms(app):
    """Phase 4: a chain drill scores and logs; an incomplete trade pitch is rejected; a full one is logged."""
    import json
    from streamlit.testing.v1 import AppTest
    import curriculum as cur
    import progress
    progress.reset(True)
    at = AppTest.from_function(app, args=("interview",), default_timeout=240).run()
    sc = next(x for x in cur.CHAIN_DRILLS if x["id"] == at.selectbox(key="ch_pick").value)
    for a, (ans, _) in sc["moves"].items():
        at.radio(key=f"ch_{sc['id']}_{a}").set_value(ans)
    at.button[[b.label for b in at.button].index("Check my chain")].click().run()
    assert not at.exception, at.exception
    assert any(f"{len(sc['moves'])}/{len(sc['moves'])} first-order" in m.value for m in at.markdown)
    assert progress.load(True)["chain"][-1]["score"] == len(sc["moves"])

    at = AppTest.from_function(app, args=("today",), default_timeout=240).run()
    assert not at.exception, at.exception
    logs = lambda: progress.load(True)["calls"]
    n0 = len(logs())
    submit = lambda: at.button[[b.label for b in at.button].index("Log pitch")].click().run()
    at.text_area(key=[t.key for t in at.text_area if "Catalyst" in t.label][0]).input("too short")
    submit()
    assert len(logs()) == n0 and any("tighten the pitch" in e.value for e in at.error)
    form = {t.label: t for t in at.text_area} | {t.label: t for t in at.text_input} | {n.label: n for n in at.number_input}
    at.selectbox[0].set_value("S&P 500")
    at.radio[[r.label for r in at.radio].index("Direction")].set_value("Up")
    form["1 · Catalyst & variant view"].input("Dec 10 CPI: nowcast below consensus, market under-prices a cool print")
    form["3 · Invalidation / stop level"].set_value(1.0)               # far below any S&P level = valid for an Up call
    form["4 · Key cross-asset risk"].input("hawkish Fed repricing lifts real yields")
    submit()
    assert not at.exception, at.exception
    c = logs()[-1]
    assert len(logs()) == n0 + 1 and c["expression"] and c["stop"] == 1.0 and "CPI" in c["catalyst"]
    progress.reset(True)


def test_v4_loaders_offline_are_graceful():
    """With no network, every new live loader must return warnings, never raise (and never hang on retries)."""
    import os
    import time
    import data_loader as dl
    os.environ["MT_NO_LKG"] = "1"
    t0 = time.time()
    import socket
    real = socket.socket.connect
    socket.socket.connect = lambda *a, **k: (_ for _ in ()).throw(OSError("offline test"))
    try:
        for fn, args in ((dl.fetch_kalshi, (("KXFED",),)), (dl.fetch_dbnomics, (("ONS/MM23/D7G7",),)),
                         (dl.fetch_global_curves, ()), (dl.fetch_cleveland_nowcast, ()), (dl.fetch_vx_curve, ()),
                         (dl.fetch_gdelt, ("inflation",)), (dl.fetch_sec_facts, ("AAPL",)),
                         (dl.fetch_cot, (("099741",), 52, False, "tff")), (dl.fetch_nyfed_rates, (10,)),
                         (dl.fetch_soma, ()), (dl.fetch_tga, (30,)), (dl.fetch_auctions, ()), (dl.fetch_bis_reer, ()),
                         (dl.fetch_eia_crude, ()), (dl.fetch_frankfurter, ())):
            r = fn.__wrapped__(*args) if hasattr(fn, "__wrapped__") else fn(*args)
            assert r.warnings, fn.__name__
    finally:
        socket.socket.connect = real
        os.environ.pop("MT_NO_LKG", None)
    assert time.time() - t0 < 120, "offline loaders took too long (retry backoff too aggressive?)"


if __name__ == "__main__":
    test_straddle_math(); test_pipeline(); test_briefing(); test_nowcasts_and_fallback(); test_fx_strength_math(); test_fed_path_math();
    test_seasonality_and_cot(); test_discontinued_flag(); test_trade_scoring(); test_short_yield_history_regression(); test_roc_setup_logic(); test_all_pages_render(); test_navigation_modes(); test_page_interactions(); test_v4_loaders_offline_are_graceful(); test_app()
    import subprocess, sys as _s
    assert subprocess.call([_s.executable, os.path.join(ROOT, "tests", "test_sources.py")], stdout=subprocess.DEVNULL) == 0
    print("all tests passed")
