#!/usr/bin/env python3
"""index.html: insert the holdings tables ("Rise setups in your holdings (+20% within 42 trading days)", "Fall patterns in your holdings (−20% within two months)"
and "Finished setups in your holdings": the rows of both whose deadline has passed and that no longer match, with whether they reached their goal) on the
My holdings tab as ONE self-contained block (its own HTML, CSS and JavaScript, IDs and classes prefixed hsx-), plus its one-month copy (hsm-).
Running it again replaces each block where it is (since 4 Dec 2026 each sits in its own part of My holdings, "Setups: ±20% in 2 months" and
"Setups: ±10% in 1 month", see scripts/patch_holdings_tabs.py); a page without the blocks gets them just before "Companies you own twice".
Nothing else in the page is edited.
"""
import re

PAGE = "index.html"
BEGIN, END = "<!-- BEGIN holdings setup tables (scripts/patch_holdings_setups.py) -->", "<!-- END holdings setup tables -->"
ANCHOR = '    <h3 class="h3" id="twice">Companies you own twice</h3>\n'

BLOCK = BEGIN + r'''
  <style>
    .hsx-block { display: grid; gap: var(--cds-gap-md); min-width: 0; padding-top: 16px; border-top: 1px solid var(--color-border-line); }
    #hsx-fall { margin-bottom: 8px; }
    #hsx-up h3, #hsx-fall h3 { margin: 14px 0 2px; font-size: var(--cds-font-size-body, 1rem); }
    #hsx-up table td.sm, #hsx-fall table td.sm { white-space: normal; min-width: 8.5rem; }
    #hsx-up table td.hsx-mo, #hsx-fall table td.hsx-mo { white-space: nowrap; min-width: 6.5rem; }
    #hsx-up tr.hsx-foot td, #hsx-fall tr.hsx-foot td { background: color-mix(in srgb, var(--color-fg) 6%, transparent); font-weight: 600; }
    #hsx-up tr.hsx-below td, #hsx-fall tr.hsx-below td { background: color-mix(in srgb, var(--color-bad) 8%, transparent); }
    #hsx-up td.hsx-am, #hsx-fall td.hsx-am { background: color-mix(in srgb, var(--color-warn) 24%, transparent); font-weight: 600; }
    .hsx-warn { border-left: 3px solid var(--color-warn); background: color-mix(in srgb, var(--color-warn) 12%, transparent); padding: 8px 12px; border-radius: 6px; color: var(--color-fg); }
    .hsx-chip-am { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: var(--cds-font-size-caption); white-space: nowrap; background: color-mix(in srgb, var(--color-warn) 20%, transparent); color: var(--color-warn); }
    .hsx-sub { display: block; color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); white-space: nowrap; }
    .hsx-ml { display: block; margin: 2px 0; }
    .hsx-sub.hsx-wrap { white-space: normal; max-width: 15rem; }
    table.hsx-mini { width: auto; margin: 4px 0 10px; border-collapse: collapse; }
    table.hsx-mini th, table.hsx-mini td { padding: 3px 16px 3px 0; text-align: left; font-weight: normal; white-space: nowrap; font-variant-numeric: tabular-nums; }
    table.hsx-mini th { color: var(--color-fg-muted); }
    ul.hsx-list { margin: 4px 0 0; padding-left: 1.2em; }
    ul.hsx-chk { list-style: none; margin: 4px 0; padding: 0; display: grid; gap: 3px 16px; grid-template-columns: repeat(auto-fit, minmax(min(100%, 19rem), 1fr)); }
    ul.hsx-chk li { display: flex; gap: 8px; align-items: baseline; }
    ul.hsx-chk .mk { width: 1.1em; flex: none; text-align: center; font-weight: 700; }
    ul.hsx-chk .lv { color: var(--color-fg-muted); margin-left: auto; padding-left: 8px; }
    #hsx-dn .hsx-dn-head { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 14px; }
    #hsx-dn .hsx-dn-rates { display: inline-flex; flex-wrap: wrap; gap: 6px; }
    #hsx-dn .hsx-dn-rates .chip { font-size: var(--cds-font-size-body, 0.95rem); font-weight: 600; padding: 3px 10px; }
    #hsx-dn .hsx-dn-rates:empty { display: none; }
    #hsx-dn .hsx-dn-rec { display: flex; flex-wrap: wrap; gap: 4px 36px; margin: 8px 0 4px; }
    #hsx-dn .hsx-dn-rec > div { min-width: min(100%, 21rem); }
    #hsx-dn .hsx-dn-rec h4 { margin: 0 0 2px; font-size: var(--cds-font-size-body, 0.95rem); font-weight: 600; }
    #hsx-dn .hsx-dn-rec table.hsx-mini { margin: 2px 0 4px; }
    #hsx-dn .hsx-dn-rec table.hsx-mini td.sec { color: var(--color-fg-muted); padding-top: 6px; font-style: italic; }
    #hsx-dn .hsx-dn-rec .hs-note { margin: 2px 0; max-width: 34rem; }
    details.hsx-watch { margin: 10px 0 6px; }
    #hsx-up details.hsx-watch > summary, #hsx-fall details.hsx-watch > summary { font-size: var(--cds-font-size-body, 0.95rem); color: var(--color-fg); font-weight: 600; padding: 6px 0; }
    #hsx-dn table td.sm { white-space: normal; min-width: 8.5rem; }
    #hsx-dn table td.hsx-mo { white-space: nowrap; min-width: 6.5rem; }
    #hsx-up details summary, #hsx-fall details summary { cursor: pointer; color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); }
  </style>
  <div class="hsx-block" id="hsx-up">
    <h3 class="h3">Rise setups in your holdings (+20% within 42 trading days)</h3>
    <p class="hs-note" id="hsx-up-note">Loading&hellip;</p>
    <p class="hs-note hsx-warn" id="hsx-up-warn" hidden></p>
    <div class="scr-tabs" id="hsx-up-tabs" role="group" aria-label="Market for the holdings setups table"></div>
    <div class="ctl"><select id="hsx-up-cnt" aria-label="How many of the setup's conditions are met"></select><select id="hsx-up-str" aria-label="Signal strength" hidden></select><span class="count" id="hsx-up-shown"></span></div>
    <p class="hs-note" id="hsx-up-one" hidden></p>
    <div class="tbl-wrap"><table class="hold scr" id="hsx-up-t"><thead></thead><tbody></tbody></table></div>
    <p class="hs-note" id="hsx-up-empty" hidden></p>
    <details class="hsx-watch" id="hsx-up-watch" hidden><summary id="hsx-up-watch-sum">Watchlist: setups without a signal</summary><p class="hs-note" id="hsx-up-watch-note"></p><div class="tbl-wrap"><table class="hold scr" id="hsx-upw-t"><thead></thead><tbody></tbody></table></div></details>
    <p class="hs-note" id="hsx-up-live"></p>
    <p class="hs-note" id="hsx-up-edge"></p>
    <p class="hs-note" id="hsx-up-how"></p>
    <p class="hs-note" id="hsx-up-check"></p>
    <div id="hsx-up-cov"></div>
    <p class="hs-note" id="hsx-up-stamp"></p>
  </div>
  <div class="hsx-block" id="hsx-fall">
    <h3 class="h3">Fall patterns in your holdings (&minus;20% within two months)</h3>
    <p class="hs-note" id="hsx-fall-note">Loading&hellip;</p>
    <p class="hs-note hsx-warn" id="hsx-fall-warn" hidden></p>
    <div class="scr-tabs" id="hsx-fall-tabs" role="group" aria-label="Market for the holdings fall table"></div>
    <div class="ctl"><select id="hsx-fall-cnt" aria-label="How many of the rule's conditions are met"></select><select id="hsx-fall-str" aria-label="Signal strength" hidden></select><span class="count" id="hsx-fall-shown"></span></div>
    <p class="hs-note" id="hsx-fall-one" hidden></p>
    <div class="tbl-wrap" id="hsx-fall-wrap"><table class="hold scr" id="hsx-fall-t"><thead></thead><tbody></tbody></table></div>
    <p class="hs-note" id="hsx-fall-empty" hidden></p>
    <details class="hsx-watch" id="hsx-fall-watch" hidden><summary id="hsx-fall-watch-sum">Watchlist: setups without a signal</summary><p class="hs-note" id="hsx-fall-watch-note"></p><div class="tbl-wrap"><table class="hold scr" id="hsx-fallw-t"><thead></thead><tbody></tbody></table></div></details>
    <p class="hs-note" id="hsx-fall-live"></p>
    <p class="hs-note" id="hsx-fall-edge"></p>
    <p class="hs-note" id="hsx-fall-how"></p>
    <p class="hs-note" id="hsx-fall-check"></p>
    <div id="hsx-fall-cov"></div>
    <div id="hsx-fall-test"></div>
    <p class="hs-note" id="hsx-fall-stamp"></p>
  </div>
  <div class="hsx-block" id="hsx-dn">
    <div class="hsx-dn-head"><h3 class="h3">Finished setups in your holdings (deadline passed)</h3><span class="hsx-dn-rates" id="hsx-dn-rates"></span></div>
    <div class="hsx-dn-rec" id="hsx-dn-rec"></div>
    <p class="hs-note" id="hsx-dn-note">Loading&hellip;</p>
    <p class="hs-note" id="hsx-dn-sum"></p>
    <div class="scr-tabs" id="hsx-dn-tabs" role="group" aria-label="Market for the finished setups table"></div>
    <div class="ctl"><select id="hsx-dn-from" aria-label="Which table the rows came from"></select><select id="hsx-dn-res" aria-label="Whether the goal was reached by the deadline"></select><span class="count" id="hsx-dn-shown"></span></div>
    <div class="tbl-wrap" id="hsx-dn-wrap"><table class="hold scr" id="hsx-dn-t"><thead></thead><tbody></tbody></table></div>
    <p class="hs-note" id="hsx-dn-empty" hidden></p>
  </div>
  <script>
  document.addEventListener('DOMContentLoaded', function () {
    'use strict';
    const $ = (id) => document.getElementById(id);
    const HX = { d: null, st: null, su: null, dd: null, live: new Map(), liveAt: null, up: { k: 'rate', dir: -1, open: null, mkt: 'All', cnt: 'all', str: 'signals' }, fall: { k: 'rate', dir: -1, open: null, mkt: 'All', cnt: 'all', str: 'signals' },
      upw: { k: 'rate', dir: -1, open: null }, fallw: { k: 'rate', dir: -1, open: null },
      dn: { k: 'dl', dir: -1, open: null, mkt: 'All', from: 'all', res: 'all' } };
    const MKTS = ['All', 'USA', 'Sweden', 'Denmark', 'Germany', 'Finland', 'Norway', 'Canada'];
    const inM = (r, st) => st.mkt === 'All' || r.market === st.mkt;
    const NEW_WARN = 'The stock list is today’s 70 largest companies in each market. A company that fell 60% and kept falling usually dropped out of that list, so it is missing from this test. This makes the deep-fall setups (a, b, c, e) look better than they really were. Most of their cases also come from the 2022 bear market, and the washout setups (a, d) rest on a few market crashes. Expect real results to be lower than the historical success rate shown.';
    const pct = (v, d = 0) => (v == null ? '—' : (v * 100).toFixed(d) + '%');
    const sg = (v, d = 1) => (v == null ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v * 100).toFixed(d) + '%');
    const px = (v, cur) => (v == null ? '—' : v.toFixed(v < 10 ? 3 : 2) + (cur ? ' ' + cur : ''));
    const dT = (iso, y = true) => (iso ? new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', y ? { day: 'numeric', month: 'short', year: 'numeric' } : { day: 'numeric', month: 'short' }) : '—');
    const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
    const para = (t) => el('p', 'hs-note', t);
    const tdL = (parts, cls) => { const x = el('td', cls); parts.forEach((t, i) => { if (t == null || t === '') return; x.appendChild(i ? el('span', 'hsx-sub', t) : el('span', null, t)); }); return x; };
    const chip = (t, cls, title) => { const s = el('span', cls === 'am' ? 'hsx-chip-am' : 'chip ' + cls, t); if (title) s.title = title; return s; };
    const nameTd = (r) => {
      const c = el('td', 'nm');
      if (typeof openChart === 'function') { const b = el('button', 'chart-link', r.name); b.type = 'button'; b.addEventListener('click', (e) => { e.stopPropagation(); openChart(r.sym, r.name); }); c.appendChild(b); } else c.appendChild(el('span', null, r.name));
      c.append(document.createTextNode(' '), el('span', 'tk', r.sym.split(':')[1]));
      if (window.__halal) c.appendChild(window.__halal.slot(r.sym));   // the halal chip of Every holding (scripts/patch_halal_everywhere.py)
      return c;
    };
    const sname = (k) => (HX.su && HX.su.setups[k] ? HX.su.setups[k].name : k);
    const isNew = (k) => !!(HX.su && HX.su.setups[k] && HX.su.setups[k].group === 'new');
    const stat = (k) => (HX.su ? HX.su.stats.find((x) => x.setup === k && x.market === 'All') : null);
    const rate = (k) => { const t = stat(k); return t && t.n >= 30 ? t.hits / t.n : null; };
    const fname = (k) => (HX.st && HX.st.fall.rules[k] ? HX.st.fall.rules[k].name : k);
    const nowPx = (r) => { const l = HX.live.get(r.sym); return l != null ? l : r.last_close; };
    const weights = () => {
      const m = new Map(); try { const rows = (window.dash && dash.data('holdings').data) || []; const tot = rows.reduce((a, r) => a + (r.value_sek || 0), 0); if (tot > 0) rows.forEach((r) => m.set(r.sym, (r.value_sek || 0) / tot)); } catch (e) { /* weights are optional */ }
      return m;
    };
    const todayIso = () => { const d = new Date(); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); };
    const daysLeft = (r) => { const cal = HX.d && HX.d.calendar && HX.d.calendar[r.market]; if (!cal || !r.deadline) return null; const t = todayIso(); return cal.filter((d) => d > t && d <= r.deadline).length; };
    const tdSince = (iso) => { if (!iso) return null; let n = 0; const now = new Date(); for (const d = new Date(new Date(iso + 'T12:00:00').getTime() + 864e5); d <= now; d.setDate(d.getDate() + 1)) { const w = d.getDay(); if (w && w !== 6) n += 1; } return n; };
    const cmp = (x, y) => { if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1; return typeof x === 'number' ? x - y : String(x).localeCompare(String(y)); };
    const checklist = (conds) => { const ul = el('ul', 'hsx-chk'); conds.forEach((c) => { const li = el('li'); li.append(el('span', 'mk', c.ok ? '✓' : '✗'), el('span', null, c.t), el('span', 'lv', c.v || '')); li.firstChild.style.color = c.ok ? 'var(--color-ok)' : 'var(--color-bad)'; ul.appendChild(li); }); return ul; };
    const monthCell = (ms, m, side) => {
      const s = ms && ms[m]; if (!s || !s.n || s.n < 30) return tdL(['too few cases'], 'hsx-mo sec');
      return tdL([sg(s.med), sg(s.p25, 0) + ' to ' + sg(s.p75, 0), pct(side === 'below' ? s.below : s.above) + (side === 'below' ? ' below' : ' above')], 'hsx-mo');
    };
    const mini = (heads, rows) => { const t = el('table', 'hsx-mini'); const h = el('tr'); heads.forEach((x) => h.appendChild(el('th', null, x))); t.appendChild(h); rows.forEach((r) => { const tr = el('tr'); r.forEach((x, i) => tr.appendChild(el(i ? 'td' : 'th', null, x))); t.appendChild(tr); }); return t; };
    const pathRow = (label, ms, side) => [label].concat([0, 1, 2, 3, 4, 5].map((m) => { const s = ms && ms[m]; return !s || !s.n ? '—' : s.n < 30 ? 'too few (' + s.n + ')' : sg(s.med) + ' · ' + pct(side === 'below' ? s.below : s.above) + ' ' + side + ' (' + s.n + ')'; }));
    const MONTHS = ['Month 1', 'Month 2', 'Month 3', 'Month 4', 'Month 5', 'Month 6'];
    const readings = (r) => mini(['Reading on ' + dT(r.last_date), 'TradingView', 'Computed from daily bars'], [
      ['Close', px(r.tv.close), px(r.computed.close)], ['RSI (14)', r.tv.rsi == null ? '—' : r.tv.rsi.toFixed(1), r.computed.rsi == null ? '—' : r.computed.rsi.toFixed(1)],
      ['MACD histogram (share of price)', sg(r.tv.macdh, 2), sg(r.computed.macdh, 2)], ['Daily range (ATR 14)', pct(r.tv.atr, 1), pct(r.computed.atr, 1)],
      ['50-day average', px(r.tv.sma50), px(r.computed.sma50)], ['200-day average', px(r.tv.sma200), px(r.computed.sma200)],
      ['52-week high (TradingView: highs; computed: closes)', px(r.tv.hi52), px(r.computed.hi52)], ['Volume vs average (TradingView 60-day; computed 50-day)', r.tv.vr == null ? '—' : r.tv.vr.toFixed(2) + '×', r.computed.vr == null ? '—' : r.computed.vr.toFixed(2) + '×']]);

    // small sortable table with click-to-open detail rows and an optional comparison row at the bottom
    function table(id, st, spec) {
      const t = $(id), head = t.querySelector('thead'), body = t.querySelector('tbody');
      function draw() {
        const cols = spec.cols();
        const tr = el('tr');
        cols.forEach((c) => { const th = el('th', c.cls || null); if (c.w) th.classList.add('cw-' + c.w); th.dataset.k = c.k; if (c.tip) th.title = c.tip; const b = el('button', null, c.label); b.type = 'button'; b.addEventListener('click', () => { if (st.k === c.k) st.dir = -st.dir; else { st.k = c.k; st.dir = c.dir || 1; } draw(); }); th.appendChild(b); th.setAttribute('aria-sort', st.k === c.k ? (st.dir > 0 ? 'ascending' : 'descending') : 'none'); tr.appendChild(th); });
        head.replaceChildren(tr);
        const col = cols.find((c) => c.k === st.k) || cols[0];
        const rs = spec.rows().slice().sort((a, b) => cmp(col.val(a), col.val(b)) * (cols.includes(col) && col.k === st.k ? st.dir : 1));
        const out = [];
        rs.forEach((r) => {
          const x = el('tr'); if (r._cls) x.className = r._cls; x.style.cursor = 'pointer';
          cols.forEach((c) => { const v = c.cell(r); const cel = v instanceof HTMLElement ? v : el('td', c.cls || null, v); if (c.w) cel.classList.add('cw-' + c.w); x.appendChild(cel); });
          const key = spec.key ? spec.key(r) : r.sym;
          x.addEventListener('click', () => { st.open = st.open === key ? null : key; draw(); });
          out.push(x);
          if (st.open === key) { const d = el('tr', 'scr-detail'); const c = el('td'); c.colSpan = cols.length; c.appendChild(spec.detail(r)); d.appendChild(c); out.push(d); }
        });
        if (rs.length && spec.foot && spec.footOn()) { const f = el('tr', 'hsx-foot'); cols.forEach((c) => f.appendChild(spec.foot(c))); out.push(f); }
        body.replaceChildren(...out);
        return rs.length;
      }
      return draw;
    }

    // ---- partial matches: k of a setup's (or a fall rule's) conditions met on the latest close
    const condTexts = (kind, k) => (kind === 'up' ? (HX.su && HX.su.setups[k] ? HX.su.setups[k].conditions : []) : (HX.st && HX.st.fall.rules[k] ? HX.st.fall.rules[k].conditions : []));
    const passedRule = (k) => !!(HX.d && (HX.d.fall_passed || []).includes(k));
    const fRate = (k, col) => { const x = HX.st && HX.st.fall.rules[k]; const v = x && x.results.all[col]; return v && v.n >= 30 ? v.rate : null; };
    const nearRows = (kind) => {
      const st = HX[kind], k = +st.cnt;
      return ((HX.d && HX.d.stocks) || []).filter((h) => inM(h, st)).map((h) => {
        let ms = (kind === 'up' ? h.near_up : h.near_fall).filter((m) => m[1] === k).map((m) => ({ k: m[0], met: m[1], tot: m[2], bits: m[3], vals: m[4] }));
        if (kind === 'fall' && !st.failed) ms = ms.filter((m) => passedRule(m.k));
        if (!ms.length) return null;
        const rk = (m) => (kind === 'up' ? rate(m.k) : fRate(m.k, 'fall'));
        ms.sort((a, b) => cmp(rk(b), rk(a)));
        return Object.assign({}, h, { ms, _near: true, _best: rk(ms[0]), _cls: '' });
      }).filter(Boolean);
    };
    const nearSetupsCell = (kind) => (r) => {
      const x = el('td', 'sm');
      r.ms.forEach((m) => {
        const miss = condTexts(kind, m.k).filter((_, i) => m.bits[i] === '0');
        const d = el('span', 'hsx-ml', (kind === 'up' ? sname(m.k) : fname(m.k)) + ' · ' + m.met + ' of ' + m.tot + ' · missing: ' + miss.join('; ') + ' ');
        if (kind === 'up' && isNew(m.k)) d.appendChild(chip('⚠ new setup', 'am', NEW_WARN));
        if (kind === 'fall' && !passedRule(m.k)) d.appendChild(chip('did not pass the test', 'n', 'Shown for information only: this rule was no better than any stock with the same volatility.'));
        x.appendChild(d);
      });
      return x;
    };
    const nearCols = (kind) => [
      { k: 'name', label: 'Stock', val: (r) => r.name, cell: nameTd },
      { k: 'market', label: 'Market', cls: 'sec', val: (r) => r.market, cell: (r) => r.market },
      { k: 'nset', label: (kind === 'up' ? 'Setups' : 'Fall rules') + ' with ' + HX[kind].cnt + ' condition' + (HX[kind].cnt === '1' ? '' : 's') + ' met on the latest close', cls: 'sm', dir: -1, val: (r) => r.ms.length, cell: nearSetupsCell(kind) },
      { k: 'nrate', label: kind === 'up' ? 'Highest historical success rate if every condition were met' : 'Highest historical rate of a 20% fall in 2 months if every condition were met', cls: 'sm', dir: -1, val: (r) => r._best, cell: (r) => (r._best == null ? '—' : pct(r._best, 1)), tip: 'This rate applies only when every condition is met on the same day. A partial match is not a setup.' },
    ].concat(FC_COLS).concat([
      { k: 'px', label: 'Price now', cls: 'num sec', val: (r) => nowPx(r), cell: (r) => px(nowPx(r), r.cur) },
      { k: 'ld', label: 'Latest close', cls: 'sec', val: (r) => r.last_date, cell: (r) => dT(r.last_date) },
    ]);
    const nearDetail = (kind) => (r) => {
      const w = box();
      w.appendChild(para(r.name + ' · ' + r.market + ' · latest close ' + px(r.last_close, r.cur) + ' on ' + dT(r.last_date) + '. A partial match is not a setup: the historical rates apply only when every condition is met on the same day.'));
      r.ms.forEach((m) => {
        const h = para((kind === 'up' ? sname(m.k) + ' · historical success rate ' + (rate(m.k) == null ? 'too few cases' : pct(rate(m.k), 1)) : fname(m.k) + (passedRule(m.k) ? '' : ' · did not pass the test')) + ' · ' + m.met + ' of ' + m.tot + ' conditions met on the latest close:'); h.style.color = 'var(--color-fg)'; h.style.marginTop = '8px';
        w.append(h, checklist(condTexts(kind, m.k).map((t, i) => ({ t, ok: m.bits[i] === '1', v: m.vals[i] }))));
      });
      w.appendChild(fcTable(r));
      return w;
    };

    // ---- the forecast, month by month from the latest close (holdings_forecast.py; same numbers in both tables)
    const fcOf = (r) => (HX.fcMap ? HX.fcMap.get(r.sym) : null);
    const fcChg = (r, m) => { const h = fcOf(r); return h && h.fc ? Math.exp(h.fc[m].q[1]) - 1 : null; };
    const fcCell = (r, m) => {
      const h = fcOf(r); if (!h || !h.fc) return tdL(['—'], 'hsx-mo sec');
      const x = h.fc[m], b = h.last_close;
      return tdL([px(b * Math.exp(x.q[1]), h.cur) + ' (' + sg(Math.exp(x.q[1]) - 1) + ')', px(b * Math.exp(x.q[0])) + ' – ' + px(b * Math.exp(x.q[2])), 'by ' + dT(x.date) + (x.kind === 'model' ? '' : ' · no-signal')], 'hsx-mo');
    };
    const FC_TIP = (m) => 'Forecast for the close about ' + (m + 1) + ' month' + (m ? 's' : '') + ' (' + 21 * (m + 1) + ' trading days) after the latest close: the middle number, its change from the latest close, and a range that held about half of the outcomes when the model was checked. A statistical estimate from past data, not a promise; see the note under the table for how well it did.';
    const FC_COLS = MONTHS.map((lab, m) => ({ k: 'f' + m, label: 'Forecast: month ' + (m + 1), cls: 'hsx-mo', dir: -1, val: (r) => fcChg(r, m), cell: (r) => fcCell(r, m), tip: FC_TIP(m) }));
    const fcTable = (r) => {
      const h = fcOf(r); if (!h || !h.fc) return para('No forecast for this holding.');
      const b = h.last_close, f = (q) => px(b * Math.exp(q[1]), h.cur) + ' (' + sg(Math.exp(q[1]) - 1) + '), ' + px(b * Math.exp(q[0])) + ' – ' + px(b * Math.exp(q[2]));
      const w = el('div');
      w.appendChild(para('Forecast from the latest close of ' + px(b, h.cur) + ' on ' + dT(h.last_date) + ' (middle number, change, range that held about half of the outcomes):'));
      w.appendChild(mini(['', ...h.fc.map((x, i) => 'Month ' + (i + 1) + ' · ' + dT(x.date, false))], [['Forecast', ...h.fc.map((x) => f(x.q))], ['No-signal forecast (volatility and average drift only)', ...h.fc.map((x) => f(x.base))]]));
      return w;
    };

    // ---- one table per holding: a stock listed in both tables is shown only in the one where it applies more, decided in this order:
    // 1. a Strong / Very strong tag now (the re-checked tag), the higher one wins; 2. where it stands: its setup still matches on the latest close,
    // then still in play (no longer matching), then finished (goal already reached, or past its invalidation level); 3. the newer setup day.
    // Judged on the daily rebuild's closes, so a stock does not jump between the tables during the day.
    const TIER_RANK = { very_strong: 2, strong: 1 };
    const stateRank = (r, side) => (r.status === (side === 'rise' ? 'reached' : 'fell') || r.status === (side === 'rise' ? 'below' : 'above') ? 0 : r.status === 'still' ? 2 : 1);
    const homeKey = (r, side) => [TIER_RANK[curTag(r)] || 0, stateRank(r, side), r.setup_day];
    const ST_TXT = { rise: { reached: 'reached +20%', below: 'below its invalidation level', still: 'still matching', gone: 'no longer matching' },
      fall: { fell: 'fell 20%', above: 'above its invalidation level', still: 'still matching', gone: 'no longer matching' } };
    function assignHome(d) {
      const fallBy = new Map((d.fall_all || []).map((r) => [r.sym, r]));
      (d.up || []).concat(d.fall_all || []).forEach((r) => { r._home = true; r._other = null; r._why = ''; });
      (d.up || []).forEach((u) => {
        const f = fallBy.get(u.sym); if (!f) return;
        const a = homeKey(u, 'rise'), b = homeKey(f, 'fall');
        let i = 0; while (i < a.length && a[i] === b[i]) i++;
        const upWins = i === a.length || a[i] > b[i], w = upWins ? u : f, wSide = upWins ? 'rise' : 'fall', l = upWins ? f : u, lSide = upWins ? 'fall' : 'rise';
        const why = i === 0 ? 'it has a ' + tagName(curTag(w), wSide) + ' signal here now' + (curTag(l) ? ', against ' + tagName(curTag(l), lSide) + ' in the other table' : ' and none in the other table')
          : i === 1 ? (stateRank(w, wSide) === 2 ? 'its ' + (wSide === 'rise' ? 'setup' : 'fall pattern') + ' still matches on the latest close' : 'it is still in play here') + ', while the other one ' + (stateRank(l, lSide) === 0 ? 'is already finished (' + ST_TXT[lSide][l.status] + ')' : 'no longer matches')
          : i === 2 ? 'its signal here is the newer one (' + dT(w.setup_day, false) + ', against ' + dT(l.setup_day, false) + ')'
          : 'both started on the same day and are alike, so the rise table is used';
        u._home = upWins; f._home = !upWins; u._other = f; f._other = u; u._why = f._why = why;
      });
    }
    const otherPara = (r, side) => {
      const o = r._other; if (!o) return null;
      const oSide = side === 'rise' ? 'fall' : 'rise';
      return para('Also listed for the ' + (oSide === 'rise' ? 'rise table: a rise setup (' + sname(o.best) : 'fall table: a fall pattern (' + fname(o.best)) + ') from ' + dT(o.setup_day) + ', ' + (ST_TXT[oSide][o.status] || o.status) + ', signal ' + tagName(curTag(o), oSide) + '. Shown in this table only, because ' + r._why + '.');
    };
    function oneNote(kind) {
      const d = HX.d, side = kind === 'up' ? 'rise' : 'fall', rows = kind === 'up' ? d.up : d.fall_all || [], st = HX[kind], x = $('hsx-' + kind + '-one');
      const away = rows.filter((r) => r._home === false && inM(r, st)).length, here = rows.filter((r) => r._home && r._other && inM(r, st)).length;
      x.hidden = st.cnt !== 'all' || !(away || here);
      x.textContent = 'One table per holding: a stock that is in both tables is shown only where it applies more: first the one with a Strong or Very strong signal now, then the one whose ' + (side === 'rise' ? 'setup' : 'pattern') + ' still matches on the latest close, then the one still in play (goal not yet reached and not past its invalidation level), then the newer setup day. ' +
        (here ? here + ' shown here are also in the ' + (side === 'rise' ? 'fall' : 'rise') + ' table; ' : '') + (away ? away + ' are shown in the ' + (side === 'rise' ? 'fall' : 'rise') + ' table instead.' : 'none are moved to the other table.') + ' Click a row to see the other table’s setup.';
    }

    // ---- the page's live setup matching (scripts/patch_live_setups.py): the listed setups and fall rules re-checked every minute on
    // TradingView's daily bars, used once TradingView has a bar newer than this table's latest close
    const liveRec = (r) => { const L = window.__liveSetups ? window.__liveSetups.now(r.sym) : null; return L && r.last_date && L.date > r.last_date ? L : null; };
    const liveWhen = (L) => (L.final ? 'The close of ' + dT(L.date) + ' (TradingView, newer than this table)' : 'Today’s price so far (' + dT(L.date) + ', TradingView, re-checked every minute; the close decides)');
    const liveStill = (r, side) => { const L = liveRec(r); if (!L) return r.status === 'still'; return (side === 'rise' ? (r.setups || []).map((x) => x.setup) : (r.rules || []).map((x) => x.rule)).some((k) => L.match[k]); };
    const liveChip = (r, side) => {
      const L = liveRec(r), still = liveStill(r, side), cls = still ? (side === 'rise' ? 'b1' : 'e1') : 'n', what = side === 'rise' ? 'setup' : 'fall setup';
      if (!L) return still ? chip('Still matching', cls, r.carried ? 'The deadline has passed, but the latest close still meets every condition of a listed ' + what + ', so the row stays here until it no longer does; then it moves to “Finished setups” below.' : 'The latest close still meets every condition of at least one listed ' + what + '.')
        : chip('No longer matching', cls, 'The latest close no longer meets every condition; the row stays in the table until its deadline (42 trading days after the setup day), then moves to “Finished setups” below.');
      return still ? chip('Still matching' + (L.final ? '' : ' · live'), cls, liveWhen(L) + ' still meets every condition of at least one listed ' + what + '.')
        : chip('No longer matching' + (L.final ? '' : ' · live'), cls, liveWhen(L) + ' no longer meets every condition of any listed ' + what + '; the row stays in the table until its deadline (42 trading days after the setup day), then moves to “Finished setups” below.');
    };
    const liveHi = (r) => { const L = liveRec(r); return L ? L.maxAfter(r.setup_day) : null; };

    // ---- upside table
    // signals first (8 Dec 2026): by default a table lists only the rows with a signal today (rise: Strong or Very strong; fall: Very strong;
    // the tag re-checked every day); the other rows go to the collapsed watchlist under it. strOf: the filter in effect (every row when the
    // tags are not in use or in the near-miss view)
    const strOf = (kind) => (HX[kind].cnt === 'all' && edgeOn(kind === 'up' ? 'rise' : 'fall') ? HX[kind].str : 'all');
    const strOk = (r, side, str) => str === 'all' || (str === 'very' ? sigTag(r, side) === 'very_strong' : !!sigTag(r, side));
    const upCls = (r) => Object.assign(r, { _cls: (r.levels.invalid != null && nowPx(r) < r.levels.invalid && r.status !== 'reached') ? 'hsx-below' : '' });
    const upBase = () => (HX.d ? HX.d.up.filter((r) => r._home !== false && inM(r, HX.up)) : []);
    const upRows = () => upBase().filter((r) => strOk(r, 'rise', strOf('up'))).map(upCls);
    const upWatch = () => (strOf('up') === 'all' ? [] : upBase().filter((r) => !sigTag(r, 'rise')).map(upCls));
    const upStatus = (r) => {
      const p = nowPx(r);
      if (r.status === 'reached' || (r.target != null && (p >= r.target || liveHi(r) >= r.target))) return chip('Reached +20%', 'b2', 'A close at or above the target since the setup day.');
      if (r.levels.invalid != null && p < r.levels.invalid) return chip('Below invalidation', 'e2', 'The price is under the invalidation level of ' + sname(r.best) + '. The setup no longer holds.');
      return liveChip(r, 'rise');
    };
    const upPaths = (r) => (HX.st && HX.st.up_paths[r.best] ? HX.st.up_paths[r.best].All.all : null);
    const arrange = (cols, order) => { const out = order.map((k) => cols.find((c) => c.k === k)); if (out.some((c) => !c) || out.length !== cols.length) throw new Error('column order does not match the columns'); return out; };
    const FCK = [0, 1, 2, 3, 4, 5].map((m) => 'f' + m);
    // ---- signal strength from the stronger model (edge_model.py): chance of +20% and of -20%, and the Strong tag where it held up on the check years
    const goal = (side) => (side === 'rise' ? '+20%' : '−20%');
    const edgeTip = (side) => 'Chance now: the chance that the stock still closes at least 20% ' + (side === 'rise' ? 'above' : 'below') + ' the setup-day close (this row’s target) by its deadline, re-checked at every daily rebuild from the setup-day chance, the move still needed measured against the stock’s volatility over the days left, the change since the setup day and the days gone. Setup day: the chance on the setup day, from a model fitted on past setup days of this table on many well-documented technical factors (momentum, short-term reversal, distance from the 52-week high and low, moving-average trend, volatility and squeeze, volume and on-balance volume, RSI, RSI-2, stochastic, Williams %R, ADX, MACD, TradingView’s ratings, market breadth and relative strength), the setups and rules, the market and the stock’s volatility. “Very strong”: the setup day was in the top 10% of past setup days by that chance AND the chance now is still at least as high as that level; “Strong”: the same with the top 25%. The tag is dropped as soon as the chance now falls below its level. A tag is used only where such cases reached the goal clearly more often on the check years.';
    const edgeM = (side) => (HX.d && HX.d.edge ? HX.d.edge['setup_' + side] : null);
    const edgeOn = (side) => { const m = edgeM(side); return !!(m && Object.values(m.tiers || {}).some((t) => t.passed)); };
    const TAGS = { very_strong: ['Very strong', 'b2'], strong: ['Strong', 'b1'] };
    // the tag shown now: the daily re-check when it is in use (edge_live), otherwise the setup-day tag
    const curTag = (r) => (r.edge_live ? r.edge_live.tag : (r.edge ? r.edge.tag : null));
    const edgeVal = (r) => (r.edge_live && r.edge_live.p != null ? r.edge_live.p : (r.edge ? r.edge.p : null));
    // since 8 Dec 2026: only Very strong is a fall signal; the fall model's Strong level shows as a grey “Watch” (not a signal)
    const tagName = (t, side) => (side === 'fall' && t === 'strong' ? 'Watch' : TAGS[t] ? TAGS[t][0] : 'Normal');
    const sigTag = (r, side) => { const t = curTag(r); return side === 'fall' ? (t === 'very_strong' ? t : null) : (t || null); };
    const sideOf = (r) => (r.rules ? 'fall' : 'rise');
    const bandsOf = (side) => { const m = edgeM(side); return (m && m.bands) || null; };
    // rise rows whose setup-day close was 25% or more above the 50-day average get no tag (edge_model.STRETCH)
    const stretchedRow = (r) => !!((r.edge && r.edge.stretched != null) || (r.edge_live && r.edge_live.why === 'stretched'));
    const STRETCH_TXT = 'more than 25% above its 50-day average: falls of 20% are more common';
    const oppLine = (side, tg) => { const B = bandsOf(side), b = B && B[tg]; return b && b.other != null ? (side === 'rise' ? 'fell 20% instead: ' : 'rose 20% instead: ') + pct(b.other) : ''; };
    const watchTip = () => { const B = bandsOf('fall'), b = B && B.strong; return 'Watch: the Strong level of the fall model. It is not counted as a fall signal' + (b && b.hit != null ? ': on the walk-forward check it reached −20% within 42 trading days in only ' + pct(b.hit) + ' of cases, and in ' + pct(b.other) + ' the stock rose 20% instead.' : '.'); };
    const LIVE_WHY = { reached: 'Goal reached', deadline: 'Deadline passed' };
    const tagTip = (t, side) => (t === 'very_strong' ? 'Top 10% of past setup days by the chance of ' + goal(side) + ', and the chance now is still at that level.' : 'Top 25% of past setup days by the chance of ' + goal(side) + ', and the chance now is still at that level.');
    const edgeCol = (side) => ({ k: 'edge', label: 'Signal strength (chance of ' + goal(side) + ')', cls: 'sm', dir: -1, val: edgeVal, tip: edgeTip(side),
      cell: (r) => {
        const e = r.edge, L = r.edge_live; if (!e || e.p == null) return tdL(['—'], 'sm');
        const lk = e.linked && e.linked.length && sigTag(r, side) ? 'moves with ' + e.linked.slice(0, 3).join(', ') + (e.linked.length > 3 ? ' and ' + (e.linked.length - 3) + ' more tagged' : '') + ' (one bet)' : '';
        const x = tdL(L ? [L.p != null ? 'Chance now: ' + pct(L.p) : (LIVE_WHY[L.why] || '—'), 'Setup day: ' + tagName(e.tag, side) + ', chance ' + pct(e.p), L.why === 'below' ? (side === 'fall' && e.tag === 'strong' ? 'Watch' : 'Tag') + ' dropped: the chance now is below its level' : '', lk]
                           : ['Chance of ' + goal(side) + ': ' + pct(e.p) + ' (setup day)', r.edge_now && r.edge_now.p != null ? 'now: ' + pct(r.edge_now.p) : '', lk], 'sm');
        if (edgeOn(side) && !(L && LIVE_WHY[L.why])) {
          // the tag chip, and under it how often that tag level was followed by the opposite 20% move on the walk-forward check
          const tg = curTag(r), t = TAGS[tg], s0 = el('span', 'hsx-ml', '');
          if (side === 'rise' && stretchedRow(r)) { s0.appendChild(el('span', 'hsx-sub', 'Normal')); s0.appendChild(el('span', 'hsx-sub hsx-wrap', STRETCH_TXT)); }
          else if (side === 'fall' && tg === 'strong') { s0.appendChild(chip('Watch', 'n', watchTip())); const o = oppLine(side, tg); if (o) s0.appendChild(el('span', 'hsx-sub', o)); }
          else if (t) {
            s0.appendChild(chip(t[0], side === 'rise' ? t[1] : 'e2', L ? tagTip(tg, side) : (tg === 'very_strong' ? 'In the top 10% of past setup days by the chance of ' + goal(side) + '.' : 'In the top 25% of past setup days by the chance of ' + goal(side) + '.')));
            const o = oppLine(side, tg); if (o) s0.appendChild(el('span', 'hsx-sub', o));
          } else s0.appendChild(el('span', 'hsx-sub', 'Normal'));
          x.insertBefore(s0, x.firstChild);
        }
        return x;
      } });
    const UP_ALL = [
      edgeCol('rise'),
      { k: 'name', label: 'Stock', val: (r) => r.name, cell: nameTd },
      { k: 'market', label: 'Market', cls: 'sec', val: (r) => r.market, cell: (r) => r.market },
      { k: 'sd', label: 'Setup day', dir: -1, val: (r) => r.setup_day, cell: (r) => tdL([dT(r.setup_day), r.days_since === 0 ? 'latest close' : r.days_since + ' trading day' + (r.days_since === 1 ? '' : 's') + ' ago'], 'sm'), tip: 'The day the setup started (the earliest start within the last 42 trading days). Target, deadline and typical date count from it; the row stays until the deadline.' },
      { k: 'setups', label: 'Matching setups (historical success rate)', cls: 'sm', dir: -1, val: (r) => r.setups.length, cell: (r) => {
        const x = el('td', 'sm');
        r.setups.forEach((m) => { const d = el('span', 'hsx-ml', sname(m.setup) + ' · ' + (m.rate == null ? 'too few cases' : pct(m.rate, 1) + ' of ' + m.n) + (m.run_start < r.setup_day ? ' · since ' + dT(m.run_start, false) : '') + (m.today ? '' : ' · not on the latest close') + ' '); if (isNew(m.setup)) d.appendChild(chip('⚠ new setup', 'am', NEW_WARN)); x.appendChild(d); });
        return x; }, tip: 'Every setup the stock matched since the setup day, highest historical success rate first.' },
      { k: 'rate', label: 'Highest historical success rate', cls: 'sm', dir: -1, val: (r) => rate(r.best), cell: (r) => { const t = stat(r.best); return tdL(t && t.n >= 30 ? [pct(t.hits / t.n, 1) + ' of ' + t.n, 'same-volatility base ' + pct(t.matched, 1)] : ['too few cases'], 'sm'); }, tip: 'From the latest monthly study of “Setups before 20% rises”, all markets together.' },
      { k: 'est', label: 'Estimated success rate', cls: 'sm', dir: -1, val: (r) => (r.est ? r.est.est : null), cell: (r) => {
        if (!r.est) return tdL(['—'], 'sm');
        const x = tdL([pct(r.est.est), 'range ' + Math.round(r.est.lo * 100) + '–' + Math.round(r.est.hi * 100) + '%', (r.est.n == null ? '' : r.est.n.toLocaleString('en-GB') + ' past cases of ' + sname(r.est.setup))], 'sm');
        if (r.est.kind !== 'model') { x.firstChild.append(' ', chip('setup average', 'n', 'The model did not score better than the setup’s own historical success rate on the check years, so that rate is shown.')); }
        return x; }, tip: 'The same estimate as Table C on the Strategy tab, with the inputs known on the setup day. The range is the typical gap between estimated and actual rates on the check years.' },
      { k: 'tgt', label: 'Target price', cls: 'num sm', val: (r) => r.target, cell: (r) => tdL([px(r.target, r.cur), 'needs ' + sg(r.target / nowPx(r) - 1) + ' from now'], 'num sm'), tip: 'The close on the setup day plus 20%.' },
      { k: 'typ', label: 'Typical date if reached', cls: 'sm', val: (r) => (r.typ ? r.typ[1] : null), cell: (r) => (r.typ ? tdL([dT(r.typ[1]), dT(r.typ[0], false) + ' – ' + dT(r.typ[2])], 'sm') : tdL(['—'], 'sm')), tip: 'Among past cases of this setup that reached +20%, half got there by this date. It is not a forecast that this stock will reach the target.' },
      { k: 'dl', label: 'Deadline', cls: 'sm', val: (r) => r.deadline, cell: (r) => { const n = daysLeft(r); const x = tdL([dT(r.deadline), n == null ? '' : n <= 0 ? 'passed' : n + ' trading days left'], 'sm'); if (n != null && n < 10) x.classList.add('hsx-am'); return x; }, tip: 'Setup day plus 42 trading days on the stock’s exchange. After that the setup counts as missed.' },
      { k: 'since', label: 'This stock since the setup day', cls: 'num', dir: -1, val: (r) => nowPx(r) / r.setup_close - 1, cell: (r) => tdL([sg(nowPx(r) / r.setup_close - 1), 'from ' + px(r.setup_close, r.cur)], 'num') },
    ].concat(FC_COLS).concat([
      { k: 'px', label: 'Price now', cls: 'num sec', val: (r) => nowPx(r), cell: (r) => px(nowPx(r), r.cur) },
      { k: 'inv', label: 'Invalidation level (distance)', cls: 'sm', val: (r) => r.levels.invalid, cell: (r) => (r.levels.invalid == null ? '—' : px(r.levels.invalid, r.cur) + ' (' + sg(nowPx(r) / r.levels.invalid - 1) + ')'), tip: 'The level of the highest-rate setup, set on its first day in the window. Below it the setup no longer holds; the row is flagged at once.' },
      { k: 'st', label: 'Status', val: (r) => r.status, cell: (r) => { const x = el('td'); x.appendChild(upStatus(r)); return x; } },
    ]);
    const CW = { edge: 'wide', setups: 'list', rules: 'list', est: 'mid', e10: 'mid', rate: 'mid', tgt: 'mid' };   // column-width classes (CSS in patch_column_widths.py)
    const UP_COLS = arrange(UP_ALL.map((c) => Object.assign(c, { w: c.w || CW[c.k] })), ['name', 'st', 'edge', 'px', 'tgt', 'inv', 'since', 'sd', 'typ', 'dl', 'est', 'rate'].concat(FCK, ['market', 'setups']));
    const upFoot = (c) => {
      if (c.k === 'name') { const x = el('td', null, 'All stocks, any day'); x.colSpan = 1; return x; }
      if (/^m\d$/.test(c.k) && HX.st) return monthCell(HX.st.base_paths.All, +c.k.slice(1), 'above');
      if (c.k === 'setups') return el('td', 'sm', 'comparison: every stock in the study list on every day');
      return el('td');
    };
    function box() { const w = el('div'); w.style.maxWidth = '72rem'; w.style.position = 'sticky'; w.style.left = '0'; return w; }
    const upDetail = (r) => {
      const w = box();
      const op = otherPara(r, 'rise'); if (op) w.appendChild(op);
      w.appendChild(para(r.name + ' · ' + r.market + ' · ' + r.size + ' cap · setup day ' + dT(r.setup_day) + ' at a close of ' + px(r.setup_close, r.cur) + ' · target ' + px(r.target, r.cur) + ' · deadline ' + dT(r.deadline) + ' · latest close ' + px(r.last_close, r.cur) + ' on ' + dT(r.last_date) + (r.earnings_next ? ' · next earnings ' + dT(r.earnings_next) + ' (TradingView)' : '') + '.'));
      r.setups.forEach((m) => {
        const h = para(sname(m.setup) + ' · historical success rate ' + (m.rate == null ? 'too few cases' : pct(m.rate, 1) + ' of ' + m.n) + ' · matched on ' + m.days.map((d) => dT(d, false)).join(', ') + (m.run_start < m.first ? ' (run started ' + dT(m.run_start) + ')' : '') + ' · conditions on the latest close:'); h.style.color = 'var(--color-fg)'; h.style.marginTop = '10px';
        w.append(h, checklist(m.conds), para('Levels set on ' + dT(m.first) + ': breakout ' + px(m.levels.breakout, r.cur) + ' · support ' + px(m.levels.support, r.cur) + ' · resistance ' + (m.levels.resistance == null ? 'none overhead' : px(m.levels.resistance, r.cur)) + ' · invalidation ' + px(m.levels.invalid, r.cur) + '.'));
        if (isNew(m.setup)) { const x = para('⚠ ' + NEW_WARN); x.classList.add('hsx-warn'); w.appendChild(x); }
      });
      if (HX.st && HX.st.up_paths[r.best]) {
        const P = HX.st.up_paths[r.best], vb = r.vb == null ? null : HX.st.base_paths.by_vb[String(r.vb)];
        w.appendChild(para('For reference, history rather than a forecast: what followed past cases of ' + sname(r.best) + ' (median change from the setup-day close · share above it · cases):'));
        w.appendChild(mini([''].concat(MONTHS), [pathRow('All years', P.All.all, 'above'), pathRow('Build years (before ' + dT(HX.st.period.split) + ')', P.All.build, 'above'), pathRow('Check years (from ' + dT(HX.st.period.split) + ')', P.All.check, 'above'), pathRow(r.market + ' only', P[r.market] && P[r.market].all, 'above'), pathRow('All stocks, any day, same volatility', vb, 'above')]));
      }
      w.appendChild(fcTable(r));
      w.appendChild(readings(r));
      return w;
    };
    const drawUp = table('hsx-up-t', HX.up, { cols: () => (HX.up.cnt === 'all' ? UP_COLS : nearCols('up')), rows: () => (HX.up.cnt === 'all' ? upRows() : nearRows('up')),
      detail: (r) => (r._near ? nearDetail('up')(r) : upDetail(r)), foot: null, footOn: () => false });
    const drawUpW = table('hsx-upw-t', HX.upw, { cols: () => UP_COLS, rows: upWatch, detail: (r) => upDetail(r), foot: null, footOn: () => false });

    // ---- fall table
    const FMODEL_TIP = 'Estimated from past cases with the same method as the upside estimate (fitted on the build years only, kept only if it beat the plain rule rate on the check years, never above the highest actual group rate, rounded to 5%).';
    const fallPaths = (r) => (HX.st && HX.st.fall.paths[r.best] ? HX.st.fall.paths[r.best].All.all : null);
    const estCell = (e) => (!e ? tdL(['—'], 'sm') : (() => { const x = tdL([pct(e.est), 'range ' + Math.round(e.lo * 100) + '–' + Math.round(e.hi * 100) + '%'], 'sm'); if (e.kind !== 'model') x.firstChild.append(' ', chip('rule average', 'n')); return x; })());
    const fstat = (k, col) => (HX.st && HX.st.fall.rules[k] && HX.st.fall.rules[k].results.all[col]) || null;
    const estCell2 = (e, k) => { if (!e) return tdL(['—'], 'sm'); const t = fstat(k, 'fall'); const x = tdL([pct(e.est), 'range ' + Math.round(e.lo * 100) + '–' + Math.round(e.hi * 100) + '%', t && t.n ? t.n.toLocaleString('en-GB') + ' past cases of ' + fname(k) : ''], 'sm'); if (e.kind !== 'model') x.firstChild.append(' ', chip('rule average', 'n', 'The model did not score better than the rule’s own historical rate on the check years, so that rate is shown.')); return x; };
    const ftgt = (r) => r.setup_close * (1 - 0.20);
    const FALL_ALL = [
      edgeCol('fall'),
      { k: 'name', label: 'Stock', val: (r) => r.name, cell: nameTd },
      { k: 'market', label: 'Market', cls: 'sec', val: (r) => r.market, cell: (r) => r.market },
      { k: 'sd', label: 'Setup day', dir: -1, val: (r) => r.setup_day, cell: (r) => tdL([dT(r.setup_day), r.days_since === 0 ? 'latest close' : r.days_since + ' trading day' + (r.days_since === 1 ? '' : 's') + ' ago'], 'sm'), tip: 'The day the fall setup started (the earliest start within the last 42 trading days). Target, deadline and typical date count from it; the row stays until the deadline.' },
      { k: 'rules', label: 'Matching fall setups (historical rate of a 20% fall in 2 months)', cls: 'sm', dir: -1, val: (r) => r.rules.length, cell: (r) => { const x = el('td', 'sm'); r.rules.forEach((m) => { const d = el('span', 'hsx-ml', fname(m.rule) + ' · ' + pct(m.rate, 1) + ' of ' + m.n + (m.run_start < r.setup_day ? ' · since ' + dT(m.run_start, false) : '') + (m.today ? '' : ' · not on the latest close') + ' '); if (m.passed === false) d.appendChild(chip('did not pass the test', 'n', 'Shown for information only: this rule was no better than any stock with the same volatility.')); x.appendChild(d); }); return x; }, tip: 'Every fall setup the stock matched in the last 10 trading days, highest historical rate first.' },
      { k: 'rate', label: 'Highest historical rate of a 20% fall in 2 months', cls: 'sm', dir: -1, val: (r) => { const t = fstat(r.best, 'fall'); return t && t.n >= 30 ? t.rate : null; }, cell: (r) => { const t = fstat(r.best, 'fall'); return tdL(t && t.n >= 30 ? [pct(t.hits / t.n, 1) + ' of ' + t.n, 'same-volatility base ' + pct(t.matched, 1)] : ['too few cases'], 'sm'); }, tip: 'From the latest monthly study of the fall rules, all markets together.' },
      { k: 'est', label: 'Estimated rate: fall of 20% within 2 months', cls: 'sm', dir: -1, val: (r) => (r.est ? r.est.est : null), cell: (r) => estCell2(r.est, r.best), tip: FMODEL_TIP },
      { k: 'tgt', label: 'Target price', cls: 'num sm', val: (r) => ftgt(r), cell: (r) => { const p = nowPx(r); return tdL([px(ftgt(r), r.cur), p <= ftgt(r) ? 'already 20% under the setup-day close' : 'needs ' + sg(ftgt(r) / p - 1) + ' from now'], 'num sm'); }, tip: 'The close on the setup day minus 20%.' },
      { k: 'typ', label: 'Typical date if the fall comes', cls: 'sm', val: (r) => (r.typ ? r.typ[1] : null), cell: (r) => (r.typ ? tdL([dT(r.typ[1]), dT(r.typ[0], false) + ' – ' + dT(r.typ[2], false)], 'sm') : tdL(['—'], 'sm')), tip: 'Among past cases of this rule that did fall 20% within two months, half got there by this date (the range holds the middle half). It is not a forecast that this stock will fall.' },
      { k: 'dl', label: 'Deadline', cls: 'sm', val: (r) => r.deadline, cell: (r) => { const n = daysLeft(r); const x = tdL([dT(r.deadline), n == null ? '' : n <= 0 ? 'passed' : n + ' trading days left'], 'sm'); if (n != null && n < 10) x.classList.add('hsx-am'); return x; }, tip: 'Setup day plus 42 trading days (two months) on the stock’s exchange. After that the setup counts as missed.' },
      { k: 'since', label: 'This stock since the setup day', cls: 'num', dir: -1, val: (r) => nowPx(r) / r.setup_close - 1, cell: (r) => tdL([sg(nowPx(r) / r.setup_close - 1), 'from ' + px(r.setup_close, r.cur)], 'num') },
    ].concat(FC_COLS).concat([
      { k: 'px', label: 'Price now', cls: 'num sec', val: (r) => nowPx(r), cell: (r) => px(nowPx(r), r.cur) },
      { k: 'inv', label: 'Invalidation level (distance)', cls: 'sm', val: (r) => r.level, cell: (r) => (r.level == null ? '—' : px(r.level, r.cur) + ' (' + sg(nowPx(r) / r.level - 1) + ')'), tip: 'The highest close of the 10 sessions up to the setup day. A close above it means the setup no longer holds; the row is flagged at once.' },
      { k: 'st', label: 'Status', val: (r) => r.status, cell: (r) => { const x = el('td'); const p = nowPx(r); x.appendChild(r.status === 'fell' ? chip('Fell 20%', 'e2', 'A close at least 20% under the setup-day close within 42 trading days.') : p > r.level ? chip('Above invalidation', 'n', 'The price is above the level where the setup no longer holds.') : liveChip(r, 'fall')); return x; } },
    ]);
    const FALL_COLS = arrange(FALL_ALL.map((c) => Object.assign(c, { w: c.w || CW[c.k] })), ['name', 'st', 'edge', 'px', 'tgt', 'inv', 'since', 'sd', 'typ', 'dl', 'est', 'rate'].concat(FCK, ['market', 'rules']));
    const fallFoot = (c) => (c.k === 'name' ? el('td', null, 'All stocks, any day') : /^m\d$/.test(c.k) && HX.st ? monthCell(HX.st.base_paths.All, +c.k.slice(1), 'below') : el('td'));
    const fallDetail = (r) => {
      const w = box();
      const op = otherPara(r, 'fall'); if (op) w.appendChild(op);
      w.appendChild(para(r.name + ' · ' + r.market + ' · setup day ' + dT(r.setup_day) + ' at ' + px(r.setup_close, r.cur) + ' · level ' + px(r.level, r.cur) + ' · deadline ' + dT(r.deadline) + ' · lowest close since ' + px(r.min_since, r.cur) + '.'));
      r.rules.forEach((m) => { const h = para(fname(m.rule) + ' · matched on ' + m.days.map((d) => dT(d, false)).join(', ') + ' · conditions on the latest close:'); h.style.color = 'var(--color-fg)'; w.append(h, checklist(m.conds)); });
      const P = HX.st && HX.st.fall.paths[r.best];
      if (P) {
        const a = P.All.all.filter((s) => s.n >= 30); const lo = a.length ? a.reduce((b, s, i) => (s.med < b.v ? { v: s.med, i: P.All.all.indexOf(s) } : b), { v: Infinity, i: -1 }) : null;
        if (lo && lo.i >= 0) w.appendChild(para('Lowest median point of the six months after past cases: ' + sg(lo.v) + ' in month ' + (lo.i + 1) + '.'));
        w.appendChild(para('For reference, history rather than a forecast: what followed past cases of this rule:'));
        w.appendChild(mini([''].concat(MONTHS), [pathRow('All years', P.All.all, 'below'), pathRow('Build years', P.All.build, 'below'), pathRow('Check years', P.All.check, 'below'), pathRow('All stocks, any day, same volatility', r.vb == null ? null : HX.st.base_paths.by_vb[String(r.vb)], 'below')]));
      }
      w.appendChild(fcTable(r));
      w.appendChild(readings(r));
      return w;
    };
    const fallCls = (r) => Object.assign(r, { _cls: (r.level != null && nowPx(r) > r.level && r.status !== 'fell') ? 'hsx-below' : '' });
    const fallBase = () => (HX.d ? (HX.d.fall_all || []).filter((r) => r._home !== false && inM(r, HX.fall)) : []);
    const fallRows = () => fallBase().filter((r) => strOk(r, 'fall', strOf('fall'))).map(fallCls);
    const fallWatch = () => (strOf('fall') === 'all' ? [] : fallBase().filter((r) => !sigTag(r, 'fall')).map(fallCls));
    const drawFall = table('hsx-fall-t', HX.fall, { cols: () => (HX.fall.cnt === 'all' ? FALL_COLS : nearCols('fall')), rows: () => (HX.fall.cnt === 'all' ? fallRows() : nearRows('fall')),
      detail: (r) => (r._near ? nearDetail('fall')(r) : fallDetail(r)), foot: null, footOn: () => false });
    const drawFallW = table('hsx-fallw-t', HX.fallw, { cols: () => FALL_COLS, rows: fallWatch, detail: (r) => fallDetail(r), foot: null, footOn: () => false });

    // ---- finished setups: rows of both tables whose deadline has passed and that no longer match (holdings_setups.py -> data/holdings_setups_done.json),
    // with everything they showed on their last day in their table, the table they came from and whether they reached the goal by the deadline
    const FROM = { rise: ['Rise table (+20%)', 'b1', 'From “Rise setups in your holdings (+20% within 42 trading days)”.'], fall: ['Fall table (−20%)', 'e1', 'From “Fall patterns in your holdings (−20% within two months)”.'] };
    const END_TXT = { reached: 'Reached +20%', below: 'Below invalidation', still: 'Still matching', gone: 'No longer matching', fell: 'Fell 20%', above: 'Above invalidation' };
    const dKey = (r) => r.side + '|' + r.sym + '|' + r.setup_day;
    const doneAll = () => (HX.dd && HX.dd.done ? HX.dd.done : []);
    const doneRows = () => doneAll().filter((r) => inM(r, HX.dn) && (HX.dn.from === 'all' || r.side === HX.dn.from) && (HX.dn.res === 'all' || (HX.dn.res === 'yes') === !!(r.outcome && r.outcome.achieved))).map((r) => Object.assign(r, { _cls: '' }));
    const dTgt = (r) => (r.side === 'rise' ? r.target : r.setup_close * (1 - 0.20));
    const dInv = (r) => (r.side === 'rise' ? (r.levels ? r.levels.invalid : null) : r.level);
    const resCell = (r) => {
      const o = r.outcome || {}, rise = r.side === 'rise', x = el('td', 'sm');
      x.appendChild(o.achieved ? chip(rise ? 'Yes: reached +20%' : 'Yes: fell 20%', rise ? 'b2' : 'e2', 'A close at least 20% ' + (rise ? 'above' : 'below') + ' the setup-day close by the deadline.') : chip(rise ? 'No: missed +20%' : 'No: did not fall 20%', 'n', 'No close 20% ' + (rise ? 'above' : 'below') + ' the setup-day close by the deadline.'));
      if (o.achieved && o.hit_date) x.appendChild(el('span', 'hsx-sub', 'on ' + dT(o.hit_date) + (o.hit_after ? ' (trading day ' + o.hit_after + ' of 42)' : '')));
      if (o.best != null) x.appendChild(el('span', 'hsx-sub', (rise ? 'highest close ' : 'lowest close ') + sg(o.best) + (o.best_date ? ' on ' + dT(o.best_date, false) : '')));
      if (o.from_snapshot) x.appendChild(el('span', 'hsx-sub', 'judged on the table’s last reading (no daily bars)'));
      else if (o.complete === false) x.appendChild(el('span', 'hsx-sub', 'closes up to ' + dT(o.end_date, false) + ' only'));
      return x;
    };
    const fcSnapCell = (r, m) => {
      const h = r.fc_snap; if (!h || !h.fc) return tdL(['—'], 'hsx-mo sec');
      const x = h.fc[m], b = h.last_close;
      return tdL([px(b * Math.exp(x.q[1]), r.cur) + ' (' + sg(Math.exp(x.q[1]) - 1) + ')', px(b * Math.exp(x.q[0])) + ' – ' + px(b * Math.exp(x.q[2])), 'by ' + dT(x.date) + (x.kind === 'model' ? '' : ' · no-signal')], 'hsx-mo');
    };
    const edgeR = edgeCol('rise'), edgeF = edgeCol('fall');
    const DONE_ALL = [
      { k: 'name', label: 'Stock', val: (r) => r.name, cell: (r) => { const c = nameTd(r); if (r.held_now === false) c.appendChild(el('span', 'hsx-sub', 'no longer held')); return c; } },
      { k: 'from', label: 'Came from', val: (r) => r.side, cell: (r) => { const x = el('td'); const f = FROM[r.side]; x.appendChild(chip(f[0], f[1], f[2])); return x; }, tip: 'Which of the two tables above the row was in.' },
      { k: 'res', label: 'Goal reached by the deadline?', cls: 'sm', w: 'mid', dir: -1, val: (r) => (r.outcome ? (r.outcome.achieved ? 1 : 0) : null), cell: resCell, tip: 'Rise table: a close at least 20% above the setup-day close within 42 trading days. Fall table: a close at least 20% below it within 42 trading days. Judged on the same daily closes as the tables.' },
      { k: 'end', label: 'Status on its last day in the table', cls: 'sm', w: 'mid', val: (r) => r.end_status, cell: (r) => tdL([END_TXT[r.end_status] || r.end_status || '—', r.seen ? 'on ' + dT(r.seen) : '', r.moved ? 'moved here ' + dT(r.moved, false) : ''], 'sm'), tip: 'The Status column as the table last showed it. A row moves here the day after its deadline, or later if it still matched then, once it no longer does.' },
      { k: 'edge', label: 'Signal strength (chance of its goal)', cls: 'sm', dir: -1, w: 'wide', val: (r) => (r.edge ? r.edge.p : null), cell: (r) => (r.side === 'rise' ? edgeR : edgeF).cell(r), tip: 'As the table showed it on its last day: the chance of the table’s goal on the setup day and the tag it had then, and the chance now or why it no longer applied (goal reached or deadline passed).' },
      { k: 'px', label: 'Price now', cls: 'num sec', val: (r) => nowPx(r), cell: (r) => tdL([px(nowPx(r), r.cur), sg(nowPx(r) / r.setup_close - 1) + ' since the setup day'], 'num sec') },
      { k: 'tgt', label: 'Target price', cls: 'num sm', val: (r) => dTgt(r), cell: (r) => tdL([px(dTgt(r), r.cur), r.side === 'rise' ? 'setup-day close + 20%' : 'setup-day close − 20%'], 'num sm') },
      { k: 'atdl', label: 'Close at the deadline', cls: 'num', dir: -1, val: (r) => (r.outcome ? r.outcome.end_chg : null), cell: (r) => { const o = r.outcome || {}; return o.end_close == null ? tdL(['—'], 'num') : tdL([px(o.end_close, r.cur), sg(o.end_chg) + ' since the setup day', 'on ' + dT(o.end_date, false)], 'num'); }, tip: 'The close on the deadline day (or the last close before it) and its change from the setup-day close.' },
      { k: 'sd', label: 'Setup day', dir: -1, val: (r) => r.setup_day, cell: (r) => tdL([dT(r.setup_day), 'close ' + px(r.setup_close, r.cur)], 'sm') },
      { k: 'typ', label: 'Typical date if reached', cls: 'sm', val: (r) => (r.typ ? r.typ[1] : null), cell: (r) => (r.typ ? tdL([dT(r.typ[1]), dT(r.typ[0], false) + ' – ' + dT(r.typ[2], false)], 'sm') : tdL(['—'], 'sm')), tip: 'As the table showed it: among past cases that reached the goal, half got there by this date.' },
      { k: 'dl', label: 'Deadline', cls: 'sm', dir: -1, val: (r) => r.deadline, cell: (r) => tdL([dT(r.deadline), '42 trading days after the setup day'], 'sm') },
    ].concat(MONTHS.map((lab, m) => ({ k: 'f' + m, label: 'Forecast: month ' + (m + 1), cls: 'hsx-mo', dir: -1, val: (r) => (r.fc_snap && r.fc_snap.fc ? Math.exp(r.fc_snap.fc[m].q[1]) - 1 : null), cell: (r) => fcSnapCell(r, m), tip: 'The forecast the table showed on the row’s last day in it (from the close of that day): middle number, change and the range that held about half of the outcomes.' }))).concat([
      { k: 'market', label: 'Market', cls: 'sec', val: (r) => r.market, cell: (r) => r.market },
      { k: 'setups', label: 'Matching setups or fall rules (historical rate)', cls: 'sm', w: 'list', dir: -1, val: (r) => (r.side === 'rise' ? r.setups : r.rules || []).length, cell: (r) => {
        const x = el('td', 'sm');
        if (r.side === 'rise') r.setups.forEach((m) => { const d = el('span', 'hsx-ml', sname(m.setup) + ' · ' + (m.rate == null ? 'too few cases' : pct(m.rate, 1) + ' of ' + m.n) + ' '); if (isNew(m.setup)) d.appendChild(chip('⚠ new setup', 'am', NEW_WARN)); x.appendChild(d); });
        else (r.rules || []).forEach((m) => { const d = el('span', 'hsx-ml', fname(m.rule) + ' · ' + pct(m.rate, 1) + ' of ' + m.n + ' '); if (m.passed === false) d.appendChild(chip('did not pass the test', 'n')); x.appendChild(d); });
        return x; } },
      { k: 'rate', label: 'Highest historical rate', cls: 'sm', w: 'mid', dir: -1, val: (r) => (r.side === 'rise' ? rate(r.best) : (() => { const t = fstat(r.best, 'fall'); return t && t.n >= 30 ? t.rate : null; })()), cell: (r) => {
        const t = r.side === 'rise' ? stat(r.best) : fstat(r.best, 'fall');
        return tdL(t && t.n >= 30 ? [pct(t.hits / t.n, 1) + ' of ' + t.n, 'same-volatility base ' + pct(t.matched, 1)] : ['too few cases'], 'sm'); } },
      { k: 'est', label: 'Estimated rate (as shown)', cls: 'sm', w: 'mid', dir: -1, val: (r) => (r.est ? r.est.est : null), cell: (r) => (r.side === 'rise' ? (r.est ? tdL([pct(r.est.est), 'range ' + Math.round(r.est.lo * 100) + '–' + Math.round(r.est.hi * 100) + '%'], 'sm') : tdL(['—'], 'sm')) : estCell2(r.est, r.best)), tip: 'The estimated chance of the goal that the table showed for this setup day.' },
      { k: 'inv', label: 'Invalidation level', cls: 'sm', val: (r) => dInv(r), cell: (r) => tdL([dInv(r) == null ? '—' : px(dInv(r), r.cur)], 'sm') },
    ]);
    const DONE_COLS = arrange(DONE_ALL, ['name', 'from', 'res', 'end', 'edge', 'px', 'tgt', 'inv', 'atdl', 'sd', 'typ', 'dl', 'est', 'rate'].concat(FCK, ['market', 'setups']));
    const doneDetail = (r) => {
      const w = box(), o = r.outcome || {}, rise = r.side === 'rise';
      w.appendChild(para(r.name + ' · ' + r.market + ' · came from the ' + (rise ? 'rise' : 'fall') + ' table · setup day ' + dT(r.setup_day) + ' at a close of ' + px(r.setup_close, r.cur) + ' · target ' + px(dTgt(r), r.cur) + ' · deadline ' + dT(r.deadline) + '. ' +
        (o.achieved ? 'It reached the goal: a close of ' + px(dTgt(r), r.cur) + ' or ' + (rise ? 'more' : 'less') + ' on ' + dT(o.hit_date) + ', trading day ' + o.hit_after + ' of 42.' : 'It did not reach the goal by the deadline.') +
        (o.best != null ? ' Its ' + (rise ? 'highest' : 'lowest') + ' close in the 42 trading days was ' + px(o.best_close, r.cur) + ' (' + sg(o.best) + ') on ' + dT(o.best_date) + '; ' : ' ') + (o.end_close != null ? 'on the deadline it closed at ' + px(o.end_close, r.cur) + ' (' + sg(o.end_chg) + ').' : '')));
      const items = rise ? r.setups : (r.rules || []);
      items.forEach((m) => {
        const h = para((rise ? sname(m.setup) : fname(m.rule)) + ' · matched on ' + m.days.map((d) => dT(d, false)).join(', ') + ' · conditions on its last day in the table (' + dT(r.last_date) + '):'); h.style.color = 'var(--color-fg)'; h.style.marginTop = '10px';
        w.append(h, checklist(m.conds));
        if (rise && m.levels) w.appendChild(para('Levels set on ' + dT(m.first) + ': breakout ' + px(m.levels.breakout, r.cur) + ' · support ' + px(m.levels.support, r.cur) + ' · resistance ' + (m.levels.resistance == null ? 'none overhead' : px(m.levels.resistance, r.cur)) + ' · invalidation ' + px(m.levels.invalid, r.cur) + '.'));
      });
      const h = r.fc_snap;
      if (h && h.fc) {
        const b = h.last_close, f = (q) => px(b * Math.exp(q[1]), r.cur) + ' (' + sg(Math.exp(q[1]) - 1) + '), ' + px(b * Math.exp(q[0])) + ' – ' + px(b * Math.exp(q[2]));
        w.appendChild(para('The forecast the table showed on its last day, from the close of ' + px(b, r.cur) + ' on ' + dT(h.last_date) + ':'));
        w.appendChild(mini(['', ...h.fc.map((x, i) => 'Month ' + (i + 1) + ' · ' + dT(x.date, false))], [['Forecast', ...h.fc.map((x) => f(x.q))], ['No-signal forecast', ...h.fc.map((x) => f(x.base))]]));
      }
      if (r.tv && r.computed) w.appendChild(readings(r));
      return w;
    };
    const drawDone = table('hsx-dn-t', HX.dn, { cols: () => DONE_COLS, rows: doneRows, key: dKey, detail: doneDetail, foot: null, footOn: () => false });
    // the finished record by tag (8 Dec 2026), for the market selected above: the tag on the setup day (Very strong / Strong or Watch / no tag)
    // and the re-checked tag on every listed day (replayed by holdings_setups.py), each beside the rate of the same level on the walk-forward
    // check (edge_model.json), with the period the rows cover and a warning when they are few or from a short stretch of time
    function doneRecord() {
      const box = $('hsx-dn-rec'), all = doneAll().filter((r) => r.outcome && inM(r, HX.dn)), out = [];
      const p0 = (v) => (v == null ? '—' : Math.round(v * 100) + '%');
      const frac = (h, n, unit) => (n ? h + ' of ' + n + (unit || '') + ' (' + p0(h / n) + ')' : '—');
      ['rise', 'fall'].forEach((side) => {
        const rs = all.filter((r) => r.side === side); if (!rs.length) return;
        const m = edgeM(side) || {}, B = m.bands || {}, LS = (m.live || {}).shown || {};
        const nm = (t) => (t === 'none' ? 'No tag' : side === 'fall' && t === 'strong' ? 'Watch (Strong level)' : TAGS[t][0]);
        const hist = (b) => (b && b.hit != null ? p0(b.hit) : '—');
        const rows = [];
        const sec = (txt) => { const tr = el('tr'); const c = el('td', 'sec', txt); c.colSpan = 3; tr.appendChild(c); rows.push(tr); };
        const line = (a, b, c) => { const tr = el('tr'); [a, b, c].forEach((v) => tr.appendChild(el('td', null, v))); rows.push(tr); };
        sec('Tag on the setup day');
        ['very_strong', 'strong', 'none'].forEach((tg) => { const g = rs.filter((r) => (((r.edge || {}).tag) || 'none') === tg); line(nm(tg), frac(g.filter((r) => r.outcome.achieved).length, g.length), hist(B[tg])); });
        line('All', frac(rs.filter((r) => r.outcome.achieved).length, rs.length), hist(m.check && m.check.all));
        const rc = rs.filter((r) => r.recheck);
        if (rc.length) {
          sec('Re-checked tag (each row and day, judged at its deadline)');
          ['very_strong', 'strong', 'none'].forEach((tg) => { const dsum = rc.reduce((a, r) => a + ((r.recheck[tg] || [0, 0])[0]), 0), hsum = rc.reduce((a, r) => a + ((r.recheck[tg] || [0, 0])[1]), 0); line(nm(tg), frac(hsum, dsum, ' days'), hist(LS[tg])); });
        }
        const t = el('table', 'hsx-mini'), hr = el('tr');
        ['', 'Finished rows: goal reached', 'History'].forEach((x) => hr.appendChild(el('th', null, x)));
        t.appendChild(hr); rows.forEach((x) => t.appendChild(x));
        const days = rs.map((r) => r.setup_day).sort(), first = days[0], last = days[days.length - 1];
        const span = (new Date(last + 'T12:00:00Z') - new Date(first + 'T12:00:00Z')) / 864e5;
        const div = el('div');
        div.appendChild(el('h4', null, side === 'rise' ? 'Rise table: reached +20% by the deadline' : 'Fall table: fell 20% by the deadline'));
        div.appendChild(t);
        div.appendChild(el('p', 'hs-note', 'Setup days ' + dT(first, false) + ' to ' + dT(last) + ' · ' + rs.length + (rs.length === 1 ? ' row' : ' rows') + (HX.dn.mkt === 'All' ? '' : ', ' + HX.dn.mkt + ' only') +
          '. History: the same level on the walk-forward check' + (m.bands_period ? ' (setup days ' + dT(m.bands_period[0]) + ' to ' + dT(m.bands_period[1]) + ')' : '') + '.' +
          (rc.length ? ' The re-checked tags are replayed with the current re-check on ' + (rc.length === rs.length ? 'every row' : rc.length + ' of the ' + rs.length + ' rows') + ' (the daily re-check has been live since 3 Dec 2026).' : '')));
        if (rs.length < 30 || span < 91) {
          const w = el('p', 'hs-note hsx-warn', '⚠ ' + (rs.length < 30 ? 'Only ' + rs.length + (rs.length === 1 ? ' finished row' : ' finished rows') : rs.length + ' finished rows') + (span < 91 ? (rs.length < 30 ? ', and their' : ', but their') + ' setup days span ' + (span < 14 ? Math.max(1, Math.round(span)) + (Math.round(span) <= 1 ? ' day' : ' days') : Math.round(span / 7) + ' weeks') + ' (under 3 months)' : '') + ': rates this few or this close together mostly reflect one market phase and can be far from the history beside them.');
          div.appendChild(w);
        }
        out.push(div);
      });
      box.replaceChildren(...out);
    }
    function doneSummary() {
      const all = doneAll(), parts = [];
      ['rise', 'fall'].forEach((side) => {
        const rs = all.filter((r) => r.side === side && r.outcome); if (!rs.length) return;
        const hit = rs.filter((r) => r.outcome.achieved).length;
        const ests = rs.filter((r) => r.est && r.est.est != null), eds = rs.filter((r) => r.edge && r.edge.p != null);
        const avg = (a, f) => a.reduce((s, x) => s + f(x), 0) / a.length;
        let t = (side === 'rise' ? 'Rise table: ' : 'Fall table: ') + hit + ' of ' + rs.length + ' finished setups ' + (side === 'rise' ? 'reached +20%' : 'fell 20%') + ' by the deadline (' + pct(hit / rs.length) + ')';
        if (ests.length) t += '; the estimated rate shown for them averaged ' + pct(avg(ests, (x) => x.est.est)) + (ests.length < rs.length ? ' (' + ests.length + ' with an estimate)' : '');
        if (eds.length) t += ' and the signal strength ' + pct(avg(eds, (x) => x.edge.p));
        ['very_strong', 'strong'].forEach((tg) => { const g = rs.filter((r) => r.edge && r.edge.tag === tg); if (g.length) t += '; tagged ' + tagName(tg, side) + (side === 'fall' && tg === 'strong' ? ' (Strong level)' : '') + ' on the setup day: ' + g.filter((r) => r.outcome.achieved).length + ' of ' + g.length; });
        parts.push(t + '.');
      });
      return parts.length ? parts.join(' ') + (all.length < 30 ? ' Still few cases, so these rates move a lot with each new one.' : '') : '';
    }
    function paintDone() {
      const st = HX.dn;
      const fromSel = $('hsx-dn-from'), resSel = $('hsx-dn-res'), all = doneAll();
      const cnt = (f) => all.filter((r) => inM(r, st) && f(r)).length;
      fromSel.replaceChildren(...[['all', 'Both tables (' + cnt(() => true) + ')'], ['rise', 'From the rise table (' + cnt((r) => r.side === 'rise') + ')'], ['fall', 'From the fall table (' + cnt((r) => r.side === 'fall') + ')']].map(([v, t]) => { const o = el('option', null, t); o.value = v; return o; }));
      fromSel.value = st.from;
      const cr = (yes) => all.filter((r) => inM(r, st) && (st.from === 'all' || r.side === st.from) && !!(r.outcome && r.outcome.achieved) === yes).length;
      resSel.replaceChildren(...[['all', 'Every result'], ['yes', 'Goal reached (' + cr(true) + ')'], ['no', 'Goal missed (' + cr(false) + ')']].map(([v, t]) => { const o = el('option', null, t); o.value = v; return o; }));
      resSel.value = st.res;
      document.querySelectorAll('#hsx-dn-tabs button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.m === st.mkt)));
      $('hsx-dn-note').textContent = 'Rows of the two tables above whose deadline (42 trading days after the setup day) has passed. A row moves here the day after its deadline, unless it still matches on the latest close; then it stays in its table until it no longer does. Each row keeps what its table showed on its last day there (signal strength, setups or rules and their conditions, estimates, target, typical date, levels and the six forecast columns), the table it came from and whether it reached its goal by the deadline, judged on the same daily closes as the tables. Only the price now is live. Click a row for the details.';
      $('hsx-dn-sum').textContent = doneSummary();
      // beside the headline: the share of finished setups that reached their goal by the deadline (“Goal reached by the deadline?”), rise and fall, for the selected market
      const rates = $('hsx-dn-rates'); rates.replaceChildren();
      ['rise', 'fall'].forEach((side) => {
        const rs = all.filter((r) => r.side === side && r.outcome && inM(r, HX.dn)); if (!rs.length) return;
        const hit = rs.filter((r) => r.outcome.achieved).length, where = HX.dn.mkt === 'All' ? 'all markets' : HX.dn.mkt + ' only';
        rates.appendChild(chip((side === 'rise' ? 'Rise goal (+20%) reached: ' : 'Fall goal (−20%) reached: ') + pct(hit / rs.length) + ' · ' + hit + ' of ' + rs.length, side === 'rise' ? 'b2' : 'e2',
          'Of the finished setups from the ' + (side === 'rise' ? 'rise table, the share with a close at least 20% above' : 'fall table, the share with a close at least 20% below') + ' the setup-day close by the deadline (42 trading days after the setup day); ' + where + '. Each row shows it in “Goal reached by the deadline?”.'));
      });
      doneRecord();
      const n = drawDone();
      $('hsx-dn-wrap').hidden = !n; $('hsx-dn-empty').hidden = !!n;
      $('hsx-dn-shown').textContent = n + (n === 1 ? ' setup shown' : ' setups shown');
      const listed = HX.d ? HX.d.up.concat(HX.d.fall_all || []) : [];
      const due = listed.filter((r) => !r.carried && r.deadline < todayIso()), next = listed.map((r) => r.deadline).filter((d) => d >= todayIso()).sort()[0];
      $('hsx-dn-empty').textContent = all.length ? 'No finished setups match these filters.' : (HX.dd ? 'No finished setups yet.' : 'Not available yet: the list is written by the daily rebuild.') +
        (due.length ? ' ' + due.length + (due.length === 1 ? ' row' : ' rows') + ' in the tables above passed ' + (due.length === 1 ? 'its' : 'their') + ' deadline (' + Array.from(new Set(due.map((r) => dT(r.deadline, false)))).join(', ') + '); they move here at the next morning rebuild (about 06:20 Stockholm time) unless they still match.' : next ? ' The next deadline in the tables above is ' + dT(next) + '; rows that no longer match move here at the rebuild after it.' : '');
    }
    $('hsx-dn-from').addEventListener('change', (e) => { HX.dn.from = e.target.value; HX.dn.open = null; paint(); });
    $('hsx-dn-res').addEventListener('change', (e) => { HX.dn.res = e.target.value; HX.dn.open = null; paint(); });

    // ---- filters: market buttons (like Table C) and how many conditions are met
    function options(kind) {
      const st = HX[kind], sel = $('hsx-' + kind + '-cnt'), save = st.cnt;
      const maxK = kind === 'up' ? 5 : 2;
      const nAll = kind === 'up' ? upBase().length : fallBase().length;
      const opts = [['all', (kind === 'up' ? 'All conditions met: a setup, until its deadline' : 'All conditions met: a fall setup, until its deadline') + ' (' + nAll + ')']];
      for (let k = 1; k <= maxK; k += 1) { st.cnt = String(k); opts.push([String(k), k + ' condition' + (k === 1 ? '' : 's') + ' of the ' + (kind === 'up' ? 'setup' : 'rule') + ' met on the latest close (' + nearRows(kind).length + ')']); }
      st.cnt = save;
      sel.replaceChildren(...opts.map(([v, t]) => { const o = el('option', null, t); o.value = v; return o; }));
      sel.value = st.cnt;
    }
    function tabs(kind) {
      const box = $('hsx-' + kind + '-tabs');
      MKTS.forEach((m) => { const b = el('button', null, m === 'All' ? 'All markets' : m); b.type = 'button'; b.dataset.m = m; b.addEventListener('click', () => { HX[kind].mkt = m; HX[kind].open = null; paint(); }); box.appendChild(b); });
    }
    tabs('up'); tabs('fall'); tabs('dn');
    function strOptions(kind) {
      const side = kind === 'up' ? 'rise' : 'fall', sel = $('hsx-' + kind + '-str'), st = HX[kind];
      const on = edgeOn(side) && st.cnt === 'all';
      sel.hidden = !on;
      if (!on) return;
      if (side === 'fall' && st.str === 'very') st.str = 'signals';
      const base = kind === 'up' ? upBase() : fallBase(), n = (v) => base.filter((r) => strOk(r, side, v)).length;
      const opts = side === 'rise' ? [['signals', 'Signals: Strong or Very strong (' + n('signals') + ')'], ['very', 'Very strong only (' + n('very') + ')'], ['all', 'All rows (' + n('all') + ')']]
        : [['signals', 'Signals: Very strong (' + n('signals') + ')'], ['all', 'All rows (' + n('all') + ')']];
      sel.replaceChildren(...opts.map(([v, t]) => { const o = el('option', null, t); o.value = v; return o; }));
      sel.value = st.str;
    }
    // the watchlist under each table: the rows without a signal today, collapsed until opened (it stays open across the minute refreshes)
    function watchPaint(kind) {
      const side = kind === 'up' ? 'rise' : 'fall', det = $('hsx-' + kind + '-watch'), rows = kind === 'up' ? upWatch() : fallWatch();
      det.hidden = !rows.length;
      if (!rows.length) return 0;
      $('hsx-' + kind + '-watch-sum').textContent = 'Watchlist: setups without a signal (' + rows.length + ')';
      const B = bandsOf(side), nb = B && B.none, sb = B && B.strong;
      $('hsx-' + kind + '-watch-note').textContent = side === 'rise'
        ? 'Rows with no Strong or Very strong tag today. The tag is re-checked at every daily rebuild, so a row can move up to the table above. A row whose setup-day close was ' + STRETCH_TXT + ', so it shows “Normal”.' + (nb && nb.hit != null ? ' On the walk-forward check, setup days without a tag reached +20% in ' + pct(nb.hit) + ' of cases and fell 20% instead in ' + pct(nb.other) + '.' : '')
        : 'Rows with no Very strong tag today, including the grey “Watch” rows: the fall model’s Strong level, which is not counted as a fall signal' + (sb && sb.hit != null ? ' (historically it reached −20% in only ' + pct(sb.hit) + ' of cases, and ' + pct(sb.other) + ' of the time the stock rose 20% instead)' : '') + '. The tag is re-checked at every daily rebuild, so a row can move up to the table above.' + (nb && nb.hit != null ? ' On the walk-forward check, setup days without a tag fell 20% in ' + pct(nb.hit) + ' of cases and rose 20% instead in ' + pct(nb.other) + '.' : '');
      return kind === 'up' ? drawUpW() : drawFallW();
    }
    const noSignal = (kind, where_, nw) => 'None of your holdings' + where_ + ' has a ' + (kind === 'up' ? 'Strong or Very strong' : 'Very strong') + ' signal today' + (nw ? '; the ' + nw + ' setup' + (nw === 1 ? '' : 's') + ' without one ' + (nw === 1 ? 'is' : 'are') + ' in the watchlist below.' : '.');
    ['up', 'fall'].forEach((kind) => $('hsx-' + kind + '-str').addEventListener('change', (e) => { HX[kind].str = e.target.value; HX[kind].open = null; paint(); }));
    const FNAME = { mom12_1: 'momentum (12 months, skipping the last)', r126: '6-month return', r63: '3-month return', r21: '1-month return (reversal)', r5: '1-week return (reversal)',
      from52h: 'distance from the 52-week high', from52l: 'distance from the 52-week low', vs50: 'distance from the 50-day average', vs200: 'distance from the 200-day average',
      slope50: 'slope of the 50-day average', slope200: 'slope of the 200-day average', above_200x: '50-day above the 200-day average', rv20: '20-day volatility', rv60: '60-day volatility',
      vratio: 'volatility contraction (20 vs 60 days)', bbw_pct: 'Bollinger-band squeeze', atr: 'daily range (ATR)', vr: 'volume vs its 50-day average', obv20: 'on-balance volume (20 days)',
      upvol20: 'up-day volume share', rsi: 'RSI 14', rsi2: 'RSI 2', stoch: 'stochastic', willr: 'Williams %R', macdn: 'MACD histogram', adx: 'ADX', di_gap: 'ADX direction (+DI minus −DI)',
      tv_ma: 'TradingView moving-average rating', tv_osc: 'TradingView oscillator rating', breadth: 'market breadth', mkt_r21: 'market’s 1-month return', mkt_r63: 'market’s 3-month return',
      rs63: 'relative strength vs the market', gap: 'opening gap', clv: 'close within the day’s range', engulf: 'engulfing candle', lrv20: 'volatility', latr: 'daily range' };
    function edgeNote(side) {
      const E = HX.d && HX.d.edge, m = edgeM(side);
      if (!E || !m) return 'Signal strength: the model has not been fitted yet (it is fitted in the monthly study).';
      const f = (v) => (v == null ? '—' : (v * 100).toFixed(1) + '%'), n_ = (v) => (v || 0).toLocaleString('en-GB');
      const what = side === 'rise' ? 'rose 20%' : 'fell 20%', opp = side === 'rise' ? 'fell 20%' : 'rose 20%';
      const T = m.tiers || {}, vs = (T.very_strong || {}).check || {}, st = (T.strong || {}).check || {}, L = (HX.d.live_tags || {})[side];
      const qs = (c) => { const v = Object.values(c.by_quarter || {}).filter((x) => x.n >= 10).map((x) => x.hit).sort((a, b) => a - b); return v.length ? [v[0], v[Math.floor((v.length - 1) / 2)], v[v.length - 1]] : [null, null, null]; };
      vs.worst_quarter = qs(vs)[0]; vs.median_quarter = qs(vs)[1]; vs.best_quarter = qs(vs)[2]; st.worst_quarter = qs(st)[0];
      const inputs = m.top.slice(0, 6).map((x) => FNAME[x.feature] || (x.feature.startsWith('f_') ? (x.feature.startsWith('f_f_') ? 'fall rule ' : 'setup ') + x.feature.replace(/^f_(f_)?/, '') : x.feature.startsWith('m_') ? 'market ' + x.feature.slice(2) : x.feature)).join(', ');
      let t = 'Signal strength: the chance of ' + goal(side) + ' within 42 trading days, from a model fitted on this table’s past setup days on many well-documented technical factors, the setups and rules, the market and the stock’s volatility (strongest inputs: ' + inputs + '), refitted every month on all data up to then. ';
      t += 'Tested the way it is used: for each quarter since ' + dT(E.cut) + ' it was refitted only on data known before that quarter. Then all setup days of this table ' + what + ' within 42 trading days in ' + f(m.check.all.hit) + ' of ' + n_(m.check.all.n) + ' cases; “Strong or very strong” (top 25%) in ' + f(st.hit) + ' of ' + n_(st.n) + ' (worst quarter ' + f(st.worst_quarter) + '); “Very strong” (top 10%) in ' + f(vs.hit) + ' of ' + n_(vs.n) + ' (by quarter from ' + f(vs.worst_quarter) + ' to ' + f(vs.best_quarter) + ', median ' + f(vs.median_quarter) + '; quarters with at least 10 cases). The chance shown is recalibrated on those results, so on past cases it matched what happened. ';
      t += 'Risk: the higher chances come mostly from more volatile stocks, so tagged cases also ' + opp + ' more often (' + f(st.other) + ' of the strong ones, against ' + f(m.check.all.other) + ' of all setup days)' + (side === 'fall' && st.other > st.hit ? ', for this table even more often than they ' + what + ': treat a fall tag as “a big move is likely”, not as a reliable call on the direction' : '') + '. Tagged holdings that move together (correlation 0.6 or more over 60 days) are marked “one bet”: they tend to win or lose together, so several of them are not several chances. ';
      // the holdings tables' rules on top of the model (8 Dec 2026) and the walk-forward numbers behind them
      const B = m.bands, f0 = (v) => (v == null ? '—' : Math.round(v * 100) + '%');
      if (side === 'rise' && m.stretch) {
        const S = m.stretch, b0 = S.before.very_strong, a0 = S.after.very_strong;
        t += S.use ? 'A rise tag is given only if the setup-day close is less than 25% above its 50-day average: on the same check quarters this kept “Very strong” at ' + f(a0.hit) + ' reaching +20% (' + f(b0.hit) + ' without the check) while the share that fell 20% instead went from ' + f(b0.other) + ' to ' + f(a0.other) + '; rows that fail it show “Normal”. '
          : 'The check “a rise tag only if the setup-day close is less than 25% above its 50-day average” was tested on the same quarters and is not used: “Very strong” would have reached +20% in ' + f(a0.hit) + ' (now ' + f(b0.hit) + ') and fallen 20% instead in ' + f(a0.other) + ' (now ' + f(b0.other) + '). ';
      }
      if (side === 'fall' && B && B.strong && B.strong.hit != null) t += 'Only “Very strong” counts as a fall signal. The Strong level is shown as a grey “Watch” and left out of the default view, the signal filter and the “one bet” notes: historically it reaches −20% only ' + f0(B.strong.hit) + ' of the time, and ' + f0(B.strong.other) + ' of the time the stock rises 20% instead. ';
      if (B && B.very_strong && B.very_strong.hit != null) {
        const lv = (k, nm) => nm + ' ' + f(B[k].hit) + ' (' + opp + ' instead: ' + f(B[k].other) + ', ' + n_(B[k].n) + ' setup days)';
        t += 'By tag level on the check quarters' + (m.bands_period ? ' (setup days ' + dT(m.bands_period[0]) + ' to ' + dT(m.bands_period[1]) + ')' : '') + ', the share that ' + what + ': ' + lv('very_strong', 'Very strong') + '; ' + lv('strong', side === 'rise' ? 'Strong' : 'Watch') + '; ' + lv('none', 'no tag') + '. Under each tag chip the table shows its share of the opposite move. ';
      }
      const LV = m.live, R = (HX.d.live_recheck || {})[side];
      if (LV && LV.passed && LV.tiers) {
        const a = LV.tiers.very_strong || {}, b = LV.tiers.strong || {}, g = (o) => (o && o.hit != null ? f(o.hit) : '—');
        t += 'Daily re-check: a listed row keeps its tag only while its chance now (same target, same deadline) is still at or above the tag’s level; otherwise the tag is dropped. Checked on the rows of setups since ' + dT(LV.check_from) + ', with the re-check fitted only on earlier rows: on the days a row showed “Very strong”, the stock went on to reach the target by the deadline in ' + g(a.live) + ' of cases, against ' + g(a.fixed) + ' with the tag fixed on the setup day; “Strong or very strong”: ' + g(b.live) + ' against ' + g(b.fixed) + '. Rows that lost their tag reached it in only ' + g(b.dropped) + '. Part of this comes from rows that had already moved toward the target, so read a tag as “still on track”, not as an early call. ';
        if (R) t += R.judged ? 'Live record of the re-checked tags (each tagged row and day, judged at the deadline): ' + R.hits + ' of ' + R.judged + ' reached the goal (' + f(R.rate) + ', ' + R.setups + ' setups).' + (R.suspended ? ' ⚠ That is below the rate of all listed rows on the check years, so the tags are switched off until the record improves. ' : ' ') : 'Live record of the re-checked tags: logged from ' + (R.since ? dT(R.since) : 'now on') + ' and judged at each deadline; they switch off automatically if, after 20 judged setups, they do worse than all listed rows did on the check years. ';
      }
      if (L) t += L.judged ? 'Live record of setup-day tags (given at the time, judged at the deadline): ' + L.hits + ' of ' + L.judged + ' reached the goal (' + f(L.rate) + '; they were given ' + f(L.avg_p) + ' on average).' + (L.suspended ? ' ⚠ That is below the rate of all setup days, so the tags are switched off until the record improves.' : ' Tags switch off automatically if, after 20 judged cases, they do worse than all setup days.') : 'Live record of setup-day tags: logged from now on and judged at their deadline; they switch off automatically if, after 20 judged cases, they do worse than all setup days.';
      return t;
    }
    $('hsx-up-cnt').addEventListener('change', (e) => { HX.up.cnt = e.target.value; HX.up.open = null; HX.up.k = e.target.value === 'all' ? 'rate' : 'nrate'; HX.up.dir = -1; paint(); });
    $('hsx-fall-cnt').addEventListener('change', (e) => { HX.fall.cnt = e.target.value; HX.fall.open = null; HX.fall.k = e.target.value === 'all' ? 'rate' : 'nrate'; HX.fall.dir = -1; paint(); });

    function fcCheck(st) {
      const f = st && st.forecast; if (!f) return '';
      const hs = f.horizons.map((h) => f.h[String(h)]), used = hs.filter((x) => x.use).length;
      const rng = (a) => { const v = a.map((x) => x * 100); return Math.min(...v).toFixed(1) + '% to ' + Math.max(...v).toFixed(1) + '%'; };
      return 'How good is the forecast? Checked unchanged on the ' + hs[0].n_check.toLocaleString('en-GB') + ' sampled stock-days since ' + dT(f.cut) + ' (fitted only on earlier ones): its error was ' + rng(hs.map((x) => x.gain_B)) + ' smaller than a no-signal forecast (each stock’s volatility with the average drift), its range held ' + rng(hs.map((x) => x.cover_B)) + ' of the outcomes (it aims at 50%), and its middle number was on the right side of the no-signal one ' + rng(hs.map((x) => x.side_right_B)) + ' of the time. That is a small edge, so read the range rather than the middle number. ' + (used === hs.length ? '' : 'For the ' + (hs.length - used) + ' months where it did not beat the no-signal forecast, that one is shown and marked “no-signal”. ') + 'A first version that also forecast the whole market’s moves did worse than the no-signal forecast at every horizon, so this version was chosen after seeing that result, which makes the check less independent.';
    }
    function coverage(box) {
      const d = HX.d; const out = [];
      if (d.mismatch.length) { const p = para('⚠ Skipped today because TradingView and the daily bars disagree (data mismatch): ' + d.mismatch.map((m) => m.name + ' (' + m.reason + ')').join('; ') + '.'); p.classList.add('hsx-warn'); out.push(p); }
      if (d.not_covered.length) { const det = el('details'); det.appendChild(el('summary', null, 'Not covered (' + d.not_covered.length + ')')); const ul = el('ul', 'hsx-list'); d.not_covered.forEach((x) => ul.appendChild(el('li', null, x.name + ' (' + x.sym + '): ' + x.reason))); det.appendChild(ul); out.push(det); }
      box.replaceChildren(...out);
    }
    function stamp(id) {
      const d = HX.d, p = $(id); const age = tdSince(d.built_local.slice(0, 10));
      const bars = Object.entries(d.last_bar).map(([m, x]) => m + ' ' + dT(x, false)).join(', ');
      p.className = 'hs-note';
      let t = 'Last rebuilt ' + dT(d.built_local.slice(0, 10)) + ' at ' + d.built_local.slice(11, 16) + ' Stockholm time (daily candles to ' + bars + ')' + (HX.st ? '; study last run ' + dT(HX.st.built.slice(0, 10)) : '') + '.' + (d.notes.length ? ' ' + d.notes.map((n) => n.charAt(0).toUpperCase() + n.slice(1)).join('. ') + '.' : '') + (HX.liveAt ? ' Prices live from TradingView (15 min delayed), updated ' + HX.liveAt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) + '.' : '');
      if (age != null && age > 2) { p.className = 'hs-note hsx-warn'; t = '⚠ This table is ' + age + ' trading days old, so the latest rebuild may have failed. Prices still refresh but the names may be out of date. ' + t; }
      if (d.test) t = 'TEST DATA. ' + t;
      p.textContent = t;
    }
    function paint() {
      const d = HX.d, st = HX.st;
      if (!d) return;
      HX.w = weights();
      HX.fcMap = new Map((d.stocks || []).map((h) => [h.sym, h]));
      assignHome(d);
      const latest = Object.values(d.last_bar).sort().pop();
      $('hsx-up-note').textContent = 'Your stock holdings that showed one of the twelve setups of “Setups before 20% rises” (Strategy tab), measured with the same rules. A holding is listed from its setup day until its deadline (42 trading days later), even if it no longer matches, reaches the target or falls below its invalidation level; the Status column shows where it stands. After the deadline it moves to “Finished setups in your holdings” below, with whether it reached +20%, unless it still matches on the latest close; then it stays here until it no longer does. Click a row for the conditions, the levels and the readings. Names are added and removed only at the daily rebuild; the price and the distances refresh every minute. The last six columns are a forecast for each stock from its latest close.';
      const sigFirst = (kind) => (strOf(kind) === 'all' ? '' : ' Signals first: by default only the rows with a ' + (kind === 'up' ? 'Strong or Very strong' : 'Very strong') + ' tag today (re-checked at every daily rebuild) are listed; the others are in the watchlist under the table, and the signal filter has “All rows”.');
      $('hsx-up-note').textContent += sigFirst('up');
      const newOnes = d.up.some((r) => r.setups.some((m) => isNew(m.setup)));
      $('hsx-up-warn').hidden = !newOnes; $('hsx-up-warn').textContent = '⚠ Setups a) to g) (marked “new setup”): ' + NEW_WARN + ' The estimated success rates come from the same past cases, and the forecast from the same stock list, so this applies to them too.';
      ['up', 'fall'].forEach((kind) => document.querySelectorAll('#hsx-' + kind + '-tabs button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.m === HX[kind].mkt))));
      options('up'); strOptions('up');
      $('hsx-up-edge').textContent = edgeNote('rise');
      const nu = drawUp();
      const where = (st) => (st.mkt === 'All' ? '' : ' in ' + st.mkt);
      const nuw = HX.up.cnt === 'all' ? watchPaint('up') : ($('hsx-up-watch').hidden = true, 0);
      $('hsx-up-t').parentNode.hidden = !nu; $('hsx-up-empty').hidden = !!nu;
      $('hsx-up-shown').textContent = nu + (nu === 1 ? ' holding shown' : ' holdings shown') + (nuw ? ' · ' + nuw + ' in the watchlist' : '');
      oneNote('up');
      $('hsx-up-empty').textContent = HX.up.cnt === 'all' ? (upBase().length && strOf('up') !== 'all' ? noSignal('up', where(HX.up), nuw) : 'None of your holdings' + where(HX.up) + ' has a setup whose deadline has not passed (' + d.checked + ' holdings checked, latest close ' + dT(latest) + ').') : 'None of your holdings' + where(HX.up) + ' meets exactly ' + HX.up.cnt + ' of a setup’s conditions on the latest close.';
      const lu = d.live_up;
      $('hsx-up-live').className = 'hs-note' + (lu.warn ? ' hsx-warn' : '');
      $('hsx-up-live').textContent = lu.n_est >= 30 ? (lu.warn ? '⚠ The estimates are running too high: ' : 'Live check: ') + 'of ' + lu.n_est + ' holdings’ setups judged so far, the average estimated success rate was ' + pct(lu.avg_est) + ' and ' + pct(lu.actual) + ' reached +20% within 42 trading days.' : 'Live check of this table: ' + lu.resolved + ' of ' + lu.logged + ' logged setups judged so far; the comparison with the estimates is shown from 30. It counts only this table’s own cases, logged within two trading days of their setup day (the ones already in the window when the table started are left out, because their outcome was partly known).';
      $('hsx-up-how').textContent = 'How it is worked out: a holding is listed when a setup started on one of its last ' + d.window + ' completed trading days on its own exchange, so it stays until the deadline, and the target (setup-day close plus 20%), the deadline (42 trading days), the typical date and the estimated success rate (the same model as Table C on the Strategy tab) count from that setup day. The six forecast columns count from the latest close instead: a statistical model scales each stock’s range by its own volatility and shifts it by how stocks with the same setups, chart readings and market did against the other stocks on the same day in the past, so it does not forecast the market’s own swings. Readings come from TradingView and the history from the study’s adjusted daily bars (a holding whose latest close differs between the two by more than 1% is skipped and listed below); the stock list behind the past data leaves out companies that fell and dropped out, so the history looks better than it was, and none of this is advice.';
      $('hsx-up-check').textContent = fcCheck(st);
      $('hsx-fall-check').textContent = fcCheck(st);
      coverage($('hsx-up-cov')); stamp('hsx-up-stamp');

      // fall table
      const passed = d.fall_passed || [];
      const tested = st ? st.fall.order.length : 6;
      $('hsx-fall-note').textContent = 'Your stock holdings that showed one of the ' + tested + ' fall setups, measured with the same kind of rules as the rise table. A holding is listed from its setup day until its deadline (42 trading days later), even if it no longer matches; the Status column shows where it stands. After the deadline it moves to “Finished setups in your holdings” below, with whether it fell 20%, unless it still matches on the latest close; then it stays here until it no longer does. A fall means the lowest close in the next 42 trading days (two months) is at least 20% under the setup-day close. Click a row for the conditions and the readings. Names are added and removed only at the daily rebuild; the price and the distances refresh every minute. The six forecast columns are a forecast for each stock from its latest close.';
      $('hsx-fall-note').textContent += sigFirst('fall');
      $('hsx-fall-warn').hidden = false;
      const passTxt = () => { const R = st && st.fall.rules; const ns = passed.map((k) => fname(k) + ' (' + ((R && R[k] && R[k].results.build.fall.n) || '?') + ' cases in the build years, ' + ((R && R[k] && R[k].results.check.fall.n) || '?') + ' in the check years)').join('; '); return '⚠ Only ' + (passed.length === 1 ? 'one of the ' + tested + ' fall setups' : passed.length + ' of the ' + tested + ' fall setups') + ' passed the test: ' + ns + '. Treat that with care: ' + tested + ' rules were tested against three different outcomes before this single 20% outcome was chosen, so one passing can be luck, and it rests on a small number of cases. The other rules did not pass; their rows are marked “did not pass the test” and are shown for information, not as a signal.'; };
      $('hsx-fall-warn').textContent = passed.length ? passTxt() : '⚠ None of the ' + tested + ' fall setups passed the test, so every row is marked “did not pass the test”. The ' + tested + ' fixed rules were written down before testing and run on every stock and day; to be used a rule had to beat the rate of a 20% fall within two months among days with the same volatility by at least 5 points in both the build years and the check years, with at least 30 cases in each and no single market, year or month holding more than half of its cases. None did, so these patterns were no better than any stock with the same volatility and the rates in this table do not single anything out. The names are shown for information, not as a signal.';
      options('fall'); strOptions('fall');
      $('hsx-fall-edge').textContent = edgeNote('fall');
      const nf = drawFall();
      const nfw = HX.fall.cnt === 'all' ? watchPaint('fall') : ($('hsx-fall-watch').hidden = true, 0);
      $('hsx-fall-wrap').hidden = !nf;
      $('hsx-fall-shown').textContent = nf + (nf === 1 ? ' holding shown' : ' holdings shown') + (nfw ? ' · ' + nfw + ' in the watchlist' : '');
      oneNote('fall');
      $('hsx-fall-empty').hidden = !!nf;
      $('hsx-fall-empty').textContent = HX.fall.cnt === 'all' ? (fallBase().length && strOf('fall') !== 'all' ? noSignal('fall', where(HX.fall), nfw) : 'None of your holdings' + where(HX.fall) + ' has a fall setup whose deadline has not passed (' + d.checked + ' holdings checked, latest close ' + dT(latest) + ').') : 'None of your holdings' + where(HX.fall) + ' meets exactly ' + HX.fall.cnt + ' of a rule’s conditions on the latest close.';
      const lf = d.live_fall;
      $('hsx-fall-live').hidden = !passed.length && !lf.logged;
      $('hsx-fall-live').className = 'hs-note' + (lf.warn ? ' hsx-warn' : '');
      $('hsx-fall-live').textContent = !passed.length && !lf.logged ? '' : lf.resolved >= 20 ? (lf.warn ? '⚠ The live record is more than 10 points under the historical rate: ' : 'Live record: ') + pct(lf.rate) + ' of ' + lf.resolved + ' judged cases fell 20% within two months, against a historical ' + pct(lf.hist) + '.' : 'Live record: ' + lf.resolved + ' of ' + lf.logged + ' logged cases judged so far; shown from 20.';
      $('hsx-fall-how').textContent = 'How it is worked out: the rules, the cases and the base rates come from a monthly study on the same stock list and daily bars as “Setups before 20% rises”, with one case per stock and rule every 42 trading days, rules judged on the years before ' + (st ? dT(st.period.split) : '1 Jul 2024') + ' and checked unchanged on the years since. The six rules were written down before any testing, but they were first tested against a 10% fall within a month and a fall of more than 20% within three, and this single 20% outcome was chosen afterwards to simplify the table, so the test is less independent than it looks. Because the rules were written with the whole period in view, the check years are not fully independent either, and the stock list leaves out companies that fell and dropped out, which makes falls look rarer than they were. The six forecast columns are the same per-stock forecast as in the rise table above (from the latest close, explained under that table). It describes past chart patterns and is not advice.';
      if (st) {
        const R = st.fall.rules;
        const f = (v) => (v && v.n ? pct(v.rate, 1) + ' (same-volatility base ' + pct(v.matched, 1) + ', ' + v.n.toLocaleString('en-GB') + ' cases)' : '—');
        const t = el('table', 'hold'); const hr = el('tr');
        ['Rule', 'Used here?', 'All of these on the same day', 'Fall of 20% within 2 months: build years', 'Fall of 20% within 2 months: check years', 'Fall of 20% within 2 months: all years'].forEach((x) => { const h = el('th', null, x); h.style.whiteSpace = 'normal'; h.style.verticalAlign = 'bottom'; hr.appendChild(h); });
        const th = el('thead'); th.appendChild(hr); t.appendChild(th); const tb = el('tbody');
        st.fall.order.forEach((k) => { const x = R[k].results; const tr = el('tr'); [R[k].name, R[k].passed ? 'Passed' : 'No: ' + R[k].why_not.join('; '), R[k].conditions.join('; '), f(x.build.fall), f(x.check.fall), f(x.all.fall)].forEach((v, i) => { const c = el('td', null, v); c.style.whiteSpace = 'normal'; c.style.minWidth = i === 1 || i === 2 ? '16rem' : '9rem'; tr.appendChild(c); }); tb.appendChild(tr); });
        t.appendChild(tb);
        const det = el('details'); if (!passed.length) det.open = true;
        det.appendChild(el('summary', null, 'The fall study: every rule tested (' + st.fall.order.length + ')'));
        const wrap = el('div', 'tbl-wrap'); wrap.appendChild(t); det.appendChild(wrap);
        $('hsx-fall-test').replaceChildren(det);
      }
      coverage($('hsx-fall-cov')); stamp('hsx-fall-stamp');
      paintDone();
    }
    async function getJson(url) { const r = await fetch(url + '?t=' + Math.floor(Date.now() / 60000), { cache: 'no-cache' }); if (!r.ok) throw new Error(url + ' HTTP ' + r.status); return r.json(); }
    async function load() {
      try {
        const [d, st, su, dd] = await Promise.all([getJson('data/holdings_setups.json'), getJson('data/holdings_study.json').catch(() => null), getJson('data/setups_study.json').catch(() => null), getJson('data/holdings_setups_done.json').catch(() => null)]);
        HX.d = d; HX.st = st; HX.su = su; HX.dd = dd ? { built: dd.built, done: dd.done || [] } : null;
      } catch (e) {
        ['hsx-up-note', 'hsx-fall-note'].forEach((id) => { $(id).textContent = 'Not available yet: this table is written by its own daily rebuild, and the first one has not finished.'; });
        $('hsx-up-t').parentNode.hidden = true; $('hsx-fall-wrap').hidden = true; return;
      }
      try { paint(); } catch (e) { $('hsx-up-note').textContent = 'Not available yet (' + e.message + ').'; }
      refreshLive();
    }
    async function refreshLive() {
      if (!HX.d || document.hidden || (typeof LIVE !== 'undefined' && LIVE.paused)) return;
      const syms = Array.from(new Set(HX.d.up.concat(HX.d.fall, HX.d.fall_all || [], HX.d.stocks || [], HX.dd ? HX.dd.done : []).map((r) => r.sym)));
      if (!syms.length) return;
      try {
        const res = await fetch('https://scanner.tradingview.com/global/scan', { method: 'POST', headers: { 'Content-Type': 'text/plain;charset=UTF-8' }, body: JSON.stringify({ symbols: { tickers: syms }, columns: ['close'] }) });
        if (!res.ok) throw new Error('HTTP ' + res.status);
        const j = await res.json(); (j.data || []).forEach((x) => { if (typeof x.d[0] === 'number') HX.live.set(x.s, x.d[0]); }); HX.liveAt = new Date();
      } catch (e) { /* keep the last prices */ }
      try { paint(); } catch (e) { /* keep the page */ }
    }
    // for the "Setups: in both" tab (scripts/patch_both_tabs.py): the rows each table lists with no filter, and how each stands now
    HX.api = {
      ready: () => !!(HX.d && (HX.d.up.length + (HX.d.fall_all || []).length === 0 || HX.d.up.concat(HX.d.fall_all || []).some((r) => '_home' in r))),
      rows: () => (HX.d ? { up: HX.d.up.filter((r) => r._home !== false), fall: (HX.d.fall_all || []).filter((r) => r._home !== false) } : null),
      upStatus: (r) => upStatus(r),
      fallStatus: (r) => { const p = nowPx(r); return r.status === 'fell' ? chip('Fell 20%', 'e2', 'A close at least 20% under the setup-day close since the setup day.') : p > r.level ? chip('Above invalidation', 'n', 'The price is above the level where the pattern no longer holds.') : liveChip(r, 'fall'); },
      tag: (r) => sigTag(r, sideOf(r)), tagName: (t, side) => tagName(t, side), chance: (r) => edgeVal(r), px: (r) => nowPx(r), setupName: (k) => sname(k), ruleName: (k) => fname(k),
      daysLeft: (r) => daysLeft(r), down: () => (HX.d && HX.d.move_down) || 0.2, liveAt: () => HX.liveAt, built: () => HX.d && HX.d.built,
      cols: () => ({ up: UP_COLS, fall: FALL_COLS }),
    };
    window.__hsx = HX;
    load();
    setInterval(refreshLive, 60000);
    setInterval(() => { if (!document.hidden) load(); }, 3600000);
    window.addEventListener('live-setups', () => { if (HX.d && !document.hidden) { try { paint(); } catch (e) { /* keep the page */ } } });
  });
  </script>
''' + END + "\n"


BEGIN_M1, END_M1 = "<!-- BEGIN one-month holdings setup tables (scripts/patch_holdings_setups.py) -->", "<!-- END one-month holdings setup tables -->"
TAB2 = "“Setups: ±20% in 2 months”"   # the part of My holdings with the original tables (the label of its tab)
INTRO_M1 = ('  <p class="hs-note hsm-intro">The same two tables for a smaller, quicker move: a close at least 10% above (rise) or below (fall) the '
            'setup-day close within one month (21 trading days). The setups and the fall rules are the same as in ' + TAB2 + '; their historical '
            'rates, the estimates, the signal strength, the target, the typical date and the deadline are worked out again for this goal, from their own '
            'monthly study. A holding can be in these tables and in those of ' + TAB2 + ' at the same time.</p>\n')


def variant_m1(block):
    """The one-month copy of the block: its own element ids and classes (hsm-), its own data files (*_m1.json) and every text and number
    of the goal (+10% / −10% within 21 trading days instead of +20% / −20% within 42). Stops if a text it expects is missing, and checks
    that nothing of the original goal is left."""
    b = block[len(BEGIN):]
    exact = [   # (old, new, count): phrases first, so the general rules below do not half-change them
        ("Rise setups in your holdings (+20% within 42 trading days)", "Rise setups in your holdings (+10% within one month)", 2),
        ("Fall patterns in your holdings (&minus;20% within two months)", "Fall patterns in your holdings (&minus;10% within one month)", 1),
        ("Fall patterns in your holdings (−20% within two months)", "Fall patterns in your holdings (−10% within one month)", 1),
        ("Finished setups in your holdings (deadline passed)", "Finished one-month setups in your holdings (deadline passed)", 1),
        ("“Finished setups in your holdings”", "“Finished one-month setups in your holdings”", 2),
        ("“Finished setups”", "“Finished one-month setups”", 3),
        ("From the latest monthly study of “Setups before 20% rises”, all markets together.",
         "From the latest monthly study of the twelve setups judged on +10% within 21 trading days (Table D on the Strategy tab), all markets together.", 1),
        ("showed one of the twelve setups of “Setups before 20% rises” (Strategy tab), measured with the same rules.",
         "showed one of the twelve setups of “Setups before 20% rises” (Strategy tab), measured with the same rules but judged on a rise of 10% within one month (Table D on the Strategy tab lists the same for every stock).", 1),
        ("a monthly study on the same stock list and daily bars as “Setups before 20% rises”",
         "a monthly study on the same stock list and daily bars as “Setups before 20% rises”, judged on a fall of 10% within one month", 1),
        ("but they were first tested against a 10% fall within a month and a fall of more than 20% within three, and this single 20% outcome was chosen afterwards to simplify the table, so the test is less independent than it looks.",
         "and a 10% fall within a month was one of the three outcomes they were first tested against (the fall table in “Setups: ±@@KEEP20@@ in @@2M@@” uses a @@KEEP20@@ fall within @@2M@@), so the test is less independent than it looks.", 1),
        (" rules were tested against three different outcomes before this single 20% outcome was chosen, so one passing can be luck",
         " rules were tested against three different outcomes, this one among them, so one passing can be luck", 1),
        ("The same estimate as Table C on the Strategy tab", "The same estimate as Table D on the Strategy tab", 1),
        ("(the same model as Table C on the Strategy tab)", "(the same model as Table D on the Strategy tab)", 1),
        ("r.setup_close * (1 - 0.20)", "r.setup_close * (1 - 0.10)", 2),
        ("data/holdings_setups.json", "data/holdings_setups_m1.json", 1),
        ("data/holdings_study.json", "data/holdings_study_m1.json", 1),
        ("data/setups_study.json", "data/setups_study_m1.json", 1),
        ("data/holdings_setups_done.json", "data/holdings_setups_done_m1.json", 2),
        ("window.__hsx", "window.__hsm", 1),
        ("var(--color-warn) 20%", "var(--color-warn) @@KEEP20@@", 1),
        ("“Setups before 20% rises”", "“Setups before @@KEEP20@@ rises”", 2),
    ]
    for old, new, n in exact:
        k = b.count(old)
        if k != n:
            raise SystemExit("one-month copy: expected %d of %r, found %d" % (n, old[:80], k))
        b = b.replace(old, new)
    b = re.sub(r"\b42\b", "21", b)
    b = re.sub(r"\btwo months\b", "one month", b)
    b = re.sub(r"(?<!\d)2 months\b", "1 month", b)
    b = b.replace("20%", "10%").replace("@@KEEP20@@", "20%").replace("@@2M@@", "2 months")
    b = b.replace("hsx-", "hsm-").replace("hsx_", "hsm_")
    b = b.replace('  <div class="hsm-block" id="hsm-up">', INTRO_M1 + '  <div class="hsm-block" id="hsm-up">', 1)
    left = [m.group(0) for m in re.finditer(r"[^\n]{0,40}(?:\b42\b|two months|(?<![\d.])0\.20\b|hsx|_m1_m1)[^\n]{0,20}", b)]
    left += [m.group(0) for m in re.finditer(r"[^\n]{0,40}20%[^\n]{0,30}", b) if "Setups before 20% rises" not in m.group(0) and "color-warn) 20%" not in m.group(0)
             and "±20% in 2 months" not in m.group(0) and "a 20% fall within 2 months" not in m.group(0)]
    if left:
        raise SystemExit("one-month copy: the original goal is still in: %s" % left[:5])
    assert INTRO_M1 in b
    return BEGIN_M1 + b + "\n" + END_M1 + "\n"


def main():
    s = open(PAGE, encoding="utf-8").read()
    m1 = variant_m1(BLOCK.replace("\n" + END + "\n", ""))
    if BEGIN in s and BEGIN_M1 in s:
        # both blocks are in the page: replace each where it is (each has its own part of My holdings)
        for b0, e0, new in ((BEGIN, END, BLOCK), (BEGIN_M1, END_M1, m1)):
            assert s.count(b0) == 1 and s.count(e0) == 1
            i, j = s.index(b0), s.index(e0) + len(e0) + 1
            s = s[:i] + new + s[j:]
    else:
        for b0, e0 in ((BEGIN, END), (BEGIN_M1, END_M1)):
            if b0 in s:
                i, j = s.index(b0), s.index(e0) + len(e0) + 1
                s = s[:i] + s[j:]
        assert s.count(ANCHOR) == 1
        s = s.replace(ANCHOR, BLOCK + m1 + ANCHOR, 1)
    open(PAGE, "w", encoding="utf-8").write(s)
    print("inserted", len(BLOCK), "+", len(m1), "characters")


if __name__ == "__main__":
    main()
