#!/usr/bin/env python3
"""Signal card (8 Dec 2026): the second and third box show the month's largest ONE-DAY increase and decrease (the day, and that day's own move
against the close of the trading day before it, in percent and SEK), not the highest and lowest point of the running total since the month
started. The first box stays the cumulative change over the month.

  * predicted: data/month_forecast.json, "up" and "down" of each month (scripts/month_forecast.py, from scripts/holdings_month_path.py,
    "day_methods": the methods that were most accurate on past months);
  * actual so far (the current month): data/holdings_month_path.json, "current": "up" and "down" (each completed day's "chg" and "chg_sek").

Running it again changes nothing.
"""
import sys

PATH = "index.html"

EDITS = [
    # descriptions of the one-day methods, next to the existing ones
    ("""    same_month: 'the typical highest (lowest) point in past years’ same month', all_months: 'the typical highest (lowest) point of the last three years’ months', volatility: 'the size a random walk with the portfolio’s recent volatility typically reaches' };
""",
     """    same_month: 'the typical highest (lowest) point in past years’ same month', all_months: 'the typical highest (lowest) point of the last three years’ months', volatility: 'the size a random walk with the portfolio’s recent volatility typically reaches' };
  // the month's largest one-day increase and decrease (scripts/holdings_month_path.py, "day_methods")
  const DAY_TXT = { pattern: 'the day with the best (worst) typical move in past years’ same month', often: 'the day that most often had the month’s biggest gain (loss) in past years’ same month',
    first: 'the month’s first trading day', mid: 'the middle of the month', last: 'the month’s last trading day', us_jobs: 'the day of the US jobs report, usually the first Friday', opex: 'the monthly options expiry on the third Friday' };
  const SIZE_TXT = { volatility: 'the biggest one-day move that a random walk with the portfolio’s recent volatility typically has in a month', scaled: 'the typical biggest one-day move of the last three years’ months, scaled to today’s volatility',
    same_month: 'the typical biggest one-day move in past years’ same month', all_months: 'the typical biggest one-day move of the last three years’ months', last_month: 'last month’s biggest one-day move' };
"""),
    # the current month: box 1 cumulative, boxes 2 and 3 one-day moves (predicted and actual so far)
    ("""      grid.appendChild(item2('Change in ' + monthName(key),
        val(tagP, pct1(rec.pct), sek(rec.sek) + ' · from the end of ' + prevName(key) + ' to ' + fcLongDate(rec.end_date), cls(rec.pct)),
        A && A.last ? val(tagA, pct1(A.last.pct), sek(A.last.sek) + ' · from the end of ' + prevName(key) + ' to ' + fcLongDate(A.last.date) + '\\n(trading day ' + A.last.day + ' of ' + A.n_days + ')', cls(A.last.pct)) : none('the month so far')));
      grid.appendChild(item2('Highest point in ' + monthName(key) + ' (largest increase)',
        hi ? val(tagP, fcDay(hi.date), pt(hi), cls(hi.pct)) : val(tagP, 'Not enough history', 'Fewer than 5 past years of this month with prices for most of your holdings.', ''),
        A && A.hi ? val(tagA, fcDay(A.hi.date), ptA(A.hi), cls(A.hi.pct)) : none('the highest close so far')));
      grid.appendChild(item2('Lowest point in ' + monthName(key) + ' (largest decrease)',
        lo ? val(tagP, fcDay(lo.date), pt(lo), cls(lo.pct)) : val(tagP, 'Not enough history', 'Fewer than 5 past years of this month with prices for most of your holdings.', ''),
        A && A.lo ? val(tagA, fcDay(A.lo.date), ptA(A.lo), cls(A.lo.pct)) : none('the lowest close so far')));
""",
     """      grid.appendChild(item2('Change in ' + monthName(key) + ' (cumulative)',
        val(tagP, pct1(rec.pct), sek(rec.sek) + ' · for the whole month\\nfrom the end of ' + prevName(key) + ' to ' + fcLongDate(rec.end_date), cls(rec.pct)),
        A && A.last ? val(tagA, pct1(A.last.pct), sek(A.last.sek) + ' · cumulative so far\\nfrom the end of ' + prevName(key) + ' to ' + fcLongDate(A.last.date) + ' (trading day ' + A.last.day + ' of ' + A.n_days + ')', cls(A.last.pct)) : none('the month so far')));
      // one day's own move: against the close of the trading day before it, not the total since the month started
      const tagP1 = F.days_added ? 'Predicted from the close of ' + dShort(F.base_date) : tagP;
      const oneP = (x) => val(tagP1, fcDay(x.date), pct1(x.pct) + ' · ' + sek(x.sek) + ' on that day\\n(trading day ' + x.day + ' of ' + (x.n_days || '?') + ', against the close the day before)', cls(x.pct));
      const oneA = (x) => val(tagA, fcDay(x.date), pct1(x.chg) + ' · ' + sek(x.chg_sek) + ' on that day\\n(trading day ' + x.day + ' of ' + A.n_days + ', against the close the day before)', cls(x.chg));
      const noP = () => val(tagP1, 'Not available', F.months && Object.values(F.months).some((v) => v.up) ? 'Fewer than 5 past years of this month with prices for most of your holdings.' : 'Added with the next forecast run (from the same data as the forecast).', '');
      const noA = (what) => (A && A.last && A.days && A.days.length && A.days[0].chg != null ? val(tagA, '—', 'No day with a ' + what + ' yet this month.', '') : none('the one-day ' + what + ' so far'));
      grid.appendChild(item2('Largest one-day increase in ' + monthName(key),
        rec.up ? oneP(rec.up) : noP(), A && A.up ? oneA(A.up) : noA('gain')));
      grid.appendChild(item2('Largest one-day decrease in ' + monthName(key),
        rec.down ? oneP(rec.down) : noP(), A && A.down ? oneA(A.down) : noA('loss')));
"""),
    # the other months (outlook): the same three boxes with the predicted values only
    ("""    grid.appendChild(item('Predicted change in ' + monthName(key), pct1(rec.pct), sek(rec.sek) + ' · from the end of ' + prevName(key) + ' to ' + fcLongDate(rec.end_date), cls(rec.pct)));
    if (hi && lo) {
      grid.appendChild(item('Highest point in ' + monthName(key) + ' (largest increase)', fcDay(hi.date), pct1(hi.pct) + ' · ' + sek(hi.sek) + ' in total\\nsince the end of ' + prevName(key) + ' (trading day ' + hi.day + ' of ' + hi.n_days + ')', cls(hi.pct)));
      grid.appendChild(item('Lowest point in ' + monthName(key) + ' (largest decrease)', fcDay(lo.date), pct1(lo.pct) + ' · ' + sek(lo.sek) + ' in total\\nsince the end of ' + prevName(key) + ' (trading day ' + lo.day + ' of ' + lo.n_days + ')', cls(lo.pct)));
    } else {
      grid.appendChild(item('Highest and lowest point', 'Not enough history', 'Fewer than 5 past years of this month with prices for most of your holdings.', ''));
    }""",
     """    grid.appendChild(item('Predicted change in ' + monthName(key) + ' (cumulative)', pct1(rec.pct), sek(rec.sek) + ' · for the whole month\\nfrom the end of ' + prevName(key) + ' to ' + fcLongDate(rec.end_date), cls(rec.pct)));
    if (rec.up && rec.down) {
      const one = (lab, x) => item(lab, fcDay(x.date), pct1(x.pct) + ' · ' + sek(x.sek) + ' on that day\\n(trading day ' + x.day + ' of ' + (x.n_days || '?') + ', against the close the day before)', cls(x.pct));
      grid.appendChild(one('Largest one-day increase in ' + monthName(key), rec.up));
      grid.appendChild(one('Largest one-day decrease in ' + monthName(key), rec.down));
    } else {
      grid.appendChild(item('Largest one-day increase and decrease', 'Not available', Object.values(F.months || {}).some((v) => v.up) ? 'Fewer than 5 past years of this month with prices for most of your holdings.' : 'Added with the next forecast run (from the same data as the forecast).', ''));
    }"""),
    # the note: what "actual so far" means for the one-day boxes
    ("""measured from the end of ' + prevName(key) + '; the highest and lowest points are the highest and lowest of those closes so far. It is rebuilt""",
     """measured from the end of ' + prevName(key) + ' for the cumulative change; the largest one-day increase and decrease are the completed days with the biggest gain and loss against the close of the trading day before, so far. It is rebuilt"""),
    ("""'); the session still trading today counts from its close. At the end of the month these are the actual change, high and low to set against the prediction.');""",
     """'); the session still trading today counts from its close. At the end of the month these are the actual change and the actual largest one-day moves to set against the prediction.');"""),
    # the note: how the one-day figures are made (replaces the explanation of the highest and lowest point of the running total)
    ("""    if (pm.hi && pm.lo) {
      const dmh = (hi && hi.date_method) || pm.hi.date_method, dml = (lo && lo.date_method) || pm.lo.date_method;
      parts.push('Highest and lowest point: the methods that were most accurate on ' + pm.months + ' past months (' + monthName(pm.first) + ' to ' + monthName(pm.last) + ', each judged with only earlier data), with two different days for the high and the low. Day of the high: ' + METHOD_TXT[dmh] + ' (on average ' + pm.hi.days_off[dmh].toFixed(1) + ' trading days off); day of the low: ' + METHOD_TXT[dml] + ' (' + pm.lo.days_off[dml].toFixed(1) + ' days off); size of the high: ' + METHOD_TXT[pm.hi.amt_method] + ' (on average ' + (pm.hi.amt_err[pm.hi.amt_method] * 100).toFixed(1) + ' points off); size of the low: ' + METHOD_TXT[pm.lo.amt_method] + ' (' + (pm.lo.amt_err[pm.lo.amt_method] * 100).toFixed(1) + ' points off). The amounts are the portfolio’s total gain or loss in SEK at that point, measured from the end of the previous month. The exact day of a month’s high or low is close to unpredictable, so read the dates as rough.');
    }
""",
     """    const dm = F.day_methods;
    if (dm && dm.up && dm.down && rec.up && rec.down) {
      const pc = (v) => Math.round(v * 100) + '%', pts = (v) => (v * 100).toFixed(1);
      const du = rec.up.date_method, dd = rec.down.date_method, su = rec.up.size_method, sd = rec.down.size_method;
      parts.push('Largest one-day increase and decrease: the day with the biggest gain (loss) and the size of that day’s own move, against the close of the trading day before (not the total since the month started), by the methods that were most accurate on ' + dm.months + ' past months (' + monthName(dm.first) + ' to ' + monthName(dm.last) + ', each judged with only earlier data, with the holdings run through the past prices). Day of the increase: ' + DAY_TXT[du] + ' (within one trading day of the actual day in ' + pc(dm.up.hit1[du]) + ' of those months; a day picked at random: about ' + pc(dm.up.chance1) + '); day of the decrease: ' + DAY_TXT[dd] + ' (' + pc(dm.down.hit1[dd]) + ', at random about ' + pc(dm.down.chance1) + '). ' + (su === sd ? 'Size of both: ' + SIZE_TXT[su] + ', the way with the smallest error on the gains and the losses together (on average ' + pts(dm.up.size_err[su]) + ' points off for the gain and ' + pts(dm.down.size_err[sd]) + ' for the loss; the actual biggest one-day gain was typically ' + pct1(dm.up.actual_median) + ' and the biggest loss ' + pct1(dm.down.actual_median) + ').' : 'Size of the increase: ' + SIZE_TXT[su] + ' (on average ' + pts(dm.up.size_err[su]) + ' points off; the actual biggest one-day gain was typically ' + pct1(dm.up.actual_median) + '); size of the decrease: ' + SIZE_TXT[sd] + ' (' + pts(dm.down.size_err[sd]) + ' points off; typically ' + pct1(dm.down.actual_median) + ').') + ' The SEK amount is that day’s move on the portfolio’s value at the end of the previous month. The day of a month’s biggest one-day move is close to unpredictable (such days usually come from news: earnings, inflation figures, central-bank decisions), so read the dates as rough.' + (F.days_added ? ' These one-day figures were added to the forecast on ' + fcLongDate(F.days_added.made.slice(0, 10)) + ', worked out only from prices up to the close of ' + fcLongDate(F.days_added.data_to) + (F.days_added.same_holdings ? ' and the holdings of that day' : '') + ', so they are what the forecast would have said when it was made.' : ''));
    }
"""),
    # 8 Dec, later: one size method for both sides (the page may still have the first version of the note)
    ("""'). Size of the increase: ' + SIZE_TXT[su] + ' (on average ' + pts(dm.up.size_err[su]) + ' points off; the actual biggest one-day gain was typically ' + pct1(dm.up.actual_median) + '); size of the decrease: ' + SIZE_TXT[sd] + ' (' + pts(dm.down.size_err[sd]) + ' points off; typically ' + pct1(dm.down.actual_median) + '). The SEK amount""",
     """'). ' + (su === sd ? 'Size of both: ' + SIZE_TXT[su] + ', the way with the smallest error on the gains and the losses together (on average ' + pts(dm.up.size_err[su]) + ' points off for the gain and ' + pts(dm.down.size_err[sd]) + ' for the loss; the actual biggest one-day gain was typically ' + pct1(dm.up.actual_median) + ' and the biggest loss ' + pct1(dm.down.actual_median) + ').' : 'Size of the increase: ' + SIZE_TXT[su] + ' (on average ' + pts(dm.up.size_err[su]) + ' points off; the actual biggest one-day gain was typically ' + pct1(dm.up.actual_median) + '); size of the decrease: ' + SIZE_TXT[sd] + ' (' + pts(dm.down.size_err[sd]) + ' points off; typically ' + pct1(dm.down.actual_median) + ').') + ' The SEK amount"""),
    ("""us_jobs: 'the day of the US jobs report (usually the first Friday)', opex: 'the monthly options expiry (the third Friday)' };""",
     """us_jobs: 'the day of the US jobs report, usually the first Friday', opex: 'the monthly options expiry on the third Friday' };"""),
]
# an edit is also done when one of these is on the page (a later edit above changed part of its result)
DONE_ALSO = {"  const DAY_TXT = { pattern:": True, "      const tagP1 = F.days_added ?": True, "      const one = (lab, x) => item(lab, fcDay(x.date),": True, "    const dm = F.day_methods;\n    if (dm && dm.up && dm.down && rec.up && rec.down) {": True}


def main():
    s = open(PATH, encoding="utf-8").read()
    for old, new in EDITS:
        if new in s or any(k in new and k in s for k in DONE_ALSO):
            continue
        if s.count(old) != 1:
            sys.exit("month card 11: expected one %r, found %d" % (old[:90], s.count(old)))
        s = s.replace(old, new)
    open(PATH, "w", encoding="utf-8").write(s)
    print("month card: largest one-day increase and decrease")


if __name__ == "__main__":
    main()
