#!/usr/bin/env python3
"""The "Estimated success rate" column (9 Dec 2026), in both holdings tabs (rise and fall tables, finished tables) and in Tables C and D:

  * a row whose estimate came from the signal-strength model (kind "edge": its calibrated chance on the setup day, capped at the actual rate
    of the best tenth of the walk-forward check and rounded to the nearest 5%) shows no "setup average" / "rule average" chip; that chip now
    appears only for kind "setup_average" (the earlier estimate's fallback); a value rounded to 0 shows as "under 5%";
  * the column heading's tooltip says how the estimate is made and summarises the study's comparison with the earlier estimate on the same
    check-year setup days (Brier score, top and bottom fifth), from data/edge_model.json via holdings_setups.json ("edge") and setups.json
    ("estimate");
  * Tables C and D: "How it is worked out" describes the new estimate when it is in use.
Estimates already shown in the finished tables and logged for earlier rows are data and are not touched.
Running it again changes nothing.
"""
import sys

PATH = "index.html"
MARK = "<!-- BEGIN estimate column helpers (patch_estimate_edge.py) -->"

HELPERS = MARK + """
<script>
(() => {
  // shared by both holdings tabs and Tables C and D: the text of the estimate and the tooltip that says how it is made
  const p1 = (v) => (v * 100).toFixed(1) + '%';
  const day = (s) => { try { return new Date(s + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }); } catch (e) { return s; } };
  const cmp = (C) => (C && C.old ? 'Compared with the earlier estimate (' + (C.old.kind === 'model' ? 'a model on the setups and five readings' : 'each setup’s plain historical rate') + ', which never went above ' + p1(C.old.cap) + ') on the same ' + C.n.toLocaleString('en-GB') + ' check-year setup days: Brier score ' + C.new.brier.toFixed(4) + ' against ' + C.old.brier.toFixed(4) + ' (lower is better); the fifth of setup days with the highest estimate reached the goal ' + p1(C.new.top5) + ' of the time against ' + p1(C.old.top5) + ', the lowest fifth ' + p1(C.new.bottom5) + ' against ' + p1(C.old.bottom5) + '.' : '');
  window.ESTX = {
    txt: (e) => (e.est > 0 ? Math.round(e.est * 100) + '%' : 'under 5%'),
    tip: (E, g) => {
      if (!E) return null;
      if (!E.use) return 'The earlier estimate, kept for this table: the signal-strength model’s calibrated chance of ' + g + ' did not beat it on the check years. ' + cmp(E.compare);
      return 'The signal-strength model’s calibrated chance of ' + g + ' on the setup day (the model behind the Signal strength column, fixed on the setup day), capped at the actual rate of its best ' + (E.ceiling_from === 'tenth' ? 'tenth' : 'fifth') + ' on the walk-forward check (' + p1(E.ceiling) + '; ' + E.n.toLocaleString('en-GB') + ' setup days from ' + day(E.check_from) + ', each quarter fitted only on earlier data) and rounded to the nearest 5%; under 2.5% shows as “under 5%”. Range: the average gap between estimated and actual rates across the ten groups (' + (E.gap * 100).toFixed(1) + ' points; the calibration is fitted on those same check cases, so the gap is small). Estimated → actual, by tenth: ' + E.tenths.map((t) => Math.round(t.est * 100) + '→' + Math.round(t.actual * 100) + '%').join(', ') + '. ' + cmp(E.compare) + ' It is used because it did better on all three. Finished rows and the estimates already logged for earlier rows keep their earlier values.';
    },
    how: (E, g) => 'the estimated success rate is the signal-strength model’s calibrated chance of ' + g + ' on the setup day (the same estimate as the holdings tables), capped at the actual rate of its best ' + (E.ceiling_from === 'tenth' ? 'tenth' : 'fifth') + ' on the walk-forward check (' + p1(E.ceiling) + ', setup days from ' + day(E.check_from) + ', each quarter fitted only on earlier data) and rounded to the nearest 5%, with a range of the average gap between estimated and actual across the tenths (' + (E.gap * 100).toFixed(1) + ' points). ' + cmp(E.compare) + ' It replaced the earlier estimate because it did better on all three.',
  };
})();
</script>
<!-- END estimate column helpers -->
"""

OLD_RISE_TIP = "'The same estimate as Table C on the Strategy tab, with the inputs known on the setup day. The range is the typical gap between estimated and actual rates on the check years.'"
OLD_TC_TIP = "'Estimated from past cases only (see the note under the table). The range is the typical gap between estimated and actual rates on the check years. Capped at the highest actual rate seen in any group.'"

# (old, new, expected count): the two holdings blocks (2-month and 1-month copies) share most of their code
EDITS = [
    # holdings: the tooltip of the column heading, from the model file's "estimate" block
    ("""    const edgeM = (side) => (HX.d && HX.d.edge ? HX.d.edge['setup_' + side] : null);
""",
     """    const edgeM = (side) => (HX.d && HX.d.edge ? HX.d.edge['setup_' + side] : null);
    const estTip = (side, old) => { const m = edgeM(side); return (window.ESTX && ESTX.tip(m && m.estimate, goal(side) + ' within ' + ((HX.d && HX.d.window) || '') + ' trading days')) || old; };
""", 2),
    # holdings rise table
    ("""        const x = tdL([pct(r.est.est), 'range ' + Math.round(r.est.lo * 100) + '–' + Math.round(r.est.hi * 100) + '%', (r.est.n == null ? '' : r.est.n.toLocaleString('en-GB') + ' past cases of ' + sname(r.est.setup))], 'sm');
        if (r.est.kind !== 'model') {""",
     """        const x = tdL([ESTX.txt(r.est), 'range ' + Math.round(r.est.lo * 100) + '–' + Math.round(r.est.hi * 100) + '%', (r.est.n == null ? '' : r.est.n.toLocaleString('en-GB') + ' past cases of ' + sname(r.est.setup))], 'sm');
        if (r.est.kind === 'setup_average') {""", 2),
    ("""        return x; }, tip: """ + OLD_RISE_TIP + """ },""",
     """        return x; }, get tip() { return estTip('rise', """ + OLD_RISE_TIP + """); } },""", 1),
    ("""        return x; }, tip: """ + OLD_RISE_TIP.replace("Table C", "Table D") + """ },""",
     """        return x; }, get tip() { return estTip('rise', """ + OLD_RISE_TIP.replace("Table C", "Table D") + """); } },""", 1),
    # holdings fall table (and the fall rows of the finished table)
    ("""    const estCell = (e) => (!e ? tdL(['—'], 'sm') : (() => { const x = tdL([pct(e.est), 'range ' + Math.round(e.lo * 100) + '–' + Math.round(e.hi * 100) + '%'], 'sm'); if (e.kind !== 'model') x.firstChild.append(' ', chip('rule average', 'n')); return x; })());""",
     """    const estCell = (e) => (!e ? tdL(['—'], 'sm') : (() => { const x = tdL([ESTX.txt(e), 'range ' + Math.round(e.lo * 100) + '–' + Math.round(e.hi * 100) + '%'], 'sm'); if (e.kind === 'setup_average') x.firstChild.append(' ', chip('rule average', 'n')); return x; })());""", 2),
    ("""const x = tdL([pct(e.est), 'range ' + Math.round(e.lo * 100) + '–' + Math.round(e.hi * 100) + '%', t && t.n ? t.n.toLocaleString('en-GB') + ' past cases of ' + fname(k) : ''], 'sm'); if (e.kind !== 'model') x.firstChild.append""",
     """const x = tdL([ESTX.txt(e), 'range ' + Math.round(e.lo * 100) + '–' + Math.round(e.hi * 100) + '%', t && t.n ? t.n.toLocaleString('en-GB') + ' past cases of ' + fname(k) : ''], 'sm'); if (e.kind === 'setup_average') x.firstChild.append""", 2),
    ("""cell: (r) => estCell2(r.est, r.best), tip: FMODEL_TIP },""",
     """cell: (r) => estCell2(r.est, r.best), get tip() { return estTip('fall', FMODEL_TIP); } },""", 2),
    # finished table: the rise rows' "Estimated rate (as shown)"
    ("""cell: (r) => (r.side === 'rise' ? (r.est ? tdL([pct(r.est.est), 'range '""",
     """cell: (r) => (r.side === 'rise' ? (r.est ? tdL([ESTX.txt(r.est), 'range '""", 2),
    # Tables C and D: the cell
    ("""        const x = lines([fmtPct(c.est.est, 0), 'range ' + (c.est.lo * 100).toFixed(0) + '–' + (c.est.hi * 100).toFixed(0) + '% · ' + (c.est.n == null ? '' : c.est.n.toLocaleString('en-GB') + ' past cases of ' + setupName(c.est.setup))], 'sm');
        if (c.est.kind !== 'model') {""",
     """        const x = lines([ESTX.txt(c.est), 'range ' + (c.est.lo * 100).toFixed(0) + '–' + (c.est.hi * 100).toFixed(0) + '% · ' + (c.est.n == null ? '' : c.est.n.toLocaleString('en-GB') + ' past cases of ' + setupName(c.est.setup))], 'sm');
        if (c.est.kind === 'setup_average') {""", 2),
    ("""        x.title = 'Estimated success rate: the model’s estimate of how often a case like this reached +20% within 42 trading days in the past, with a range of the typical gap between estimate and actual on the check years. The stock-list warning above applies to it too.';""",
     """        x.title = c.est.kind === 'edge' ? 'Estimated success rate: the signal-strength model’s calibrated chance of +20% within 42 trading days on the setup day, capped at its best tenth on the check years and rounded to 5% (details in the column heading). The stock-list warning above applies to it too.' : 'Estimated success rate: the model’s estimate of how often a case like this reached +20% within 42 trading days in the past, with a range of the typical gap between estimate and actual on the check years. The stock-list warning above applies to it too.';""", 1),
    ("""        x.title = 'Estimated success rate: the model’s estimate of how often a case like this reached +10% within 21 trading days in the past, with a range of the typical gap between estimate and actual on the check years. The stock-list warning above applies to it too.';""",
     """        x.title = c.est.kind === 'edge' ? 'Estimated success rate: the signal-strength model’s calibrated chance of +10% within 21 trading days on the setup day, capped at its best tenth on the check years and rounded to 5% (details in the column heading). The stock-list warning above applies to it too.' : 'Estimated success rate: the model’s estimate of how often a case like this reached +10% within 21 trading days in the past, with a range of the typical gap between estimate and actual on the check years. The stock-list warning above applies to it too.';""", 1),
    # Tables C and D: the column heading (the first is Table C, +20% in 42 days; the second Table D, +10% in 21 days)
    ("""        return x; }, tip: """ + OLD_TC_TIP + """ },
      { k: 'tgt', label: 'Target price', cls: 'num sm', val: (c) => c.target, cell: (c) => (c.target == null ? td('—', 'num sm') : lines([pxTxt(c.target, c.cur), 'needs ' + sgn((c.target / px(c) - 1) * 100) + ' from now'], 'num sm')), tip: 'The close on the setup day plus 20%.""",
     """        return x; }, get tip() { return (window.ESTX && ESTX.tip(SU.cur && SU.cur.estimate, '+20% within 42 trading days')) || """ + OLD_TC_TIP + """; } },
      { k: 'tgt', label: 'Target price', cls: 'num sm', val: (c) => c.target, cell: (c) => (c.target == null ? td('—', 'num sm') : lines([pxTxt(c.target, c.cur), 'needs ' + sgn((c.target / px(c) - 1) * 100) + ' from now'], 'num sm')), tip: 'The close on the setup day plus 20%.""", 1),
    ("""        return x; }, tip: """ + OLD_TC_TIP + """ },
      { k: 'tgt', label: 'Target price', cls: 'num sm', val: (c) => c.target, cell: (c) => (c.target == null ? td('—', 'num sm') : lines([pxTxt(c.target, c.cur), 'needs ' + sgn((c.target / px(c) - 1) * 100) + ' from now'], 'num sm')), tip: 'The close on the setup day plus 10%.""",
     """        return x; }, get tip() { return (window.ESTX && ESTX.tip(SU.cur && SU.cur.estimate, '+10% within 21 trading days')) || """ + OLD_TC_TIP + """; } },
      { k: 'tgt', label: 'Target price', cls: 'num sm', val: (c) => c.target, cell: (c) => (c.target == null ? td('—', 'num sm') : lines([pxTxt(c.target, c.cur), 'needs ' + sgn((c.target / px(c) - 1) * 100) + ' from now'], 'num sm')), tip: 'The close on the setup day plus 10%.""", 1),
    # Tables C and D: "How it is worked out" (the part about the estimate, up to the typical date)
    ("""        $('su-rm-note').textContent = """,
     """        if (cu.estimate && window.ESTX) { const th = $('su-c').querySelector('th[data-k="est"]'); if (th) th.title = ESTX.tip(cu.estimate, '+20% within 42 trading days') || th.title; }   // the heading is built before the data arrives
        if (cu.estimate && cu.estimate.use && window.ESTX) { const hw = $('su-c-how'); hw.textContent = 'How it is worked out: ' + ESTX.how(cu.estimate, '+20% within 42 trading days') + ' ' + hw.textContent.replace(/^[^]*? points\\)\\. (?=The typical date)/, ''); }
        $('su-rm-note').textContent = """, 1),
    ("""        $('sd-rm-note').textContent = """,
     """        if (cu.estimate && window.ESTX) { const th = $('sd-c').querySelector('th[data-k="est"]'); if (th) th.title = ESTX.tip(cu.estimate, '+10% within 21 trading days') || th.title; }   // the heading is built before the data arrives
        if (cu.estimate && cu.estimate.use && window.ESTX) { const hw = $('sd-c-how'); hw.textContent = 'How it is worked out: ' + ESTX.how(cu.estimate, '+10% within 21 trading days') + ' ' + hw.textContent.replace(/^[^]*? points\\)\\. (?=The typical date)/, ''); }
        $('sd-rm-note').textContent = """, 1),
]


def main():
    s = open(PATH, encoding="utf-8").read()
    for old, new, cnt in EDITS:
        if s.count(new) == cnt:
            continue
        if s.count(old) != cnt:
            sys.exit("estimate edge: expected %d of %r, found %d" % (cnt, old[:100], s.count(old)))
        s = s.replace(old, new)
    if MARK not in s:
        s = s.rstrip("\n") + "\n" + HELPERS
    open(PATH, "w", encoding="utf-8").write(s)
    print("estimate column: the signal-strength model's calibrated chance where the study found it better")


if __name__ == "__main__":
    main()
