#!/usr/bin/env python3
"""Re-entry from Finished setups (9 Dec 2026): holdings_setups.py lists a stock again in Rise setups / Fall patterns, with a new setup day,
when it matches a setup (fall rule) again after its row finished (row["reentry"] = True). The page says so in the notes of both holdings tabs
(rise, fall and finished tables) and marks such a row's setup day "back after its earlier row finished". Running it again changes nothing.
"""
import sys

PATH = "index.html"
SD_OLD = """cell: (r) => tdL([dT(r.setup_day), r.days_since === 0 ? 'latest close' : r.days_since + ' trading day' + (r.days_since === 1 ? '' : 's') + ' ago'], 'sm'),"""
SD_NEW = """cell: (r) => tdL([dT(r.setup_day), r.days_since === 0 ? 'latest close' : r.days_since + ' trading day' + (r.days_since === 1 ? '' : 's') + ' ago', r.reentry ? 'back after its earlier row finished' : ''], 'sm'),"""
RISE = " A stock whose row has moved to the Finished setups tab comes back here with a new setup day, target and deadline when it matches a setup again: the setup day is the first day after its last day in the table on which it met one."
FALL = " A stock whose row has moved to the Finished setups tab comes back here with a new setup day and deadline when it meets a fall rule again: the setup day is the first day after its last day in the table on which it met one."
DONE = " A stock here comes back to its table with a new setup day when it matches a setup (or a fall rule) again after its last day there; this row stays here as it was."

EDITS = [
    (SD_OLD, SD_NEW, 4),
    ("then it stays here until it no longer does. Click a row for the conditions, the levels", "then it stays here until it no longer does." + RISE + " Click a row for the conditions, the levels", 2),
    ("then it stays here until it no longer does. A fall means", "then it stays here until it no longer does." + FALL + " A fall means", 2),
    ("then it stays in its table until it no longer does.", "then it stays in its table until it no longer does." + DONE, 2),
]


def main():
    s = open(PATH, encoding="utf-8").read()
    for old, new, cnt in EDITS:
        if s.count(new) == cnt:
            continue
        if s.count(old) != cnt:
            sys.exit("re-entry: expected %d of %r, found %d" % (cnt, old[:90], s.count(old)))
        s = s.replace(old, new)
    open(PATH, "w", encoding="utf-8").write(s)
    print("re-entry from Finished setups: notes and setup-day marker")


if __name__ == "__main__":
    main()
