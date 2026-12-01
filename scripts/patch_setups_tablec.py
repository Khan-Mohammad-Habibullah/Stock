#!/usr/bin/env python3
"""Table C (Strategy tab, "Current candidates as of the latest close"): columns in the order of "Rise setups in your holdings (+20% within
42 trading days)" on the My holdings tab, with the columns Table C did not have added: "This stock since the setup day", "Setup day" and the six
"Forecast: month 1..6" columns (the same forecast model as the holdings tables, from data/setups_forecast.json, written by holdings_setups.py).
Table C's own extra columns (why it matches, live record, own last setup, breakout, support, resistance, next earnings) follow at the end.
Changes only Table C: the column list of drawC is wrapped by suOrderC(), load() also reads the forecast file, one note and one CSS rule are added."""
PATH = "index.html"
s = open(PATH, encoding="utf-8").read()
assert "suOrderC" not in s, "already patched"


def rep(old, new):
    global s
    n = s.count(old)
    assert n == 1, (n, old[:100])
    s = s.replace(old, new)


rep("  #setups .su-ml { display: block; margin: 2px 0; }\n",
    "  #setups .su-ml { display: block; margin: 2px 0; }\n  #su-c td.su-mo { white-space: nowrap; min-width: 6.5rem; }\n")
rep('    <p class="hs-note" id="su-c-live"></p>\n', '    <p class="hs-note" id="su-c-live"></p>\n    <p class="hs-note" id="su-c-fc"></p>\n')
rep("      try { SU.cur = await getJson('data/setups.json'); } catch (e) { errs.push('the current candidates'); }\n",
    "      try { SU.cur = await getJson('data/setups.json'); } catch (e) { errs.push('the current candidates'); }\n"
    "      try { SU.fc = await getJson('data/setups_forecast.json'); } catch (e) { SU.fc = null; }\n"
    "      fcNoteC();\n")
rep("    const drawC = table('su-c', SU.C, [\n", r"""    // ---- Table C columns in the order of "Rise setups in your holdings" (My holdings tab), with setup day, change since then and the forecast
    const fcOfC = (c) => (SU.fc && SU.fc.stocks ? SU.fc.stocks[c.sym] : null);
    const fcChgC = (c, m) => { const h = fcOfC(c); return h && h.fc ? Math.exp(h.fc[m].q[1]) - 1 : null; };
    const fcCellC = (c, m) => {
      const h = fcOfC(c); if (!h || !h.fc) return td('—', 'su-mo sec');
      const x = h.fc[m], b = h.last_close;
      return lines([pxTxt(b * Math.exp(x.q[1]), c.cur) + ' (' + sgn((Math.exp(x.q[1]) - 1) * 100) + ')', pxTxt(b * Math.exp(x.q[0])) + ' – ' + pxTxt(b * Math.exp(x.q[2])), 'by ' + dTxt(x.date) + (x.kind === 'model' ? '' : ' · no-signal')], 'su-mo');
    };
    const sinceC = (c) => (c.stock_entry_close ? px(c) / c.stock_entry_close - 1 : null);
    const agoC = (c) => { const r = SU.fc && SU.fc.recent_days && SU.fc.recent_days[c.market]; if (!r || !c.stock_entry_bar || !c.bar_date) return null; const n = r.filter((d) => d > c.stock_entry_bar && d <= c.bar_date).length; return r[0] <= c.stock_entry_bar ? n : null; };
    const FC_TIP_C = (m) => 'Forecast for the close about ' + (m + 1) + ' month' + (m ? 's' : '') + ' (' + 21 * (m + 1) + ' trading days) after the latest close: the middle number, its change from the latest close, and a range that held about half of the outcomes when the model was checked. The same model as the forecast columns on the My holdings tab; a statistical estimate from past data, not a promise.';
    const suOrderC = (cols) => {
      const add = [
        { k: 'since', label: 'This stock since the setup day', cls: 'num', dir: -1, val: sinceC, cell: (c) => (sinceC(c) == null ? td('—', 'num') : lines([sgn(sinceC(c) * 100), 'from ' + pxTxt(c.stock_entry_close, c.cur)], 'num')), tip: 'Change from the close on the setup day to the latest price.' },
        { k: 'sd', label: 'Setup day', cls: 'sm', dir: -1, val: (c) => c.stock_entry_bar, cell: (c) => { if (!c.stock_entry_bar) return td('—', 'sm'); const n = agoC(c); return lines([dTxt(c.stock_entry_bar), n == null ? '' : n === 0 ? 'latest close' : n + ' trading day' + (n === 1 ? '' : 's') + ' ago'], 'sm'); }, tip: 'The day the stock’s current run of the setup started. The target, the deadline and the typical date count from it.' },
      ].concat([0, 1, 2, 3, 4, 5].map((m) => ({ k: 'f' + m, label: 'Forecast: month ' + (m + 1), cls: 'su-mo', dir: -1, val: (c) => fcChgC(c, m), cell: (c) => fcCellC(c, m), tip: FC_TIP_C(m) })));
      const all = cols.concat(add);
      const order = ['name', 'st', 'px', 'tgt', 'since', 'sd', 'typ', 'dl', 'f0', 'f1', 'f2', 'f3', 'f4', 'f5', 'market', 'setups', 'rate', 'est', 'inv', 'why', 'live', 'prev', 'brk', 'sup', 'res', 'earn'];
      const out = order.map((k) => all.find((c) => c.k === k));
      if (out.some((c) => !c) || out.length !== all.length) { console.error('Table C: column order does not match the columns'); return all; }
      return out;
    };
    function fcNoteC() {
      const el = $('su-c-fc'); if (!el) return;
      const f = SU.fc;
      if (!f) { el.textContent = 'Forecast columns: not available yet; they are written by the daily rebuild of the holdings tables (about 06:20 Stockholm time).'; return; }
      const stale = SU.cur && f.setups_built && SU.cur.built_local && f.setups_built !== SU.cur.built_local;
      el.textContent = 'Forecast columns: for each candidate, the close about 1 to 6 months (21 to 126 trading days) after its latest close, from the same model as the forecast columns of the holdings tables on the My holdings tab (fitted on data before ' + dTxt(f.cut) + ', checked unchanged since). Each cell shows the middle number with its change, a range that held about half of the outcomes, and the date. In that check the model was only slightly better than a forecast with no signals (each stock’s volatility and the average drift), so the range is the useful part; it does not forecast the market as a whole, and very volatile stocks get unreliable middle numbers. Computed ' + dTxt(f.built_local.slice(0, 10)) + ' at ' + f.built_local.slice(11, 16) + ' Stockholm time' + (stale ? '; the candidate list was rebuilt after that, so a new name shows “—” until the next rebuild.' : '.') + (f.missing && f.missing.length ? ' No forecast for ' + f.missing.length + ' candidate' + (f.missing.length === 1 ? '' : 's') + ' (no daily history).' : '');
    }
    const drawC = table('su-c', SU.C, suOrderC([
""")
rep("    ], candRows, (c) => {\n", "    ]), candRows, (c) => {\n")
open(PATH, "w", encoding="utf-8").write(s)
print("patched")
