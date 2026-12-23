"""Morning Briefing page, in reading order: mood, calendar, headlines, movers, rates and credit, desks, trade idea."""
from __future__ import annotations

from html import escape

from ui import *  # noqa: F401,F403
import pipeline
from analytics import catalysts as cat
from analytics import econ_calendar as ec
from analytics import headlines as hl
from analytics import mood as md


def render(demo: bool) -> None:
    page_header("Morning Briefing", "Your morning read in seven steps, top to bottom. Every catalyst is on the "
                "second tab.", demo)
    explain("briefing")
    t_read, t_cat = st.tabs([":material/wb_sunny: Morning read", ":material/event: Catalysts & calendar"])
    with t_read:
        _morning(demo)
    with t_cat:
        from views import events
        events.render(demo, embedded=True)


LEVEL_COLOR = {cat.REPORTED: STATUS["good"], cat.LIKELY: "#86b6ef", cat.POSSIBLE: STATUS["warning"],
               cat.UNCLEAR: config.TEXT_MUTED}
STEPS = [("Market mood", "Are investors taking risk or cutting it?"),
         ("On deck", "What's scheduled that could move markets?"),
         ("What's driving markets", "What happened, why does it matter and what should I watch?"),
         ("Stocks in motion", "What moved most, and is there a real reason?"),
         ("Rates and credit check", "Do bonds agree with stocks?"),
         ("Desk by desk", "Does the same story hold in every market?"),
         ("Trade idea and practice", "What's my view, and can I explain it out loud?")]
SLOT_STYLE = {"macro": ("🏛️", "#3987e5"), "stock": ("🎯", "#9085e9"), "flow": ("🌊", "#199e70"),
              "sector": ("🧩", "#c98500"), "wild": ("🌍", "#d55181")}
SNAPSHOT = ["^N225", "^HSI", "^STOXX50E", "ES=F", "NQ=F", "10Y=F", "DX-Y.NYB", "^VIX"]      # overnight first, then US
BRIEF_CSS = f"""<style>
  .agenda {{display:flex; flex-wrap:wrap; gap:6px; margin:2px 0 6px;}}
  .agenda a {{display:flex; gap:7px; align-items:center; padding:5px 11px; border:1px solid #2b2b29; border-radius:999px;
              background:{config.SURFACE}; color:{config.TEXT_MUTED}; font-size:.78rem; text-decoration:none;}}
  .agenda a:hover {{border-color:#3987e5; color:{config.TEXT};}} .agenda i {{font-style:normal; font-weight:500; color:{config.TEXT_MUTED};}}
  .step {{display:flex; gap:12px; align-items:center; margin:26px 0 10px; scroll-margin-top:60px;}}
  .step .n {{flex:0 0 34px; height:34px; border-radius:10px; background:#262624; color:{config.TEXT_MUTED}; font-weight:600;
             display:flex; align-items:center; justify-content:center;}}
  .step .t {{font-size:1.18rem; font-weight:600; line-height:1.25;}} .step .q {{font-size:.83rem; color:{config.TEXT_MUTED};}}

  .hero.mood {{grid-template-columns:minmax(0,1fr); margin:0 0 12px;}}
  .hero.mood > div {{border-left:2px solid var(--tone); padding:16px 20px;}} .hero.mood .v {{font-size:1.6rem;}}
  .votes {{display:flex; flex-wrap:wrap; gap:8px; margin-top:10px;}}
  .votes i {{font-style:normal; font-size:.78rem; padding:3px 10px; border-radius:999px; background:#262624;}}
  .mood .read {{font-size:1.05rem; font-weight:600; line-height:1.4; margin-bottom:12px; padding-bottom:12px;
               border-bottom:1px solid #2b2b29;}}
  .sigs {{display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-top:12px;}}
  .sig, .brd > div {{background:#131312; border:1px solid #262624; border-radius:10px; padding:10px 12px; font-size:.84rem;
                    font-variant-numeric:tabular-nums;}}
  .sig .row, .brd .row {{display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center; gap:4px 10px;}}
  .sig .nm, .brd .nm {{font-weight:600;}} .sig .lvl {{font-size:1.1rem; font-weight:600; margin:2px 0;}}
  .sig i, .brd i {{font-style:normal; font-size:.7rem; font-weight:600; padding:2px 8px; border-radius:6px; background:#262624;}}
  .sig .note, .brd .note {{color:{config.TEXT_MUTED}; font-size:.72rem; margin-top:4px;}}
  .brd {{display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin:0 0 12px;}}
  .brd .row {{margin-top:4px;}}
  .sig .why, .brd .why {{font-size:.8rem; line-height:1.4; margin-top:6px; color:{config.TEXT};}}
  .bars {{display:grid; grid-template-columns:42px 22px minmax(0,1fr) 58px; gap:3px 6px; align-items:center;
          font-size:.74rem; margin-top:8px; font-variant-numeric:tabular-nums;}}
  .bars .t {{font-weight:600;}} .bars .p {{color:{config.TEXT_MUTED};}} .bars .v {{text-align:right;}}
  .bars .track {{position:relative; height:10px; background:#262624; border-radius:3px;}}
  .bars .track::after {{content:''; position:absolute; left:50%; top:-2px; bottom:-2px; width:1px; background:#6b6a65;}}
  .bars .fill {{position:absolute; top:0; height:10px;}}
  .bars .fill.up {{left:50%; background:{config.UP_COLOR}; border-radius:0 3px 3px 0;}}
  .bars .fill.dn {{right:50%; background:{config.DOWN_COLOR}; border-radius:3px 0 0 3px;}}
  .grp {{font-size:.7rem; letter-spacing:.1em; color:#8a8984; margin:12px 0 6px;}}
  .snap.over {{grid-template-columns:repeat(3,minmax(0,1fr));}} .snap.us {{grid-template-columns:repeat(5,minmax(0,1fr));}}
  .mv .phase {{display:inline-block; font-size:.68rem; font-weight:600; letter-spacing:.01em; padding:2px 8px;
               border-radius:6px; background:#c9850033; color:#fab219; margin-top:6px;}}
  @media (max-width: 1000px) {{.sigs, .brd {{grid-template-columns:minmax(0,1fr);}}}}
  .snap {{display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:10px;}}
  .snap .kpi {{display:grid; grid-template-columns:minmax(0,1fr) auto; align-items:center; column-gap:8px;}}
  .snap .kpi .k, .snap .kpi .s {{grid-column:1 / -1;}} .snap .kpi .v {{font-size:1.2rem;}}
  .deck {{display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:10px;}}
  .deck .kpi .v {{font-size:1.15rem;}} .deck .kpi:first-child {{border-color:#3987e5;}}

  .slot {{display:grid; grid-template-columns:150px minmax(0,1.35fr) minmax(0,1.35fr) minmax(0,.75fr); gap:18px;
          padding:16px; margin:8px 0; background:#131312; border-radius:10px; border-left:2px solid var(--slot);
          font-size:.9rem;}}
  .slot .name {{font-weight:600; line-height:1.3;}} .slot .ico {{font-size:1.25rem; line-height:1.4;}}
  .slot .topic, .slot .src {{color:{config.TEXT_MUTED}; font-size:.75rem; margin-top:3px;}}
  .slot .head, .slot .head a {{color:{config.TEXT}; font-weight:600; font-size:1rem; line-height:1.35; text-decoration:none;}}
  .slot .head a:hover {{text-decoration:underline;}}
  .slot .h {{color:{config.TEXT_MUTED}; font-size:.66rem; letter-spacing:.01em; margin-bottom:4px;}}
  .slot details {{font-size:.8rem; margin-top:4px;}} .slot summary, .mv summary {{cursor:pointer; color:#86b6ef;}}
  .slot details a {{color:{config.TEXT};}}
  .watch {{display:flex; flex-wrap:wrap; gap:5px;}}
  .watch i {{font-style:normal; font-size:.75rem; font-weight:600; padding:2px 8px; border-radius:6px; background:#262624;}}

  .mv {{background:#131312; border:1px solid #262624; border-left:2px solid var(--move); border-radius:12px;
        padding:16px 20px 10px; margin:10px 0;}}
  .mv .brow {{border-top:0; padding:0; gap:20px; grid-template-columns:130px minmax(0,1.35fr) 122px minmax(0,1.4fr);}}
  .mv a {{color:{config.TEXT}; text-decoration:none;}} .mv a:hover {{text-decoration:underline;}}
  .mv .rank {{color:{config.TEXT_MUTED}; font-size:.72rem; margin-bottom:2px;}}
  .mv .lbl b {{font-size:1.45rem; letter-spacing:.02em; line-height:1.2;}} .mv .lbl .sub {{font-size:.78rem;}}
  .mv .chart svg {{display:block; width:100%; max-width:460px; height:auto; overflow:visible;}}
  .mv .chart text {{font-size:10.5px; fill:{config.TEXT_MUTED}; font-variant-numeric:tabular-nums;}}
  .mv .pt line, .mv .pt circle, .mv .pt text {{opacity:0; pointer-events:none;}}
  .mv .pt text {{fill:{config.TEXT}; font-weight:600;}}
  .mv .pt:hover line, .mv .pt:hover circle, .mv .pt:hover text {{opacity:1;}}
  .mv .px {{text-align:right;}} .mv .px .lvl {{font-size:1.3rem; font-weight:600;}}
  .mv .px .chg {{font-size:1rem; font-weight:600; margin-top:4px;}}
  .mv .px .chg .move {{padding:2px 8px; border-radius:7px; background:var(--wash); white-space:nowrap;}}
  .mv .px .chg .sub {{margin-top:7px; font-weight:400;}}
  .mv .meter {{height:4px; border-radius:2px; background:#2f2f2c; margin-top:4px; overflow:hidden;}}
  .mv .meter div {{height:4px; border-radius:2px; background:#86b6ef;}}
  .mv .reason .say {{font-size:.97rem; font-weight:600; line-height:1.35;}}
  .mv .tags {{display:flex; flex-wrap:wrap; gap:6px; margin-bottom:6px; font-size:.72rem;}}
  .mv .tags i {{font-style:normal; border:1px solid #3a3a38; border-radius:6px; padding:1px 8px;}}
  .mv details {{font-size:.85rem; margin-top:8px; border-top:1px solid #262624; padding-top:6px;}}
  .mv .more {{border-left:2px solid #2a78d6; margin:6px 0 4px 4px; padding:2px 0 2px 12px;}}
  .mv .more a {{text-decoration:underline;}}
  .mv .more > div {{padding:4px 0;}} .mv .more b {{font-size:.72rem; color:{config.TEXT_MUTED};}}
  @media (max-width: 1250px) {{
    .mv .brow {{grid-template-columns:110px minmax(0,1fr) 118px; gap:14px;}} .mv .reason {{grid-column:1 / -1;}}
    .slot {{grid-template-columns:minmax(0,1fr); gap:10px;}} .snap, .snap.us, .snap.over {{grid-template-columns:repeat(2,minmax(0,1fr));}}}}
  @media (max-width: 800px) {{
    .mv .brow {{grid-template-columns:minmax(0,1fr) 118px;}} .mv .chart {{grid-column:1 / -1; grid-row:2;}}
    .deck {{grid-template-columns:minmax(0,1fr);}}}}
</style>"""


def _step(n: int) -> None:
    title, question = STEPS[n - 1]
    st.markdown(f"<div class='step' id='brief-{n}'><div class='n'>{n}</div><div><div class='t'>{title}</div>"
                f"<div class='q'>{question}</div></div></div>", unsafe_allow_html=True)


def _with_catalysts(movers: list[dict], evidence: dict, px: dict) -> list[dict]:
    """Attach a Catalyst to each mover, using the trading days in the price data so holidays are handled."""
    etfs = {t: px[t]["Close"].dropna() for t in config.SECTOR_ETFS if t in px}
    out = []
    for m in movers:
        asof = pd.Timestamp(m["asof"]) if pd.notna(m.get("asof")) else pd.Timestamp.now(tz=cat.ET)
        day = (asof.tz_convert(cat.ET) if asof.tzinfo else asof).tz_localize(None).normalize()
        moves, prevs = {}, []
        for t, c in etfs.items():
            dates = pd.DatetimeIndex(c.index).tz_localize(None).normalize()
            prevs += list(dates[dates < day][-1:])
            if len(c) >= 2 and dates[-1] == day:            # only compare moves from the same session
                moves[t] = (c.iloc[-1] / c.iloc[-2] - 1) * 100
        start, end = cat.window(day, max(prevs) if prevs else None)
        ev = evidence.get(m["symbol"], {})
        named = {**m, "long_name": ev.get("name") or m.get("long_name") or m.get("name")}
        out.append({**m, "session": day, "catalyst": cat.explain(named, ev, start, end, moves, ec.recent_releases())})
    return out


def _safe(text) -> str:
    """Third-party text -> safe inline HTML (one line; $ escaped so Streamlit doesn't read it as math)."""
    return escape(" ".join(str(text or "").split())).replace("$", "&#36;")


def _link(text: str, url: str | None) -> str:
    if not str(url or "").startswith(("https://", "http://")):
        return _safe(text)
    return f"<a href='{escape(url, quote=True)}' target='_blank' rel='noopener noreferrer'>{_safe(text)}</a>"


def _when(t) -> str:
    return f"{t.tz_convert(cat.ET):%b %d, %I:%M %p} ET" if t is not None else ""


def _mover_chart(closes, m: dict, w: int = 360, h: int = 124) -> str:
    """The mover's day in 5-minute steps from 4:00 AM ET (pre-market) to the 4:00 PM close, shaded back to the previous
    close so the size of any gap is visible. A hairline marks the 9:30 open. Hover anywhere for the price and time
    (CSS only, so it survives live refreshes)."""
    none = "<div class='muted'>No chart data</div>"
    if closes is None or not len(closes):
        return none
    c = closes[closes.index.tz_localize(None).normalize() == m["session"]]
    c = c[c.index.hour < 16]                                    # the % shown is to the 4:00 PM close, not after hours
    if len(c) < 2 or m["pct"] <= -100:
        return none
    prev = m["price"] / (1 + m["pct"] / 100)
    v = c.to_numpy(dtype=float)
    lo, hi = min(v.min(), prev), max(v.max(), prev)
    top, bottom, left, right = 20, h - 20, 5, w - 7              # top band = hover readout, bottom band = times
    ys = bottom - 4 - (v - lo) / ((hi - lo) or 1) * (bottom - top - 8)
    base = bottom - 4 - (prev - lo) / ((hi - lo) or 1) * (bottom - top - 8)
    mins = (c.index.hour * 60 + c.index.minute).to_numpy(dtype=float)
    xs = left + (mins - mins[0]) / max(mins[-1] - mins[0], 1) * (right - left)
    pts = " ".join(f"{a:.1f},{b:.1f}" for a, b in zip(xs, ys))
    col = config.UP_COLOR if m["pct"] >= 0 else config.DOWN_COLOR
    clock = lambda t: f"{t:%I:%M %p}".lstrip("0")
    label = f"{m['symbol']} 5-minute prices, {c.index[0]:%b %d %H:%M} to {c.index[-1]:%H:%M} ET. Previous close {prev:,.2f}."
    half = (right - left) / (len(c) - 1) / 2
    hover = "".join(
        f"<g class='pt'><rect x='{a - half:.1f}' y='0' width='{2 * half:.1f}' height='{bottom}' fill='transparent'/>"
        f"<line x1='{a:.1f}' x2='{a:.1f}' y1='{top}' y2='{bottom}' stroke='{config.TEXT_MUTED}' stroke-width='1'/>"
        f"<circle cx='{a:.1f}' cy='{b:.1f}' r='4' fill='{col}' stroke='#131312' stroke-width='2'/>"
        f"<text x='{min(max(a, 62), w - 62):.1f}' y='12' text-anchor='middle'>{p:,.2f} at {clock(t)}</text></g>"
        for a, b, p, t in zip(xs, ys, v, c.index))
    opened = (mins >= 570).any() and (mins < 570).any()
    x_open = left + (570 - mins[0]) / max(mins[-1] - mins[0], 1) * (right - left)
    open_mark = (f"<line class='open' x1='{x_open:.1f}' x2='{x_open:.1f}' y1='{top}' y2='{bottom}' stroke='#6b6a65' "
                 f"stroke-width='1'><title>9:30 AM open</title></line>") if opened else ""    # explained in the caption
    base_y = base - 5 if base > (top + bottom) / 2 else base + 13          # keep the label inside the shaded gap
    room = lambda near: np.abs(ys[near] - base).min() if near.any() else 0  # put it on the side with the most space
    on_left = room(xs < left + 100) >= room(xs > right - 100)
    lx, anchor = (left + 4, "start") if on_left else (right - 4, "end")
    return (f"<svg viewBox='0 0 {w} {h}' role='img' aria-label='{escape(label, quote=True)}'>"
            f"<polygon points='{xs[0]:.1f},{base:.1f} {pts} {xs[-1]:.1f},{base:.1f}' fill='{col}' fill-opacity='0.13'/>"
            f"<line x1='{left}' x2='{right}' y1='{base:.1f}' y2='{base:.1f}' stroke='#6b6a65' stroke-width='1'/>{open_mark}"
            f"<polyline points='{pts}' fill='none' stroke='{col}' stroke-width='2' stroke-linejoin='round' "
            f"stroke-linecap='round'/><circle cx='{xs[-1]:.1f}' cy='{ys[-1]:.1f}' r='4.5' fill='{col}' stroke='#131312' "
            f"stroke-width='2'/><text x='{lx}' y='{base_y:.1f}' text-anchor='{anchor}'>Prev close {prev:,.2f}</text>"
            f"<text x='{left}' y='{h - 5}'>{clock(c.index[0])}</text>"
            f"<text x='{right}' y='{h - 5}' text-anchor='end'>{clock(c.index[-1])} ET</text>{hover}</svg>")


def _slot_row(i: int, p, quotes: dict, sector_pct: dict) -> str:
    """One headline slot: headline -> why it matters for equities -> names to watch."""
    icon, color = SLOT_STYLE[p.slot]
    start = (f"<div class='slot' style='--slot:{color}'><div><div class='ico'>{icon}</div>"
             f"<div class='name'>{i}. {hl.SLOTS[p.slot]}</div><div class='topic'>{_safe(p.topic)}</div></div>")
    if p.empty:
        return start + (f"<div class='muted'>Nothing from the last {hl.MAX_AGE_HOURS} hours passed all three "
                        f"checks.</div></div>")
    live = [f"{quotes[k].label} {br.fmt_change(quotes[k])}" if k in quotes else f"{k} {sector_pct[k]:+.1f}%"
            for k in p.data if k in quotes or k in sector_pct]
    src = " · ".join(x for x in (_safe(p.publisher), _when(p.time)) if x)
    more = ""
    if p.also:
        items = "".join(f"<div>{_link(s['title'], s.get('link'))}<div class='src'>{_safe(s.get('publisher'))}</div></div>"
                        for s in p.also)
        n = p.sources - 1
        more = f"<details><summary>Similar headlines from {n} other source{'s' if n > 1 else ''}</summary>{items}</details>"
    tag = "SO WHAT FOR STOCKS" if p.slot == "macro" else "WHY IT MATTERS FOR EQUITIES"
    chips = "".join(f"<i>{_safe(x)}</i>" for x in p.watch.split(", "))
    return (start + f"<div><div class='head'>{_link(p.title, p.link)}</div><div class='src'>{src}</div>{more}</div>"
            f"<div><div class='h'>{tag}</div>{_safe(p.why)}"
            + (f"<div class='src'>Latest: {_safe(' · '.join(live))}</div>" if live else "")
            + f"</div><div><div class='h'>WATCH</div><div class='watch'>{chips}</div></div></div>")


def _money(v: float) -> str:
    return f"${v / 1e9:,.1f}B" if v >= 1e9 else f"${v / 1e6:,.1f}M" if v >= 1e6 else f"${v / 1e3:,.0f}K" if v >= 1e3 else f"${v:,.0f}"


def _mover_row(m: dict, rank: int = 1) -> str:
    from urllib.parse import quote, quote_plus
    c, sym, up = m["catalyst"], m["symbol"], m["pct"] >= 0
    rv = m.get("rel_volume")
    rv_txt = f"{rv:.1f}x avg volume" if rv is not None and np.isfinite(rv) else ""
    col, yahoo = LEVEL_COLOR[c.level], f"https://finance.yahoo.com/quote/{quote(sym)}"
    src = " · ".join(x for x in (_safe(c.source), _when(c.time)) if x)
    more = [f"<div><b>Evidence</b><br>{c.level}: {cat.LEVEL_HELP[c.level]}.</div>"]
    if c.others:
        more.append(f"<div><b>Other headlines point to</b><br>{_safe(', '.join(c.others))}</div>")
    if c.sector:
        more.append(f"<div><b>Stock or sector?</b><br>{_safe(c.sector)}</div>")
    for s in c.stories[:5]:
        blurb = " ".join((s.get("summary") or "").split())
        blurb = blurb[:220] + "…" if len(blurb) > 220 else blurb
        more.append(f"<div>{_link(s['title'], s.get('link'))}<span class='sub muted'> · {_safe(s.get('publisher'))}"
                    f" · {_when(s['time'])}</span>" + (f"<br><span class='muted'>{_safe(blurb)}</span>" if blurb else "")
                    + "</div>")
    for e in c.events[:6]:
        when = f" · {_when(e['time'])}" if e.get("time") is not None and e["kind"] != "macro" else ""
        more.append(f"<div>{_link(e['text'], e.get('link'))}<span class='muted'>{when}</span></div>")
    checks = [("Yahoo news", f"{yahoo}/news"), ("Analyst ratings", f"{yahoo}/analysis"),
              ("SEC 8-Ks", f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={quote_plus(sym)}&type=8-K"),
              ("Google News", "https://news.google.com/search?q=" + quote_plus(f"{m.get('name') or sym} stock when:2d"))]
    ins, sent = m.get("insiders"), m.get("sentiment")
    tags_extra = ""
    if sent:
        scol = config.UP_COLOR if sent["score"] >= .15 else config.DOWN_COLOR if sent["score"] <= -.15 else config.TEXT_MUTED
        tags_extra += (f"<i style='color:{scol}' title='Alpha Vantage news sentiment, last 3 days, {sent['n']} "
                       f"articles. Score {sent['score']:+.2f} on a -1 to +1 scale.'>News {sent['label'].lower()}</i>")
    if ins and ins["n"]:
        icol = config.UP_COLOR if ins["net"] > 0 else config.DOWN_COLOR
        tags_extra += (f"<i style='color:{icol}' title='Open-market insider trades from SEC Form 4, last "
                       f"{config.INSIDER_LOOKBACK_DAYS} days'>Insiders net {'bought' if ins['net'] > 0 else 'sold'} "
                       f"{_money(abs(ins['net']))}</i>")
        rows = "".join(f"<br><span class='muted'>{_safe(r['date'])} · {_safe(r['owner'])}"
                       f"{' (' + _safe(r['role']) + ')' if r['role'] else ''} · {r['side']} {r['shares']:,.0f} sh at "
                       f"${r['price']:,.2f} = {_money(r['value'])}</span>" for r in ins["rows"][:6])
        more.append(f"<div><b>Insider trades, last {config.INSIDER_LOOKBACK_DAYS} days (SEC Form 4)</b>{rows}"
                    "<br><span class='muted'>Many insider sales are pre-scheduled (10b5-1 plans) or for taxes. "
                    "Buys with their own money are the rarer, stronger signal.</span></div>")
    elif ins is not None:
        more.append(f"<div><b>Insider trades</b><br><span class='muted'>No open-market insider buys or sells filed in "
                    f"the last {config.INSIDER_LOOKBACK_DAYS} days.</span></div>")
    more.append("<div><b>Check it yourself</b><br>" + " · ".join(_link(t, u) for t, u in checks) + "</div>")
    move = config.UP_COLOR if up else config.DOWN_COLOR
    meter = (f"<div class='meter' title='Full bar = 4x average volume or more'>"
             f"<div style='width:{min(rv / 4, 1) * 100:.0f}%'></div></div>") if rv_txt else ""
    return (f"<div class='mv' style='--move:{move};--wash:{move}22'><div class='brow'>"
            f"<div><div class='rank'>No. {rank} mover</div><div class='lbl'><b>{_link(sym, yahoo)}</b>"
            f"<span class='sub'>{_safe((m.get('name') or '')[:28])}</span></div></div>"
            f"<div class='chart'>{_mover_chart(m.get('chart'), m)}</div>"
            f"<div class='px'><div class='lvl'>{m['price']:,.2f}</div><div class='chg {'up' if up else 'dn'}'>"
            f"<span class='move'>{'▲' if up else '▼'} {m['pct']:+.2f}%</span><span class='sub'>{rv_txt}</span></div>{meter}"
            + ("<span class='phase'>Pre-market</span>" if m.get("phase") == "pre" else "") + "</div>"
            f"<div class='reason'><div class='tags'><i>{_safe(c.category)}</i>"
            f"<i style='color:{col};border-color:{col}' title='{escape(cat.LEVEL_HELP[c.level])}'>{c.level}</i>"
            + ("<i>Sources differ</i>" if c.others else "") + tags_extra + "</div>"
            f"<div class='say'>{_link(c.reason, c.link)}</div><div class='muted' style='font-size:.75rem;margin-top:4px'>"
            f"{src}</div></div></div>"
            f"<details><summary>{_safe(sym)}: read more and see sources</summary>"
            f"<div class='more'>{''.join(more)}</div></details></div>")


def _mood(tone: dict, by_key: dict, by_desk: dict, now_et: pd.Timestamp, daily: dict, fred: dict, demo: bool) -> list[str]:
    """Step 1: a one-line read, the tone, six signals, breadth, then overnight and US markets at a glance.
    Returns any data warnings."""
    r_px = dl.fetch_daily_ohlcv(md.BREADTH, period="3mo", demo=demo)
    r_fred = dl.fetch_fred(("DGS10", "DGS2"), demo=demo)
    m = md.build(tone, {q.key: br.fmt_level(q) for _, _, q in tone["votes"]}, {**daily, **(r_px.data or {})},
                 {**fred, **(r_fred.data or {})})
    color = {"Risk-on": config.UP_COLOR, "Risk-off": config.DOWN_COLOR, "Mixed": STATUS["warning"]}[tone["label"]]
    mark = {"risk-on": ("▲", config.UP_COLOR), "risk-off": ("▼", config.DOWN_COLOR), "neutral": ("•", config.TEXT_MUTED),
            "WATCH": ("◆", STATUS["warning"])}
    n = {k: sum(r.label == k for r in m["rows"]) for k in mark}
    cards = ""
    for r in m["rows"]:
        icon, c = mark[r.label]
        notes = [r.note] if r.note else []
        if r.key == "10Y" and "y2" in m:
            y = m["y2"]
            notes.append(f"2Y {y['level']:.2f}%, {md.fmt(y['d1'], 'bp')} 1D (FRED, {y['date']:%b %d})")
        if r.key == "10Y" and "curve" in m:
            cv = m["curve"]
            chg = f", {md.fmt(cv['d1'], 'bp')} 1D" if cv["d1"] is not None else ""
            notes.append(f"2s10s {cv['bp']:+.0f} bp{chg} (FRED, both {cv['date']:%b %d})")
        cards += (f"<div class='sig'><div class='row'><div class='nm'>{r.name}</div><i style='color:{c}'>{icon} {r.label}</i></div>"
                  f"<div class='lvl'>{r.level}</div><div class='row'><div>{r.d1_label} <b>{md.fmt(r.d1, r.unit)}</b> · "
                  f"1W <b>{md.fmt(r.w1, r.unit)}</b></div>" + ("<i>bounce/reversal</i>" if r.reversal else "") + "</div>"
                  + f"<div class='why'>{_safe(md.why(r))}</div>"
                  + "".join(f"<div class='note'>{x}</div>" for x in notes) + "</div>")
    st.markdown(f"<div class='hero mood' style='--tone:{color}'><div><div class='read'>{_safe(m['read'])}</div>"
                f"<div class='k'>{now_et:%A, %b %d · %I:%M %p} ET</div><div class='v' style='color:{color}'>{tone['label']}</div>"
                f"<div class='s'>{n['risk-on']} risk-on, {n['risk-off']} risk-off, {n['neutral']} neutral and {n['WATCH']} watch, "
                f"out of {len(m['rows'])} signals. Rates don't count toward the overall label.</div>"
                f"<div class='sigs'>{cards}</div></div></div>", unsafe_allow_html=True)
    b = m["breadth"]
    if b:
        reads = md.breadth_reads(b)
        scale = max([abs(v) for t in md.BREADTH for v in (b["d1"][t], b["w1"][t])] + [0.5])

        def bars(*tickers: str) -> str:
            out = ""
            for t in tickers:
                for per, key in (("1D", "d1"), ("1W", "w1")):
                    v = b[key][t]
                    out += (f"<div class='t'>{t if per == '1D' else ''}</div><div class='p'>{per}</div><div class='track'>"
                            f"<div class='fill {'up' if v >= 0 else 'dn'}' style='width:{abs(v) / scale * 50:.1f}%'></div></div>"
                            f"<div class='v'>{md.fmt(v, '%')}</div>")
            return f"<div class='bars'>{out}</div>"
        dates = f"<div class='note'>Through {b['date']:%b %d} · 1W from the {b['week_from']:%b %d} close</div>"
        st.markdown(f"<div class='grp'>BREADTH · is the whole market moving, or just a few big stocks?</div>"
                    f"<div class='brd'><div><div class='row'><div class='nm'>Equal-weight vs cap-weight S&amp;P</div>"
                    f"<i>1D: {b['lead_d1']} · 1W: {b['lead_w1']}</i></div><div class='why'>{_safe(reads['RSP'])}</div>"
                    f"{bars('RSP', 'SPY')}<div class='note'>RSP owns every S&amp;P stock equally; SPY is weighted by size."
                    f"</div>{dates}</div>"
                    f"<div><div class='row'><div class='nm'>Small caps</div></div><div class='why'>{_safe(reads['IWM'])}</div>"
                    f"{bars('IWM', 'SPY')}{dates}</div>"
                    f"<div><div class='row'><div class='nm'>Nasdaq vs S&amp;P</div><i>{b['tech']}</i></div>"
                    f"<div class='why'>{_safe(reads['QQQ'])}</div>{bars('QQQ', 'SPY')}<div class='note'>QQQ minus SPY "
                    f"on {b['date']:%b %d}: {b['tech_gap']:+.2f} percentage points</div>{dates}</div></div>", unsafe_allow_html=True)
    else:
        st.markdown("<div class='brd'><div class='muted'>Breadth data isn't available right now.</div></div>",
                    unsafe_allow_html=True)
    ref = br.session_ref(by_desk)

    def tiles(keys) -> str:
        out = ""
        for q in (by_key[k] for k in keys if k in by_key):
            fade = " style='opacity:.55'" if br.is_old(q, ref) else ""
            out += (f"<div class='kpi'{fade}><div class='k'>{q.label}</div><div class='v'>{br.fmt_level(q)}</div>"
                    f"{sparkline(q.spark, q.up)}<div class='s'>{br.fmt_change(q)} · {br.dated_note(q)}</div></div>")
        return out
    st.markdown("<div class='grp'>OVERNIGHT · Asia and Europe trade while the US sleeps, so they set the opening "
                f"tone</div><div class='snap over'>{tiles(SNAPSHOT[:3])}</div>"
                "<div class='grp'>US · stock futures, the 10-year yield, the dollar and the VIX fear gauge. Sparklines "
                f"show about a month</div><div class='snap us'>{tiles(SNAPSHOT[3:])}</div>", unsafe_allow_html=True)
    return r_px.warnings + r_fred.warnings


def _agenda(days: list[dict]) -> None:
    """The full week behind the three tiles, minor releases included."""
    with st.expander("Next 7 days: every release, auction and early close"):
        for d in days:
            st.markdown(f"**{d['date']:%a %b %d}**  \n" + "  \n".join(
                f"{i['time']} · {i['event']}{' (tentative)' if i['tentative'] else ''}" for i in d["items"]).replace("$", "\\$"))
        st.caption("Times are ET. Tentative means the agency hasn't confirmed the date or time yet. Not included: consumer "
                   "sentiment, job openings (JOLTS) and speeches by regional Fed presidents.")


def _on_deck(events: list[dict]) -> None:
    """Step 2: the next scheduled macro events, with a countdown."""
    tiles = "".join(kpi("Next catalyst" if i == 0 else "Then", e["event"], f"{e['date']:%a %b %d}, {e['time']} ET · "
                        + ("today" if e["days"] == 0 else "tomorrow" if e["days"] == 1 else f"in {e['days']} days"))
                    for i, e in enumerate(events))
    st.markdown(f"<div class='deck'>{tiles}</div>" if tiles else "<div class='muted'>No scheduled events loaded.</div>",
                unsafe_allow_html=True)


def _rates_credit(infl: list[dict], cv: dict | None, daily: dict, demo: bool) -> list[str]:
    """Step 5: inflation and the curve, then real rates, then credit. Returns any data warnings."""
    from views.bonds import credit_panel, real_rates_strip
    cpi = next((x for x in infl if x["label"] == "CPI"), None)
    c2s10s = cv["bp"] if cv else None
    curve_sub = "" if cv is None else br.curve_note(cv) + " · " + ("positively sloped" if c2s10s > 0 else "inverted" if c2s10s < 0 else "flat")
    kpi_row([kpi("Inflation (CPI YoY)", br.pct_or_na(cpi["yoy"]) if cpi else "-",
                 f"{cpi['month']:%b %Y} print · {br.prior_text(cpi)}" if cpi else "FRED unavailable"),
             kpi("2s10s curve", f"{c2s10s:+.0f} bp" if c2s10s is not None else "-", curve_sub or "No yield data")])
    cr = dl.fetch_fred(tuple(config.CREDIT_OAS) + ("DGS10", "DFII10", "T10YIE", "T5YIFR"), demo=demo)
    small = "<div style='font-size:.72rem;letter-spacing:.01em;color:#8a8984;margin:2px 0 4px'>{}</div>"
    st.markdown(small.format("Real rates vs breakevens · what is driving yields"), unsafe_allow_html=True)
    real_rates_strip(cr.data or {})
    st.markdown(small.format("Credit · spreads vs their own history"), unsafe_allow_html=True)
    credit_panel(cr.data or {}, daily)
    return cr.warnings


def _trade_idea(demo: bool) -> None:
    sigs, _, _ = pipeline.signals(demo)
    top = [s for s in sigs if s.confidence >= config.SIGNAL_MIN_CONFIDENCE][:1]
    if top:
        s = top[0]
        col = BULL if s.direction == "LONG" else BEAR
        st.markdown(f"<div class='opp {'long' if s.direction == 'LONG' else 'short'}' style='padding:12px 16px'>"
                    f"<div class='top'><span style='font-size:.7rem;letter-spacing:.1em;color:{config.TEXT_MUTED}'>"
                    f"Top trade idea</span><span class='asset'>{s.asset}</span>{pill(s.direction, col)}"
                    f"<span class='muted' style='font-size:.82rem'>{s.rationale[0] if s.rationale else ''}</span>"
                    f"<span class='conf' style='color:{col}'>{s.confidence:.0f}</span></div></div>", unsafe_allow_html=True)
    else:
        st.markdown("<div class='muted'>No trade idea clears the confidence threshold right now.</div>",
                    unsafe_allow_html=True)


def _morning(demo: bool) -> None:
    st.markdown(BRIEF_CSS, unsafe_allow_html=True)
    st.markdown("<div class='agenda'>" + "".join(f"<a href='#brief-{i}' target='_self'><i>{i}</i>{t}</a>"
                for i, (t, _) in enumerate(STEPS, 1)) + "</div>", unsafe_allow_html=True)
    px_keys = [k for rows in config.BRIEFING_DESKS.values() for k, _, kind, _ in rows if not kind.startswith("fred")]
    px_keys += [fb for fb, kind in config.FALLBACKS.values() if not kind.startswith("fred")]
    px_keys += [t for a, b, _, _ in config.NOWCASTS.values() for t in (a, b)]
    fred_keys = [k for rows in config.BRIEFING_DESKS.values() for k, _, kind, _ in rows if kind.startswith("fred")]
    fred_keys += [fb for fb, kind in config.FALLBACKS.values() if kind.startswith("fred")] + ["DGS10", "DGS2"]
    b_px = dl.fetch_daily_ohlcv(tuple(dict.fromkeys(px_keys + list(config.SECTOR_ETFS))), period="3mo", demo=demo)
    b_fred = dl.fetch_fred(tuple(fred_keys + list(config.INFLATION_SERIES)), demo=demo)
    quotes = br.desk_quotes(b_px.data or {}, b_fred.data or {})
    infl = br.inflation(b_fred.data or {})
    tone = br.risk_tone(quotes)
    b_cal = dl.fetch_announced_events(demo=demo)
    events = br.next_events(extras=b_cal.data)
    sectors = br.sector_moves(b_px.data or {})
    by_key = {q.key: q for qs in quotes.values() for q in qs}
    cv = br.curve(quotes, b_fred.data or {})
    c2s10s = cv["bp"] if cv else None
    now_et = pd.Timestamp.now(tz="America/New_York")

    _step(1)
    mood_warn = _mood(tone, by_key, quotes, now_et, b_px.data or {}, b_fred.data or {}, demo)
    _step(2)
    _on_deck(events)
    _agenda(ec.agenda(extras=b_cal.data))

    # Slower news sources load after the first two steps are already on screen.
    _step(3)
    b_news = dl.fetch_headline_pool(demo=demo)
    b_movers = dl.fetch_movers(5, demo=demo)
    b_why = dl.fetch_mover_evidence(tuple((m["symbol"], m.get("long_name") or m.get("name") or "")
                                          for m in b_movers.data or []), demo=demo)
    syms = tuple(m["symbol"] for m in b_movers.data or [])
    b_ins = dl.fetch_insider_trades(syms, demo=demo)
    b_sent = dl.fetch_news_sentiment(syms, day=pd.Timestamp.today().strftime("%Y-%m-%d"), demo=demo)
    pre = any(m.get("phase") == "pre" for m in b_movers.data or [])
    b_charts = dl.fetch_mover_charts(tuple((m["symbol"], str(m.get("asof"))) for m in b_movers.data or []), demo=demo,
                                     prepost=True)
    movers = [{**m, "long_name": (b_why.data or {}).get(m["symbol"], {}).get("name") or m.get("long_name"),
               "chart": (b_charts.data or {}).get(m["symbol"]),
               "insiders": (b_ins.data or {}).get(m["symbol"]), "sentiment": (b_sent.data or {}).get(m["symbol"])}
              for m in _with_catalysts(b_movers.data or [], b_why.data or {}, b_px.data or {})]
    sector_pct = {t: p for t, _, p in sectors}
    moves = {**{k: q.change for k, q in by_key.items() if q.unit == "%" and np.isfinite(q.change)}, **sector_pct}
    news = b_news.data or {}
    picks = hl.pick(news.get("stories") or [], pd.Timestamp.now(tz="UTC"), movers, news.get("lookup"), moves,
                    ec.recent_releases())
    st.markdown(card("Top 5 headlines · what could change trading today",
                     "".join(_slot_row(i, p, by_key, sector_pct) for i, p in enumerate(picks, 1))), unsafe_allow_html=True)
    st.caption("Picked by rules from stories less than 24 hours old. 'Why it matters' is a rule of thumb for that type "
               "of story, not a forecast. Read the story and confirm the names before using it.")

    _step(4)
    now = pd.Timestamp.now(tz=cat.ET)
    if pre:
        title = f"5 biggest pre-market movers · as of {now:%I:%M %p} ET · check them again at the open and close"
    elif movers and max(m["session"] for m in movers) == now.tz_localize(None).normalize():
        title = f"5 biggest movers · today, {now:%a %b %d} · check at the close"
    elif movers:
        title = f"5 biggest movers · last session, {max(m['session'] for m in movers):%a %b %d} · today's list starts at 4:00 AM ET"
    else:
        title = "5 biggest movers"
    st.markdown(card(title, "".join(_mover_row(m, i) for i, m in enumerate(movers, 1))
                     or "<div class='muted'>No movers available.</div>"), unsafe_allow_html=True)
    st.caption(("Pre-market list: ranked by the move from yesterday's close, from Yahoo's most active, gainers, losers "
                "and growth lists plus companies that reported since yesterday's close. " if pre else "")
               + "Charts show the day in 5-minute steps from 4:00 AM ET, including pre-market. The thin vertical line is "
               "the 9:30 AM open. Shading runs back to the previous close, "
               "and each chart has its own price scale. Hover for the price and time. A full volume bar means 4x average "
               "or more. The list refreshes every 5 minutes.")

    _step(5)
    cr_warn = _rates_credit(infl, cv, b_px.data or {}, demo)
    b_warn = (b_px.warnings + b_fred.warnings + b_news.warnings + b_movers.warnings + b_why.warnings
              + b_cal.warnings + ec.coverage_warnings() + b_charts.warnings + b_ins.warnings + b_sent.warnings + cr_warn + mood_warn)

    _step(6)
    # --- desk cards
    ref = br.session_ref(quotes)

    def desk_body(desk: str) -> str:
        return "".join(quote_row(q, br.dated_note(q), br.is_old(q, ref))
                       for q in quotes.get(desk, [])) or "<div class='muted'>No data.</div>"

    infl_rows = "".join(text_row(f"{x['label']} YoY", br.pct_or_na(x["yoy"]), f"{br.pct_or_na(x['mom'], '+.1f')} m/m",
                                 sub=f"{x['month']:%b %Y} print") for x in infl)
    curve_row = text_row("2s10s curve", f"{c2s10s:+.0f} bp", "", sub=br.curve_note(cv)) if c2s10s is not None else ""
    sector_html = ""
    if sectors:
        chips = "".join(f"<span class='chip' style='background:{(config.UP_COLOR if p >= 0 else config.DOWN_COLOR)}"
                        f"{format(min(int(abs(p) * 40) + 25, 99), '02d')};'>{n} {round(p, 1) + 0.0:+.1f}%</span>" for _, n, p in sectors)
        sector_html = f"<div class='chips'>{chips}</div>"
    layout = [
        [("Inflation & rates", infl_rows + desk_body("Rates") + curve_row), ("FX", desk_body("FX")),
         ("US equities", desk_body("US equities"))],
        [("Commodities", desk_body("Commodities")), ("Asia (latest close)", desk_body("Asia")),
         ("Europe", desk_body("Europe"))],
        [("Credit", desk_body("Credit")), ("Volatility & crypto", desk_body("Volatility")),
         ("US sectors", sector_html or "<div class='muted'>No data.</div>")],
    ]
    for row in layout:
        cols = st.columns(3)
        for col, (title, body) in zip(cols, row):
            col.markdown(card(title, body), unsafe_allow_html=True)
    st.caption("Changes are vs. the prior close. Each row shows its own date, and faded rows are from an earlier session. Yields/spreads in bp, vol in points, "
               "everything else in %. 2Y/10Y use CME yield futures when Yahoo has them; otherwise the 2Y is FRED's "
               "end-of-day yield, one day behind, and the 10Y is ^TNX. Credit spreads and the breakeven marked "
               "(est.) are estimates from ETF moves since FRED's last official print; CPI is monthly. "
               "Sparklines show ~1 month.")
    tip("Read the desks left to right as one story: rates set the tone (2Y = Fed, 10Y = growth/inflation), the dollar transmits it, and equities/commodities react. If they disagree, one market is wrong - that's where trades come from.")

    _step(7)
    _trade_idea(demo)

    # --- read-aloud script
    brief_txt = br.script([p for p in picks if not p.empty], movers, quotes, infl, tone, events, sectors, b_fred.data or {})
    with st.expander("Read-aloud briefing script", expanded=False):
        st.markdown(brief_txt.replace("\n", "  \n"))
        st.download_button("Download briefing (.txt)", brief_txt, file_name=f"briefing_{now_et:%Y-%m-%d}.txt")
    if b_warn:
        with st.expander(f"{len(set(b_warn))} briefing data warning(s)"):
            show_warnings(b_warn)
