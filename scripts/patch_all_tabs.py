#!/usr/bin/env python3
"""index.html: a "Setups: in all" tab on My holdings and on Strategy, listing the stocks that are in all five setup groups.

  My holdings  holdings listed in a table of every one of "Setups: ±20% in 2 months", "Setups: ±10% in 1 month", "Setups: ±10% in 2 weeks",
               "Setups: ±10% in 1 week" and "Setups: ±5% in 1 week" (the rise or the fall table of each), grouped: rise in all five,
               fall in all five, rise in some groups and fall in others.
  Strategy     stocks in all of Table C (+20% within 42 trading days), Table D (+10% within 21), Table E (+10% within 10),
               Table F (+10% within 5) and Table G (+5% within 5).

It uses the small read-only API of each table's code (the holdings modules get theirs from scripts/patch_holdings_setups.py, Table C
from scripts/patch_both_tabs.py, Tables D to G from the copies made by scripts/patch_setups_m1.py and scripts/patch_goal_tabs.py): a stock
counts exactly when that table lists it with no filter, and every column reads as in that table, live prices included. Each stock takes
five rows, one per group (side by side the five would run to over forty columns), with the status, signal strength, target price,
change since the setup day, setup day, typical date, deadline and setups. Finished setups are not included. It replaced the
"Setups: in both" tabs (two-month and one-month groups only), which were removed on 17 Dec 2026.

Under each table, a second one lists the finished setups (deadline passed) of those stocks: by default the stocks with a finished setup in
all five groups (from each tab's own Finished setups records: data/holdings_setups_done*.json through the holdings modules, and
data/setups_done*.json, read here for Tables C to G), or, picked from its dropdown, every finished setup of the stocks in all five now.

The tabs go last among the setup tabs: before "ETFs" on My holdings and before "Look up a stock" on Strategy.
Running it again replaces its parts.
"""

PAGE = "index.html"

H_BTN_BEFORE = '    <button type="button" role="tab" id="st-etfs" '
S_BTN_BEFORE = '    <button type="button" role="tab" id="st-strategy-lookup" '
H_BTN = ('    <button type="button" role="tab" id="st-all" data-sub="all" aria-controls="sub-all" aria-selected="false" '
         'title="Holdings that are in all five setup groups: ±20% in 2 months, ±10% in 1 month, ±10% in 2 weeks, ±10% in 1 week and ±5% in 1 week" '
         'tabindex="-1">Setups: in all</button>\n')
S_BTN = ('    <button type="button" role="tab" id="st-strategy-all" data-sub="all" aria-controls="sub-strategy-all" aria-selected="false" '
         'title="Stocks that are in all five tables: C (+20% in 2 months), D (+10% in 1 month), E (+10% in 2 weeks), F (+10% in 1 week) and G (+5% in 1 week)" '
         'tabindex="-1">Setups: in all</button>\n')
H_PANE_BEFORE = '\n  <div class="subpane" id="sub-etfs" '
S_PANE_BEFORE = '\n  <div class="subpane" id="sub-strategy-lookup" '
H_PANE = """
  <div class="subpane" id="sub-all" role="tabpanel" aria-labelledby="st-all" hidden>
  <section class="hs-card" id="hall">
    <h2>Holdings in all five setup groups</h2>
    <p class="hs-note" id="hall-note">Loading&hellip;</p>
    <div class="all-ctl"><label for="hall-show">Show</label><select id="hall-show"><option value="all">All holdings in all five</option><option value="rise">Rise in all five</option><option value="fall">Fall in all five</option><option value="mixed">Rise in some, fall in others</option></select>
      <label for="hall-str">Signal strength</label><select id="hall-str"><option value="all">Any</option><option value="strong">Strong or Very strong in all five</option><option value="very_strong">Very strong in all five</option><option value="one">Strong or Very strong in at least one</option></select><span class="mut" id="hall-shown"></span></div>
    <div class="tbl-wrap"><table class="hold all-t" id="hall-t"><thead></thead><tbody></tbody></table></div>
    <p class="hs-note" id="hall-how"></p>
  </section>
  <section class="hs-card" id="hall-dn">
    <h2>Finished setups of holdings in all five setup groups</h2>
    <p class="hs-note" id="hall-dn-note">Loading&hellip;</p>
    <div class="all-ctl"><label for="hall-dn-show">Show</label><select id="hall-dn-show"><option value="five">Holdings with a finished setup in all five groups</option><option value="now">Holdings in all five now (the table above): every finished setup</option></select><span class="mut" id="hall-dn-shown"></span></div>
    <p class="hs-note" id="hall-dn-sum"></p>
    <div class="tbl-wrap"><table class="hold all-t" id="hall-dn-t"><thead></thead><tbody></tbody></table></div>
    <p class="hs-note" id="hall-dn-how"></p>
  </section>
  </div>
"""
S_PANE = """
  <div class="subpane" id="sub-strategy-all" role="tabpanel" aria-labelledby="st-strategy-all" hidden>
  <section class="hs-card" id="sall">
    <h2>Stocks in all five tables: C, D, E, F and G</h2>
    <p class="hs-note" id="sall-note">Loading&hellip;</p>
    <div class="all-ctl"><label for="sall-str">Signal strength</label><select id="sall-str"><option value="all">Any</option><option value="strong">Strong or Very strong in all five</option><option value="very_strong">Very strong in all five</option><option value="one">Strong or Very strong in at least one</option></select><span class="mut" id="sall-shown"></span></div>
    <div class="tbl-wrap"><table class="hold all-t" id="sall-t"><thead></thead><tbody></tbody></table></div>
    <p class="hs-note" id="sall-how"></p>
  </section>
  <section class="hs-card" id="sall-dn">
    <h2>Finished setups of stocks in all five tables: C, D, E, F and G</h2>
    <p class="hs-note" id="sall-dn-note">Loading&hellip;</p>
    <div class="all-ctl"><label for="sall-dn-show">Show</label><select id="sall-dn-show"><option value="five">Stocks with a finished setup in all five tables</option><option value="now">Stocks in all five now (the table above): every finished setup</option></select><span class="mut" id="sall-dn-shown"></span></div>
    <p class="hs-note" id="sall-dn-sum"></p>
    <div class="tbl-wrap"><table class="hold all-t" id="sall-dn-t"><thead></thead><tbody></tbody></table></div>
    <p class="hs-note" id="sall-dn-how"></p>
  </section>
  </div>
"""

CSS_AFTER = "  .pane[hidden] { display: none; }\n"
CSS_MARK, CSS_END = '  /* "Setups: in all" (scripts/patch_all_tabs.py) */\n', '  /* end "Setups: in all" */\n'
CSS = CSS_MARK + """  table.all-t th { padding: 8px; white-space: normal; vertical-align: bottom; }
  table.all-t td { vertical-align: top; }
  table.all-t td.all-stock p { margin: 0 0 3px; }
  table.all-t td.all-click { cursor: pointer; }
  table.all-t td.all-stock .chart-link { font-weight: 600; text-align: left; }
  table.all-t td.all-st { min-width: 10rem; white-space: normal; }
  table.all-t td.all-st .chip { margin: 0 4px 3px 0; display: inline-block; }
  table.all-t td.all-sig, table.all-t td.all-set { white-space: normal; }
  table.all-t td.all-stock, table.all-t thead tr:first-child th:first-child { position: sticky; left: 0; z-index: 1; background: var(--color-panel, var(--color-bg)); box-shadow: 1px 0 0 var(--color-border-line); }
  table.all-t td.all-stock { min-width: 10rem; max-width: 14rem; white-space: normal; }
  table.all-t tr.all-grp td { background: color-mix(in srgb, var(--color-fg) 5%, transparent); font-weight: 600; }
  table.all-t tbody tr { cursor: default; }
  table.all-t tbody tr.all-start > td { border-top: 2px solid var(--color-border-line); }
  table.all-t td.all-lead { vertical-align: top; }
  table.all-t td.all-lead .all-pin { position: sticky; top: calc(var(--all-head, 56px) + 8px); }
  table.all-t td.all-as { min-width: 7.5rem; white-space: normal; }
  table.all-t td.all-goal { min-width: 8.5rem; white-space: normal; }
  table.all-t td.all-goal b { display: block; font-weight: 600; }
  /* the two long columns get room so each row stays short (five rows a stock), and the box is taller */
  :is(#pane-holdings, #pane-strategy) table.all-t td.all-set { min-width: 26rem; }
  :is(#pane-holdings, #pane-strategy) table.all-t td.all-sig { min-width: 12rem; }
  :is(#hall, #sall, #hall-dn, #sall-dn) .tbl-wrap { max-height: max(560px, calc(100vh - 140px)); }
  table.all-t .hsx-sub { white-space: normal; }
  table.all-t td.all-res { min-width: 12rem; white-space: normal; }
  table.all-t td.all-res .chip { margin: 0 4px 3px 0; display: inline-block; }
  .all-ctl { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; font-size: var(--cds-font-size-caption); margin: 4px 0 10px; }
  .all-ctl select { font: inherit; padding: 4px 8px; border: 1px solid var(--color-border-line); border-radius: var(--cds-radius); background: var(--color-bg); color: var(--color-fg); }
""" + CSS_END

JS_BEFORE = "<script>\n  // ---------- parts of each page: the bar of tabs under the header (scripts/patch_page_tabs.py) ----------\n"
J_BEGIN, J_END = "<script>\n  // BEGIN Setups: in all (scripts/patch_all_tabs.py)", "  // END Setups: in all\n</script>\n"
JS = J_BEGIN + r"""
  (function () {
    'use strict';
    const $ = (id) => document.getElementById(id);
    const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
    const money = (v, cur) => v == null || !isFinite(v) ? '—' : v.toLocaleString('en-GB', { minimumFractionDigits: v >= 1000 ? 0 : 2, maximumFractionDigits: v >= 1000 ? 0 : 2 }) + (cur ? ' ' + cur : '');
    const day = (iso) => iso ? new Date(iso.slice(0, 10) + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }) : '—';
    const chip = (t, cls, tip) => { const s = el('span', 'chip ' + cls, t); if (tip) s.title = tip; return s; };
    const list = (xs) => xs.length < 2 ? xs.join('') : xs.slice(0, -1).join(', ') + ' and ' + xs[xs.length - 1];
    const pc = (x) => Math.round(x * 100) + '%';
    // the five groups, longest goal first (the module each table is drawn by, its goal and how long it keeps a stock after the setup day)
    const HG = [
      { w: '__hsx', name: 'Setups: ±20% in 2 months', short: '±20% in 2 months', move: 0.20, days: 42 },
      { w: '__hsm', name: 'Setups: ±10% in 1 month', short: '±10% in 1 month', move: 0.10, days: 21 },
      { w: '__hw2', name: 'Setups: ±10% in 2 weeks', short: '±10% in 2 weeks', move: 0.10, days: 10 },
      { w: '__hw1', name: 'Setups: ±10% in 1 week', short: '±10% in 1 week', move: 0.10, days: 5 },
      { w: '__hw1s', name: 'Setups: ±5% in 1 week', short: '±5% in 1 week', move: 0.05, days: 5 },
    ];
    const SG = [
      { w: '__su', tab: 'Table C', file: 'data/setups_done.json', short: '+20% in 2 months', move: 0.20, days: 42 },
      { w: '__sd', tab: 'Table D', file: 'data/setups_done_m1.json', short: '+10% in 1 month', move: 0.10, days: 21 },
      { w: '__se', tab: 'Table E', file: 'data/setups_done_w2.json', short: '+10% in 2 weeks', move: 0.10, days: 10 },
      { w: '__sf', tab: 'Table F', file: 'data/setups_done_w1.json', short: '+10% in 1 week', move: 0.10, days: 5 },
      { w: '__sg', tab: 'Table G', file: 'data/setups_done_w1s.json', short: '+5% in 1 week', move: 0.05, days: 5 },
    ];
    const N = HG.length;
    // the stock's name opens its chart (the same TradingView pop-up as the other tables); the whole cell can be clicked
    const stockCell = (name, sym, shown, extra) => {
      const c = el('td', 'all-stock all-lead'), p = el('p');
      if (typeof openChart === 'function') {
        const b = el('button', 'chart-link', name); b.type = 'button'; b.title = 'Open the chart of ' + name;
        b.addEventListener('click', (e) => { e.stopPropagation(); openChart(sym, name); });
        p.append(b);
        c.classList.add('all-click'); c.addEventListener('click', () => openChart(sym, name));
      } else p.append(el('b', null, name));
      c.append(p, el('p', 'mut', shown + (extra ? ' · ' + extra : '')));
      if (window.__halal) c.appendChild(window.__halal.slot(sym));   // the halal chip of Every holding (scripts/patch_halal_everywhere.py)
      return c;
    };
    const visible = (id) => { const p = $(id); return p && !p.hidden && !p.closest('.pane').hidden; };
    // the cells of a table's own column (so they read exactly as in that table)
    function borrow(cols, key, r) {
      const c = (cols || []).find((x) => x.k === key);
      if (!c) return el('td', null, '—');
      const x = c.cell(r);
      const cel = typeof x === 'string' ? el('td', c.cls || null, x) : x;
      if (cel.classList) [...cel.classList].filter((k) => k.startsWith('cw-')).forEach((k) => cel.classList.remove(k));
      if (c.tip && !cel.title) cel.title = c.tip;
      return cel;
    }
    const SUB = ['Status', 'Signal strength', 'Target price', 'This stock since the setup day', 'Setup day', 'Typical date if reached', 'Deadline'];
    function head(tbl, lead, goal, last) {
      const r = el('tr');
      lead.concat([[goal, '']], SUB.map((t, i) => [t, [2, 3].includes(i) ? 'num' : '']), [[last, '']]).forEach(([t, cls]) => r.append(el('th', cls || null, t)));
      tbl.querySelector('thead').replaceChildren(r);
      return lead.length + 2 + SUB.length;
    }
    // a cell that spans a stock's five rows: its content stays in view while those rows scroll under the header
    const lead = (td, n) => { td.rowSpan = n; td.classList.add('all-lead'); const d = el('div', 'all-pin'); d.append(...td.childNodes); td.append(d); return td; };
    const pinTop = (T) => T.style.setProperty('--all-head', (T.tHead ? T.tHead.offsetHeight : 0) + 'px');
    const rank = (t) => t === 'very_strong' ? 2 : t === 'strong' ? 1 : 0;
    const okStr = (strf, tags) => strf === 'all' || (strf === 'one' ? tags.some((t) => !!t) : tags.every((t) => strf === 'strong' ? !!t : t === 'very_strong'));
    const shortest = (G) => { const m = Math.min(...G.map((g) => g.days)); return G.map((g, i) => [g, i]).filter(([g]) => g.days === m); };
    const lastBar = (o) => (o && (o.bar_date || (o.last_bar && Object.values(o.last_bar).sort().pop()))) || null;
    // when the five groups are not all from the same close, say which is which
    function barNote(G, objs, fmt, noun, item) {
      const by = new Map();
      objs.forEach((o, i) => { const b = lastBar(o); if (b) { if (!by.has(b)) by.set(b, []); by.get(b).push(G[i]); } });
      if (by.size < 2) return '';
      const parts = [...by.entries()].sort((a, b) => a[0] < b[0] ? -1 : 1).map(([b, gs], j) => fmt(gs) + (j === 0 ? ' are' : '') + ' from the close of ' + day(b));
      return ' Right now the ' + noun + ' are not all from the same close: ' + list(parts) + ', as each is rebuilt on its own, so ' + item + ' whose setup day is the newer close can be missing from the older ones until their next rebuild.';
    }

    // ---------------------------------------------------------------- My holdings
    function drawHoldings() {
      const T = $('hall-t'), tb = T && T.querySelector('tbody');
      if (!tb) return;
      const M = HG.map((g) => window[g.w]);
      if (!M.every((X) => X && X.api && X.api.ready())) { $('hall-note').textContent = 'Waiting for all five setup groups to load…'; return; }
      const ncol = head(T, [['Stock', ''], ['In all five as', ''], ['Price now', 'num']], 'Setup group', 'Setups or fall patterns');
      // each group lists a holding in one of its two tables: the rise table if it is there, else the fall table
      const maps = M.map((X) => {
        const a = X.api.rows(), m = new Map();
        a.up.forEach((r) => m.set(r.sym, ['rise', r])); a.fall.forEach((r) => { if (!m.has(r.sym)) m.set(r.sym, ['fall', r]); });
        return m;
      });
      const inAll = [...maps[0].keys()].filter((s) => maps.every((m) => m.has(s))).map((s) => ({ sym: s, m: maps.map((m) => m.get(s)) }));
      const kind = (x) => x.m.every((v) => v[0] === 'rise') ? 'rise' : x.m.every((v) => v[0] === 'fall') ? 'fall' : 'mixed';
      const tags = (x) => x.m.map((v, i) => M[i].api.tag(v[1]));
      const score = (x) => tags(x).reduce((s, t) => s + rank(t), 0);
      const groups = [
        ['rise', 'Rise in all five', 'In the rise table of all five groups.'],
        ['fall', 'Fall in all five', 'In the fall table of all five groups.'],
        ['mixed', 'Rise in some, fall in others', 'A rise setup in some groups and a fall pattern in others: the goals point different ways.'],
      ];
      const show = $('hall-show').value, strf = $('hall-str').value;
      tb.replaceChildren();
      const counts = {};
      let shown = 0;
      groups.forEach(([k, label, tip]) => {
        counts[k] = inAll.filter((x) => kind(x) === k).length;
        if (show !== 'all' && show !== k) return;
        const rows = inAll.filter((x) => kind(x) === k && okStr(strf, tags(x))).sort((x, y) => score(y) - score(x) || x.m[0][1].name.localeCompare(y.m[0][1].name));
        shown += rows.length;
        if (!rows.length) return;
        const g = el('tr', 'all-grp'); const gc = el('td', null, label + ' (' + rows.length + ')'); gc.colSpan = ncol; gc.title = tip; g.append(gc); tb.append(g);
        rows.forEach((x) => {
          const r0 = x.m[0][1], nr = x.m.filter((v) => v[0] === 'rise').length;
          x.m.forEach(([side, r], i) => {
            const G = HG[i], A = M[i].api, tr = el('tr', i === 0 ? 'all-start' : '');
            if (i === 0) {
              tr.append(lead(stockCell(r0.name, r0.sym, r0.sym, r0.market), N));
              tr.append(lead(el('td', 'all-as', k === 'rise' ? 'Rise in all five' : k === 'fall' ? 'Fall in all five' : 'Rise in ' + nr + ', fall in ' + (N - nr)), N));
              tr.append(lead(el('td', 'num', money(A.px(r0), r0.cur)), N));
            }
            const gcell = el('td', 'all-goal'); gcell.append(el('b', null, G.short)); gcell.title = G.name; tr.append(gcell);
            const cols = A.cols()[side === 'rise' ? 'up' : 'fall'];
            const mv = Math.round(((side === 'rise' ? (M[i].d && M[i].d.move_up) : A.down()) || G.move) * 100);
            const st = el('td', 'all-st');
            st.append(chip(side === 'rise' ? 'Rise +' + mv + '%' : 'Fall −' + mv + '%', side === 'rise' ? 'b1' : 'e1', side === 'rise' ? 'Listed in the rise table of this group' : 'Listed in the fall table of this group'));
            st.append(side === 'rise' ? A.upStatus(r) : A.fallStatus(r));
            const sig = borrow(cols, 'edge', r); sig.classList.add('all-sig');
            const set = borrow(cols, side === 'rise' ? 'setups' : 'rules', r); set.classList.add('all-set');
            [st, sig, borrow(cols, 'tgt', r), borrow(cols, 'since', r), borrow(cols, 'sd', r), borrow(cols, 'typ', r), borrow(cols, 'dl', r), set].forEach((c) => tr.append(c));
            tb.append(tr);
          });
        });
      });
      if (!shown) { const tr = el('tr'); const c = el('td', 'mut', inAll.length ? 'None with this choice.' : 'No holding is in all five setup groups right now.'); c.colSpan = ncol; tr.append(c); tb.append(tr); }
      pinTop(T);
      $('hall-shown').textContent = shown + ' shown';
      const sizes = HG.map((g, i) => maps[i].size + (i === 0 ? ' holding' + (maps[i].size === 1 ? '' : 's') + ' listed' : '') + ' in “' + g.name + '”');
      const sh = shortest(HG), shIn = sh.every(([g, i]) => [...maps[i].keys()].every((s) => maps.every((m) => m.has(s))));
      const shNames = sh.length === 2 && sh.every(([g]) => / week$/.test(g.short)) ? 'the two one-week groups' : list(sh.map(([g]) => '“' + g.name + '”'));
      $('hall-note').textContent = (inAll.length
        ? inAll.length + ' holding' + (inAll.length === 1 ? ' is' : 's are') + ' in all five setup groups: ' + counts.rise + ' rise in all five, ' + counts.fall + ' fall in all five and ' + counts.mixed + ' rise in some and fall in others. Of the ' + list(sizes) + '.'
        : 'No holding is in all five setup groups right now (' + list(sizes) + ').') +
        (inAll.length && shIn ? ' Every holding of ' + shNames + ' is in all five: the five groups use the same setups and fall rules, and each keeps a holding for as many trading days after its setup day as its goal runs (' + list(HG.map((g) => String(g.days))) + '). So what this tab adds is the five goals side by side, and whether they point the same way.' : '') +
        barNote(HG, M.map((X) => X.d), (gs) => list(gs.map((g) => '“' + g.name + '”')), 'groups', 'a holding');
      $('hall-how').textContent = 'A holding counts when the tables of all five tabs list it, with no filter (all markets, every signal strength). Each group shows a holding in only one of its two tables, the one where it applies more, and that is the table named in the Status column. Each holding takes five rows, one per group, and every row reads as in that group’s table, live prices included: the target is the setup-day close plus or minus the group’s move, the typical date is when half of the past cases that reached the goal had got there, and the deadline is ' + list(HG.map((g) => String(g.days))).replace(/ and /, ' or ') + ' trading days after the setup day. Finished setups are not included. Within each group, holdings with the most Strong and Very strong signals come first.';
    }

    // ---------------------------------------------------------------- Strategy
    function drawStrategy() {
      const T = $('sall-t'), tb = T && T.querySelector('tbody');
      if (!tb) return;
      const M = SG.map((g) => window[g.w]);
      if (!M.every((C) => C && C.api && C.cur && C.api.cols())) { $('sall-note').textContent = 'Waiting for Tables C, D, E, F and G to load…'; return; }
      const ncol = head(T, [['Stock', ''], ['Price now', 'num']], 'Table', 'Matching setups (historical success rate)');
      const maps = M.map((C) => new Map(C.api.rows().map((g) => [g.sym, g])));
      const strf = $('sall-str').value;
      const all = [...maps[0].keys()].filter((s) => maps.every((m) => m.has(s))).map((s) => maps.map((m) => m.get(s)));
      const tags = (x) => x.map((g, i) => M[i].api.tag(g));
      const score = (x) => tags(x).reduce((s, t) => s + rank(t), 0);
      const rows = all.filter((x) => okStr(strf, tags(x)))
        .sort((x, y) => score(y) - score(x) || ((y[0].bestRate || 0) - (x[0].bestRate || 0)) || x[0].name.localeCompare(y[0].name));
      tb.replaceChildren();
      rows.forEach((x) => {
        x.forEach((g, i) => {
          const A = M[i].api, G = SG[i], tr = el('tr', i === 0 ? 'all-start' : '');
          if (i === 0) {
            tr.append(lead(stockCell(g.name, g.sym, g.sym.replace(/^[A-Z_]+:/, ''), g.market), N));
            tr.append(lead(el('td', 'num', money(A.px(g), g.cur)), N));
          }
          const tcell = el('td', 'all-goal'); tcell.append(el('b', null, G.tab), el('span', 'mut', G.short)); tr.append(tcell);
          const cols = A.cols();
          const st = borrow(cols, 'cst', g); st.classList.add('all-st');
          const sig = borrow(cols, 'sig', g); sig.classList.add('all-sig');
          const set = borrow(cols, 'setups', g); set.classList.add('all-set');
          [st, sig, borrow(cols, 'tgt', g), borrow(cols, 'since', g), borrow(cols, 'sd', g), borrow(cols, 'typ', g), borrow(cols, 'dl', g), set].forEach((c) => tr.append(c));
          tb.append(tr);
        });
      });
      if (!rows.length) { const tr = el('tr'); const c = el('td', 'mut', all.length ? 'None with this choice.' : 'No stock is in all five tables right now.'); c.colSpan = ncol; tr.append(c); tb.append(tr); }
      pinTop(T);
      $('sall-shown').textContent = rows.length + ' shown';
      const sh = shortest(SG), shIn = sh.every(([g, i]) => maps[i].size && [...maps[i].keys()].every((s) => maps.every((m) => m.has(s))));
      const tabs = (xs) => 'Table' + (xs.length > 1 ? 's ' : ' ') + list(xs.map((g) => g.tab.replace('Table ', '')));
      const longer = SG.filter((g, i) => !sh.some(([, j]) => j === i));
      $('sall-note').textContent = all.length + ' stock' + (all.length === 1 ? ' is' : 's are') + ' in all five tables, of the ' + list(SG.map((g, i) => maps[i].size + ' in ' + g.tab)) + '.' + (all.length ? ' Stocks with the most Strong and Very strong signals come first.' : '') +
        (all.length && shIn ? ' Every stock in ' + tabs(sh.map(([g]) => g)) + ' is also in ' + tabs(longer) + ': all five use the same setups, and each table keeps a stock for as many trading days after its setup day as its goal runs (' + list(SG.map((g) => String(g.days))) + '). So this list is ' + tabs(sh.map(([g]) => g)) + ' with all five goals side by side.' : '') +
        barNote(SG, M.map((C) => C.cur), (gs) => tabs(gs), 'tables', 'a stock');
      $('sall-how').textContent = 'A stock counts when all five tables list it with no filter (all markets, every setup, every signal strength; near-misses one condition short are left out). The same setups are judged against five goals: a close 20% above the setup-day close within 42 trading days (Table C), 10% within 21 (Table D), 10% within 10 (Table E), 10% within 5 (Table F) and 5% within 5 (Table G), so the success rates, signal strength, target, typical date and deadline differ between them. Each stock takes five rows, one per table, and every row reads as in its table, live prices included.';
    }

    // ---------------------------------------------------------------- finished setups (the rows whose deadline has passed)
    // the same records as each tab's own Finished setups table: holdings from the modules (data/holdings_setups_done*.json),
    // Tables C to G read here (data/setups_done*.json)
    const sg = (v) => v == null ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v * 100).toFixed(1) + '%';
    const sub = (t) => el('span', 'hsx-sub', t);
    const tdL = (parts, cls) => { const x = el('td', cls || null); parts.filter((t) => t != null && t !== '').forEach((t, i) => x.append(i ? sub(t) : el('span', null, t))); return x; };
    const shortDay = (iso) => iso ? new Date(iso.slice(0, 10) + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' }) : '—';
    const END = (mv) => ({ reached: 'Reached +' + mv + '%', fell: 'Fell ' + mv + '%', below: 'Below invalidation', above: 'Above invalidation', still: 'Still matching', gone: 'No longer matching' });
    // one row: what the group's own Finished setups table shows, in fewer columns
    function doneCells(r, side, mv, days, names) {
      const o = r.outcome || {}, rise = side === 'rise', res = el('td', 'all-res');
      if (names.side) res.append(chip(rise ? 'Rise +' + mv + '%' : 'Fall −' + mv + '%', rise ? 'b1' : 'e1', rise ? 'Came from the rise table of this group' : 'Came from the fall table of this group'));
      res.append(o.achieved ? chip(rise ? 'Yes: reached +' + mv + '%' : 'Yes: fell ' + mv + '%', rise ? 'b2' : 'e2', 'A close at least ' + mv + '% ' + (rise ? 'above' : 'below') + ' the setup-day close by the deadline.')
        : chip(rise ? 'No: missed +' + mv + '%' : 'No: did not fall ' + mv + '%', 'n', 'No close ' + mv + '% ' + (rise ? 'above' : 'below') + ' the setup-day close by the deadline.'));
      if (o.achieved && o.hit_date) res.append(sub('on ' + day(o.hit_date) + (o.hit_after ? ' (trading day ' + o.hit_after + ' of ' + days + ')' : '')));
      if (o.best != null) res.append(sub((rise ? 'highest close ' : 'lowest close ') + sg(o.best) + (o.best_date ? ' on ' + shortDay(o.best_date) : '')));
      if (o.from_snapshot) res.append(sub('judged on the table’s last reading (no daily bars)'));
      else if (o.complete === false) res.append(sub('closes up to ' + shortDay(o.end_date) + ' only'));
      const atdl = o.end_close == null ? tdL(['—'], 'num') : tdL([money(o.end_close, r.cur), sg(o.end_chg) + ' from the setup-day close'], 'num');
      const sd = tdL([day(r.setup_day), 'close ' + money(r.setup_close, r.cur)]);
      const dl = tdL([day(r.deadline), days + ' trading days after the setup day']);
      const end = tdL([END(mv)[r.end_status] || r.end_status || '—', r.seen ? 'on ' + day(r.seen) : '']);
      const set = el('td', 'all-set');
      const items = rise ? (r.setups || []).map((m) => [names.setup(m.setup), m.rate, m.n, null]) : (r.rules || []).map((m) => [names.rule(m.rule), m.rate, m.n, m.passed]);
      items.forEach(([nm, rate, n, passed]) => { const d = el('span', 'hsx-ml', nm + ' · ' + (rate == null ? 'too few cases' : (rate * 100).toFixed(1) + '% of ' + n) + ' '); if (passed === false) d.append(chip('did not pass the test', 'n')); set.append(d); });
      if (!items.length) set.textContent = '—';
      return [res, atdl, sd, dl, end, set];
    }
    // the stocks to show: those with a finished setup in every group (or those in all five now), each with every finished setup it has
    function doneBlocks(lists, now, show) {
      const by = lists.map((L) => { const m = new Map(); L.forEach((r) => { if (!m.has(r.sym)) m.set(r.sym, []); m.get(r.sym).push(r); }); return m; });
      const syms = show === 'now' ? [...now].filter((s) => by.some((m) => m.has(s))) : [...by[0].keys()].filter((s) => by.every((m) => m.has(s)));
      return syms.map((s) => {
        const per = by.map((m) => (m.get(s) || []).slice().sort((x, y) => (x.setup_day < y.setup_day ? 1 : -1)));
        const any = per.find((x) => x.length)[0];
        return { sym: s, name: any.name, market: any.market, held: per.flat().some((r) => r.held_now !== false), per,
                 hits: per.filter((x) => x.some((r) => r.outcome && r.outcome.achieved)).length };
      }).sort((x, y) => y.hits - x.hits || x.name.localeCompare(y.name));
    }
    function doneSummary(G, blocks, label) {
      const parts = G.map((g, i) => {
        const rs = blocks.flatMap((b) => b.per[i]).filter((r) => r.outcome);
        if (!rs.length) return null;
        const k = (side) => { const a = rs.filter((r) => (r.side || 'rise') === side); return a.length ? side + ' ' + a.filter((r) => r.outcome.achieved).length + ' of ' + a.length : null; };
        const sides = [k('rise'), k('fall')].filter(Boolean);
        return label(g) + ' ' + rs.filter((r) => r.outcome.achieved).length + ' of ' + rs.length + (sides.length > 1 ? ' (' + sides.join(', ') + ')' : '');
      }).filter(Boolean);
      return parts.length ? 'Goal reached by the deadline, of the finished setups shown: ' + parts.join('; ') + '.' + (blocks.flatMap((b) => b.per.flat()).length < 30 ? ' Still few cases, so these shares move a lot with each new one.' : '') : '';
    }
    // which groups have no finished setup yet, and when their first deadline is
    function firstDue(G, lists, dues, name) {
      const t = []; const today = new Date().toISOString().slice(0, 10);
      G.forEach((g, i) => { if (lists[i].length) return; const d = (dues[i] || []).filter((x) => x && x >= today).sort()[0]; t.push(name(g) + (d ? ' (first deadline ' + day(d) + ')' : '')); });
      return t.length ? ' No finished setups yet in ' + list(t) + ': a setup moves there the day after its deadline, unless it still matches on the latest close.' : '';
    }
    function since(G, lists, name) {
      const t = G.map((g, i) => { const d = lists[i].map((r) => r.setup_day).sort()[0]; return d ? name(g) + ' from ' + shortDay(d) : null; }).filter(Boolean);
      return t.length ? ' The groups started keeping finished setups at different times, so their records begin on different setup days: ' + list(t) + '.' : '';
    }
    // the stocks of the tables above (in all five now)
    function inAllHoldings(M) {
      const sets = M.map((X) => { const a = X.api.rows(), m = new Set(); a.up.forEach((r) => m.add(r.sym)); a.fall.forEach((r) => m.add(r.sym)); return m; });
      return [...sets[0]].filter((x) => sets.every((m) => m.has(x)));
    }
    function inAllStrategy(M) {
      const sets = M.map((C) => new Set(C.api.rows().map((g) => g.sym)));
      return [...sets[0]].filter((x) => sets.every((m) => m.has(x)));
    }
    function drawDone(T, blocks, G, M, opts) {
      const tb = T.querySelector('tbody');
      const r = el('tr'); [['Stock', ''], [opts.groupHead, ''], ['Goal reached by the deadline?', ''], ['Close at the deadline', 'num'], ['Setup day', ''], ['Deadline', ''], ['Status on its last day in the table', ''], [opts.lastHead, '']].forEach(([t, c]) => r.append(el('th', c || null, t)));
      T.querySelector('thead').replaceChildren(r);
      tb.replaceChildren();
      blocks.forEach((b) => {
        const rows = b.per.flatMap((L, i) => L.map((x) => [i, x]));
        rows.forEach(([i, x], j) => {
          const tr = el('tr', j === 0 ? 'all-start' : '');
          if (j === 0) tr.append(lead(stockCell(b.name, b.sym, opts.shown(b), b.market + (b.held ? '' : ' · no longer held')), rows.length));
          const gcell = el('td', 'all-goal'); gcell.append(el('b', null, opts.groupName(G[i]))); if (opts.groupSub) gcell.append(el('span', 'mut', opts.groupSub(G[i]))); tr.append(gcell);
          doneCells(x, x.side || 'rise', opts.move(i, x), G[i].days, opts.names(i)).forEach((c) => tr.append(c));
          tb.append(tr);
        });
      });
      if (!blocks.length) { const tr = el('tr'); const c = el('td', 'mut', opts.empty); c.colSpan = 8; tr.append(c); tb.append(tr); }
      pinTop(T);
      return blocks.length;
    }
    function drawDoneHoldings() {
      const T = $('hall-dn-t');
      if (!T) return;
      const M = HG.map((g) => window[g.w]);
      if (!M.every((X) => X && X.api && X.api.ready())) { $('hall-dn-note').textContent = 'Waiting for all five setup groups to load…'; return; }
      const lists = M.map((X) => (X.dd && X.dd.done) || []);
      const now = new Set(inAllHoldings(M));
      const show = $('hall-dn-show').value, blocks = doneBlocks(lists, now, show);
      const n = drawDone(T, blocks, HG, M, {
        groupHead: 'Setup group', lastHead: 'Setups or fall patterns', groupName: (g) => g.short,
        shown: (b) => b.sym, move: (i, x) => Math.round(((x.side === 'fall' ? M[i].api.down() : (M[i].d && M[i].d.move_up)) || HG[i].move) * 100),
        names: (i) => ({ side: true, setup: (k) => M[i].api.setupName(k), rule: (k) => M[i].api.ruleName(k) }),
        empty: show === 'now' ? 'None of the holdings in all five now has a finished setup yet.' : 'No holding has a finished setup in all five groups yet.',
      });
      const five = doneBlocks(lists, now, 'five').length, nowN = doneBlocks(lists, now, 'now').length;
      $('hall-dn-show').options[0].textContent = 'Holdings with a finished setup in all five groups (' + five + ')';
      $('hall-dn-show').options[1].textContent = 'Holdings in all five now (the table above): every finished setup (' + nowN + ')';
      $('hall-dn-shown').textContent = n + (n === 1 ? ' holding' : ' holdings') + ' · ' + blocks.reduce((s, b) => s + b.per.flat().length, 0) + ' finished setups';
      $('hall-dn-note').textContent = 'Finished setups kept: ' + list(HG.map((g, i) => lists[i].length + ' in “' + g.name + '”')) + '.' +
        firstDue(HG, lists, M.map((X) => X.d ? X.d.up.concat(X.d.fall_all || []).map((r) => r.deadline) : []), (g) => '“' + g.name + '”') + since(HG, lists, (g) => g.short);
      $('hall-dn-sum').textContent = doneSummary(HG, blocks, (g) => g.short + ':');
      $('hall-dn-how').textContent = 'The finished setups are the ones in each group’s own Finished setups table: rows of its rise or fall table whose deadline has passed (' + list(HG.map((g) => String(g.days))) + ' trading days after the setup day). “Holdings with a finished setup in all five groups” lists a holding when every group has at least one finished setup for it; as in the table above, the setup days need not be the same. “Holdings in all five now” takes the holdings of the table above instead. Each holding shows every finished setup it has, one row each, newest setup day first within a group, with whether it reached that group’s goal by the deadline, its close on the deadline and the status its table showed on its last day. Holdings with the most groups where the goal was reached come first.';
    }
    function drawDoneStrategy() {
      const T = $('sall-dn-t');
      if (!T) return;
      const M = SG.map((g) => window[g.w]);
      if (!SD.d) { $('sall-dn-note').textContent = 'Loading…'; loadStrategyDone(); return; }
      const lists = SD.d.map((d) => (d && d.done) || []);
      const now = new Set(M.every((C) => C && C.api && C.cur) ? inAllStrategy(M) : []);
      const show = $('sall-dn-show').value, blocks = doneBlocks(lists, now, show);
      const n = drawDone(T, blocks, SG, M, {
        groupHead: 'Table', lastHead: 'Matching setups (historical success rate)', groupName: (g) => g.tab, groupSub: (g) => g.short,
        shown: (b) => b.sym.replace(/^[A-Z_]+:/, ''), move: (i) => Math.round(((SD.d[i] && SD.d[i].move) || SG[i].move) * 100),
        names: (i) => ({ side: false, setup: (k) => (M[i] && M[i].api ? M[i].api.setupName(k) : k), rule: (k) => k }),
        empty: show === 'now' ? 'None of the stocks in all five now has a finished setup yet.' : 'No stock has a finished setup in all five tables yet.',
      });
      const five = doneBlocks(lists, now, 'five').length, nowN = doneBlocks(lists, now, 'now').length;
      $('sall-dn-show').options[0].textContent = 'Stocks with a finished setup in all five tables (' + five + ')';
      $('sall-dn-show').options[1].textContent = 'Stocks in all five now (the table above): every finished setup (' + nowN + ')';
      $('sall-dn-shown').textContent = n + (n === 1 ? ' stock' : ' stocks') + ' · ' + blocks.reduce((s, b) => s + b.per.flat().length, 0) + ' finished setups';
      $('sall-dn-note').textContent = 'Finished setups kept: ' + list(SG.map((g, i) => lists[i].length + ' in ' + g.tab)) + '.' +
        firstDue(SG, lists, SD.d.map((d) => d && d.pending ? Object.values(d.pending).map((r) => r.deadline) : []), (g) => g.tab) + since(SG, lists, (g) => g.tab);
      $('sall-dn-sum').textContent = doneSummary(SG, blocks, (g) => g.tab + ':');
      $('sall-dn-how').textContent = 'The finished setups are the ones in each table’s own Finished setups list: listed stocks whose deadline has passed (' + list(SG.map((g) => String(g.days))) + ' trading days after the setup day for Tables C, D, E, F and G). “Stocks with a finished setup in all five tables” lists a stock when every table has at least one finished setup for it; as in the table above, the setup days need not be the same. “Stocks in all five now” takes the stocks of the table above instead. Each stock shows every finished setup it has, one row each, newest setup day first within a table, with whether it reached that table’s goal by the deadline, its close on the deadline and the status the table showed on its last day. Stocks with the most tables where the goal was reached come first.';
    }
    const SD = { d: null, at: 0, busy: false };
    async function loadStrategyDone() {
      if (SD.busy || (SD.d && Date.now() - SD.at < 600000)) return;
      SD.busy = true;
      try {
        const t = Math.floor(Date.now() / 60000);
        SD.d = await Promise.all(SG.map((g) => fetch(g.file + '?t=' + t, { cache: 'no-cache' }).then((r) => (r.ok ? r.json() : null)).catch(() => null)));
        SD.at = Date.now();
      } finally { SD.busy = false; }
      if (visible('sub-strategy-all')) drawDoneStrategy();
    }

    function draw() {
      if (visible('sub-all')) { drawHoldings(); drawDoneHoldings(); }
      if (visible('sub-strategy-all')) { drawStrategy(); if (SD.d && Date.now() - SD.at > 600000) loadStrategyDone(); drawDoneStrategy(); }
    }
    ['hall-show', 'hall-str'].forEach((id) => $(id) && $(id).addEventListener('change', drawHoldings));
    $('sall-str') && $('sall-str').addEventListener('change', drawStrategy);
    $('hall-dn-show') && $('hall-dn-show').addEventListener('change', drawDoneHoldings);
    $('sall-dn-show') && $('sall-dn-show').addEventListener('change', drawDoneStrategy);
    // the ten tables load on their own: try until they are there, then follow their live updates once a minute
    let tries = 0;
    const boot = setInterval(() => { tries++; draw(); if (tries > 60) clearInterval(boot); }, 2000);
    setInterval(draw, 60000);
    window.addEventListener('live-setups', draw);                // the statuses re-checked on TradingView's newer bar (scripts/patch_live_setups.py)
    if (window.dash && dash.onData) dash.onData(draw);           // drawn again when its tab is shown
    window.addEventListener('hashchange', () => setTimeout(draw, 50));
    document.addEventListener('click', (e) => { if (e.target && (e.target.id === 'st-all' || e.target.id === 'st-strategy-all')) setTimeout(draw, 30); });
    window.__allTab = { draw: draw };
  })();
""" + J_END


def next_part(s, i):
    """Where the part after the one at i starts (its leading newline)."""
    return s.index('\n  <div class="subpane" ', i + 1)


def main():
    s = open(PAGE, encoding="utf-8").read()
    for btn_before, btn, pane_before, pane in ((H_BTN_BEFORE, H_BTN, H_PANE_BEFORE, H_PANE), (S_BTN_BEFORE, S_BTN, S_PANE_BEFORE, S_PANE)):
        bid = btn.split('id="')[1].split('"')[0]
        if 'id="%s"' % bid in s:                                  # already there: take it out first
            i = s.index('    <button type="button" role="tab" id="%s"' % bid)
            s = s[:i] + s[s.index("\n", i) + 1:]
            pid = pane.split('id="')[1].split('"')[0]
            i = s.index('\n  <div class="subpane" id="%s"' % pid)
            s = s[:i] + s[next_part(s, i):]
        assert s.count(btn_before) == 1, btn_before
        i = s.index(btn_before)
        s = s[:i] + btn + s[i:]
        assert s.count(pane_before) == 1, pane_before
        k = s.index(pane_before)
        s = s[:k] + pane + s[k:]
    if CSS_MARK in s:
        i = s.index(CSS_MARK)
        s = s[:i] + s[s.index(CSS_END, i) + len(CSS_END):]
    assert s.count(CSS_AFTER) == 1, CSS_AFTER
    s = s.replace(CSS_AFTER, CSS_AFTER + CSS, 1)
    if J_BEGIN in s:
        i = s.index(J_BEGIN)
        s = s[:i] + s[s.index(J_END, i) + len(J_END) + 1:]
    assert s.count(JS_BEFORE) == 1
    s = s.replace(JS_BEFORE, JS + "\n" + JS_BEFORE, 1)
    open(PAGE, "w", encoding="utf-8").write(s)
    print("Setups: in all added to My holdings and Strategy")


if __name__ == "__main__":
    main()
