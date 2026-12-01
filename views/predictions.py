"""Prediction markets (Kalshi) vs what fed funds futures imply."""
from __future__ import annotations

from ui import *  # noqa: F401,F403
import pipeline
from analytics import predictions as pr


def _bars(g: pd.DataFrame) -> str:
    rows = ""
    for _, r in g.iterrows():
        p = r["prob"] if np.isfinite(r["prob"]) else 0
        col = BULL if p >= 0.5 else INFO
        spread = (r["yes_ask"] - r["yes_bid"]) * 100 if np.isfinite(r["yes_ask"]) and np.isfinite(r["yes_bid"]) else np.nan
        sub = f"bid {r['yes_bid']:.2f} / ask {r['yes_ask']:.2f}" if np.isfinite(spread) else ""
        rows += (f"<div class='prob'><div>{r['outcome']}<div class='muted' style='font-size:.7rem'>{sub}"
                 f"{' · vol ' + format(r['volume'], ',.0f') if np.isfinite(r['volume']) else ''}</div></div>"
                 f"<div class='track'><div class='fill' style='width:{p * 100:.0f}%;background:{col}'></div></div>"
                 f"<div style='text-align:right;font-weight:700'>{p * 100:.0f}%</div></div>")
    return rows


def render(demo: bool, embedded: bool = False) -> None:
    if not embedded:
      page_header("Prediction Markets", "Real-money odds from Kalshi (a CFTC-regulated exchange) on the Fed, inflation "
                "and jobs, compared with what fed funds futures imply. Price of a YES contract ≈ probability.", demo)
    explain("predictions")
    res = dl.fetch_kalshi(tuple(config.KALSHI_SERIES), demo=demo)
    warns = list(res.warnings)
    df = res.data
    if df is None or df.empty:
        st.error("Kalshi markets unavailable right now.")
        show_warnings(warns)
        return

    # --- Fed decision: Kalshi vs futures
    st.subheader("Next Fed decision: two markets, one question")
    dec = pr.events(df, "KXFEDDECISION")
    path, effr, w = pipeline.fed_path(demo)
    warns += w
    a, b = st.columns([1.3, 1])
    with a:
        if dec:
            g = dec[0]
            ct = g["close_time"].min()
            st.markdown(card(f"Kalshi · {g['event'].iloc[0]} · closes {ct:%b %d}", _bars(g)), unsafe_allow_html=True)
        else:
            st.info("No open Fed-decision market on Kalshi.")
    with b:
        items = []
        if dec:
            k = pr.fed_decision(dec[0])
            top = max(k, key=k.get)
            items.append(kpi("Kalshi says", f"{top.title()} {k[top] * 100:.0f}%",
                             f"cut {k['cut'] * 100:.0f}% · hold {k['hold'] * 100:.0f}% · hike {k['hike'] * 100:.0f}%"))
        if not path.empty:
            m = path.iloc[0]
            fut = {"cut": m["prob_move"] if m["direction"] == "cut" else 0,
                   "hike": m["prob_move"] if m["direction"] == "hike" else 0}
            fut["hold"] = 100 - fut["cut"] - fut["hike"]
            top_f = max(fut, key=fut.get)
            items.append(kpi(f"Futures say ({m['meeting']:%b %d})", f"{top_f.title()} {fut[top_f]:.0f}%",
                             f"implied rate {m['implied_rate']:.2f}% · EFFR {effr:.2f}%"))
            if dec:
                gap = k["cut"] * 100 - fut["cut"]
                items.append(kpi("Gap (cut odds)", f"{gap:+.0f} pts", "Kalshi minus futures",
                                 STATUS["warning"] if abs(gap) >= 10 else ""))
        kpi_row(items, 1)
    tip("A 10+ point gap between Kalshi and futures is unusual - check which one moved last and why. Futures odds here "
        "assume 25bp steps (CME FedWatch method).")

    # --- Ladders
    st.subheader("Data releases & rate path")
    for sr in ("KXFED", "KXCPIYOY", "KXPAYROLLS", "KXU3", "KXGDP", "KXRATECUTCOUNT"):
        evs = pr.events(df, sr)
        if not evs:
            continue
        cols = st.columns(min(len(evs[:3]), 3))
        for col, g in zip(cols, evs[:3]):
            med = pr.implied_median(g)
            unit = "%" if sr in ("KXFED", "KXCPIYOY", "KXU3", "KXGDP") else "K" if sr == "KXPAYROLLS" else ""
            head = f"{config.KALSHI_SERIES.get(sr, sr)} · {g['event'].iloc[0]}"
            extra = (f"<div style='margin-top:6px'>{pill(f'Market median ≈ {med:.2f}{unit}', INFO)}</div>"
                     if med is not None else "")
            col.markdown(card(head, _bars(g) + extra), unsafe_allow_html=True)
    tip("Ladders read like a probability distribution: 'Above 3.0%: 48%' means the market thinks it's slightly more "
        "likely the print comes in at or below 3.0%. The median is where the odds cross 50%.")
    if warns:
        with st.expander("Data warnings"):
            show_warnings(warns)
