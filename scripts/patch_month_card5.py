#!/usr/bin/env python3
"""Signal card (the "<month> signal" card at the top): when a later month is picked, also show the portfolio's predicted change to that
month-end (percent and SEK) and the month-end where the predicted gain is highest (and, if there is a loss, lowest), with date, SEK and percent.
Added next to the existing card only: new element #mix-oct-fc, new CSS (.mix-fc), a drawOctFc() call from drawOctMix(). Nothing else changes."""
PATH = "index.html"
s = open(PATH, encoding="utf-8").read()
assert "mix-oct-fc" not in s, "already patched"


def rep(old, new, cnt=1):
    global s
    n = s.count(old)
    assert n == cnt, f"expected {cnt}, found {n}: {old[:90]!r}"
    s = s.replace(old, new)


rep('''        <div class="mix-legend" id="leg-oct"></div>
      </div>
    </div>
''', '''        <div class="mix-legend" id="leg-oct"></div>
      </div>
      <div class="mix-fc" id="mix-oct-fc" hidden></div>
    </div>
''')

rep("  #mix-oct { align-content: start; }\n", """  #mix-oct { align-content: start; }
  .mix-fc { display: grid; gap: var(--cds-gap-sm); border-top: 1px solid var(--color-border-line); padding-top: var(--cds-gap-md); }
  .mix-fc[hidden] { display: none; }
  .mix-fc .fc-grid { display: grid; gap: var(--cds-gap-sm); grid-template-columns: repeat(auto-fit, minmax(11rem, 1fr)); }
  .mix-fc .fc-item { display: grid; gap: 2px; font-size: var(--cds-font-size-caption); }
  .mix-fc .fc-item .lab { color: var(--color-fg-muted); }
  .mix-fc .fc-item .big { font-family: var(--font-anthropic-serif); font-size: var(--cds-font-size-heading); font-variant-numeric: tabular-nums; }
  .mix-fc .fc-item .sub { color: var(--color-fg-muted); font-variant-numeric: tabular-nums; }
""")

rep("  function drawOctMix() {\n    syncMixMonth();\n", """  // ---- predicted change of the whole portfolio up to the picked month-end, and where it peaks ----
  const fcLongDate = (iso) => new Date(iso + 'T00:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
  const fcSigned = (v, f) => (v > 0 ? '+' : v < 0 ? '−' : '') + f(Math.abs(v));
  function fcPortfolioPath(upTo) {
    const hd = dash.data('holdings'), md = dash.data('monthly');
    if (hd.status !== 'ok' || md.status !== 'ok') return null;
    const rows = hd.data, total = rows.reduce((a, r) => a + Number(r.value_sek), 0);
    const months = laterMonths().filter((k) => k <= upTo);
    const path = months.map((k) => {
      let chg = 0, n = 0; const dates = {};
      rows.forEach((r) => {
        const o = outlookOf(r.sym, k), px = Number(r.price);
        if (!o || !(px > 0) || !(o.row.most_likely > 0)) return;
        chg += Number(r.value_sek) * (o.row.most_likely / px - 1);   // today's value in SEK times the holding's predicted change to that month-end
        n++; dates[o.row.date] = (dates[o.row.date] || 0) + 1;
      });
      const date = Object.keys(dates).sort((a, b) => dates[b] - dates[a])[0] || null;
      return { k, date, chg, pct: total ? chg / total : 0, n };
    });
    return { total, path, count: rows.length };
  }
  function drawOctFc() {
    const box = document.getElementById('mix-oct-fc'); if (!box) return;
    const pp = MC.m ? fcPortfolioPath(MC.m) : null;
    if (!pp || !pp.path.length) { box.hidden = true; box.replaceChildren(); return; }
    const last = pp.path[pp.path.length - 1];
    const hi = pp.path.reduce((a, x) => (x.chg > a.chg ? x : a)), lo = pp.path.reduce((a, x) => (x.chg < a.chg ? x : a));
    const item = (lab, big, sub, cls) => { const d = document.createElement('div'); d.className = 'fc-item'; const l = document.createElement('div'); l.className = 'lab'; l.textContent = lab; const b = document.createElement('div'); b.className = 'big' + (cls ? ' ' + cls : ''); b.textContent = big; const u = document.createElement('div'); u.className = 'sub'; u.textContent = sub; d.append(l, b, u); return d; };
    const cls = (v) => (v > 0 ? 'pos' : v < 0 ? 'neg' : '');
    const pct1 = (v) => fcSigned(v, (x) => (x * 100).toFixed(1) + '%'), sek = (v) => fcSigned(v, (x) => fmtSek(x) + ' SEK');
    const grid = document.createElement('div'); grid.className = 'fc-grid';
    grid.appendChild(item('Predicted change by ' + monthName(last.k) + (last.date ? ' (' + fcLongDate(last.date) + ')' : ''), pct1(last.pct), sek(last.chg) + ' on today’s ' + fmtSek(pp.total) + ' SEK', cls(last.pct)));
    if (hi.chg > 0) grid.appendChild(item('Highest point' + (hi.k === last.k ? ' (the picked month-end)' : ''), pct1(hi.pct), sek(hi.chg) + (hi.date ? ' · ' + fcLongDate(hi.date) : ''), 'pos'));
    else grid.appendChild(item('Highest point', 'No gain', 'The predicted change is below zero at every month-end up to ' + monthName(last.k) + '.', ''));
    if (lo.chg < 0) grid.appendChild(item('Lowest point' + (lo.k === last.k ? ' (the picked month-end)' : ''), pct1(lo.pct), sek(lo.chg) + (lo.date ? ' · ' + fcLongDate(lo.date) : ''), 'neg'));
    const note = document.createElement('p'); note.className = 'hs-note';
    const short = pp.path.reduce((a, x) => Math.min(a, x.n), pp.count);
    note.textContent = 'The sum, over your holdings, of each holding’s value in SEK times its predicted change from today’s price to the middle (“most likely”) price of the month-by-month model, as a share of today’s portfolio value' + (short < pp.count ? ' (' + short + ' of ' + pp.count + ' holdings have a prediction; the rest count as unchanged)' : '') + '. The highest and lowest points can only fall on a month-end, because the model gives one price per month-end. It ignores currency moves, dividends and any trades, and the middle prices are only slightly better than a no-signal guess, so read it as a rough direction, not a forecast of what the portfolio will be worth.';
    box.replaceChildren(grid, note); box.hidden = false;
  }
  function drawOctMix() {
    syncMixMonth();
    drawOctFc();
""")
open(PATH, "w", encoding="utf-8").write(s)
print("patched")
