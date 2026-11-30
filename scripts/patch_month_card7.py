#!/usr/bin/env python3
"""Signal card, month picked: keep "Predicted change in <month>" and replace the largest/smallest-month boxes with the day inside the picked month
when the portfolio is expected to be highest and lowest (date, percent since the previous month-end, SEK), from data/holdings_month_path.json
(the current holdings run through ~10 years of daily prices in SEK, median path of the same calendar month). Replaces only drawOctFc()."""
PATH = "index.html"
s = open(PATH, encoding="utf-8").read()
START = "  function drawOctFc() {\n"
END = "  function drawOctMix() {\n"
assert s.count(START) == 1 and "MPATH" not in s, "not found or already patched"
old = "      return { k, date, chg, pct: start ? chg / start : 0, n };\n"
assert s.count(old) == 1
s = s.replace(old, "      return { k, date, chg, start, pct: start ? chg / start : 0, n };\n")
a = s.index(START)
b = s.index(END, a)
NEW = r"""  // the path inside each month from history (scripts/holdings_month_path.py), fetched once an hour
  const MPATH = { d: null, busy: false, t: 0 };
  function loadMonthPath() {
    if (MPATH.busy || (MPATH.t && Date.now() - MPATH.t < (MPATH.d ? 3600e3 : 300e3))) return;
    MPATH.busy = true;
    fetch('data/holdings_month_path.json?t=' + Math.floor(Date.now() / 600e3), { cache: 'no-cache' })
      .then((r) => (r.ok ? r.json() : null)).then((j) => { MPATH.d = j; }).catch(() => {})
      .finally(() => { MPATH.busy = false; MPATH.t = Date.now(); drawOctFc(); });
  }
  const fcDay = (iso) => new Date(iso + 'T00:00:00Z').toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
  function drawOctFc() {
    const box = document.getElementById('mix-oct-fc'); if (!box) return;
    const mc = MC.m ? fcMonthChanges() : null;
    const m = mc && mc.out.find((x) => x.k === MC.m);
    if (!m) { box.hidden = true; box.replaceChildren(); return; }
    loadMonthPath();
    const item = (lab, big, sub, cls) => { const d = document.createElement('div'); d.className = 'fc-item'; const l = document.createElement('div'); l.className = 'lab'; l.textContent = lab; const b = document.createElement('div'); b.className = 'big' + (cls ? ' ' + cls : ''); b.textContent = big; const u = document.createElement('div'); u.className = 'sub'; u.textContent = sub; d.append(l, b, u); return d; };
    const cls = (v) => (v > 0 ? 'pos' : v < 0 ? 'neg' : '');
    const pct1 = (v) => fcSigned(v, (x) => (x * 100).toFixed(1) + '%'), sek = (v) => fcSigned(v, (x) => fmtSek(Math.round(x)) + ' SEK');
    const plural = (k) => { const n = MONTH_NAMES[+k.slice(5, 7) - 1]; return n + (n.endsWith('ch') ? 'es' : 's'); };
    const prevName = (k) => { const y = +k.slice(0, 4), mo = +k.slice(5, 7); return MONTH_NAMES[(mo + 10) % 12] + (mo === 1 ? ' ' + (y - 1) : ''); };
    const grid = document.createElement('div'); grid.className = 'fc-grid';
    grid.appendChild(item('Predicted change in ' + monthName(m.k), pct1(m.pct), sek(m.chg) + (m.date ? ' · by ' + fcLongDate(m.date) : ''), cls(m.chg)));
    const j = MPATH.d, p = j && j.months ? j.months[m.k] : null;
    const notes = [];
    if (!j) {
      grid.appendChild(item('Highest and lowest point', MPATH.busy || !MPATH.t ? 'Loading…' : 'Not available', MPATH.busy || !MPATH.t ? '' : 'The file with the daily pattern could not be read.', ''));
    } else if (!p || !p.enough) {
      grid.appendChild(item('Highest and lowest point', 'Not enough history', 'Fewer than ' + ((j.rules && j.rules.min_years) || 5) + ' past ' + plural(m.k) + ' with prices for most of your holdings.', ''));
    } else {
      const yrs = ' · in past ' + plural(m.k) + ' ' + p.from_ + '–' + p.to + ' (' + p.years + ' years)';
      grid.appendChild(item('Highest point in ' + monthName(m.k), fcDay(p.hi.date), pct1(p.hi.pct) + ' · ' + sek(p.hi.pct * m.start) + '\nsince the end of ' + prevName(m.k) + ' (trading day ' + p.hi.day + ' of ' + p.n_days + ')' + yrs, cls(p.hi.pct)));
      grid.appendChild(item('Lowest point in ' + monthName(m.k), fcDay(p.lo.date), pct1(p.lo.pct) + ' · ' + sek(p.lo.pct * m.start) + '\nsince the end of ' + prevName(m.k) + ' (trading day ' + p.lo.day + ' of ' + p.n_days + ')' + yrs, cls(p.lo.pct)));
      const ck = j.check;
      if (ck) {
        const h = ck.high, l = ck.low;
        const verdict = h.beats_plain && l.beats_plain ? 'Both were closer than simply guessing mid-month or the month’s last day (for the high) and first day (for the low).'
          : !h.beats_plain && !l.beats_plain ? 'Neither was closer than simply guessing mid-month or the month’s last day (for the high) and first day (for the low), so treat both dates as a description of past months, not a prediction.'
          : h.beats_plain ? 'The high date was closer than those plain guesses (mid-month or the last day); the low date was not, so treat the low date as a description of past months, not a prediction.'
          : 'The low date was closer than those plain guesses (mid-month or the first day); the high date was not, so treat the high date as a description of past months, not a prediction.';
        notes.push('Checked on ' + ck.months + ' months (' + monthName(ck.first) + ' to ' + monthName(ck.last) + '), each time using only the years before it: the highest-point date was on average ' + h.days_off.toFixed(1) + ' trading days from the real high (within 3 days in ' + Math.round(h.within3 * 100) + '% of months), the lowest-point date ' + l.days_off.toFixed(1) + ' days from the real low (' + Math.round(l.within3 * 100) + '%). ' + verdict);
      }
    }
    const note = document.createElement('p'); note.className = 'hs-note';
    const short = m.n < mc.count ? ' ' + m.n + ' of ' + mc.count + ' holdings have a prediction for this month; the rest count as unchanged.' : '';
    note.textContent = 'Predicted change: only the picked month, from the end of ' + prevName(m.k) + ' to the end of ' + monthName(m.k) + ', from the middle (“most likely”) month-end prices of the month-by-month model, in SEK at today’s exchange rates; the percent is a share of the portfolio’s predicted value at the start of the month.' + short +
      ' That model has one price per month-end, so the highest and lowest points come from history instead: your current holdings (today’s quantities and weights) run through daily prices in SEK' + (j && j.first_month ? ' since ' + monthName(j.first_month) : '') + ', and for each past ' + MONTH_NAMES[+m.k.slice(5, 7) - 1] + ' the change since the previous month-end, day by day; the dates are where the median of those years is highest and lowest, placed on the trading days of ' + monthName(m.k) + ' (days when the US or the Swedish market is open), and the SEK amount is that percent of the predicted value at the start of the month. ' + notes.join(' ') +
      (j && j.missing && j.missing.length ? ' Left out for lack of prices: ' + j.missing.length + ' holding' + (j.missing.length === 1 ? '' : 's') + '.' : '') +
      ' The stocks you own today are partly the ones that did well, so the past gains look larger than they were. Both parts are recomputed when your holdings change. It ignores dividends and trades and is a rough guide, not advice.';
    box.replaceChildren(grid, note); box.hidden = false;
  }
"""
s = s[:a] + NEW + s[b:]
open(PATH, "w", encoding="utf-8").write(s)
print("patched")
