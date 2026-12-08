#!/usr/bin/env python3
"""Signal card (8 Dec 2026): two values in each of the three boxes of the month forecast, for the current month.

  1) Predicted: the forecast made once at the start of the month (data/month_forecast.json, unchanged);
  2) Actual so far: today's holdings on each completed trading day of the month, at that day's close as on TradingView's daily chart and that
     day's exchange rate, against the previous month-end, with its highest and lowest close so far (data/holdings_month_path.json, "current",
     scripts/holdings_month_path.py, rebuilt every weekday after the board).

Also drops the portfolio's total value from the card's note (the page does not show the total amount). Running it again changes nothing.
"""
import sys

PATH = "index.html"

EDITS = [
    # the month so far, fetched once an hour like the forecast
    ("""  const fcDay = (iso) => new Date(iso + 'T00:00:00Z').toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
""",
     """  // this month so far (scripts/holdings_month_path.py, "current"): the card's second value, from the closes of TradingView's daily chart, rebuilt every weekday
  const MPC = { d: null, busy: false, t: 0 };
  function loadMonthSoFar() {
    if (MPC.busy || (MPC.t && Date.now() - MPC.t < (MPC.d ? 3600e3 : 300e3))) return;
    MPC.busy = true;
    fetch('data/holdings_month_path.json?t=' + Math.floor(Date.now() / 600e3), { cache: 'no-cache' })
      .then((r) => (r.ok ? r.json() : null)).then((j) => { MPC.d = j && j.current ? j.current : null; }).catch(() => {})
      .finally(() => { MPC.busy = false; MPC.t = Date.now(); drawOctFc(); });
  }
  const fcDay = (iso) => new Date(iso + 'T00:00:00Z').toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
"""),
    ("""    loadMonthFc();
    const c0 = nowYM(), curKey = ymKey(c0.y, c0.m), key = MC.m || curKey;
    const F = MFC.d, rec = F && F.months ? F.months[key] : null;
""",
     """    loadMonthFc(); loadMonthSoFar();
    const c0 = nowYM(), curKey = ymKey(c0.y, c0.m), key = MC.m || curKey;
    const F = MFC.d, rec = F && F.months ? F.months[key] : null;
    const A = MPC.d && MPC.d.month === key ? MPC.d : null;     // the month so far: only for the current month
    const dShort = (iso) => new Date(iso.slice(0, 10) + 'T00:00:00Z').toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' });
    // a box with two values: as predicted at the start of the month, and the actual month so far (when it is the current month)
    const val = (tag, big, sub, cl) => { const v = document.createElement('div'); v.className = 'fc-v'; const t = document.createElement('div'); t.className = 'tag'; t.textContent = tag; const bb = document.createElement('div'); bb.className = 'big' + (cl ? ' ' + cl : ''); bb.textContent = big; const u = document.createElement('div'); u.className = 'sub'; u.textContent = sub; v.append(t, bb, u); return v; };
    const item2 = (lab, pred, act) => { const d = document.createElement('div'); d.className = 'fc-item fc-two'; const l = document.createElement('div'); l.className = 'lab'; l.textContent = lab; d.append(l, pred, act); return d; };
"""),
    ("""    const grid = document.createElement('div'); grid.className = 'fc-grid';
    grid.appendChild(item('Predicted change in ' + monthName(key), pct1(rec.pct), sek(rec.sek) + ' · from the end of ' + prevName(key) + ' to ' + fcLongDate(rec.end_date), cls(rec.pct)));
    const hi = rec.hi, lo = rec.lo;
    if (hi && lo) {
      grid.appendChild(item('Highest point in ' + monthName(key) + ' (largest increase)', fcDay(hi.date), pct1(hi.pct) + ' · ' + sek(hi.sek) + ' in total\\nsince the end of ' + prevName(key) + ' (trading day ' + hi.day + ' of ' + hi.n_days + ')', cls(hi.pct)));
      grid.appendChild(item('Lowest point in ' + monthName(key) + ' (largest decrease)', fcDay(lo.date), pct1(lo.pct) + ' · ' + sek(lo.sek) + ' in total\\nsince the end of ' + prevName(key) + ' (trading day ' + lo.day + ' of ' + lo.n_days + ')', cls(lo.pct)));
    } else {""",
     """    const grid = document.createElement('div'); grid.className = 'fc-grid';
    const hi = rec.hi, lo = rec.lo;
    if (key === curKey) {
      // the current month: each box shows the value as predicted and the actual month so far
      const tagP = 'Predicted on ' + dShort(F.made_local), tagA = A && A.last ? 'Actual so far · to the close of ' + dShort(A.last.date) : 'Actual so far';
      const none = (what) => val(tagA, '—', A ? 'No completed trading day of ' + monthName(key) + ' yet.' : (MPC.busy || !MPC.t ? 'Loading…' : 'Not available yet: ' + what + ' comes with the next weekday rebuild.'), '');
      const pt = (x) => pct1(x.pct) + ' · ' + sek(x.sek) + ' in total\\nsince the end of ' + prevName(key) + ' (trading day ' + x.day + ' of ' + x.n_days + ')';
      const ptA = (x) => pct1(x.pct) + ' · ' + sek(x.sek) + ' in total\\nsince the end of ' + prevName(key) + ' (trading day ' + x.day + ' of ' + A.n_days + ')';
      grid.appendChild(item2('Change in ' + monthName(key),
        val(tagP, pct1(rec.pct), sek(rec.sek) + ' · from the end of ' + prevName(key) + ' to ' + fcLongDate(rec.end_date), cls(rec.pct)),
        A && A.last ? val(tagA, pct1(A.last.pct), sek(A.last.sek) + ' · from the end of ' + prevName(key) + ' to ' + fcLongDate(A.last.date) + '\\n(trading day ' + A.last.day + ' of ' + A.n_days + ')', cls(A.last.pct)) : none('the month so far')));
      grid.appendChild(item2('Highest point in ' + monthName(key) + ' (largest increase)',
        hi ? val(tagP, fcDay(hi.date), pt(hi), cls(hi.pct)) : val(tagP, 'Not enough history', 'Fewer than 5 past years of this month with prices for most of your holdings.', ''),
        A && A.hi ? val(tagA, fcDay(A.hi.date), ptA(A.hi), cls(A.hi.pct)) : none('the highest close so far')));
      grid.appendChild(item2('Lowest point in ' + monthName(key) + ' (largest decrease)',
        lo ? val(tagP, fcDay(lo.date), pt(lo), cls(lo.pct)) : val(tagP, 'Not enough history', 'Fewer than 5 past years of this month with prices for most of your holdings.', ''),
        A && A.lo ? val(tagA, fcDay(A.lo.date), ptA(A.lo), cls(A.lo.pct)) : none('the lowest close so far')));
    } else {
    grid.appendChild(item('Predicted change in ' + monthName(key), pct1(rec.pct), sek(rec.sek) + ' · from the end of ' + prevName(key) + ' to ' + fcLongDate(rec.end_date), cls(rec.pct)));
    if (hi && lo) {
      grid.appendChild(item('Highest point in ' + monthName(key) + ' (largest increase)', fcDay(hi.date), pct1(hi.pct) + ' · ' + sek(hi.sek) + ' in total\\nsince the end of ' + prevName(key) + ' (trading day ' + hi.day + ' of ' + hi.n_days + ')', cls(hi.pct)));
      grid.appendChild(item('Lowest point in ' + monthName(key) + ' (largest decrease)', fcDay(lo.date), pct1(lo.pct) + ' · ' + sek(lo.sek) + ' in total\\nsince the end of ' + prevName(key) + ' (trading day ' + lo.day + ' of ' + lo.n_days + ')', cls(lo.pct)));
    } else {"""),
    ("""      grid.appendChild(item('Highest and lowest point', 'Not enough history', 'Fewer than 5 past years of this month with prices for most of your holdings.', ''));
    }
    const ac = F.accuracy || {}, pm = F.path_methods || {};""",
     """      grid.appendChild(item('Highest and lowest point', 'Not enough history', 'Fewer than 5 past years of this month with prices for most of your holdings.', ''));
    }
    }
    const ac = F.accuracy || {}, pm = F.path_methods || {};"""),
    # no total portfolio amount on the page
    ("""' and fixed until the next month starts (today’s prices and any trades since then do not change it). Portfolio then: ' + fmtSek(F.value_sek) + ' SEK in ' + F.holdings + ' holdings.');""",
     """' and fixed until the next month starts (today’s prices and any trades since then do not change it), for the ' + F.holdings + ' holdings then.');
    if (key === curKey) parts.push('Actual so far: your holdings today (today’s quantities' + (A ? ', ' + A.holdings + ' with prices' : '') + ') on each completed trading day of ' + monthName(key) + ' (a day when the US or the Swedish market is open, as the forecast counts them), at that day’s close as on TradingView’s daily chart (the exchange’s close from Yahoo Finance, split-adjusted but not adjusted for dividends) and that day’s exchange rate, measured from the end of ' + prevName(key) + '; the highest and lowest points are the highest and lowest of those closes so far. It is rebuilt every weekday after the board (latest close counted: ' + (A && A.last ? fcLongDate(A.last.date) : '—') + '); the session still trading today counts from its close. At the end of the month these are the actual change, high and low to set against the prediction.');"""),
]

CSS_OLD = "  .mix-fc .fc-item .sub::first-line { color: var(--color-fg); font-weight: 600; }\n"
CSS_NEW = CSS_OLD + """  .mix-fc .fc-two { gap: 6px; align-content: start; }
  .mix-fc .fc-two .fc-v { display: grid; gap: 1px; }
  .mix-fc .fc-two .fc-v + .fc-v { padding-top: 6px; border-top: 1px dashed var(--color-border-line); }
  .mix-fc .fc-two .tag { font-size: 0.78rem; letter-spacing: 0.02em; color: var(--color-fg-muted); }
  .mix-fc .fc-two .fc-v + .fc-v .tag { color: var(--color-fg); font-weight: 600; }
"""


def main():
    s = open(PATH, encoding="utf-8").read()
    if "const DAY_TXT = {" in s:    # scripts/patch_month_card11.py has replaced the highest and lowest point with one-day moves
        print("month card: predicted and actual so far (already superseded by patch_month_card11)"); return
    for old, new in EDITS:
        if new in s:
            continue
        if s.count(old) != 1:
            sys.exit("month card: expected one %r, found %d" % (old[:80], s.count(old)))
        s = s.replace(old, new)
    if CSS_NEW not in s:
        if s.count(CSS_OLD) != 1:
            sys.exit("month card: the card's styles are not where expected")
        s = s.replace(CSS_OLD, CSS_NEW)
    open(PATH, "w", encoding="utf-8").write(s)
    print("month card: predicted and actual so far")


if __name__ == "__main__":
    main()
