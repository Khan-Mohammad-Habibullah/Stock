#!/usr/bin/env python3
"""Direction check of the Strong / Very strong tags (9 Dec 2026), in the rise tables of both holdings tabs and in Tables C and D:

  * the Signal strength cell of a rise row gets a line "Chance of the opposite move: X%" (the calibrated chance of a 20% fall within 42
    trading days, 10% within 21 for the one-month tab, from the second model of edge_model.study_setups); a row whose chance is in a tier
    but whose direction share is under the cut-off shows Normal with "Big move likely, direction unclear" (holdings_setups.py sets
    edge.unclear on the setup day and edge_live.why = "direction");
  * the note under each rise table (and the fall note, where the check is reported but not used) gives the walk-forward comparison with
    and without the check (reached and opposite-move rates of Very strong and of Strong or better), from data/edge_model(_m1).json via
    holdings_setups.json ("edge") and setups_forecast.json ("edge"); the Signal strength heading's tooltip in the holdings tabs says the same.
Running it again changes nothing.
"""
import sys

PATH = "index.html"
MARK = "<!-- BEGIN direction check helpers (patch_direction_check.py) -->"

HELPERS = MARK + """
<script>
(() => {
  // shared by both holdings tabs and Tables C and D: the direction check's description and its walk-forward comparison
  const f = (v) => (v == null ? '—' : (v * 100).toFixed(1) + '%');
  const n = (v) => (v || 0).toLocaleString('en-GB');
  const day = (s) => { try { return new Date(s + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }); } catch (e) { return s; } };
  window.DIRX = {
    // m: the model block of the table's side (edge.setup_rise / setup_fall); g: '+20%'; days: 42
    note: (m, side, g, days) => {
      const D = m && m.direction; if (!D || !D.check || !D.check.tiers) return '';
      const mv = g.replace(/^[+−-]/, ''), goalTxt = (side === 'rise' ? 'rose ' : 'fell ') + mv, oppTxt = (side === 'rise' ? 'fell ' : 'rose ') + mv;
      const oppMove = 'a ' + mv + (side === 'rise' ? ' fall' : ' rise') + ' within ' + days + ' trading days';
      const T = D.check.tiers, a = T.very_strong || {}, b = T.strong || {};
      const cmp = (t, lab) => lab + ' ' + goalTxt + ' in ' + f(t.with_.hit) + ' of ' + n(t.with_.n) + ' setup days, against ' + f(t.without.hit) + ' of ' + n(t.without.n) + ' without the check, and ' + oppTxt + ' instead in ' + f(t.with_.other) + ', against ' + f(t.without.other);
      const res = 'On the walk-forward check (setup days from ' + day(D.check.check_from) + ', each quarter fitted only on earlier data): ' + cmp(a, 'Very strong') + '; ' + cmp(b, 'Strong or better') + '.';
      if (side === 'rise' || D.use) {
        return ' Direction check: a Strong or Very strong tag also needs the chance of ' + g + ' to be clearly larger than the chance of the opposite move (' + oppMove + ') on the setup day, from a second model on the same setup days and factors: its share of the two chances must be at least ' + Math.round(D.cut * 100) + '% (the 60th percentile among Strong-or-better setup days of the data it was fitted on, refitted every month; about ' + (D.cut / (1 - D.cut)).toFixed(1) + ' times the opposite chance), because the chance of a big move up and of a big move down tend to rise together. A row in a tier that fails it shows Normal with “Big move likely, direction unclear”. ' + res + (D.use ? ' In use, because Very strong reached the goal more often and moved the other way less often (at least 30 cases).' : ' Not in use for this table, because it did not do that (the tags are as before).');
      }
      return ' Direction check (reported, not in use): the same check for this table (the chance of ' + g + ' clearly larger than the chance of ' + oppMove + '). ' + res + ' It is used only if it raises the hit rate of Very strong, so the tags here are unchanged.';
    },
    tip: (m, side, g, days) => {
      const D = m && m.direction; if (!D) return '';
      if (side !== 'rise' && !D.use) return '';
      return ' Direction check' + (D.use ? '' : ' (not in use for this table)') + ': a tag also needs the chance of ' + g + ' to be at least ' + Math.round(D.cut * 100) + '% of that chance and the chance of the opposite move together; otherwise the row shows Normal, “Big move likely, direction unclear” (see the note under the table). The line “Chance of the opposite move” is the chance of a ' + g.replace(/^[+−-]/, '') + (side === 'rise' ? ' fall' : ' rise') + ' within ' + days + ' trading days from a second model on the same setup days.';
    },
  };
})();
</script>
<!-- END direction check helpers -->
"""

# (old, new, expected count): the two holdings blocks (2-month and 1-month copies) share this code
EDITS = [
    # holdings: the Signal strength cell
    ("""        const x = tdL(L ? [L.p != null ? 'Chance now: ' + pct(L.p) : (LIVE_WHY[L.why] || '—'), 'Setup day: ' + tagName(e.tag) + ', chance ' + pct(e.p), L.why === 'below' ? 'Tag dropped: the chance now is below its level' : '', lk]
                           : ['Chance of ' + goal(side) + ': ' + pct(e.p) + ' (setup day)', r.edge_now && r.edge_now.p != null ? 'now: ' + pct(r.edge_now.p) : '', lk], 'sm');""",
     """        // the direction check: a row in a tier whose goal chance is not clearly above the chance of the opposite move shows Normal
        const dirU = e.unclear || (L && L.why === 'direction') ? 'Big move likely, direction unclear' : '';
        const opp = side === 'rise' && e.opp != null ? 'Chance of the opposite move: ' + pct(e.opp) : '';
        const x = tdL(L ? [L.p != null ? 'Chance now: ' + pct(L.p) : (LIVE_WHY[L.why] || '—'), 'Setup day: ' + tagName(e.tag) + ', chance ' + pct(e.p), L.why === 'below' ? 'Tag dropped: the chance now is below its level' : '', dirU, opp, lk]
                           : ['Chance of ' + goal(side) + ': ' + pct(e.p) + ' (setup day)', r.edge_now && r.edge_now.p != null ? 'now: ' + pct(r.edge_now.p) : '', dirU, opp, lk], 'sm');""", 2),
    # holdings: the heading's tooltip
    ("""    const edgeCol = (side) => ({ k: 'edge', label: 'Signal strength (chance of ' + goal(side) + ')', cls: 'sm', dir: -1, val: edgeVal, tip: edgeTip(side),""",
     """    const edgeCol = (side) => ({ k: 'edge', label: 'Signal strength (chance of ' + goal(side) + ')', cls: 'sm', dir: -1, val: edgeVal, get tip() { return edgeTip(side) + (window.DIRX ? DIRX.tip(edgeM(side), side, goal(side), (HX.d && HX.d.window) || '') : ''); },""", 2),
    # holdings: the note under the table
    ("""      if (L) t += L.judged ? 'Live record of setup-day tags""",
     """      if (window.DIRX) t += DIRX.note(m, side, goal(side), (HX.d && HX.d.window) || '');
      if (L) t += L.judged ? 'Live record of setup-day tags""", 2),
    # Tables C and D: the cell
    ("""L && L.why === 'below' ? 'Tag dropped: the chance now is below its level' : ''].filter((t) => t), 'sm');""",
     """L && L.why === 'below' ? 'Tag dropped: the chance now is below its level' : '', (e.unclear || (L && L.why === 'direction')) ? 'Big move likely, direction unclear' : '', e.opp != null ? 'Chance of the opposite move: ' + fmtPct(e.opp, 0) : ''].filter((t) => t), 'sm');""", 2),
    # Tables C and D: the note
    ("""      t += ' Higher chances come mostly from more volatile stocks, which also fall 20% more often. Candidates one condition short have no setup day, so no signal strength.';""",
     """      if (window.DIRX) t += DIRX.note(m, 'rise', '+20%', 42);
      t += ' Higher chances come mostly from more volatile stocks, which also fall 20% more often. Candidates one condition short have no setup day, so no signal strength.';""", 1),
    ("""      t += ' Higher chances come mostly from more volatile stocks, which also fall 10% more often. Candidates one condition short have no setup day, so no signal strength.';""",
     """      if (window.DIRX) t += DIRX.note(m, 'rise', '+10%', 21);
      t += ' Higher chances come mostly from more volatile stocks, which also fall 10% more often. Candidates one condition short have no setup day, so no signal strength.';""", 1),
]


def main():
    s = open(PATH, encoding="utf-8").read()
    for old, new, cnt in EDITS:
        if s.count(new) == cnt:
            continue
        if s.count(old) != cnt:
            sys.exit("direction check: expected %d of %r, found %d" % (cnt, old[:100], s.count(old)))
        s = s.replace(old, new)
    if MARK not in s:
        s = s.rstrip("\n") + "\n" + HELPERS
    open(PATH, "w", encoding="utf-8").write(s)
    print("direction check of the tags: cells, notes and tooltips")


if __name__ == "__main__":
    main()
