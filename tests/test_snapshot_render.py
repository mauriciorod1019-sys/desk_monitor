import briefing_snapshot as bs

SNAP = {
    "generated_label": "Thursday, Dec 17 · 08:35 AM ET",
    "mood": {"label": "Risk-on", "read": "Stocks up, fear down.", "total": 2,
             "counts": {"risk-on": 1, "risk-off": 0, "neutral": 0, "WATCH": 1},
             "signals": [{"name": "S&P futures", "level": "7,230.25", "label": "risk-on", "d1_label": "1D",
                          "d1": "+0.40%", "w1": "+1.10%", "why": "Investors are buying US stocks.", "note": "",
                          "reversal": False},
                         {"name": "10Y yield", "level": "4.98%", "label": "WATCH", "d1_label": "1D",
                          "d1": "+8.6 bp", "w1": "+5.2 bp", "why": "Yields up.", "note": "", "reversal": False}]},
    "breadth": None,
    "overnight": [{"label": "Nikkei 225", "level": "58,033", "change": "▼ -0.28%", "up": False, "asof": "Dec 16"}],
    "us": [{"label": "VIX", "level": "20.84", "change": "▼ -2.93", "up": False, "asof": "Dec 17"}],
    "on_deck": [{"event": "CPI", "when": "Fri Dec 18, 8:30 ET"}],
    "headlines": [], "movers": [{"symbol": "MU", "name": "Micron", "price": 120.0, "pct": 5.1, "phase": "pre",
                                 "reason": "Earnings beat", "evidence": "Reported", "source": "Reuters", "link": None,
                                 "insiders": ""}],
    "rates_credit": {"cpi": None, "curve_2s10s": "+14 bp"},
    "desks": {"Rates": [{"label": "UST 10Y", "level": "4.98%", "change": "▲ +8.6 bp", "up": True, "note": ""}]},
    "rotation": {"sectors": [], "factors": [], "cross_asset": []}, "warnings": ["FRED slow"],
}


def test_render_shows_mood_counts_and_numbers():
    page = bs.render(SNAP, "Open")
    assert "1 risk-on, 0 risk-off, 0 neutral and 1 watch, out of 2 signals" in page
    assert "7,230.25" in page and "MU" in page and "Data notes" in page
    assert "<!--ANALYSIS-->" in page


def test_analysis_block_fills_marker():
    page = bs.render(SNAP).replace("<!--ANALYSIS-->", bs.analysis_block("<p>Risk-on open.</p>", "Morning read"))
    assert "MORNING READ" in page and "Risk-on open." in page
