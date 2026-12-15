// Live setup matching: the board's twelve rise setups, their nine variants and six fall rules evaluated on TradingView's latest daily bars.
// The same formulas as scripts/setups_lib.py (features, SETUPS) and scripts/holdings_falls.py (FALL_RULES), applied to a stored window of
// completed bars (scripts/setups_live.py) with TradingView's newer bars appended. Embedded in index.html by scripts/patch_live_setups.py;
// tested against the Python rules by scripts/test_live_setups.py.
(function (root) {
  'use strict';
  const WASH_BELOW = 0.20, WASH_MIN = 10;

  // ---- helpers on arrays, with "back" positions: 0 = the last bar, 1 = the bar before ...
  const at = (a, b) => a[a.length - 1 - b];
  function meanBack(a, from, n) {            // mean of n values ending `from` bars back (inclusive)
    if (a.length - 1 - from - (n - 1) < 0) return NaN;
    let s = 0; for (let k = from; k < from + n; k++) s += at(a, k);
    return s / n;
  }
  function stdBack(a, from, n) {             // sample standard deviation (as pandas rolling std)
    const m = meanBack(a, from, n); if (!isFinite(m)) return NaN;
    let s = 0; for (let k = from; k < from + n; k++) s += (at(a, k) - m) ** 2;
    return Math.sqrt(s / (n - 1));
  }
  function maxBack(a, from, n) {
    if (a.length - 1 - from - (n - 1) < 0) return NaN;
    let x = -Infinity; for (let k = from; k < from + n; k++) x = Math.max(x, at(a, k));
    return x;
  }
  function minBack(a, from, n) {
    if (a.length - 1 - from - (n - 1) < 0) return NaN;
    let x = Infinity; for (let k = from; k < from + n; k++) x = Math.min(x, at(a, k));
    return x;
  }

  // ---- one more bar for the running averages (pandas ewm, adjust=False)
  function step(st, cPrev, c) {
    const d = c - cPrev, g = d > 0 ? d : 0, lo = d < 0 ? -d : 0;
    const up = st.up + (g - st.up) / 14, dn = st.dn + (lo - st.dn) / 14;
    const e12 = st.e12 + (c - st.e12) * 2 / 13, e26 = st.e26 + (c - st.e26) * 2 / 27;
    const sig = st.sig + ((e12 - e26) - st.sig) * 2 / 10;
    return { up, dn, e12, e26, sig };
  }

  // ---- the features of the last bar, after appending `nb` bars ({h, l, c, v}, oldest first) to the stored window W
  function build(W, nb) {
    const C = W.c.concat(nb.map((b) => b.c)), H = W.h.concat(nb.map((b) => b.h)), L = W.l.concat(nb.map((b) => b.l)), V = W.v.concat(nb.map((b) => b.v));
    let st = { up: W.e[0], dn: W.e[1], e12: W.e[2], e26: W.e[3], sig: W.e[4] };
    let mhPrev = W.mh1, mhLast = (st.e12 - st.e26 - st.sig) / at(W.c, 0);
    let fb = W.fb ? { lvl: W.fb[0], since: W.fb[1] } : null;
    for (let i = 0; i < nb.length; i++) {
      const upto = C.slice(0, W.c.length + i + 1);
      st = step(st, at(upto, 1), at(upto, 0));
      mhPrev = mhLast; mhLast = (st.e12 - st.e26 - st.sig) / at(upto, 0);
      const hh40 = maxBack(upto, 1, 40);
      if (at(upto, 0) > hh40) fb = { lvl: hh40, since: 0 }; else if (fb) fb = { lvl: fb.lvl, since: fb.since + 1 };
    }
    const c = at(C, 0);
    const f = { c, h: at(H, 0), l: at(L, 0), hPrev: at(H, 1), macdh: mhLast, macdhPrev: mhPrev };
    f.sma20 = meanBack(C, 0, 20); f.sma50 = meanBack(C, 0, 50); f.sma200 = meanBack(C, 0, 200);
    f.vs50 = c / f.sma50 - 1; f.vs200 = c / f.sma200 - 1;
    f.slope50 = f.sma50 / meanBack(C, 10, 50) - 1;
    const vol50 = meanBack(V, 1, 50);
    f.vol50 = vol50; f.vr = at(V, 0) / vol50; f.vdry = meanBack(V, 1, 10) / vol50;
    [20, 40, 60, 120, 252].forEach((n) => { f['hh' + n] = maxBack(C, 1, n); f['ll' + n] = minBack(C, 1, n); });
    let tr = 0, ok = true;
    for (let k = 0; k < 14; k++) {
      const hh = at(H, k), ll = at(L, k), cp = at(C, k + 1);
      if (!(isFinite(hh) && isFinite(ll) && isFinite(cp))) { ok = false; break; }
      tr += Math.max(hh - ll, Math.abs(hh - cp), Math.abs(ll - cp));
    }
    f.atr = ok ? tr / 14 / c : NaN;
    f.rsi = st.dn === 0 ? (st.up === 0 ? NaN : 100) : 100 - 100 / (1 + st.up / st.dn);
    const bbw = (from) => { const m = meanBack(C, from, 20), s = stdBack(C, from, 20); return 4 * s / m; };
    const b0 = bbw(0);
    if (C.length >= 139 && isFinite(b0)) { let below = 0; for (let k = 1; k <= 119; k++) if (bbw(k) < b0) below++; f.bbw_pct = below / 119; } else f.bbw_pct = NaN;
    f.bbw = b0;
    const n52 = Math.min(252, C.length);
    f.hi52 = n52 >= 120 ? maxBack(C, 0, n52) : NaN;
    f.from52h = c / f.hi52 - 1;
    f.l10 = minBack(L, 0, 10);
    f.l5 = minBack(L, 0, 5); f.l5p = minBack(L, 5, 5);                       // the variants' higher low (setups_lib: l5, l5p)
    f.sr63 = C.length > 63 ? c / at(C, 63) - 1 : NaN;                         // 63- and 252-session changes (the variants' market context)
    f.sr252 = C.length > 252 ? c / at(C, 252) - 1 : NaN;
    f.fail = !!(fb && fb.since >= 1 && fb.since <= 5 && c < fb.lvl);
    f.fb = fb;
    return f;
  }

  // ---- the rules (keys as in the Python files)
  const btw = (x, a, b) => x >= a && x <= b;
  const D60 = ['deep60', (d) => d.from52h <= -0.60], D40 = ['deep40', (d) => d.from52h <= -0.40];
  const MACD = ['macd', (d) => d.macdh > d.macdhPrev], UP = ['up', (d) => d.c > d.hPrev], RSI = ['rsi', (d) => btw(d.rsi, 30, 50)];
  const ATR5 = ['atr5', (d) => d.atr >= 0.05], WASH = ['wash', (d) => d.wash === true];
  // the variants' extra conditions (setups_lib.VARIANTS): a comparison with a missing number is false, as in pandas
  const MACD0 = ['macd0', (d) => d.macdh > 0], HLOW = ['hlow', (d) => d.l5 > d.l5p], MKTUP = ['mkt_up', (d) => d.breadth > d.breadth10];
  const SEC = ['sec', (d) => d.sec63 > d.mkt63], RS = ['rs12', (d) => d.sr252 > d.med252];
  const RISE = {
    base: [['brk', (d) => d.c > d.hh40], ['tight', (d) => (d.hh40 - d.ll40) / d.hh40 <= 0.20], ['vol', (d) => d.vr >= 1.5], ['t200', (d) => d.c > d.sma200], ['x50', (d) => d.sma50 > d.sma200], ['atr', (d) => d.atr >= 0.02]],
    pull: [['rise50', (d) => d.slope50 > 0.02], ['t200', (d) => d.c > d.sma200], ['near50', (d) => btw(d.vs50, -0.05, 0.01)], ['rsi', (d) => btw(d.rsi, 35, 55)], ['hi', (d) => d.from52h > -0.25], ['atr', (d) => d.atr >= 0.02]],
    squeeze: [['squeeze', (d) => d.bbw_pct <= 0.10], ['brk', (d) => d.c > d.hh20], ['vol', (d) => d.vr >= 1.0], ['t50', (d) => d.c > d.sma50], ['atr', (d) => d.atr >= 0.015]],
    oversold: [['deep', (d) => d.from52h <= -0.40], ['rsi', (d) => btw(d.rsi, 30, 50)], MACD, UP, ['vol', (d) => d.vr >= 1.0]],
    high52: [['brk', (d) => d.c > d.hh252], ['vol', (d) => d.vr >= 1.5], ['x50', (d) => d.sma50 > d.sma200]],
    wash_turn: [WASH, D60, MACD],
    deep_dry: [D60, ['quiet', (d) => d.vdry < 0.8]],
    deep_vol: [D60, ['vol', (d) => d.vr >= 1.5]],
    wash_bounce: [WASH, D40, UP],
    os60: [D60, RSI, MACD, UP],
    os_hv: [D40, RSI, MACD, UP, ATR5],
    hv_brk: [ATR5, ['brk', (d) => d.c > d.hh40], ['vol', (d) => d.vr >= 1.5]],
  };
  // the nine variants: the original's conditions, then the extra ones (keys and order as setups_lib)
  Object.assign(RISE, {
    base_sec: RISE.base.concat([SEC]), base_rs: RISE.base.concat([RS]), pull_rs: RISE.pull.concat([RS]), squeeze_rs: RISE.squeeze.concat([RS]),
    os_mt: RISE.oversold.concat([MKTUP]), os_sec: RISE.oversold.concat([SEC]),
    os_hv_m: RISE.os_hv.concat([MACD0]), os_hv_hl: RISE.os_hv.concat([HLOW]), os_hv_mt: RISE.os_hv.concat([MACD0, MKTUP]),
  });
  const FALL = {
    f_trend: [['t50', (d) => d.c < d.sma50], ['t200', (d) => d.c < d.sma200], ['macd', (d) => d.macdh < d.macdhPrev]],
    f_break: [['low40', (d) => d.c < d.ll40], ['vol', (d) => d.vr >= 1.5]],
    f_failed: [['fail', (d) => d.fail && d.vr >= 1.5], ['vol', (d) => d.vr >= 1.5]],
    f_weak: [['rsi', (d) => d.rsi < 40], ['slope', (d) => d.slope50 < 0]],
    f_stretch: [['atr5', (d) => d.atr >= 0.05], ['ext', (d) => d.vs50 > 0.25]],
    f_wash: [['wash', (d) => d.breadth < WASH_BELOW]],
  };
  // the fall variant (holdings_falls.FALL_VARIANTS): its original's conditions and the market turning down (NaN compares false, as in pandas)
  FALL.f_stretch_dn = FALL.f_stretch.concat([['mkt_dn', (d) => d.breadth < d.breadth10]]);
  function judge(set, d) {
    const out = {};
    Object.entries(set).forEach(([k, cs]) => {
      const conds = {}; let met = 0;
      cs.forEach(([ck, fn]) => { const v = !!fn(d); conds[ck] = v; if (v) met++; });
      out[k] = { ok: met === cs.length, met, n: cs.length, conds };
    });
    return out;
  }
  // breadth: share of a market's stocks closing above their own 50-day average (null when fewer than 10 have one)
  // (as setups_lib.add_washout: the count is of the market's stocks with a bar that day, the share is of those with a 50-day average)
  function breadth(list) {
    if (list.length < WASH_MIN) return NaN;
    const ok = list.filter((f) => isFinite(f.sma50));
    return ok.length ? ok.filter((f) => f.c > f.sma50).length / ok.length : NaN;
  }
  // the market context of the variants on one day, from every stock of the market's list (as setups_lib.add_washout): the list's average
  // 63-day change, each sector's (from SECTOR_MIN stocks) and the median 252-day change. list: features with .sec (the stock's sector)
  const SECTOR_MIN = 3;
  function context(list) {
    const fin = (x) => typeof x === 'number' && isFinite(x);
    const r63 = list.map((f) => f.sr63).filter(fin), r252 = list.map((f) => f.sr252).filter(fin).sort((a, b) => a - b);
    const mean = (a) => (a.length ? a.reduce((s, x) => s + x, 0) / a.length : NaN);
    const med = r252.length ? (r252.length % 2 ? r252[(r252.length - 1) / 2] : (r252[r252.length / 2 - 1] + r252[r252.length / 2]) / 2) : NaN;
    const by = {};
    list.forEach((f) => { if (f.sec && fin(f.sr63)) (by[f.sec] = by[f.sec] || []).push(f.sr63); });
    const sec = {};
    Object.entries(by).forEach(([k, a]) => { sec[k] = a.length >= SECTOR_MIN ? mean(a) : NaN; });
    return { mkt63: mean(r63), med252: med, sec };
  }
  // the market's breadth 10 of its trading days before `date`: hist = [[date, breadth], ...] from the last rebuild (oldest first), cal = the
  // market's trading days (dates after the stored ones are counted with it)
  function breadth10(hist, cal, date) {
    if (!hist || !hist.length) return NaN;
    let i = hist.findIndex((x) => x[0] === date);
    if (i < 0) { const last = hist[hist.length - 1][0]; if (date < last) return NaN; i = hist.length - 1 + (cal || []).filter((d) => d > last && d <= date).length; }
    const j = i - 10;
    return j >= 0 && j < hist.length && hist[j][1] != null ? hist[j][1] : NaN;
  }
  function rules(f, br, ctx) {
    const c = ctx || {};
    const d = Object.assign({}, f, { breadth: br, wash: isFinite(br) ? br < WASH_BELOW : false, breadth10: c.br10, mkt63: c.mkt63, med252: c.med252,
      sec63: c.sec && f.sec ? c.sec[f.sec] : NaN });
    return { rise: judge(RISE, d), fall: judge(FALL, d) };
  }

  // ---- TradingView's bars -> the bars after the stored window
  // tv: { c: [close, close[1], close[2]], h: [...], l: [...], v: [...] }. jHint: how many sessions TradingView's newest bar is after the
  // stored last bar (from its date and the exchange calendar); TradingView's bar jHint must then be the stored last bar (close within 1%,
  // high or low within 2%). Without a hint, the bar that matches the stored one best (close within 0.3%, high and low within 0.6%) is used,
  // and only when no other bar matches nearly as well. Returns { j, bars, scale } or null.
  const near = (a, b, tol) => isFinite(a) && isFinite(b) && b !== 0 && Math.abs(a / b - 1) <= tol;
  const gap = (a, b) => (isFinite(a) && isFinite(b) && b !== 0 ? Math.abs(a / b - 1) : Infinity);
  function align(W, tv, jHint) {
    const c0 = at(W.c, 0), h0 = at(W.h, 0), l0 = at(W.l, 0), v0 = at(W.v, 0);
    let j = -1;
    if (jHint != null) {
      if (jHint < 0 || jHint >= tv.c.length || tv.c[jHint] == null) return null;
      if (!(near(tv.c[jHint], c0, 0.01) && (near(tv.h[jHint], h0, 0.02) || near(tv.l[jHint], l0, 0.02)))) return null;
      j = jHint;
    } else {
      const sc = tv.c.map((c, k) => (c == null ? Infinity : gap(c, c0) + gap(tv.h[k], h0) + gap(tv.l[k], l0)));
      const ok = sc.map((x, k) => tv.c[k] != null && near(tv.c[k], c0, 0.003) && near(tv.h[k], h0, 0.006) && near(tv.l[k], l0, 0.006));
      const cand = sc.map((x, k) => k).filter((k) => ok[k]).sort((a, b) => sc[a] - sc[b]);
      if (!cand.length || (cand.length > 1 && sc[cand[1]] - sc[cand[0]] < 0.002)) return null;   // two bars look alike: not sure which
      j = cand[0];
    }
    const bars = [];
    let scale = 1;
    if (j >= 1 && v0 > 0 && tv.v[j] > 0) { const r = v0 / tv.v[j]; if (r < 0.8 || r > 1.25) scale = r; }   // a different volume source
    for (let k = j - 1; k >= 0; k--) {
      if (tv.c[k] == null || tv.h[k] == null || tv.l[k] == null) return null;
      bars.push({ c: tv.c[k], h: tv.h[k], l: tv.l[k], v: (tv.v[k] || 0) * scale });
    }
    return { j, bars, scale };
  }

  const api = { build, rules, judge, breadth, context, breadth10, align, RISE, FALL, WASH_BELOW };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.LiveSetupsEngine = api;
})(typeof window !== 'undefined' ? window : this);
