#!/usr/bin/env python3
"""Stock names colored by the setup combination of the setup day, in both holdings setup tabs (9 Dec 2026).

In "Setups: ±20% in 2 months" and "Setups: ±10% in 1 month" (Rise setups, Fall patterns and Finished setups tables) a row's stock name
is colored by the historical goal-hit rate of the best combination of setups (fall rules) it met in full on its setup day:
  * the combinations and their rates: data/setups_study(_m1).json "combos" (scripts/setups_study.py: every setup, pair and trio present
    on the same day, counted like the study, kept from 25 cases; the same for the six fall rules against the fall goal);
  * a row gets the combinations whose setups (rules) were all met on its setup day (its "met_sd" from holdings_setups.py, otherwise
    its setups that matched that day), the one with the highest rate (hits / cases, unrounded);
  * rise: 70% or more bold green, 65% to under 70% green, 60% to under 65% bold blue, 55% to under 60% blue, under 55% unchanged;
    fall: 70% or more bold red, 65% to under 70% red, 60% to under 65% bold orange, 50% to under 60% orange, under 50% unchanged
    (second version, 9 Dec 2026; the first had three levels from 60% on both sides);
  * a colored name's tooltip gives the combination, its rate, cases, stocks and opposite-move rate;
  * a note under each table gives the legend and the caveats, worked out from the same data (and, under Finished setups, how the
    colored rows did).
Running it again changes nothing.
"""
import sys

PATH = "index.html"
MARK = "<!-- BEGIN setup-combination colors (patch_combo_colors.py) -->"
END = "<!-- END setup-combination colors -->"

HELPERS = MARK + """
<style>
  /* stock names colored by the setup combination of the setup day (scripts/patch_combo_colors.py) */
  :root { --cmb-g: #286f45; --cmb-b: #2f63a8; --cmb-r: #b6382c; --cmb-o: #a24f0c; }
  @media (prefers-color-scheme: dark) { :root { --cmb-g: #5cc189; --cmb-b: #7aa9e6; --cmb-r: #ee7d6f; --cmb-o: #e6a15e; } }
  td.nm .cmb-rise4, td.nm .cmb-rise3, .cmb-note .cmb-k.r4, .cmb-note .cmb-k.r3 { color: var(--cmb-g); }
  td.nm .cmb-rise2, td.nm .cmb-rise1, .cmb-note .cmb-k.r2, .cmb-note .cmb-k.r1 { color: var(--cmb-b); }
  td.nm .cmb-fall4, td.nm .cmb-fall3, .cmb-note .cmb-k.f4, .cmb-note .cmb-k.f3 { color: var(--cmb-r); }
  td.nm .cmb-fall2, td.nm .cmb-fall1, .cmb-note .cmb-k.f2, .cmb-note .cmb-k.f1 { color: var(--cmb-o); }
  td.nm :is(.cmb-rise4, .cmb-rise2, .cmb-fall4, .cmb-fall2), .cmb-note .cmb-k:is(.r4, .r2, .f4, .f2) { font-weight: 700; }
  .cmb-note .cmb-k:is(.r3, .r1, .f3, .f1) { font-weight: 400; }
</style>
<script>
(() => {
  // shared by both holdings setup tabs: the color of a row's stock name from the best setup combination of its setup day
  // 4: bold green / bold red, 3: green / red, 2: bold blue / bold orange, 1: blue / orange
  const LV = { rise: [[0.70, 4], [0.65, 3], [0.60, 2], [0.55, 1]], fall: [[0.70, 4], [0.65, 3], [0.60, 2], [0.50, 1]] };
  const level = (p, side) => { for (const [t, l] of LV[side === 'fall' ? 'fall' : 'rise']) if (p >= t) return l; return 0; };
  const KEYS = { rise: [['r4', 'bold green', '70% or more'], ['r3', 'green', '65% to under 70%'], ['r2', 'bold blue', '60% to under 65%'], ['r1', 'blue', '55% to under 60%']],
                 fall: [['f4', 'bold red', '70% or more'], ['f3', 'red', '65% to under 70%'], ['f2', 'bold orange', '60% to under 65%'], ['f1', 'orange', '50% to under 60%']] };
  const FLOOR = { rise: '55%', fall: '50%' };
  const rate = (x) => x.hits / x.n;                       // unrounded: 17 of 26 = 65.4% counts as 65% or more
  const pc = (v) => Math.round(v * 100) + '%';
  const DEEP = ['oversold', 'wash_turn', 'deep_dry', 'deep_vol', 'wash_bounce', 'os60', 'os_hv', 'f_wash'];
  // the setups (fall rules) met in full on the row's setup day
  const fullSet = (row, side) => {
    if (row.met_sd) return Object.keys(row.met_sd).filter((k) => row.met_sd[k][1] > 0 && row.met_sd[k][0] === row.met_sd[k][1]);
    return ((side === 'rise' ? row.setups : row.rules) || []).filter((x) => (x.days || []).indexOf(row.setup_day) >= 0).map((x) => x.setup || x.rule);
  };
  const best = (row, side, su) => {
    const C = su && su.combos; if (!C || !row || !row.setup_day) return null;
    const have = new Set(fullSet(row, side));
    let b = null;
    (C[side === 'rise' ? 'rise' : 'fall'] || []).forEach((x) => {
      if (x.k.every((k) => have.has(k)) && (!b || rate(x) > rate(b) || (rate(x) === rate(b) && x.n > b.n))) b = x;
    });
    return b;
  };
  const mv = (su) => Math.round(((su.combos && su.combos.move) || su.rise || 0.2) * 100) + '%';
  const days = (su) => (su.combos && su.combos.gap) || su.horizon || 42;
  const cname = (x, su) => x.k.map((k) => (su.combos.names || {})[k] || k).join(' + ');
  const tip = (x, side, su) => cname(x, su) + ': ' + (side === 'rise' ? 'reached +' + mv(su) : 'fell ' + mv(su)) + ' in ' + pc(rate(x)) + ' of ' + x.n + ' past cases (' + x.stocks + ' stocks); ' +
    (side === 'rise' ? 'fell ' : 'rose ') + mv(su) + ' instead in ' + pc(x.opp) + '.';
  // 95% range of a rate from n cases (Wilson)
  const wilson = (h, n) => { const z = 1.96, p = h / n, d = 1 + z * z / n, c = (p + z * z / (2 * n)) / d, w = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d; return [c - w, c + w]; };
  const el = (tag, cls, txt) => { const x = document.createElement(tag); if (cls) x.className = cls; if (txt != null) x.textContent = txt; return x; };
  const key = (cls, txt) => el('span', 'cmb-k ' + cls, txt);
  // the legend and the caveats of one side, as nodes
  const keyList = (side) => { const out = []; KEYS[side].forEach(([c, nm, rg], i) => { out.push(key(c, nm), ' ' + rg + (i < 3 ? ', ' : '')); }); return out; };
  const legend = (side, su) => {
    const C = su.combos, g = side === 'rise' ? '+' + mv(su) : 'a fall of ' + mv(su), list = C[side] || [];
    const on = list.filter((x) => level(rate(x), side) > 0);
    const out = ['Stock name colors: the historical rate of ' + g + ' within ' + days(su) + ' trading days of the best combination of ' + (side === 'rise' ? 'setups' : 'fall rules') +
      ' the row met in full on its setup day (one, two or three on the same day; from the monthly study, combinations with at least ' + C.min_cases + ' past cases): '].concat(keyList(side), ['; no color under ' + FLOOR[side] + '. ']);
    if (!on.length) {
      const b = list[0];
      out.push('No combination reaches ' + FLOOR[side] + ' in the latest study' + (b ? ' (best: ' + cname(b, su) + ', ' + pc(rate(b)) + ' of ' + b.n + ' cases)' : '') + ', so no names are colored here; the colors switch on by themselves if a later monthly study finds one.');
      return out;
    }
    out.push('Hover a colored name for its combination and cases. ');
    const cases = on.reduce((a, x) => a + x.n, 0);
    const late = on.map((x) => Object.entries(x.months).filter(([m]) => m >= '2024-07').reduce((s, [, v]) => s + v[0], 0));
    const lateTxt = Math.min(...late) === Math.max(...late) ? String(Math.min(...late)) : Math.min(...late) + ' to ' + Math.max(...late);
    const top = on.slice().sort((a, b) => rate(b) - rate(a) || b.n - a.n)[0], ci = wilson(top.hits, top.n);
    const small = 'the samples are small (' + Math.min(...on.map((x) => x.n)) + ' to ' + Math.max(...on.map((x) => x.n)) + ' cases each: ' + pc(rate(top)) + ' of ' + top.n +
      ' could be anywhere from about ' + pc(ci[0]) + ' to ' + pc(ci[1]) + ')';
    if (side === 'rise') {
      const deep = on.filter((x) => x.k.every((k) => DEEP.indexOf(k) >= 0)).length;
      const inP = on.reduce((a, x) => a + Object.entries(x.months).filter(([m]) => (m >= '2022-06' && m <= '2022-10') || m === '2025-04').reduce((s, [, v]) => s + v[0], 0), 0);
      out.push('Caveats: ' + (deep === on.length ? 'these are ' : (on.length - deep) + ' of the ' + on.length + ' combinations aside, these are ') +
        'deep-fall or washout setups that fire after market-wide sell-offs and win when the market rebounds; ' + pc(inP / cases) +
        ' of their cases come from June–October 2022 and April 2025; ' + small + '; and only ' + lateTxt + ' cases of each are from July 2024 or later. A past rate, not a forecast.');
    } else {
      const mo = {};
      on.forEach((x) => Object.entries(x.months).forEach(([m, v]) => { mo[m] = (mo[m] || 0) + v[0]; }));
      const busy = Object.entries(mo).sort((a, b) => b[1] - a[1]).slice(0, 3);
      const opp = on.map((x) => x.opp);
      out.push('Caveats: these rules catch weak or stretched stocks that often move sharply both ways: their cases rose ' + mv(su) + ' instead in ' +
        (Math.min(...opp) === Math.max(...opp) ? pc(opp[0]) : pc(Math.min(...opp)) + ' to ' + pc(Math.max(...opp))) + '; ' + pc(busy.reduce((a, [, n]) => a + n, 0) / cases) +
        ' of their cases come from their three busiest months (' + busy.map(([m]) => m).join(', ') + '); ' + small + '; and only ' + lateTxt + ' cases of each are from July 2024 or later. A past rate, not a forecast.');
    }
    return out;
  };
  window.COMBX = {
    best, level, rate, tip,
    // color the name element of a table row (rise, fall or finished) by its setup-day combination
    paint: (nameEl, row, side, su) => {
      if (!nameEl || !su) return;
      const x = best(row, side, su); if (!x) return;
      const l = level(rate(x), side); if (!l) return;
      nameEl.classList.add('cmb-' + side + l);
      nameEl.title = tip(x, side, su);
    },
    // the notes under the three tables of one tab (pre: 'hsx' or 'hsm'); H: that tab's state (study, finished rows)
    notes: (pre, H) => {
      const su = H && H.su; if (!su || !su.combos) return;
      const set = (id, nodes) => { const p = document.getElementById(id); if (p) p.replaceChildren(...nodes); };
      set(pre + '-up-cmb', legend('rise', su));
      set(pre + '-fall-cmb', legend('fall', su));
      // finished rows: how the colored ones did
      const done = (H.dd && H.dd.done) || [], by = {};
      done.forEach((r) => {
        const x = best(r, r.side, su), l = x ? level(rate(x), r.side) : 0; if (!l) return;
        const k = (r.side === 'rise' ? 'r' : 'f') + l, o = r.outcome || {};
        by[k] = by[k] || [0, 0]; by[k][0] += 1; if (o.achieved) by[k][1] += 1;
      });
      const NM = {}; ['rise', 'fall'].forEach((sd) => KEYS[sd].forEach(([c, nm]) => { NM[c] = nm; }));
      const nodes = ['Stock names are colored as in the Rise setups and Fall patterns tabs, by the best combination of setups (fall rules) the row met in full on its setup day. Rise, the share of past cases that reached +' + mv(su) + ': ']
        .concat(keyList('rise'), ['. Fall, the share that fell ' + mv(su) + ': '], keyList('fall'), ['. See the notes there for the caveats. ']);
      const ks = Object.keys(NM).filter((k) => by[k]);
      if (!ks.length) nodes.push('None of the rows here has a colored name.');
      else {
        nodes.push('How the colored rows here did: ');
        ks.forEach((k, i) => { nodes.push(key(k, NM[k]), ' ' + by[k][1] + ' of ' + by[k][0] + ' reached ' + (k[0] === 'r' ? 'the goal' : 'the fall') + (i < ks.length - 1 ? '; ' : '.')); });
      }
      set(pre + '-dn-cmb', nodes);
    },
  };
})();
</script>
""" + END

LINE = """      if (typeof openChart === 'function') { const b = el('button', 'chart-link', r.name); b.type = 'button'; b.addEventListener('click', (e) => { e.stopPropagation(); openChart(r.sym, r.name); }); c.appendChild(b); } else c.appendChild(el('span', null, r.name));
"""
EDITS = [
    # the name's color (count 2: the 2-month and 1-month copies of nameTd); only table rows have a setup day
    (LINE, LINE + """      if (side && r.setup_day && window.COMBX) COMBX.paint(c.firstChild, r, side, HX.su);   // colored by the setup combination of the setup day (scripts/patch_combo_colors.py)
""", 2),
]
for pre in ("hsx", "hsm"):
    for t in ("up", "fall", "dn"):
        EDITS.append(('<p class="hs-note" id="%s-%s-empty" hidden></p>' % (pre, t),
                      '<p class="hs-note" id="%s-%s-empty" hidden></p>\n    <p class="hs-note cmb-note" id="%s-%s-cmb"></p>' % (pre, t, pre, t), 1))
    EDITS.append(("      $('%s-up-check').textContent = fcCheck(st);\n" % pre,
                  "      $('%s-up-check').textContent = fcCheck(st);\n      if (window.COMBX) COMBX.notes('%s', HX);   // name colors: legend and caveats (scripts/patch_combo_colors.py)\n" % (pre, pre), 1))


def main():
    s = open(PATH, encoding="utf-8").read()
    for old, new, cnt in EDITS:
        if s.count(new) == cnt:
            continue
        if s.count(old) != cnt:
            sys.exit("combination colors: expected %d of %r, found %d" % (cnt, old[:100], s.count(old)))
        s = s.replace(old, new)
    if MARK in s:      # replace the helpers in place
        i = s.index(MARK)
        j = s.index(END, i) + len(END)
        s = s[:i] + HELPERS + s[j:]
    else:
        s = s.rstrip("\n") + "\n" + HELPERS + "\n"
    open(PATH, "w", encoding="utf-8").write(s)
    print("stock names colored by the setup combination of the setup day, in both holdings setup tabs")


if __name__ == "__main__":
    main()
