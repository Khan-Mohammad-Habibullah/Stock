#!/usr/bin/env python3
"""Signal card: show the forecast boxes for the current month too ("This month" in the dropdown).
  * predicted change for the rest of the current month: from today's (live) prices to the model's predicted price at this month-end;
  * highest and lowest point: the past same-month pattern, only over the trading days still to come, measured from today.
Changes only fcMonthChanges() and drawOctFc() (added by patch_month_card5-7)."""
PATH = "index.html"
s = open(PATH, encoding="utf-8").read()
assert "current: true" not in s, "already patched"


def rep(old, new):
    global s
    n = s.count(old)
    assert n == 1, (n, old[:100])
    s = s.replace(old, new)


# 1. fcMonthChanges: also the current month (from today's price to this month-end)
rep("""    const rows = hd.data, months = laterMonths();
    if (!months.length) return null;
    const c = nowYM(), cur = ymKey(c.y, c.m);""", """    const rows = hd.data, months = laterMonths();
    const c = nowYM(), cur = ymKey(c.y, c.m);""")
rep("""      return { k, date, chg, start, pct: start ? chg / start : 0, n };
    });
    return { total, out, count: rows.length };""", """      return { k, date, chg, start, pct: start ? chg / start : 0, n };
    });
    // the current month: from today's price (live when available) to the predicted price at this month-end
    let cc = 0, cs = 0, cn = 0; const cd = {};
    rows.forEach((r) => {
      const u = unit(r), o = outlookOf(r.sym, cur), b = nowPx(r);
      if (!(u > 0) || !o || !(o.row.most_likely > 0) || !(b > 0)) return;
      cc += u * (o.row.most_likely - b); cs += u * b; cn++; cd[o.row.date] = (cd[o.row.date] || 0) + 1;
    });
    if (cn) out.unshift({ k: cur, date: Object.keys(cd).sort((x, y) => cd[y] - cd[x])[0] || null, chg: cc, start: cs, pct: cs ? cc / cs : 0, n: cn, current: true });
    return { total, out, count: rows.length };""")

# 2. drawOctFc: the current month when "This month" is picked
rep("""    const mc = MC.m ? fcMonthChanges() : null;
    const m = mc && mc.out.find((x) => x.k === MC.m);""", """    const mc = fcMonthChanges();
    const curKey = (() => { const c = nowYM(); return ymKey(c.y, c.m); })();
    const m = mc && mc.out.find((x) => x.k === (MC.m || curKey));""")
rep("""    grid.appendChild(item('Predicted change in ' + monthName(m.k), pct1(m.pct), sek(m.chg) + (m.date ? ' · by ' + fcLongDate(m.date) : ''), cls(m.chg)));""",
    """    grid.appendChild(item('Predicted change in ' + monthName(m.k) + (m.current ? ', rest of the month' : ''), pct1(m.pct), sek(m.chg) + (m.date ? (m.current ? ' · from today to ' : ' · by ') + fcLongDate(m.date) : ''), cls(m.chg)));""")
rep("""    const notes = [];
    if (!j) {""", """    const notes = [];
    // the current month: only the trading days still to come, measured from the pattern's level just before today
    let hi = p && p.hi, lo = p && p.lo, fromTxt = 'since the end of ' + prevName(m.k);
    if (p && p.enough && m.current) {
      const t = new Date(), iso = t.getFullYear() + '-' + String(t.getMonth() + 1).padStart(2, '0') + '-' + String(t.getDate()).padStart(2, '0');
      const i0 = p.dates.findIndex((d) => d >= iso);
      if (i0 < 0) { hi = lo = null; } else {
        const b = i0 > 0 ? p.med[i0 - 1] : 0;
        const rel = p.med.map((v) => (1 + v) / (1 + b) - 1);
        let ih = i0, il = i0;
        for (let i = i0; i < rel.length; i++) { if (rel[i] > rel[ih]) ih = i; if (rel[i] < rel[il]) il = i; }
        hi = { date: p.dates[ih], day: ih + 1, pct: rel[ih] }; lo = { date: p.dates[il], day: il + 1, pct: rel[il] };
        if (i0 > 0) fromTxt = 'from today';
      }
    }
    if (!j) {""")
rep("""    } else {
      const yrs = ' · in past '""", """    } else if (!hi || !lo) {
      grid.appendChild(item('Highest and lowest point', 'No trading days left', 'There are no trading days left in ' + monthName(m.k) + '.', ''));
    } else {
      const yrs = ' · in past '""")
for w in ("hi", "lo"):
    rep("fcDay(p.%s.date), pct1(p.%s.pct) + ' · ' + sek(p.%s.pct * m.start) + '\\nsince the end of ' + prevName(m.k) + ' (trading day ' + p.%s.day + ' of ' + p.n_days + ')' + yrs, cls(p.%s.pct)" % (w, w, w, w, w),
        "fcDay(%s.date), pct1(%s.pct) + ' · ' + sek(%s.pct * m.start) + '\\n' + fromTxt + ' (trading day ' + %s.day + ' of ' + p.n_days + ')' + yrs, cls(%s.pct)" % (w, w, w, w, w))
rep("""note.textContent = 'Predicted change: only the picked month, from the end of ' + prevName(m.k) + ' to the end of ' + monthName(m.k) + ', from the middle (“most likely”) month-end prices of the month-by-month model, in SEK at today’s exchange rates; the percent is a share of the portfolio’s predicted value at the start of the month.' + short +""",
    """note.textContent = (m.current ? 'Predicted change: the rest of ' + monthName(m.k) + ', from today’s prices to the end of the month' : 'Predicted change: only the picked month, from the end of ' + prevName(m.k) + ' to the end of ' + monthName(m.k)) + ', from the middle (“most likely”) month-end prices of the month-by-month model, in SEK at today’s exchange rates; the percent is a share of ' + (m.current ? 'today’s portfolio value.' : 'the portfolio’s predicted value at the start of the month.') + short +""")
rep("""(days when the US or the Swedish market is open), and the SEK amount is that percent of the predicted value at the start of the month. ' + notes.join(' ') +""",
    """(days when the US or the Swedish market is open)' + (m.current ? ', counting only the days still to come and measured from today' : '') + ', and the SEK amount is that percent of ' + (m.current ? 'today’s value' : 'the predicted value at the start of the month') + '. ' + notes.join(' ') +""")
open(PATH, "w", encoding="utf-8").write(s)
print("patched")
