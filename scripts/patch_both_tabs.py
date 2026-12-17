#!/usr/bin/env python3
"""index.html: Table C's small read-only API, and the removal of the "Setups: in both" tabs.

The API gives the rows Table C lists with no filter and how each stands now (status, signal strength, price, columns). It is copied into
Tables D to G by scripts/patch_setups_m1.py and scripts/patch_goal_tabs.py (run after this); the holdings modules get theirs from
scripts/patch_holdings_setups.py. The "Setups: in all" tabs (scripts/patch_all_tabs.py) read them.

This script used to add a "Setups: in both" tab to My holdings and Strategy (stocks in both the two-month and the one-month groups).
Those tabs were removed on 17 Dec 2026, when "Setups: in all" covered all five goals: running it now takes their button, part, styles
and code out if they are still there. Running it again changes nothing.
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
          g._cls = g._below.length ? 'below' : '';
          g._new = ms.some((m) => m.new);
          g._since = ms.map((m) => m.first_seen).sort()[0] || g.first_seen;
          return g;
        });
      },
      status: (g) => curStatusC(g), tag: (g) => sigTagC(g), chance: (g) => sigValC(g), px: (g) => px(g), since: (g) => sinceC(g),
      setupName: (k) => setupName(k), rate: (k) => rateOf(k), built: () => SU.cur && SU.cur.built, liveAt: () => SU.liveAt,
      cols: () => SU.colsC,
    };
"""
API_MARK = '    // ---- for the "Setups: in both" tab (scripts/patch_both_tabs.py)'

COLS_OLD = "    const drawC = table('su-c', SU.C, suOrderC(["
COLS_NEW = "    const drawC = table('su-c', SU.C, SU.colsC = suOrderC(["


# the parts of the removed "Setups: in both" tabs
BTN_IDS = ("st-both", "st-strategy-both")
PANE_IDS = ("sub-both", "sub-strategy-both")
CSS_MARK, CSS_END = '  /* "Setups: in both" (scripts/patch_both_tabs.py) */\n', '  /* end "Setups: in both" */\n'
J_BEGIN, J_END = "<script>\n  // BEGIN Setups: in both (scripts/patch_both_tabs.py)", "  // END Setups: in both\n</script>\n"


def next_part(s, i):
    """Where the part after the one at i starts (its leading newline)."""
    return s.index('\n  <div class="subpane" ', i + 1)


def main():
    s = open(PAGE, encoding="utf-8").read()
    # Table C's read-only API (Table D to G get copies)
    if API_MARK in s:
        i = s.index(API_MARK)
        j = s.index("    };\n", i) + len("    };\n")
        s = s[:i] + s[j:]
    if COLS_NEW not in s:                  # keep Table C's columns where the API can reach them
        assert s.count(COLS_OLD) == 1
        s = s.replace(COLS_OLD, COLS_NEW, 1)
    first = s.index(API_BEFORE)            # Table C's own (Table D's line has "(Table D)" after it)
    s = s[:first] + API + s[first:]
    # take out the removed tabs, if they are still there
    for bid in BTN_IDS:
        tag = '    <button type="button" role="tab" id="%s" ' % bid
        if tag in s:
            i = s.index(tag)
            s = s[:i] + s[s.index("\n", i) + 1:]
    for pid in PANE_IDS:
        tag = '\n  <div class="subpane" id="%s" ' % pid
        if tag in s:
            i = s.index(tag)
            s = s[:i] + s[next_part(s, i):]
    if CSS_MARK in s:
        i = s.index(CSS_MARK)
        s = s[:i] + s[s.index(CSS_END, i) + len(CSS_END):]
    if J_BEGIN in s:
        i = s.index(J_BEGIN)
        s = s[:i] + s[s.index(J_END, i) + len(J_END) + 1:]
    for gone in BTN_IDS + PANE_IDS + ("hboth", "sboth"):
        if 'id="%s' % gone in s:
            sys.exit("still on the page: " + gone)
    open(PAGE, "w", encoding="utf-8").write(s)
    print("Table C read-only API in place; no \"Setups: in both\" tabs")


if __name__ == "__main__":
    main()
