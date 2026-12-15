#!/usr/bin/env python3
"""index.html: notes on the champion / challenger models under the setup tables (12 Dec 2026).

Under the rise and fall tables of "Setups: ±20% in 2 months" and "Setups: ±10% in 1 month" (My holdings) and under Tables C and D (Strategy),
a short line says which model each group of stocks uses (the champion, learnt from the 490 study stocks, or the challenger, learnt from the
wider learning list too: edge_model.study_challenger), with a part that opens for the before-and-after numbers of the walk-forward check, the
side-by-side live record (holdings_setups.cc_state) and the survivorship caveat. Data: the "challenger" block of data/holdings_setups.json
and data/holdings_setups_m1.json. The notes are added by a block at the end of the page next to the existing notes, so the scripts that write
the tables can be run again on their own. Running this one again replaces its block.
"""
PAGE = "index.html"
BEGIN, END = "<!-- BEGIN champion and challenger notes (scripts/patch_challenger.py) -->", "<!-- END champion and challenger notes -->"

BLOCK = BEGIN + r'''
<style>
  /* champion / challenger notes under the setup tables (scripts/patch_challenger.py) */
  .ccx-note { margin-top: 6px; }
  .ccx-note details { margin-top: 2px; }
  .ccx-note summary { cursor: pointer; }
  .ccx-note ul { margin: 4px 0 0; padding-left: 1.1em; }
  .ccx-note li { margin: 3px 0; }
  .ccx-note .ccx-use { font-weight: 600; color: var(--color-fg); }
</style>
<script>
// ---------- which model each group uses, the before-and-after numbers and the live record (scripts/patch_challenger.py) ----------
(function () {
  'use strict';
  const SLOTS = [
    { after: 'hsx-up-edge', goal: 'm2', side: 'rise', where: 'holdings' }, { after: 'hsx-fall-edge', goal: 'm2', side: 'fall', where: 'holdings' },
    { after: 'hsm-up-edge', goal: 'm1', side: 'rise', where: 'holdings' }, { after: 'hsm-fall-edge', goal: 'm1', side: 'fall', where: 'holdings' },
    { after: 'hw2-up-edge', goal: 'w2', side: 'rise', where: 'holdings' }, { after: 'hw2-fall-edge', goal: 'w2', side: 'fall', where: 'holdings' },
    { after: 'hw1-up-edge', goal: 'w1', side: 'rise', where: 'holdings' }, { after: 'hw1-fall-edge', goal: 'w1', side: 'fall', where: 'holdings' },
    { after: 'hw1s-up-edge', goal: 'w1s', side: 'rise', where: 'holdings' }, { after: 'hw1s-fall-edge', goal: 'w1s', side: 'fall', where: 'holdings' },
    { after: 'su-c-sig', goal: 'm2', side: 'rise', where: 'table', name: 'Table C' }, { after: 'sd-c-sig', goal: 'm1', side: 'rise', where: 'table', name: 'Table D' },
    { after: 'se-c-sig', goal: 'w2', side: 'rise', where: 'table', name: 'Table E' }, { after: 'sf-c-sig', goal: 'w1', side: 'rise', where: 'table', name: 'Table F' }, { after: 'sg-c-sig', goal: 'w1s', side: 'rise', where: 'table', name: 'Table G' },
  ];
  const GOAL = { m2: { rise: '+20%', fall: '20% fall', days: 42 }, m1: { rise: '+10%', fall: '10% fall', days: 21 },
    w2: { rise: '+10%', fall: '10% fall', days: 10 }, w1: { rise: '+10%', fall: '10% fall', days: 5 }, w1s: { rise: '+5%', fall: '5% fall', days: 5 } };
  const FILE = { m2: 'data/holdings_setups.json', m1: 'data/holdings_setups_m1.json', w2: 'data/holdings_setups_w2.json', w1: 'data/holdings_setups_w1.json', w1s: 'data/holdings_setups_w1s.json' };
  const LABEL = { a: 'the study stocks', b: 'the added stocks (ranks 71–200)', c: 'holdings outside the study list' };
  const cap = (t) => t.charAt(0).toUpperCase() + t.slice(1);
  const D = {};
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const pc = (v, d = 1) => (v == null ? '—' : (v * 100).toFixed(d) + '%');
  const b3 = (v) => (v == null ? '—' : v.toFixed(3));
  const nf = (v) => (v == null ? '—' : Number(v).toLocaleString('en-GB'));
  const dT = (iso) => (iso ? new Date(iso.slice(0, 10) + 'T12:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : '—');
  const useTxt = (x) => (x.use === 'challenger' ? 'the challenger' : x.study_use === 'challenger' ? 'the champion again (switched back by the live record)' : 'the champion');
  function groupLine(x, goalTxt) {
    const c = x.champion || {}, h = x.challenger || {};
    if (!c.n) return cap(LABEL[x.key]) + ': no setup days on the check.';
    const cs = c.strong || {}, hs = h.strong || {}, cv = c.very_strong || {}, hv = h.very_strong || {};
    let t = cap(LABEL[x.key]) + ' (' + nf(x.n) + ' setup days of ' + nf(x.stocks) + ' stocks): ' + useTxt(x) + '. Champion → challenger: Brier score ' + b3(c.brier) + ' → ' + b3(h.brier) +
      '; Strong or better reached ' + goalTxt + ' ' + pc(cs.hit) + ' (' + nf(cs.n) + ') → ' + pc(hs.hit) + ' (' + nf(hs.n) + ')' +
      '; Very strong reached it ' + pc(cv.hit) + ' → ' + pc(hv.hit) + ' and moved the other way ' + pc(cv.other) + ' → ' + pc(hv.other) + ' (' + nf(cv.n) + ' → ' + nf(hv.n) + ' Very strong cases)';
    const miss = (x.tests || []).filter((q) => !q.ok).map((q) => q.test);
    if (x.study_use !== 'challenger' && miss.length) t += '. Not adopted: it missed ' + miss.join('; ');
    const v = x.by_vol && x.by_vol.gt70;
    if (v && v.n) t += '. Setup days with 20-day volatility over 70% a year (' + nf(v.n) + '): the champion’s chance averaged ' + pc(v.champion) + ', the challenger’s ' + pc(v.challenger) + ', actual ' + pc(v.actual);
    return t + '.';
  }
  function recordLine(x, minJ, lag) {
    const r = x.record; if (!r) return '';
    const c = r.champion || {}, h = r.challenger || {};
    let t = cap(LABEL[x.key]) + ': ' + nf(r.logged) + ' rows logged, ' + nf(r.judged) + ' judged';
    if (r.judged) t += '; champion tags reached the goal ' + c.hits + ' of ' + c.n + (c.n ? ' (' + pc(c.rate, 0) + ')' : '') + ', challenger tags ' + h.hits + ' of ' + h.n + (h.n ? ' (' + pc(h.rate, 0) + ')' : '');
    if (r.switched) t += '; switched back to the champion on ' + dT(r.switched_on);
    return t + '.';
  }
  function fill(slot) {
    const host = document.getElementById(slot.after); if (!host) return;
    let p = document.getElementById(slot.after + '-ccx');
    if (!p) { p = el('div', 'hs-note ccx-note'); p.id = slot.after + '-ccx'; host.after(p); }
    const d = D[slot.goal], C = d && d.challenger;
    if (!C || !C.sides || !C.sides[slot.side]) { p.hidden = true; return; }
    p.hidden = false;
    const S = C.sides[slot.side], L = C.learn || {}, goalTxt = GOAL[slot.goal][slot.side], keys = slot.where === 'table' ? ['a'] : ['a', 'c'];
    const G = (k) => Object.assign({ key: k }, S[k] || {});
    const rows = slot.where === 'holdings' && d ? (slot.side === 'rise' ? d.up : d.fall_all) || [] : [];
    const nCh = rows.filter((r) => r.edge && r.edge.cc && r.edge.cc.shown === 'challenger').length;
    const short = slot.where === 'table' ? useTxt(G('a')) + ' (' + slot.name + ' lists stocks of the study list)' : keys.map((k) => useTxt(G(k)) + ' for ' + LABEL[k]).join('; ');
    const kept = L.kept || {}, dropN = (L.dropped || []).reduce((s, q) => s + q.n, 0);
    const head = el('p', null); head.style.margin = '0';
    head.append(el('span', 'ccx-use', 'Model: '), document.createTextNode(short + (slot.where === 'holdings' ? ' (' + nCh + (nCh === 1 ? ' row' : ' rows') + ' in this table use the challenger).' : '.')));
    const det = el('details'), sm = el('summary', null, 'How the champion and the challenger compared');
    const ul = el('ul');
    const li = (t) => { if (t) ul.appendChild(el('li', null, t)); };
    li('Monthly study of ' + dT(C.study_built) + '. The champion is the model used so far, learnt from the study list (the 70 largest companies of each of the seven markets, ' + nf(L.study) + ' with data this month). The challenger has the same factors and the same quarterly walk-forward, and also learns from ' +
       nf((kept.holding || 0) + (kept.added || 0)) + ' more stocks like yours: ' + nf(kept.holding) + ' holdings outside the study list and ' + nf(kept.added) + ' companies ranked ' + (L.rank_from || 71) + '–' + (L.rank_to || 200) +
       ' in the seven markets as listed on ' + dT(L.list_date) + ', each with at least 2 years of daily bars and a median daily traded value of at least USD 1 million (' + nf(dropN) + ' left out: ' +
       (L.dropped || []).slice(0, 4).map((q) => q.n + ' ' + (q.grp === 'holding' ? 'holdings' : 'added') + ', ' + q.why).join('; ') + '). Its chance is calibrated separately for setup days with 20-day volatility under 40%, 40–70% and over 70% a year; the Strong and Very strong cut-offs follow the same rule as before.');
    li('Both were compared on the same setup days of the walk-forward check (from 1 Jul 2024), group by group. The challenger is used for a group only if it has a lower Brier score, Strong or better reached the goal at least as often, Very strong moved the other way no more than 1 point more often, and it has at least 30 Very strong cases; for the study stocks it must be at least as good on every test. Otherwise the champion stays.');
    ['a', 'b', 'c'].forEach((k) => li(groupLine(G(k), goalTxt)));
    li('Side-by-side record: for every listed row both models’ setup-day chance and tag are logged (rows logged within ' + (C.max_lag || 2) + ' trading days of their setup day count), and both are judged at the deadline. A group that uses the challenger goes back to the champion automatically if, after ' + (C.min_judged || 20) + ' judged setups in it, the challenger’s tags reached the goal less often than the champion’s on the same rows. ' +
       ['a', 'b', 'c'].map((k) => recordLine(G(k), C.min_judged, C.max_lag)).filter(Boolean).join(' '));
    li(L.survivorship || 'Today’s lists contain only companies that still exist and are listed, which makes past success rates look better than they really were.');
    det.append(sm, ul);
    p.replaceChildren(head, det);
  }
  async function load() {
    await Promise.all(Object.keys(FILE).map(async (g) => {
      try { const r = await fetch(FILE[g] + '?t=' + Math.floor(Date.now() / 60000), { cache: 'no-cache' }); if (r.ok) D[g] = await r.json(); } catch (e) { /* keep the last data */ }
    }));
    SLOTS.forEach(fill);
  }
  const go = () => { load(); setInterval(() => { if (!document.hidden) load(); }, 3600000); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', go); else go();
})();
</script>
''' + END


def main():
    s = open(PAGE, encoding="utf-8").read()
    if BEGIN in s:
        i = s.index(BEGIN)
        j = s.index(END, i) + len(END)
        s = s[:i] + BLOCK + s[j:]
    else:
        s = s.rstrip("\n") + "\n" + BLOCK + "\n"
    open(PAGE, "w", encoding="utf-8").write(s)
    print("champion and challenger notes")


if __name__ == "__main__":
    main()
