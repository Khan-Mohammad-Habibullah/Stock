#!/usr/bin/env python3
"""index.html: a "Setups: in both" tab on My holdings and on Strategy, listing the stocks that are in both setup groups.

  My holdings  holdings listed in a table of "Setups: ±20% in 2 months" (rise +20% or fall −20%) and also in a table of
               "Setups: ±10% in 1 month" (rise +10% or fall −10%), grouped: rise in both, fall in both, rise in one and fall in the other.
  Strategy     stocks in Table C (+20% within 42 trading days) and also in Table D (+10% within 21 trading days).

Each side is read from the module that draws its table, so a stock counts exactly when that table lists it with no filter (all markets,
every signal strength; on My holdings each group shows a holding in only one of its two tables, and that is the one used here). The
status, signal strength, target and deadline are the ones those tables show, live prices included. Finished setups are not included.

It adds a small read-only API to Table C's code (copied into Table D by scripts/patch_setups_m1.py, run after this); the holdings modules
get theirs from scripts/patch_holdings_setups.py. Running it again replaces its parts.
"""
import sys

PAGE = "index.html"

API_BEFORE = "    // ---- notes, status and method text\n"
API = """    // ---- for the "Setups: in both" tab (scripts/patch_both_tabs.py): the rows this table lists with no filter, and how each stands now
    SU.api = {
      rows: () => {
        if (!SU.cur) return [];
        const by = new Map();
        SU.cur.candidates.filter((c) => c.complete).forEach((c) => { if (!by.has(c.sym)) by.set(c.sym, []); by.get(c.sym).push(c); });
        return [...by.values()].map((ms) => {
          ms.sort((x, y) => (rateOf(y.setup) == null ? -1 : rateOf(y.setup)) - (rateOf(x.setup) == null ? -1 : rateOf(x.setup)));
          const g = Object.assign({}, ms[0], { ms, _k: ms[0].sym, bestRate: rateOf(ms[0].setup), _comp: true });
          g._below = ms.filter((m) => m.invalid != null && px(m) < m.invalid).map((m) => m.setup);
          g._cls = g._below.length ? 'below' : '';
          g._new = ms.some((m) => m.new);
          g._since = ms.map((m) => m.first_seen).sort()[0] || g.first_seen;
          return g;
        });
      },
      status: (g) => curStatusC(g), tag: (g) => sigTagC(g), chance: (g) => sigValC(g), px: (g) => px(g), since: (g) => sinceC(g),
      setupName: (k) => setupName(k), rate: (k) => rateOf(k), built: () => SU.cur && SU.cur.built, liveAt: () => SU.liveAt,
      cols: () => SU.colsC,
    };
"""
API_MARK = '    // ---- for the "Setups: in both" tab (scripts/patch_both_tabs.py)'

H_BTN_AFTER = '<button type="button" role="tab" id="st-setups1" '
S_BTN_AFTER = '<button type="button" role="tab" id="st-strategy-setups1" '
H_BTN = ('    <button type="button" role="tab" id="st-both" data-sub="both" aria-controls="sub-both" aria-selected="false" '
         'title="Holdings that are in both setup groups, ±20% in 2 months and ±10% in 1 month" tabindex="-1">Setups: in both</button>\n')
S_BTN = ('    <button type="button" role="tab" id="st-strategy-both" data-sub="both" aria-controls="sub-strategy-both" aria-selected="false" '
         'title="Stocks that are in both Table C (+20% in 2 months) and Table D (+10% in 1 month)" tabindex="-1">Setups: in both</button>\n')
H_PANE_AFTER = '<div class="subpane" id="sub-setups1" '
S_PANE_AFTER = '<div class="subpane" id="sub-strategy-setups1" '
H_PANE = """
  <div class="subpane" id="sub-both" role="tabpanel" aria-labelledby="st-both" hidden>
  <section class="hs-card" id="hboth">
    <h2>Holdings in both setup groups</h2>
    <p class="hs-note" id="hboth-note">Loading&hellip;</p>
    <div class="both-ctl"><label for="hboth-str">Signal strength</label><select id="hboth-str"><option value="all">Any</option><option value="strong">Strong or Very strong in both</option><option value="very_strong">Very strong in both</option></select></div>
    <h3 class="h3" id="hboth-up-h">Rise setups in both</h3>
    <p class="hs-note" id="hboth-up-note"></p>
    <div class="tbl-wrap"><table class="hold both-t" id="hboth-up-t"><thead></thead><tbody></tbody></table></div>
    <h3 class="h3" id="hboth-fall-h">Fall patterns in both</h3>
    <p class="hs-note" id="hboth-fall-note"></p>
    <div class="tbl-wrap"><table class="hold both-t" id="hboth-fall-t"><thead></thead><tbody></tbody></table></div>
    <h3 class="h3" id="hboth-mix-h">A rise setup in one group, a fall pattern in the other</h3>
    <p class="hs-note" id="hboth-mix-note"></p>
    <div class="tbl-wrap"><table class="hold both-t" id="hboth-mix-t"><thead></thead><tbody></tbody></table></div>
    <p class="hs-note" id="hboth-how"></p>
  </section>
  </div>
"""
S_PANE = """
  <div class="subpane" id="sub-strategy-both" role="tabpanel" aria-labelledby="st-strategy-both" hidden>
  <section class="hs-card" id="sboth">
    <h2>Rise setups in both Table C and Table D</h2>
    <p class="hs-note" id="sboth-note">Loading&hellip;</p>
    <div class="both-ctl"><label for="sboth-str">Signal strength</label><select id="sboth-str"><option value="all">Any</option><option value="strong">Strong or Very strong in both</option><option value="very_strong">Very strong in both</option></select><span class="mut" id="sboth-shown"></span></div>
    <div class="tbl-wrap"><table class="hold both-t" id="sboth-t"><thead></thead><tbody></tbody></table></div>
    <p class="hs-note" id="sboth-how"></p>
  </section>
  </div>
"""

CSS_AFTER = "  .pane[hidden] { display: none; }\n"
CSS = """  /* "Setups: in both" (scripts/patch_both_tabs.py) */
  table.both-t th { padding: 8px; white-space: normal; vertical-align: bottom; }
  table.both-t td { vertical-align: top; }
  table.both-t td.both-stock p { margin: 0 0 3px; }
  table.both-t th.both-g { text-align: left; background: color-mix(in srgb, var(--color-fg) 6%, transparent); }
  table.both-t .both-first { border-left: 2px solid var(--color-border-line); }
  table.both-t td.both-st { min-width: 10rem; white-space: normal; }
  table.both-t td.both-st .chip { margin: 0 4px 3px 0; display: inline-block; }
  table.both-t td.both-sig { min-width: 13rem; white-space: normal; }
  table.both-t td.both-set { min-width: 24rem; white-space: normal; }
  table.both-t td.both-stock, table.both-t thead tr:first-child th:first-child { position: sticky; left: 0; z-index: 1; background: var(--color-panel, var(--color-bg)); box-shadow: 1px 0 0 var(--color-border-line); }
  table.both-t td.both-stock { min-width: 10rem; max-width: 14rem; white-space: normal; }
  #hboth h3.h3 { margin-top: 22px; }
  table.both-t tbody tr { cursor: default; }
  .both-ctl { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; font-size: var(--cds-font-size-caption); margin: 4px 0 10px; }
  .both-ctl select { font: inherit; padding: 4px 8px; border: 1px solid var(--color-border-line); border-radius: var(--cds-radius); background: var(--color-bg); color: var(--color-fg); }
  /* end "Setups: in both" */
"""
CSS_END = '  /* end "Setups: in both" */\n'
CSS_MARK = '  /* "Setups: in both" (scripts/patch_both_tabs.py) */\n'

JS_BEFORE = "<script>\n  // ---------- parts of each page: the bar of tabs under the header (scripts/patch_page_tabs.py) ----------\n"
J_BEGIN, J_END = "<script>\n  // BEGIN Setups: in both (scripts/patch_both_tabs.py)", "  // END Setups: in both\n</script>\n"
JS = J_BEGIN + r"""
  (function () {
    'use strict';
    const $ = (id) => document.getElementById(id);
    const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
    const pct = (x, d) => x == null || !isFinite(x) ? '—' : (x > 0 ? '+' : x < 0 ? '−' : '') + Math.abs(x * 100).toFixed(d == null ? 1 : d) + '%';
    const share = (x) => x == null ? '—' : Math.round(x * 100) + '%';
    const money = (v, cur) => v == null || !isFinite(v) ? '—' : v.toLocaleString('en-GB', { minimumFractionDigits: v >= 1000 ? 0 : 2, maximumFractionDigits: v >= 1000 ? 0 : 2 }) + (cur ? ' ' + cur : '');
    const day = (iso) => iso ? new Date(iso.slice(0, 10) + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }) : '—';
    const chip = (t, cls, tip) => { const s = el('span', cls === 'am' ? 'hsx-chip-am' : 'chip ' + cls, t); if (tip) s.title = tip; return s; };
    const TAGC = { very_strong: 'b2', strong: 'b1' };
    const stockCell = (name, sym, extra) => { const c = el('td', 'both-stock'); c.append(el('p', null, null)); c.firstChild.append(el('b', null, name)); c.append(el('p', 'mut', sym + (extra ? ' · ' + extra : ''))); return c; };
    const visible = (id) => { const p = $(id); return p && !p.hidden && !p.closest('.pane').hidden; };

    // the cells of a table's own column (so they read exactly as in that table)
    function borrow(cols, key, r) {
      const c = cols.find((x) => x.k === key);
      if (!c) return el('td', null, '—');
      const x = c.cell(r);
      const cel = typeof x === 'string' ? el('td', c.cls || null, x) : x;
      if (cel.classList) [...cel.classList].filter((k) => k.startsWith('cw-')).forEach((k) => cel.classList.remove(k));
      if (c.tip && !cel.title) cel.title = c.tip;
      return cel;
    }
    const SUB_RISE = ['Status', 'Signal strength', 'Target price', 'This stock since the setup day', 'Setup day', 'Typical date if reached', 'Deadline', 'Setups'];
    const SUB_FALL = ['Status', 'Signal strength', 'Target price', 'This stock since the setup day', 'Setup day', 'Typical date if the fall comes', 'Deadline', 'Fall patterns'];
    const SUB_MIX = ['Table and status', 'Signal strength', 'Target price', 'This stock since the setup day', 'Setup day', 'Typical date if reached', 'Deadline', 'Setups or fall patterns'];
    function head(tbl, lead, groups, sub) {
      const th = (t, cls, span, rows) => { const x = el('th', cls, t); if (span) x.colSpan = span; if (rows) x.rowSpan = rows; return x; };
      const r1 = el('tr'), r2 = el('tr');
      lead.forEach(([t, cls]) => r1.append(th(t, cls, 0, 2)));
      groups.forEach((g) => {
        r1.append(th(g, 'both-g both-first', sub.length));
        sub.forEach((t, i) => r2.append(th(t, (i === 0 ? 'both-first ' : '') + ([2, 3].includes(i) ? 'num' : ''))));
      });
      tbl.querySelector('thead').replaceChildren(r1, r2);
      return lead.length + groups.length * sub.length;
    }
    function sideCells(A, r, side, move, withChip) {
      const cols = A.cols()[side === 'rise' ? 'up' : 'fall'];
      const st = el('td', 'both-st both-first');
      if (withChip) st.append(chip(side === 'rise' ? 'Rise +' + move + '%' : 'Fall −' + move + '%', side === 'rise' ? 'b1' : 'e1', side === 'rise' ? 'Listed in the rise table of this group' : 'Listed in the fall table of this group'));
      st.append(side === 'rise' ? A.upStatus(r) : A.fallStatus(r));
      const sig = borrow(cols, 'edge', r); sig.classList.add('both-sig');
      const set = borrow(cols, side === 'rise' ? 'setups' : 'rules', r); set.classList.add('both-set');
      return [st, sig, borrow(cols, 'tgt', r), borrow(cols, 'since', r), borrow(cols, 'sd', r), borrow(cols, 'typ', r), borrow(cols, 'dl', r), set];
    }

    // ---------------------------------------------------------------- My holdings
    const rankH = (A, r) => { const t = A.tag(r); return t === 'very_strong' ? 2 : t === 'strong' ? 1 : 0; };
    function drawHoldings() {
      const X = window.__hsx, Y = window.__hsm;
      if (!$('hboth-up-t')) return;
      if (!X || !Y || !X.api || !Y.api || !X.api.ready() || !Y.api.ready()) { $('hboth-note').textContent = 'Waiting for both setup groups to load…'; return; }
      const a = X.api.rows(), b = Y.api.rows();
      const A = new Map(), B = new Map();
      a.up.forEach((r) => A.set(r.sym, ['rise', r])); a.fall.forEach((r) => { if (!A.has(r.sym)) A.set(r.sym, ['fall', r]); });
      b.up.forEach((r) => B.set(r.sym, ['rise', r])); b.fall.forEach((r) => { if (!B.has(r.sym)) B.set(r.sym, ['fall', r]); });
      const both = [...A.keys()].filter((s) => B.has(s)).map((s) => ({ sym: s, a: A.get(s), b: B.get(s) }));
      const kind = (x) => x.a[0] === x.b[0] ? x.a[0] : 'mixed';
      const strf = $('hboth-str').value;
      const okStr = (x) => strf === 'all' || [X.api.tag(x.a[1]), Y.api.tag(x.b[1])].every((t) => strf === 'strong' ? !!t : t === 'very_strong');
      const order = (x, y) => (rankH(X.api, y.a[1]) + rankH(Y.api, y.b[1])) - (rankH(X.api, x.a[1]) + rankH(Y.api, x.b[1])) || x.a[1].name.localeCompare(y.a[1].name);
      const counts = { rise: 0, fall: 0, mixed: 0 };
      both.forEach((x) => { counts[kind(x)]++; });
      const SPEC = {
        rise: { t: 'hboth-up', lead: [['Stock', ''], ['Price now', 'num']], groups: ['Setups: ±20% in 2 months · rise +20% within 42 trading days', 'Setups: ±10% in 1 month · rise +10% within 21 trading days'], sub: SUB_RISE, chip: false,
          title: 'Rise setups in both', what: 'In the rise table of both groups: a setup for +20% within two months and for +10% within one month.' },
        fall: { t: 'hboth-fall', lead: [['Stock', ''], ['Price now', 'num']], groups: ['Setups: ±20% in 2 months · fall −20% within two months', 'Setups: ±10% in 1 month · fall −10% within one month'], sub: SUB_FALL, chip: false,
          title: 'Fall patterns in both', what: 'In the fall table of both groups: a pattern for −20% within two months and for −10% within one month. Most of the fall rules did not pass their test (each table marks them), so read these as warnings to weigh rather than tested signals.' },
        mixed: { t: 'hboth-mix', lead: [['Stock', ''], ['Price now', 'num'], ['Which way', '']], groups: ['Setups: ±20% in 2 months', 'Setups: ±10% in 1 month'], sub: SUB_MIX, chip: true,
          title: 'A rise setup in one group, a fall pattern in the other', what: 'Each group shows a holding in only one of its two tables, the one where it applies more; for these the two groups chose differently, so the two goals point different ways.' },
      };
      Object.entries(SPEC).forEach(([k, sp]) => {
        const T = $(sp.t + '-t'), tb = T.querySelector('tbody');
        const ncol = head(T, sp.lead, sp.groups, sp.sub);
        const rows = both.filter((x) => kind(x) === k && okStr(x)).sort(order);
        tb.replaceChildren();
        rows.forEach((x) => {
          const r = x.a[1], tr = el('tr');
          tr.append(stockCell(r.name, r.sym, r.market));
          tr.append(el('td', 'num', money(X.api.px(r), r.cur)));
          if (k === 'mixed') tr.append(el('td', null, x.a[0] === 'rise' ? 'Rise +20%, fall −10%' : 'Fall −20%, rise +10%'));
          sideCells(X.api, r, x.a[0], 20, sp.chip).concat(sideCells(Y.api, x.b[1], x.b[0], 10, sp.chip)).forEach((c) => tr.append(c));
          tb.append(tr);
        });
        if (!rows.length) { const tr = el('tr'); const c = el('td', 'mut', counts[k] ? 'None with this signal strength.' : 'None right now.'); c.colSpan = ncol; tr.append(c); tb.append(tr); }
        $(sp.t + '-h').textContent = sp.title + ' (' + (rows.length === counts[k] ? counts[k] : rows.length + ' of ' + counts[k]) + ')';
        $(sp.t + '-note').textContent = sp.what + (rows.length > 1 ? ' Strong or Very strong signals in both come first.' : '');
      });
      const nA = A.size, nB = B.size, bInA = [...B.keys()].every((s) => A.has(s));
      $('hboth-note').textContent = both.length
        ? both.length + ' holding' + (both.length === 1 ? ' is' : 's are') + ' in both setup groups: ' + counts.rise + ' with a rise setup in both, ' + counts.fall + ' with a fall pattern in both and ' + counts.mixed + ' with one of each. Of the ' + nA + ' holdings listed in “Setups: ±20% in 2 months” and the ' + nB + ' in “Setups: ±10% in 1 month”.' +
          (bInA ? ' Every holding of the one-month group is also in the two-month group: both use the same setups and fall rules, and the one-month tables keep a holding for 21 trading days after its setup day, the two-month tables for 42. So what this tab adds is the two goals side by side, and whether they point the same way.' : '')
        : 'No holding is in both setup groups right now (' + nA + ' are listed in “Setups: ±20% in 2 months” and ' + nB + ' in “Setups: ±10% in 1 month”).';
      $('hboth-how').textContent = 'A holding counts when the tables of both tabs list it, with no filter (all markets, every signal strength). Every column reads as in that table, live prices included: the target is the setup-day close plus or minus the group’s move, the typical date is when half of the past cases that reached the goal had got there, and the deadline is 42 or 21 trading days after the setup day. Finished setups are not included.';
    }

    // ---------------------------------------------------------------- Strategy
    const rankS = (A, g) => { const t = A.tag(g); return t === 'very_strong' ? 2 : t === 'strong' ? 1 : 0; };
    function drawStrategy() {
      const C = window.__su, D = window.__sd, T = $('sboth-t'), tb = T && T.querySelector('tbody');
      if (!tb) return;
      if (!C || !D || !C.api || !D.api || !C.cur || !D.cur || !C.api.cols() || !D.api.cols()) { $('sboth-note').textContent = 'Waiting for Table C and Table D to load…'; return; }
      const ncol = head(T, [['Stock', ''], ['Price now', 'num']], ['Table C: +20% within 42 trading days', 'Table D: +10% within 21 trading days'], SUB_RISE.slice(0, 7).concat(['Matching setups (historical success rate)']));
      const a = new Map(C.api.rows().map((g) => [g.sym, g])), b = new Map(D.api.rows().map((g) => [g.sym, g]));
      const strf = $('sboth-str').value;
      const okStr = (x) => strf === 'all' || [C.api.tag(x.c), D.api.tag(x.d)].every((t) => strf === 'strong' ? !!t : t === 'very_strong');
      const all = [...a.keys()].filter((s) => b.has(s)).map((s) => ({ c: a.get(s), d: b.get(s) }));
      const both = all.filter(okStr)
        .sort((x, y) => (rankS(C.api, y.c) + rankS(D.api, y.d)) - (rankS(C.api, x.c) + rankS(D.api, x.d)) || ((y.d.bestRate || 0) - (x.d.bestRate || 0)) || x.c.name.localeCompare(y.c.name));
      const cellsC = (A, g) => {
        const cols = A.cols();
        const st = borrow(cols, 'cst', g); st.classList.add('both-st', 'both-first');
        const sig = borrow(cols, 'sig', g); sig.classList.add('both-sig');
        const set = borrow(cols, 'setups', g); set.classList.add('both-set');
        return [st, sig, borrow(cols, 'tgt', g), borrow(cols, 'since', g), borrow(cols, 'sd', g), borrow(cols, 'typ', g), borrow(cols, 'dl', g), set];
      };
      tb.replaceChildren();
      both.forEach((x) => {
        const g = x.c, tr = el('tr');
        tr.append(stockCell(g.name, g.sym.replace(/^[A-Z_]+:/, ''), g.market));
        tr.append(el('td', 'num', money(C.api.px(g), g.cur)));
        cellsC(C.api, g).concat(cellsC(D.api, x.d)).forEach((c) => tr.append(c));
        tb.append(tr);
      });
      if (!both.length) { const tr = el('tr'); const c = el('td', 'mut', all.length ? 'None with this choice.' : 'No stock is in both tables right now.'); c.colSpan = ncol; tr.append(c); tb.append(tr); }
      $('sboth-shown').textContent = both.length + ' shown';
      const dInC = [...b.keys()].every((s) => a.has(s));
      $('sboth-note').textContent = all.length + ' stock' + (all.length === 1 ? ' is' : 's are') + ' in both Table C and Table D, of the ' + a.size + ' in Table C and the ' + b.size + ' in Table D.' + (all.length ? ' Stocks with Strong or Very strong signals in both come first.' : '') +
        (dInC && b.size ? ' Every stock in Table D is also in Table C: both use the same setups, and Table D keeps a stock for 21 trading days after its setup day, Table C for 42. So this list is Table D with both goals side by side: the success rate, signal strength and target for +20% within two months next to those for +10% within one month.' : '');
      $('sboth-how').textContent = 'The Strategy tab has rise setups only (Tables C and D list candidates for a rise), so there is no fall table here; fall patterns are on My holdings. A stock counts when both tables list it with no filter (all markets, every setup, every signal strength; near-misses one condition short are left out). The same setups are judged against two goals: a close 20% above the setup-day close within 42 trading days (Table C) and 10% within 21 (Table D), so the success rates, signal strength, target, typical date and deadline differ between the two. Every column reads as in its table, live prices included.';
    }

    function draw() { if (visible('sub-both')) drawHoldings(); if (visible('sub-strategy-both')) drawStrategy(); }
    $('hboth-str') && $('hboth-str').addEventListener('change', drawHoldings);
    $('sboth-str') && $('sboth-str').addEventListener('change', drawStrategy);
    // the four tables load on their own: try until they are there, then follow their live updates once a minute
    let tries = 0;
    const boot = setInterval(() => { tries++; draw(); if (tries > 60) clearInterval(boot); }, 2000);
    setInterval(draw, 60000);
    if (window.dash && dash.onData) dash.onData(draw);           // drawn again when its tab is shown
    window.addEventListener('hashchange', () => setTimeout(draw, 50));
    document.addEventListener('click', (e) => { if (e.target && (e.target.id === 'st-both' || e.target.id === 'st-strategy-both')) setTimeout(draw, 30); });
    window.__both = { draw: draw };
  })();
""" + J_END


COLS_OLD = "    const drawC = table('su-c', SU.C, suOrderC(["
COLS_NEW = "    const drawC = table('su-c', SU.C, SU.colsC = suOrderC(["


def next_part(s, i):
    """Where the part after the one at i starts (its leading newline)."""
    return s.index('\n  <div class="subpane" ', i + 1)


def main():
    s = open(PAGE, encoding="utf-8").read()
    # Table C's read-only API (Table D gets a copy from scripts/patch_setups_m1.py)
    if API_MARK in s:
        i = s.index(API_MARK)
        j = s.index("    };\n", i) + len("    };\n")
        s = s[:i] + s[j:]
    if COLS_NEW not in s:                  # keep Table C's columns where the API can reach them
        assert s.count(COLS_OLD) == 1
        s = s.replace(COLS_OLD, COLS_NEW, 1)
    first = s.index(API_BEFORE)            # Table C's own (Table D's line has "(Table D)" after it)
    s = s[:first] + API + s[first:]
    # the tabs and their parts
    for btn_after, btn, pane_after, pane in ((H_BTN_AFTER, H_BTN, H_PANE_AFTER, H_PANE), (S_BTN_AFTER, S_BTN, S_PANE_AFTER, S_PANE)):
        if btn.split('id="')[1].split('"')[0] in s:          # already there: replace
            bid = btn.split('id="')[1].split('"')[0]
            i = s.index('    <button type="button" role="tab" id="%s"' % bid)
            s = s[:i] + s[s.index("\n", i) + 1:]
            pid = pane.split('id="')[1].split('"')[0]
            i = s.index('\n  <div class="subpane" id="%s"' % pid)
            s = s[:i] + s[next_part(s, i):]
        assert s.count(btn_after) == 1, btn_after
        i = s.index("\n", s.index(btn_after)) + 1
        s = s[:i] + btn + s[i:]
        assert s.count(pane_after) == 1, pane_after
        k = next_part(s, s.index(pane_after))          # the setup blocks hold lines like a part's end: go by the next part's start
        s = s[:k] + pane + s[k:]
    if CSS_MARK in s:                      # the whole earlier block, up to its end mark (or, before there was one, its last rule)
        i = s.index(CSS_MARK)
        if CSS_END in s[i:]:
            j = s.index(CSS_END, i) + len(CSS_END)
        else:
            j = s.index("\n", s.index("  .both-ctl select {", i)) + 1
            while s[j:j + 2] != "  " or s[j:j + 3] == "  d":   # a fragment left by an earlier, wrong-length removal
                j = s.index("\n", j) + 1
        s = s[:i] + s[j:]
    s = s.replace(CSS_AFTER, CSS_AFTER + CSS, 1)
    if J_BEGIN in s:
        i = s.index(J_BEGIN)
        s = s[:i] + s[s.index(J_END, i) + len(J_END) + 1:]
    assert s.count(JS_BEFORE) == 1
    s = s.replace(JS_BEFORE, JS + "\n" + JS_BEFORE, 1)
    open(PAGE, "w", encoding="utf-8").write(s)
    print("Setups: in both added to My holdings and Strategy")


if __name__ == "__main__":
    main()
