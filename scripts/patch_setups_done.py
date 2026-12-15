#!/usr/bin/env python3
"""index.html: "Finished setups" for Table C and Table D on the Strategy tab (12 Dec 2026), like the Finished setups tabs of My holdings.

Inside "Setups: +20% in 2 months" (Table C) and "Setups: +10% in 1 month" (Table D), a row of two tabs above the table: the current
candidates (the table and its "Removed" list, unchanged) and Finished setups: every stock that left the table because its deadline passed
(42 trading days after the setup day for Table C, 21 for Table D), from data/setups_done.json and data/setups_done_m1.json
(scripts/holdings_setups.py, table_done()). Each row keeps what the table showed on its last day there: signal strength, the listed setups
with their conditions and levels, the estimate, target, typical date, deadline and the forecast columns, its status then, and whether the
stock reached the goal by the deadline (a close at least 20% / 10% above the setup-day close within the 42 / 21 trading days). Like the
holdings version: market buttons, a filter on the result, the share that reached the goal beside the heading, a summary line, a detail
panel on click, and the price now, live from TradingView.

The tabs, the panel and the table are built by a block at the end of the page; the candidate tables are moved into the first tab at load
without being changed, so every other script can be run again on its own. Running this one again replaces its block.
"""
import sys

PAGE = "index.html"
BEGIN, END = "<!-- BEGIN finished setups of Tables C and D (scripts/patch_setups_done.py) -->", "<!-- END finished setups of Tables C and D -->"

BLOCK = BEGIN + r'''
<style>
  /* finished setups of Tables C and D (scripts/patch_setups_done.py) */
  .stx-panel[hidden] { display: none !important; }
  .stx-tabs { margin-top: 10px; }
  :is(#sux-dn, #sdx-dn) .stx-head { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 14px; margin-top: 14px; }
  :is(#sux-dn, #sdx-dn) .stx-head h3 { margin: 0; }
  :is(#sux-dn, #sdx-dn) .stx-rates { display: inline-flex; flex-wrap: wrap; gap: 6px; }
  :is(#sux-dn, #sdx-dn) .stx-rates .chip { font-size: var(--cds-font-size-body, 0.95rem); font-weight: 600; padding: 3px 10px; }
  :is(#sux-dn, #sdx-dn) .stx-rates:empty { display: none; }
  :is(#sux-dn, #sdx-dn) .ctl { flex-wrap: wrap; }
  :is(#sux-dn, #sdx-dn) .ctl select { max-width: 100%; min-width: 0; }
  :is(#sux-dn-t, #sdx-dn-t) > tbody > tr > td { vertical-align: top; }
  :is(#sux-dn-t, #sdx-dn-t) td.sm { white-space: normal; min-width: 8.5rem; }
  :is(#sux-dn-t, #sdx-dn-t) td.su-mo { white-space: nowrap; min-width: 6.5rem; }
  :is(#sux-dn-t, #sdx-dn-t) td.sm :is(.hsx-sub, .hsx-ml) { white-space: normal; }
</style>
<script>
// ---------- Strategy tab: Finished setups of Table C and Table D (scripts/patch_setups_done.py) ----------
(function () {
  'use strict';
  const MARKETS = ['All', 'USA', 'Sweden', 'Denmark', 'Germany', 'Finland', 'Norway', 'Canada'];
  const NEW_WARN = 'The stock list is today’s 70 largest companies in each market. A company that fell 60% and kept falling usually dropped out of that list, so it is missing from this test. This makes the deep-fall setups (a, b, c, e) look better than they really were. Most of their cases also come from the 2022 bear market, and the washout setups (a, d) rest on a few market crashes. Expect real results to be lower than the historical success rate shown.';
  const MONTHS = [0, 1, 2, 3, 4, 5];
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const pct = (v, d = 0) => (v == null ? '—' : (v * 100).toFixed(d) + '%');
  const sg = (v, d = 1) => (v == null ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v * 100).toFixed(d) + '%');
  const px = (v, cur) => (v == null ? '—' : v.toFixed(v < 10 ? 3 : 2) + (cur ? ' ' + cur : ''));
  const dT = (iso, y = true) => (iso ? new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', y ? { day: 'numeric', month: 'short', year: 'numeric' } : { day: 'numeric', month: 'short' }) : '—');
  const tdL = (parts, cls) => { const x = el('td', cls); parts.forEach((t, i) => { if (t == null || t === '') return; x.appendChild(i ? el('span', 'hsx-sub', t) : el('span', null, t)); }); return x; };
  const chip = (t, cls, title) => { const s = el('span', 'chip ' + cls, t); if (title) s.title = title; return s; };
  const para = (t) => { const p = el('p', 'hs-note', t); p.style.marginBottom = '6px'; return p; };
  const cmp = (x, y) => { if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1; return typeof x === 'number' ? x - y : String(x).localeCompare(String(y)); };
  const todayIso = () => { const d = new Date(); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); };
  const checklist = (conds) => { const ul = el('ul', 'hsx-chk'); (conds || []).forEach((c) => { const li = el('li'); li.append(el('span', 'mk', c.ok ? '✓' : '✗'), el('span', null, c.t), el('span', 'lv', c.v || '')); li.firstChild.style.color = c.ok ? 'var(--color-ok)' : 'var(--color-bad)'; ul.appendChild(li); }); return ul; };
  const mini = (heads, rows) => { const t = el('table', 'hsx-mini'); const h = el('tr'); heads.forEach((x) => h.appendChild(el('th', null, x))); t.appendChild(h); rows.forEach((r) => { const tr = el('tr'); r.forEach((x, i) => tr.appendChild(el(i ? 'td' : 'th', null, x))); t.appendChild(tr); }); return t; };

  function make(cfg) {
    const start = $(cfg.startId) && $(cfg.startId).previousElementSibling, endT = $(cfg.endId), end = endT && endT.closest('.tbl-wrap');
    if (!start || !end || start.parentNode !== end.parentNode || $(cfg.pre + '-dn')) return;
    const SUx = () => window[cfg.su] || null;
    const G = cfg.goal, GT = '+' + G + '%', N = cfg.days;
    // ---- the two tabs: the current candidates (moved, unchanged, into the first panel) and Finished setups
    const pa = el('div', 'stx-panel'); pa.id = cfg.pre + '-pa';
    const nodes = []; for (let n = start; n; n = n.nextSibling) { nodes.push(n); if (n === end) break; }
    start.parentNode.insertBefore(pa, start); nodes.forEach((n) => pa.appendChild(n));
    const dn = el('div', 'stx-panel'); dn.id = cfg.pre + '-dn';
    dn.innerHTML = '<div class="stx-head"><h3>Finished setups from ' + cfg.name + ' (deadline passed)</h3><span class="stx-rates" id="' + cfg.pre + '-dn-rates"></span></div>' +
      '<p class="hs-note" id="' + cfg.pre + '-dn-note">Loading&hellip;</p><p class="hs-note" id="' + cfg.pre + '-dn-sum"></p>' +
      '<div class="scr-tabs" id="' + cfg.pre + '-dn-tabs" role="group" aria-label="Market for the finished setups of ' + cfg.name + '"></div>' +
      '<div class="ctl"><select id="' + cfg.pre + '-dn-res" aria-label="Whether the goal was reached by the deadline"></select><span class="count" id="' + cfg.pre + '-dn-shown"></span></div>' +
      '<div class="tbl-wrap" id="' + cfg.pre + '-dn-wrap"><table class="hold scr" id="' + cfg.pre + '-dn-t"><thead></thead><tbody></tbody></table></div>' +
      '<p class="hs-note" id="' + cfg.pre + '-dn-empty" hidden></p>';
    pa.after(dn);
    const nav = el('div', 'hs-inner-tabs stx-tabs'); nav.setAttribute('role', 'tablist'); nav.setAttribute('aria-label', 'Tables of ' + cfg.name);
    const panels = [pa, dn], labels = [cfg.candLabel, 'Finished setups'], nums = [];
    const btns = panels.map((p, i) => {
      const b = el('button', null, labels[i]), n = el('span', 'n'); b.type = 'button'; b.id = p.id + '-tab'; b.setAttribute('role', 'tab'); b.setAttribute('aria-controls', p.id);
      b.appendChild(n); nums.push(n); p.setAttribute('role', 'tabpanel'); p.setAttribute('aria-labelledby', b.id); nav.appendChild(b); return b;
    });
    pa.before(nav);
    let cur = -1;
    function show(i, scroll) {
      if (!(i >= 0 && i < 2)) i = 0;
      const changed = cur !== i; cur = i;
      btns.forEach((b, j) => { b.setAttribute('aria-selected', String(j === i)); b.tabIndex = j === i ? 0 : -1; });
      panels.forEach((p, j) => { p.hidden = j !== i; });
      try { localStorage.setItem(cfg.store, i ? 'done' : 'list'); } catch (e) { /* private mode */ }
      if (i === 1) { paint(); live(); }
      if (changed && scroll !== false) {
        let h = 0; document.querySelectorAll('.site-tabs, .sub-tabs[data-page]').forEach((x) => { if (x.offsetParent && getComputedStyle(x).position === 'sticky') h += x.offsetHeight; });
        const y = nav.getBoundingClientRect().top + window.scrollY - h - 8; if (window.scrollY > y) window.scrollTo({ top: Math.max(0, y) });
      }
    }
    btns.forEach((b, i) => {
      b.addEventListener('click', () => show(i));
      b.addEventListener('keydown', (e) => { const n = e.key === 'ArrowRight' || e.key === 'End' ? 1 : e.key === 'ArrowLeft' || e.key === 'Home' ? 0 : -1; if (n < 0) return; e.preventDefault(); btns[n].focus(); show(n); });
    });
    const counts = () => { const c = $(cfg.shownId), m = c && c.textContent.match(/^\s*(\d+)/); nums[0].textContent = m ? m[1] : ''; const d = $(cfg.pre + '-dn-shown'), k = d && d.textContent.match(/^\s*(\d+)/); nums[1].textContent = k ? k[1] : ''; };
    [$(cfg.shownId), $(cfg.pre + '-dn-shown')].forEach((x) => { if (x) new MutationObserver(counts).observe(x, { childList: true, characterData: true, subtree: true }); });

    // ---- data, filters and helpers
    const ST = { d: null, err: null, live: new Map(), liveAt: null, k: 'dl', dir: -1, open: null, mkt: 'All', res: 'all' };
    const study = () => (SUx() && SUx().study) || null;
    const sname = (k) => { const s = study(); return s && s.setups[k] ? s.setups[k].name : k; };
    const isNew = (k) => { const s = study(); return !!(s && s.setups[k] && s.setups[k].group === 'new'); };
    const stat = (k) => { const s = study(); return s ? s.stats.find((x) => x.setup === k && x.market === 'All') : null; };
    const rateOf = (k) => { const t = stat(k); return t && t.n >= 30 ? t.hits / t.n : null; };
    const tiersOn = () => { const f = SUx() && SUx().fc, m = f && f.edge; return !!(m && Object.values(m.tiers || {}).some((t) => t.passed)); };
    const nowPx = (r) => { const l = ST.live.get(r.sym); return l != null ? l : r.last_close; };
    const inv = (r) => { const s = (r.setups || [])[0]; return s && s.levels ? s.levels.invalid : null; };
    const all = () => (ST.d && ST.d.done ? ST.d.done : []);
    const textOk = (r) => { const S = SUx(), q = S && S.q, k = S && S.setup; return (!q || (r.name + ' ' + r.sym).toLowerCase().includes(q)) && (!k || (r.setups || []).some((m) => m.setup === k)); };
    const inM = (r) => ST.mkt === 'All' || r.market === ST.mkt;
    const rows = () => all().filter((r) => inM(r) && textOk(r) && (ST.res === 'all' || (ST.res === 'yes') === !!(r.outcome && r.outcome.achieved)));
    const END_TXT = { reached: 'Reached ' + GT, below: 'Below invalidation', still: 'Still matching', gone: 'No longer matching' };
    const TAGS = { very_strong: ['Very strong', 'b2'], strong: ['Strong', 'b1'] };
    const tagName = (t) => (TAGS[t] ? TAGS[t][0] : 'Normal');
    const sigCell = (r) => {
      const e = r.edge; if (!e || e.p == null) return tdL(['—'], 'sm');
      const L = e.live, ended = L && (L.why === 'reached' || L.why === 'deadline');
      const x = tdL([L ? (L.p != null ? 'Chance on its last day: ' + pct(L.p) : L.why === 'reached' ? 'Goal reached' : L.why === 'deadline' ? 'Deadline passed' : '—') : 'Chance of ' + GT + ': ' + pct(e.p) + ' (setup day)',
        L ? 'Setup day: ' + tagName(e.tag) + ', chance ' + pct(e.p) : '', L && L.why === 'below' ? 'Tag dropped: the chance was below its level' : '',
        (e.unclear || (L && L.why === 'direction')) ? 'Big move likely, direction unclear' : '', e.opp != null ? 'Chance of the opposite move: ' + pct(e.opp) : ''], 'sm');
      if (tiersOn() && !ended) {
        const tg = L ? L.tag : e.tag, t = TAGS[tg], s0 = el('span', 'hsx-ml', '');
        s0.appendChild(t ? chip(t[0], t[1], tg === 'very_strong' ? 'Top 10% of past setup days by the chance of ' + GT + ', and still at that level on its last day in the table.' : 'Top 25% of past setup days by the chance of ' + GT + ', and still at that level on its last day in the table.') : el('span', 'hsx-sub', 'Normal'));
        x.insertBefore(s0, x.firstChild);
      }
      return x;
    };
    const resCell = (r) => {
      const o = r.outcome || {}, x = el('td', 'sm');
      x.appendChild(o.achieved ? chip('Yes: reached ' + GT, 'b2', 'A close at least ' + G + '% above the setup-day close by the deadline.') : chip('No: missed ' + GT, 'n', 'No close ' + G + '% above the setup-day close by the deadline.'));
      if (o.achieved && o.hit_date) x.appendChild(el('span', 'hsx-sub', 'on ' + dT(o.hit_date) + (o.hit_after ? ' (trading day ' + o.hit_after + ' of ' + N + ')' : '')));
      if (o.best != null) x.appendChild(el('span', 'hsx-sub', 'highest close ' + sg(o.best) + (o.best_date ? ' on ' + dT(o.best_date, false) : '')));
      if (o.from_snapshot) x.appendChild(el('span', 'hsx-sub', 'judged on the table’s last reading (no daily bars)'));
      else if (o.complete === false) x.appendChild(el('span', 'hsx-sub', 'closes up to ' + dT(o.end_date, false) + ' only'));
      return x;
    };
    const endCell = (r) => {
      const x = tdL([END_TXT[r.end_status] || r.end_status || '—', r.still_chance ? r.still_chance.met + ' of ' + r.still_chance.tot + ' conditions, chance ' + pct(r.still_chance.p) : '', r.last_date ? 'close of ' + dT(r.last_date) : '', r.moved ? 'moved here ' + dT(r.moved, false) : ''], 'sm');
      return x;
    };
    const fcCell = (r, m) => {
      const h = r.fc_snap; if (!h || !h.fc || !h.fc[m]) return tdL(['—'], 'su-mo sec');
      const f = h.fc[m], b = h.last_close;
      return tdL([px(b * Math.exp(f.q[1]), r.cur) + ' (' + sg(Math.exp(f.q[1]) - 1) + ')', px(b * Math.exp(f.q[0])) + ' – ' + px(b * Math.exp(f.q[2])), 'by ' + dT(f.date) + (f.kind === 'model' ? '' : ' · no-signal')], 'su-mo');
    };
    const stockTd = (r) => {   // name (opens the chart), ticker and the halal chip, as in the table itself
      const cell = el('td', 'nm');
      if (typeof openChart === 'function') { const bt = el('button', 'chart-link', r.name); bt.type = 'button'; bt.addEventListener('click', (ev) => { ev.stopPropagation(); openChart(r.sym, r.name); }); cell.appendChild(bt); } else cell.appendChild(el('span', null, r.name));
      cell.append(document.createTextNode(' '), el('span', 'tk', r.sym.split(':')[1]));
      if (window.__halal) cell.appendChild(window.__halal.slot(r.sym));
      return cell;
    };
    const COLS = [
      { k: 'name', label: 'Stock', val: (r) => r.name, cell: stockTd },
      { k: 'res', label: 'Goal reached by the deadline?', cls: 'sm', w: 'mid', dir: -1, val: (r) => (r.outcome ? (r.outcome.achieved ? 1 : 0) : null), cell: resCell, tip: 'A close at least ' + G + '% above the setup-day close within ' + N + ' trading days after the setup day, judged on the same daily closes as ' + cfg.name + '.' },
      { k: 'end', label: 'Status on its last day in the table', cls: 'sm', w: 'mid', val: (r) => r.end_status, cell: endCell, tip: 'The Status column as ' + cfg.name + ' last showed it, on the latest close of its last rebuild in the table: Reached ' + GT + ', Below invalidation, Still matching (every condition of a listed setup met, or kept by its chance now) or No longer matching.' },
      { k: 'sig', label: 'Signal strength (chance of ' + GT + ')', cls: 'sm', w: 'mid', dir: -1, val: (r) => (r.edge ? r.edge.p : null), cell: sigCell, tip: 'As ' + cfg.name + ' showed it on the row’s last day: the chance of ' + GT + ' on the setup day and the tag it had then, and the chance on its last day (the daily re-check) or why it no longer applied.' },
      { k: 'px', label: 'Price now', cls: 'num sec', val: (r) => nowPx(r), cell: (r) => tdL([px(nowPx(r), r.cur), sg(nowPx(r) / r.setup_close - 1) + ' since the setup day'], 'num sec'), tip: 'Live from TradingView (15 minutes late) while this tab is open, else the last close the table saw.' },
      { k: 'tgt', label: 'Target price', cls: 'num sm', val: (r) => r.target, cell: (r) => tdL([px(r.target, r.cur), 'setup-day close + ' + G + '%'], 'num sm') },
      { k: 'inv', label: 'Invalidation level', cls: 'sm', val: inv, cell: (r) => tdL([inv(r) == null ? '—' : px(inv(r), r.cur), (r.setups || []).length ? 'of ' + sname(r.setups[0].setup) : ''], 'sm'), tip: 'The invalidation level of the listed setup with the highest historical success rate, as the table showed it.' },
      { k: 'atdl', label: 'Close at the deadline', cls: 'num', dir: -1, val: (r) => (r.outcome ? r.outcome.end_chg : null), cell: (r) => { const o = r.outcome || {}; return o.end_close == null ? tdL(['—'], 'num') : tdL([px(o.end_close, r.cur), sg(o.end_chg) + ' since the setup day', 'on ' + dT(o.end_date, false)], 'num'); }, tip: 'The close on the deadline day (or the last close before it) and its change from the setup-day close.' },
      { k: 'sd', label: 'Setup day', dir: -1, val: (r) => r.setup_day, cell: (r) => tdL([dT(r.setup_day), 'close ' + px(r.setup_close, r.cur), r.first_seen ? 'listed from ' + dT(r.first_seen, false) : ''], 'sm') },
      { k: 'typ', label: 'Typical date if reached', cls: 'sm', val: (r) => (r.typ ? r.typ[1] : null), cell: (r) => (r.typ ? tdL([dT(r.typ[1]), dT(r.typ[0], false) + ' – ' + dT(r.typ[2], false)], 'sm') : tdL(['—'], 'sm')), tip: 'As the table showed it: among past cases of the stock’s highest-rate setup that reached ' + GT + ', half got there by this date.' },
      { k: 'dl', label: 'Deadline', cls: 'sm', dir: -1, val: (r) => r.deadline, cell: (r) => tdL([dT(r.deadline), N + ' trading days after the setup day'], 'sm') },
      { k: 'est', label: 'Estimated success rate (as shown)', cls: 'sm', w: 'mid', dir: -1, val: (r) => (r.est ? r.est.est : null), cell: (r) => (r.est ? tdL([window.ESTX ? ESTX.txt(r.est) : pct(r.est.est), r.est.lo != null ? 'range ' + Math.round(r.est.lo * 100) + '–' + Math.round(r.est.hi * 100) + '%' : ''], 'sm') : tdL(['—'], 'sm')), tip: 'The estimated chance of ' + GT + ' within ' + N + ' trading days that the table showed for this setup day.' },
      { k: 'rate', label: 'Highest historical success rate', cls: 'sm', w: 'mid', dir: -1, val: (r) => rateOf(r.best), cell: (r) => { const t = stat(r.best); return tdL(t && t.n >= 30 ? [pct(t.hits / t.n, 1) + ' of ' + t.n, 'same-volatility base ' + pct(t.matched, 1)] : ['too few cases'], 'sm'); }, tip: 'Of the setups the stock matched, from the latest monthly study, all markets together.' },
    ].concat(MONTHS.map((m) => ({ k: 'f' + m, label: 'Forecast: month ' + (m + 1), cls: 'su-mo', dir: -1, val: (r) => (r.fc_snap && r.fc_snap.fc && r.fc_snap.fc[m] ? Math.exp(r.fc_snap.fc[m].q[1]) - 1 : null), cell: (r) => fcCell(r, m), tip: 'The forecast the table showed on the row’s last day in it (from the close of that day): middle number, change and the range that held about half of the outcomes.' }))).concat([
      { k: 'market', label: 'Market', cls: 'sec', val: (r) => r.market, cell: (r) => tdL([r.market], 'sec') },
      { k: 'setups', label: 'Matching setups (historical success rate)', cls: 'sm', w: 'list', dir: -1, val: (r) => (r.setups || []).length, cell: (r) => {
        const x = el('td', 'sm');
        (r.setups || []).forEach((m) => { const rt = rateOf(m.setup), t = stat(m.setup); const d = el('span', 'hsx-ml', sname(m.setup) + ' · ' + (rt == null ? 'too few cases' : pct(rt) + ' of ' + t.n) + (m.matching === false ? ' · no longer matching on its last day' : '') + ' '); if (isNew(m.setup)) d.appendChild(chip('⚠ new setup', 'am', NEW_WARN)); x.appendChild(d); });
        return x; }, tip: 'The setups the table listed for the stock on its last day, highest historical success rate first.' },
    ]);
    const detail = (r) => {
      const w = el('div'), o = r.outcome || {};
      w.appendChild(para(r.name + ' · ' + r.market + (r.size ? ' · ' + r.size + ' cap' : '') + ' · setup day ' + dT(r.setup_day) + ' at a close of ' + px(r.setup_close, r.cur) + ' · target ' + px(r.target, r.cur) + ' · deadline ' + dT(r.deadline) + '. ' +
        (o.achieved ? 'It reached the goal: a close of ' + px(r.target, r.cur) + ' or more on ' + dT(o.hit_date) + ', trading day ' + o.hit_after + ' of ' + N + '.' : 'It did not reach the goal by the deadline.') +
        (o.best != null && o.best_close != null ? ' Its highest close in the ' + N + ' trading days was ' + px(o.best_close, r.cur) + ' (' + sg(o.best) + ') on ' + dT(o.best_date) + '; ' : ' ') + (o.end_close != null ? 'on the deadline it closed at ' + px(o.end_close, r.cur) + ' (' + sg(o.end_chg) + ').' : '')));
      (r.setups || []).forEach((m) => {
        const h = para(sname(m.setup) + ' · first listed ' + dT(m.first_seen) + (m.entry_close != null ? ' at ' + px(m.entry_close, r.cur) : '') + ' · conditions on its last day in the table (close of ' + dT(m.bar_date || r.last_date) + ')' + (m.now_met ? ', ' + m.now_met[0] + ' of ' + m.now_met[1] + ' met on the latest close it saw' : '') + ':');
        h.style.color = 'var(--color-fg)'; h.style.marginTop = '10px';
        w.append(h, checklist(m.conds));
        const L = m.levels || {};
        w.appendChild(para('Levels: breakout ' + (L.breakout == null ? '—' : px(L.breakout, r.cur)) + ' · support ' + px(L.support, r.cur) + ' · resistance ' + (L.resistance == null ? 'none overhead' : px(L.resistance, r.cur)) + ' · invalidation ' + px(L.invalid, r.cur) + '.'));
        if (isNew(m.setup)) { const p = para('⚠ ' + NEW_WARN); p.classList.add('su-warn-box'); w.appendChild(p); }
      });
      const h = r.fc_snap;
      if (h && h.fc) {
        const b = h.last_close, f = (q) => px(b * Math.exp(q[1]), r.cur) + ' (' + sg(Math.exp(q[1]) - 1) + '), ' + px(b * Math.exp(q[0])) + ' – ' + px(b * Math.exp(q[2]));
        w.appendChild(para('The forecast the table showed on its last day, from the close of ' + px(b, r.cur) + ' on ' + dT(h.last_date) + ':'));
        w.appendChild(mini(['', ...h.fc.map((x, i) => 'Month ' + (i + 1) + ' · ' + dT(x.date, false))], [['Forecast', ...h.fc.map((x) => f(x.q))], ['No-signal forecast', ...h.fc.map((x) => (x.base ? f(x.base) : '—'))]]));
      }
      return w;
    };
    // ---- the table: sortable columns, a detail row on click (like the other tables of this tab)
    const T = $(cfg.pre + '-dn-t'), head = T.querySelector('thead'), body = T.querySelector('tbody');
    const hr = el('tr');
    COLS.forEach((c) => {
      const th = el('th', c.cls || null); if (c.w) th.classList.add('cw-' + c.w); th.dataset.k = c.k; if (c.tip) th.title = c.tip;
      const b = el('button', null, c.label); b.type = 'button';
      b.addEventListener('click', () => { if (ST.k === c.k) ST.dir = -ST.dir; else { ST.k = c.k; ST.dir = c.dir || 1; } draw(); });
      th.appendChild(b); hr.appendChild(th);
    });
    head.replaceChildren(hr);
    const keyOf = (r) => r.sym + '|' + r.setup_day;
    function draw() {
      head.querySelectorAll('th').forEach((th) => th.setAttribute('aria-sort', th.dataset.k === ST.k ? (ST.dir > 0 ? 'ascending' : 'descending') : 'none'));
      const col = COLS.find((c) => c.k === ST.k) || COLS[0];
      const rs = rows().slice().sort((a, b) => cmp(col.val(a), col.val(b)) * ST.dir || cmp(b.deadline, a.deadline));
      const out = [];
      rs.forEach((r) => {
        const key = keyOf(r), tr = el('tr'); tr.dataset.key = key; if (ST.open === key) tr.classList.add('sel');
        COLS.forEach((c) => { const x = c.cell(r); if (c.w) x.classList.add('cw-' + c.w); tr.appendChild(x); });
        tr.addEventListener('click', () => { ST.open = ST.open === key ? null : key; draw(); });
        out.push(tr);
        if (ST.open === key) {
          const dr = el('tr', 'scr-detail'), c = el('td'); c.colSpan = COLS.length;
          const inner = el('div'); inner.style.cssText = 'position:sticky;left:0;box-sizing:border-box;width:' + Math.max(280, T.closest('.tbl-wrap').clientWidth - 18) + 'px';
          inner.appendChild(detail(r)); c.appendChild(inner); dr.appendChild(c); out.push(dr);
        }
      });
      body.replaceChildren(...out);
      return rs.length;
    }
    function summary() {
      const rs = all().filter((r) => r.outcome); if (!rs.length) return '';
      const hit = rs.filter((r) => r.outcome.achieved).length, ests = rs.filter((r) => r.est && r.est.est != null), eds = rs.filter((r) => r.edge && r.edge.p != null);
      const avg = (a, f) => a.reduce((s, x) => s + f(x), 0) / a.length;
      let t = hit + ' of ' + rs.length + ' finished setups reached ' + GT + ' by the deadline (' + pct(hit / rs.length) + ', all markets)';
      if (ests.length) t += '; the estimated success rate shown for them averaged ' + pct(avg(ests, (x) => x.est.est)) + (ests.length < rs.length ? ' (' + ests.length + ' with an estimate)' : '');
      if (eds.length) t += ' and the signal strength on the setup day ' + pct(avg(eds, (x) => x.edge.p));
      ['very_strong', 'strong'].forEach((tg) => { const g = rs.filter((r) => r.edge && r.edge.tag === tg); if (g.length) t += '; tagged ' + tagName(tg) + ' on the setup day: ' + g.filter((r) => r.outcome.achieved).length + ' of ' + g.length; });
      return t + '.' + (rs.length < 30 ? ' Still few cases, so these rates move a lot with each new one.' : '');
    }
    function paint() {
      if (cur !== 1) { counts(); const n0 = rows().length; $(cfg.pre + '-dn-shown').textContent = ST.d ? n0 + (n0 === 1 ? ' setup shown' : ' setups shown') : ''; return; }
      const A = all(), resSel = $(cfg.pre + '-dn-res');
      const cr = (yes) => A.filter((r) => inM(r) && textOk(r) && !!(r.outcome && r.outcome.achieved) === yes).length;
      resSel.replaceChildren(...[['all', 'Every result'], ['yes', 'Goal reached (' + cr(true) + ')'], ['no', 'Goal missed (' + cr(false) + ')']].map(([v, t]) => { const o = el('option', null, t); o.value = v; return o; }));
      resSel.value = ST.res;
      document.querySelectorAll('#' + cfg.pre + '-dn-tabs button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.m === ST.mkt)));
      $(cfg.pre + '-dn-note').textContent = 'Stocks that left ' + cfg.name + ' because their deadline (' + N + ' trading days after the setup day) passed. A stock that still matches on its deadline day also leaves, and comes back to ' + cfg.name + ' as a new case with a new setup day, target and deadline; this row stays here as it was. Each row keeps what ' + cfg.name + ' showed on its last day there (signal strength, the setups with their conditions and levels, the estimated success rate, target, typical date and the forecast columns), its status then, and whether the stock reached the goal: a close at least ' + G + '% above the setup-day close within the ' + N + ' trading days, judged on the same daily closes as the table. Rows are added at the daily rebuild after the deadline (about 06:20 Stockholm time); the price now refreshes every minute while this tab is open.' + (cfg.pre === 'sux' ? ' The search box and the setup filter at the top of this tab apply here too.' : '') + ' Click a row for the conditions, levels and forecast.' + (ST.d && ST.d.built_local ? ' Last updated ' + dT(ST.d.built_local.slice(0, 10)) + ' at ' + ST.d.built_local.slice(11, 16) + ' Stockholm time.' : '');
      $(cfg.pre + '-dn-sum').textContent = summary();
      const rates = $(cfg.pre + '-dn-rates'); rates.replaceChildren();
      const rs = A.filter((r) => r.outcome && inM(r));
      if (rs.length) {
        const hit = rs.filter((r) => r.outcome.achieved).length;
        rates.appendChild(chip('Goal (' + GT + ') reached: ' + pct(hit / rs.length) + ' · ' + hit + ' of ' + rs.length, 'b2', 'Of the finished setups from ' + cfg.name + ', the share with a close at least ' + G + '% above the setup-day close by the deadline (' + N + ' trading days after the setup day); ' + (ST.mkt === 'All' ? 'all markets' : ST.mkt + ' only') + '. Each row shows it in “Goal reached by the deadline?”.'));
      }
      const n = draw();
      $(cfg.pre + '-dn-wrap').hidden = !n; $(cfg.pre + '-dn-empty').hidden = !!n;
      $(cfg.pre + '-dn-shown').textContent = ST.d ? n + (n === 1 ? ' setup shown' : ' setups shown') : '';
      if (!n) {
        const S = SUx(), cand = S && S.cur ? S.cur.candidates.filter((c) => c.complete && c.deadline) : [];
        const next = cand.map((c) => c.deadline).filter((d) => d >= todayIso()).sort()[0], who = next ? Array.from(new Set(cand.filter((c) => c.deadline === next).map((c) => c.name))) : [];
        const pend = ST.d && ST.d.pending ? Object.values(ST.d.pending).filter((p) => p.deadline && p.deadline < todayIso()).length : 0;
        $(cfg.pre + '-dn-empty').textContent = A.length ? 'No finished setups match these filters.' : (ST.err ? ST.err + ' ' : ST.d ? 'No finished setups yet: the first rows arrive when a deadline in ' + cfg.name + ' passes.' : 'Loading…') +
          (A.length ? '' : pend ? ' ' + pend + (pend === 1 ? ' stock has' : ' stocks have') + ' passed the deadline and move here at the next rebuild.' : next ? ' The next deadline in ' + cfg.name + ' is ' + dT(next) + ' (' + who.slice(0, 3).join(', ') + (who.length > 3 ? ' and ' + (who.length - 3) + ' more' : '') + '); they move here at the rebuild after it, about 06:20 Stockholm time.' : '');
      }
      counts();
    }
    const tabsBox = $(cfg.pre + '-dn-tabs');
    MARKETS.forEach((m) => { const b = el('button', null, m === 'All' ? 'All markets' : m); b.type = 'button'; b.dataset.m = m; b.addEventListener('click', () => { ST.mkt = m; ST.open = null; paint(); }); tabsBox.appendChild(b); });
    $(cfg.pre + '-dn-res').addEventListener('change', (e) => { ST.res = e.target.value; ST.open = null; paint(); });
    if ($('su-q') && cfg.pre === 'sux') $('su-q').addEventListener('input', () => setTimeout(paint, 0));
    if ($('su-setup') && cfg.pre === 'sux') $('su-setup').addEventListener('change', () => setTimeout(paint, 0));
    async function load() {
      try { const r = await fetch(cfg.file + '?t=' + Math.floor(Date.now() / 60000), { cache: 'no-cache' }); if (!r.ok) throw new Error('HTTP ' + r.status); ST.d = await r.json(); ST.err = null; }
      catch (e) { if (!ST.d) ST.err = 'Not available yet: the list is written by the daily rebuild of the holdings tables (about 06:20 Stockholm time).'; }
      paint(); live();
    }
    async function live() {
      if (cur !== 1 || document.hidden || !ST.d || (typeof LIVE !== 'undefined' && LIVE.paused)) return;
      const syms = Array.from(new Set(all().map((r) => r.sym))); if (!syms.length) return;
      try {
        const res = await fetch('https://scanner.tradingview.com/global/scan', { method: 'POST', headers: { 'Content-Type': 'text/plain;charset=UTF-8' }, body: JSON.stringify({ symbols: { tickers: syms }, columns: ['close'] }) });
        if (!res.ok) throw new Error('HTTP ' + res.status);
        const j = await res.json(), m = new Map(); (j.data || []).forEach((x) => { if (typeof x.d[0] === 'number') m.set(x.s, x.d[0]); });
        if (m.size) { ST.live = m; ST.liveAt = new Date(); paint(); }
      } catch (e) { /* keep the last prices */ }
    }
    // the study, setup names and signal-strength tiers come from the table's own script: repaint once it has loaded them
    let tries = 0; const wait = setInterval(() => { tries += 1; const S = SUx(); if ((S && S.study && S.cur) || tries > 120) { clearInterval(wait); paint(); } }, 500);
    let saved = null; try { saved = localStorage.getItem(cfg.store); } catch (e) { /* private mode */ }
    show(saved === 'done' ? 1 : 0, false);
    load();
    setInterval(live, 60000);
    setInterval(() => { if (!document.hidden) load(); }, 3600000);
    window['__' + cfg.pre] = { show, paint, state: ST };
  }
  const go = () => {
    make({ pre: 'sux', su: '__su', file: 'data/setups_done.json', goal: 20, days: 42, name: 'Table C', startId: 'su-c-note', endId: 'su-rm', store: 'st.inner.setups2', candLabel: 'Current candidates (Table C)', shownId: 'su-c-shown' });
    make({ pre: 'sdx', su: '__sd', file: 'data/setups_done_m1.json', goal: 10, days: 21, name: 'Table D', startId: 'sd-c-note', endId: 'sd-rm', store: 'st.inner.setups1', candLabel: 'Current candidates (Table D)', shownId: 'sd-c-shown' });
    make({ pre: 'sex', su: '__se', file: 'data/setups_done_w2.json', goal: 10, days: 10, name: 'Table E', startId: 'se-c-note', endId: 'se-rm', store: 'st.inner.setupsw2', candLabel: 'Current candidates (Table E)', shownId: 'se-c-shown' });
    make({ pre: 'sfx', su: '__sf', file: 'data/setups_done_w1.json', goal: 10, days: 5, name: 'Table F', startId: 'sf-c-note', endId: 'sf-rm', store: 'st.inner.setupsw1', candLabel: 'Current candidates (Table F)', shownId: 'sf-c-shown' });
    make({ pre: 'sgx', su: '__sg', file: 'data/setups_done_w1s.json', goal: 5, days: 5, name: 'Table G', startId: 'sg-c-note', endId: 'sg-rm', store: 'st.inner.setupsw1s', candLabel: 'Current candidates (Table G)', shownId: 'sg-c-shown' });
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', go); else go();
})();
</script>
''' + END


def main():
    s = open(PAGE, encoding="utf-8").read()
    if BEGIN in s:
        i = s.index(BEGIN)
        j = s.index(END, i) + len(END)
        s = s[:i] + BLOCK + s[j:]
    else:
        s = s.rstrip("\n") + "\n" + BLOCK + "\n"
    open(PAGE, "w", encoding="utf-8").write(s)
    print("finished setups of Tables C and D")


if __name__ == "__main__":
    main()
