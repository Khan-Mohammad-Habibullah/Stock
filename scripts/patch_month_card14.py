#!/usr/bin/env python3
"""Signal card (9 Dec 2026): a price with each of the five holdings under the one-day values, in the stock's own currency (TradingView's
daily chart):

  * actual so far: the stock's close on that day ("closed 45.30 USD"), from data/holdings_month_path.json ("current.up.top" / "down.top");
  * predicted: about the close of the trading day before that day, plus the stock's typical move ("≈ 41.20 USD"). While the day is still
    ahead the base is the latest close counted; once it has passed, the close of the day before, and the stock's actual close that day is
    shown next to it. The closes come from "current.px" (each holding's close at the month-end before and on each completed day).
    A holding sold since the forecast was made shows no price.
Running it again changes nothing. (patch_month_card13.py stands aside once this has run.)
"""
import sys

PATH = "index.html"

OLD_FN = """  function fcTop(v, top, up, pred) {
    if (!top || !top.length) return v;
    const w = document.createElement('div'); w.className = 'fc-top';
    const h = document.createElement('div'); h.className = 'fc-top-h';
    h.textContent = pred ? (up ? 'Likely to rise most that day' : 'Likely to fall most that day') : (up ? 'Rose most that day' : 'Fell most that day');
    const ol = document.createElement('ol');
    top.forEach((z) => {
      const li = document.createElement('li'), row = document.createElement('div'), nm = document.createElement('span'), pc = document.createElement('span');
      nm.className = 'nm'; nm.textContent = z.name;
      pc.className = 'pc ' + (z.pct > 0 ? 'pos' : 'neg'); pc.textContent = fcSigned(z.pct, (q) => (q * 100).toFixed(1) + '%');
      li.title = pred
        ? z.name + ': typical (median) move ' + pc.textContent + ' on your portfolio’s biggest ' + (up ? 'up' : 'down') + ' day of the month; it ' + (up ? 'rose' : 'fell') + ' on ' + Math.round(z.hit * 100) + '% of ' + z.n + ' such days (last 36 months, in its own currency)'
        : z.name + ': ' + pc.textContent + ' that day (close against its previous close, in its own currency, as on TradingView’s daily chart)';
      row.append(nm, pc); li.appendChild(row); ol.appendChild(li);
    });
    w.append(h, ol); v.appendChild(w); return v;
  }
"""

NEW_FN = """  // the price that goes with each of the five, in the stock's own currency (TradingView's daily chart): for an actual day its close that day;
  // for a predicted day about the close of the trading day before it (the latest close counted while the day is still ahead) plus the
  // typical move, from the month-so-far closes (MPC.d.px)
  const fcPx = (v, cur) => (v == null || !isFinite(v) ? '' : v.toLocaleString('en-GB', { minimumFractionDigits: 2, maximumFractionDigits: v < 1 ? 4 : 2 }) + (cur ? ' ' + cur : ''));
  const fcDd = (iso) => new Date(iso + 'T00:00:00Z').toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' });
  function fcBase(sym, day) {
    const P = MPC.d && MPC.d.px;
    if (!P || !day || !P.c[sym]) return null;
    const ds = P.dates, cs = P.c[sym];
    let k = -1;
    for (let t = 0; t < ds.length; t++) if (ds[t] < day && cs[t] != null) k = t;
    if (k < 0) return null;
    const i = ds.indexOf(day);
    return { base: cs[k], bday: ds[k], act: i >= 0 ? cs[i] : null, cur: P.cur[sym] };
  }
  function fcTop(v, top, up, pred, day) {
    if (!top || !top.length) return v;
    const w = document.createElement('div'); w.className = 'fc-top';
    const h = document.createElement('div'); h.className = 'fc-top-h';
    h.textContent = pred ? (up ? 'Likely to rise most that day' : 'Likely to fall most that day') : (up ? 'Rose most that day' : 'Fell most that day');
    const ol = document.createElement('ol');
    top.forEach((z) => {
      const li = document.createElement('li'), row = document.createElement('div'), nm = document.createElement('span'), pc = document.createElement('span');
      nm.className = 'nm'; nm.textContent = z.name;
      pc.className = 'pc ' + (z.pct > 0 ? 'pos' : 'neg'); pc.textContent = fcSigned(z.pct, (q) => (q * 100).toFixed(1) + '%');
      let sub = '', tip = '';
      if (pred) {
        const b = fcBase(z.sym, day);
        if (b && b.base != null) {
          const ap = b.base * (1 + z.pct);
          sub = '≈ ' + fcPx(ap, b.cur) + (b.act != null ? ' · closed ' + fcPx(b.act, b.cur) : '');
          tip = '; about ' + fcPx(ap, b.cur) + ' that day: the close of ' + fcDd(b.bday) + ' (' + fcPx(b.base, b.cur) + (b.act == null ? ', the latest close counted' : '') + ') plus that typical move' + (b.act != null ? '; it actually closed at ' + fcPx(b.act, b.cur) + ' that day (' + fcSigned(b.act / b.base - 1, (q) => (q * 100).toFixed(1) + '%') + ')' : '');
        }
      } else if (z.close != null) {
        sub = 'closed ' + fcPx(z.close, z.cur);
        tip = ': closed at ' + fcPx(z.close, z.cur) + (z.prev != null ? ' against ' + fcPx(z.prev, z.cur) + ' the day before' : '');
      }
      li.title = pred
        ? z.name + ': typical (median) move ' + pc.textContent + ' on your portfolio’s biggest ' + (up ? 'up' : 'down') + ' day of the month; it ' + (up ? 'rose' : 'fell') + ' on ' + Math.round(z.hit * 100) + '% of ' + z.n + ' such days (last 36 months, in its own currency)' + tip
        : z.name + ': ' + pc.textContent + ' that day' + tip + ' (in its own currency, as on TradingView’s daily chart)';
      row.append(nm, pc); li.appendChild(row);
      if (sub) { const sb = document.createElement('div'); sb.className = 'sub'; sb.textContent = sub; li.appendChild(sb); }
      ol.appendChild(li);
    });
    w.append(h, ol); v.appendChild(w); return v;
  }
"""

EDITS = [
    (OLD_FN, NEW_FN),
    ("""        rec.up ? fcTop(oneP(rec.up), rec.up.top, true, true) : noP(), A && A.up ? fcTop(oneA(A.up), A.up.top, true, false) : noA('gain')));""",
     """        rec.up ? fcTop(oneP(rec.up), rec.up.top, true, true, rec.up.date) : noP(), A && A.up ? fcTop(oneA(A.up), A.up.top, true, false, A.up.date) : noA('gain')));"""),
    ("""        rec.down ? fcTop(oneP(rec.down), rec.down.top, false, true) : noP(), A && A.down ? fcTop(oneA(A.down), A.down.top, false, false) : noA('loss')));""",
     """        rec.down ? fcTop(oneP(rec.down), rec.down.top, false, true, rec.down.date) : noP(), A && A.down ? fcTop(oneA(A.down), A.down.top, false, false, A.down.date) : noA('loss')));"""),
    ("""      grid.appendChild(fcTop(one('Largest one-day increase in ' + monthName(key), rec.up), rec.up.top, true, true));
      grid.appendChild(fcTop(one('Largest one-day decrease in ' + monthName(key), rec.down), rec.down.top, false, true));""",
     """      grid.appendChild(fcTop(one('Largest one-day increase in ' + monthName(key), rec.up), rec.up.top, true, true, rec.up.date));
      grid.appendChild(fcTop(one('Largest one-day decrease in ' + monthName(key), rec.down), rec.down.top, false, true, rec.down.date));"""),
    ("""point at a name to see how often it moved that way on those days.""",
     """point at a name to see how often it moved that way on those days. The price under each name is about what it would be that day: the close of the trading day before it (the latest close counted while the day is still ahead) plus that typical move; once the day has passed, the stock’s actual close that day is shown next to it."""),
    ("""Actual so far: the five holdings that moved most on that day, close against the previous close in their own currency, as on TradingView’s daily chart.""",
     """Actual so far: the five holdings that moved most on that day, close against the previous close in their own currency, as on TradingView’s daily chart, with that day’s close. Prices are in each stock’s own currency; a holding sold since the forecast was made shows no price."""),
    ("""  .mix-fc .fc-top .pc { white-space: nowrap; font-variant-numeric: tabular-nums; }
""",
     """  .mix-fc .fc-top .pc { white-space: nowrap; font-variant-numeric: tabular-nums; }
  .mix-fc .fc-top .sub { color: var(--color-fg-muted); font-variant-numeric: tabular-nums; }
"""),
]


def main():
    s = open(PATH, encoding="utf-8").read()
    for old, new in EDITS:
        if new in s:
            continue
        if s.count(old) != 1:
            sys.exit("month card 14: expected one %r, found %d" % (old[:90], s.count(old)))
        s = s.replace(old, new)
    open(PATH, "w", encoding="utf-8").write(s)
    print("month card: prices with the five holdings")


if __name__ == "__main__":
    main()
