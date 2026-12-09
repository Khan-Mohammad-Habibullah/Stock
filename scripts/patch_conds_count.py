#!/usr/bin/env python3
"""Conditions met, beside each stock, in both holdings setup tabs (Setups: ±20% in 2 months and Setups: ±10% in 1 month) (9 Dec 2026).

Under the name of every stock in the Rise setups, Fall patterns and Finished setups tables, a line such as
"Setup day 5/5 · Now 4/5":
  * Setup day: the most conditions the stock met of any one rise setup (rise rows) or fall rule (fall rows) on the row's setup day;
  * Now: the same on the latest close, or on today's price so far once TradingView has a daily bar newer than the rebuild's.
The near-match tables and the "Matching now" boxes have no setup day, so they show Now only.
Which setups (9 Dec 2026, second change): every setup the stock meets in full (largest first), and the one with the most conditions
met among the rest (ties: the fewest conditions, i.e. the closest to a full match), joined with "and", such as "2/2 and 3/5"; 0 when
no condition of any setup is met. Only numbers are shown; each number's tooltip names the setup and the day.

Data: Now comes from the live setup matching (TradingView) when it has a newer bar, otherwise from holdings_setups.py's
"met_up" / "met_fall" of each holding in "stocks" ({key: [met, total]}; before that rebuild, the partial matches near_up / near_fall).
Setup day comes from the row's "met_sd" (same form, on the setup day; finished rows kept earlier get it from the daily bars where the
stock still has them), otherwise from the row's own setups (rules) that matched on the setup day.
Running it again changes nothing; it also upgrades the first version of this patch (one number, Now only).
"""
import sys

PATH = "index.html"
MARK = "<!-- BEGIN conditions-met helpers (patch_conds_count.py) -->"
END = "<!-- END conditions-met helpers -->"

HELPERS = MARK + """
<style>
  /* the most conditions met, on the setup day and now, under a stock's name (scripts/patch_conds_count.py) */
  .cn-row { display: block; margin: 0.15em 0 0.1em; color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); line-height: 1.6; white-space: normal; }
  .cn-row .cn-p { display: block; }
  .cn-row .cn-g { white-space: nowrap; }
  .cn-row .cn-and { margin-left: 0.1em; }
  .cn-n { display: inline-block; margin-left: 0.15em; padding: 0 0.45em; border: 1px solid var(--color-border-line); border-radius: 999px;
          color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); line-height: 1.45; font-variant-numeric: tabular-nums; white-space: nowrap; }
  .cn-n.full { color: var(--color-fg); border-color: var(--color-fg-muted); font-weight: 600; }
</style>
<script>
(() => {
  // shared by both holdings setup tabs: the most conditions a stock meets of any one rise setup or fall rule, on the setup day and now
  const day = (s) => { try { return new Date(s + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }); } catch (e) { return s; } };
  // [key, met, total]: a full match first (the most conditions), otherwise the most met, then the fewest conditions
  const pick = (list) => list.reduce((b, x) => {
    if (!b) return x;
    const fx = x[2] > 0 && x[1] === x[2], fb = b[2] > 0 && b[1] === b[2];
    if (fx !== fb) return fx ? x : b;
    if (fx) return x[2] > b[2] ? x : b;
    return x[1] > b[1] || (x[1] === b[1] && x[2] < b[2]) ? x : b;
  }, null);
  // every full match (most conditions first), then the partial match with the most conditions met; a single 0 when none is met
  const isFull = (x) => x[2] > 0 && x[1] === x[2];
  const pickAll = (list) => {
    const full = list.filter(isFull).sort((a, b) => b[2] - a[2]);
    const rest = list.filter((x) => !isFull(x) && x[1] > 0);
    const out = full.concat(rest.length ? [pick(rest)] : []);
    return out.length ? out : [pick(list)];
  };
  const isFall = (k) => k.indexOf('f_') === 0;
  const fromMap = (m) => Object.keys(m).map((k) => [k, m[k][0], m[k][1]]);
  const pill = (b, what, when, name, others) => {
    const k = b[0], met = b[1], tot = b[2], full = isFull(b), nm = name ? name(k) : k;
    const s = document.createElement('span');
    s.className = 'cn-n' + (full ? ' full' : '');
    s.textContent = met ? met + '/' + tot : '0';
    s.title = !met ? 'No condition of any ' + what + ' is met on ' + when + '.'
      : full ? 'Every condition of the ' + what + ' ' + nm + ' is met on ' + when + ': ' + met + ' of ' + tot + '.'
      : 'Most conditions met of any ' + (others ? 'other ' : 'one ') + what + ' on ' + when + ': ' + met + ' of ' + tot + ', ' + nm + '.';
    return s;
  };
  const pills = (bs, what, when, name) => {
    const out = [], anyFull = bs.some(isFull);
    bs.forEach((b, i) => {
      const p = pill(b, what, when, name, anyFull && !isFull(b));
      if (!i) { out.push(p); return; }
      const g = document.createElement('span'), a = document.createElement('span');   // "and" stays on the line of its number
      g.className = 'cn-g'; a.className = 'cn-and'; a.textContent = 'and';
      g.append(a, ' ', p); out.push(g);
    });
    return out;
  };
  const part = (label, ps) => { const x = document.createElement('span'); x.className = 'cn-p'; x.append(label + ' '); ps.forEach((p, i) => { if (i) x.append(' '); x.append(p); }); return x; };
  window.CONDN = {
    // now: the latest close, or TradingView's newer daily bar; st: the stock's entry in "stocks" of holdings_setups(_m1).json (or null)
    best: (sym, side, st) => {
      const L = window.__liveSetups ? window.__liveSetups.now(sym) : null;
      if (L && L.n && L.conds) {        // TradingView has a daily bar newer than the rebuild's
        const list = Object.keys(L.conds).filter((k) => isFall(k) === (side === 'fall')).map((k) => [k, L.met[k] || 0, Object.keys(L.conds[k]).length]);
        if (list.length) return { b: pickAll(list), live: true, final: !!L.final, date: L.date };
      }
      if (!st) return null;
      const m = side === 'rise' ? st.met_up : st.met_fall;
      const list = m ? fromMap(m) : ((side === 'rise' ? st.near_up : st.near_fall) || []).map((x) => [x[0], x[1], x[2]]);
      return list.length ? { b: pickAll(list), live: false, final: true, date: st.last_date } : null;
    },
    // the setup day of a table row: its stored counts, otherwise its own setups (rules) that matched on that day
    sd: (row, side) => {
      if (!row || !row.setup_day) return null;
      let list = row.met_sd ? fromMap(row.met_sd) : null;
      if (!list) list = ((side === 'rise' ? row.setups : row.rules) || []).filter((x) => (x.days || []).indexOf(row.setup_day) >= 0).map((x) => { const n = (x.conds || []).length; return [x.setup || x.rule, n, n]; });
      return list.length ? pickAll(list) : null;
    },
    // the line under the name; name(k): the setup's or rule's name (tooltips); row: the table row (for its setup day) or null
    el: (sym, side, st, name, row) => {
      const what = side === 'rise' ? 'rise setup' : 'fall rule';
      const S = window.CONDN.sd(row, side), R = window.CONDN.best(sym, side, st);
      if (!S && !R) return null;
      const x = document.createElement('span'); x.className = 'cn-row';
      if (S) x.appendChild(part('Setup day', pills(S, what, 'the setup day (' + day(row.setup_day) + ')', name)));
      if (R) {
        const when = R.live ? (R.final ? 'the close of ' + day(R.date) + ' (TradingView)' : 'today’s price so far (' + day(R.date) + ', TradingView; the close decides)') : 'the latest close (' + day(R.date) + ')';
        x.appendChild(part('Now', pills(R.b, what, when, name)));
      }
      return x;
    },
    // the Stock heading's tooltip; side: 'rise', 'fall' or '' (both); near: a table without a setup day
    tip: (side, near) => { const w = side === 'rise' ? 'rise setup' : side === 'fall' ? 'fall rule' : 'rise setup (rise rows) or fall rule (fall rows)';
      return 'The numbers under a stock' + (near ? ', now' : ', on the setup day and now') + ' (the latest close, or today’s price so far once TradingView has a newer daily bar): every ' + w + ' it meets in full, such as 2/2, and the one with the most conditions met among the rest, such as 3/5 (3 of that setup’s 5 conditions), joined with “and”. 0: no condition met. Hover a number for the setup and the day.'; },
  };
})();
</script>
""" + END

NAME_V2 = """      if (side && window.CONDN) { const n = CONDN.el(r.sym, side, (HX.d && (HX.d.stocks || []).find((x) => x.sym === r.sym)) || null, side === 'rise' ? sname : fname, r); if (n) c.appendChild(n); }"""
NAME_V1 = """      if (side && window.CONDN) { const n = CONDN.el(r.sym, side, (HX.d && (HX.d.stocks || []).find((x) => x.sym === r.sym)) || null, side === 'rise' ? sname : fname); if (n) c.append(document.createTextNode(' '), n); }"""

# ([old variants], new, expected count): the two holdings blocks (2-month and 1-month copies) share this code
EDITS = [
    (["""    const nameTd = (r) => {
      const c = el('td', 'nm');"""],
     """    const nameTd = (r, side) => {
      const c = el('td', 'nm');""", 2),
    (["""      c.append(document.createTextNode(' '), el('span', 'tk', r.sym.split(':')[1]));
      if (window.__halal) c.appendChild(window.__halal.slot(r.sym));   // the halal chip of Every holding (scripts/patch_halal_everywhere.py)
      return c;
    };""",
      """      c.append(document.createTextNode(' '), el('span', 'tk', r.sym.split(':')[1]));
      // the most conditions met of any one rise setup or fall rule on the latest close (scripts/patch_conds_count.py)
""" + NAME_V1 + """
      if (window.__halal) c.appendChild(window.__halal.slot(r.sym));   // the halal chip of Every holding (scripts/patch_halal_everywhere.py)
      return c;
    };"""],
     """      c.append(document.createTextNode(' '), el('span', 'tk', r.sym.split(':')[1]));
      // the most conditions met of any one rise setup or fall rule, on the setup day (table rows) and now (scripts/patch_conds_count.py)
""" + NAME_V2 + """
      if (window.__halal) c.appendChild(window.__halal.slot(r.sym));   // the halal chip of Every holding (scripts/patch_halal_everywhere.py)
      return c;
    };""", 2),
    # the near-match tables (no setup day)
    (["""    const nearCols = (kind) => [
      { k: 'name', label: 'Stock', val: (r) => r.name, cell: nameTd },""",
      """    const nearCols = (kind) => [
      { k: 'name', label: 'Stock', val: (r) => r.name, cell: (r) => nameTd(r, kind === 'up' ? 'rise' : 'fall'), get tip() { return window.CONDN ? CONDN.tip(kind === 'up' ? 'rise' : 'fall') : ''; } },"""],
     """    const nearCols = (kind) => [
      { k: 'name', label: 'Stock', val: (r) => r.name, cell: (r) => nameTd(r, kind === 'up' ? 'rise' : 'fall'), get tip() { return window.CONDN ? CONDN.tip(kind === 'up' ? 'rise' : 'fall', true) : ''; } },""", 2),
    # Rise setups
    (["""      edgeCol('rise'),
      { k: 'name', label: 'Stock', val: (r) => r.name, cell: nameTd },"""],
     """      edgeCol('rise'),
      { k: 'name', label: 'Stock', val: (r) => r.name, cell: (r) => nameTd(r, 'rise'), get tip() { return window.CONDN ? CONDN.tip('rise') : ''; } },""", 2),
    # Fall patterns
    (["""      edgeCol('fall'),
      { k: 'name', label: 'Stock', val: (r) => r.name, cell: nameTd },"""],
     """      edgeCol('fall'),
      { k: 'name', label: 'Stock', val: (r) => r.name, cell: (r) => nameTd(r, 'fall'), get tip() { return window.CONDN ? CONDN.tip('fall') : ''; } },""", 2),
]
# Finished setups (prefixes differ between the two copies)
for pre in ("hsx", "hsm"):
    EDITS.append((["""      { k: 'name', label: 'Stock', val: (r) => r.name, cell: (r) => { const c = nameTd(r); if (r.held_now === false) c.appendChild(el('span', '%s-sub', 'no longer held')); return c; } },""" % pre],
                  """      { k: 'name', label: 'Stock', val: (r) => r.name, cell: (r) => { const c = nameTd(r, r.side); if (r.held_now === false) c.appendChild(el('span', '%s-sub', 'no longer held')); return c; }, get tip() { return window.CONDN ? CONDN.tip('') : ''; } },""" % pre, 1))
# the "Matching now" boxes under the holdings tables (live setup matching; no setup day)
BOX0 = """          c0.append(p, el('p', 'mut', s.split(':')[1] + ' · ' + w.mk));"""
EDITS.append(([BOX0, BOX0 + """
          if (sc.who === 'holdings' && window.CONDN) { const cn = CONDN.el(s, sc.side, null, (k) => NAMES[sc.side][k] || k); if (cn) c0.lastChild.append(' ', cn); }   // scripts/patch_conds_count.py"""],
              BOX0 + """
          if (sc.who === 'holdings' && window.CONDN) { const cn = CONDN.el(s, sc.side, null, (k) => NAMES[sc.side][k] || k, null); if (cn) c0.appendChild(cn); }   // scripts/patch_conds_count.py""", 1))


def main():
    s = open(PATH, encoding="utf-8").read()
    for olds, new, cnt in EDITS:
        if s.count(new) == cnt:
            continue
        # the newest earlier form first (an earlier form can be a prefix of a later one)
        old = next((o for o in reversed(olds) if s.count(o) == cnt), None)
        if old is None:
            sys.exit("conditions met: expected %d of %r" % (cnt, olds[0][:100]))
        s = s.replace(old, new)
    if MARK in s:      # replace the helpers in place (keeps their position)
        i = s.index(MARK)
        j = s.index(END, i) + len(END)
        s = s[:i] + HELPERS + s[j:]
    else:
        s = s.rstrip("\n") + "\n" + HELPERS + "\n"
    open(PATH, "w", encoding="utf-8").write(s)
    print("conditions met (setup day and now) beside each stock in both holdings setup tabs")


if __name__ == "__main__":
    main()
