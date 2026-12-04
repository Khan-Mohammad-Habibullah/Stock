#!/usr/bin/env python3
"""index.html: a bar of tabs under the header of every page, so each page shows one group at a time instead of everything at once.

  My holdings      (made by scripts/patch_holdings_tabs.py; this script only gives it the shared tab code below)
  Strategy         Bullish readings · Setups: +20% in 2 months · Setups: +10% in 1 month · Look up a stock · Former holdings · Where money is moving
  Crypto holdings  Every coin (signal mix and the table) · Price by month
  Crypto strategy  Money flow · Bullish readings

The sections are moved, not changed. One script runs the tabs of all four pages: the part shown is kept in the address
(#strategy/<part>, #crypto-holdings/<part>, ...) and in the browser, charts are drawn again when their part is shown (they are sized
from their box), and arrow keys move between tabs. The address is only rewritten after the page tab is known, so a link to another
page (for example #strategy) opens that page. Running it again does nothing.
"""
import re
import sys

PAGE = "index.html"

PAGES = {  # page: (pane id, address, label of the bar, [(key, tab label, title on hover, section ids)])
    "strategy": ("pane-strategy", "#strategy", "Parts of Strategy", [
        ("screen", "Bullish readings", "Strongest bullish readings by market, read live from TradingView", ["screen"]),
        ("setups2", "Setups: +20% in 2 months", "Setups before 20% rises: how each setup did (Tables A and B) and today’s candidates (Table C)", ["setups"]),
        ("setups1", "Setups: +10% in 1 month", "Setups before 10% rises within a month: how each setup did and today’s candidates (Table D)", ["setups-m1"]),
        ("lookup", "Look up a stock", "Any stock, in the same table as Every holding", ["lookup"]),
        ("former", "Former holdings", "Stocks you have sold, with the same readings as Every holding", ["former"]),
        ("money", "Where money is moving", "Sector money flow in eight markets, with the stocks under each sector", ["money"]),
    ]),
    "crypto": ("pane-crypto", "#crypto-holdings", "Parts of Crypto holdings", [
        ("coins", "Every coin", "The signal mix and every coin with its readings", ["cmix", "ctable"]),
        ("monthly", "Price by month", "Possible price of a coin at each month-end over the next year", ["cmonthly"]),
    ]),
    "cryptostrategy": ("pane-cryptostrategy", "#crypto-strategy", "Parts of Crypto strategy", [
        ("flow", "Money flow", "Money flow among your coins", ["cflow"]),
        ("screen", "Bullish readings", "Your coins with the strongest bullish readings", ["cscreen"]),
    ]),
}
TABLE_D = re.compile(r"<!-- BEGIN Table D \(scripts/patch_setups_m1\.py\) -->\n.*?<!-- END Table D -->\n", re.S)
SECTION = re.compile(r'  <section class="[^"]*" id="([\w-]+)">\n.*?\n  </section>\n', re.S)

OLD_JS_START = "<script>\n  // ---------- parts of My holdings (scripts/patch_holdings_tabs.py) ----------\n"
TAB_SCRIPT_ANCHOR = "<script>\n  // ---------- two pages: My holdings and Strategy ----------\n"
JS = """<script>
  // ---------- parts of each page: the bar of tabs under the header (scripts/patch_page_tabs.py) ----------
  (function () {
    const siteTabs = document.querySelector('.site-tabs');
    // each bar stays just under the page tabs, whatever their height (they wrap on narrow screens)
    const setTop = () => document.documentElement.style.setProperty('--hs-tabs-h', (siteTabs ? siteTabs.offsetHeight : 0) + 'px');
    setTop();
    if (window.ResizeObserver && siteTabs) new ResizeObserver(setTop).observe(siteTabs); else window.addEventListener('resize', setTop);
    const redraw = () => requestAnimationFrame(() => {
      // charts are sized from their box, so draw them again now that their part is visible
      if (window.dash && dash.redraw) { window.__liveTick = true; try { dash.redraw(); } finally { window.__liveTick = false; } }
      if (window.__scr && window.__scr.draw) window.__scr.draw();
    });
    window.__sub = {};
    document.querySelectorAll('.sub-tabs[data-page]').forEach((nav) => {
      const page = nav.dataset.page, base = nav.dataset.hash;
      const pane = document.getElementById('pane-' + page);
      const btns = [...nav.querySelectorAll('button[role="tab"]')];
      const keys = btns.map((b) => b.dataset.sub);
      const part = (k) => document.getElementById(btns[keys.indexOf(k)].getAttribute('aria-controls'));
      const STORE = 'hs.part.' + page;
      const fromHash = () => { const h = location.hash; return h.startsWith(base + '/') && keys.includes(h.slice(base.length + 1)) ? h.slice(base.length + 1) : null; };
      const saved = () => {
        try { const v = localStorage.getItem(STORE) || (page === 'holdings' ? localStorage.getItem('hs.holdingsPart') : null); return keys.includes(v) ? v : null; } catch (e) { return null; }
      };
      const stickyH = () => {
        let h = 0;
        if (siteTabs && getComputedStyle(siteTabs).position === 'sticky') h += siteTabs.offsetHeight;
        if (getComputedStyle(nav).position === 'sticky') h += nav.offsetHeight;
        return h;
      };
      let cur = null;
      function show(k, opt) {
        opt = opt || {};
        if (!keys.includes(k)) k = keys[0];
        const changed = cur !== k;
        cur = k;
        btns.forEach((b) => { const on = b.dataset.sub === k; b.setAttribute('aria-selected', String(on)); b.tabIndex = on ? 0 : -1; });
        keys.forEach((x) => { part(x).hidden = x !== k; });
        try { localStorage.setItem(STORE, k); } catch (e) { /* private mode: the address still keeps the part */ }
        // the address follows the part only on this page, and never while the page is still being set up
        if (opt.hash !== false && !pane.hidden) { const h = base + '/' + k; if (location.hash !== h) history.replaceState(null, '', h); }
        if (!changed) return;
        redraw();
        // scrolled down past the bar: start the new part at its top
        if (opt.scroll !== false && !pane.hidden) {
          const y = part(k).getBoundingClientRect().top + window.scrollY - stickyH() - 12;
          if (window.scrollY > y) window.scrollTo({ top: Math.max(0, y) });
        }
      }
      window.__sub[page] = { show: show, current: () => cur, hash: () => base + (cur ? '/' + cur : '') };
      btns.forEach((b, i) => {
        b.addEventListener('click', () => show(b.dataset.sub));
        b.addEventListener('keydown', (e) => {
          const n = e.key === 'ArrowRight' ? (i + 1) % btns.length : e.key === 'ArrowLeft' ? (i + btns.length - 1) % btns.length : e.key === 'Home' ? 0 : e.key === 'End' ? btns.length - 1 : -1;
          if (n < 0) return;
          e.preventDefault();
          btns[n].focus(); btns[n].scrollIntoView({ block: 'nearest', inline: 'nearest' }); show(btns[n].dataset.sub);
        });
      });
      window.addEventListener('hashchange', () => { const k = fromHash(); if (k) show(k, { hash: false }); });
      show(fromHash() || saved() || keys[0], { scroll: false, hash: false });
    });
    window.__holdSub = window.__sub.holdings;
  })();
</script>

"""

EDITS = [  # (old, new), each found exactly once
    # the page tabs read only the page from the address (#strategy/screen is the Strategy page) ...
    ("    const fromHash = () => { const h = location.hash; return h === '#strategy'",
     "    const fromHash = () => { const h = location.hash.split('/')[0]; return h === '#strategy'"),
    # ... and keep the part of every page in it
    ("const h = name === 'holdings' && window.__holdSub ? window.__holdSub.hash() : HASH[name];",
     "const h = window.__sub && window.__sub[name] ? window.__sub[name].hash() : HASH[name];"),
    ('  <nav class="sub-tabs" id="hold-subtabs" role="tablist" aria-label="Parts of My holdings">',
     '  <nav class="sub-tabs" id="hold-subtabs" data-page="holdings" data-hash="#my-holdings" role="tablist" aria-label="Parts of My holdings">'),
    ("<p class=\"hs-note\">The same twelve setups as &ldquo;Setups before 20% rises&rdquo; above, judged",
     "<p class=\"hs-note\">The same twelve setups as &ldquo;Setups before 20% rises&rdquo; (the &ldquo;Setups: +20% in 2 months&rdquo; tab), judged"),
    ('<p class="hs-note" id="live-note-c">Every column in the table below, the signal mix,',
     '<p class="hs-note" id="live-note-c">Every column in the Every coin table, the signal mix,'),
]


def split_page(s, page):
    pane_id, base, aria, parts = PAGES[page]
    p0 = s.index('<div class="pane" id="%s"' % pane_id)
    h_end = s.index("  </header>\n", p0) + len("  </header>\n")
    nxt = [i for i in (s.find('\n  <div class="pane" id="', h_end), s.find('\n  <section class="hs-card" id="method">', h_end)) if i > 0]
    close = s.rindex("\n  </div>\n", h_end, min(nxt)) + 1
    region = s[h_end:close]
    items = {}
    for m in re.finditer(TABLE_D.pattern + "|" + SECTION.pattern, region, re.S):
        sid = m.group(1) or re.search(r'<section class="[^"]*" id="([\w-]+)">', m.group(0)).group(1)
        items[sid] = m.group(0)
    rest = re.sub(TABLE_D.pattern + "|" + SECTION.pattern, "", region, flags=re.S)
    if rest.strip():
        sys.exit("%s: unexpected content between the sections: %r" % (page, rest.strip()[:200]))
    want = [i for _, _, _, ids in parts for i in ids]
    if sorted(items) != sorted(want):
        sys.exit("%s: sections differ: page has %s, expected %s" % (page, sorted(items), sorted(want)))
    out = ['\n  <nav class="sub-tabs" id="%s-subtabs" data-page="%s" data-hash="%s" role="tablist" aria-label="%s">\n' % (page, page, base, aria)]
    for n, (key, label, title, _) in enumerate(parts):
        out.append('    <button type="button" role="tab" id="st-%s-%s" data-sub="%s" aria-controls="sub-%s-%s" aria-selected="%s" title="%s"%s>%s</button>\n'
                   % (page, key, key, page, key, "true" if n == 0 else "false", title, "" if n == 0 else ' tabindex="-1"', label))
    out.append("  </nav>\n")
    for n, (key, label, title, ids) in enumerate(parts):
        out.append('\n  <div class="subpane" id="sub-%s-%s" role="tabpanel" aria-labelledby="st-%s-%s"%s>\n' % (page, key, page, key, "" if n == 0 else " hidden"))
        out.append("\n".join(items[i] for i in ids))
        out.append("  </div>\n")
    return s[:h_end] + "".join(out) + s[close:]


def main():
    s = open(PAGE, encoding="utf-8").read()
    if 'id="strategy-subtabs"' in s:
        print("the pages already have their tabs; nothing to do")
        return
    if 'id="hold-subtabs"' not in s:
        sys.exit("run scripts/patch_holdings_tabs.py first")
    for page in PAGES:
        s = split_page(s, page)
    # one script for the tabs of all four pages, in place of the one for My holdings only
    i = s.index(OLD_JS_START)
    j = s.index(TAB_SCRIPT_ANCHOR, i)
    s = s[:i] + JS + s[j:]
    for old, new in EDITS:
        k = s.count(old)
        if k != 1:
            sys.exit("expected one of %r, found %d" % (old[:80], k))
        s = s.replace(old, new, 1)
    open(PAGE, "w", encoding="utf-8").write(s)
    print("tabs added:", "; ".join("%s: %s" % (p, ", ".join(x[1] for x in PAGES[p][3])) for p in PAGES))


if __name__ == "__main__":
    main()
