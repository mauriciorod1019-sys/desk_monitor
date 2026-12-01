"""Floating audio-tour player, injected into the app page (like the click-to-explain inspector).

It lives on the parent document, so it survives page switches and reruns. For each step it: opens the right page
(switching to Study Mode if needed), clicks the right tab, finds and highlights the element, scrolls to it, and
reads the line aloud with the browser's built-in voice (speechSynthesis - on a Mac that's the system voices).
"""
from __future__ import annotations

import json

import streamlit.components.v1 as components

import tour

JS = r"""
(function () {
  const W = window, D = document;
  W.__MT_TOUR_EPS = __EPS__;
  const ON = __ON__;
  const S = W.__MT_TOUR || (W.__MT_TOUR = {ep: 0, i: 0, playing: false, rate: 1.0, auto: true, token: 0,
                                           min: false, hl: null, hlStep: null});
  if (!S.loaded) {
    S.loaded = true;
    try { const o = JSON.parse(W.localStorage.getItem('mt_tour') || '{}');
          if (o.ep !== undefined) { S.ep = o.ep; S.i = o.i || 0; S.rate = o.rate || 1.0; } } catch (e) {}
  }
  const EPS = () => W.__MT_TOUR_EPS;
  const save = () => { try { W.localStorage.setItem('mt_tour', JSON.stringify({ep: S.ep, i: S.i, rate: S.rate})); } catch (e) {} };
  const clean = s => (s || '').replace(/\s+/g, ' ').trim();
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const vis = e => e && e.getClientRects().length > 0;
  const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

  // ------------------------------------------------------------------ styles + DOM (created once)
  if (!D.getElementById('mt-tour-css')) {
    const st = D.createElement('style'); st.id = 'mt-tour-css';
    st.textContent = `
      #mt-tour{position:fixed;right:18px;bottom:18px;width:380px;z-index:100000;background:#161615;color:#e8e6e1;
        border:1px solid #3a3a37;border-radius:14px;box-shadow:0 12px 40px rgba(0,0,0,.55);font:13px/1.45 -apple-system,
        "Segoe UI",sans-serif;padding:12px 14px}
      #mt-tour .hd{display:flex;align-items:center;gap:8px;margin-bottom:8px}
      #mt-tour .hd b{font-size:13px;letter-spacing:.04em;flex:1}
      #mt-tour select{background:#222220;color:#e8e6e1;border:1px solid #3a3a37;border-radius:6px;padding:3px 4px;font-size:12px}
      #mt-tour .ep{width:100%;margin-bottom:8px}
      #mt-tour .cap{min-height:66px;max-height:150px;overflow:auto;font-size:14px;line-height:1.5;color:#f2f0eb}
      #mt-tour .where{font-size:11px;color:#8a8984;margin:6px 0 4px}
      #mt-tour .bar{height:4px;background:#2b2b29;border-radius:3px;overflow:hidden;margin:6px 0 10px}
      #mt-tour .bar i{display:block;height:100%;background:#3987e5;width:0}
      #mt-tour .ctl{display:flex;align-items:center;gap:6px}
      #mt-tour button{background:#222220;color:#e8e6e1;border:1px solid #3a3a37;border-radius:8px;padding:5px 10px;
        cursor:pointer;font-size:14px}
      #mt-tour button.play{background:#3987e5;border-color:#3987e5;color:#fff;min-width:64px}
      #mt-tour .x{background:none;border:none;font-size:16px;color:#8a8984;padding:0 4px}
      #mt-tour label{font-size:11px;color:#8a8984;display:flex;align-items:center;gap:4px;margin-left:auto}
      #mt-tour-pill{position:fixed;right:18px;bottom:18px;z-index:100000;background:#3987e5;color:#fff;border-radius:20px;
        padding:8px 14px;font:600 13px -apple-system,sans-serif;cursor:pointer;box-shadow:0 6px 20px rgba(0,0,0,.4)}
      .mt-tour-hl{outline:3px solid #f5c542 !important;outline-offset:4px;border-radius:8px;
        box-shadow:0 0 0 9999px rgba(0,0,0,.28), 0 0 24px rgba(245,197,66,.55) !important;transition:outline .2s}`;
    D.head.appendChild(st);
  }
  let box = D.getElementById('mt-tour'), pill = D.getElementById('mt-tour-pill');
  if (!box) {
    box = D.createElement('div'); box.id = 'mt-tour';
    box.innerHTML = `<div class="hd"><b>🎧 AUDIO TOUR</b><span class="cnt"></span>
        <button class="x" title="Minimize">–</button></div>
      <select class="ep"></select>
      <div class="cap"></div><div class="where"></div><div class="bar"><i></i></div>
      <div class="ctl"><button class="prev" title="Previous step">⏮</button>
        <button class="play">▶ Play</button><button class="next" title="Next step">⏭</button>
        <button class="again" title="Replay this step">↻</button>
        <label>Speed <select class="rate"><option>0.8</option><option selected>1.0</option><option>1.15</option>
          <option>1.3</option><option>1.5</option></select></label></div>`;
    D.body.appendChild(box);
    pill = D.createElement('div'); pill.id = 'mt-tour-pill'; pill.textContent = '🎧 Tour'; D.body.appendChild(pill);
    const A = () => W.__MT_TOUR_API;
    box.querySelector('.play').onclick = () => A().toggle();
    box.querySelector('.next').onclick = () => A().step(+1);
    box.querySelector('.prev').onclick = () => A().step(-1);
    box.querySelector('.again').onclick = () => A().go(S.ep, S.i, true);
    box.querySelector('.x').onclick = () => { S.min = true; A().stop(); A().paint(); };
    pill.onclick = () => { S.min = false; A().paint(); };
    box.querySelector('.ep').onchange = e => A().go(+e.target.value, 0, S.playing);
    box.querySelector('.rate').onchange = e => { S.rate = +e.target.value; save(); };
  }

  // ------------------------------------------------------------------ navigation helpers
  const main = () => D.querySelector('[data-testid="stMain"]') || D.body;
  const side = () => D.querySelector('[data-testid="stSidebar"]') || D.body;
  const curSlug = () => (W.location.pathname.replace(/\/+$/, '').split('/').pop() || '').toLowerCase() || 'briefing';
  function navLink(slug) {
    const links = [...D.querySelectorAll('[data-testid="stSidebarNav"] a, [data-testid="stSidebar"] a[href]')];
    return links.find(a => { try { const p = new URL(a.href, W.location.href).pathname.replace(/\/+$/, '');
      const seg = (p.split('/').pop() || '').toLowerCase(); return seg === slug || (slug === 'briefing' && seg === ''); }
      catch (e) { return false; } });
  }
  function clickText(scope, text) {
    const el = [...scope.querySelectorAll('label, p, span')].find(e => vis(e) && clean(e.innerText) === text);
    if (el) { (el.closest('label') || el).click(); return true; } return false;
  }
  async function goPage(slug, tok) {
    if (curSlug() === slug) return true;
    let a = navLink(slug);
    if (!a && ['today', 'plan', 'interview', 'learn'].includes(slug)) {     // prep pages live in Study Mode
      clickText(side(), 'Study Mode');
      for (let k = 0; k < 40 && !a; k++) { await sleep(250); if (tok !== S.token) return false; a = navLink(slug); }
    }
    if (!a) return false;
    const h0 = clean((main().querySelector('h1') || {}).innerText);
    a.click();
    for (let k = 0; k < 80; k++) {                                         // wait for the new page to render
      await sleep(250); if (tok !== S.token) return false;
      const h = main().querySelector('h1');
      if (curSlug() === slug && h && clean(h.innerText) !== h0) { await sleep(600); return true; }
    }
    return curSlug() === slug;
  }
  async function goTab(label, tok) {
    if (!label) return true;
    const want = label.toLowerCase();
    for (let k = 0; k < 24; k++) {
      const t = [...main().querySelectorAll('[role="tab"]')].find(x => vis(x) && clean(x.innerText).toLowerCase().includes(want));
      if (t) { if (t.getAttribute('aria-selected') !== 'true') { t.click(); await sleep(900); } return true; }
      await sleep(250); if (tok !== S.token) return false;
    }
    return false;
  }
  const SEL = 'h1,h2,h3,h4,h5,.k,.pl,.desk-h,[role="tab"],summary,label,p,span,button,text,.gtitle';
  const BOX = '.pitch,.kpi,.bcard,.opp,.hero > div,[data-testid="stMetric"],[data-testid="stExpander"],[data-testid="stPlotlyChart"],' +
              '[role="tab"],[data-testid="stHeading"],[data-testid="stCheckbox"],[data-testid="stRadio"],' +
              '[data-testid="stToggle"],[data-testid="stCheckbox"],button,[data-testid="stTextInput"],[data-testid="stSelectbox"]';
  function inActiveTab(e) {                                                // ignore elements in hidden tab panels
    const p = e.closest('[role="tabpanel"]'); return !p || vis(p);
  }
  function locate(step) {
    const scope = step.where === 'sidebar' ? side() : main();
    if (!step.find) return scope.querySelector('h1') || null;
    if (step.find.startsWith('css:')) return [...scope.querySelectorAll(step.find.slice(4))].find(vis) || null;
    for (const alt of step.find.split('|')) {
      const needle = alt.toLowerCase();
      let best = null, bl = 1e9;
      for (const e of scope.querySelectorAll(SEL)) {
        if (e.closest('#mt-tour') || !vis(e) || !inActiveTab(e)) continue;
        const t = clean(e.innerText !== undefined ? e.innerText : e.textContent);
        if (t && t.toLowerCase().includes(needle) && t.length < bl) { best = e; bl = t.length; }
      }
      if (best) return best.closest(BOX) || best;
    }
    return null;
  }
  function highlight(el, scroll) {
    D.querySelectorAll('.mt-tour-hl').forEach(e => { if (e !== el) e.classList.remove('mt-tour-hl'); });
    if (!el) return;
    el.classList.add('mt-tour-hl'); S.hl = el;
    if (scroll) el.scrollIntoView({behavior: 'smooth', block: 'center'});
  }

  // ------------------------------------------------------------------ speech
  function voice() {
    const vs = (W.speechSynthesis && W.speechSynthesis.getVoices()) || [];
    const pref = ['Samantha', 'Ava', 'Allison', 'Alex', 'Google US English', 'Microsoft Aria', 'Daniel'];
    for (const n of pref) { const v = vs.find(x => x.name.includes(n) && x.lang.startsWith('en')); if (v) return v; }
    return vs.find(x => x.lang === 'en-US') || vs.find(x => x.lang.startsWith('en')) || null;
  }
  function speak(text, tok, done) {
    if (!W.speechSynthesis) { setTimeout(done, 4000); return; }
    W.speechSynthesis.cancel();
    const parts = (text.match(/[^.!?]+[.!?]+["')\]]*|[^.!?]+$/g) || [text]).map(clean).filter(Boolean);
    const v = voice(); let k = 0;
    const one = () => {
      if (tok !== S.token || !S.playing) return;
      if (k >= parts.length) { done(); return; }
      const u = new SpeechSynthesisUtterance(parts[k++]); u.rate = S.rate; u.pitch = 1.0; if (v) u.voice = v;
      u.onend = () => setTimeout(one, 120); u.onerror = () => setTimeout(one, 120);
      W.speechSynthesis.speak(u);
    };
    one();
  }

  // ------------------------------------------------------------------ player logic
  function paint() {
    box.style.display = ON && !S.min ? 'block' : 'none';
    pill.style.display = ON && S.min ? 'block' : 'none';
    const eps = EPS(), ep = eps[S.ep] || eps[0], st = ep.steps[S.i] || ep.steps[0];
    const sel = box.querySelector('.ep');
    if (sel.options.length !== eps.length) sel.innerHTML = eps.map((e, k) => `<option value="${k}">${esc(e.title)}</option>`).join('');
    sel.value = String(S.ep);
    const rs = box.querySelector('.rate'), ro = [...rs.options].find(o => +o.value === S.rate);
    rs.value = ro ? ro.value : '1.0';
    box.querySelector('.cap').textContent = st.say;
    box.querySelector('.where').textContent = `${ep.title.replace(/^\d+ · /, '')} · step ${S.i + 1} of ${ep.steps.length}`
      + (st.tab ? ` · tab: ${st.tab}` : '');
    const tot = eps.reduce((a, e) => a + e.steps.length, 0);
    const done = eps.slice(0, S.ep).reduce((a, e) => a + e.steps.length, 0) + S.i;
    box.querySelector('.bar i').style.width = (100 * done / Math.max(tot - 1, 1)) + '%';
    box.querySelector('.cnt').textContent = `${done + 1}/${tot}`;
    box.querySelector('.play').textContent = S.playing ? '❚❚ Pause' : '▶ Play';
  }
  async function go(ep, i, play) {
    const eps = EPS();
    if (ep < 0 || ep >= eps.length) return;
    S.ep = ep; S.i = Math.max(0, Math.min(i, eps[ep].steps.length - 1)); save();
    const tok = ++S.token; S.playing = !!play;
    if (W.speechSynthesis) W.speechSynthesis.cancel();
    paint();
    const step = eps[S.ep].steps[S.i];
    S.hlStep = step;
    const okPage = await goPage(step.page, tok); if (tok !== S.token) return;
    if (okPage) { await goTab(step.tab, tok); if (tok !== S.token) return; }
    let el = null;
    for (let k = 0; k < 16 && !el; k++) { el = locate(step); if (!el) await sleep(250); if (tok !== S.token) return; }
    highlight(el, true);
    if (S.playing) speak(step.say, tok, () => { if (tok === S.token && S.playing && S.auto) setTimeout(() => step1(+1, tok), 650); });
  }
  function step1(d, tok) {
    if (tok !== undefined && tok !== S.token) return;
    const eps = EPS(); let ep = S.ep, i = S.i + d;
    if (i >= eps[ep].steps.length) { ep++; i = 0; }
    if (i < 0) { ep--; if (ep < 0) { ep = 0; i = 0; } else i = eps[ep].steps.length - 1; }
    if (ep >= eps.length) { S.playing = false; paint(); return; }
    go(ep, i, S.playing);
  }
  function stop() { S.playing = false; S.token++; if (W.speechSynthesis) W.speechSynthesis.cancel(); paint(); }
  W.__MT_TOUR_API = {go, paint, stop, locate,
    step: d => step1(d),
    toggle: () => { if (S.playing) stop(); else go(S.ep, S.i, true); },
    // for automated checks: open a step without speaking and report what was highlighted
    check: async (ep, i) => { await go(ep, i, false); const el = S.hl && S.hl.isConnected && S.hl.classList.contains('mt-tour-hl') ? S.hl : null;
                              return el ? clean(el.innerText || el.textContent).slice(0, 60) || el.tagName : null; }};
  if (!ON) { if (S.playing) stop(); highlight(null); D.querySelectorAll('.mt-tour-hl').forEach(e => e.classList.remove('mt-tour-hl')); }
  if (!S.keepHl) {                                                     // re-apply the highlight after reruns
    S.keepHl = setInterval(() => {
      if (!W.__MT_TOUR_ON_NOW || !S.hlStep) return;
      if (!S.hl || !S.hl.isConnected) { const el = W.__MT_TOUR_API.locate(S.hlStep); if (el) highlight(el, false); }
    }, 1200);
  }
  W.__MT_TOUR_ON_NOW = ON;
  paint();
})();
"""


def mount(on: bool) -> None:
    code = JS.replace("__EPS__", json.dumps(tour.EPISODES)).replace("__ON__", "true" if on else "false")
    payload = json.dumps(code).replace("</", "<\\/")
    components.html(f"""<script>
      const P = window.parent.document;
      const old = P.getElementById('mt-tour-js'); if (old) old.remove();
      const s = P.createElement('script'); s.id = 'mt-tour-js'; s.textContent = {payload};
      P.head.appendChild(s);
    </script>""", height=0)
