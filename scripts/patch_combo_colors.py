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
  * live (third version, 9 Dec 2026): a row in the Rise setups / Fall patterns tables, a near-match row and a stock in the "Matching now"
    boxes is also colored by the best combination it meets in full now: TradingView's newer daily bar from the live setup matching
    (re-checked every minute, so the color changes within a minute of a match), otherwise the latest close; a table row takes the higher
    of its setup-day and its current color, and without a color of its own side the other side's (a holding is listed in one table only).
    Finished rows keep their setup-day color (the record);
  * a colored name's tooltip gives the combination, its rate, cases, stocks and opposite-move rate (setup day and/or now);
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
  :is(td.nm, td.lv-stock) :is(.cmb-rise4, .cmb-rise3), .cmb-note .cmb-k.r4, .cmb-note .cmb-k.r3 { color: var(--cmb-g); }
  :is(td.nm, td.lv-stock) :is(.cmb-rise2, .cmb-rise1), .cmb-note .cmb-k.r2, .cmb-note .cmb-k.r1 { color: var(--cmb-b); }
  :is(td.nm, td.lv-stock) :is(.cmb-fall4, .cmb-fall3), .cmb-note .cmb-k.f4, .cmb-note .cmb-k.f3 { color: var(--cmb-r); }
  :is(td.nm, td.lv-stock) :is(.cmb-fall2, .cmb-fall1), .cmb-note .cmb-k.f2, .cmb-note .cmb-k.f1 { color: var(--cmb-o); }
  td.nm :is(.cmb-rise4, .cmb-rise2, .cmb-fall4, .cmb-fall2), .cmb-note .cmb-k:is(.r4, .r2, .f4, .f2) { font-weight: 700; }
  .lv-box td.lv-stock .chart-link:is(.cmb-rise4, .cmb-rise2, .cmb-fall4, .cmb-fall2) { font-weight: 800; }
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
  const isFall = (k) => k.indexOf('f_') === 0;
  const day = (d) => { try { return new Date(d + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }); } catch (e) { return d; } };
  // the setups (fall rules) met in full now: TradingView's newer daily bar (live setup matching), otherwise the latest close of the rebuild
  const nowSet = (sym, side, st) => {
    const L = window.__liveSetups && sym ? window.__liveSetups.now(sym) : null;
    if (L && L.n && L.match) return { keys: Object.keys(L.match).filter((k) => L.match[k] && isFall(k) === (side === 'fall')), live: true, final: !!L.final, date: L.date };
    const m = st ? (side === 'rise' ? st.met_up : st.met_fall) : null;
    if (m) return { keys: Object.keys(m).filter((k) => m[k][1] > 0 && m[k][0] === m[k][1]), live: false, final: true, date: st.last_date };
    return null;
  };
  const bestIn = (have, side, su) => {
    const C = su && su.combos; if (!C) return null;
    let b = null;
    (C[side === 'rise' ? 'rise' : 'fall'] || []).forEach((x) => {
      if (x.k.every((k) => have.has(k)) && (!b || rate(x) > rate(b) || (rate(x) === rate(b) && x.n > b.n))) b = x;
    });
    return b;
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
      ' the stock meets in full (one, two or three on the same day; from the monthly study, combinations with at least ' + C.min_cases + ' past cases), on the row’s setup day or now, whichever is higher; now is TradingView’s newer daily bar, re-checked every minute (otherwise the latest close), so a color can appear during the day: '].concat(keyList(side), ['; no color under ' + FLOOR[side] + '. A name with no color from ' + (side === 'rise' ? 'the setups' : 'the fall rules') + ' takes the ' + (side === 'rise' ? 'fall colors (red or orange)' : 'rise colors (green or blue)') + ' when the stock meets a colored ' + (side === 'rise' ? 'fall-rule' : 'setup') + ' combination. The “Matching now” box below is colored the same way. ']);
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
    // color a stock's name: a table row by the higher of its setup-day and its current combination, a finished row by its setup day
    // only, a near-match row or a "Matching now" stock (row null, sym given) by its current one; st: the stock's entry in "stocks".
    // A row with no color of its own side takes the other side's color when the stock meets a colored combination there (now, or on
    // the setup day of its row in the other table, which is not shown because a holding is listed in one table only).
    paint: (nameEl, row, side, su, st, sym) => {
      if (!nameEl || !su || !su.combos) return;
      sym = sym || (row && row.sym);
      const done = !!(row && row.moved);
      const colorOf = (r, sd) => {
        const A = r && r.setup_day ? best(r, sd, su) : null;
        let N = null;
        if (!done) {
          const ns = nowSet(sym, sd, st), x = ns ? bestIn(new Set(ns.keys), sd, su) : null;
          if (x) N = Object.assign({ x }, ns);
        }
        const la = A ? level(rate(A), sd) : 0, ln = N ? level(rate(N.x), sd) : 0;
        return { A, N, la, ln, l: Math.max(la, ln), r, sd };
      };
      let R = colorOf(row, side);
      if (!R.l && !done && row !== null) {
        const o = colorOf(row && row._other, side === 'rise' ? 'fall' : 'rise');
        if (o.l) R = o;
      }
      if (!R.l) return;
      nameEl.classList.add('cmb-' + R.sd + R.l);
      const lines = [];
      if (R.sd !== side) lines.push('Colored by its ' + (R.sd === 'rise' ? 'rise setups (green or blue)' : 'fall rules (red or orange)') + ', not by this table’s ' + (side === 'rise' ? 'rise setups' : 'fall rules') + ':');
      if (R.la) lines.push('Setup day (' + day(R.r.setup_day) + (R.sd !== side ? ', ' + (R.sd === 'rise' ? 'its row in Rise setups' : 'its row in Fall patterns') : '') + '): ' + tip(R.A, R.sd, su));
      if (R.ln) lines.push('Now (' + (R.N.live ? (R.N.final ? 'the close of ' + day(R.N.date) + ', TradingView' : 'today’s price so far, ' + day(R.N.date) + ', TradingView, re-checked every minute; the close decides') : 'the latest close, ' + day(R.N.date)) + '): ' + tip(R.N.x, R.sd, su));
      if (R.la && R.ln) lines.push('The color follows the higher of the two.');
      nameEl.title = lines.join('\\n');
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
      const nodes = ['Stock names are colored as in the Rise setups and Fall patterns tabs, by the best combination of setups (fall rules) the row met in full on its setup day only (the record, not today’s readings). Rise, the share of past cases that reached +' + mv(su) + ': ']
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
PAINT_V1 = """      if (side && r.setup_day && window.COMBX) COMBX.paint(c.firstChild, r, side, HX.su);   // colored by the setup combination of the setup day (scripts/patch_combo_colors.py)
"""
PAINT_V2 = """      if (side && window.COMBX) COMBX.paint(c.firstChild, r, side, HX.su, (HX.d && (HX.d.stocks || []).find((x) => x.sym === r.sym)) || null);   // colored by the setup combination of the setup day or of now (scripts/patch_combo_colors.py)
"""
BOXC = """          if (sc.who === 'holdings' && window.CONDN) { const cn = CONDN.el(s, sc.side, null, (k) => NAMES[sc.side][k] || k, null); if (cn) c0.appendChild(cn); }   // scripts/patch_conds_count.py
"""
# ([earlier forms], new, expected count)
EDITS = [
    # the name's color (count 2: the 2-month and 1-month copies of nameTd)
    ([LINE, LINE + PAINT_V1], LINE + PAINT_V2, 2),
    # the "Matching now" boxes of the holdings tabs: colored by the current combination
    ([BOXC], BOXC + """          if (sc.who === 'holdings' && window.COMBX) COMBX.paint(p.firstChild, null, sc.side, ((sc.id.indexOf('lv-hx') === 0 ? window.__hsx : window.__hsm) || {}).su, null, s);   // scripts/patch_combo_colors.py
""", 1),
]
for pre in ("hsx", "hsm"):
    for t in ("up", "fall", "dn"):
        EDITS.append((['<p class="hs-note" id="%s-%s-empty" hidden></p>' % (pre, t)],
                      '<p class="hs-note" id="%s-%s-empty" hidden></p>\n    <p class="hs-note cmb-note" id="%s-%s-cmb"></p>' % (pre, t, pre, t), 1))
    EDITS.append((["      $('%s-up-check').textContent = fcCheck(st);\n" % pre],
                  "      $('%s-up-check').textContent = fcCheck(st);\n      if (window.COMBX) COMBX.notes('%s', HX);   // name colors: legend and caveats (scripts/patch_combo_colors.py)\n" % (pre, pre), 1))


def main():
    s = open(PATH, encoding="utf-8").read()
    for olds, new, cnt in EDITS:
        if s.count(new) == cnt:
            continue
        old = next((o for o in reversed(olds) if s.count(o) == cnt), None)   # the newest earlier form first
        if old is None:
            sys.exit("combination colors: expected %d of %r" % (cnt, olds[0][:100]))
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
