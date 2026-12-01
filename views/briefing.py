"""Morning Briefing page: headlines, movers and desk-by-desk cross-asset read."""
from __future__ import annotations

from ui import *  # noqa: F401,F403
import pipeline


def render(demo: bool) -> None:
    page_header("Morning Briefing", "Five headlines, five movers to check at the close, then desk by desk - and every "
                "catalyst on the second tab.", demo)
    explain("briefing")
    t_read, t_cat = st.tabs(["☀️ Morning read", "⚡ Catalysts & calendar"])
    with t_read:
        _morning(demo)
    with t_cat:
        from views import events
        events.render(demo, embedded=True)


def _morning(demo: bool) -> None:
    sigs, _, _ = pipeline.signals(demo)
    top = [s for s in sigs if s.confidence >= config.SIGNAL_MIN_CONFIDENCE][:1]
    if top:
        s = top[0]
        col = BULL if s.direction == "LONG" else BEAR
        st.markdown(f"<div class='opp {'long' if s.direction == 'LONG' else 'short'}' style='padding:10px 16px'>"
                    f"<div class='top'><span style='font-size:.7rem;letter-spacing:.1em;color:{config.TEXT_MUTED}'>"
                    f"⚡ TOP TRADE IDEA</span><span class='asset'>{s.asset}</span>{pill(s.direction, col)}"
                    f"<span class='muted' style='font-size:.82rem'>{s.rationale[0] if s.rationale else ''}</span>"
                    f"<span class='conf' style='color:{col}'>{s.confidence:.0f}</span></div></div>", unsafe_allow_html=True)
    px_keys = [k for rows in config.BRIEFING_DESKS.values() for k, _, kind, _ in rows if not kind.startswith("fred")]
    px_keys += [fb for fb, kind in config.FALLBACKS.values() if not kind.startswith("fred")]
    px_keys += [t for a, b, _, _ in config.NOWCASTS.values() for t in (a, b)]
    fred_keys = [k for rows in config.BRIEFING_DESKS.values() for k, _, kind, _ in rows if kind.startswith("fred")]
    fred_keys += [fb for fb, kind in config.FALLBACKS.values() if kind.startswith("fred")]
    b_px = dl.fetch_daily_ohlcv(tuple(dict.fromkeys(px_keys + list(config.SECTOR_ETFS))), period="3mo", demo=demo)
    b_fred = dl.fetch_fred(tuple(fred_keys + list(config.INFLATION_SERIES)), demo=demo)
    b_news = dl.fetch_news(tuple(config.NEWS_TICKERS), 5, demo=demo)
    b_movers = dl.fetch_movers(5, demo=demo)
    b_warn = b_px.warnings + b_fred.warnings + b_news.warnings + b_movers.warnings

    quotes = br.desk_quotes(b_px.data or {}, b_fred.data or {})
    infl = br.inflation(b_fred.data or {})
    tone = br.risk_tone(quotes)
    events = br.next_events()
    sectors = br.sector_moves(b_px.data or {})
    c2s10s = br.curve_2s10s(quotes)
    now_et = pd.Timestamp.now(tz="America/New_York")

    # --- hero strip
    tone_col = {"Risk-on": config.UP_COLOR, "Risk-off": config.DOWN_COLOR, "Mixed": STATUS["warning"]}[tone["label"]]
    on_ = [n for n, v, _ in tone["votes"] if v > 0]
    off_ = [n for n, v, _ in tone["votes"] if v < 0]
    why = " · ".join(x for x in [f"▲ risk-on: {', '.join(on_)}" if on_ else "",
                                  f"▼ risk-off: {', '.join(off_)}" if off_ else ""] if x) or "No strong signals"
    ev0 = events[0] if events else None
    cpi = next((x for x in infl if x["label"] == "CPI"), None)
    if ev0:
        ev_when = "today" if ev0["days"] == 0 else f"in {ev0['days']}d"
        ev_title, ev_sub = ev0["event"], f"{ev0['date']:%a %b %d}, {ev0['time']} ET · {ev_when}"
    else:
        ev_title, ev_sub = "-", ""
    if cpi:
        cpi_val, cpi_sub = f"{cpi['yoy']:.1f}%", f"{cpi['month']:%b %Y} print · prior {cpi['yoy_prev']:.1f}%"
    else:
        cpi_val, cpi_sub = "-", "FRED unavailable"
    curve_val = f"{c2s10s:+.0f} bp" if c2s10s is not None else "-"
    curve_sub = ("positively sloped" if (c2s10s or 0) > 0 else "inverted") + " (10Y minus 2Y)"

    def hero_box(k: str, v: str, sub: str, color: str = "") -> str:
        style_ = f" style='color:{color}'" if color else ""
        return f"<div><div class='k'>{k}</div><div class='v'{style_}>{v}</div><div class='s'>{sub}</div></div>"

    hero = [hero_box(f"{now_et:%A, %b %d · %I:%M %p} ET", tone["label"], why, tone_col),
            hero_box("Next catalyst", ev_title, ev_sub),
            hero_box("Inflation (CPI YoY)", cpi_val, cpi_sub),
            hero_box("2s10s curve", curve_val, curve_sub)]
    st.markdown(f"<div class='hero'>{''.join(hero)}</div>", unsafe_allow_html=True)
    from views.bonds import credit_panel, real_rates_strip
    cr = dl.fetch_fred(tuple(config.CREDIT_OAS) + ("DGS10", "DFII10", "T10YIE", "T5YIFR"), demo=demo)
    b_warn += cr.warnings
    st.markdown("<div style='font-size:.72rem;letter-spacing:.12em;color:#8a8984;margin:2px 0 4px'>CREDIT · "
                "spreads vs their own history</div>", unsafe_allow_html=True)
    credit_panel(cr.data or {}, b_px.data or {})
    st.markdown("<div style='font-size:.72rem;letter-spacing:.12em;color:#8a8984;margin:2px 0 4px'>REAL RATES vs "
                "BREAKEVENS · what is driving yields</div>", unsafe_allow_html=True)
    real_rates_strip(cr.data or {})

    # --- headlines + movers
    h1, h2 = st.columns([1.35, 1])
    with h1:
        rows = ""
        for i, h in enumerate(b_news.data or [], 1):
            t = f"<a href='{h['link']}' target='_blank'>{h['title']}</a>" if h.get("link") else h["title"]
            rows += (f"<div class='news'><div class='n'>{i}</div><div>{t}<div class='muted' style='font-size:0.75rem'>"
                     f"{h.get('publisher', '')} · {ago(h.get('time'))}</div></div></div>")
        st.markdown(card("Top 5 headlines", rows or "<div class='muted'>No headlines available.</div>"),
                    unsafe_allow_html=True)
    with h2:
        rows = ""
        for m in b_movers.data or []:
            up = m["pct"] >= 0
            rv = m.get("rel_volume")
            rv_txt = f"{rv:.1f}x avg volume" if rv is not None and np.isfinite(rv) else ""
            name = f"<a href='https://finance.yahoo.com/quote/{m['symbol']}' target='_blank' style='color:inherit'>{m['symbol']}</a>"
            rows += (f"<div class='brow' style='grid-template-columns:minmax(0,1.6fr) minmax(0,0.8fr) minmax(0,0.9fr)'>"
                     f"<div class='lbl'><b>{name}</b><span class='sub'>{(m.get('name') or '')[:28]}</span></div>"
                     f"<div class='lvl'>{m['price']:,.2f}</div><div class='chg {'up' if up else 'dn'}'>"
                     f"{'▲' if up else '▼'} {m['pct']:+.2f}%<span class='sub'>{rv_txt}</span></div></div>")
        st.markdown(card("5 biggest movers · check at the close", rows or "<div class='muted'>No movers available.</div>"),
                    unsafe_allow_html=True)

    # --- desk cards
    today = pd.Timestamp.today()

    def desk_body(desk: str) -> str:
        return "".join(quote_row(q, q.note or (stale_note(q, today) if desk in ("Asia", "Europe") else ""))
                       for q in quotes.get(desk, [])) or "<div class='muted'>No data.</div>"

    infl_rows = "".join(text_row(f"{x['label']} YoY", f"{x['yoy']:.1f}%", f"{x['mom']:+.1f}% m/m",
                                 sub=f"{x['month']:%b %Y} print") for x in infl)
    curve_row = text_row("2s10s curve", f"{c2s10s:+.0f} bp", "", sub="10Y minus 2Y") if c2s10s is not None else ""
    sector_html = ""
    if sectors:
        chips = "".join(f"<span class='chip' style='background:{(config.UP_COLOR if p >= 0 else config.DOWN_COLOR)}"
                        f"{format(min(int(abs(p) * 40) + 25, 99), '02d')};'>{n} {round(p, 1) + 0.0:+.1f}%</span>" for _, n, p in sectors)
        sector_html = f"<div class='chips'>{chips}</div>"
    ev_rows = "".join(text_row(e["event"], f"{e['date']:%b %d}", f"{e['time']} ET",
                               sub=f"{e['date']:%A} · " + ("today" if e["days"] == 0 else f"in {e['days']} days"))
                      for e in events)

    layout = [
        [("Inflation & rates", infl_rows + desk_body("Rates") + curve_row), ("FX", desk_body("FX")),
         ("US equities", desk_body("US equities") + sector_html)],
        [("Commodities", desk_body("Commodities")), ("Asia (latest close)", desk_body("Asia")),
         ("Europe", desk_body("Europe"))],
        [("Credit", desk_body("Credit")), ("Volatility & crypto", desk_body("Volatility")),
         ("On deck · US macro calendar", ev_rows or "<div class='muted'>No scheduled events loaded.</div>")],
    ]
    for row in layout:
        cols = st.columns(3)
        for col, (title, body) in zip(cols, row):
            col.markdown(card(title, body), unsafe_allow_html=True)
    st.caption("Changes are vs. the prior close (futures and FX update live). Yields/spreads in bp, vol in points, "
               "everything else in %. 2Y/10Y come from CME yield futures (live). Credit spreads and the breakeven marked "
               "(est.) are live estimates from ETF moves since FRED's last official print; CPI is monthly. "
               "Sparklines show ~1 month.")
    tip("Read the desks left to right as one story: rates set the tone (2Y = Fed, 10Y = growth/inflation), the dollar transmits it, and equities/commodities react. If they disagree, one market is wrong - that's where trades come from.")

    # --- read-aloud script
    brief_txt = br.script(b_news.data or [], b_movers.data or [], quotes, infl, tone, events, sectors)
    with st.expander("Read-aloud briefing script", expanded=False):
        st.markdown(brief_txt.replace("\n", "  \n"))
        st.download_button("Download briefing (.txt)", brief_txt, file_name=f"briefing_{now_et:%Y-%m-%d}.txt")
    if b_warn:
        with st.expander(f"{len(set(b_warn))} briefing data warning(s)"):
            show_warnings(b_warn)
