#!/usr/bin/env python3
"""Column widths of the tables on the My holdings and Strategy tabs: long header labels wrap (instead of widening their column), and the
multi-line text columns wrap at a set width (instead of stretching to their longest line). Only CSS, scoped to those two tabs; it adds or
replaces one <style id="colw"> block before </head>."""
import re

PATH = "index.html"
CSS = """<style id="colw">
  /* ---- column widths on the My holdings and Strategy tabs (scripts/patch_column_widths.py) */
  /* headers: wrap long labels over two or three lines instead of widening the column */
  :is(#pane-holdings, #pane-strategy) table th { white-space: normal; vertical-align: bottom; }
  :is(#pane-holdings, #pane-strategy) table th button { white-space: normal; line-height: 1.25; max-width: 9.5rem; min-width: 3.5rem; }
  :is(#pane-holdings, #pane-strategy) table th:not(:has(button)) { max-width: 9.5rem; }
  /* multi-line text cells wrap instead of stretching to their longest line: a small base width, more for the long-text columns */
  :is(#pane-holdings, #pane-strategy) table.hold td.sm { white-space: normal; min-width: 7rem; }
  :is(#pane-holdings, #pane-strategy) table.hold td.sm :is(.hsx-sub, .hsx-ml, .hsm-sub, .hsm-ml, .su-ml) { white-space: normal; }
  :is(#pane-holdings, #pane-strategy) table.hold :is(td, th).cw-mid { white-space: normal; min-width: 12.5rem; }
  :is(#pane-holdings, #pane-strategy) table.hold :is(td, th).cw-wide { white-space: normal; min-width: 16rem; }
  /* lists of matching setups: wide enough for one setup per line, which keeps the rows short */
  :is(#pane-holdings, #pane-strategy) table.hold :is(td, th).cw-list { white-space: normal; min-width: 21rem; }
  :is(#pane-holdings, #pane-strategy) table.hold :is(td, th).cw-wide th button, :is(#pane-holdings, #pane-strategy) table.hold th:is(.cw-wide, .cw-mid, .cw-list) button { max-width: none; }
  :is(#pane-holdings, #pane-strategy) table.hold td.why { white-space: normal; min-width: 15rem; }
  :is(#pane-holdings, #pane-strategy) table.hold td.sigc { white-space: normal; min-width: 13rem; }
  :is(#pane-holdings, #pane-strategy) table.hold td.sigc :is(.sig-note, .sig-alert) { white-space: normal; }
  /* the fall-rule study table (under the fall table) scrolls inside its own box on narrow screens instead of widening the page */
  #hsx-fall-test, #hsx-up-cov, #hsx-fall-cov, #hsm-fall-test, #hsm-up-cov, #hsm-fall-cov { overflow-x: auto; max-width: 100%; }
  /* the filter menus above the holdings tables wrap and never push the page wider than the screen */
  :is(#hsx-up, #hsx-fall, #hsx-dn, #hsm-up, #hsm-fall, #hsm-dn) { grid-template-columns: minmax(0, 1fr); }
  :is(#hsx-up, #hsx-fall, #hsx-dn, #hsm-up, #hsm-fall, #hsm-dn) .ctl { flex-wrap: wrap; }
  :is(#hsx-up, #hsx-fall, #hsx-dn, #hsm-up, #hsm-fall, #hsm-dn) .ctl select { max-width: 100%; min-width: 0; }
  /* tables with multi-line rows read from the top of each row */
  :is(#hsx-up-t, #hsx-fall-t, #hsx-dn-t, #hsm-up-t, #hsm-fall-t, #hsm-dn-t, #su-c, #su-a, #su-b, #sd-c) > tbody > tr > td { vertical-align: top; }
  /* the forecast cells stay on one line per row, no wider than they need */
  :is(#hsx-up-t, #hsx-fall-t, #hsx-dn-t) td.hsx-mo, :is(#hsm-up-t, #hsm-fall-t, #hsm-dn-t) td.hsm-mo, :is(#su-c, #sd-c) td.su-mo { min-width: 0; }
</style>
"""
s = open(PATH, encoding="utf-8").read()
s = re.sub(r'<style id="colw">.*?</style>\n', "", s, flags=re.S)
assert s.count("</head>") == 1
s = s.replace("</head>", CSS + "</head>")
# Table C (Strategy tab): let its columns carry a width class too (setups list and the reasons wide, the rates and records medium)
for old, new in (("const th = document.createElement('th'); if (c.cls) th.className = c.cls; th.dataset.k = c.k;",
                  "const th = document.createElement('th'); if (c.cls) th.className = c.cls; if (c.w) th.classList.add('cw-' + c.w); th.dataset.k = c.k;"),
                 ("cols.forEach((c) => { const x = c.cell(r); row.appendChild(typeof x === 'string' ? td(x, c.cls) : x); });",
                  "cols.forEach((c) => { const x = c.cell(r); const cel = typeof x === 'string' ? td(x, c.cls) : x; if (c.w && cel.classList) cel.classList.add('cw-' + c.w); row.appendChild(cel); });"),
                 ("if (out.some((c) => !c) || out.length !== all.length) { console.error('Table C: column order does not match the columns'); return all; }\n      return out;",
                  "if (out.some((c) => !c) || out.length !== all.length) { console.error('Table C: column order does not match the columns'); return all; }\n      out.forEach((c) => { c.w = c.w || ({ setups: 'list', why: 'wide', prev: 'mid', live: 'mid', est: 'mid', rate: 'mid' })[c.k]; });\n      return out;")):
    if new not in s and not (old.startswith("if (out.some") and "out.forEach((c) => { c.w = c.w || ({" in s):   # Table C's widths may have been extended since
        assert s.count(old) == 1, old[:80]
        s = s.replace(old, new)
open(PATH, "w", encoding="utf-8").write(s)
print("patched")
