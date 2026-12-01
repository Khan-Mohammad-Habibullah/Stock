#!/usr/bin/env python3
"""Signal card: show the month forecast made ONCE at the start of each month (data/month_forecast.json, scripts/month_forecast.py) and kept
until the next month starts, instead of recomputing it from live prices. Replaces only the forecast block (MPATH loader and drawOctFc)."""
PATH = "index.html"
s = open(PATH, encoding="utf-8").read()
START = "  // the path inside each month from history (scripts/holdings_month_path.py), fetched once an hour\n"
END = "  function drawOctMix() {\n"
assert s.count(START) == 1 and "MFC = {" not in s, "not found or already patched"
a = s.index(START)
b = s.index(END, a)
NEW = r"""  // the month forecast, made once at the start of each month and fixed until the next (scripts/month_forecast.py); fetched once an hour
  const MFC = { d: null, busy: false, t: 0 };
  function loadMonthFc() {
    if (MFC.busy || (MFC.t && Date.now() - MFC.t < (MFC.d ? 3600e3 : 300e3))) return;
    MFC.busy = true;
    fetch('data/month_forecast.json?t=' + Math.floor(Date.now() / 600e3), { cache: 'no-cache' })
      .then((r) => (r.ok ? r.json() : null)).then((j) => { MFC.d = j; }).catch(() => {})
      .finally(() => { MFC.busy = false; MFC.t = Date.now(); drawOctFc(); });
  }
  const fcDay = (iso) => new Date(iso + 'T00:00:00Z').toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
  const METHOD_TXT = { pattern: 'the day your current holdings were typically highest (lowest) in past years’ same month', first: 'the month’s first trading day', mid: 'the middle of the month', last: 'the month’s last trading day',
    same_month: 'the typical highest (lowest) point in past years’ same month', all_months: 'the typical highest (lowest) point of the last three years’ months', volatility: 'the size a random walk with the portfolio’s recent volatility typically reaches' };
  function drawOctFc() {
    const box = document.getElementById('mix-oct-fc'); if (!box) return;
    loadMonthFc();
    const c0 = nowYM(), curKey = ymKey(c0.y, c0.m), key = MC.m || curKey;
    const F = MFC.d, rec = F && F.months ? F.months[key] : null;
    const item = (lab, big, sub, cls) => { const d = document.createElement('div'); d.className = 'fc-item'; const l = document.createElement('div'); l.className = 'lab'; l.textContent = lab; const bb = document.createElement('div'); bb.className = 'big' + (cls ? ' ' + cls : ''); bb.textContent = big; const u = document.createElement('div'); u.className = 'sub'; u.textContent = sub; d.append(l, bb, u); return d; };
    const cls = (v) => (v > 0 ? 'pos' : v < 0 ? 'neg' : '');
    const pct1 = (v) => fcSigned(v, (x) => (x * 100).toFixed(1) + '%'), sek = (v) => fcSigned(v, (x) => fmtSek(Math.round(x)) + ' SEK');
    const prevName = (k) => { const y = +k.slice(0, 4), mo = +k.slice(5, 7); return MONTH_NAMES[(mo + 10) % 12] + (mo === 1 ? ' ' + (y - 1) : ''); };
    if (!rec) {
      if (!F && (MFC.busy || !MFC.t)) { box.hidden = false; box.replaceChildren(item('Forecast for ' + monthName(key), 'Loading…', '', '')); return; }
      box.hidden = false;
      box.replaceChildren(item('Forecast for ' + monthName(key), 'Not made yet', F ? 'The forecast made on ' + fcLongDate(F.made_local.slice(0, 10)) + ' covers ' + monthName(Object.keys(F.months)[0]) + ' to ' + monthName(Object.keys(F.months).slice(-1)[0]) + '.' : 'This month’s forecast is made at the start of the month, after the first daily rebuild.', ''));
      return;
    }
    const grid = document.createElement('div'); grid.className = 'fc-grid';
    grid.appendChild(item('Predicted change in ' + monthName(key), pct1(rec.pct), sek(rec.sek) + ' · from the end of ' + prevName(key) + ' to ' + fcLongDate(rec.end_date), cls(rec.pct)));
    const hi = rec.hi, lo = rec.lo;
    if (hi && lo && hi.date === lo.date) {
      grid.appendChild(item('Typical high and low within ' + monthName(key), 'High ' + pct1(hi.pct) + ' · low ' + pct1(lo.pct), sek(hi.sek) + ' · ' + sek(lo.sek) + ' since the end of ' + prevName(key) + '\nNo day stands out: the best single guess for either was mid-month, ' + fcDay(hi.date) + '.', ''));
    } else if (hi && lo) {
      grid.appendChild(item('Highest point in ' + monthName(key), fcDay(hi.date), pct1(hi.pct) + ' · ' + sek(hi.sek) + '\nsince the end of ' + prevName(key) + ' (trading day ' + hi.day + ' of ' + hi.n_days + ')', cls(hi.pct)));
      grid.appendChild(item('Lowest point in ' + monthName(key), fcDay(lo.date), pct1(lo.pct) + ' · ' + sek(lo.sek) + '\nsince the end of ' + prevName(key) + ' (trading day ' + lo.day + ' of ' + lo.n_days + ')', cls(lo.pct)));
    } else {
      grid.appendChild(item('Highest and lowest point', 'Not enough history', 'Fewer than 5 past years of this month with prices for most of your holdings.', ''));
    }
    const ac = F.accuracy || {}, pm = F.path_methods || {};
    const tvH = Object.keys(ac.tv_used || {}).filter((h) => ac.tv_used[h]).map((h) => Math.round(+h / 21));
    const ag = ac.tv_agreement;
    const parts = [];
    parts.push('Made once on ' + fcLongDate(F.made_local.slice(0, 10)) + ' from the close of ' + fcLongDate(F.base_date) + ' and fixed until the next month starts (today’s prices and any trades since then do not change it). Portfolio then: ' + fmtSek(F.value_sek) + ' SEK in ' + F.holdings + ' holdings.');
    parts.push('Predicted change: the sum of each holding’s middle forecast from the holdings forecast model (the same as the forecast columns on the My holdings tab): its volatility, its chart readings (trend, momentum, distance from the 52-week high and the 50- and 200-day averages, volume), the setups and fall rules, and TradingView’s technical ratings (moving averages and oscillators) ' + (tvH.length ? 'for ' + (tvH.length === 6 ? 'every horizon' : 'month' + (tvH.length > 1 ? 's ' : ' ') + tvH.join(', ')) + ', where they made the check better' : '— tested, but not used, because they did not make the check better') + (ag && ag.ma ? ' (recomputed TradingView ratings match TradingView’s own at correlation ' + ag.ma.corr.toFixed(2) + ' for moving averages and ' + ag.osc.corr.toFixed(2) + ' for oscillators)' : '') + '. ' + (F.no_signal && F.no_signal.length ? F.no_signal.length + ' holdings the model does not cover (funds, short histories) get their volatility and the average drift only. ' : '') + 'The middle of each stock’s forecast starts from an average drift that is ' + (ac.drift_abs && ac.drift_abs['21'] ? 'the same for every stock' : 'scaled with the stock’s volatility') + ' (the two ways were compared in the check and the more accurate one is used). ' + 'Each month’s share comes from a smooth curve through the model’s forecasts for 1 to 6 months (fitted per holding, because neighbouring horizons are fitted separately and their differences are mostly noise); months beyond six extend that curve. The average drift it starts from comes from today’s large companies, which partly rose to get there, so it is probably on the high side.');
    if (ac.side_right != null) parts.push('How good it is (one month ahead, checked on ' + (ac.n_check || 0).toLocaleString('en-GB') + ' stock-months after ' + fcLongDate(ac.cut) + '): the middle forecast was on the right side of a no-signal forecast ' + Math.round(ac.side_right * 100) + '% of the time and its error was ' + ((ac.gain || 0) * 100).toFixed(2) + '% smaller' + (ac.kind === 'none' ? ' — it did not beat the no-signal forecast, so the no-signal forecast is used' : '') + '. That is a small edge: whole-market swings are not forecast, so treat the number as a rough direction.');
    if (pm.hi && pm.lo) {
      const d = (x) => pm[x].days_off[pm[x].date_method].toFixed(1);
      parts.push('Highest and lowest point: the methods that were most accurate on ' + pm.months + ' past months (' + monthName(pm.first) + ' to ' + monthName(pm.last) + ', each judged with only earlier data). Day of the high: ' + METHOD_TXT[pm.hi.date_method] + ' (on average ' + d('hi') + ' trading days off); day of the low: ' + METHOD_TXT[pm.lo.date_method] + ' (' + d('lo') + ' days off); size of the high: ' + METHOD_TXT[pm.hi.amt_method] + ' (on average ' + (pm.hi.amt_err[pm.hi.amt_method] * 100).toFixed(1) + ' points off); size of the low: ' + METHOD_TXT[pm.lo.amt_method] + ' (' + (pm.lo.amt_err[pm.lo.amt_method] * 100).toFixed(1) + ' points off). The high and the low describe how far the portfolio typically swings within a month, not which way it goes. The exact day of a month’s high or low is close to unpredictable, so read the dates as rough.');
    }
    const note = document.createElement('p'); note.className = 'hs-note'; note.textContent = parts.join(' ');
    box.replaceChildren(grid, note); box.hidden = false;
  }
"""
s = s[:a] + NEW + s[b:]
open(PATH, "w", encoding="utf-8").write(s)
print("patched")
