#!/usr/bin/env python3
"""A relaxed "Still matching" in both holdings setup tabs (rise and fall tables) and in Tables C and D (11 Dec 2026).

A row shows "Still matching" if every condition of one of its listed setups (fall rules) is met, as before, OR both:
  a) its chance now of the goal is above 55% (the daily re-check of the Signal strength column: edge_live.p for holdings rows, the
     candidate's edge.live.p in setups_forecast(_m1).json for Tables C and D);
  b) more than 70% of the conditions of one of the setups (fall rules) it met on its setup day are met on the latest close, or by the
     page's live TradingView match during the session (the setup with the highest share).
Reached / Below invalidation / Fell / Above invalidation still come first; only "No longer matching" can turn into this.
Under the chip a small grey note ("5 of 6 conditions, chance now 58%"); the tooltip explains the rule.
The daily rebuild (holdings_setups.py) applies the same rule (status "still", still_by_chance and still_chance on the row; for Tables C/D
in the candidate's "now" block) and logs each such row and day (kinds still_rise, still_fall, still_cand). Running it again changes nothing.
"""
import json
import sys

import holdings_falls as HF
import setups_lib as SL

PATH = "index.html"
MARK = "<!-- BEGIN still matching by chance (patch_still_chance.py) -->"
END = "<!-- END still matching by chance -->"

HELPERS = MARK + """
<style>
  /* "Still matching" kept by the chance now (scripts/patch_still_chance.py) */
  .stx-wrap { display: inline-block; }
  .stx-note { display: block; margin-top: 3px; color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); line-height: 1.35; }
</style>
<script>
(() => {
  // the rule shared by the holdings tabs and Tables C and D (the same as still_pick in scripts/holdings_setups.py)
  const P = 0.55;
  const pc = (v) => Math.round(v * 100) + '%';
  const key = (sc) => sc.k || sc.setup;
  const VARS = new Set(""" + json.dumps(SL.VARIANTS + HF.FALL_VARIANTS) + """);   // the variants (setups_lib.VARIANTS, holdings_falls.FALL_VARIANTS)
  window.STILLX = {
    P,
    // list: [[key, met now, total]]; p: the chance now. The setup with the highest share met, if more than 70% (ties: more met). The twelve
    // original setups and six fall rules only, as in the rebuild (a variant is met only with its original)
    pick: (list, p) => {
      if (p == null || !(p > P)) return null;
      let b = null;
      list.forEach(([k, m, t]) => {
        if (VARS.has(k)) return;
        if (t > 0 && m * 10 > t * 7 && (!b || m * b.tot > b.met * t || (m * b.tot === b.met * t && m > b.met))) b = { k, met: m, tot: t };
      });
      return b ? Object.assign(b, { p }) : null;
    },
    // the setups (fall rules) a holdings row met in full on its setup day
    sdKeys: (r, side) => {
      if (r.met_sd) return Object.keys(r.met_sd).filter((k) => r.met_sd[k][1] > 0 && r.met_sd[k][0] === r.met_sd[k][1]);
      return ((side === 'rise' ? r.setups : r.rules) || []).filter((x) => (x.days || []).indexOf(r.setup_day) >= 0).map((x) => x.setup || x.rule);
    },
    // TradingView's live match as {key: [met, total]}
    liveMet: (L) => { const o = {}; Object.keys((L && L.conds) || {}).forEach((k) => { o[k] = [L.met[k] || 0, Object.keys(L.conds[k]).length]; }); return o; },
    noteText: (sc) => sc.met + ' of ' + sc.tot + ' conditions, chance now ' + pc(sc.p),
    tip: (sc, nm, goalTxt, what, when) => 'Still matching, kept by its chance now: not every condition of a listed ' + what + ' is met, but the chance now of ' + goalTxt +
      ' by the deadline is ' + pc(sc.p) + ' (above 55%, the daily re-check in the Signal strength column) and ' + sc.met + ' of the ' + sc.tot + ' conditions of ' + nm +
      ', a ' + what + ' it met on its setup day, still hold on ' + when + ' (more than 70%). This is not a full match.',
    note: (sc) => { const d = document.createElement('span'); d.className = 'stx-note'; d.textContent = window.STILLX.noteText(sc); return d; },
    // the chip with the grey note under it
    wrap: (chipEl, sc) => { const w = document.createElement('span'); w.className = 'stx-wrap'; w.append(chipEl, window.STILLX.note(sc)); return w; },
    key,
  };
})();
</script>
""" + END

# ([earlier forms], new, expected count); the 2-month and 1-month copies of each block share this code
LIVESTILL = """    const liveStill = (r, side) => { const L = liveRec(r); if (!L) return r.status === 'still'; return (side === 'rise' ? (r.setups || []).map((x) => x.setup) : (r.rules || []).map((x) => x.rule)).some((k) => L.match[k]); };"""
CHIP0 = """      const L = liveRec(r), still = liveStill(r, side), cls = still ? (side === 'rise' ? 'b1' : 'e1') : 'n', what = side === 'rise' ? 'setup' : 'fall setup';"""
NOWC = """      return { date: L.date, close: L.c, match: L.match, live: !L.final, setup_day: sd, max_close: L.maxAfter(sd, same ? n.max_close : null), min_close: L.minAfter(sd, same ? n.min_close : null) };"""
STILLC0 = """      if (m.length) return { r: 2, t: 'Still matching' + (fresh ? lv : ''), cls: 'b1', tip: (fresh ? lat : 'The latest close (when the list was built)') + ' still meets every condition of: ' + m.map((x) => setupName(x.setup)).join('; ') + '.' };"""
CST0 = """          const x = curStatusC(c), d = chipTd(x.t, x.cls, x.tip), ln = document.createElement('div');"""
WHY0 = """cell: (c) => { const t = c.complete ? (c.matching === false ? 'No longer matching on the latest close; missing: ' + c.missing.join('; ') : c.why) : 'Missing: ' + c.missing.join('; ');"""
MS0 = """        const x = document.createElement('td'); x.className = 'sm';
        c.ms.forEach((m) => {"""
MS1 = """(m.complete ? (m.matching === false ? ' · no longer matching (kept until the deadline)' : '') : ' · one condition short')"""
TIPC0 = "Still matching (the latest close meets every condition of at least one listed setup)"
SIGC0 = "    const sigC = (c) => {"

EDITS = [
    # holdings tabs: a full match as before, or kept by the chance now (the rebuild's still_chance, or the live TradingView match)
    ([LIVESTILL], """    // "Still matching" by chance (scripts/patch_still_chance.py): no listed setup is fully met, but the chance now is above 55% and more than
    // 70% of the conditions of a setup met on the setup day still hold (the rebuild's still_chance, or the live TradingView match)
    const liveFull = (r, side) => { const L = liveRec(r); if (!L) return r.status === 'still' && !r.still_by_chance; return (side === 'rise' ? (r.setups || []).map((x) => x.setup) : (r.rules || []).map((x) => x.rule)).some((k) => L.match[k]); };
    const stillBy = (r, side) => {
      if (!window.STILLX) return null;
      const L = liveRec(r);
      if (!L) return r.status === 'still' && r.still_by_chance ? r.still_chance : null;
      const M = STILLX.liveMet(L);
      return STILLX.pick(STILLX.sdKeys(r, side).filter((k) => M[k]).map((k) => [k, M[k][0], M[k][1]]), r.edge_live ? r.edge_live.p : null);
    };
    const liveStill = (r, side) => liveFull(r, side) || !!stillBy(r, side);""", 2),
    ([CHIP0], CHIP0 + """
      const sc = liveFull(r, side) ? null : stillBy(r, side);
      if (sc) return STILLX.wrap(chip('Still matching' + (L && !L.final ? ' · live' : ''), cls, STILLX.tip(sc, side === 'rise' ? sname(STILLX.key(sc)) : fname(STILLX.key(sc)), goal(side), what,
        L ? liveWhen(L).charAt(0).toLowerCase() + liveWhen(L).slice(1) : 'the latest close (' + dT(r.last_date) + ')')), sc);""", 2),
    ([SIGC0], """    // "Still matching" by chance for a candidate (scripts/patch_still_chance.py): its listed setups, counted on the latest close (the rebuild's
    // now.met), the live TradingView match, or the list's own counts when the list is newer than the rebuild
    const stillC = (c, n, fresh) => {
      if (!window.STILLX || !c._comp) return null;
      const e = sigC(c), p = e && e.live ? e.live.p : null;
      if (p == null) return null;
      const h = fcOfC(c), live = !!n && (!h || n !== h.now);   // nowC returns the rebuild's now block, or a new object for TradingView's newer bar
      const cnt = !fresh ? null : live ? STILLX.liveMet(window.__liveSetups ? window.__liveSetups.now(c.sym) : null) : (n && n.met) || null;
      return STILLX.pick(c.ms.filter((x) => x.complete).map((x) => { const v = cnt ? cnt[x.setup] : (fresh ? null : [x.met, x.total]); return v ? [x.setup, v[0], v[1]] : null; }).filter(Boolean), p);
    };
""" + SIGC0, 2),
    ([STILLC0], STILLC0 + """
      { const sc = stillC(c, n, fresh);
        if (sc) return { r: 2, t: 'Still matching' + (fresh ? lv : ''), cls: 'b1', sc, tip: STILLX.tip(sc, setupName(sc.k), '+' + Math.round((c.target / c.stock_entry_close - 1) * 100) + '%', 'setup', fresh ? lat.charAt(0).toLowerCase() + lat.slice(1) : 'the latest close (when the list was built)') }; }""", 2),
    ([CST0], CST0 + """
          if (x.sc && window.STILLX) d.appendChild(STILLX.note(x.sc));   // scripts/patch_still_chance.py""", 2),
    ([WHY0], WHY0.replace("""(c.matching === false ? 'No longer matching on the latest close; missing: ' + c.missing.join('; ') : c.why)""",
                          """(c.matching === false ? (c.ms && window.STILLX && (curStatusC(c) || {}).sc ? 'Still matching, kept by its chance now (' + STILLX.noteText(curStatusC(c).sc) + '); not every condition is met, missing: ' : 'No longer matching on the latest close; missing: ') + c.missing.join('; ') : c.why)"""), 2),
    ([MS0], MS0.replace("x.className = 'sm';", "x.className = 'sm'; const sx = window.STILLX ? (curStatusC(c) || {}).sc : null;"), 2),
    ([MS1], """(m.complete ? (m.matching === false ? (sx && sx.k === m.setup ? ' · ' + sx.met + ' of ' + sx.tot + ' conditions now (still matching: chance now ' + Math.round(sx.p * 100) + '%)' : ' · no longer matching (kept until the deadline)') : '') : ' · one condition short')""", 2),
    ([TIPC0], TIPC0 + ", or kept by its chance now: the chance now (Signal strength) above 55% and more than 70% of the conditions of a listed setup still met, shown with a grey note such as “4 of 5 conditions, chance now 70%”", 2),
]


def main():
    s = open(PATH, encoding="utf-8").read()
    for olds, new, cnt in EDITS:
        if s.count(new) == cnt:
            continue
        old = next((o for o in reversed(olds) if s.count(o) == cnt), None)
        if old is None:
            sys.exit("still matching by chance: expected %d of %r" % (cnt, olds[0][:100]))
        s = s.replace(old, new)
    if MARK in s:
        i = s.index(MARK)
        j = s.index(END, i) + len(END)
        s = s[:i] + HELPERS + s[j:]
    else:
        s = s.rstrip("\n") + "\n" + HELPERS + "\n"
    open(PATH, "w", encoding="utf-8").write(s)
    print("Still matching kept by the chance now, in both holdings setup tabs and Tables C and D")


if __name__ == "__main__":
    main()
