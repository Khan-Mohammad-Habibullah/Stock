#!/usr/bin/env python3
"""Table C: a listed name now stays until its deadline (42 trading days after its setup day) even when it no longer matches
(scripts/setups_daily.py keeps it, with matching=false). This updates Table C's texts and marks such rows. Changes only Table C."""
PATH = "index.html"
s = open(PATH, encoding="utf-8").read()
assert "kept until the deadline" not in s, "already patched"


def rep(old, new):
    global s
    n = s.count(old)
    assert n == 1, (n, old[:100])
    s = s.replace(old, new)


rep("(m.complete ? '' : ' · one condition short') + ' '));",
    "(m.complete ? (m.matching === false ? ' · no longer matching (kept until the deadline)' : '') : ' · one condition short') + ' '));")
rep("cell: (c) => { const t = c.complete ? c.why : 'Missing: ' + c.missing.join('; ');",
    "cell: (c) => { const t = c.complete ? (c.matching === false ? 'No longer matching on the latest close; missing: ' + c.missing.join('; ') : c.why) : 'Missing: ' + c.missing.join('; ');")
rep("tip: 'The price at which the setup no longer holds. If the price trades below it the row is flagged at once and the name is removed at the next daily rebuild.' },",
    "tip: 'The price at which the setup no longer holds. If the price trades below it the row is flagged at once; the name stays in the table until its deadline.' },")
rep("'. The name stays until the next daily rebuild.') : c._new ?", "'. The name stays in the table until its deadline.') : c._new ?")
rep("const m = fresh ? c.ms.filter((x) => n.match[x.setup]) : c.ms.filter((x) => x.complete);",
    "const m = fresh ? c.ms.filter((x) => n.match[x.setup]) : c.ms.filter((x) => x.complete && x.matching !== false);")
rep("' no longer meets every condition of any listed setup. The row goes at the next rebuild of the list unless the setup returns.' };",
    "' no longer meets every condition of any listed setup. The row stays in the table until its deadline.' };")
rep("Names are added and removed only at the daily rebuild, never during the trading day, because an unfinished candle can show a setup that is gone by the close.",
    "Names are added only at the daily rebuild, never during the trading day, because an unfinished candle can show a setup that is gone by the close. Once listed, a name stays until its deadline (42 trading days after its setup day), even when it no longer matches, reaches +20% or falls below its invalidation level; the Current status column shows where it stands, and after the deadline it moves to the removed names with its outcome.")
open(PATH, "w", encoding="utf-8").write(s)
print("patched")

# The note line "Names added in the latest rebuild are marked New." was changed to "... marked “Just added on” their date." directly in index.html.
