#!/usr/bin/env python3
"""Table C: a "Current status" column next to Status, like the Status column of "Rise setups in your holdings":
Reached +20% / Below invalidation / Still matching / No longer matching, judged on the latest completed close (from data/setups_forecast.json,
which can be newer than Table C's list) and the live price. Rows that were one condition short show "Now matching" or "One condition short".
Changes only Table C's column list (suOrderC)."""
PATH = "index.html"
s = open(PATH, encoding="utf-8").read()
assert "curStatusC" not in s, "already patched"


def rep(old, new):
    global s
    n = s.count(old)
    assert n == 1, (n, old[:100])
    s = s.replace(old, new)


rep("    const suOrderC = (cols) => {\n", r"""    // current status on the latest completed close and the live price (like the holdings rise table)
    const nowC = (c) => { const h = fcOfC(c); return h && h.now ? h.now : null; };
    const curStatusC = (c) => {
      const n = nowC(c), p = px(c), when = n ? ' (close of ' + dTxt(n.date) + ')' : '';
      const fresh = n && (!c.bar_date || n.date >= c.bar_date);
      const hi = Math.max(p == null ? -Infinity : p, n && n.max_close != null && n.setup_day === c.stock_entry_bar ? n.max_close : -Infinity);
      if (c._comp && c.target != null && hi >= c.target) return { r: 0, t: 'Reached +20%', cls: 'b2', tip: 'A close or the live price at or above the target (setup-day close plus 20%) since the setup day.' };
      if (c._below.length) return { r: 1, t: 'Below invalidation', cls: 'e2', tip: 'The price is under the invalidation level of: ' + c._below.map(setupName).join('; ') + '. The setup no longer holds.' };
      const m = fresh ? c.ms.filter((x) => n.match[x.setup]) : c.ms.filter((x) => x.complete);
      if (!c._comp) return m.length ? { r: 2, t: 'Now matching', cls: 'b1', tip: 'It was one condition short when the list was built; on the latest close' + when + ' it meets every condition of: ' + m.map((x) => setupName(x.setup)).join('; ') + '.' } : { r: 4, t: 'One condition short', cls: 'am', tip: 'Still one condition short' + (fresh ? ' on the latest close' + when : '') + '.' };
      if (m.length) return { r: 2, t: 'Still matching', cls: 'b1', tip: 'The latest close' + (fresh ? when : ' (when the list was built)') + ' still meets every condition of: ' + m.map((x) => setupName(x.setup)).join('; ') + '.' };
      return { r: 3, t: 'No longer matching', cls: 'n', tip: 'The latest close' + when + ' no longer meets every condition of any listed setup. The row goes at the next rebuild of the list unless the setup returns.' };
    };
    const suOrderC = (cols) => {
""")
rep("""      const add = [
        { k: 'since', label: 'This stock since the setup day',""", """      const add = [
        { k: 'cst', label: 'Current status', val: (c) => curStatusC(c).r, cell: (c) => { const x = curStatusC(c); return chipTd(x.t, x.cls, x.tip); }, tip: 'Where the stock stands now, like the Status column of “Rise setups in your holdings”: Reached +20% (a close or the live price at the target since the setup day), Below invalidation (the setup no longer holds), Still matching (the latest close meets every condition of at least one listed setup) or No longer matching. Judged on the latest completed close, which can be newer than the list, and the live price.' },
        { k: 'since', label: 'This stock since the setup day',""")
rep("const order = ['name', 'st', 'px',", "const order = ['name', 'st', 'cst', 'px',")
open(PATH, "w", encoding="utf-8").write(s)
print("patched")
