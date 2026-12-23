"""Events: market-moving headline feed + economic calendar + central-bank meetings."""
from __future__ import annotations

from ui import *  # noqa: F401,F403
import pipeline
from analytics import briefing as br
from analytics import econ_calendar as ec
from analytics import narrative as nar

FEED_TICKERS = ("^GSPC", "ES=F", "NQ=F", "^TNX", "DX-Y.NYB", "EURUSD=X", "USDJPY=X", "GBPUSD=X", "AUDUSD=X", "GC=F",
                "CL=F", "HG=F", "BTC-USD", "^GDAXI", "^N225", "XBI", "NVDA", "AAPL")


def _feed(demo: bool):
    res = dl.fetch_feed(FEED_TICKERS, 80, demo=demo)
    items = res.data or []
    for h in items:
        h["tags"] = nar.tag_headline(h)
    return items, res.warnings


def _fmt(v: float) -> str:
    if not np.isfinite(v):
        return "-"
    return f"{v / 1e3:,.0f}K" if abs(v) >= 1e3 else f"{v:,.2f}".rstrip("0").rstrip(".")


def key_releases(sc: pd.DataFrame, now: pd.Timestamp) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(latest results, next up) for the main economies' releases; Yahoo lists hundreds of minor ones a week."""
    k = sc[sc["region"].isin(config.SURPRISE_REGION_CCY) & sc["event"].str.contains(config.CALENDAR_KEY, case=False, na=False)]
    return (k[k["actual"].notna()].sort_values("time", ascending=False, kind="stable").head(12),
            k[k["actual"].isna() & (k["time"] >= now)].sort_values("time", kind="stable").head(12))


def release_text(r) -> str:
    """'4.9 vs 4.8' against the forecast, or '4.9, prior 4.6' when there is no forecast. Never passes prior off as expected."""
    a, e, l = r["actual"], r["expected"], r["last"]
    if np.isfinite(a):
        return f"{_fmt(a)} vs {_fmt(e)}" if np.isfinite(e) else f"{_fmt(a)}, prior {_fmt(l)}" if np.isfinite(l) else _fmt(a)
    return f"exp {_fmt(e)}" if np.isfinite(e) else f"prior {_fmt(l)}" if np.isfinite(l) else ""


def _surprise_strip(demo: bool) -> None:
    sc, idx, _ = pipeline.surprises(demo)
    if idx.empty:
        return
    items = [kpi(f"{r['region']} surprises", f"{r['score']:+.2f}", f"{r['beats']} above / {r['misses']} below "
                 f"consensus · {r['n']} releases", BULL if r["score"] > 0.15 else BEAR if r["score"] < -0.15 else "")
             for _, r in idx.head(6).iterrows()]
    kpi_row(items, len(items))
    tip("Surprise score: actual vs the economists' consensus (from Yahoo Finance's calendar). +1 = far better than "
        "expected (good news for that currency), -1 = far worse. The regional score is weighted by market impact - "
        "CPI and payrolls count ~3x a minor survey. "
        "Inflation counts 'hotter' as + because it makes the central bank more hawkish. This feeds the Trade Ideas engine.")


def _earnings(demo: bool, warns: list) -> None:
    er = dl.fetch_earnings_calendar(14, demo=demo)
    warns += er.warnings
    if er.data is None or not len(er.data):
        return
    df = er.data.copy()
    tcol = next((c for c in df.columns if "date" in c.lower() or "time" in c.lower()), None)
    keep = [c for c in ["Symbol", "Company", tcol, "EPS Estimate", "Reported EPS", "Surprise(%)", "Marketcap"]
            if c and c in df.columns]
    df = df[keep]
    if tcol:
        df[tcol] = pd.to_datetime(df[tcol], errors="coerce")
        df = df.sort_values(tcol)
        df[tcol] = df[tcol].dt.strftime("%a %b %d")
    st.subheader("Earnings · most active names, next two weeks")
    st.dataframe(df, hide_index=True, height=320, **WIDE,
                 column_config={"Surprise(%)": st.column_config.NumberColumn("EPS surprise %", format="%+.1f%%"),
                                "EPS Estimate": st.column_config.NumberColumn(format="%.2f"),
                                "Reported EPS": st.column_config.NumberColumn(format="%.2f")})
    tip("EPS surprise = reported ÷ estimate - 1. Stocks often fall on a beat when guidance is weak - always read the "
        "outlook, not just the headline number.")


def render(demo: bool, embedded: bool = False) -> None:
    if not embedded:
      page_header("Events", "Real-time feed of headlines likely to move markets, tagged by the assets they touch, next to "
                "the economic calendar (with surprise scores), earnings and upcoming central-bank decisions.", demo)
    explain("events") if not embedded else tip("Catalysts: what could move markets next - headlines tagged by asset, the "
        "calendar scored against economist consensus, earnings and central-bank dates.")
    _surprise_strip(demo)
    items, warns = _feed(demo)
    all_tags = sorted({t for h in items for t in h["tags"]})
    a, b = st.columns([2.2, 1])
    with a:
        pick = st.multiselect("Filter by asset", all_tags, default=[], key="ev_tags", placeholder="All assets")
        shown = [h for h in items if not pick or set(pick) & set(h["tags"])]
        rows = ""
        for h in shown[:60]:
            t = pd.Timestamp(h["time"]).tz_convert("America/New_York") if pd.notna(h["time"]) else None
            tm = f"{t:%H:%M}<br><span style='font-size:.7rem'>{t:%b %d}</span>" if t is not None else ""
            title = f"<a href='{h['link']}' target='_blank'>{h['title']}</a>" if h.get("link") else h["title"]
            tags = "".join(f"<span class='tag' style='background:#2a78d622;color:#86b6ef'>{x}</span>" for x in h["tags"])
            rows += (f"<div class='feed'><div class='tm'>{tm}</div><div>{title}<div style='font-size:.72rem' class='muted'>"
                     f"{h.get('publisher', '')} · {ago(h.get('time'))}</div><div>{tags}</div></div></div>")
        st.markdown(card(f"Live feed · {len(shown)} headlines", rows or "<div class='muted'>No headlines.</div>"),
                    unsafe_allow_html=True)
    with b:
        sc, _, w = pipeline.surprises(demo)
        warns += w
        if len(sc):
            rel, nxt = key_releases(sc, ec.now_et())
            has_exp = rel["expected"].notna().any()
            for title, part in (("Recent releases vs consensus" if has_exp else "Recent releases vs prior reading", rel),
                                ("Coming up", nxt)):
                rows = ""
                for _, r in part.iterrows():
                    v = r["verdict"]
                    col = {"Beat": BULL, "Hotter": BULL, "Miss": BEAR, "Cooler": BEAR}.get(v, "#8a8984")
                    res = release_text(r)
                    when = f"{pd.Timestamp(r['time']):%a %b %d %H:%M}" if pd.notna(r["time"]) else ""
                    rows += (f"<div class='crow'><div>{r['event']}<span class='sub'>{r['region']} · {when}</span></div>"
                             f"<div class='v'>{res}</div><div>{pill(v, col) if v else ''}</div></div>")
                st.markdown(card(title, rows or "<div class='muted'>None.</div>"), unsafe_allow_html=True)
        cb, _ = pipeline.cb_table(demo)
        rows = ""
        ev = [(r["next"], f"{r['code']} rate decision", f"{r['rate']:.2f}%") for _, r in cb.iterrows()]
        cal = dl.fetch_announced_events(demo=demo)
        warns += cal.warnings + ec.coverage_warnings()
        today = ec.now_et().normalize()
        ev += [(e["date"], e["event"], e["time"] + " ET") for e in br.next_events(n=9, extras=cal.data)]
        for d, name, extra in sorted([e for e in ev if e[0] >= today])[:10]:
            rows += (f"<div class='crow'><div>{name}<span class='sub'>{d:%A} · in {(d - today).days}d</span></div>"
                     f"<div class='v'>{d:%b %d}</div><div class='muted' style='text-align:right'>{extra}</div></div>")
        st.markdown(card("Central banks & US data", rows), unsafe_allow_html=True)
    _earnings(demo, warns)
    if warns:
        with st.expander(f"{len(set(warns))} data warning(s)"):
            show_warnings(warns)
