#!/usr/bin/env python3
"""Signal card, month picked: show only THAT month's predicted change (from the previous month-end to this month-end), in percent and SEK,
not the change accumulated from today. Also show the strongest and weakest months of the next twelve (month-end date, SEK, percent).
Replaces only the block added by patch_month_card5.py (fcPortfolioPath / drawOctFc); the card's HTML and CSS stay as they are.
It is recomputed on every redraw from the current holdings (quantity x exchange rate), so a new holdings export updates it."""
PATH = "index.html"
s = open(PATH, encoding="utf-8").read()
START = "  // ---- predicted change of the whole portfolio up to the picked month-end, and where it peaks ----\n"
END = "  function drawOctMix() {\n"
assert s.count(START) == 1 and "fcMonthChanges" not in s, "not found or already patched"
a = s.index(START)
b = s.index(END, a)
NEW = r"""  // ---- predicted change of the whole portfolio within each month (previous month-end to this month-end), and the strongest/weakest month ----
  const fcLongDate = (iso) => new Date(iso + 'T00:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
  const fcSigned = (v, f) => (v > 0 ? '+' : v < 0 ? '−' : '') + f(Math.abs(v));
  function fcMonthChanges() {
    const hd = dash.data('holdings'), md = dash.data('monthly');
    if (hd.status !== 'ok' || md.status !== 'ok') return null;
    const rows = hd.data, months = laterMonths();
    if (!months.length) return null;
    const c = nowYM(), cur = ymKey(c.y, c.m);
    // SEK per unit of the holding's own price (quantity x exchange rate); stays right when the live prices move value_sek
    const unit = (r) => {
      const p0 = r.__p0 != null ? r.__p0 : (r.p_ref > 0 ? r.p_ref : Number(r.price)), v0 = r.__v0 != null ? r.__v0 : Number(r.value_sek);
      return p0 > 0 ? v0 / p0 : null;
    };
    const nowPx = (r) => (r.price_live > 0 ? r.price_live : Number(r.price));
    const total = rows.reduce((a, r) => a + Number(r.value_sek), 0);
    let prevKey = cur;
    const out = months.map((k) => {
      let chg = 0, start = 0, n = 0; const dates = {};
      rows.forEach((r) => {
        const u = unit(r), o = outlookOf(r.sym, k);
        if (!(u > 0) || !o || !(o.row.most_likely > 0)) return;
        const p = outlookOf(r.sym, prevKey);
        // start of the month: the predicted price at the previous month-end (for the first month, this month's predicted month-end, else today's price)
        const base = p && p.row.most_likely > 0 ? p.row.most_likely : nowPx(r);
        if (!(base > 0)) return;
        chg += u * (o.row.most_likely - base); start += u * base; n++;
        dates[o.row.date] = (dates[o.row.date] || 0) + 1;
      });
      prevKey = k;
      const date = Object.keys(dates).sort((x, y) => dates[y] - dates[x])[0] || null;
      return { k, date, chg, pct: start ? chg / start : 0, n };
    });
    return { total, out, count: rows.length };
  }
  function drawOctFc() {
    const box = document.getElementById('mix-oct-fc'); if (!box) return;
    const mc = MC.m ? fcMonthChanges() : null;
    const m = mc && mc.out.find((x) => x.k === MC.m);
    if (!m) { box.hidden = true; box.replaceChildren(); return; }
    const hi = mc.out.reduce((a, x) => (x.chg > a.chg ? x : a)), lo = mc.out.reduce((a, x) => (x.chg < a.chg ? x : a));
    const item = (lab, big, sub, cls) => { const d = document.createElement('div'); d.className = 'fc-item'; const l = document.createElement('div'); l.className = 'lab'; l.textContent = lab; const b = document.createElement('div'); b.className = 'big' + (cls ? ' ' + cls : ''); b.textContent = big; const u = document.createElement('div'); u.className = 'sub'; u.textContent = sub; d.append(l, b, u); return d; };
    const cls = (v) => (v > 0 ? 'pos' : v < 0 ? 'neg' : '');
    const pct1 = (v) => fcSigned(v, (x) => (x * 100).toFixed(1) + '%'), sek = (v) => fcSigned(v, (x) => fmtSek(Math.round(x)) + ' SEK');
    const when = (x) => monthName(x.k) + (x.date ? ' (month-end ' + fcLongDate(x.date) + ')' : '');
    const grid = document.createElement('div'); grid.className = 'fc-grid';
    grid.appendChild(item('Predicted change in ' + monthName(m.k), pct1(m.pct), sek(m.chg) + (m.date ? ' · by ' + fcLongDate(m.date) : ''), cls(m.chg)));
    grid.appendChild(item(hi.chg >= 0 ? 'Largest monthly increase' + (hi.k === m.k ? ' (this month)' : '') : 'Smallest monthly decrease' + (hi.k === m.k ? ' (this month)' : ''), pct1(hi.pct), sek(hi.chg) + ' · ' + when(hi), cls(hi.chg)));
    grid.appendChild(item(lo.chg < 0 ? 'Largest monthly decrease' + (lo.k === m.k ? ' (this month)' : '') : 'Smallest monthly increase' + (lo.k === m.k ? ' (this month)' : ''), pct1(lo.pct), sek(lo.chg) + ' · ' + when(lo), cls(lo.chg)));
    const note = document.createElement('p'); note.className = 'hs-note';
    const short = m.n < mc.count ? ' ' + m.n + ' of ' + mc.count + ' holdings have a prediction for this month; the rest count as unchanged.' : '';
    note.textContent = 'Only the picked month: the predicted change from the end of the month before to the end of ' + monthName(m.k) + ', not the change added up from today. For each holding it is your holding times the change in the middle (“most likely”) price of the month-by-month model over that month, in SEK at today’s exchange rates; the percent is that change as a share of the portfolio’s predicted value at the start of the month. The largest and smallest months are compared across the next ' + mc.out.length + ' months; the model gives one price per month-end, so they are dated at month-ends.' + short + ' It is recomputed from your current holdings (quantity and today’s exchange rate) whenever they change; a single month’s change depends only on the predicted month-end prices, not on today’s price. It ignores currency moves, dividends and trades, and the middle prices are only slightly better than a no-signal guess, so read it as a rough direction.';
    box.replaceChildren(grid, note); box.hidden = false;
  }
"""
s = s[:a] + NEW + s[b:]
open(PATH, "w", encoding="utf-8").write(s)
print("patched")
