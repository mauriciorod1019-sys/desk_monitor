"""Snapshot of the Morning Briefing page, rendered as a terminal-style HTML email plus JSON.

Uses the same data code as the Briefing page (data_loader, analytics.briefing, analytics.mood, views.briefing
helpers), so the numbers match what the terminal shows at that moment.

    python briefing_snapshot.py --html reports/today.html --json reports/today.json [--label Open|Close]
    python briefing_snapshot.py --html reports/today.html --analysis analysis.html --title "Morning read"

The HTML has an <!--ANALYSIS--> marker near the top where a written analysis can be inserted.
"""
from __future__ import annotations

import argparse
import html
import json
import logging
import os
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
logging.getLogger("streamlit").setLevel(logging.ERROR)
os.chdir(Path(__file__).resolve().parent)
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import config  # noqa: E402
import data_loader as dl  # noqa: E402
from analytics import briefing as br  # noqa: E402
from analytics import econ_calendar as ec  # noqa: E402
from analytics import mood as md  # noqa: E402
from analytics import rotation as rot  # noqa: E402

# Email palette: light, because Gmail drops dark backgrounds but keeps light text.
UP, DN, MUTED, TEXT, SURF = "#0a7a3d", "#c62828", "#5f5e59", "#1a1a18", "#ffffff"
LABEL_COLOR = {"risk-on": UP, "risk-off": DN, "neutral": MUTED, "WATCH": "#b26a00"}
TONE_COLOR = {"Risk-on": UP, "Risk-off": DN, "Mixed": "#b26a00"}
DESK_ORDER = ["Rates", "Credit", "US equities", "Volatility", "FX", "Commodities", "Asia", "Europe"]


def _f(v):
    return None if v is None or (isinstance(v, float) and not np.isfinite(v)) else float(v)


# ------------------------------------------------------------------------------------------------- data
def collect() -> dict:
    from views import briefing as vb                     # page helpers (imports streamlit, renders nothing)

    px_keys = [k for rows in config.BRIEFING_DESKS.values() for k, _, kind, _ in rows if not kind.startswith("fred")]
    px_keys += [fb for fb, kind in config.FALLBACKS.values() if not kind.startswith("fred")]
    px_keys += [t for a, b, _, _ in config.NOWCASTS.values() for t in (a, b)]
    fred_keys = [k for rows in config.BRIEFING_DESKS.values() for k, _, kind, _ in rows if kind.startswith("fred")]
    fred_keys += [fb for fb, kind in config.FALLBACKS.values() if kind.startswith("fred")] + ["DGS10", "DGS2"]
    b_px = dl.fetch_daily_ohlcv(tuple(dict.fromkeys(px_keys + list(config.SECTOR_ETFS) + list(rot.TICKERS)
                                                    + list(md.BREADTH))), period="3mo")
    b_fred = dl.fetch_fred(tuple(fred_keys + list(config.INFLATION_SERIES)))
    px, fred = b_px.data or {}, b_fred.data or {}
    quotes = br.desk_quotes(px, fred)
    tone, infl, sectors = br.risk_tone(quotes), br.inflation(fred), br.sector_moves(px)
    by_key = {q.key: q for qs in quotes.values() for q in qs}
    cv = br.curve(quotes, fred)
    ref = br.session_ref(quotes)
    now = pd.Timestamp.now(tz="America/New_York")

    # 1. Market mood: same build as the page
    m = md.build(tone, {q.key: br.fmt_level(q) for _, _, q in tone["votes"]}, px, fred)
    signals = [{"name": r.name, "level": r.level, "label": r.label, "d1_label": r.d1_label,
                "d1": md.fmt(r.d1, r.unit), "w1": md.fmt(r.w1, r.unit), "why": md.why(r), "note": r.note,
                "reversal": r.reversal} for r in m["rows"]]
    counts = {k: sum(r.label == k for r in m["rows"]) for k in ("risk-on", "risk-off", "neutral", "WATCH")}
    b = m["breadth"]
    breadth = None
    if b:
        reads = md.breadth_reads(b)
        breadth = {"lead_d1": b["lead_d1"], "lead_w1": b["lead_w1"], "tech": b["tech"],
                   "tech_gap": round(b["tech_gap"], 2), "through": f"{b['date']:%b %d}",
                   "moves": {t: {"1D": md.fmt(b["d1"][t], "%"), "1W": md.fmt(b["w1"][t], "%")} for t in md.BREADTH},
                   "reads": {"Equal-weight vs cap-weight S&P": reads["RSP"], "Small caps": reads["IWM"],
                             "Nasdaq vs S&P": reads["QQQ"]}}

    def tile(k):
        q = by_key.get(k)
        return None if q is None else {"label": q.label, "level": br.fmt_level(q), "change": br.fmt_change(q),
                                       "up": bool(q.up), "flat": q.flat, "old": br.is_old(q, ref),
                                       "asof": f"{pd.Timestamp(q.asof):%b %d}", "note": br.dated_note(q)}
    overnight = [t for t in map(tile, vb.SNAPSHOT[:3]) if t]
    us = [t for t in map(tile, vb.SNAPSHOT[3:]) if t]

    # 2. On deck, 3. headlines, 4. movers
    b_cal = dl.fetch_announced_events()
    events = [{"event": e["event"], "when": f"{e['date']:%a %b %d}, {e['time']} ET"}
              for e in br.next_events(extras=b_cal.data)]
    agenda = [{"day": f"{d['date']:%a %b %d}",
               "items": [f"{i['time']} {i['event']}{' (tentative)' if i['tentative'] else ''}" for i in d["items"]]}
              for d in ec.agenda(extras=b_cal.data)]
    from analytics import headlines as hl
    b_news, b_movers = dl.fetch_headline_pool(), dl.fetch_movers(5)
    b_why = dl.fetch_mover_evidence(tuple((x["symbol"], x.get("long_name") or x.get("name") or "")
                                          for x in b_movers.data or []))
    syms = tuple(x["symbol"] for x in b_movers.data or [])
    b_ins = dl.fetch_insider_trades(syms)
    movers_full = [{**x, "insiders": (b_ins.data or {}).get(x["symbol"])}
                   for x in vb._with_catalysts(b_movers.data or [], b_why.data or {}, px)]
    moves = {**{k: q.change for k, q in by_key.items() if q.unit == "%" and np.isfinite(q.change)}, **{t: p for t, _, p in sectors}}
    news = b_news.data or {}
    picks = hl.pick(news.get("stories") or [], pd.Timestamp.now(tz="UTC"), movers_full, news.get("lookup"), moves,
                    ec.recent_releases())
    headlines = [{"slot": hl.SLOTS[p.slot], "title": p.title, "link": p.link, "publisher": p.publisher,
                  "why": p.why, "watch": p.watch} for p in picks if not p.empty]
    movers = []
    for x in movers_full:
        c, ins = x["catalyst"], x.get("insiders")
        movers.append({"symbol": x["symbol"], "name": x.get("long_name") or x.get("name") or "",
                       "price": _f(x.get("price")), "pct": round(float(x["pct"]), 2), "phase": x.get("phase", ""),
                       "reason": c.reason, "evidence": c.level, "source": c.source, "link": c.link,
                       "insiders": (f"Insiders net {'bought' if ins['net'] > 0 else 'sold'} ${abs(ins['net']):,.0f}"
                                    if ins and ins.get("net") else "")})

    # 5. Rates and credit, 6. Desk by desk
    cpi = next((x for x in infl if x["label"] == "CPI"), None)
    rates_credit = {"cpi": f"{br.pct_or_na(cpi['yoy'])} ({cpi['month']:%b %Y}, {br.prior_text(cpi)})" if cpi else None,
                    "curve_2s10s": f"{cv['bp']:+.0f} bp · {br.curve_note(cv)}" if cv else None}
    order = [d for d in DESK_ORDER if quotes.get(d)] + [d for d, qs in quotes.items() if d not in DESK_ORDER and qs]
    desks = {d: [{"label": q.label, "level": br.fmt_level(q), "change": br.fmt_change(q), "up": bool(q.up), "flat": q.flat,
                  "old": br.is_old(q, ref), "asof": f"{pd.Timestamp(q.asof):%b %d}", "note": br.dated_note(q)}
                 for q in quotes[d]] for d in order}

    r = rot.rotation(px, config.SECTOR_ETFS)
    spy = px["SPY"]["Close"].dropna() if "SPY" in px else None
    rotation = {"through": f"{spy.index[-1]:%b %d}" if spy is not None and len(spy) else "", "sectors": [{"etf": t, "name": n, "1D": round(d1, 2), "5D": round(d5, 2) if np.isfinite(d5) else None}
                            for t, n, d1, d5 in r["sectors"]],
                "factors": [{"factor": lbl, "spread_1d": round(s, 2), "pair": f"{a} − {b2}"} for lbl, s, a, b2 in r["factors"]],
                "cross_asset": [{"asset": lbl, "1D": round(p, 2)} for lbl, p in r["cross"]]}
    warns = list(dict.fromkeys(b_px.warnings + b_fred.warnings + b_news.warnings + b_movers.warnings
                               + b_why.warnings + b_ins.warnings + b_cal.warnings
                               + ec.coverage_warnings()))[:10]
    return {"generated": now.isoformat(timespec="seconds"), "generated_label": f"{now:%A, %b %d · %I:%M %p} ET",
            "mood": {"label": tone["label"], "read": m["read"], "counts": counts, "total": len(m["rows"]),
                     "signals": signals},
            "breadth": breadth, "overnight": overnight, "us": us, "on_deck": events, "agenda": agenda, "headlines": headlines,
            "movers": movers, "rates_credit": rates_credit, "desks": desks, "rotation": rotation, "warnings": warns}


# ------------------------------------------------------------------------------------------------- render
def _e(s) -> str:
    return html.escape(str(s or ""))


def _chg_color(txt: str) -> str:
    t = str(txt).strip()
    return UP if t.startswith("+") else DN if t.startswith(("-", "−")) else MUTED


def _h(n: int, title: str, q: str) -> str:
    return (f"<tr><td style='padding:22px 0 8px'><table cellpadding='0' cellspacing='0'><tr>"
            f"<td style='width:30px;height:30px;background:#e4e3de;border-radius:8px;color:{MUTED};font-weight:600;"
            f"text-align:center;font-size:14px'>{n}</td><td style='padding-left:10px'>"
            f"<div style='font-size:17px;font-weight:600;color:{TEXT}'>{title}</div>"
            f"<div style='font-size:12px;color:{MUTED}'>{q}</div></td></tr></table></td></tr>")


def _card(inner: str, accent: str = "#e4e3de") -> str:
    return (f"<div style='background:#ffffff;border:1px solid #e4e3de;border-left:2px solid {accent};"
            f"border-radius:10px;padding:12px 14px;margin:6px 0'>{inner}</div>")


def _pill(txt: str, color: str) -> str:
    return (f"<span style='font-size:11px;font-weight:600;padding:2px 8px;border-radius:6px;background:#e4e3de;"
            f"color:{color};white-space:nowrap'>{_e(txt)}</span>")


def _grid(cells: list[str], cols: int) -> str:
    rows = ""
    for i in range(0, len(cells), cols):
        tds = "".join(f"<td valign='top' style='width:{100 // cols}%;padding:3px'>{c}</td>" for c in cells[i:i + cols])
        rows += f"<tr>{tds}</tr>"
    return f"<table width='100%' cellpadding='0' cellspacing='0'>{rows}</table>"


def _dir_color(q: dict) -> str:
    """Muted when there's no move, or when the number is from an earlier session."""
    return MUTED if q.get("flat") or q.get("old") else UP if q["up"] else DN


def _tile(t: dict) -> str:
    return _card(f"<div style='font-size:12px;color:{MUTED}'>{_e(t['label'])}</div>"
                 f"<div style='font-size:18px;font-weight:600;color:{MUTED if t.get('old') else TEXT}'>{_e(t['level'])}</div>"
                 f"<div style='font-size:13px;font-weight:600;color:{_dir_color(t)}'>{_e(t['change'])}</div>"
                 f"<div style='font-size:11px;color:{MUTED}'>{_e(t.get('note') or t.get('asof'))}</div>")


def render(s: dict, label: str = "Open") -> str:
    heading = {"Open": "Open Briefing", "Close": "Market Close"}.get(label, "Briefing")
    m = s["mood"]
    tone_c = TONE_COLOR.get(m["label"], MUTED)
    c = m["counts"]
    out = []
    out.append(f"<tr><td style='padding-bottom:6px'><div style='font-size:13px;color:{MUTED}'>Macro Terminal · "
               f"{_e(label)} snapshot</div><div style='font-size:22px;font-weight:600;color:{TEXT}'>{heading}</div>"
               f"<div style='font-size:12px;color:{MUTED}'>{_e(s['generated_label'])}</div></td></tr>")
    out.append("<tr><td><!--ANALYSIS--></td></tr>")

    # 1 mood
    out.append(_h(1, "Market mood", "Are investors taking risk or cutting it?"))
    sigs = []
    for g in m["signals"]:
        col = LABEL_COLOR.get(g["label"], MUTED)
        sigs.append(_card(
            f"<table width='100%'><tr><td style='font-weight:600;color:{TEXT};font-size:13px'>{_e(g['name'])}</td>"
            f"<td align='right'>{_pill(g['label'], col)}</td></tr></table>"
            f"<div style='font-size:18px;font-weight:600;color:{TEXT};margin:2px 0'>{_e(g['level'])}</div>"
            f"<div style='font-size:12px;color:{TEXT}'>{_e(g['d1_label'])} <b style='color:{_chg_color(g['d1'])}'>{_e(g['d1'])}</b>"
            f" · 1W <b style='color:{_chg_color(g['w1'])}'>{_e(g['w1'])}</b>"
            + (" · <span style='color:#b26a00'>bounce/reversal</span>" if g["reversal"] else "") + "</div>"
            f"<div style='font-size:12px;color:{TEXT};margin-top:5px;line-height:1.4'>{_e(g['why'])}</div>"
            + (f"<div style='font-size:11px;color:{MUTED};margin-top:3px'>{_e(g['note'])}</div>" if g["note"] else "")))
    out.append("<tr><td>" + _card(
        f"<div style='font-size:15px;font-weight:600;color:{TEXT};line-height:1.4;padding-bottom:10px;"
        f"border-bottom:1px solid #e4e3de;margin-bottom:10px'>{_e(m['read'])}</div>"
        f"<div style='font-size:26px;font-weight:600;color:{tone_c}'>{_e(m['label'])}</div>"
        f"<div style='font-size:12px;color:{MUTED}'>{c['risk-on']} risk-on, {c['risk-off']} risk-off, {c['neutral']} "
        f"neutral and {c['WATCH']} watch, out of {m['total']} signals. Rates don't count toward the overall label.</div>"
        + _grid(sigs, 2), tone_c) + "</td></tr>")

    b = s["breadth"]
    if b:
        def bars(*tk):
            rows = "".join(f"<tr><td style='color:{TEXT};font-weight:600;width:44px'>{t}</td>"
                           f"<td style='color:{MUTED}'>1D <b style='color:{_chg_color(b['moves'][t]['1D'])}'>{b['moves'][t]['1D']}</b></td>"
                           f"<td style='color:{MUTED}'>1W <b style='color:{_chg_color(b['moves'][t]['1W'])}'>{b['moves'][t]['1W']}</b></td></tr>"
                           for t in tk)
            return f"<table style='font-size:12px;margin-top:6px' cellpadding='2'>{rows}</table>"
        cells = [
            _card(f"<div style='font-weight:600;color:{TEXT};font-size:13px'>Equal-weight vs cap-weight S&amp;P</div>"
                  f"{_pill('1D: ' + b['lead_d1'] + ' · 1W: ' + b['lead_w1'], MUTED)}"
                  f"<div style='font-size:12px;color:{TEXT};margin-top:6px'>{_e(b['reads']['Equal-weight vs cap-weight S&P'])}</div>{bars('RSP', 'SPY')}"),
            _card(f"<div style='font-weight:600;color:{TEXT};font-size:13px'>Small caps</div>"
                  f"<div style='font-size:12px;color:{TEXT};margin-top:6px'>{_e(b['reads']['Small caps'])}</div>{bars('IWM', 'SPY')}"),
            _card(f"<div style='font-weight:600;color:{TEXT};font-size:13px'>Nasdaq vs S&amp;P</div>{_pill(b['tech'], MUTED)}"
                  f"<div style='font-size:12px;color:{TEXT};margin-top:6px'>{_e(b['reads']['Nasdaq vs S&P'])}</div>{bars('QQQ', 'SPY')}"
                  f"<div style='font-size:11px;color:{MUTED}'>QQQ minus SPY on {b['through']}: {b['tech_gap']:+.2f} pts</div>")]
        out.append(f"<tr><td><div style='font-size:11px;letter-spacing:.08em;color:#5f5e59;margin:12px 0 4px'>BREADTH · "
                   f"through {b['through']}</div>{_grid(cells, 3)}</td></tr>")
    out.append(f"<tr><td><div style='font-size:11px;letter-spacing:.08em;color:#5f5e59;margin:12px 0 4px'>OVERNIGHT</div>"
               f"{_grid([_tile(t) for t in s['overnight']], 3)}"
               f"<div style='font-size:11px;letter-spacing:.08em;color:#5f5e59;margin:12px 0 4px'>US · FUTURES, 10Y, "
               f"DOLLAR, VIX</div>{_grid([_tile(t) for t in s['us']], 3)}</td></tr>")

    # 2 on deck
    out.append(_h(2, "On deck", "What's scheduled that could move markets?"))
    out.append("<tr><td>" + _grid([_card(f"<div style='font-size:12px;color:{MUTED}'>{'Next catalyst' if i == 0 else 'Then'}</div>"
                                         f"<div style='font-size:15px;font-weight:600;color:{TEXT}'>{_e(e['event'])}</div>"
                                         f"<div style='font-size:12px;color:{MUTED}'>{_e(e['when'])}</div>",
                                         "#1f5fbf" if i == 0 else "#e4e3de")
                                   for i, e in enumerate(s["on_deck"])], 3) + "</td></tr>")
    if s.get("agenda"):                                         # snapshots saved before Dec 23, 2026 don't have one
        out.append("<tr><td>" + _card(f"<div style='font-size:12px;color:{MUTED};margin-bottom:4px'>Next 7 days (times ET)</div>"
                                      + "".join(f"<div style='font-size:12px;color:{TEXT};padding:3px 0'><b>{_e(d['day'])}</b> "
                                                f"{_e('; '.join(d['items']))}</div>" for d in s["agenda"])) + "</td></tr>")

    # 3 headlines
    out.append(_h(3, "What's driving markets", "What happened, why does it matter and what should I watch?"))
    out.append("<tr><td>" + "".join(_card(
        f"<div style='font-size:11px;color:{MUTED}'>{i}. {_e(h['slot'])}</div>"
        f"<div style='font-size:14px;font-weight:600;margin:2px 0'><a style='color:{TEXT};text-decoration:none' "
        f"href='{_e(h['link'])}'>{_e(h['title'])}</a></div><div style='font-size:11px;color:{MUTED}'>{_e(h['publisher'])}</div>"
        f"<div style='font-size:12px;color:{TEXT};margin-top:5px'>{_e(h['why'])}</div>"
        f"<div style='font-size:11px;color:{MUTED};margin-top:4px'>Watch: {_e(h['watch'])}</div>")
        for i, h in enumerate(s["headlines"], 1)) + "</td></tr>")

    # 4 movers
    out.append(_h(4, "Stocks in motion", "What moved most, and is there a real reason?"))
    out.append("<tr><td>" + "".join(_card(
        f"<table width='100%'><tr><td><span style='font-size:18px;font-weight:600;color:{TEXT}'>{_e(x['symbol'])}</span> "
        f"<span style='font-size:12px;color:{MUTED}'>{_e(x['name'][:32])}</span></td>"
        f"<td align='right' style='font-size:15px;font-weight:600;color:{UP if x['pct'] >= 0 else DN}'>"
        f"{'▲' if x['pct'] >= 0 else '▼'} {x['pct']:+.2f}%"
        + (f"<div style='font-size:12px;color:{MUTED};font-weight:400'>{x['price']:,.2f}</div>" if x["price"] else "")
        + "</td></tr></table>"
        f"<div style='font-size:13px;font-weight:600;color:{TEXT};margin-top:4px'>{_e(x['reason'])}</div>"
        f"<div style='font-size:11px;color:{MUTED}'>{_e(x['evidence'])}{' · ' + _e(x['source']) if x['source'] else ''}"
        f"{' · ' + _e(x['insiders']) if x['insiders'] else ''}{' · Pre-market' if x['phase'] == 'pre' else ''}</div>",
        UP if x["pct"] >= 0 else DN) for x in s["movers"]) + "</td></tr>")

    # 5 rates & credit, 6 desks
    rc = s["rates_credit"]
    out.append(_h(5, "Rates and credit check", "Do bonds agree with stocks?"))
    out.append("<tr><td>" + _grid([_card(f"<div style='font-size:12px;color:{MUTED}'>Inflation (CPI YoY)</div>"
                                         f"<div style='font-size:15px;font-weight:600;color:{TEXT}'>{_e(rc['cpi'] or '-')}</div>"),
                                   _card(f"<div style='font-size:12px;color:{MUTED}'>2s10s curve</div>"
                                         f"<div style='font-size:15px;font-weight:600;color:{TEXT}'>{_e(rc['curve_2s10s'] or '-')}</div>")], 2)
               + "</td></tr>")
    out.append(_h(6, "Desk by desk", "Does the same story hold in every market?"))
    desk_cards = []
    for d, rows in s["desks"].items():
        body = "".join(f"<tr><td style='color:{TEXT};padding:3px 0'>{_e(q['label'])}"
                       + (f"<div style='font-size:10px;color:{MUTED}'>{_e(q['note'])}</div>" if q["note"] else "")
                       + f"</td><td align='right' style='color:{MUTED if q.get('old') else TEXT}'>{_e(q['level'])}</td>"
                       f"<td align='right' style='color:{_dir_color(q)};font-weight:600;padding-left:8px'>{_e(q['change'])}</td></tr>"
                       for q in rows)
        desk_cards.append(_card(f"<div style='font-size:13px;font-weight:600;color:{TEXT};margin-bottom:4px'>{_e(d)}</div>"
                                f"<table width='100%' style='font-size:12px'>{body}</table>"))
    rot_s = s["rotation"]["sectors"]
    if rot_s:
        chips = " ".join(f"<span style='display:inline-block;margin:2px;font-size:11px;padding:2px 7px;border-radius:6px;"
                         f"background:{(UP if x['1D'] >= 0 else DN)}33;color:{TEXT}'>{_e(x['name'])} {x['1D']:+.1f}%</span>"
                         for x in rot_s)
        desk_cards.append(_card(f"<div style='font-size:13px;font-weight:600;color:{TEXT};margin-bottom:4px'>US sectors{_e(' · ' + s['rotation']['through'] if s['rotation'].get('through') else '')}</div>{chips}"))
    out.append("<tr><td>" + _grid(desk_cards, 2) + "</td></tr>")

    # rotation
    rt = s["rotation"]
    if rt["factors"] or rt["cross_asset"]:
        out.append(_h(7, "Where money rotated", "Factor spreads and cross-asset moves, 1 day" + (f", through {rt['through']}" if rt.get("through") else "")))
        fac = "".join(f"<tr><td style='color:{TEXT};padding:3px 0'>{_e(f['factor'])}<div style='font-size:10px;color:{MUTED}'>{_e(f['pair'])}</div></td>"
                      f"<td align='right' style='color:{UP if f['spread_1d'] >= 0 else DN};font-weight:600'>{f['spread_1d']:+.2f} pts</td></tr>"
                      for f in rt["factors"])
        xa = "".join(f"<tr><td style='color:{TEXT};padding:3px 0'>{_e(a['asset'])}</td>"
                     f"<td align='right' style='color:{UP if a['1D'] >= 0 else DN};font-weight:600'>{a['1D']:+.2f}%</td></tr>"
                     for a in rt["cross_asset"])
        out.append("<tr><td>" + _grid([_card(f"<div style='font-size:13px;font-weight:600;color:{TEXT}'>Factors</div>"
                                             f"<table width='100%' style='font-size:12px'>{fac}</table>"),
                                       _card(f"<div style='font-size:13px;font-weight:600;color:{TEXT}'>Cross-asset</div>"
                                             f"<table width='100%' style='font-size:12px'>{xa}</table>")], 2) + "</td></tr>")
    if s["warnings"]:
        out.append(f"<tr><td style='padding-top:14px;font-size:11px;color:{MUTED}'>Data notes: "
                   + " · ".join(_e(w) for w in s["warnings"]) + "</td></tr>")
    return (f"<!DOCTYPE html><html><body style='margin:0;background:#f4f4f1'>"
            f"<table width='100%' cellpadding='0' cellspacing='0' style='background:#f4f4f1'><tr><td align='center'>"
            f"<table width='100%' cellpadding='0' cellspacing='0' style='max-width:760px;padding:16px;font-family:"
            f"-apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:{TEXT}'>{''.join(out)}</table>"
            f"</td></tr></table></body></html>")


def analysis_block(text_html: str, title: str = "Analysis") -> str:
    """Wrap written analysis (simple HTML: <p>, <ul>, <b>) in the terminal's card style."""
    return _card(f"<div style='font-size:11px;letter-spacing:.08em;color:#5f5e59;margin-bottom:6px'>{_e(title.upper())}</div>"
                 f"<div style='font-size:13px;line-height:1.5;color:{TEXT}'>{text_html}</div>", "#1f5fbf")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--html", type=Path, required=True)
    ap.add_argument("--json", type=Path)
    ap.add_argument("--label", default="Open")
    ap.add_argument("--analysis", type=Path, help="insert this HTML file's analysis into an existing --html file")
    ap.add_argument("--title", default="Analysis")
    a = ap.parse_args()
    if a.analysis:                                       # no fetching: just fill the marker
        page = a.html.read_text(encoding="utf-8")
        a.html.write_text(page.replace("<!--ANALYSIS-->", analysis_block(a.analysis.read_text(encoding="utf-8"), a.title)),
                          encoding="utf-8")
        print(a.html)
        return 0
    s = collect()
    a.html.parent.mkdir(parents=True, exist_ok=True)
    a.html.write_text(render(s, a.label), encoding="utf-8")
    if a.json:
        a.json.write_text(json.dumps(s, indent=1, default=str), encoding="utf-8")
    print(a.html)
    return 0


if __name__ == "__main__":
    sys.exit(main())
