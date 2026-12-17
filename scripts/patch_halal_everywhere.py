#!/usr/bin/env python3
"""index.html: the halal chip (Halal, Not halal, Doubtful, Fund) in every table that lists stocks, not only Every holding.

Same rules everywhere (halalOf, from scripts/halal.py). A shared lookup, window.__halal:
  * holdings and former holdings take the daily rebuild's screen (the fields halal and halal_why of their rows), so a stock shows the same
    chip as in Every holding and Former holdings;
  * any other stock is screened in the browser with halalOf on TradingView's screener figures (industry, market value, total debt, cash and
    short-term investments, cash and equivalents, type), read once in batches and kept in this browser for a day;
  * __halal.slot(sym) gives the chip, or an empty placeholder that is filled when the figures arrive.

This script adds the lookup after halalChip, the chip to the name cells of Tables A to C on the Strategy tab (Table D gets it when
scripts/patch_setups_m1.py copies Table C's code), the halal reading to the stocks under each sector in "Where money is moving", and updates
the explanations. The holdings setup tables, the "Setups: in all" tabs and the live "Matching now" lists get it from their own scripts
(scripts/patch_holdings_setups.py, scripts/patch_all_tabs.py, scripts/patch_live_setups.py). Running it again changes nothing.
"""
import sys

PAGE = "index.html"
BEGIN = "  // ---------- BEGIN halal lookup for every table (scripts/patch_halal_everywhere.py) ----------\n"
END = "  // ---------- END halal lookup ----------\n"

MODULE = BEGIN + r'''  // Holdings and former holdings: the daily rebuild's screen (the chip of Every holding). Any other stock: the same rules (halalOf) on
  // TradingView's screener figures, read once in batches and kept in this browser for a day. slot(sym): the chip, or a placeholder filled later.
  const HALAL = (function () {
    const KEY = 'halal-v1', DAY = 864e5;
    const COLS = ['industry', 'market_cap_basic', 'total_debt_fq', 'cash_n_short_term_invest_fq', 'cash_n_equivalents_fq', 'type'];
    const known = new Map(), want = new Set(), none = new Set();
    let cache = {}, seeded = false, timer = null, busy = false, retry = 0;
    try { cache = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (e) { cache = {}; }
    Object.keys(cache).forEach((s) => { const x = cache[s]; if (x && Date.now() - x.t < DAY) known.set(s, { halal: x.h, halal_why: x.w }); else delete cache[s]; });
    const num = (v) => (typeof v === 'number' && isFinite(v) ? v : null);
    function seed() {
      if (seeded || typeof dash === 'undefined') return;
      ['former', 'holdings'].forEach((id) => {      // holdings last: a stock that is in both takes the current row
        const d = dash.data(id);
        if (d && d.status === 'ok') { seeded = true; d.data.forEach((r) => { if (r.sym && r.halal) known.set(r.sym, { halal: r.halal, halal_why: r.halal_why, rebuild: true }); }); }
      });
    }
    function get(sym) {
      seed();
      if (!sym) return null;
      const h = known.get(sym);
      if (h) return h;
      if (!none.has(sym) && sym.indexOf(':') > 0 && !want.has(sym)) { want.add(sym); clearTimeout(timer); timer = setTimeout(load, 250); }
      return null;
    }
    async function load() {
      if (busy) { clearTimeout(timer); timer = setTimeout(load, 1000); return; }
      const syms = Array.from(want).filter((s) => !known.has(s));
      want.clear();
      if (!syms.length) return;
      busy = true;
      let got = 0, failed = false;
      for (let i = 0; i < syms.length; i += 200) {
        const part = syms.slice(i, i + 200);
        try {
          const res = await fetch('https://scanner.tradingview.com/global/scan', { method: 'POST', headers: { 'Content-Type': 'text/plain;charset=UTF-8' }, body: JSON.stringify({ symbols: { tickers: part }, columns: COLS }) });
          if (!res.ok) throw new Error('HTTP ' + res.status);
          const j = await res.json(), seen = new Set();
          (j.data || []).forEach((x) => {
            const d = x.d; seen.add(x.s);
            if (known.has(x.s)) return;
            const h = halalOf({ industry: d[0], mcap: num(d[1]), debt: num(d[2]), cash: num(d[3]), cashEq: num(d[4]), fund: d[5] === 'fund' });
            known.set(x.s, h); cache[x.s] = { h: h.halal, w: h.halal_why, t: Date.now() }; got++;
          });
          part.forEach((s) => { if (!seen.has(s)) none.add(s); });     // TradingView does not know the symbol: no chip
        } catch (e) { failed = true; part.forEach((s) => want.add(s)); }
      }
      busy = false;
      try { localStorage.setItem(KEY, JSON.stringify(cache)); } catch (e) { /* storage full or off: kept for this visit */ }
      if (failed && retry < 3) { retry++; clearTimeout(timer); timer = setTimeout(load, 60000); }
      if (got) { fill(); window.dispatchEvent(new Event('halal-data')); }
    }
    function fill(root) {
      (root || document).querySelectorAll('.hl-wrap[data-halal-sym]').forEach((w) => {
        if (w.firstChild) return;
        const s = w.dataset.halalSym, h = known.get(s), c = h ? halalChip(h, s) : null;
        if (c) w.replaceWith(c);
      });
    }
    function slot(sym) {
      const h = get(sym);
      if (h) return halalChip(h, sym);
      const w = document.createElement('span'); w.className = 'hl-wrap'; w.dataset.halalSym = sym || '';
      return w;
    }
    const color = (v) => ({ 'Halal': 'var(--color-ok)', 'Not halal': 'var(--color-bad)', 'Doubtful': 'var(--series-1)' }[v] || 'var(--color-fg-muted)');
    return { get, slot, fill, color };
  })();
  window.__halal = HALAL;
  window.addEventListener('halal-data', () => { try { drawFlows(); } catch (e) { /* the money-flow chart is not drawn yet */ } });
''' + END

ANCHOR = "\n  // ---------- Candle touch column: the daily candle against the 200- and 50-day averages (events kept for 5 sessions) ----------\n"

CSS_OLD = "  .hl-wrap { display: block; margin-top: 3px; line-height: 1.2; }\n"
CSS_NEW = "  .hl-wrap { display: block; margin-top: 3px; line-height: 1.2; }\n  .hl-wrap:empty { display: none; }\n"

# Tables A to C (and Table D once copied): the name cell
NAME_OLD = """      const tk = document.createElement('span'); tk.className = 'tk'; tk.textContent = sym.split(':')[1];
      c.append(b, document.createTextNode(' '), tk); return c;
    };"""
NAME_NEW = """      const tk = document.createElement('span'); tk.className = 'tk'; tk.textContent = sym.split(':')[1];
      c.append(b, document.createTextNode(' '), tk);
      if (window.__halal) c.appendChild(window.__halal.slot(sym));   // the halal chip, the same rules as Every holding
      return c;
    };"""

# "Where money is moving": the halal reading after each stock under a sector, and in the hover panel
FLOW_OLD = """          t.append('tspan').style('fill', 'var(--color-fg-muted)').text(' ' + p.ticker + (p.owned ? ', yours' : ''));
"""
FLOW_NEW = """          t.append('tspan').style('fill', 'var(--color-fg-muted)').text(' ' + p.ticker + (p.owned ? ', yours' : ''));
          const hh = HALAL.get(p.sym);
          if (hh && hh.halal !== 'Not screened') t.append('tspan').style('fill', HALAL.color(hh.halal)).style('font-weight', 600).text(' ' + hh.halal);
"""
TIP_OLD = """        pl.forEach((p) => line(arrow(p.stock_flow) + ' ' + p.full_name + ' (' + p.ticker + ')' + (p.owned ? ', you own it' : '') + ': '"""
TIP_NEW = """        pl.forEach((p) => line(arrow(p.stock_flow) + ' ' + p.full_name + ' (' + p.ticker + ')' + (p.owned ? ', you own it' : '') + ((HALAL.get(p.sym) || {}).halal && HALAL.get(p.sym).halal !== 'Not screened' ? ' · ' + HALAL.get(p.sym).halal : '') + ': '"""

NOTE_OLD = "Funds are marked <b>Fund</b> and not screened. The share of income from interest (5% in the AAOIFI standard) is not checked, and the ratios use today's market value, so Musaffa and this estimate can differ. Updated with the daily rebuild.</p>"
NOTE_NEW = "Funds are marked <b>Fund</b> and not screened. The share of income from interest (5% in the AAOIFI standard) is not checked, and the ratios use today's market value, so Musaffa and this estimate can differ. Updated with the daily rebuild. The same chip appears in every table that lists stocks (the setup tables, “Setups: in all”, Former holdings, the Strategy tab and the stocks under each sector in “Where money is moving”): your holdings and former holdings always show this table's result, and other stocks are screened with the same rules on TradingView's figures in your browser, refreshed once a day.</p>"
METHOD_OLD = "It runs on TradingView's industry and balance-sheet figures in the daily rebuild for your holdings and live in the browser for the Strategy tab and the lookup."
METHOD_NEW = "It runs on TradingView's industry and balance-sheet figures in the daily rebuild for your holdings and former holdings, and in the browser, with the same rules, for every other stock the board lists: the Strategy tab's screen, setup tables and lookup, the stocks under each sector in “Where money is moving”, and the setup tables of other stocks (read once and kept in the browser for a day). A holding shows the rebuild's result wherever it appears, so its chip is the same in every tab. Crypto coins are not screened: the rules are for company shares."


def rep(s, old, new, where=None, count=1):
    if new in s:
        return s
    n = s.count(old)
    if n != count:
        sys.exit("expected %d of %r, found %d" % (count, old[:90], n))
    return s.replace(old, new)


def main():
    s = open(PAGE, encoding="utf-8").read()
    if BEGIN in s:
        i, j = s.index(BEGIN), s.index(END) + len(END)
        s = s[:i] + s[j:]
    if s.count(ANCHOR) != 1:
        sys.exit("anchor for the halal lookup not found")
    s = s.replace(ANCHOR, "\n" + MODULE + ANCHOR[1:], 1)
    s = rep(s, CSS_OLD, CSS_NEW)
    # the name cells of Tables A to C: only in Table C's own code (Table D is rebuilt from it by scripts/patch_setups_m1.py)
    cut = s.index("  // BEGIN Table D (scripts/patch_setups_m1.py)") if "  // BEGIN Table D (scripts/patch_setups_m1.py)" in s else len(s)
    head, tail = s[:cut], s[cut:]
    head = rep(head, NAME_OLD, NAME_NEW)
    s = head + tail
    s = rep(s, FLOW_OLD, FLOW_NEW)
    s = rep(s, TIP_OLD, TIP_NEW)
    s = s.replace(NOTE_NEW.replace('“Setups: in all”', '“Setups: in both”'), NOTE_NEW)   # the note before the in-both tabs were removed (17 Dec 2026)
    s = rep(s, NOTE_OLD, NOTE_NEW)
    s = rep(s, METHOD_OLD, METHOD_NEW)
    open(PAGE, "w", encoding="utf-8").write(s)
    print("halal everywhere: lookup %d characters" % len(MODULE))


if __name__ == "__main__":
    main()
