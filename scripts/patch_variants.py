#!/usr/bin/env python3
"""index.html: the nine "confirmed" setup variants in Table A (15 Dec 2026).

The variants (setups_lib.VARIANTS: an original setup plus one or two extra conditions) get their own row in Table A, right after their
original (data/setups_study.json lists them in that order), with the same columns, plus:
  * a "Reversal rate" column for every row (a close at least 10% below the setup-day close within the 42 trading days; 5% within 21 for
    the one-month goal) and "Since Jul 2024" showing both the success and the reversal rate;
  * the monthly check: a variant that held up this month is marked "Confirmed"; one that did not is greyed out, "not confirmed this month",
    with the numbers behind it on hover and in its detail panel;
  * a short note under Table A and Table D's history table on what the variants and the reversal rate are.
The helpers go into the shared part of the Table C script, which scripts/patch_setups_m1.py copies into Table D (run it after this one);
Table D's history table (in scripts/patch_setups_m1.py) uses the same helpers. Every edit replaces either the original text or its own
earlier form, so running it again changes nothing.
"""
import sys

PAGE = "index.html"
SEG_START = "  // ---------- Strategy tab: setups before 20% rises"
SEG_ENDS = ("  // BEGIN Table D (scripts/patch_setups_m1.py)\n", "  // ---------- Strategy tab: look up any stock")
BEGIN, END = "<!-- BEGIN setup variants (scripts/patch_variants.py) -->", "<!-- END setup variants -->"

HELPERS = r'''    LEVEL_TXT.hv_brk = LEVEL_TXT.base;
    // ---- the variants (scripts/patch_variants.py): an original setup plus one or two extra conditions, checked by the monthly study
    LEVEL_TXT.base_sec = LEVEL_TXT.base_rs = LEVEL_TXT.base; LEVEL_TXT.pull_rs = LEVEL_TXT.pull; LEVEL_TXT.squeeze_rs = LEVEL_TXT.squeeze;
    LEVEL_TXT.os_mt = LEVEL_TXT.os_sec = LEVEL_TXT.oversold; LEVEL_TXT.os_hv_m = LEVEL_TXT.os_hv_hl = LEVEL_TXT.os_hv_mt = LEVEL_TXT.os_hv;
    const varOf = (k) => (SU.study && SU.study.setups[k] && SU.study.setups[k].of) || null;
    const varOk = (k) => !!(SU.study && SU.study.setups[k] && SU.study.setups[k].confirmed);
    const varCls = (k) => (varOf(k) ? (varOk(k) ? 'su-var' : 'su-unconf') : '');   // one class per row (the table adds it as one token)
    const plainName = (k) => (SU.study && SU.study.setups[k] ? SU.study.setups[k].name_plain || SU.study.setups[k].name : k);
    const famNew = (k) => isNewGroup(varOf(k) || k);
    const varTxt = (k) => {
      const x = SU.study && SU.study.setups[k] && SU.study.setups[k].check; if (!x || !x.before) return '';
      const p = (v) => (v == null ? '—' : Math.round(v * 100) + '%'), f = (a) => p(a.rate) + ' success, ' + p(a.rev) + ' reversal (' + a.n + ' cases)';
      return 'This variant against ' + plainName(x.of) + ' — before Jul 2024: ' + f(x.before.variant) + ' against ' + f(x.before.original) + '; from Jul 2024: ' + f(x.since.variant) + ' against ' + f(x.since.original) + '. ' +
        (x.confirmed ? 'Confirmed this month: a higher success rate and a lower reversal rate than its original in both periods, with at least 30 cases from Jul 2024.' : 'Not confirmed this month: ' + x.why.join('; ') + '.');
    };
    const varChip = (k, c) => { if (!varOf(k)) return; const sp = document.createElement('span'); sp.className = 'chip ' + (varOk(k) ? 'b2' : 'n'); sp.textContent = varOk(k) ? 'Confirmed' : 'not confirmed this month'; sp.title = varTxt(k); c.append(document.createTextNode(' '), sp); };
    const revTxt = (st) => (!st ? '—' : st.rev == null ? 'too few cases' : fmtPct(st.rev));
    const sinceCell = (st) => { if (!st) return '—'; const c = td('', 'num sec'); if (st.rate_test == null) { c.textContent = 'too few cases (' + st.n_test + ')'; return c; } c.append(document.createTextNode(fmtPct(st.rate_test) + ' (' + st.n_test + ')')); const s2 = document.createElement('div'); s2.className = 'hs-note'; s2.textContent = 'reversal ' + (st.rev_test == null ? '—' : fmtPct(st.rev_test)); c.appendChild(s2); return c; };
'''

# (earlier forms, new, count) inside the Table C script
EDITS = [
    (["    LEVEL_TXT.hv_brk = LEVEL_TXT.base;\n"], HELPERS, 1),
    # Table A: the setup cell (variants indented after their original, with the monthly check)
    (["b.textContent = (isNewGroup(r.k) ? NEW_KEYS[r.k] + ') ' : '') + setupName(r.k); const p = document.createElement('div'); p.className = 'hs-note'; p.textContent = SU.study.setups[r.k].short; c.append(b); "],
     "b.textContent = (varOf(r.k) ? '↳ ' : isNewGroup(r.k) ? NEW_KEYS[r.k] + ') ' : '') + (varOf(r.k) ? plainName(r.k) : setupName(r.k)); const p = document.createElement('div'); p.className = 'hs-note'; p.textContent = SU.study.setups[r.k].short; c.append(b); varChip(r.k, c); ", 1),
    # Table A: a reversal column after the success rate
    (["      { k: 'rate', label: 'Success rate', cls: 'num', dir: -1, val: (r) => r.st && r.st.rate, cell: (r) => rateTxt(r.st), tip: 'Share of those days after which the highest close of the next 42 trading days was at least 20% above the setup-day close. Shown only from 30 cases.' },\n"],
     "      { k: 'rate', label: 'Success rate', cls: 'num', dir: -1, val: (r) => r.st && r.st.rate, cell: (r) => rateTxt(r.st), tip: 'Share of those days after which the highest close of the next 42 trading days was at least 20% above the setup-day close. Shown only from 30 cases.' },\n"
     "      { k: 'rev', label: 'Reversal rate', cls: 'num', val: (r) => r.st && r.st.rev, cell: (r) => revTxt(r.st), tip: 'Share of those days after which a close fell at least 10% below the setup-day close within the 42 trading days (cases whose 42 days have all passed). A case can reach +20% and reverse too. Shown only from 30 cases.' },\n", 1),
    # Table A: "Since Jul 2024" with both rates
    (["      { k: 'test', label: 'Since Jul 2024 (not used to pick the rules)', cls: 'num sec', dir: -1, val: (r) => r.st && r.st.rate_test, cell: (r) => (!r.st ? '—' : r.st.rate_test == null ? 'too few cases' : fmtPct(r.st.rate_test) + ' (' + r.st.n_test + ')'), tip: 'Success rate on setup days from 1 July 2024, which were not used to choose the thresholds.' },\n"],
     "      { k: 'test', label: 'Since Jul 2024: success / reversal', cls: 'num sec', dir: -1, val: (r) => r.st && r.st.rate_test, cell: (r) => sinceCell(r.st), tip: 'Success rate (cases) and reversal rate on setup days from 1 July 2024. For the twelve original setups these days were not used to choose the thresholds; the variants were chosen looking at both periods, so for them this is no untouched check (their live record is).' },\n", 1),
    # Table A: rows (variants greyed out when not confirmed) and the group heading (a variant belongs to its original's group)
    (["], () => (SU.study ? SU.study.order.map((k, i) => ({ k, ord: i, st: stat(k, SU.mkt) })).filter((r) => !SU.setup || r.k === SU.setup) : []),"],
     "], () => (SU.study ? SU.study.order.map((k, i) => ({ k, ord: i, st: stat(k, SU.mkt), _cls: varCls(k) })).filter((r) => !SU.setup || r.k === SU.setup) : []),", 1),
    (["    { head: (r, prev) => (isNewGroup(r.k) && (!prev || !isNewGroup(prev.k)) ? 'Deep-fall, washout and high-volatility setups' : null) });"],
     "    { head: (r, prev) => (famNew(r.k) && (!prev || !famNew(prev.k)) ? 'Deep-fall, washout and high-volatility setups' : null) });", 1),
    # Table A's detail panel: the monthly check of a variant
    (["      if (isNewGroup(r.k)) { const wn = para('⚠ ' + NEW_WARN); wn.classList.add('su-warn-box'); w.appendChild(wn); }\n      if (r.st && r.st.years) {"],
     "      if (isNewGroup(r.k)) { const wn = para('⚠ ' + NEW_WARN); wn.classList.add('su-warn-box'); w.appendChild(wn); }\n      if (varOf(r.k)) w.appendChild(para(varTxt(r.k)));\n      if (r.st && r.st.years) {", 1),
]

BLOCK = BEGIN + r'''
<style>
  /* the setup variants in Table A and Table D's history table (scripts/patch_variants.py) */
  :is(#su-a, #sd-a) :is(tr.su-var, tr.su-unconf) td.why strong { font-weight: 600; }
  :is(#su-a, #sd-a) :is(tr.su-var, tr.su-unconf) td.why { padding-left: 1.4em; }
  :is(#su-a, #sd-a) tr.su-unconf td { opacity: 0.55; }
  :is(#su-a, #sd-a) tr.su-unconf:hover td, :is(#su-a, #sd-a) tr.su-unconf.sel td { opacity: 0.85; }
</style>
<script>
// ---------- the setup variants: a note under Table A and Table D's history table (scripts/patch_variants.py) ----------
(function () {
  'use strict';
  const SLOTS = [{ after: 'su-a-note', file: 'data/setups_study.json', goal: '+20%', rev: '10%', days: 42 }, { after: 'sd-a-note', file: 'data/setups_study_m1.json', goal: '+10%', rev: '5%', days: 21 }, { after: 'se-a-note', file: 'data/setups_study_w2.json', goal: '+10%', rev: '5%', days: 10 }, { after: 'sf-a-note', file: 'data/setups_study_w1.json', goal: '+10%', rev: '5%', days: 5 }, { after: 'sg-a-note', file: 'data/setups_study_w1s.json', goal: '+5%', rev: '2.5%', days: 5 }];
  async function fill(x) {
    const host = document.getElementById(x.after); if (!host) return;
    let p = document.getElementById(x.after + '-var');
    if (!p) { p = document.createElement('p'); p.className = 'hs-note'; p.id = x.after + '-var'; host.after(p); }
    let st = null;
    try { const r = await fetch(x.file + '?t=' + Math.floor(Date.now() / 60000), { cache: 'no-cache' }); if (r.ok) st = await r.json(); } catch (e) { /* keep the text */ }
    const vs = (st && st.variants) || [];
    if (!vs.length) { p.hidden = true; return; }
    const ok = vs.filter((k) => st.setups[k] && st.setups[k].confirmed).map((k) => st.setups[k].name_plain || st.setups[k].name);
    p.hidden = false;
    p.textContent = 'Reversal rate: the share of setup days after which a close fell at least ' + x.rev + ' below the setup-day close within the ' + x.days + ' trading days (a case can reach ' + x.goal + ' and reverse too). ' +
      'Rows marked ↳ are variants: an original setup with one or two extra conditions (MACD histogram above zero, a higher low in the last 10 days, the market turning up, a strong sector, a strong 12-month trend), each listed in Tables C and D and the holdings tabs like any other setup, with its own live record. ' +
      'Every month the study checks each variant against its original and keeps it “Confirmed” only while, both before and from Jul 2024, it has a higher success rate and a lower reversal rate, with at least 30 cases from Jul 2024; the others are greyed out, “not confirmed this month”. ' +
      'The variants were picked from about 600 tests of extra conditions on both periods, so some of what they show can be luck; their live record is the real test. ' +
      (ok.length ? 'Confirmed this month: ' + ok.join('; ') + '.' : 'None is confirmed this month.');
  }
  const go = () => { SLOTS.forEach(fill); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', go); else go();
})();
</script>
''' + END


def main():
    s = open(PAGE, encoding="utf-8").read()
    i = s.index(SEG_START)
    j = min(x for x in (s.find(e, i) for e in SEG_ENDS) if x > 0)
    seg = s[i:j]
    for olds, new, cnt in EDITS:
        if seg.count(new) == cnt and new not in [o for o in olds]:
            continue
        hit = [o for o in olds if seg.count(o) == cnt]
        if not hit:
            sys.exit("patch_variants: no match for %r" % olds[0][:80])
        seg = seg.replace(hit[0], new)
    s = s[:i] + seg + s[j:]
    if BEGIN in s:
        a = s.index(BEGIN)
        b = s.index(END, a) + len(END)
        s = s[:a] + BLOCK + s[b:]
    else:
        s = s.rstrip("\n") + "\n" + BLOCK + "\n"
    open(PAGE, "w", encoding="utf-8").write(s)
    print("setup variants: Table A and its notes")


if __name__ == "__main__":
    main()
