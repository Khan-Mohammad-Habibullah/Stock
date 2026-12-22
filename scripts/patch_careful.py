#!/usr/bin/env python3
"""index.html: the price-based status and the "Careful picks" list in every Setups tab (My holdings and Strategy, all five goals), 22 Dec 2026.
Background: claude/careful-picks-2026-12-22.md and claude/matching-longer-2026-12-15.md in the project; the rules are in scripts/careful.py.

  1. Status: "No longer matching" becomes "Holding" (rise: the price at or above the setup-day close; fall: at or below it) or "Below
     setup-day close" / "Above setup-day close", after Reached / Fell, Below / Above invalidation and Still matching (with the chance-now rule)
     as before. The same rule as the daily rebuild (scripts/holdings_setups.py) on the live price. Its tooltip gives the goal's success and
     reversal rates of past cases holding against not holding on trading day 2, 5 and (2-month goal only) 10 (holdings_study holding).
     Colours stay as they were (grey).
  2. "Careful picks" at the top of each Setups tab: the rise rows that pass all six checks (scripts/careful.py), Very strong first, with the
     monthly walk-forward check of the rules under it (holdings_study careful) and the list's own live record (data/careful_picks*.json).
     The list is shown for a goal only where the check found it better than the goal's Strong-or-better rate with at least 20 cases.

Each holdings module (scripts/patch_holdings_setups.py and its copies) and each Table C module (Tables C to G) gets the same small changes;
run it after scripts/patch_goal_tabs.py, scripts/patch_both_tabs.py, scripts/patch_all_tabs.py and scripts/patch_setup_menu.py.
Running it again changes nothing.
"""
import re

PAGE = "index.html"
N_MOD = 5      # five holdings modules and five Table C modules

# ---------------------------------------------------------------- the holdings modules
H_HELPERS_AT = "    const liveChip = (r, side) => {\n"
H_HELPERS = """    // "Holding" / "Below (Above) setup-day close" instead of "No longer matching" (scripts/patch_careful.py): the price against the setup-day close
    const holdKey = (r, side) => { const p = nowPx(r); return p == null || r.setup_close == null ? null : side === 'rise' ? (p >= r.setup_close ? 'holding' : 'below_sd') : (p <= r.setup_close ? 'holding' : 'above_sd'); };
    const holdChip = (r, side, L, days) => {
      const k = holdKey(r, side), lv = L && !L.final ? ' · live' : '', what = side === 'rise' ? 'setup' : 'fall setup', when = L ? liveWhen(L) : 'The latest close';
      const dl = ' The row stays in the table until its deadline (' + days + ' trading days after the setup day), then moves to the Finished setups tab.';
      if (!k) return chip('No longer matching' + lv, 'n', when + ' no longer meets every condition of any listed ' + what + '.' + dl);
      const t = k === 'holding' ? 'Holding' : k === 'below_sd' ? 'Below setup-day close' : 'Above setup-day close';
      return chip(t + lv, 'n', when + ' no longer meets every condition of any listed ' + what + ', and the price (' + px(nowPx(r), r.cur) + ') is ' +
        (k === 'holding' ? (side === 'rise' ? 'at or above' : 'at or below') : (side === 'rise' ? 'below' : 'above')) + ' the setup-day close (' + px(r.setup_close, r.cur) + ').' + dl +
        (window.CAREX ? CAREX.holdTip(HX.st, side, k, goal(side)) : ''));
    };
"""
DL = r"the row stays in the table until its deadline \((\d+) trading days after the setup day\), then moves to the Finished setups tab\."
H_GONE_A = re.compile(r": chip\('No longer matching', cls, 'The latest close no longer meets every condition; " + DL + r"'\);")
H_GONE_A_NEW = r": holdChip(r, side, null, \1);"
H_GONE_B = re.compile(r": chip\('No longer matching' \+ \(L\.final \? '' : ' · live'\), cls, liveWhen\(L\) \+ ' no longer meets every condition of any listed ' \+ what \+ '; " + DL + r"'\);")
H_GONE_B_NEW = r": holdChip(r, side, L, \1);"
H_KEY_AT = "    const upStatus = (r) => {\n"
H_KEY = """    // the status of a rise row as a key (Careful picks, scripts/patch_careful.py): the same order as upStatus
    const upKey = (r) => {
      const p = nowPx(r);
      if (r.status === 'reached' || (r.target != null && (p >= r.target || liveHi(r) >= r.target))) return 'reached';
      if (r.levels.invalid != null && p < r.levels.invalid) return 'below';
      if (liveStill(r, 'rise') || (!liveFull(r, 'rise') && stillBy(r, 'rise'))) return 'still';
      return holdKey(r, 'rise') || 'gone';
    };
"""
H_API_AT = "      upStatus: (r) => upStatus(r),\n"
H_API = ("      statusKey: (r) => upKey(r), neRow: (r, kind) => neRow(r, kind), daysLeft: (r) => daysLeft(r), study: () => HX.st, data: () => HX.d, goalTxt: (side) => goal(side),\n"
         "      pxTxt: (v, cur) => px(v, cur), dTxt: (d, y) => dT(d, y),   // Careful picks (scripts/patch_careful.py)\n")
H_ST_RISE = re.compile(r"(const ST_TXT = \{ rise: \{ reached: '[^']*', below: 'below its invalidation level', still: 'still matching', gone: 'no longer matching')( \},)")
H_ST_RISE_ADD = ", holding: 'holding at or above its setup-day close', below_sd: 'below its setup-day close'"
H_ST_FALL = re.compile(r"(fall: \{ fell: '[^']*', above: 'above its invalidation level', still: 'still matching', gone: 'no longer matching')( \} \};)")
H_ST_FALL_ADD = ", holding: 'holding at or below its setup-day close', above_sd: 'above its setup-day close'"
END_ADD = "holding: 'Holding', below_sd: 'Below setup-day close', above_sd: 'Above setup-day close', "
H_END = re.compile(r"(const END_TXT = \{ reached: 'Reached [^']*', below: 'Below invalidation', still: 'Still matching', gone: 'No longer matching', )(fell: )")

# ---------------------------------------------------------------- the Table C modules (Tables C to G)
S_GONE = "      return { r: 3, t: 'No longer matching' + lv, cls: 'n', tip: lat + ' no longer meets every condition of any listed setup. The row stays in the table until its deadline.' };\n"
S_GONE_NEW = """      { const hk = p == null || c.stock_entry_close == null ? null : p >= c.stock_entry_close ? 'holding' : 'below_sd';   // instead of "No longer matching" (scripts/patch_careful.py)
        if (hk) return { r: 3, k: hk, t: (hk === 'holding' ? 'Holding' : 'Below setup-day close') + lv, cls: 'n', tip: lat + ' no longer meets every condition of any listed setup, and the price (' + pxTxt(p, c.cur) + ') is ' +
          (hk === 'holding' ? 'at or above' : 'below') + ' the setup-day close (' + pxTxt(c.stock_entry_close, c.cur) + '). The row stays in the table until its deadline.' +
          (window.CAREX ? CAREX.holdTip(CAREX.studyOf(SU), 'rise', hk, '+' + Math.round((c.target / c.stock_entry_close - 1) * 100) + '%') : '') }; }
      return { r: 3, t: 'No longer matching' + lv, cls: 'n', tip: lat + ' no longer meets every condition of any listed setup. The row stays in the table until its deadline.' };
"""
S_API_AT = "      status: (g) => curStatusC(g), tag: (g) => sigTagC(g), chance: (g) => sigValC(g), px: (g) => px(g), since: (g) => sinceC(g),\n"
S_API = ("      statusKey: (g) => { const x = curStatusC(g); return x.k || ['reached', 'below', 'still', 'gone', 'short'][x.r]; }, sig: (g) => sigC(g), noEdge: (k) => noEdge(k),\n"
         "      pxTxt: (v, cur) => pxTxt(v, cur), dTxt: (d) => dTxt(d), mod: () => SU,   // Careful picks (scripts/patch_careful.py)\n")
# the finished setups of Tables C to G (one module for all five) and "Setups: in all"
F_END = "    const END_TXT = { reached: 'Reached ' + GT, below: 'Below invalidation', still: 'Still matching', gone: 'No longer matching' };\n"
F_END_NEW = "    const END_TXT = { reached: 'Reached ' + GT, below: 'Below invalidation', still: 'Still matching', gone: 'No longer matching', holding: 'Holding', below_sd: 'Below setup-day close' };\n"
A_END = "below: 'Below invalidation', above: 'Above invalidation', still: 'Still matching', gone: 'No longer matching' });"
A_END_NEW = "below: 'Below invalidation', above: 'Above invalidation', still: 'Still matching', gone: 'No longer matching', holding: 'Holding', below_sd: 'Below setup-day close', above_sd: 'Above setup-day close' });"

# ---------------------------------------------------------------- styles and the shared block
CSS_AFTER = "  .pane[hidden] { display: none; }\n"
CSS_MARK, CSS_END = "  /* Careful picks (scripts/patch_careful.py) */\n", "  /* end Careful picks */\n"
CSS = CSS_MARK + """  .cp-card h2 { margin-bottom: 4px; }
  .cp-card table.hold th { padding: 8px; }
  .cp-card table.hold td { vertical-align: top; }
  .cp-card table.hold td.cp-set { min-width: 14rem; white-space: normal; }
  .cp-card table.hold td.cp-stock { min-width: 9rem; white-space: normal; }
  .cp-card .cp-empty { font-weight: 600; margin: 6px 0; }
  .cp-card .cp-steps { margin: 2px 0 0 1.1rem; padding: 0; }
  .cp-card .cp-steps li { margin: 1px 0; }
""" + CSS_END
JS_BEFORE = "<script>\n  // ---------- two pages: My holdings and Strategy ----------\n"
J_BEGIN, J_END = "<script>\n  // BEGIN Careful picks (scripts/patch_careful.py)", "  // END Careful picks\n</script>\n"
JS = J_BEGIN + r"""
  (function () {
    'use strict';
    const GOALS = {
      m2: { sfx: '', up: '+20%', rev: '10%', days: 42, h: '__hsx', s: '__su', hp: 'sub-setups2', sp: 'sub-strategy-setups2', tab: 'Table C' },
      m1: { sfx: '_m1', up: '+10%', rev: '5%', days: 21, h: '__hsm', s: '__sd', hp: 'sub-setups1', sp: 'sub-strategy-setups1', tab: 'Table D' },
      w2: { sfx: '_w2', up: '+10%', rev: '5%', days: 10, h: '__hw2', s: '__se', hp: 'sub-setupsw2', sp: 'sub-strategy-setupsw2', tab: 'Table E' },
      w1: { sfx: '_w1', up: '+10%', rev: '5%', days: 5, h: '__hw1', s: '__sf', hp: 'sub-setupsw1', sp: 'sub-strategy-setupsw1', tab: 'Table F' },
      w1s: { sfx: '_w1s', up: '+5%', rev: '2.5%', days: 5, h: '__hw1s', s: '__sg', hp: 'sub-setupsw1s', sp: 'sub-strategy-setupsw1s', tab: 'Table G' },
    };
    const VOL_CUT = 0.70, TIERS = { very_strong: 'Very strong', strong: 'Strong' };
    const ST = {}, REC = {};
    const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
    const pc = (x, d) => (x == null ? '—' : (x * 100).toFixed(d == null ? 1 : d) + '%');
    const num = (n) => (n == null ? '—' : Number(n).toLocaleString('en-GB'));
    const dTxt = (iso) => (iso ? new Date(iso.slice(0, 10) + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }) : '—');
    const today = () => { const d = new Date(); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); };
    const chip = (t, cls, tip) => { const s = el('span', 'chip ' + cls, t); if (tip) s.title = tip; return s; };
    const getJ = (u) => fetch(u + '?t=' + Math.floor(Date.now() / 60000), { cache: 'no-cache' }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    async function load() {
      await Promise.all(Object.entries(GOALS).map(async ([g, c]) => {
        const [st, rec] = await Promise.all([getJ('data/holdings_study' + c.sfx + '.json'), getJ('data/careful_picks' + c.sfx + '.json')]);
        if (st) ST[g] = st;
        if (rec) REC[g] = rec;
      }));
      draw();
    }

    // ---- the status tooltip: past cases holding against not holding (holdings_study holding, scripts/careful.py)
    function holdTip(st, side, k, goalTxt) {
      const H = st && st.holding && st.holding[side];
      if (!H || !H.by_day) return '';
      const parts = [];
      Object.entries(H.by_day).forEach(([d, b]) => {
        if (!b || !b.all) return;
        const a = b.all.holding, z = b.all.below;
        if (!a || !z || !a.n || !z.n) return;
        parts.push('trading day ' + d + ': holding ' + pc(a.hit) + ' reached ' + goalTxt + ' (reversal ' + pc(a.rev) + ', ' + num(a.n) + ' cases), ' + (side === 'rise' ? 'below' : 'above') + ' it ' + pc(z.hit) + ' (reversal ' + pc(z.rev) + ', ' + num(z.n) + ')');
      });
      if (!parts.length) return '';
      return ' Past cases of this goal (' + num(H.cases) + ' setups from ' + dTxt(st.holding.from_) + ', one per stock per window), by where they stood after the setup day: ' + parts.join('; ') +
        '. Cases that had already reached the goal by that day are left out.' + (H.by_day['5'] === null ? ' Day 5 is the deadline of this goal, so it is not counted.' : '');
    }
    const studyOf = (SU) => { const g = Object.keys(GOALS).find((k) => window[GOALS[k].s] === SU); return g ? ST[g] : null; };

    // ---- the six checks of one rise row
    const tierOf = (e) => { const t = e && (e.tag || e.unclear); return TIERS[t] ? t : null; };
    const dirOk = (e) => !!e && e.share != null && e.dir_cut != null && e.share >= e.dir_cut;
    function rowsOf(g, kind) {
      const c = GOALS[g], X = window[kind === 'h' ? c.h : c.s];
      const A = X && X.api;
      if (!A) return null;
      if (kind === 'h') {
        if (!A.ready() || !A.data()) return null;
        return A.data().up.map((r) => {
          const e = r.edge, k = A.statusKey(r), dl = A.daysLeft(r);
          const ck = { a: !A.neRow(r, 'up'), b: !!tierOf(e), c: dirOk(e), d: r.rv20 != null && r.rv20 < VOL_CUT, e: k === 'still' || k === 'holding',
                       f: k !== 'reached' && !!r.deadline && r.deadline > r.last_date && r.deadline >= today() };
          return { r, ck, tier: tierOf(e), tag: A.tag(r), p: A.chance(r), name: r.name, sub: r.sym + ' · ' + r.market, setups: r.setups.map((m) => A.setupName(m.setup)),
                   status: () => A.upStatus(r), target: r.target, cur: r.cur, px: A.px(r), deadline: r.deadline, left: dl, A };
        });
      }
      if (!X.cur || !A.cols()) return null;
      return A.rows().map((g_) => {
        const e = A.sig(g_), k = A.statusKey(g_);
        const ck = { a: g_.ms.some((m) => !A.noEdge(m.setup)), b: !!tierOf(e), c: dirOk(e), d: !!e && e.rv20 != null && e.rv20 < VOL_CUT, e: k === 'still' || k === 'holding',
                     f: k !== 'reached' && !!g_.deadline && (!g_.bar_date || g_.deadline > g_.bar_date) && g_.deadline >= today() };
        return { r: g_, ck, tier: tierOf(e), tag: A.tag(g_), p: A.chance(g_), name: g_.name, sub: g_.sym.replace(/^[A-Z_]+:/, '') + ' · ' + g_.market,
                 setups: g_.ms.map((m) => A.setupName(m.setup)), status: () => { const x = A.status(g_); return chip(x.t, x.cls, x.tip); }, target: g_.target, cur: g_.cur,
                 px: A.px(g_), deadline: g_.deadline, left: null, A };
      });
    }

    // ---- one card
    const CHECKS = 'Rise rows that pass all six checks: a) at least one of the row’s setups is not marked “no edge”; b) Strong or Very strong on the setup day; ' +
      'c) the direction check passed on the setup day (the goal’s chance clearly above the chance of the opposite move), even where the check is not used for the tags; ' +
      'd) 20-day volatility on the setup day under 70% a year; e) status Still matching or Holding; f) goal not yet reached and deadline not passed. Very strong rows first.';
    function card(g, kind) {
      const c = GOALS[g], pane = document.getElementById(kind === 'h' ? c.hp : c.sp);
      if (!pane) return;
      let box = pane.querySelector(':scope > .cp-card');
      if (!box) { box = el('section', 'hs-card cp-card'); box.id = 'cp-' + kind + '-' + g; pane.insertBefore(box, pane.firstChild); }
      const st = ST[g], C = st && st.careful, R = rowsOf(g, kind), rec = REC[g];
      const parts = [el('h2', null, 'Careful picks'), el('p', 'hs-note', CHECKS)];
      if (!C || !C.list) {
        parts.push(el('p', 'cp-empty', 'The walk-forward check of these rules has not run yet for this goal.'));
      } else if (!C.shown) {
        parts.push(el('p', 'cp-empty', 'Not enough evidence for this goal yet: ' + C.why + '.'));
      } else if (!R) {
        parts.push(el('p', 'hs-note', 'Loading…'));
      } else {
        const ok = R.filter((x) => Object.values(x.ck).every(Boolean));
        ok.sort((x, y) => (x.tier === 'very_strong' ? 0 : 1) - (y.tier === 'very_strong' ? 0 : 1) || (y.p == null ? -1 : y.p) - (x.p == null ? -1 : x.p) || x.name.localeCompare(y.name));
        if (!ok.length) {
          parts.push(el('p', 'cp-empty', 'No row passes all six checks today.'));
        } else {
          const w = el('div', 'tbl-wrap'), t = el('table', 'hold'), th = el('thead'), hr = el('tr'), tb = el('tbody');
          ['Stock', 'Setups', 'Signal strength', 'Chance now', 'Status', 'Target price', 'Deadline'].forEach((h, i) => hr.append(el('th', i === 3 || i === 5 ? 'num' : null, h)));
          th.append(hr);
          ok.forEach((x) => {
            const tr = el('tr'), s0 = el('td', 'cp-stock'), s1 = el('td', 'cp-set sm'), s2 = el('td', 'sm'), s3 = el('td', 'num'), s4 = el('td'), s5 = el('td', 'num sm'), s6 = el('td', 'sm');
            s0.append(el('b', null, x.name), el('span', 'hsx-sub', x.sub));
            x.setups.forEach((n) => s1.append(el('span', 'hsx-ml', n)));
            s2.append(x.tag ? chip(TIERS[x.tag] || x.tag, x.tag === 'very_strong' ? 'b2' : 'b1') : el('span', null, 'Normal'), el('span', 'hsx-sub', 'Setup day: ' + TIERS[x.tier]));
            s3.textContent = pc(x.p, 0);
            s4.append(x.status());
            s5.append(el('span', null, x.A.pxTxt(x.target, x.cur)), el('span', 'hsx-sub', x.px && x.target ? 'needs ' + (x.target / x.px - 1 >= 0 ? '+' : '−') + Math.abs((x.target / x.px - 1) * 100).toFixed(1) + '% from now' : ''));
            s6.append(el('span', null, dTxt(x.deadline)), el('span', 'hsx-sub', x.left == null ? '' : x.left === 0 ? 'today is the last trading day' : x.left + ' more trading day' + (x.left === 1 ? '' : 's')));
            tr.append(s0, s1, s2, s3, s4, s5, s6);
            tb.append(tr);
          });
          t.append(th, tb); w.append(t); parts.push(w);
        }
        // how many of today's rise rows pass each check in turn
        const keys = ['a', 'b', 'c', 'd', 'e', 'f'];
        const cum = keys.map((k, i) => R.filter((x) => keys.slice(0, i + 1).every((kk) => x.ck[kk])).length);
        const lab = ['check a)', 'a) and b)', 'a) to c)', 'a) to d)', 'a) to e)', 'all six'];
        parts.push(el('p', 'hs-note', 'Of the ' + R.length + ' rise row' + (R.length === 1 ? '' : 's') + ' listed today, ' + cum.map((n, i) => n + ' pass' + (n === 1 ? 'es' : '') + ' ' + lab[i]).join('; ') + '.'));
      }
      if (C && C.list) {
        const L = C.list, V = C.very_strong, B = C.strong;
        const st_ = (o) => num(o.n) + ' case' + (o.n === 1 ? '' : 's') + (o.per_year != null ? ' (' + o.per_year + ' a year)' : '') + ': ' + pc(o.hit) + ' reached ' + c.up + ', ' + pc(o.rev) + ' fell ' + c.rev + ' below the setup-day close';
        const p = el('p', 'hs-note', 'Walk-forward check of these rules (setup days from ' + dTxt(C.check_from) + ' to ' + dTxt(C.check_to) + ', each quarter’s model fitted only on data known before it, the same check as the tags; checks a) to d) on the setup day, where e) and f) always hold; one case per stock per ' + c.days + '-trading-day window): the list ' + st_(L) +
          '. Very strong only: ' + st_(V) + '. For comparison, Strong or Very strong alone: ' + st_(B) + '. ' + (C.shown ? 'The list is shown because its success rate is higher than the Strong-or-better rate, with at least ' + C.min_cases + ' cases.' : 'The list is shown only when its success rate is higher than the Strong-or-better rate, with at least ' + C.min_cases + ' cases.') +
          ' Few cases, and they come in clusters, so read these rates as rough. Checked again with each monthly study' + (st.careful_built || st.built ? ' (last ' + dTxt((st.careful_built || st.built).slice(0, 10)) + ')' : '') + '.');
        parts.push(p);
        if (C.steps && C.steps.length) {
          const u = el('ul', 'hs-note cp-steps');
          C.steps.forEach((s) => u.append(el('li', null, s.label.replace(/^\+ /, '+ ') + ': ' + num(s.n) + ' cases, ' + pc(s.hit) + ' reached ' + c.up + ', reversal ' + pc(s.rev))));
          const d = el('details'), sm = el('summary', 'hs-note', 'Step by step on the check');
          d.append(sm, u); parts.push(d);
        }
      }
      const RR = rec && rec.record && rec.record[kind === 'h' ? 'holdings' : 'table'];
      if (RR && RR.all && RR.all.logged) {
        const a = RR.all;
        parts.push(el('p', 'hs-note', 'Live record of this list (every row that passed all six checks in a daily rebuild since ' + dTxt(RR.since) + ', logged once per stock and setup day, judged at its deadline): ' + num(a.logged) + ' logged, ' + num(a.judged) + ' judged' +
          (a.judged ? ', ' + num(a.hits) + ' reached ' + c.up + ' (' + pc(a.rate) + '), reversal ' + pc(a.rev) : '') + ', ' + num(a.open) + ' still open.'));
      } else if (rec) {
        parts.push(el('p', 'hs-note', 'Live record of this list: no row has passed all six checks in a daily rebuild yet (logged once per stock and setup day, judged at its deadline).'));
      }
      const tmp = document.createElement('div'); tmp.append(...parts);
      if (tmp.innerHTML !== box.innerHTML) box.replaceChildren(...tmp.childNodes);   // only when something changed, so an open tooltip or details stays
    }
    function draw() { Object.keys(GOALS).forEach((g) => { try { card(g, 'h'); } catch (e) { /* keep the page */ } try { card(g, 's'); } catch (e) { /* keep the page */ } }); }
    window.CAREX = { holdTip, studyOf, draw, st: ST, rec: REC };
    load();
    // the tables load on their own; draw again until they have, then with every live re-check and every minute
    let tries = 0;
    const boot = setInterval(() => { tries++; draw(); if (tries > 40) clearInterval(boot); }, 3000);
    setInterval(() => { if (!document.hidden) draw(); }, 60000);
    setInterval(load, 30 * 60000);
    window.addEventListener('live-setups', () => { if (!document.hidden) draw(); });
  })();
""" + J_END


def main():
    s = open(PAGE, encoding="utf-8").read()
    # holdings modules
    if "const holdChip = (r, side, L, days) => {" not in s:
        for at in (H_HELPERS_AT, H_KEY_AT, H_API_AT):
            assert s.count(at) == N_MOD, at
        s = s.replace(H_HELPERS_AT, H_HELPERS + H_HELPERS_AT).replace(H_KEY_AT, H_KEY + H_KEY_AT).replace(H_API_AT, H_API_AT + H_API)
        for pat, new, what in ((H_GONE_A, H_GONE_A_NEW, "No longer matching (latest close)"), (H_GONE_B, H_GONE_B_NEW, "No longer matching (live)"),
                               (H_ST_RISE, lambda m: m.group(1) + H_ST_RISE_ADD + m.group(2), "ST_TXT rise"),
                               (H_ST_FALL, lambda m: m.group(1) + H_ST_FALL_ADD + m.group(2), "ST_TXT fall"),
                               (H_END, lambda m: m.group(1) + END_ADD + m.group(2), "END_TXT")):
            n = len(pat.findall(s))
            assert n == N_MOD, "%s: %d found" % (what, n)
            s = pat.sub(new, s)
    # Table C modules (Tables C to G), their finished setups and "Setups: in all"
    if "// instead of \"No longer matching\" (scripts/patch_careful.py)" not in s:
        for at in (S_GONE, S_API_AT):
            assert s.count(at) == N_MOD, at[:60]
        s = s.replace(S_GONE, S_GONE_NEW).replace(S_API_AT, S_API + S_API_AT)
        assert s.count(F_END) == 1 and s.count(A_END) == 1, "END maps"
        s = s.replace(F_END, F_END_NEW).replace(A_END, A_END_NEW)
    # styles and the shared block
    if CSS_MARK in s:
        i = s.index(CSS_MARK)
        s = s[:i] + s[s.index(CSS_END, i) + len(CSS_END):]
    assert s.count(CSS_AFTER) == 1
    s = s.replace(CSS_AFTER, CSS_AFTER + CSS, 1)
    if J_BEGIN in s:
        i = s.index(J_BEGIN)
        s = s[:i] + s[s.index(J_END, i) + len(J_END) + 1:]
    assert s.count(JS_BEFORE) == 1
    s = s.replace(JS_BEFORE, JS + "\n" + JS_BEFORE, 1)
    open(PAGE, "w", encoding="utf-8").write(s)
    print("Careful picks and the price-based status in the ten setup tables")


if __name__ == "__main__":
    main()
