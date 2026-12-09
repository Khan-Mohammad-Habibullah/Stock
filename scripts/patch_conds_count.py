#!/usr/bin/env python3
"""Conditions met, beside each stock, in both holdings setup tabs (Setups: ±20% in 2 months and Setups: ±10% in 1 month) (9 Dec 2026).

Beside the name of every stock in the Rise setups, Fall patterns, Finished setups and near-match tables, and in the
"Matching now" boxes under the tables, a small number such as 4/5: the most conditions the stock meets of any one rise setup
(rise rows) or fall rule (fall rows) on the latest close — a full match first (the one with the most conditions), otherwise the
highest count met (ties: the setup with the fewest conditions, i.e. the closest to a full match). 0 when no condition of any
setup is met. Only the number is shown; its tooltip names the setup and the day.

The counts come from the live setup matching (TradingView's newer daily bar, re-checked every minute) when it has a bar newer
than the rebuild's, otherwise from the rebuild: holdings_setups.py writes "met_up" and "met_fall" ({key: [met, total]}) for every
holding in "stocks" (before that rebuild, the partial matches near_up / near_fall are used).
Running it again changes nothing.
"""
import sys

PATH = "index.html"
MARK = "<!-- BEGIN conditions-met helpers (patch_conds_count.py) -->"

HELPERS = MARK + """
<style>
  /* the most conditions met beside a stock's name (scripts/patch_conds_count.py) */
  .cn-n { display: inline-block; margin-left: 0.1em; padding: 0 0.45em; border: 1px solid var(--color-border-line); border-radius: 999px;
          color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); line-height: 1.45; font-variant-numeric: tabular-nums; white-space: nowrap; vertical-align: 0.05em; }
  .cn-n.full { color: var(--color-fg); border-color: var(--color-fg-muted); font-weight: 600; }
</style>
<script>
(() => {
  // shared by both holdings setup tabs: the most conditions a stock meets of any one rise setup or fall rule on the latest close
  const day = (s) => { try { return new Date(s + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }); } catch (e) { return s; } };
  // [key, met, total]: a full match first (the most conditions), otherwise the most met, then the fewest conditions
  const pick = (list) => list.reduce((b, x) => {
    if (!b) return x;
    const fx = x[2] > 0 && x[1] === x[2], fb = b[2] > 0 && b[1] === b[2];
    if (fx !== fb) return fx ? x : b;
    if (fx) return x[2] > b[2] ? x : b;
    return x[1] > b[1] || (x[1] === b[1] && x[2] < b[2]) ? x : b;
  }, null);
  const isFall = (k) => k.indexOf('f_') === 0;
  window.CONDN = {
    // st: the stock's entry in "stocks" of holdings_setups(_m1).json (or null); side: 'rise' | 'fall'
    best: (sym, side, st) => {
      const L = window.__liveSetups ? window.__liveSetups.now(sym) : null;
      if (L && L.n && L.conds) {        // TradingView has a daily bar newer than the rebuild's
        const list = Object.keys(L.conds).filter((k) => isFall(k) === (side === 'fall')).map((k) => [k, L.met[k] || 0, Object.keys(L.conds[k]).length]);
        if (list.length) return { b: pick(list), live: true, final: !!L.final, date: L.date };
      }
      if (!st) return null;
      const m = side === 'rise' ? st.met_up : st.met_fall;
      const list = m ? Object.keys(m).map((k) => [k, m[k][0], m[k][1]]) : ((side === 'rise' ? st.near_up : st.near_fall) || []).map((x) => [x[0], x[1], x[2]]);
      return list.length ? { b: pick(list), live: false, final: true, date: st.last_date } : null;
    },
    // the number beside the name; name(k): the setup's or rule's name, for the tooltip
    el: (sym, side, st, name) => {
      const R = window.CONDN.best(sym, side, st); if (!R) return null;
      const k = R.b[0], met = R.b[1], tot = R.b[2], full = tot > 0 && met === tot;
      const s = document.createElement('span');
      s.className = 'cn-n' + (full ? ' full' : '');
      s.textContent = met ? met + '/' + tot : '0';
      const what = side === 'rise' ? 'rise setup' : 'fall rule';
      const when = R.live ? (R.final ? 'the close of ' + day(R.date) + ' (TradingView)' : 'today’s price so far (' + day(R.date) + ', TradingView; the close decides)') : 'the close of ' + day(R.date);
      s.title = met ? 'Most conditions met of any one ' + what + ' on ' + when + ': ' + met + ' of ' + tot + (full ? ' (every condition)' : '') + ', ' + (name ? name(k) : k) + '.'
        : 'No condition of any ' + what + ' is met on ' + when + '.';
      return s;
    },
    tip: (side) => 'The number beside a stock: the most conditions it meets of any one ' + (side === 'rise' ? 'rise setup' : side === 'fall' ? 'fall rule' : 'rise setup (rise rows) or fall rule (fall rows)') + ' on the latest close, such as 4/5 (4 of that setup’s 5 conditions); a full match counts first. 0: none met. Hover the number for the setup and the day.',
  };
})();
</script>
<!-- END conditions-met helpers -->
"""

# (old, new, expected count): the two holdings blocks (2-month and 1-month copies) share this code
EDITS = [
    ("""    const nameTd = (r) => {
      const c = el('td', 'nm');""",
     """    const nameTd = (r, side) => {
      const c = el('td', 'nm');""", 2),
    ("""      c.append(document.createTextNode(' '), el('span', 'tk', r.sym.split(':')[1]));
      if (window.__halal) c.appendChild(window.__halal.slot(r.sym));   // the halal chip of Every holding (scripts/patch_halal_everywhere.py)
      return c;
    };""",
     """      c.append(document.createTextNode(' '), el('span', 'tk', r.sym.split(':')[1]));
      // the most conditions met of any one rise setup or fall rule on the latest close (scripts/patch_conds_count.py)
      if (side && window.CONDN) { const n = CONDN.el(r.sym, side, (HX.d && (HX.d.stocks || []).find((x) => x.sym === r.sym)) || null, side === 'rise' ? sname : fname); if (n) c.append(document.createTextNode(' '), n); }
      if (window.__halal) c.appendChild(window.__halal.slot(r.sym));   // the halal chip of Every holding (scripts/patch_halal_everywhere.py)
      return c;
    };""", 2),
    # the near-match tables
    ("""    const nearCols = (kind) => [
      { k: 'name', label: 'Stock', val: (r) => r.name, cell: nameTd },""",
     """    const nearCols = (kind) => [
      { k: 'name', label: 'Stock', val: (r) => r.name, cell: (r) => nameTd(r, kind === 'up' ? 'rise' : 'fall'), get tip() { return window.CONDN ? CONDN.tip(kind === 'up' ? 'rise' : 'fall') : ''; } },""", 2),
    # Rise setups
    ("""      edgeCol('rise'),
      { k: 'name', label: 'Stock', val: (r) => r.name, cell: nameTd },""",
     """      edgeCol('rise'),
      { k: 'name', label: 'Stock', val: (r) => r.name, cell: (r) => nameTd(r, 'rise'), get tip() { return window.CONDN ? CONDN.tip('rise') : ''; } },""", 2),
    # Fall patterns
    ("""      edgeCol('fall'),
      { k: 'name', label: 'Stock', val: (r) => r.name, cell: nameTd },""",
     """      edgeCol('fall'),
      { k: 'name', label: 'Stock', val: (r) => r.name, cell: (r) => nameTd(r, 'fall'), get tip() { return window.CONDN ? CONDN.tip('fall') : ''; } },""", 2),
]
# Finished setups (prefixes differ between the two copies)
for pre in ("hsx", "hsm"):
    EDITS.append(("""      { k: 'name', label: 'Stock', val: (r) => r.name, cell: (r) => { const c = nameTd(r); if (r.held_now === false) c.appendChild(el('span', '%s-sub', 'no longer held')); return c; } },""" % pre,
                  """      { k: 'name', label: 'Stock', val: (r) => r.name, cell: (r) => { const c = nameTd(r, r.side); if (r.held_now === false) c.appendChild(el('span', '%s-sub', 'no longer held')); return c; }, get tip() { return window.CONDN ? CONDN.tip('') : ''; } },""" % pre, 1))
# the "Matching now" boxes under the holdings tables (live setup matching)
EDITS.append(("""          c0.append(p, el('p', 'mut', s.split(':')[1] + ' · ' + w.mk));""",
              """          c0.append(p, el('p', 'mut', s.split(':')[1] + ' · ' + w.mk));
          if (sc.who === 'holdings' && window.CONDN) { const cn = CONDN.el(s, sc.side, null, (k) => NAMES[sc.side][k] || k); if (cn) c0.lastChild.append(' ', cn); }   // scripts/patch_conds_count.py""", 1))


def main():
    s = open(PATH, encoding="utf-8").read()
    for old, new, cnt in EDITS:
        if s.count(new) == cnt:
            continue
        if s.count(old) != cnt:
            sys.exit("conditions met: expected %d of %r, found %d" % (cnt, old[:100], s.count(old)))
        s = s.replace(old, new)
    if MARK not in s:
        s = s.rstrip("\n") + "\n" + HELPERS
    open(PATH, "w", encoding="utf-8").write(s)
    print("conditions met beside each stock in both holdings setup tabs")


if __name__ == "__main__":
    main()
