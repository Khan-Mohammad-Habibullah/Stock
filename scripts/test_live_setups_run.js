// Runs the cases written by scripts/test_live_setups.py through scripts/live_setups_engine.js and compares them with Python.
const fs = require('fs');
const E = require('./live_setups_engine.js');
const [inp, out] = process.argv.slice(2);
const D = JSON.parse(fs.readFileSync(inp, 'utf8'));
const NC = 262, NH = 16, NV = 60;

function windowAt(st, i) {
  const w = st.w[String(i)];
  return { d: w.d, c: st.c.slice(Math.max(0, i + 1 - NC), i + 1), h: st.h.slice(Math.max(0, i + 1 - NH), i + 1), l: st.l.slice(Math.max(0, i + 1 - NH), i + 1),
    v: st.v.slice(Math.max(0, i + 1 - NV), i + 1), e: w.e, mh1: w.mh1, fb: w.fb };
}
function barsAfter(st, i, t) {
  const out = [];
  for (let j = i + 1; j <= t; j++) out.push({ c: st.c[j], h: st.h[j], l: st.l[j], v: st.v[j] });
  return out;
}

const summary = { cases: 0, mismatched_cases: 0, by_k: {}, by_rule: {}, breadth_checked: 0, breadth_mismatch: 0, context_checked: 0, context_mismatch: 0, fired: {} };
const mismatches = [];
const built = {};   // "mk|date|k" -> list of features (for breadth)
for (const [s, t, k] of D.cases) {
  const st = D.stocks[s];
  const W = windowAt(st, t - k);
  const f = E.build(W, barsAfter(st, t - k, t));
  f.sec = st.sec;
  const ex = D.exp[s + '|' + t];
  const key = st.mk + '|' + ex.date + '|' + k;
  (built[key] = built[key] || []).push(f);
  const br = ex.breadth == null ? NaN : ex.breadth;
  const cx = ex.ctx || {}, nn = (x) => (x == null ? NaN : x);
  const R = E.rules(f, br, { br10: nn(cx.br10), mkt63: nn(cx.mkt63), med252: nn(cx.med252), sec: st.sec ? { [st.sec]: nn(cx.sec63) } : {} });
  summary.cases++;
  let bad = false;
  for (const side of ['rise', 'fall']) {
    for (const [rk, conds] of Object.entries(D.order[side])) {
      const r = R[side][rk];
      const got = [r.ok, r.met].concat(conds.map((ck) => r.conds[ck]));
      const want = ex.rules[rk];
      if (want[0]) summary.fired[rk] = (summary.fired[rk] || 0) + 1;
      if (JSON.stringify(got) !== JSON.stringify(want)) {
        bad = true;
        summary.by_rule[rk] = (summary.by_rule[rk] || 0) + 1;
        if (mismatches.length < 200) mismatches.push({ s, t, k, rule: rk, got, want, conds,
          f: { c: f.c, hh40: f.hh40, ll40: f.ll40, vr: f.vr, rsi: f.rsi, macdh: f.macdh, macdhPrev: f.macdhPrev, atr: f.atr, bbw_pct: f.bbw_pct, from52h: f.from52h, slope50: f.slope50, vs50: f.vs50, fail: f.fail, fb: f.fb } });
      }
    }
  }
  if (bad) { summary.mismatched_cases++; summary.by_k[k] = (summary.by_k[k] || 0) + 1; }
}
// breadth computed live from the appended bars of every stock in a market
const pyBreadth = {};
for (const [s, t] of D.cases) { const ex = D.exp[s + '|' + t]; pyBreadth[D.stocks[s].mk + '|' + ex.date] = ex.breadth; }
for (const [key, list] of Object.entries(built)) {
  const [mk, date] = key.split('|');
  const want = pyBreadth[mk + '|' + date];
  if (list.length < 10) continue;   // a test day that only some stocks reach (their histories end on different days)
  const got = E.breadth(list);
  summary.breadth_checked++;
  const ok = (want == null && !isFinite(got)) || (want != null && Math.abs(got - want) < 1e-12);
  if (!ok) { summary.breadth_mismatch++; if (mismatches.length < 220) mismatches.push({ breadth: key, got, want, n: list.length }); }
}
// the variants' market context computed live from the same lists: the list's average 63-day change, its median 252-day change, each sector's average
const pyCtx = {};
for (const [s, t] of D.cases) { const ex = D.exp[s + '|' + t]; const key = D.stocks[s].mk + '|' + ex.date; pyCtx[key] = pyCtx[key] || { mkt63: ex.ctx.mkt63, med252: ex.ctx.med252, sec: {} }; if (D.stocks[s].sec) pyCtx[key].sec[D.stocks[s].sec] = ex.ctx.sec63; }
const close = (a, b) => (a == null && !isFinite(b)) || (a != null && isFinite(b) && Math.abs(a - b) < 1e-9);
for (const [key, list] of Object.entries(built)) {
  const [mk, date] = key.split('|');
  const want = pyCtx[mk + '|' + date];
  if (list.length < 10 || !want) continue;
  const got = E.context(list);
  summary.context_checked++;
  const bad = [];
  if (!close(want.mkt63, got.mkt63)) bad.push(['mkt63', got.mkt63, want.mkt63]);
  if (!close(want.med252, got.med252)) bad.push(['med252', got.med252, want.med252]);
  Object.entries(want.sec).forEach(([k, v]) => { if (!close(v, got.sec[k] == null ? NaN : got.sec[k])) bad.push(['sec ' + k, got.sec[k], v]); });
  if (bad.length) { summary.context_mismatch++; if (mismatches.length < 240) mismatches.push({ context: key, bad: bad.slice(0, 4), n: list.length }); }
}
fs.writeFileSync(out, JSON.stringify({ summary, mismatches }));
