#!/usr/bin/env python3
"""Insider trades in the holding detail panel (11 Dec 2026).

When a holding is selected (Every holding, or a click in Overview or ETFs), the detail panel ends with "Insider trades, last 12 months"
from data/insiders.json (scripts/fetch_insiders.py, daily):
  * for US, Canadian, Swedish and German companies (and US companies held through Xetra): open-market purchases and sales by insiders
    over the last 3, 6 and 12 months (trades, insiders, value and the net value), the latest trade, and every trade of the year in a
    list that opens (date, insider, role, trade, shares, price, value);
  * for Norwegian, Danish and Finnish companies: the insider-trade notices of the year, each linked (the amounts are in the notices);
  * the source and the day it was fetched, and what the figures count. ETFs: a note that they have no insiders of their own.
"Look up any stock" (Strategy) shows the same box under its result (18 Dec 2026): for a holding from data/insiders.json, for the 70 largest
companies of each of the board's seven markets from data/insiders_more.json (scripts/fetch_insiders.py --more, daily; read only when a
stock is looked up), matching another listing of the same company by its ticker and market; for any other stock, where its insider
trades are published (OpenInsider, Finansinspektionen, BaFin, SEDI, Oslo Børs NewsWeb or Nasdaq Nordic).
Running it again changes nothing.
"""
import sys

PATH = "index.html"
MARK = "<!-- BEGIN insider trades (patch_insiders.py) -->"
END = "<!-- END insider trades -->"

HELPERS = MARK + """
<style>
  /* insider trades in the holding detail panel (scripts/patch_insiders.py) */
  .insx { grid-column: 1 / -1; margin-top: var(--cds-gap-md); grid-template-columns: minmax(0, 1fr); min-width: 0; max-width: 100%; }
  .insx > *, .insx details { min-width: 0; max-width: 100%; }
  .insx table { border-collapse: collapse; font-size: var(--cds-font-size-caption); font-variant-numeric: tabular-nums; }
  .insx th, .insx td { text-align: left; padding: 3px 12px 3px 0; vertical-align: top; border-bottom: 1px solid var(--color-border-line); }
  .insx th { color: var(--color-fg-muted); font-weight: var(--cds-font-weight-medium); }
  .insx td.n, .insx th.n { text-align: right; }
  .insx td, .insx th { white-space: nowrap; }
  .insx td.w { white-space: normal; min-width: 9rem; max-width: 22rem; }
  .insx .ins-sum { margin: 2px 0 4px; }
  .insx .ins-wrap { overflow-x: auto; max-width: 100%; }
  .insx details { margin-top: 4px; }
  .insx summary { cursor: pointer; font-size: var(--cds-font-size-caption); }
  .insx ul.ins-notes { margin: 4px 0 0; padding-left: 1.1em; font-size: var(--cds-font-size-caption); }
  .insx ul.ins-notes li { margin: 2px 0; }
  .insx .ins-src { color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); margin: 4px 0 0; }
</style>
<script>
(() => {
  const S = { data: null, loading: null, more: null, moreLoading: null, open: {} };
  const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const day = (d) => { if (!d) return '—'; const p = d.split('-'); return (+p[2]) + ' ' + MON[+p[1] - 1] + ' ' + p[0]; };
  const int = (n) => (n == null ? '—' : Math.round(n).toLocaleString('en-GB'));
  const money = (v, cur) => {
    if (v == null) return '—';
    const a = Math.abs(v), s = v < 0 ? '−' : '';
    const t = a >= 1e9 ? (a / 1e9).toFixed(1) + ' bn' : a >= 1e6 ? (a / 1e6).toFixed(1) + ' m' : a >= 1e4 ? Math.round(a / 1e3) + 'k' : Math.round(a).toLocaleString('en-GB');
    return s + t + (cur ? ' ' + cur : '');
  };
  const px = (p) => (p == null ? '—' : p >= 100 ? p.toFixed(2) : p >= 1 ? p.toFixed(2) : p.toFixed(4));
  const el = (tag, cls, txt) => { const x = document.createElement(tag); if (cls) x.className = cls; if (txt != null) x.textContent = txt; return x; };
  const link = (href, txt) => { const a = el('a', null, txt); a.href = href; a.target = '_blank'; a.rel = 'noopener'; return a; };
  const tradeTxt = (t) => (t.type === 'purchase' ? 'Purchase' : t.type === 'sale' ? 'Sale' : t.text) + (t.indirect ? ' (indirect)' : '');
  const load = () => {
    if (!S.loading) {
      S.loading = fetch('data/insiders.json?t=' + Math.floor(Date.now() / 60000), { cache: 'no-cache' })
        .then((r) => (r.ok ? r.json() : null)).then((j) => { S.data = j || { stocks: {}, err: true }; })
        .catch(() => { S.data = { stocks: {}, err: true }; })
        .then(refillAll);
    }
    return S.loading;
  };
  const refillAll = () => document.querySelectorAll('.insx[data-sym]').forEach((b) => fill(b, b.dataset.sym, b.dataset.etf === '1', b.dataset.look ? JSON.parse(b.dataset.look) : null));
  // the 70 largest companies of each market (less the holdings), for "Look up any stock": read only when a stock is looked up
  const loadMore = () => {
    if (!S.moreLoading) {
      S.moreLoading = fetch('data/insiders_more.json?t=' + Math.floor(Date.now() / 60000), { cache: 'no-cache' })
        .then((r) => (r.ok ? r.json() : null)).then((j) => { S.more = j || { stocks: {}, err: true }; })
        .catch(() => { S.more = { stocks: {}, err: true }; })
        .then(refillAll);
    }
    return S.moreLoading;
  };
  // which market a TradingView exchange belongs to, so another listing of a covered company is found by its ticker
  const FAM = { US: ['NASDAQ', 'NYSE', 'AMEX', 'NYSEARCA', 'BATS', 'OTC'], Sweden: ['OMXSTO', 'NGM'], Denmark: ['OMXCOP'], Finland: ['OMXHEX'], Norway: ['OSL'],
    Germany: ['XETR', 'FWB', 'GETTEX', 'TRADEGATE', 'SWB', 'MUN', 'BER', 'DUS', 'HAM', 'HAN'], Canada: ['TSX', 'TSXV', 'NEO', 'CSE'] };
  const famOf = (sym) => { const ex = String(sym || '').split(':')[0]; return Object.keys(FAM).find((k) => FAM[k].includes(ex)) || null; };
  const tick = (sym) => String(sym || '').split(':')[1] || '';
  const entryFor = (sym) => {
    const own = (S.data && S.data.stocks || {})[sym], more = (S.more && S.more.stocks || {})[sym];
    if (own || more) return own || more;
    const f = famOf(sym), t = tick(sym);
    if (!f || !t) return null;
    const hit = (st) => Object.keys(st || {}).find((k) => famOf(k) === f && tick(k) === t);
    const a = hit(S.data && S.data.stocks), b = a ? null : hit(S.more && S.more.stocks);
    return a ? S.data.stocks[a] : b ? S.more.stocks[b] : null;
  };
  // where a stock the board does not cover publishes its insider trades
  const whereElse = (sym, name) => {
    const f = famOf(sym), t = tick(sym).replace(/_/g, '.'), q = String(name && !/:/.test(name) ? name : t).replace(/\\s+(AB|ASA|A\\/S|Oyj|plc|AG|SE|Inc\\.?|Corporation|Corp\\.?|Ltd\\.?)\\b.*$/i, '').trim();
    const L = {
      US: ['OpenInsider (SEC Form 4 filings)', 'http://openinsider.com/' + encodeURIComponent(t)],
      Sweden: ['Finansinspektionen’s insider register', 'https://marknadssok.fi.se/Publiceringsklient/en-GB/Search/Search?' + new URLSearchParams({ SearchFunctionType: 'Insyn', Utgivare: q, button: 'search' })],
      Germany: ['BaFin’s database of managers’ transactions', 'https://portal.mvp.bafin.de/database/DealingsInfo/'],
      Canada: ['SEDI', 'https://www.sedi.ca/'],
      Norway: ['Oslo Børs NewsWeb, managers’ transaction notices', 'https://newsweb.oslobors.no/search?category=1102&issuer=' + encodeURIComponent(t)],
      Denmark: ['Nasdaq Nordic company announcements', 'https://www.nasdaq.com/european-market-activity/news'],
      Finland: ['Nasdaq Nordic company announcements', 'https://www.nasdaq.com/european-market-activity/news'],
    }[f];
    return L ? link(L[1], L[0]) : null;
  };
  const sumRow = (label, s, cur) => {
    const tr = el('tr');
    const side = (n, who, v) => (n ? n + ' by ' + who + (who === 1 ? ' insider' : ' insiders') + (v ? ' · ' + money(v, cur) : '') : 'none');
    const net = (s.p_val || 0) - (s.s_val || 0);
    tr.append(el('td', null, label), el('td', null, side(s.p_n, s.p_who, s.p_val)), el('td', null, side(s.s_n, s.s_who, s.s_val)),
      el('td', 'n ' + (net > 0 ? 'pos' : net < 0 ? 'neg' : 'mut'), s.p_n || s.s_n ? (net > 0 ? '+' : '') + money(net, cur) : '—'));
    return tr;
  };
  const txTable = (tx) => {
    const w = el('div', 'ins-wrap'), t = el('table'), th = el('tr');
    ['Date', 'Insider', 'Role', 'Trade', 'Shares', 'Price', 'Value'].forEach((h, i) => th.appendChild(el('th', i >= 4 ? 'n' : null, h)));
    t.appendChild(el('thead')).appendChild(th);
    const tb = t.appendChild(el('tbody'));
    tx.forEach((x) => {
      const tr = el('tr');
      const dc = el('td'); if (x.url) dc.appendChild(link(x.url, day(x.d))); else dc.textContent = day(x.d);   // the date links to the filing when known
      tr.append(dc, el('td', null, x.who || '—'), el('td', 'w', x.role || '—'),
        el('td', 'w' + (x.type === 'purchase' ? ' pos' : x.type === 'sale' ? ' neg' : ''), tradeTxt(x)),
        el('td', 'n', int(x.shares)), el('td', 'n', x.price == null ? '—' : px(x.price) + (x.cur ? ' ' + x.cur : '')), el('td', 'n', money(x.value, x.cur)));
      tb.appendChild(tr);
    });
    w.appendChild(t);
    return w;
  };
  const fill = (box, sym, etf, look) => {
    const h = el('h4', null, 'Insider trades, last 12 months');
    const parts = [h];
    if (etf) { parts.push(el('p', 'why', 'An ETF has no insiders of its own: insider trades are reported by the companies it holds.')); box.replaceChildren(...parts); return; }
    if (!S.data || (look && !S.more)) { parts.push(el('p', 'why mut', 'Loading the insider trades…')); box.replaceChildren(...parts); load(); if (look) loadMore(); return; }
    const e = look ? entryFor(sym) : (S.data.stocks || {})[sym];
    if (!e) {
      if (!look) parts.push(el('p', 'why mut', S.data.err ? 'The insider trades could not be loaded right now.' : 'No insider data for this holding yet: the daily insider update has not covered it.'));
      else {
        parts.push(el('p', 'why mut', S.more.err && S.data.err ? 'The insider trades could not be loaded right now.' : 'No insider data for this stock here: the daily insider update covers your holdings and the 70 largest companies of each of the board’s seven markets (US, Sweden, Denmark, Germany, Finland, Norway and Canada)' + (S.more.err ? ', and the list of those companies could not be loaded right now' : '') + '.'));
        const w = whereElse(sym, look.name);
        const p = el('p', 'why');
        if (w) p.append('Its insider trades are published in ', w, '.'); else p.append('The board has no source of insider trades for this market.');
        parts.push(p);
      }
      box.replaceChildren(...parts); return;
    }
    if (e.kind === 'trades') {
      const tx = e.tx || [], sm = e.sum || {};
      if (!tx.length && 'issuer' in e && !e.issuer) {   // the register had no company named like it: nothing could be read
        const p = el('p', 'why');
        p.append('No trades in the last 12 months under this company’s name in ', e.source_url ? link(e.source_url, e.source) : e.source, ': either there were none, or the register lists the company under another name.');
        parts.push(p);
      } else if (!tx.length) {
        parts.push(el('p', 'why', 'No insider trades reported in the last 12 months' + (e.issuer ? ' for ' + e.issuer : '') + '.'));
        if (/SEDI/.test(e.source || '')) { const p = el('p', 'why mut', 'Canadian insiders report to SEDI, and this feed has none for this stock; '); p.append(link('https://www.sedi.ca/', 'SEDI'), ' has the full record.'); parts.push(p); }
      } else {
        const cur = sm.cur;
        const t = el('table', 'ins-sum'), th = el('tr');
        ['', 'Purchases', 'Sales', 'Net value'].forEach((x, i) => th.appendChild(el('th', i === 3 ? 'n' : null, x)));
        t.appendChild(el('thead')).appendChild(th);
        const tb = t.appendChild(el('tbody'));
        [['3', 'Last 3 months'], ['6', 'Last 6 months'], ['12', 'Last 12 months']].forEach(([k, l]) => { if (sm[k]) tb.appendChild(sumRow(l, sm[k], cur)); });
        const w = el('div', 'ins-wrap'); w.appendChild(t); parts.push(w);
        const last = tx[0], lp = el('p', 'why');
        lp.append('Latest: ' + day(last.d) + ', ' + (last.who || 'an insider') + (last.role ? ' (' + last.role + ')' : '') + ', ' + tradeTxt(last).toLowerCase().replace(/^purchase$/, 'purchase').replace(/\\.$/, '') +
          (last.shares ? ' of ' + int(last.shares) + ' shares' : '') + (last.price ? ' at ' + px(last.price) + (last.cur ? ' ' + last.cur : '') : '') + (last.value ? ', ' + money(last.value, last.cur) : '') + '.');
        parts.push(lp);
        const lastOpen = tx.find((x) => x.type !== 'other');
        if (lastOpen && lastOpen !== last) parts.push(el('p', 'why mut', 'Latest purchase or sale: ' + day(lastOpen.d) + ', ' + (lastOpen.who || 'an insider') + ', ' + tradeTxt(lastOpen).toLowerCase() + (lastOpen.value ? ', ' + money(lastOpen.value, lastOpen.cur) : '') + '.'));
        const d = el('details');
        if (S.open[sym]) d.open = true;
        d.addEventListener('toggle', () => { S.open[sym] = d.open; });
        d.append(el('summary', null, (tx.length >= 100 ? 'The 100 latest trades of the last 12 months (the totals above count them all)' : 'All ' + tx.length + ' trades of the last 12 months') + ', newest first'), txTable(tx));
        parts.push(d);
        const notes = [];
        if (e.covers_from && e.covers_from > (S.data.since || '')) notes.push('The feed lists about the 100 latest filings, which for this stock go back only to ' + day(e.covers_from) + ', so the earlier months are not complete.');
        if (sm['12'] && sm['12'].other_cur) notes.push(sm['12'].other_cur + ' of the trades are in another currency than ' + cur + ': they count in the trades but not in the values.');
        if (e.via) notes.push('Held through Xetra; these are the filings of its ' + e.via + '.');
        notes.forEach((n) => parts.push(el('p', 'why mut', n)));
      }
    } else {
      const ns = e.notices || [];
      if (!ns.length) parts.push(el('p', 'why', 'No insider-trade notices in the last 12 months.'));
      else {
        parts.push(el('p', 'why', ns.length + (ns.length >= 40 ? '+' : '') + ' insider-trade notices in the last 12 months, the latest on ' + day(ns[0].d) + '. The feed gives the titles; the names, sizes and prices are in each notice.'));
        const ul = el('ul', 'ins-notes');
        const li = (n) => { const x = el('li'); x.append(day(n.d) + ' · ', n.url ? link(n.url, n.title) : n.title); return x; };
        ns.slice(0, 5).forEach((n) => ul.appendChild(li(n)));
        parts.push(ul);
        if (ns.length > 5) {
          const d = el('details');
          if (S.open[sym]) d.open = true;
          d.addEventListener('toggle', () => { S.open[sym] = d.open; });
          const ul2 = el('ul', 'ins-notes'); ns.slice(5).forEach((n) => ul2.appendChild(li(n)));
          d.append(el('summary', null, 'The other ' + (ns.length - 5) + ' notices'), ul2);
          parts.push(d);
        }
      }
    }
    const src = el('p', 'ins-src');
    src.append('Source: ', e.source_url ? link(e.source_url, e.source) : e.source, ', updated ' + day(e.fetched) + (e.stale ? ' (could not be refreshed in the latest update; this is the last one that worked)' : '') + '. ' +
      (e.kind === 'trades' ? (/OpenInsider/.test(e.source || '') ? 'Each trade carries its Form 4 code (for example M = option exercise or vesting of share units, F = shares withheld for tax, A = grant); a date links to the filing at the SEC. ' : '') + 'Purchases and sales are open-market trades by insiders (managers, board members and people closely associated with them) as reported to the regulator, usually within a few days; awards, option exercises, gifts and programme-linked allotments are listed as other trades. Values are in ' + ((e.sum || {}).cur || 'the trade currency') + '.' : ''));
    parts.push(src);
    box.replaceChildren(...parts);
  };
  window.INSX = {
    // "Look up any stock": the box under its result, for the stock just chosen (m: { sym, name })
    lookup: (box, m) => {
      if (!box || !m || !m.sym) return;
      box.dataset.sym = m.sym;
      const etf = /\\bETF\\b|UCITS/.test(m.name || '');
      box.dataset.etf = etf ? '1' : '0';
      box.dataset.look = JSON.stringify({ name: m.name || '' });
      box.hidden = false;
      fill(box, m.sym, etf, { name: m.name || '' });
    },
    // the box at the end of the holding detail panel; filled at once when the file is loaded, otherwise when it arrives
    box: (r) => {
      const b = document.createElement('div');
      b.className = 'dbox insx';
      b.dataset.sym = r.sym;
      const etf = /ETF/.test(r.market || '') || /ETF|UCITS/.test(r.name || '');
      b.dataset.etf = etf ? '1' : '0';
      fill(b, r.sym, etf);
      return b;
    },
    load,
  };
})();
</script>
""" + END

ANCHOR = "    const parts = [head, grid, grid2, grid3];\n    if (r.note) parts.push(textBox('What is going on', 'note', r.note));\n"
LOOK_HTML = '    <p class="hs-note" id="lookup-note"></p>\n'
LOOK_CALL = "      input.value = m.name;\n      const own = holdRows().find((r) => r.sym === m.sym);\n"
EDITS = [
    ([ANCHOR], ANCHOR + "    if (window.INSX) parts.push(INSX.box(r));   // insider trades, last 12 months (scripts/patch_insiders.py)\n", 1),
    ([LOOK_HTML], LOOK_HTML + '    <div class="dbox insx" id="lookup-ins" hidden></div><!-- insider trades of the stock looked up (scripts/patch_insiders.py) -->\n', 1),
    ([LOOK_CALL], "      input.value = m.name;\n      if (window.INSX) INSX.lookup(document.getElementById('lookup-ins'), m);   // insider trades, last 12 months (scripts/patch_insiders.py)\n"
                  "      const own = holdRows().find((r) => r.sym === m.sym);\n", 1),
]


def main():
    s = open(PATH, encoding="utf-8").read()
    for olds, new, cnt in EDITS:
        if s.count(new) == cnt:
            continue
        old = next((o for o in reversed(olds) if s.count(o) == cnt), None)
        if old is None:
            sys.exit("insider trades: expected %d of %r" % (cnt, olds[0][:100]))
        s = s.replace(old, new)
    if MARK in s:
        i = s.index(MARK)
        j = s.index(END, i) + len(END)
        s = s[:i] + HELPERS + s[j:]
    else:
        s = s.rstrip("\n") + "\n" + HELPERS + "\n"
    open(PATH, "w", encoding="utf-8").write(s)
    print("insider trades in the holding detail panel")


if __name__ == "__main__":
    main()
