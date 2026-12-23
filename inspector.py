"""Click-to-explain inspector.

Hold Option (Alt) - or turn on Explain mode in the sidebar - and every explainable element gets outlined.
Click one and a popover explains: 1) exactly what you clicked, 2) why it matters on this page, 3) anything else
worth noting, plus related terms you can jump to. Esc or click outside to close.

Streamlit has no native hook for this, so we inject one small script into the app page (via a zero-height
components iframe, which shares the app's origin). The knowledge base lives in inspector_kb.py.
"""
from __future__ import annotations

import json

import streamlit.components.v1 as components

import learn
from inspector_kb import E as KB
from inspector_numbers import N as NUMS, QUOTES

PAGE_NAMES = {"briefing": "Morning Briefing", "events": "Events", "worldmap": "World Map", "pilot": "Macro Pilot",
              "rates": "Interest Rates", "indicators": "Indicators", "nowcasts": "Nowcasts & Stress",
              "predictions": "Prediction Markets", "seasonality": "Seasonality", "bonds": "Bonds",
              "fx": "Currency Strength", "cot": "COT Positioning", "roc": "Trend Reset (ROC)",
              "desk": "Vol · Regime · Execution", "opportunities": "Trade Ideas", "technicals": "Technicals & Seasonality", "performance": "Performance", "ideas": "Idea Lab",
              "learn": "Learn & Glossary", "today": "Today", "plan": "Game Plan", "interview": "Interview Prep"}
URL_TO_SLUG = {"map": "worldmap", "": "briefing"}
# merged pages: the tab you clicked inside decides which page's explanations apply
TAB_TO_SLUG = {"Morning read": "briefing", "Catalysts & calendar": "events", "Trend Reset (ROC)": "roc",
               "Seasonality": "seasonality", "Central banks & futures": "rates", "Prediction markets": "predictions",
               "Strength matrix": "fx", "World map": "worldmap"}

JS = r"""
(function () {
  const W = window, D = document;
  W.__MT_NUMS = __NUMS__; W.__MT_QUOTES = __QUOTES__;
  W.__MT_KB = __KB__; W.__MT_PAGES = __PAGES__; W.__MT_URL = __URL__; W.__MT_TABS = __TABS__; W.__MT_MODE = __MODE__;
  if (W.__MT_INSPECTOR) { W.__MT_SYNC && W.__MT_SYNC(); return; }
  W.__MT_INSPECTOR = true;

  const css = D.createElement('style');
  css.textContent = `
    body.mt-on .mt-hl {outline:2px dashed #86b6ef !important; outline-offset:2px; cursor:help !important; border-radius:6px;}
    body.mt-on [data-testid="stMain"] * {cursor:help !important;}
    #mt-pop {position:fixed; z-index:1000000; width:400px; max-height:70vh; overflow:auto; background:#17181b;
      border:1px solid #2a78d6; border-radius:12px; box-shadow:0 12px 40px rgba(0,0,0,.6); padding:14px 16px 12px;
      font-family:"Source Sans Pro",sans-serif; color:#e9e8e4; font-size:14px; line-height:1.45;}
    #mt-pop h5 {margin:0 0 2px; font-size:16px; color:#fff;} #mt-pop .clk {color:#9d9c95; font-size:12px; margin-bottom:8px;
      font-family:ui-monospace,Menlo,monospace; word-break:break-word;}
    #mt-pop .sec {margin-top:9px;} #mt-pop .lab {font-size:10.5px; letter-spacing:.09em; text-transform:uppercase;
      color:#86b6ef; font-weight:700; margin-bottom:2px;}
    #mt-pop .gen {color:#b5b4ad; font-size:13px; margin-top:3px;}
    #mt-pop .chips {margin-top:10px;} #mt-pop .chip {display:inline-block; margin:3px 4px 0 0; padding:2px 8px;
      border-radius:6px; background:#2a78d622; color:#86b6ef; font-size:12px; cursor:pointer; border:1px solid #2a78d655;}
    #mt-pop .x {position:absolute; top:8px; right:10px; cursor:pointer; color:#9d9c95; font-size:18px;}
    #mt-pop .ft {margin-top:10px; font-size:11px; color:#77766f; border-top:1px solid #2a2b2e; padding-top:6px;}
    #mt-pop .numbox {background:#2a78d612; border:1px solid #2a78d640; border-radius:10px; padding:9px 11px; margin:6px 0 4px;}
    #mt-pop .nv {font-size:20px; font-weight:700; color:#fff; display:inline-block; margin-right:8px;}
    #mt-pop .vd {display:inline-block; padding:2px 8px; border-radius:6px; font-size:11.5px; font-weight:700;
      letter-spacing:.04em; vertical-align:4px;}
    #mt-pop .vd.good {background:#1fb86622; color:#3fd98a; border:1px solid #1fb86655;}
    #mt-pop .vd.bad {background:#e5484d22; color:#ff7a7e; border:1px solid #e5484d55;}
    #mt-pop .vd.warn {background:#f5a62322; color:#f5b94a; border:1px solid #f5a62355;}
    #mt-pop .vd.neutral {background:#ffffff14; color:#cfcec8; border:1px solid #ffffff30;}
    #mt-pop .cmt {margin-top:5px;} #mt-pop .smalln {margin-top:6px; color:#f5b94a; font-size:12.5px;}
    #mt-badge {position:fixed; bottom:14px; right:16px; z-index:999999; background:#2a78d6; color:#fff; padding:6px 12px;
      border-radius:8px; font:600 12px "Source Sans Pro",sans-serif; display:none; box-shadow:0 4px 14px rgba(0,0,0,.4);}
    body.mt-on #mt-badge {display:block;}`;
  D.head.appendChild(css);
  const badge = D.createElement('div'); badge.id = 'mt-badge';
  badge.textContent = 'Explain mode: click anything'; D.body.appendChild(badge);

  const SEL = ['.kpi', '.bcard h4', '.opp', '.cotrow', '.crow', '.brow', '.prob', '.feed', '.news', '.chip', '.hero > div',
    '.fbar', '.pill', '.tag', '.lv span', '.tape span.t', '[data-testid="stMetric"]', '.js-plotly-plot .legendtext',
    '.js-plotly-plot .gtitle', '.js-plotly-plot', '[data-testid="stDataFrame"]', '[data-testid="stTable"]',
    '[data-testid="stMain"] h1', '[data-testid="stMain"] h2', '[data-testid="stMain"] h3', '.bcard',
    '[data-testid="stWidgetLabel"]', '[data-testid="stRadio"] label', '.tipline', '.phd', 'th', 'td'].join(',');

  let alt = false, hl = null;
  const active = () => alt || W.__MT_MODE;
  W.__MT_SYNC = () => D.body.classList.toggle('mt-on', !!active());
  W.__MT_SYNC();
  D.addEventListener('keydown', e => { if (e.key === 'Alt') { alt = true; W.__MT_SYNC(); } if (e.key === 'Escape') close(); });
  D.addEventListener('keyup', e => { if (e.key === 'Alt') { alt = false; W.__MT_SYNC(); unhl(); } });
  W.addEventListener('blur', () => { alt = false; W.__MT_SYNC(); unhl(); });

  const unhl = () => { if (hl) hl.classList.remove('mt-hl'); hl = null; };
  const pick = t => (t && t.closest) ? t.closest(SEL) : null;
  D.addEventListener('mouseover', e => {
    if (!active() || skip(e.target)) { unhl(); return; }
    const el = pick(e.target); if (el === hl) return; unhl();
    if (el) { hl = el; el.classList.add('mt-hl'); }
  }, true);

  const esc = s => String(s || '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const fmt = s => esc(s).replace(/\*([^*]+)\*/g, '<em>$1</em>');
  const clean = s => String(s || '').replace(/\s+/g, ' ').trim();
  const reEsc = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  // generic words: only used if nothing more specific matches anywhere (clicked text, card, chart title, section)
  const WEAK = new Set(['bid ', 'ask ', 'exp ', 'stop', 'entry', 'target', 'month', 'hit', 'order', 'fair', 'pct', ' r ',
    'conf', 'core ', ' iv', 'iv ', ' rv', 'factor', 'trend', 'momentum', 'credit', 'setup', 'reset', 'euro', 'impact',
    'headlines', 'movers', 'expected', 'strength', 'regime', 'correlation', 'eps', '1:2', 'stale']);
  const REG = W.__MT_KB.map(en => en.keys.map(k => {
    const kk = k.toLowerCase();
    const pat = (/^\w/.test(kk) ? '\\b' : '') + reEsc(kk) + (/\w$/.test(kk) ? '\\b' : '');
    return {en, k: kk, re: new RegExp(pat, 'i'), weak: WEAK.has(kk)};
  })).flat();

  function matches(text, strong) {
    if (!text) return [];
    const hits = REG.filter(r => (!strong || !r.weak) && r.re.test(text));
    hits.sort((a, b) => b.k.length - a.k.length);
    const seen = new Set(), out = [];
    for (const h of hits) if (!seen.has(h.en.title)) { seen.add(h.en.title); out.push(h.en); }
    return out;
  }
  function heading(el) {
    const card = el.closest('.bcard, .kpi, .opp'); const h4 = card && card.querySelector('h4, .k');
    if (h4 && !h4.contains(el)) return clean(h4.innerText);
    const hs = [...D.querySelectorAll('[data-testid="stMain"] h1, [data-testid="stMain"] h2, [data-testid="stMain"] h3')];
    let best = null;
    for (const h of hs) if (h.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING) best = h;
    return best ? clean(best.innerText) : '';
  }
  function slug() {
    const seg = (W.location.pathname.replace(/\/+$/, '').split('/').pop() || '').toLowerCase();
    let el = W.__MT_CUR;
    while (el && el.closest) {                    // inside a merged page's tab? use that tab's page
      const tabs = el.closest('[data-testid="stTabs"]'); if (!tabs) break;
      const sel = tabs.querySelector('[role="tab"][aria-selected="true"]');
      const lab = sel ? clean(sel.innerText).replace(/^[^A-Za-z]+/, '') : '';
      if (W.__MT_TABS[lab]) return W.__MT_TABS[lab];
      el = tabs.parentElement;
    }
    return W.__MT_URL[seg] || seg || 'briefing';
  }

  // ---------------------------------------------------------------- numbers
  const txt = el => clean(el ? (el.innerText || el.textContent) : '');
  function ownLabel(el) {                       // label text without its .sub line
    if (!el) return '';
    const c = el.cloneNode(true); c.querySelectorAll('.sub').forEach(n => n.remove()); return clean(c.innerText || c.textContent);
  }
  function extract(target, col, rowName) {
    let el;
    if ((el = target.closest('.kpi, .hero > div')))
      return {label: txt(el.querySelector('.k')), value: txt(el.querySelector('.v')), sub: txt(el.querySelector('.s')), el};
    if ((el = target.closest('[data-testid="stMetric"]')))
      return {label: txt(el.querySelector('[data-testid="stMetricLabel"]')), value: txt(el.querySelector('[data-testid="stMetricValue"]')),
              sub: txt(el.querySelector('[data-testid="stMetricDelta"]')), el};
    if (col) { const cell = target.closest('.cotrow > *'), sp = cell ? cell.querySelectorAll('.cotlbl span') : [];
      return {label: col + ' column', value: sp.length ? txt(sp[0]) : txt(cell), sub: sp.length > 1 ? txt(sp[1]) : '',
              row: rowName, el: target}; }
    if ((el = target.closest('.fbar'))) { const sp = el.querySelectorAll('span');
      return {label: txt(sp[0]), value: txt(sp[sp.length - 1]), sub: '', row: txt((el.closest('.opp') || D).querySelector('.asset')), el}; }
    if ((el = target.closest('.conf')))
      return {label: 'confidence', value: txt(el), sub: '', row: txt((el.closest('.opp') || D).querySelector('.asset')), el};
    if ((el = target.closest('.prob'))) { const ch = el.children;
      return {label: ownLabel(ch[0]).replace(/bid .*/i, '').trim() || txt(ch[0]), value: txt(ch[ch.length - 1]), sub: '', el}; }
    if ((el = target.closest('.brow')))
      return {label: ownLabel(el.querySelector('.lbl')), value: txt(el.querySelector('.lvl')), sub: txt(el.querySelector('.chg')),
              quote: !!el.querySelector('svg') || /movers/i.test(txt((el.closest('.bcard') || D).querySelector('h4'))),
              movers: /movers/i.test(txt((el.closest('.bcard') || D).querySelector('h4'))), el};
    return null;
  }
  const NUM = /[+\-\u2212]?\d[\d,]*(?:\.\d+)?/;
  function parseNum(s, re) {
    if (!s) return null;
    let m = re ? s.match(new RegExp(re, 'i')) : s.match(NUM);
    if (!m) return null;
    const raw = (re ? m[1] : m[0]).replace(/,/g, '').replace('\u2212', '-');
    const v = parseFloat(raw); return isFinite(v) ? v : null;
  }
  const f2 = v => { const t = Math.abs(v) >= 100 ? v.toFixed(0) : Math.abs(v) >= 10 ? v.toFixed(1) : v.toFixed(2);
    return t.includes('.') ? t.replace(/\.?0+$/, '') : t; };
  function kpiVal(lbl) {                        // value of another KPI on the page, e.g. {k:Profit factor}
    const k = [...D.querySelectorAll('.kpi')].find(e => txt(e.querySelector('.k')).toLowerCase() === lbl.toLowerCase());
    return k ? txt(k.querySelector('.v')) : 'n/a';
  }
  function fill(t, ctx) {
    return String(t || '').replace(/\{k:([^}]+)\}/g, (_, l) => kpiVal(l))
      .replace(/\{(\w+)\}/g, (_, k) => ctx[k] !== undefined ? ctx[k] : '');
  }

  function interpret(info, s) {
    if (!info || !info.value) return null;
    // 1) a named metric spec
    for (const sp of W.__MT_NUMS) {
      if (sp.page && sp.page !== s) continue;
      const re = new RegExp(sp.label, 'i');
      if (!re.test(info.label) && !re.test(info.value)) continue;
      const srcText = sp.src === 'sub' ? info.sub : info.value;
      const x = parseNum(srcText, sp.num_re); if (x === null) continue;
      const cmp = sp.abs ? Math.abs(x) : x;
      const band = sp.bands.find(b => b[0] === null || cmp < b[0]) || sp.bands[sp.bands.length - 1];
      let n = null;
      if (sp.n_re) {
        const pool = sp.n_sub ? [info.sub] : [...D.querySelectorAll('.kpi .s')].map(txt);
        const m = pool.map(t => (t || '').match(new RegExp(sp.n_re, 'i'))).find(Boolean); if (m) n = parseInt(m[1]);
      }
      const ctx = {v: sp.src === 'sub' ? info.value : info.value, val: info.value, x: f2(x), ax: f2(Math.abs(x)),
        sub: info.sub, label: info.label, n: n === null ? '' : n, row: info.row || 'this asset',
        updown: x >= 0 ? 'up' : 'down', abovebelow: x >= 0 ? 'above' : 'below', looser: x < 0 ? 'looser' : 'tighter',
        rest: f2(100 - x), x2: String(Math.round(x)).padStart(2, '0'), ann: f2((Math.pow(1 + x / 100, 12) - 1) * 100),
        daily: f2(x / 16), pct: f2(x / 100),
        usd100: Math.round(Math.abs(x) * 100).toLocaleString('en-US'), x2pct: f2(x * 100) + '%'};
      const small = (sp.min_n && n !== null && n < sp.min_n) ? fill(sp.small, {n, min_n: sp.min_n}) : '';
      return {value: info.value, verdict: band[1], tone: band[2], means: fill(sp.means, ctx), compare: fill(sp.compare, ctx),
              comment: fill(band[3], ctx), small, entry: sp.entry, label: info.label};
    }
    // 2) a market quote row: judge today's move against a normal day for that market
    if (info.quote) for (const [re, typ, unit, upmeans] of W.__MT_QUOTES) {
      if (!(info.movers ? re === '__movers__' : new RegExp(re, 'i').test(info.label))) continue;
      const chg = parseNum(info.sub); if (chg === null) continue;
      const isBp = /bp/i.test(info.sub);
      const ratio = Math.abs(chg) / typ;
      const mv = (chg >= 0 ? '+' : '') + f2(chg) + (isBp ? 'bp' : '%');
      const vol = parseNum(info.sub, '([\\d.]+)x avg volume');
      const verdict = ratio < 0.5 ? 'Quiet day' : ratio < 1.5 ? 'Normal move' : ratio < 2.5 ? 'Big move' : 'Very big move';
      const tone = ratio < 1.5 ? 'neutral' : ratio < 2.5 ? 'warn' : 'bad';
      return {value: info.value + '  ' + mv, verdict, tone, label: info.label,
        means: `${info.label} is at ${info.value}. Today it moved ${mv} vs the prior close` +
               (upmeans ? ` (${chg >= 0 ? 'up' : 'down'}; for this market up means ${upmeans}).` : '.'),
        compare: `A typical day for this market is about ±${typ}${unit}. Today's move is ${f2(ratio)}x a normal day` +
                 (isBp !== (unit === 'bp') ? ' (units differ - compare loosely).' : '.'),
        comment: (vol ? `It traded ${f2(vol)}x its normal daily volume - ` + (vol >= 2 ? 'heavy volume means big '
                 + 'institutions were involved, so the move is more likely to stick. ' : 'roughly normal participation. ') : '') +
                 (info.movers ? 'A typical large-cap stock moves about ±2% a day; single-stock moves of 5%+ almost always '
                 + 'have news behind them (earnings, guidance, analyst calls, M&A). Check if the sector moved too.' :
                 ratio >= 2.5 ? 'Moves this size usually have a clear catalyst - check the headlines and calendar.' :
                 ratio < 0.5 ? 'Barely moved - nothing to see here.' : ''), small: '', entry: null};
    }
    return null;
  }

  function explain(target, x, y) {
    W.__MT_CUR = target;
    const block = pick(target) || target;
    const own = clean(target.innerText || target.textContent);
    const blk = clean(block.innerText || block.textContent);
    const plot = target.closest('.js-plotly-plot');
    const ptitle = plot ? clean((plot.querySelector('.gtitle') || {}).textContent) : '';
    const ctx = heading(block);
    // grid tables (e.g. COT rows): also read the column header and the row name of the clicked cell
    let col = '', rowName = '';
    const row = target.closest('.cotrow');
    if (row && row.parentElement) {
      const cell = [...row.children].find(c => c.contains(target));
      const hdr = row.parentElement.querySelector('.cotrow');
      const i = cell ? [...row.children].indexOf(cell) : -1;
      if (hdr && hdr !== row && i > 0 && hdr.children[i]) col = clean(hdr.children[i].innerText);
      rowName = clean((row.querySelector('b') || {}).innerText);
    }
    const levels = [col, own.length <= 160 ? own : '', blk.length <= 600 ? blk : blk.slice(0, 600), ptitle, ctx];
    let main = null, extra = [];
    for (const strong of [true, false]) {
      for (const t of levels) { const m = matches(t, strong); if (m.length) { if (!main) { main = m[0]; extra = m.slice(1, 5); } else extra.push(...m); } }
      if (main) break;
    }
    extra = [...new Map(extra.filter(e => e !== main).map(e => [e.title, e])).values()].slice(0, 5);
    const numInfo = interpret(extract(target, col, rowName), slug());
    if (numInfo && numInfo.entry) {
      const e = W.__MT_KB.find(k => k.title === numInfo.entry);
      if (e) { if (main && main !== e) extra.unshift(main); main = e; }
    }
    let clicked = (own && own.length <= 160 ? own : (ptitle || blk)).slice(0, 140);
    if (col) clicked = `${rowName} · ${col} column · ${own}`.slice(0, 160);
    render(main, clicked, ctx, extra, x, y, numInfo);
  }

  function numBox(ni) {
    return `<div class="numbox"><div class="lab">What this number means</div><span class="nv">${esc(ni.value)}</span>` +
      (ni.verdict ? `<span class="vd ${ni.tone}">${esc(ni.verdict)}</span>` : '') +
      `<div>${fmt(ni.means)}</div><div class="sec"><div class="lab">Compared to what</div>${fmt(ni.compare)}</div>` +
      (ni.comment ? `<div class="cmt">${fmt(ni.comment)}</div>` : '') +
      (ni.small ? `<div class="smalln">⚠ ${esc(ni.small)}</div>` : '') + `</div>`;
  }

  function render(en, clicked, ctx, extra, x, y, ni) {
    close();
    const s = slug(), pg = W.__MT_PAGES[s] || {name: 'this page', what: '', research: ''};
    const pop = D.createElement('div'); pop.id = 'mt-pop';
    let h = '<span class="x" title="Close">×</span>';
    if (en) {
      const here = en.pages[s];
      h += `<h5>${esc(ni && ni.label ? ni.label : en.title)}</h5>`;
      if (clicked) h += `<div class="clk">You clicked: ${esc(clicked)}</div>`;
      if (ni) h += numBox(ni);
      h += `<div class="sec"><div class="lab">What it is${ni && ni.label ? ' · ' + esc(en.title) : ''}</div>${fmt(en.what)}</div>`;
      h += `<div class="sec"><div class="lab">Why it matters on ${esc(pg.name)}</div>${fmt(here || en.why)}` +
           (here ? `<div class="gen">In general: ${fmt(en.why)}</div>` : '') + `</div>`;
      if (en.note) h += `<div class="sec"><div class="lab">Also worth noting</div>${fmt(en.note)}</div>`;
    } else {
      h += `<h5>${esc(ctx || 'This section')}</h5>`;
      if (clicked) h += `<div class="clk">You clicked: ${esc(clicked)}</div>`;
      h += `<div class="sec"><div class="lab">What this page does</div>${fmt(pg.what)}</div>`;
      if (pg.research) h += `<div class="sec"><div class="lab">Research tip</div>${fmt(pg.research)}</div>`;
      h += `<div class="sec gen">No specific entry for this element yet - try clicking its label or the card title.</div>`;
    }
    if (ctx && en) h += `<div class="sec gen">Section: ${esc(ctx)}</div>`;
    const rel = [...extra.map(e => e.title), ...((en && en.related) || [])].filter((t, i, a) => a.indexOf(t) === i && (!en || t !== en.title));
    if (rel.length) h += `<div class="chips"><div class="lab">Related</div>` + rel.map(t => `<span class="chip" data-t="${esc(t)}">${esc(t)}</span>`).join('') + `</div>`;
    h += `<div class="ft">Hold ⌥ Option (Alt) + click anything · Esc to close · full glossary on Learn & Glossary</div>`;
    pop.innerHTML = h; D.body.appendChild(pop);
    const r = pop.getBoundingClientRect();
    pop.style.left = Math.max(8, Math.min(x + 14, W.innerWidth - r.width - 12)) + 'px';
    pop.style.top = Math.max(8, Math.min(y + 14, W.innerHeight - r.height - 12)) + 'px';
    pop.querySelector('.x').onclick = close;
    pop.querySelectorAll('.chip').forEach(c => c.onclick = ev => {
      ev.stopPropagation();
      const t = W.__MT_KB.find(e => e.title === c.dataset.t);
      if (t) render(t, '', ctx, [], parseFloat(pop.style.left) - 14, parseFloat(pop.style.top) - 14, null);
    });
  }
  function close() { const p = D.getElementById('mt-pop'); if (p) p.remove(); }

  const skip = t => t.closest('#mt-pop') || t.closest('[data-testid="stSidebar"]');
  D.addEventListener('click', e => {
    if (e.target.closest('[data-testid="stSidebar"]')) { close(); return; }
    if (e.target.closest('#mt-pop')) return;
    if (!active()) { close(); return; }
    e.preventDefault(); e.stopPropagation(); e.stopImmediatePropagation();
    explain(e.target, e.clientX, e.clientY);
  }, true);
  ['mousedown', 'mouseup', 'pointerdown', 'pointerup'].forEach(t => D.addEventListener(t, e => {
    if (active() && !skip(e.target)) { e.stopPropagation(); e.stopImmediatePropagation(); }
  }, true));
})();
"""


LIVE_JS = r"""
(function () {
  // Live flash: remember every number on screen; when a refresh changes it, flash green (up) or red (down).
  const W = window, D = document;
  if (W.__MT_LIVE) return; W.__MT_LIVE = true;
  W.__MT_LAST = W.__MT_LAST || {};
  const css = D.createElement('style');
  css.textContent = `
    @keyframes mtUp {0% {background:rgba(31,184,102,.55); color:#fff;} 100% {background:transparent;}}
    @keyframes mtDn {0% {background:rgba(229,72,77,.55); color:#fff;} 100% {background:transparent;}}
    @keyframes mtUpT {0%,40% {color:#3fd98a;} 100% {}}
    @keyframes mtDnT {0%,40% {color:#ff7a7e;} 100% {}}
    .mt-up, .mt-dn {white-space:nowrap; border-radius:4px; position:relative;}
    .mt-up {animation: mtUp 1.8s ease-out;} .mt-dn {animation: mtDn 1.8s ease-out;}
    .mt-up::before, .mt-dn::before {position:absolute; left:-0.9em; font-size:.65em; top:.25em; animation: mtFade 2.5s forwards;}
    .mt-up::before {content:'▲'; color:#3fd98a;} .mt-dn::before {content:'▼'; color:#ff7a7e;}
    .mt-up2 {animation: mtUpT 1.8s ease-out;} .mt-dn2 {animation: mtDnT 1.8s ease-out;}
    @keyframes mtFade {0%,70% {opacity:1;} 100% {opacity:0;}}`;
  D.head.appendChild(css);
  const NUM = /[+\-\u2212]?\d[\d,]*(?:\.\d+)?/;
  const clean = s => String(s || '').replace(/\s+/g, ' ').trim();
  // [value selector, label finder]
  // change cells (daily %, bp) get a lighter text-only flash; levels get the full flash
  const SUBTLE = new Set(['.tape span.t span', '.brow .chg']);
  const RULES = [
    ['.tape span.t b', el => clean(el.parentElement.firstChild.textContent)],
    ['.tape span.t span', el => clean(el.parentElement.firstChild.textContent) + ' chg'],
    ['.kpi .v', el => clean((el.parentElement.querySelector('.k') || {}).textContent)],
    ['.hero .v', el => clean((el.parentElement.querySelector('.k') || {}).textContent)],
    ['.brow .lvl', el => clean((el.closest('.brow').querySelector('.lbl') || {}).firstChild?.textContent)],
    ['.brow .chg', el => clean((el.closest('.brow').querySelector('.lbl') || {}).firstChild?.textContent) + ' chg'],
    ['[data-testid="stMetricValue"]', el => clean((el.closest('[data-testid="stMetric"]').querySelector('[data-testid="stMetricLabel"]') || {}).textContent)],
    ['.opp .lv span', el => clean((el.closest('.opp').querySelector('.asset') || {}).textContent) + ' ' + clean(el.textContent).split(' ')[0]],
  ];
  function val(el) { const m = clean(el.textContent).match(NUM); return m ? parseFloat(m[0].replace(/,/g, '').replace('\u2212', '-')) : null; }
  function scan() {
    const page = W.location.pathname;
    const seen = {};
    for (const [sel, lab] of RULES) {
      D.querySelectorAll(sel).forEach(el => {
        let k; try { k = page + '|' + sel + '|' + lab(el); } catch (e) { return; }
        seen[k] = (seen[k] || 0) + 1; const key = k + '#' + seen[k];
        const v = val(el); if (v === null) return;
        const prev = W.__MT_LAST[key];
        if (prev !== undefined && prev !== v && el.dataset.mtv !== String(v)) {
          el.classList.remove('mt-up', 'mt-dn', 'mt-up2', 'mt-dn2'); void el.offsetWidth;   // restart animation
          const sfx = SUBTLE.has(sel) ? '2' : '';
          el.classList.add((v > prev ? 'mt-up' : 'mt-dn') + sfx);
        }
        el.dataset.mtv = String(v); W.__MT_LAST[key] = v;
      });
    }
  }
  let t = null;
  new MutationObserver(() => { clearTimeout(t); t = setTimeout(scan, 250); })
    .observe(D.body, {childList: true, subtree: true, characterData: true});
  scan();
})();
"""


def mount(explain_mode: bool) -> None:
    pages = {s: {"name": n, "what": learn.PAGES.get(s, {}).get("what", ""),
                 "research": (learn.PAGES.get(s, {}).get("research") or [""])[0]} for s, n in PAGE_NAMES.items()}
    code = (JS.replace("__NUMS__", json.dumps(NUMS)).replace("__QUOTES__", json.dumps(QUOTES))
            .replace("__KB__", json.dumps(KB)).replace("__PAGES__", json.dumps(pages))
            .replace("__URL__", json.dumps(URL_TO_SLUG)).replace("__TABS__", json.dumps(TAB_TO_SLUG)).replace("__MODE__", "true" if explain_mode else "false"))
    payload = json.dumps(code + "\n" + LIVE_JS).replace("</", "<\\/")
    components.html(f"""<script>
      const P = window.parent.document;
      const old = P.getElementById('mt-inspector-js'); if (old) old.remove();
      const s = P.createElement('script'); s.id = 'mt-inspector-js'; s.textContent = {payload};
      P.head.appendChild(s);
    </script>""", height=0)
