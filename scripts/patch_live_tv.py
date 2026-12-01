#!/usr/bin/env python3
"""Every table and chart reads TradingView live (index.html).

The page already read price, today's move, RSI, MACD and the averages from TradingView every minute, but most table columns and the charts
built on them still showed the morning rebuild. This patch:
  * fetches every reading TradingView's screener has for each holding and former holding every minute (1-month / 3-month / 1-year change,
    RSI, MACD two bars back, 20 / 50 / 200-day averages, Bollinger bands, the month's pivot levels (CPR), ADX, 52-week high, analysts' rating
    and target, P/E, revenue growth, margin, TradingView's technical rating, and exchange rates for the targets), and recomputes from them
    every reading the tables and charts show: MACD state, distance from the averages, Bollinger position and squeeze, CPR, Alligator, the
    20-day up/down volume and Chaikin money flow, swing structure and the month's signal (score and reasons). The parts of those readings
    that need past bars come with each row from the daily rebuild (board_lib.live_inputs, field "lv"), so the result matches the rebuild's
    own calculation on the same bar;
  * redraws every card from those values (the mixes, the quadrant chart, the detail panel, the breakdown pies, Every holding, Former holdings);
  * crypto: reads every column the crypto rebuild uses and recomputes price, changes, RSI, MACD, averages, signal, money flow and outlook live;
  * the holdings setup tables, Table C and the Strategy screen read TradingView every minute (was every 5 minutes);
  * fixes texts that still named old dates (13, 16 and 17 October) and the live notes.
Run once; it stops if a target string is not found exactly once.
"""
import re
import sys

P = "index.html"
s = open(P, encoding="utf-8").read()


def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        sys.exit("expected %d of %r, found %d" % (count, old[:90], n))
    s = s.replace(old, new)


if "TVX_COLS" in s:
    sys.exit("already patched")

# ---------------------------------------------------------------- stock rows: the live readings
TVX = r"""
  // ---------- every reading TradingView has, live, for holdings and former holdings (scripts/patch_live_tv.py) ----------
  // The readings that need past bars (squeeze, Alligator, 20-day volume, 55-day range, swings) combine TradingView's live values with the
  // past-bar parts the daily rebuild stores in r.lv: index 0 when TradingView is on a newer session than the stored last bar, 1 when it is
  // on that same bar.
  const TVX_COLS = ['close', 'change', 'volume', 'time', 'open', 'high', 'low', 'current_session', 'premarket_close', 'premarket_change', 'Perf.1M', 'Perf.3M', 'Perf.Y',
    'RSI', 'MACD.macd', 'MACD.signal', 'MACD.macd[2]', 'MACD.signal[2]', 'SMA20', 'SMA50', 'SMA200', 'BB.upper', 'BB.lower', 'BB.basis',
    'Pivot.M.Classic.Middle', 'Pivot.M.Classic.R1', 'Pivot.M.Classic.S1', 'ADX', 'price_52_week_high', 'recommendation_mark', 'price_target_average',
    'price_earnings_ttm', 'net_margin_ttm', 'total_revenue_yoy_growth_ttm', 'earnings_per_share_diluted_yoy_growth_ttm', 'Recommend.All', 'Recommend.All|1W', 'Recommend.All|1M'];
  const TVX = { at: null, n: 0, nf: 0, fx: {} };
  function tvxCloseTxt() {   // the close the stored rows are from, e.g. "30 Nov"
    const bs = dash.data('board_status'), d = bs.status === 'ok' && bs.data[0] ? bs.data[0].data_date : null;
    return d ? new Date(d + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short' }) : 'last';
  }
  function tvxBaseDate() {
    const bs = dash.data('board_status');
    return bs.status === 'ok' && bs.data[0] && bs.data[0].data_date ? bs.data[0].data_date : new Date().toISOString().slice(0, 10);
  }
  // candle patterns, as board_lib.candle: bars are [open, high, low, close]
  function tvxCandle(B, i) {
    const o = B[i][0], h = B[i][1], l = B[i][2], c = B[i][3];
    const body = Math.abs(c - o), rng = (h - l) || 1e-9, up = h - Math.max(o, c), lo = Math.min(o, c) - l;
    const po = B[i - 1][0], pc = B[i - 1][3], pb = Math.abs(pc - po), priorUp = B[i - 1][3] > B[Math.max(0, i - 6)][3];
    const out = [], bull = (x) => x[3] > x[0], bear = (x) => x[3] < x[0];
    if (i >= 2) {
      const b = [B[i - 2], B[i - 1], B[i]];
      if (b.every(bull) && b[1][3] > b[0][3] && b[2][3] > b[1][3] && b[1][0] > b[0][0] && b[2][0] > b[1][0]) out.push(['three white soldiers (bullish)', 1]);
      if (b.every(bear) && b[1][3] < b[0][3] && b[2][3] < b[1][3] && b[1][0] < b[0][0] && b[2][0] < b[1][0]) out.push(['three black crows (bearish)', -1]);
      const r0 = (b[0][1] - b[0][2]) || 1e-9, b0 = Math.abs(b[0][3] - b[0][0]), b1 = Math.abs(b[1][3] - b[1][0]);
      if (bear(b[0]) && b0 > r0 * 0.4 && b1 < b0 * 0.4 && bull(b[2]) && b[2][3] > (b[0][0] + b[0][3]) / 2) out.push(['morning star (bullish)', 1]);
      if (bull(b[0]) && b0 > r0 * 0.4 && b1 < b0 * 0.4 && bear(b[2]) && b[2][3] < (b[0][0] + b[0][3]) / 2) out.push(['evening star (bearish)', -1]);
    }
    if (c > o && pc < po && c >= po && o <= pc && body > pb) out.push(['bullish engulfing', 1]);
    else if (c < o && pc > po && c <= po && o >= pc && body > pb) out.push(['bearish engulfing', -1]);
    else if (pb > 0 && body < pb * 0.5 && Math.max(o, c) < Math.max(po, pc) && Math.min(o, c) > Math.min(po, pc)) {
      if (pc < po && c > o) out.push(['bullish harami', 1]);
      else if (pc > po && c < o) out.push(['bearish harami', -1]);
    }
    if (body >= rng * 0.9) out.push(c > o ? ['bullish marubozu', 1] : ['bearish marubozu', -1]);
    if (body > 0 && body / rng > 0.1) {
      if (lo >= 2 * body && up <= body * 0.5) out.push(priorUp ? ['hanging man (bearish)', -1] : ['hammer (bullish)', 1]);
      if (up >= 2 * body && lo <= body * 0.5) out.push(priorUp ? ['shooting star (bearish)', -1] : ['inverted hammer (bullish)', 1]);
    }
    if (body <= rng * 0.1) out.push(['doji', 0]);
    return out;
  }
  function tvxApply(r, d, former) {
    const num = (x) => (typeof x === 'number' && isFinite(x) ? x : null);
    const rd = (x, k) => (x == null ? null : Math.round(x * Math.pow(10, k)) / Math.pow(10, k));
    const c = num(d.close);
    if (c == null || !(c > 0)) return false;
    const etf = r.asset_type === 'ETF' || String(r.market || '').endsWith('ETF');
    // which daily bar TradingView is on
    const lday = num(d.time) != null ? new Date(d.time * 1000).toISOString().slice(0, 10) : null;
    let nb;
    if (lday && r.bar_date) nb = lday > r.bar_date;
    else { const pv = num(d.change) != null ? c / (1 + d.change / 100) : null; nb = pv != null && r.price > 0 && Math.abs(pv / r.price - 1) < 0.0005; }
    // the stored past-bar parts only fit the next session or the same one; a holding whose stored bars are older keeps those readings
    const gap = lday && r.bar_date ? (Date.parse(lday) - Date.parse(r.bar_date)) / 86400000 : 0;
    const k = nb ? 0 : 1, lv = gap > 5 ? null : (r.lv || null);
    const pick = (f) => (lv && Array.isArray(lv[f]) ? lv[f][k] : null);
    r.live_bar = lday;
    if (former) {
      const pre = d.current_session === 'pre_market' && num(d.premarket_close) != null;
      r.session = pre ? 'pre' : null;
      r.price_live = pre ? d.premarket_close : c;
      r.day_chg = pre && num(d.premarket_change) != null ? d.premarket_change : num(d.change);
    }
    r.live_high = num(d.high); r.live_low = num(d.low);
    if (num(d['Perf.1M']) != null) r.r1m = rd(d['Perf.1M'], 1);
    if (num(d['Perf.3M']) != null) r.r3m = rd(d['Perf.3M'], 1);
    if (num(d['Perf.Y']) != null) r.r12m = rd(d['Perf.Y'], 1);
    const rsi = num(d.RSI);
    if (rsi != null) { r.rsi = rd(rsi, 1); r.live_rsi = rsi; }
    // MACD: above or below its signal line, and the gap wider or narrower than two bars back
    const m = num(d['MACD.macd']), sg = num(d['MACD.signal']), m2 = num(d['MACD.macd[2]']), s2 = num(d['MACD.signal[2]']);
    let mUp = null, rising = null;
    if (m != null && sg != null) {
      mUp = m > sg;
      rising = m2 != null && s2 != null ? (m - sg) > (m2 - s2) : /rising|improving/.test(r.macd || '');
      r.macd = mUp ? (rising ? 'Bullish, rising' : 'Bullish, fading') : (rising ? 'Bearish, improving' : 'Bearish, falling');
      r.live_macd = m; r.live_macd_sig = sg;
    }
    const s20 = num(d.SMA20), s50 = num(d.SMA50), s200 = num(d.SMA200);
    if (s20) { r.vs20 = rd((c / s20 - 1) * 100, 1); r.live_sma20 = s20; }
    if (s50) { r.vs50 = rd((c / s50 - 1) * 100, 1); r.live_sma50 = s50; }
    if (s200) { r.vs200 = rd((c / s200 - 1) * 100, 1); r.live_sma200 = s200; }
    if (s50 && s200) r.ma_state = s50 > s200 ? 1 : -1;
    // Bollinger bands (20, 2): position, and a squeeze when the band width is in the lowest 20% of the last 126 sessions
    const bu = num(d['BB.upper']), bl = num(d['BB.lower']), bb = num(d['BB.basis']);
    if (bu != null && bl != null && bu > bl) {
      const pb = rd((c - bl) / (bu - bl), 2), cut = pick('bw');
      const sq = cut != null && bb > 0 ? (bu - bl) / bb < cut : (!lv && r.bollinger === 'Squeeze');
      r.pctb = pb;
      r.bollinger = sq ? 'Squeeze' : c > bu ? 'Above upper band' : c < bl ? 'Below lower band' : pb >= 0.8 ? 'Near upper band' : pb <= 0.2 ? 'Near lower band' : 'Mid band';
    }
    // Alligator: its lines are shifted forward, so the ones that apply today come from earlier bars
    const al = pick('al');
    if (al && al.every((x) => x != null)) {
      const J = al[0], T = al[1], Lp = al[2];
      r.alligator = (Math.max(J, T, Lp) - Math.min(J, T, Lp)) / c < 0.01 ? 'Sleeping' : (Lp > T && T > J && c > Lp) ? 'Bullish' : (Lp < T && T < J && c < Lp) ? 'Bearish' : 'Waking/mixed';
    }
    // this month's central pivot range, from TradingView's monthly classic pivots (top = (R1 + S1) / 2, bottom = 2 x pivot - top)
    const P = num(d['Pivot.M.Classic.Middle']), R1 = num(d['Pivot.M.Classic.R1']), S1 = num(d['Pivot.M.Classic.S1']);
    if (P != null && R1 != null && S1 != null) {
      const TC = (R1 + S1) / 2, BC = 2 * P - TC, top = Math.max(TC, BC), bot = Math.min(TC, BC);
      r.cpr = c > top ? 'Above' : c < bot ? 'Below' : 'Inside';
      r.cpr_tc = rd(top, 2); r.cpr_bc = rd(bot, 2); r.cpr_r1 = rd(R1, 2); r.cpr_s1 = rd(S1, 2);
      if (lday) r.cpr_mon = MONTH_NAMES[+lday.slice(5, 7) - 1].slice(0, 3);
    }
    // 20-day up/down volume and Chaikin money flow: the 19 stored sessions plus today's (skipped if the volumes do not look alike)
    const vol = num(d.volume), chg = num(d.change), hi = num(d.high), lo = num(d.low), uv = pick('uv'), mf = pick('mf');
    const avg = uv && uv[0] != null && uv[1] != null ? (uv[0] + uv[1]) / 19 : null;
    const volOk = vol != null && (avg == null || avg <= 0 || vol <= avg * 25);
    if (uv && uv[0] != null && volOk && chg != null) {
      let u = uv[0], dn = uv[1];
      if (chg > 0) u += vol; else if (chg < 0) dn += vol;
      r.udv = dn ? rd(u / dn, 2) : null;
    }
    if (mf && mf[0] != null && volOk && hi != null && lo != null) {
      const rr = hi - lo, a = mf[0] + (rr > 0 ? ((c - lo) - (hi - c)) / rr : 0) * vol, b = mf[1] + vol;
      r.cmf = b ? rd(a / b, 2) : 0;
    }
    // candle patterns at the live bar and the two before it (the newest of the three that has any)
    const ob = lv && Array.isArray(lv.ob) && lv.ob.length === 9 && lv.ob.every((x) => Array.isArray(x) && x.every((y) => y != null)) ? lv.ob : null, op = num(d.open);
    let cdPts = lv ? (lv.cd || 0) : 0;
    if (ob && op != null && hi != null && lo != null) {
      const bars = (k === 0 ? ob : ob.slice(0, 8)).concat([[op, hi, lo, c]]);
      let pats = [];
      for (let i = bars.length - 1; i > bars.length - 4; i--) { const p = tvxCandle(bars, i); if (p.length) { pats = p; break; } }
      r.candles = pats.length ? pats.map((x) => x[0]).join(', ') : null;
      const best = pats.find((x) => x[1] !== 0);
      cdPts = best ? 0.5 * best[1] : 0;
    }
    if (num(d.ADX) != null) r.adx = rd(d.ADX, 1);
    if (num(d.price_52_week_high)) r.off_high = rd((c / d.price_52_week_high - 1) * 100, 1);
    // swing structure: the stored swing points against the live close
    const sw = lv && Array.isArray(lv.sw) ? lv.sw : null;
    let brkH = false, brkL = false, hh = false, hl = false, two = false;
    if (sw) {
      let sH = sw[0], sL = sw[1];
      hh = !!sw[2]; hl = !!sw[3]; two = !!sw[4];
      const s1 = lv.sw1;
      if (k === 0 && Array.isArray(s1)) {   // a new session can make the bar 4 sessions before it a swing point
        let nsh = s1[2], nsl = s1[3];
        if (s1[0] != null && hi != null && hi <= s1[0]) { hh = sH != null && s1[0] > sH; sH = s1[0]; nsh = Math.min(2, nsh + 1); }
        if (s1[1] != null && lo != null && lo >= s1[1]) { hl = sL != null && s1[1] > sL; sL = s1[1]; nsl = Math.min(2, nsl + 1); }
        two = nsh === 2 && nsl === 2;
      }
      brkH = sH != null && c > sH; brkL = sL != null && c < sL;
      r.structure = brkH ? 'Broke above last swing high' : brkL ? 'Broke below last swing low' : (hh && hl) ? 'Higher highs & higher lows' :
        (two && !hh && !hl) ? 'Lower highs & lower lows' : hh ? 'Higher highs, lower lows (broadening)' : 'Higher lows, lower highs (squeeze)';
    }
    // the month's signal: the rebuild's score (board_lib.analyse) on the live values
    if (lv && mUp != null && s20 && s50 && rsi != null) {
      let sc = 0; const why = [], rs = r.rsi;
      if (rs >= 55 && rs <= 75) { sc += 1; why.push('RSI strong'); } else if (rs > 75) why.push('RSI overbought'); else if (rs < 45) { sc -= 1; why.push(rs < 30 ? 'RSI oversold' : 'RSI weak'); }
      if (mUp && rising) { sc += 1; why.push('MACD bullish & rising'); } else if (!mUp && !rising) { sc -= 1; why.push('MACD bearish & falling'); } else why.push(mUp ? 'MACD bullish but fading' : 'MACD bearish but improving');
      if (c > s20 && c > s50) { sc += 1; why.push('above 20/50-day'); } else if (c < s20 && c < s50) { sc -= 1; why.push('below 20/50-day'); }
      if (r.alligator === 'Bullish') sc += 1; else if (r.alligator === 'Bearish') sc -= 1;
      const mon = r.cpr_mon || '';
      if (r.cpr === 'Above') { sc += 1; why.push('above ' + mon + ' CPR'); } else if (r.cpr === 'Below') { sc -= 1; why.push('below ' + mon + ' CPR'); }
      if ((r.cmf || 0) > 0.05 && (r.udv || 0) > 1.1) { sc += 1; why.push('buying volume'); } else if ((r.cmf || 0) < -0.05 && (r.udv || 99) < 0.9) { sc -= 1; why.push('selling volume'); }
      if (hh && hl) { sc += 1; why.push('higher highs/lows'); } else if (two && !hh && !hl) { sc -= 1; why.push('lower highs/lows'); }
      if (brkH) why.push('broke above swing high');
      if (brkL) why.push('broke below swing low');
      const x55 = pick('x55');
      if (x55 && x55[0] != null && x55[1] != null) { if (c > x55[0]) { sc += 1; why.push('55-day breakout'); } else if (c < x55[1]) { sc -= 1; why.push('55-day breakdown'); } }
      if (r.pctb >= 0.95 || r.bollinger === 'Above upper band') sc += 0.5; else if (r.pctb <= 0.05 || r.bollinger === 'Below lower band') sc -= 0.5;
      sc += cdPts;
      r.oct_score = sc;
      r.oct_signal = sc >= 4 ? 'Bullish' : sc >= 1.5 ? 'Mildly bullish' : sc > -1.5 ? 'Neutral' : sc > -4 ? 'Mildly bearish' : 'Bearish';
      r.oct_why = why.join('; ');
    }
    // analysts and fundamentals (the same screener columns and rules as the rebuild)
    const rw = [[0.3, num(d['Recommend.All'])], [0.4, num(d['Recommend.All|1W'])], [0.3, num(d['Recommend.All|1M'])]].filter((x) => x[1] != null);
    if (rw.length) r.tv_rating = rd(rw.reduce((a, x) => a + x[0] * x[1], 0) / rw.reduce((a, x) => a + x[0], 0), 3);
    if (!etf) {
      r.rev_g = rd(num(d.total_revenue_yoy_growth_ttm), 1);
      r.eps_g = rd(num(d.earnings_per_share_diluted_yoy_growth_ttm), 1);
      r.margin = rd(num(d.net_margin_ttm), 1);
      const pe = num(d.price_earnings_ttm);
      r.pe = pe != null && pe > 0 ? rd(pe, 1) : null;
      const rec = num(d.recommendation_mark);
      r.analysts = rec == null ? null : rec <= 1.5 ? 'Strong buy' : rec <= 2.5 ? 'Buy' : rec <= 3.5 ? 'Hold' : rec <= 4.5 ? 'Underperform' : 'Sell';
      const tgt = num(d.price_target_average), cur = r.cur === 'GBX' || r.cur === 'GBp' ? 'GBP' : r.cur;
      const f = cur === 'USD' ? 1 : TVX.fx[cur];
      if (tgt != null && f) r.target = rd(tgt * f * (cur !== r.cur ? 100 : 1), 2);
      else if (tgt == null) r.target = null;
      r.upside = r.target != null ? rd((r.target / c - 1) * 100, 1) : null;
    }
    return true;
  }
  async function tvxRefresh() {
    const hold = rowsAll(), fd = dash.data('former'), former = fd.status === 'ok' ? fd.data : [];
    const syms = Array.from(new Set(hold.concat(former).map((r) => r.sym)));
    if (!syms.length) return { n: 0 };
    const curs = Array.from(new Set(hold.concat(former).map((r) => (r.cur === 'GBX' || r.cur === 'GBp' ? 'GBP' : r.cur)).filter((x) => x && x !== 'USD')));
    const post = (body, signal) => fetch('https://scanner.tradingview.com/global/scan', { method: 'POST', headers: { 'Content-Type': 'text/plain;charset=UTF-8' }, signal, body: JSON.stringify(body) })
      .then((res) => { if (!res.ok) throw new Error('HTTP ' + res.status); return res.json(); });
    const ctl = new AbortController(), to = setTimeout(() => ctl.abort(), 15000);
    try {
      const [fxR, rowR] = await Promise.allSettled([
        curs.length ? post({ symbols: { tickers: curs.map((x) => 'FX_IDC:USD' + x), query: { types: [] } }, columns: ['close'] }, ctl.signal) : Promise.resolve({ data: [] }),
        post({ symbols: { tickers: syms, query: { types: [] } }, columns: TVX_COLS }, ctl.signal),
      ]);
      if (fxR.status === 'fulfilled') (fxR.value.data || []).forEach((x) => { if (typeof x.d[0] === 'number' && x.d[0] > 0) TVX.fx[x.s.replace('FX_IDC:USD', '')] = x.d[0]; });
      if (rowR.status !== 'fulfilled') throw rowR.reason;
      const by = new Map((rowR.value.data || []).map((x) => [x.s, Object.fromEntries(TVX_COLS.map((c, i) => [c, x.d[i]]))]));
      let n = 0, nf = 0;
      hold.forEach((r) => { const d = by.get(r.sym); if (d && tvxApply(r, d, false)) n += 1; });
      former.forEach((r) => { const d = by.get(r.sym); if (d && tvxApply(r, d, true)) nf += 1; });
      TVX.at = new Date(); TVX.n = n; TVX.nf = nf; TVX.err = null;
      return { n, nf, total: hold.length, totalF: former.length };
    } catch (e) {
      TVX.err = e.message || String(e);
      return { n: 0, err: TVX.err };
    } finally { clearTimeout(to); }
  }
"""
rep("  async function liveTick(manual) {", TVX + "  async function liveTick(manual) {")

rep("""      const info = applyLive(j.data || []);
      if (!info.n) throw new Error('no data');
      LIVE.last = new Date(); LIVE.ok = true;
      window.__liveTick = true;""", """      const info = applyLive(j.data || []);
      if (!info.n) throw new Error('no data');
      const xi = await tvxRefresh();
      LIVE.last = new Date(); LIVE.ok = true;
      window.__liveTick = true;""")
rep("""      setLive('ok', 'Live from TradingView' + (delayed ? ' (15 min delayed)' : '') + ' · ' + info.n + ' of ' + info.total + ' holdings' + (info.pre ? ' · ' + info.pre + ' at pre-market prices' : '') + ' · updated ' + clock(LIVE.last));""",
    """      setLive('ok', 'Live from TradingView' + (delayed ? ' (15 min delayed)' : '') + ' · ' + info.n + ' of ' + info.total + ' holdings' + (xi.n ? ' with every reading' + (xi.nf ? ' (and ' + xi.nf + ' former holdings)' : '') : ' (prices only: the readings did not load, so they show the ' + tvxCloseTxt() + ' close)') + (info.pre ? ' · ' + info.pre + ' at pre-market prices' : '') + ' · updated ' + clock(LIVE.last));""")
rep("""'Live prices unavailable; showing the 13 Oct close');""", """'Live prices unavailable; showing the ' + tvxCloseTxt() + ' close');""")
rep("""' since your Nordnet export of 16 Oct';""", """' since the ' + tvxCloseTxt() + ' close';""")
rep("""      ['Since 13 Oct close', 'since_close',""", """      ['Since ' + tvxCloseTxt() + ' close', 'since_close',""")
rep("""    const start = { date: new Date('2026-10-13T00:00:00Z'), lo: h.price, hi: h.price, ml: h.price };""",
    """    const start = { date: new Date(tvxBaseDate() + 'T00:00:00Z'), lo: h.price, hi: h.price, ml: h.price };""")
# crypto monthly ranges start today: the coins' prices are live
rep("""    const start = { date: new Date('2026-10-17T00:00:00Z'), lo: h.price, hi: h.price, ml: h.price };""",
    """    const start = { date: new Date(new Date().toISOString().slice(0, 10) + 'T00:00:00Z'), lo: h.price, hi: h.price, ml: h.price };""")

# former holdings: live price
rep("""          td(r.price == null ? null : plain(r.price, r.price < 10 ? 3 : 2) + ' ' + r.cur, 'num'),""",
    """          td((r.price_live != null ? r.price_live : r.price) == null ? null : plain(r.price_live != null ? r.price_live : r.price, (r.price_live != null ? r.price_live : r.price) < 10 ? 3 : 2) + ' ' + r.cur + (r.session === 'pre' ? ' · pre' : ''), 'num'),""")

# build stamp text
rep("""' from TradingView\\'s screener and Yahoo Finance daily bars to the ' + dd(b.data_date, { day: 'numeric', month: 'long' }) + ' close; this happens every weekday morning and whenever you update your holdings. ' +""",
    """' from TradingView\\'s screener and Yahoo Finance daily bars to the ' + dd(b.data_date, { day: 'numeric', month: 'long' }) + ' close; this happens every weekday morning and whenever you update your holdings. ' +
      'While this page is open, every reading in the tables and charts (price, changes, RSI, MACD, averages, Bollinger, CPR, Alligator, volume, the month\\'s signal, analysts and fundamentals) is refreshed from TradingView about every minute; outlooks, money flows and the forecast figures come from the rebuild. ' +""")

# notes
rep("""Price, today's move, RSI, MACD and the moving averages are read straight from TradingView by your browser, about every minute while this tab is open (TradingView shows them 15 minutes late). Signals, outlooks, sector flows and the December lists are the snapshot described above and change at the next rebuild (every weekday morning).""",
    """Every reading in Every holding and Former holdings, and the charts built on them, is read straight from TradingView by your browser about every minute while this tab is open (TradingView shows them 15 minutes late): price, today's move, 1-month change, RSI, MACD, the 20/50/200-day averages, Bollinger bands, CPR, Alligator, up/down volume, the month's signal, analysts, P/E, growth and margin. The parts that need past sessions (for example the last 19 days of volume) come from the morning rebuild and are combined with today's live values. Outlooks (1, 3 and 5 years), money flows, the December lists and the forecasts are calculations over years of history and change at the next rebuild (every weekday morning).""")
rep("""Money flow ranks each stock against its own market to 16 October:""", """Money flow ranks each stock against its own market to the latest daily close (it needs a year of every stock in the market, so it comes from the morning rebuild):""")
rep("""    <p class="hs-asof">Prices and signals are to the 17 October close, from TradingView's screener and exchange daily bars. This board is not advice on what to buy or sell.</p>""",
    """    <p class="hs-asof">Prices, signals, money flow and outlooks are read live from TradingView's screener while this page is open; the monthly ranges come from exchange daily bars at the last update. This board is not advice on what to buy or sell.</p>""")
rep("""Price and today's move in the table below are read straight from TradingView by your browser, about every minute while this tab is open (TradingView shows them 15 minutes late). The signal, money flow, outlook and monthly-range figures are the snapshot above and do not change until the next automatic update.""",
    """Every column in the table below, the signal mix, the money-flow board and the bullish-readings list are read straight from TradingView by your browser about every minute while this tab is open (TradingView shows them 15 minutes late) and recalculated with the same rules as the daily update. The monthly-range forecast comes from the daily update and starts from today's live price.""")
rep("""    <p class="hs-asof">To the 17 October close. These are readings to weigh, not advice on what to buy or sell.</p>""",
    """    <p class="hs-asof">Live from TradingView while this page is open. These are readings to weigh, not advice on what to buy or sell.</p>""")

# ---------------------------------------------------------------- crypto: every column live
old_c = s[s.index("    async function liveTickCrypto(manual) {"):s.index("    btnC.addEventListener('click', () => {")]
new_c = r"""    // every column the crypto rebuild reads (scripts/update_crypto.py), recalculated here with the same rules
    const CCOLS = ['close', 'change', 'Perf.1M', 'Perf.3M', 'Perf.6M', 'Perf.Y', 'RSI', 'MACD.macd', 'MACD.signal', 'MACD.macd[2]', 'MACD.signal[2]', 'SMA50', 'SMA200',
      'ADX', 'ADX+DI', 'ADX-DI', 'Volatility.M', '24h_vol_cmc', 'market_cap_calc', 'price_52_week_high', 'price_52_week_low', 'Recommend.All'];
    const cclip = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
    const cb5 = (x, cuts, labels) => (x >= cuts[0] ? labels[0] : x >= cuts[1] ? labels[1] : x > cuts[2] ? labels[2] : x > cuts[3] ? labels[3] : labels[4]);
    function cApply(r, d) {
      const f = (k) => (typeof d[k] === 'number' && isFinite(d[k]) ? d[k] : null);
      const close = f('close');
      if (close == null || !(close > 0)) return false;
      r.price = close;
      if (f('change') != null) r.day_chg = f('change');
      [['r1m', 'Perf.1M'], ['r3m', 'Perf.3M'], ['r6m', 'Perf.6M'], ['r1y', 'Perf.Y'], ['rsi', 'RSI'], ['volM', 'Volatility.M'], ['vol24h', '24h_vol_cmc'],
        ['high52w', 'price_52_week_high'], ['low52w', 'price_52_week_low']].forEach(([a, b]) => { if (f(b) != null) r[a] = f(b); });
      if (f('market_cap_calc') > 0) r.mcap = f('market_cap_calc');
      const m = f('MACD.macd'), ms = f('MACD.signal'), s50 = f('SMA50'), s200 = f('SMA200'), rsi = f('RSI'), adx = f('ADX'), ap = f('ADX+DI'), am = f('ADX-DI');
      const p1m = f('Perf.1M'), p3m = f('Perf.3M'), py = f('Perf.Y'), rec = f('Recommend.All'), hi52 = f('price_52_week_high'), lo52 = f('price_52_week_low');
      if (m != null && ms != null) {
        const m2 = f('MACD.macd[2]'), s2 = f('MACD.signal[2]'), up = m > ms;
        const rising = m2 != null && s2 != null ? (m - ms) > (m2 - s2) : up;
        r.macd = up ? (rising ? 'Bullish, rising' : 'Bullish, fading') : (rising ? 'Bearish, improving' : 'Bearish, falling');
      }
      if (s50) r.vs50 = (close / s50 - 1) * 100;
      if (s200) r.vs200 = (close / s200 - 1) * 100;
      if ([m, ms, s50, s200, rsi, adx, ap, am, p1m, p3m, py, rec, hi52, lo52].some((x) => x == null)) return true;   // price only
      let sig = 0;
      sig += close > s50 ? 1 : -1;
      sig += close > s200 ? 1 : -1;
      sig += s50 > s200 ? 0.5 : -0.5;
      sig += rsi >= 50 && rsi <= 75 ? 1 : (rsi < 45 ? -1 : 0);
      sig += m > ms ? 1 : -1;
      sig += p1m > 0 ? 0.5 : -0.5;
      sig += p3m > 0 ? 0.5 : -0.5;
      if (adx >= 20 && ap > am) sig += 1; else if (adx >= 20 && am > ap) sig -= 1;
      if (rec > 0.1) sig += 1; else if (rec < -0.1) sig -= 1;
      r.signal_score = Math.round(sig * 100) / 100;
      r.signal = cb5(sig, [4, 1.5, -1.5, -4], ['Bullish', 'Mildly bullish', 'Neutral', 'Mildly bearish', 'Bearish']);
      r.flow_raw = (py - p1m) * 3 + p3m;
      let o = cclip(py / 40, -2, 2) + cclip((close / s200 - 1) * 100 / 15, -1.5, 1.5) + cclip(rec * 3, -1.5, 1.5);
      if (close >= hi52 * 0.9) o += 1; else if (close <= lo52 * 1.1) o -= 1;
      r.o1y_score = Math.round(o * 100) / 100;
      r.o1y = cb5(o, [3.5, 1.0, -1.0, -3.5], ['Positive', 'Leaning positive', 'Mixed', 'Leaning negative', 'Negative']);
      return true;
    }
    function cRank(rows) {   // money flow: each coin's place among the watchlist
      const ranked = rows.filter((r) => typeof r.flow_raw === 'number').slice().sort((a, b) => a.flow_raw - b.flow_raw), n = ranked.length;
      ranked.forEach((c, i) => {
        const pct = n > 1 ? i / (n - 1) : 0.5;
        c.flow = pct >= 0.8 ? 'Strong inflow' : pct >= 0.6 ? 'Money coming in' : pct <= 0.2 ? 'Strong outflow' : pct <= 0.4 ? 'Money leaving' : 'No clear direction';
        c.flow_score = Math.round((pct - 0.5) * 15 * 100) / 100;
      });
    }
    async function liveTickCrypto(manual) {
      if (CLIVE.busy || (CLIVE.paused && !manual)) return;
      if (document.hidden && !manual) return;
      const rows = cRowsAll();
      if (!rows.length) return;
      CLIVE.busy = true;
      const ctl = new AbortController();
      const to = setTimeout(() => ctl.abort(), 12000);
      try {
        const syms = rows.map((r) => r.sym);
        const res = await fetch('https://scanner.tradingview.com/coin/scan', {
          method: 'POST', headers: { 'Content-Type': 'text/plain;charset=UTF-8' }, signal: ctl.signal,
          body: JSON.stringify({ symbols: { tickers: syms }, columns: CCOLS }),
        });
        if (!res.ok) throw new Error('HTTP ' + res.status);
        const j = await res.json();
        const by = new Map((j.data || []).map((x) => [x.s, Object.fromEntries(CCOLS.map((c, i) => [c, x.d[i]]))]));
        let n = 0;
        rows.forEach((r) => { const d = by.get(r.sym); if (d && cApply(r, d)) n += 1; });
        if (!n) throw new Error('no data');
        cRank(rows);
        CLIVE.last = new Date();
        window.__liveTick = true;
        try { dash.redraw(); } finally { window.__liveTick = false; }
        pvC.textContent = n + ' of ' + rows.length + ' coins, every column';
        setLiveC('ok', 'Live from TradingView (15 min delayed) · updated ' + clockC(CLIVE.last));
      } catch (e) {
        setLiveC('err', CLIVE.last ? 'Could not reach TradingView; showing the data from ' + clockC(CLIVE.last) : 'Live data unavailable; showing the last daily update');
      } finally { clearTimeout(to); CLIVE.busy = false; }
    }
"""
rep(old_c, new_c)

# ETF cards and the look-through exposure follow the holdings' live values (value in SEK, 12-month change)
rep("""    d.data.slice().sort((a, b) => b.value_sek - a.value_sek).forEach((e) => {
      const where = 'sym=' + enc(e.sym);""", """    const hbE = new Map(rowsAll().map((x) => [x.sym, x]));
    d.data.forEach((e) => { const hx = hbE.get(e.sym); if (hx) { if (hx.value_sek != null) e.value_sek = hx.value_sek; if (hx.r12m != null) e.r12m = hx.r12m; if (hx.oct_signal) e.oct_signal = hx.oct_signal; } });
    d.data.slice().sort((a, b) => b.value_sek - a.value_sek).forEach((e) => {
      const where = 'sym=' + enc(e.sym);""")
rep("""    const d = dash.data('exposure');
    tb.replaceChildren();
    if (d.status !== 'ok') return;""", """    const d = dash.data('exposure');
    tb.replaceChildren();
    if (d.status !== 'ok') return;
    const hbX = new Map(rowsAll().map((x) => [x.sym, x]));
    d.data.forEach((r) => {   // live: SEK values from the holdings' live prices (rows from the rebuild carry the holdings and fund shares)
      if (!Array.isArray(r.direct_syms) || !Array.isArray(r.parts)) return;
      const val = (sy) => { const hx = hbX.get(sy); return hx && hx.value_sek != null ? +hx.value_sek : 0; };
      const parts = r.parts.map((p) => [p[2], Math.round(p[1] * val(p[0]))]);
      r.direct_sek = r.direct_syms.reduce((a, sy) => a + val(sy), 0);
      r.via_etf_sek = parts.reduce((a, p) => a + p[1], 0);
      r.total_sek = r.direct_sek + r.via_etf_sek;
      r.via = parts.map((p) => p[0] + ' ' + fmtInt(p[1]) + ' SEK').join('; ');
    });""")

# ---------------------------------------------------------------- every minute, not every 5 minutes
rep("""    load();
    setInterval(refreshLive, 300000);
    setInterval(() => { if (!document.hidden) load(); }, 3600000);""", """    load();
    setInterval(refreshLive, 60000);
    setInterval(() => { if (!document.hidden) load(); }, 3600000);""")
rep("""    load();
    setInterval(refreshLive, 300000);
    setInterval(() => { if (!document.hidden) { load(); } }, 3600000);""", """    load();
    setInterval(refreshLive, 60000);
    setInterval(() => { if (!document.hidden) { load(); } }, 3600000);""")
rep("""    setInterval(refresh, 300000);
    document.addEventListener('visibilitychange', () => { if (!document.hidden && (!SC.last || Date.now() - SC.last > 300000)) refresh(); });""",
    """    setInterval(refresh, 60000);
    document.addEventListener('visibilitychange', () => { if (!document.hidden && (!SC.last || Date.now() - SC.last > 60000)) refresh(); });""")
rep("""so this screen is empty for now. It retries every 5 minutes.'""", """so this screen is empty for now. It retries every minute.'""")

open(P, "w", encoding="utf-8").write(s)
print("patched")
