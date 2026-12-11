#!/usr/bin/env python3
"""index.html: one Status column and a new column order in the setup tables (8 Dec 2026).

Tables C and D (Strategy tab): "Status" (when the name joined the list) and "Current status" (where it stands now) become one Status
column: the current status chip, with the listing day underneath ("Just added on" for names added in the latest rebuild, otherwise
"Listed since"). The invalidation level moves next to the target price, and the estimated success rate and the highest historical success
rate come right after the deadline. The "Setups: in both" tabs borrow this Status column.

Table D is copied from Table C's code, so run scripts/patch_setups_m1.py after this (and scripts/patch_both_tabs.py). The same order for the
holdings setup tables is in scripts/patch_holdings_setups.py. Running this again changes nothing.
"""
import sys

PAGE = "index.html"

CST_OLD_START = "        { k: 'cst', label: 'Current status', val: (c) => curStatusC(c).r, cell: (c) => { const x = curStatusC(c); return chipTd(x.t, x.cls, x.tip); }, tip: 'Where the stock stands now, like the Status column of “Rise setups in your holdings”: "
CST_NEW_START = ("        { k: 'cst', label: 'Status', val: (c) => curStatusC(c).r + (c._new ? 0 : 0.5), cell: (c) => {\n"
                 "          // where the stock stands now, and underneath the day it joined the list (one column since 8 Dec 2026)\n"
                 "          const x = curStatusC(c), d = chipTd(x.t, x.cls, x.tip), ln = document.createElement('div');\n"
                 "          ln.className = 'hs-note'; ln.style.margin = '4px 0 0';\n"
                 "          if (c._new) { const sp = document.createElement('span'); sp.className = 'chip b2'; sp.textContent = 'Just added on ' + dTxt(c._since); sp.title = 'This stock joined the list in the latest daily update: it was not in the list the day before and now meets every condition of at least one setup. From the next update it shows “Listed since” this date.'; ln.appendChild(sp); }\n"
                 "          else if (c._since) ln.textContent = 'Listed since ' + dTxt(c._since);\n"
                 "          if (ln.firstChild) d.appendChild(ln);\n"
                 "          return d; }, tip: 'Where the stock stands now, like the Status column of “Rise setups in your holdings”: ")
CST_TIP_END_OLD = "every listed setup is re-checked on it every minute with the same rules (marked “live” until the close).' },"
CST_TIP_END_NEW = "every listed setup is re-checked on it every minute with the same rules (marked “live” until the close). Underneath: the day the name joined the list, “Just added on” for names added in the latest daily rebuild.' },"

ST_START = "      { k: 'st', label: 'Status', val: (c) => (c._below.length ? 0 : c._new ? 1 : 2), cell: (c) => "

ORDER_OLD = "      const order = ['name', 'st', 'cst', 'sig', 'px', 'tgt', 'since', 'sd', 'typ', 'dl', 'f0', 'f1', 'f2', 'f3', 'f4', 'f5', 'market', 'setups', 'rate', 'est', 'inv', 'why', 'live', 'prev', 'brk', 'sup', 'res', 'earn'];"
ORDER_NEW = "      const order = ['name', 'cst', 'sig', 'px', 'tgt', 'inv', 'since', 'sd', 'typ', 'dl', 'est', 'rate', 'f0', 'f1', 'f2', 'f3', 'f4', 'f5', 'market', 'setups', 'why', 'live', 'prev', 'brk', 'sup', 'res', 'earn'];"

NOTE_OLD = "the Current status column shows where it stands, and after the deadline"
NOTE_NEW = "the Status column shows where it stands, with the day it joined the list underneath, and after the deadline"


def main():
    s = open(PAGE, encoding="utf-8").read()
    mark = "  // BEGIN Table D (scripts/patch_setups_m1.py)"
    cut = s.index(mark) if mark in s else len(s)
    head, tail = s[:cut], s[cut:]
    # scripts/patch_still_chance.py adds one line to this column (the grey note under "Still matching"): set it aside while checking
    still_line = "\n          if (x.sc && window.STILLX) d.appendChild(STILLX.note(x.sc));   // scripts/patch_still_chance.py"
    cst0 = "          const x = curStatusC(c), d = chipTd(x.t, x.cls, x.tip), ln = document.createElement('div');"
    had_still = still_line in head
    head = head.replace(still_line, "")
    if CST_NEW_START not in head:
        if head.count(CST_OLD_START) != 1:
            sys.exit("Table C: the Current status column is not where expected")
        head = head.replace(CST_OLD_START, CST_NEW_START)
    if CST_TIP_END_NEW not in head:
        i = head.index(CST_NEW_START)
        j = head.index(CST_TIP_END_OLD, i)
        head = head[:j] + CST_TIP_END_NEW + head[j + len(CST_TIP_END_OLD):]
    if ST_START in head:   # the old Status column (the listing day): now under the Status chip
        i = head.index(ST_START)
        j = head.index("\n", i) + 1
        head = head[:i] + head[j:]
    if ORDER_NEW not in head:
        if head.count(ORDER_OLD) != 1:
            sys.exit("Table C: the column order is not where expected")
        head = head.replace(ORDER_OLD, ORDER_NEW)
    if NOTE_NEW not in head:
        if head.count(NOTE_OLD) != 1:
            sys.exit("Table C: the note is not where expected")
        head = head.replace(NOTE_OLD, NOTE_NEW)
    if had_still:
        head = head.replace(cst0, cst0 + still_line, 1)
    open(PAGE, "w", encoding="utf-8").write(head + tail)
    print("setup columns: Table C updated")


if __name__ == "__main__":
    main()
