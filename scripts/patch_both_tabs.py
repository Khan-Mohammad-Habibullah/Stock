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
          return g;
        });
      },
      status: (g) => curStatusC(g), tag: (g) => sigTagC(g), chance: (g) => sigValC(g), px: (g) => px(g), since: (g) => sinceC(g),
      setupName: (k) => setupName(k), rate: (k) => rateOf(k), built: () => SU.cur && SU.cur.built, liveAt: () => SU.liveAt,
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
    <div class="both-ctl"><label for="hboth-show">Show</label><select id="hboth-show"><option value="all">All holdings in both</option><option value="rise">Rise in both</option><option value="fall">Fall in both</option><option value="mixed">Rise in one, fall in the other</option></select>
      <label for="hboth-str">Signal strength</label><select id="hboth-str"><option value="all">Any</option><option value="strong">Strong or Very strong in both</option><option value="very_strong">Very strong in both</option></select><span class="mut" id="hboth-shown"></span></div>
    <div class="tbl-wrap"><table class="hold both-t" id="hboth-t"><thead><tr><th>Stock</th><th>In both as</th><th class="num">Price now</th><th>Setups: &plusmn;20% in 2 months</th><th>Setups: &plusmn;10% in 1 month</th></tr></thead><tbody></tbody></table></div>
    <p class="hs-note" id="hboth-how"></p>
  </section>
  </div>
"""
S_PANE = """
  <div class="subpane" id="sub-strategy-both" role="tabpanel" aria-labelledby="st-strategy-both" hidden>
  <section class="hs-card" id="sboth">
    <h2>Stocks in both Table C and Table D</h2>
    <p class="hs-note" id="sboth-note">Loading&hellip;</p>
    <div class="both-ctl"><label for="sboth-str">Signal strength</label><select id="sboth-str"><option value="all">Any</option><option value="strong">Strong or Very strong in both</option><option value="very_strong">Very strong in both</option></select><span class="mut" id="sboth-shown"></span></div>
    <div class="tbl-wrap"><table class="hold both-t" id="sboth-t"><thead><tr><th>Stock</th><th class="num">Price now</th><th>Table C: +20% within 42 trading days</th><th>Table D: +10% within 21 trading days</th></tr></thead><tbody></tbody></table></div>
    <p class="hs-note" id="sboth-how"></p>
  </section>
  </div>
"""

CSS_AFTER = "  .pane[hidden] { display: none; }\n"
CSS = """  /* "Setups: in both" (scripts/patch_both_tabs.py) */
  table.both-t th { padding: 8px; white-space: normal; vertical-align: bottom; }
  table.both-t td { vertical-align: top; }
  table.both-t td.both-side { min-width: 19rem; white-space: normal; }
  table.both-t td.both-side p, table.both-t td.both-stock p { margin: 0 0 3px; }
  table.both-t td.both-side .chip { margin-right: 4px; }
  table.both-t tr.both-grp td { background: color-mix(in srgb, var(--color-fg) 5%, transparent); font-weight: 600; }
  table.both-t tbody tr { cursor: default; }
  .both-ctl { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; font-size: var(--cds-font-size-caption); margin: 4px 0 10px; }
  .both-ctl select { font: inherit; padding: 4px 8px; border: 1px solid var(--color-border-line); border-radius: var(--cds-radius); background: var(--color-bg); color: var(--color-fg); }
"""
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

    // ---------------------------------------------------------------- My holdings
    function sideCell(A, r, side, move) {
      const c = el('td', 'both-side');
      const p1 = el('p');
      p1.append(chip(side === 'rise' ? 'Rise +' + move + '%' : 'Fall −' + move + '%', side === 'rise' ? 'b1' : 'e1', side === 'rise' ? 'Listed in the rise table of this group' : 'Listed in the fall table of this group'));
      p1.append(side === 'rise' ? A.upStatus(r) : A.fallStatus(r));
      c.append(p1);
      const tg = A.tag(r), ch = A.chance(r);
      const p2 = el('p');
      p2.append('Signal strength: ');
      if (tg) p2.append(chip(A.tagName(tg), TAGC[tg] || 'n')); else p2.append(el('span', null, 'Normal'));
      if (ch != null) p2.append(' · chance ' + share(ch));
      c.append(p2);
      const px = A.px(r), since = r.setup_close ? px / r.setup_close - 1 : null;
      const target = side === 'rise' ? r.target : r.setup_close * (1 - A.down());
      c.append(el('p', null, (side === 'rise' ? A.setupName(r.best) : A.ruleName(r.best)) + ' · target ' + money(target, r.cur)));
      const left = A.daysLeft(r);
      c.append(el('p', 'mut', 'Setup day ' + day(r.setup_day) + ' (' + pct(since, 1) + ' since) · deadline ' + day(r.deadline) + (left != null ? ' (' + left + ' trading day' + (left === 1 ? '' : 's') + ' left)' : '')));
      return c;
    }
    const rankH = (A, r) => { const t = A.tag(r); return t === 'very_strong' ? 2 : t === 'strong' ? 1 : 0; };
    function drawHoldings() {
      const X = window.__hsx, Y = window.__hsm, tb = $('hboth-t') && $('hboth-t').querySelector('tbody');
      if (!tb) return;
      if (!X || !Y || !X.api || !Y.api || !X.api.ready() || !Y.api.ready()) { $('hboth-note').textContent = 'Waiting for both setup groups to load…'; return; }
      const a = X.api.rows(), b = Y.api.rows();
      const A = new Map(), B = new Map();
      a.up.forEach((r) => A.set(r.sym, ['rise', r])); a.fall.forEach((r) => { if (!A.has(r.sym)) A.set(r.sym, ['fall', r]); });
      b.up.forEach((r) => B.set(r.sym, ['rise', r])); b.fall.forEach((r) => { if (!B.has(r.sym)) B.set(r.sym, ['fall', r]); });
      const both = [...A.keys()].filter((s) => B.has(s)).map((s) => ({ sym: s, a: A.get(s), b: B.get(s) }));
      const groups = [
        ['rise', 'Rise in both', 'In the rise table of both groups: setups for +20% within two months and for +10% within one month.'],
        ['fall', 'Fall in both', 'In the fall table of both groups: patterns for −20% within two months and for −10% within one month.'],
        ['mixed', 'Rise in one, fall in the other', 'A rise setup in one group and a fall pattern in the other: the two goals point different ways.'],
      ];
      const kind = (x) => x.a[0] === x.b[0] ? x.a[0] : 'mixed';
      const show = $('hboth-show').value, strf = $('hboth-str').value;
      const okStr = (x) => strf === 'all' || [X.api.tag(x.a[1]), Y.api.tag(x.b[1])].every((t) => strf === 'strong' ? !!t : t === 'very_strong');
      tb.replaceChildren();
      const counts = {};
      let shown = 0;
      groups.forEach(([k, label, tip]) => {
        counts[k] = both.filter((x) => kind(x) === k).length;
        if (show !== 'all' && show !== k) return;
        const rows = both.filter((x) => kind(x) === k && okStr(x)).sort((x, y) => (rankH(X.api, y.a[1]) + rankH(Y.api, y.b[1])) - (rankH(X.api, x.a[1]) + rankH(Y.api, x.b[1])) || x.a[1].name.localeCompare(y.a[1].name));
        shown += rows.length;
        if (!rows.length) return;
        const g = el('tr', 'both-grp'); const gc = el('td', null, label + ' (' + rows.length + ')'); gc.colSpan = 5; gc.title = tip; g.append(gc); tb.append(g);
        rows.forEach((x) => {
          const r = x.a[1], tr = el('tr');
          tr.append(stockCell(r.name, r.sym, r.market));
          tr.append(el('td', null, k === 'mixed' ? (x.a[0] === 'rise' ? 'Rise +20%, fall −10%' : 'Fall −20%, rise +10%') : k === 'rise' ? 'Rise in both' : 'Fall in both'));
          tr.append(el('td', 'num', money(X.api.px(r), r.cur)));
          tr.append(sideCell(X.api, r, x.a[0], 20), sideCell(Y.api, x.b[1], x.b[0], 10));
          tb.append(tr);
        });
      });
      if (!shown) { const tr = el('tr'); const c = el('td', 'mut', both.length ? 'None with this choice.' : 'No holding is in both setup groups right now.'); c.colSpan = 5; tr.append(c); tb.append(tr); }
      $('hboth-shown').textContent = shown + ' shown';
      const nA = A.size, nB = B.size, bInA = [...B.keys()].every((s) => A.has(s));
      $('hboth-note').textContent = both.length
        ? both.length + ' holding' + (both.length === 1 ? ' is' : 's are') + ' in both setup groups: ' + counts.rise + ' rise in both, ' + counts.fall + ' fall in both and ' + counts.mixed + ' rise in one and fall in the other. Of the ' + nA + ' holdings listed in “Setups: ±20% in 2 months” and the ' + nB + ' in “Setups: ±10% in 1 month”.' +
          (bInA ? ' Every holding of the one-month group is also in the two-month group: both use the same setups and fall rules, and the one-month tables keep a holding for 21 trading days after its setup day, the two-month tables for 42. So what this tab adds is the two goals side by side, and whether they point the same way.' : '')
        : 'No holding is in both setup groups right now (' + nA + ' are listed in “Setups: ±20% in 2 months” and ' + nB + ' in “Setups: ±10% in 1 month”).';
      $('hboth-how').textContent = 'A holding counts when the tables of both tabs list it, with no filter (all markets, every signal strength). Each group shows a holding in only one of its two tables, the one where it applies more, and that is the table named here. Status, signal strength, target and deadline are the ones those tables show, with live prices from TradingView; finished setups are not included. Within each group, holdings with Strong or Very strong signals in both come first.';
    }

    // ---------------------------------------------------------------- Strategy
    function sideC(A, g, move) {
      const c = el('td', 'both-side');
      const st = A.status(g), p1 = el('p');
      p1.append(chip(st.t, st.cls, st.tip));
      c.append(p1);
      const tg = A.tag(g), ch = A.chance(g), p2 = el('p');
      p2.append('Signal strength: ');
      if (tg) p2.append(chip(tg === 'very_strong' ? 'Very strong' : 'Strong', TAGC[tg])); else p2.append(el('span', null, ch == null ? '—' : 'Normal'));
      if (ch != null) p2.append(' · chance ' + share(ch));
      c.append(p2);
      const names = g.ms.map((m) => A.setupName(m.setup) + (A.rate(m.setup) != null ? ' (' + share(A.rate(m.setup)) + ' reached +' + move + '%)' : '')).join('; ');
      c.append(el('p', null, names + ' · target ' + money(g.target, g.cur)));
      c.append(el('p', 'mut', 'Setup day ' + day(g.stock_entry_bar) + ' (' + pct(A.since(g), 1) + ' since) · deadline ' + day(g.deadline)));
      return c;
    }
    const rankS = (A, g) => { const t = A.tag(g); return t === 'very_strong' ? 2 : t === 'strong' ? 1 : 0; };
    function drawStrategy() {
      const C = window.__su, D = window.__sd, tb = $('sboth-t') && $('sboth-t').querySelector('tbody');
      if (!tb) return;
      if (!C || !D || !C.api || !D.api || !C.cur || !D.cur) { $('sboth-note').textContent = 'Waiting for Table C and Table D to load…'; return; }
      const a = new Map(C.api.rows().map((g) => [g.sym, g])), b = new Map(D.api.rows().map((g) => [g.sym, g]));
      const strf = $('sboth-str').value;
      const okStr = (x) => strf === 'all' || [C.api.tag(x.c), D.api.tag(x.d)].every((t) => strf === 'strong' ? !!t : t === 'very_strong');
      const all = [...a.keys()].filter((s) => b.has(s)).map((s) => ({ c: a.get(s), d: b.get(s) }));
      const both = all.filter(okStr)
        .sort((x, y) => (rankS(C.api, y.c) + rankS(D.api, y.d)) - (rankS(C.api, x.c) + rankS(D.api, x.d)) || ((y.d.bestRate || 0) - (x.d.bestRate || 0)) || x.c.name.localeCompare(y.c.name));
      tb.replaceChildren();
      both.forEach((x) => {
        const g = x.c, tr = el('tr');
        tr.append(stockCell(g.name, g.sym.replace(/^[A-Z_]+:/, ''), g.market));
        tr.append(el('td', 'num', money(C.api.px(g), g.cur)));
        tr.append(sideC(C.api, g, 20), sideC(D.api, x.d, 10));
        tb.append(tr);
      });
      if (!both.length) { const tr = el('tr'); const c = el('td', 'mut', all.length ? 'None with this choice.' : 'No stock is in both tables right now.'); c.colSpan = 4; tr.append(c); tb.append(tr); }
      $('sboth-shown').textContent = both.length + ' shown';
      const dInC = [...b.keys()].every((s) => a.has(s));
      $('sboth-note').textContent = all.length + ' stock' + (all.length === 1 ? ' is' : 's are') + ' in both Table C and Table D, of the ' + a.size + ' in Table C and the ' + b.size + ' in Table D.' + (all.length ? ' Stocks with Strong or Very strong signals in both come first.' : '') +
        (dInC && b.size ? ' Every stock in Table D is also in Table C: both use the same setups, and Table D keeps a stock for 21 trading days after its setup day, Table C for 42. So this list is Table D with both goals side by side: the success rate, signal strength and target for +20% within two months next to those for +10% within one month.' : '');
      $('sboth-how').textContent = 'A stock counts when both tables list it with no filter (all markets, every setup, every signal strength; near-misses one condition short are left out). The same setups are judged against two goals: a close 20% above the setup-day close within 42 trading days (Table C) and 10% within 21 (Table D), so the success rates, signal strength and target differ between the two. Status and prices are the ones the tables show, live from TradingView.';
    }

    function draw() { if (visible('sub-both')) drawHoldings(); if (visible('sub-strategy-both')) drawStrategy(); }
    ['hboth-show', 'hboth-str'].forEach((id) => $(id) && $(id).addEventListener('change', drawHoldings));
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
    if CSS_MARK in s:
        i = s.index(CSS_MARK)
        s = s[:i] + s[i + len(CSS):]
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
