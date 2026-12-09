#!/usr/bin/env python3
"""Signal card (8 Dec 2026): five holdings under each one-day value.

  * predicted (largest one-day increase / decrease): the five holdings with the biggest typical (median) move, in their own currency, on the
    portfolio's biggest up (down) day of each of the last 36 months (data/month_forecast.json, "up.top" / "down.top", from
    scripts/holdings_month_path.py; checked out of sample in "top_check");
  * actual so far: the five holdings that moved most on that day, close against the previous close in their own currency, as on TradingView's
    daily chart (data/holdings_month_path.json, "current.up.top" / "current.down.top").

Running it again changes nothing.
"""
import sys

PATH = "index.html"

EDITS = [
    # the list under a one-day value
    ("""  const DAY_TXT = { pattern:""",
     """  // five holdings under a one-day value: predicted (typical move on such days) or actual (that day's move)
  function fcTop(v, top, up, pred) {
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
  const DAY_TXT = { pattern:"""),
    # the current month: under the predicted and the actual value
    ("""      grid.appendChild(item2('Largest one-day increase in ' + monthName(key),
        rec.up ? oneP(rec.up) : noP(), A && A.up ? oneA(A.up) : noA('gain')));
      grid.appendChild(item2('Largest one-day decrease in ' + monthName(key),
        rec.down ? oneP(rec.down) : noP(), A && A.down ? oneA(A.down) : noA('loss')));""",
     """      grid.appendChild(item2('Largest one-day increase in ' + monthName(key),
        rec.up ? fcTop(oneP(rec.up), rec.up.top, true, true) : noP(), A && A.up ? fcTop(oneA(A.up), A.up.top, true, false) : noA('gain')));
      grid.appendChild(item2('Largest one-day decrease in ' + monthName(key),
        rec.down ? fcTop(oneP(rec.down), rec.down.top, false, true) : noP(), A && A.down ? fcTop(oneA(A.down), A.down.top, false, false) : noA('loss')));"""),
    # the other months: under the predicted value
    ("""      grid.appendChild(one('Largest one-day increase in ' + monthName(key), rec.up));
      grid.appendChild(one('Largest one-day decrease in ' + monthName(key), rec.down));""",
     """      grid.appendChild(fcTop(one('Largest one-day increase in ' + monthName(key), rec.up), rec.up.top, true, true));
      grid.appendChild(fcTop(one('Largest one-day decrease in ' + monthName(key), rec.down), rec.down.top, false, true));"""),
    # the explanation
    ("""    const note = document.createElement('p'); note.className = 'hs-note'; note.textContent = parts.join(' ');
    // the explanation, folded away""",
     """    const tc = F.top_check, tr = F.top_rules || { months: 36, min_days: 12 };
    if ((rec.up && rec.up.top) || (A && A.up && A.up.top)) {
      const p1 = (v) => fcSigned(v, (q) => (q * 100).toFixed(1) + '%');
      parts.push('Five holdings under each one-day value. Predicted: the holdings with the biggest typical (median) move, each in its own currency, on your portfolio’s biggest up (down) day of each of the last ' + tr.months + ' months (holdings with at least ' + tr.min_days + ' such days of prices); point at a name to see how often it moved that way on those days.' + (tc && tc.up && tc.down ? ' Checked on ' + tc.up.months + ' past months, each picked only from the months before it: on the month’s actual biggest up day the five rose ' + p1(tc.up.top_avg) + ' on average against ' + p1(tc.up.all_avg) + ' for all holdings, and did better than the average in ' + Math.round(tc.up.beat * 100) + '% of months; on the biggest down day they fell ' + p1(tc.down.top_avg) + ' against ' + p1(tc.down.all_avg) + ' (' + Math.round(tc.down.beat * 100) + '% of months). The check uses your current holdings for the past too, which flatters it a little.' : '') + ' These are the holdings that tend to swing most with the portfolio, not a forecast for any one company: its own news (earnings, for example) can move it much more, either way.' + (key === curKey ? ' Actual so far: the five holdings that moved most on that day, close against the previous close in their own currency, as on TradingView’s daily chart.' : ''));
    }
    const note = document.createElement('p'); note.className = 'hs-note'; note.textContent = parts.join(' ');
    // the explanation, folded away"""),
    ("""  .mix-fc .fc-how .hs-note { margin-top: 6px; }
""",
     """  .mix-fc .fc-how .hs-note { margin-top: 6px; }
  .mix-fc .fc-top { margin-top: 5px; font-size: var(--cds-font-size-caption); }
  .mix-fc .fc-top-h { color: var(--color-fg-muted); }
  .mix-fc .fc-top ol { margin: 1px 0 0; padding-left: 1.15rem; display: grid; gap: 0; }
  .mix-fc .fc-top li > div { display: flex; justify-content: space-between; gap: 8px; min-width: 0; }
  .mix-fc .fc-grid > *, .mix-fc .fc-v, .mix-fc .fc-top, .mix-fc .fc-top ol, .mix-fc .fc-top li { min-width: 0; }
  .mix-fc .fc-top .nm { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; flex: 1 1 auto; }
  .mix-fc .fc-top .pc { white-space: nowrap; font-variant-numeric: tabular-nums; }
"""),
]


def main():
    s = open(PATH, encoding="utf-8").read()
    if "function fcBase(" in s:    # scripts/patch_month_card14.py has taken over the five-holding lists (prices added)
        print("month card: five holdings under each one-day value (already superseded by patch_month_card14)"); return
    for old, new in EDITS:
        if new in s:
            continue
        if s.count(old) != 1:
            sys.exit("month card 13: expected one %r, found %d" % (old[:90], s.count(old)))
        s = s.replace(old, new)
    open(PATH, "w", encoding="utf-8").write(s)
    print("month card: five holdings under each one-day value")


if __name__ == "__main__":
    main()
