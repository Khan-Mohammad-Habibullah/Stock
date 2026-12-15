#!/usr/bin/env python3
""""No edge" setups on the Strategy tab (15 Dec 2026).

The monthly study (scripts/setups_study.py, no_edge) marks a setup or variant "no edge" when its success rate is below the base rate at the
same volatility both before and from Jul 2024, for that goal; a marked setup stays marked until it beats that base rate in both periods.
  * Table A: the setup keeps its row, with a grey "no edge" label giving its success rate against the same-volatility base rate
    (its tooltip: both periods and the monthly recheck);
  * Table C (and Table D, which is built from Table C's code by scripts/patch_setups_m1.py, so this patch runs before that one): a stock
    whose every listed setup is "no edge" moves from the table into a collapsed group under it, "Setups with no edge over stocks of the
    same volatility (N)", with the same columns, sorting and row details, opened with one click.
Edits only the script of "Setups before 20% rises" (Table C's segment) and the markup under Table C. Running it again changes nothing.
"""
import sys

PAGE = "index.html"
SEG_START = "  // ---------- Strategy tab: setups before 20% rises"
SEG_ENDS = ("  // BEGIN Table D (scripts/patch_setups_m1.py)\n", "  // ---------- Strategy tab: look up any stock")
MARK = "    // \"no edge\" (scripts/patch_no_edge.py)"

HELPERS = MARK + r""": setups whose success rate was below the same-volatility base rate before and from Jul 2024 (setups_study.no_edge)
    const noEdge = (k) => !!(SU.study && SU.study.setups[k] && SU.study.setups[k].no_edge);
    const neTxt = (k) => {
      const e = SU.study && SU.study.setups[k] && SU.study.setups[k].edge_check; if (!e) return '';
      const f = (v) => (v.rate == null || v.base == null ? 'too few cases' : fmtPct(v.rate) + ' against ' + fmtPct(v.base) + ' (' + v.n + ' cases)');
      return 'No edge over stocks of the same volatility (all markets): success rate ' + f(e.all) + ' at the same volatility; before Jul 2024 ' + f(e.before) + ', from Jul 2024 ' + f(e.since) + '. Rechecked every month: the mark goes as soon as the setup beats that base rate in both periods.';
    };
    const noEdgeChip = (k, c) => {
      if (!noEdge(k)) return; const e = SU.study.setups[k].edge_check;
      const sp = document.createElement('span'); sp.className = 'chip n su-ne'; sp.textContent = 'no edge · ' + fmtPct(e.all.rate) + ' vs ' + fmtPct(e.all.base) + ' same-volatility base'; sp.title = neTxt(k);
      c.append(document.createTextNode(' '), sp);
    };
    const noEdgeRow = (g) => { const ms = g.ms.filter((m) => m.complete); const xs = ms.length ? ms : g.ms; return xs.length > 0 && xs.every((m) => noEdge(m.setup)); };
"""
HELPERS_AT = "    const sinceCell = (st) =>"

MARKUP_AT = '    <div class="tbl-wrap"><table class="hold scr" id="su-c"><thead></thead><tbody></tbody></table></div>\n'
MARKUP = '''    <details class="su-ne-box" id="su-c-ne-box" hidden>
      <summary id="su-c-ne-sum">Setups with no edge over stocks of the same volatility</summary>
      <p class="hs-note" id="su-c-ne-note"></p>
      <div class="tbl-wrap"><table class="hold scr" id="su-c-ne"><thead></thead><tbody></tbody></table></div>
    </details>
'''
CSS_AT = "  #su-c td.su-mo { white-space: nowrap; min-width: 6.5rem; }\n"
CSS = '''  /* the collapsed group of "no edge" rows under Tables C and D (scripts/patch_no_edge.py) */
  :is(#su-c-ne, #sd-c-ne) > tbody > tr > td { vertical-align: top; }
  :is(#su-c-ne, #sd-c-ne) td.su-mo { white-space: nowrap; min-width: 6.5rem; }
  .su-ne-box { margin: 10px 0 4px; }
  .su-ne-box > summary { cursor: pointer; font-weight: 600; padding: 6px 0; }
  .su-ne-box > .hs-note { margin: 4px 0 8px; }
'''

# Table C's code: the main table without the "no edge" rows, the group table with them (same columns and row details)
C_ROWS = ("]), candRows, (c) => {\n      const w = document.createElement('div');\n      w.append(para(c.name + ' · ' + c.market",
          "]), () => candRows().filter((g) => !noEdgeRow(g)), SU.detC = (c) => {\n      const w = document.createElement('div');\n      w.append(para(c.name + ' · ' + c.market")
C_END_OLD = "    }, (c) => c._k, () => (SU.cur ? 'No candidates match.' : 'Loading…'));\n\n    // ---- removed names\n"
C_END_NEW = """    }, (c) => c._k, () => (SU.cur ? (SU.neN ? 'No candidates with an edge match; see the group below.' : 'No candidates match.') : 'Loading…'), { after: () => { if (SU.drawNE) SU.drawNE(); } });
    // ---- the stocks whose every listed setup has no edge (setups_study.no_edge): a collapsed group under the table (scripts/patch_no_edge.py)
    SU.CN = SU.CN || { k: SU.C.k, dir: SU.C.dir, open: null };
    const drawNE0 = table('su-c-ne', SU.CN, SU.colsC, () => candRows().filter(noEdgeRow), SU.detC, (c) => c._k, () => '');
    SU.drawNE = () => {
      const box = $('su-c-ne-box'); if (!box) return 0;
      const n = SU.cur && SU.study ? drawNE0() : 0;
      SU.neN = n; box.hidden = !n;
      const ks = SU.study ? SU.study.order.filter(noEdge) : [];
      $('su-c-ne-sum').textContent = 'Setups with no edge over stocks of the same volatility (' + n + ')';
      $('su-c-ne-note').textContent = 'Stocks whose every listed setup reached the goal less often than a random day of a stock with the same volatility, both before and from Jul 2024 (the latest monthly study, all markets): '
        + ks.map((k) => { const e = SU.study.setups[k].edge_check; return (varOf(k) ? plainName(k) : setupName(k)) + ' ' + fmtPct(e.all.rate) + ' against ' + fmtPct(e.all.base); }).join('; ')
        + '. They are kept here, with the same columns, rather than in the table above. The group is rechecked every month: a setup leaves it as soon as it beats its same-volatility base rate in both periods.';
      return n;
    };

    // ---- removed names
"""
SHOWN = ("      $('su-c-shown').textContent = SU.cur ? nc + ' candidates shown' : '';\n",
         "      $('su-c-shown').textContent = SU.cur ? nc + ' candidates shown' + (SU.neN ? ' · ' + SU.neN + ' with no edge in the group below the table' : '') : '';\n")
# Table A: the label in the setup cell
A_CELL = ("c.append(b); varChip(r.k, c); if (isNewSetup(r.k))", "c.append(b); varChip(r.k, c); noEdgeChip(r.k, c); if (isNewSetup(r.k))")
# the shared table builder: a callback after each draw (Table C redraws its group with it)
T_OLD = "        body.replaceChildren(...out);\n        return rows.length;\n      }\n      return draw;\n    }\n    const checklist"
T_NEW = "        body.replaceChildren(...out);\n        if (opts && opts.after) opts.after(rows.length);\n        return rows.length;\n      }\n      return draw;\n    }\n    const checklist"


def once(seg, old, new, what):
    if new in seg:
        return seg
    if seg.count(old) != 1:
        sys.exit("patch_no_edge: %s: expected one %r, found %d" % (what, old[:60], seg.count(old)))
    return seg.replace(old, new)


def main():
    s = open(PAGE, encoding="utf-8").read()
    if s.count(SEG_START) != 1:
        sys.exit("patch_no_edge: the script of Setups before 20% rises is not where expected")
    i = s.index(SEG_START)
    j = min(s.index(e, i) for e in SEG_ENDS if e in s[i:])
    seg = s[i:j]
    if MARK not in seg:
        if seg.count(HELPERS_AT) != 1:
            sys.exit("patch_no_edge: cannot find the helpers' place")
        at = seg.index("\n", seg.index(HELPERS_AT)) + 1      # after the variants' helpers (scripts/patch_variants.py), which end with that line
        seg = seg[:at] + HELPERS + seg[at:]
    seg = once(seg, T_OLD, T_NEW, "the table builder")
    seg = once(seg, A_CELL[0], A_CELL[1], "Table A's setup cell")
    seg = once(seg, C_ROWS[0], C_ROWS[1], "Table C's rows")
    seg = once(seg, C_END_OLD, C_END_NEW, "Table C's end")
    seg = once(seg, SHOWN[0], SHOWN[1], "Table C's count")
    s = s[:i] + seg + s[j:]
    if MARKUP not in s:
        if s.count(MARKUP_AT) != 1:
            sys.exit("patch_no_edge: cannot find Table C's table")
        s = s.replace(MARKUP_AT, MARKUP_AT + MARKUP)
    if CSS not in s:
        if s.count(CSS_AT) != 1:
            sys.exit("patch_no_edge: cannot find Table C's style")
        s = s.replace(CSS_AT, CSS_AT + CSS)
    open(PAGE, "w", encoding="utf-8").write(s)
    print("no edge: Table A label, Table C group (Table D follows through patch_setups_m1.py)")


if __name__ == "__main__":
    main()
