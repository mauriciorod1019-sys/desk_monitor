"""Trade Ideas: the engine's current setups pitched as institutional trade ideas, open trades, and your own calls."""
from __future__ import annotations

from ui import *  # noqa: F401,F403
import pipeline
from analytics import journal as jr


def render(demo: bool) -> None:
    page_header("Trade Ideas", "Institutional-style trade ideas from the signal engine: each one has a catalyst, a variant "
                "view, how to express it, entry / target / invalidation and the key cross-asset risk. The engine "
                "combines trend, momentum, seasonality, CFTC positioning, carry and currency strength; every idea above "
                "the confidence threshold is logged and scored on the Performance page - wins and losses alike.", demo)
    explain("opportunities")
    sigs, daily, warns = pipeline.signals(demo)
    added = pipeline.sync_journal(demo, sigs, daily)
    if added:
        st.toast(f"Logged {added} new opportunit{'y' if added == 1 else 'ies'} to the journal")
    log = jr.load(demo)
    open_engine = log[(log["status"] == "open") & (log["source"] == "engine")]

    if sigs:
        best = sigs[0]
        st.markdown(f"<div style='font-size:.72rem;letter-spacing:.1em;color:{config.TEXT_MUTED}'>⚡ TOP TRADE IDEA</div>",
                    unsafe_allow_html=True)
        st.markdown(opp_card(best), unsafe_allow_html=True)

    a, b = st.columns([1.5, 1])
    with a:
        thr = config.SIGNAL_MIN_CONFIDENCE
        show_all = st.toggle(f"Show signals below {thr} confidence", value=False, key="opp_all")
        for s in sigs[1:]:
            if s.confidence < thr and not show_all:
                continue
            is_open = s.asset in set(open_engine["asset"])
            st.markdown(opp_card(s, status=pill("TRACKING", INFO) if is_open else ""), unsafe_allow_html=True)
    with b:
        mtm = jr.mark_to_market(log, daily)
        rows = ""
        for _, t in log[log["status"] == "open"].sort_values("opened", ascending=False).iterrows():
            r = mtm.get(t["id"], np.nan)
            cls = "up" if r >= 0 else "dn"
            dec = 4 if t["entry"] < 10 else 2
            rows += (f"<div class='brow' style='grid-template-columns:minmax(0,1.3fr) minmax(0,1fr) minmax(0,.8fr)'>"
                     f"<span><b>{t['asset']}</b> {'▲' if t['direction'] == 'LONG' else '▼'} {t['direction']}"
                     f"<span class='sub'>{t['source']} · since {pd.Timestamp(t['opened']):%b %d}</span></span>"
                     f"<span class='lvl'>{t['entry']:,.{dec}f}<span class='sub'>entry</span></span>"
                     f"<span class='chg {cls}'>{r:+.2f}R<span class='sub'>open P&L</span></span></div>")
        st.markdown(card("Open trades (marked to latest close)", rows or "<div class='muted'>None open.</div>"),
                    unsafe_allow_html=True)

        with st.form("my_call", clear_on_submit=True):
            st.markdown("**Log my own call** - scored exactly like the engine's")
            asset = st.text_input("Yahoo ticker", "EURUSD=X", help="e.g. EURUSD=X, GC=F, ES=F, AAPL")
            c1, c2 = st.columns(2)
            direction = c1.radio("Direction", ["LONG", "SHORT"], horizontal=True)
            conf = c2.slider("Conviction", 50, 100, 70)
            c3, c4, c5 = st.columns(3)
            entry = c3.number_input("Entry", value=0.0, format="%.4f", help="0 = use latest close")
            stop = c4.number_input("Stop", value=0.0, format="%.4f", help="0 = 1.5 ATR")
            target = c5.number_input("Target", value=0.0, format="%.4f", help="0 = 3 ATR (2R)")
            thesis = st.text_area("Thesis", placeholder="Why, what would prove me wrong")
            if st.form_submit_button("Log call", type="primary"):
                res = dl.fetch_daily_ohlcv((asset.strip().upper(),), demo=demo)
                d = (res.data or {}).get(asset.strip().upper())
                if d is None or d.empty:
                    st.error(f"No price data for {asset}.")
                else:
                    from analytics.signals import atr
                    px, a_ = float(d["Close"].iloc[-1]), atr(d)
                    e = entry or px
                    lng = direction == "LONG"
                    s_ = stop or (e - config.STOP_ATR * a_ if lng else e + config.STOP_ATR * a_)
                    t_ = target or (e + config.TARGET_ATR * a_ if lng else e - config.TARGET_ATR * a_)
                    if (lng and not (s_ < e < t_)) or (not lng and not (t_ < e < s_)):
                        st.error("For a long, stop < entry < target (reverse for a short).")
                    else:
                        jr.add(demo, {"source": "manual", "asset": asset.strip().upper().replace("=X", ""),
                                      "ticker": asset.strip().upper(), "direction": direction, "confidence": conf,
                                      "entry": e, "stop": s_, "target": t_, "opened": d.index[-1], "rationale": thesis})
                        st.success("Logged. It will be scored against daily highs/lows.")
    if warns:
        with st.expander(f"{len(set(warns))} data warning(s)"):
            show_warnings(warns)
