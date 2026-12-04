#!/usr/bin/env python3
"""index.html: split the My holdings page into parts with a bar of tabs under the page header, instead of one long page.

  Overview                  the month signal card, the long-term outlook, short term against long term, sell or add by December
  Every holding             the big table and the holding detail under it
  Breakdown                 the portfolio pie and its table
  Price by month            possible price, month by month
  Setups: ±20% in 2 months  the rise, fall and finished tables for +20% / −20% (scripts/patch_holdings_setups.py, hsx-)
  Setups: ±10% in 1 month   the same for +10% / −10% within one month (hsm-)
  ETFs                      the ETF cards and "Companies you own twice"

The sections themselves are moved, not changed (their ids, scripts and data stay the same). The tab shown is kept in the address
(#my-holdings/<part>) and in the browser, so a reload or a shared link opens the same part. A click on a holding in a chart or list
that used to take you to its row in "Every holding" and the detail (the December lists, the chart of short against long term, the ETF
cards, "Companies you own twice", the sector chart on the Strategy tab) now opens the Every holding part first. Charts are drawn again
when their part is shown, because they are sized from their box. Running it again does nothing.

Since the other pages got their tabs too (scripts/patch_page_tabs.py, run after this one), the JS below is replaced there by one script
for all four pages.
"""
import re
import sys

PAGE = "index.html"

PARTS = [  # (key, tab label, title shown on hover, section ids in order)
    ("overview", "Overview", "Month signal, long-term outlook, short against long term, and sell or add by December", ["mix", "quadrant", "december"]),
    ("table", "Every holding", "Every holding with all of its readings, and the detail of the one you pick", ["holdings", "detail"]),
    ("breakdown", "Breakdown", "What the portfolio is made of, by sector, country, market and more", ["breakdown"]),
    ("monthly", "Price by month", "Possible price of a holding at each month-end over the next year", ["monthly"]),
    ("setups2", "Setups: ±20% in 2 months", "Rise setups (+20% within 42 trading days), fall patterns (−20% within two months) and finished setups", ["@setups2"]),
    ("setups1", "Setups: ±10% in 1 month", "Rise setups (+10% within one month), fall patterns (−10% within one month) and finished one-month setups", ["@setups1"]),
    ("etfs", "ETFs", "Your ETFs looked through, and companies you own twice", ["etfs"]),
]

B2, E2 = "<!-- BEGIN holdings setup tables (scripts/patch_holdings_setups.py) -->", "<!-- END holdings setup tables -->"
B1, E1 = "<!-- BEGIN one-month holdings setup tables (scripts/patch_holdings_setups.py) -->", "<!-- END one-month holdings setup tables -->"

CSS_ANCHOR = "  .pane[hidden] { display: none; }\n"
CSS = """  /* parts of My holdings (scripts/patch_holdings_tabs.py) */
  .sub-tabs { position: sticky; top: var(--hs-tabs-h, 56px); z-index: 25; display: flex; gap: 6px; overflow-x: auto; scrollbar-width: thin; padding: 8px 0; margin-top: calc(-1 * var(--cds-gap-xl) + 8px); background: var(--color-bg); border-bottom: 1px solid var(--color-border-line); }
  .sub-tabs button { flex: none; font: inherit; font-size: var(--cds-font-size-caption); font-weight: 500; padding: 6px 14px; border: 1px solid var(--color-border-line); border-radius: 999px; background: var(--color-bg); color: var(--color-fg-muted); cursor: pointer; white-space: nowrap; }
  .sub-tabs button:hover { color: var(--color-fg); border-color: var(--color-fg-muted); }
  .sub-tabs button[aria-selected="true"] { color: var(--color-fg); background: color-mix(in srgb, var(--color-fg) 10%, transparent); border-color: var(--color-fg); font-weight: 600; }
  .sub-tabs button:focus-visible { outline: 2px solid var(--color-fg); outline-offset: 2px; }
  .subpane { display: grid; gap: var(--cds-gap-xl); min-width: 0; }
  .subpane[hidden] { display: none; }
  .subpane > section { scroll-margin-top: calc(var(--hs-tabs-h, 56px) + 64px); }
  .hs-setups > .hsx-block:first-of-type, .hs-setups > .hsm-block:first-of-type { border-top: 0; padding-top: 0; }
  @media (max-height: 640px) { .sub-tabs { position: static; } }
"""

JS = """<script>
  // ---------- parts of My holdings (scripts/patch_holdings_tabs.py) ----------
  (function () {
    const nav = document.getElementById('hold-subtabs');
    if (!nav) return;
    const btns = [...nav.querySelectorAll('button[role="tab"]')];
    const keys = btns.map((b) => b.dataset.sub);
    const part = (k) => document.getElementById('sub-' + k);
    const STORE = 'hs.holdingsPart';
    const holdingsPane = document.getElementById('pane-holdings');
    const siteTabs = document.querySelector('.site-tabs');
    // the bar stays just under the page tabs, whatever their height (they wrap on narrow screens)
    const setTop = () => document.documentElement.style.setProperty('--hs-tabs-h', (siteTabs ? siteTabs.offsetHeight : 0) + 'px');
    setTop();
    if (window.ResizeObserver && siteTabs) new ResizeObserver(setTop).observe(siteTabs); else window.addEventListener('resize', setTop);
    const fromHash = () => { const m = /^#my-holdings\\/([\\w-]+)$/.exec(location.hash); return m && keys.includes(m[1]) ? m[1] : null; };
    const saved = () => { try { const v = localStorage.getItem(STORE); return keys.includes(v) ? v : null; } catch (e) { return null; } };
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
      if (!holdingsPane.hidden) { const h = '#my-holdings/' + k; if (location.hash !== h) history.replaceState(null, '', h); }
      if (!changed) return;
      // charts are sized from their box, so draw them again now that this part is visible
      requestAnimationFrame(() => {
        if (window.dash && dash.redraw) { window.__liveTick = true; try { dash.redraw(); } finally { window.__liveTick = false; } }
      });
      // scrolled down past the bar: start the new part at its top
      if (opt.scroll !== false) {
        const y = part(k).getBoundingClientRect().top + window.scrollY - stickyH() - 12;
        if (window.scrollY > y) window.scrollTo({ top: Math.max(0, y) });
      }
    }
    window.__holdSub = { show: show, current: () => cur, hash: () => '#my-holdings' + (cur ? '/' + cur : '') };
    btns.forEach((b, i) => {
      b.addEventListener('click', () => show(b.dataset.sub));
      b.addEventListener('keydown', (e) => {
        const n = e.key === 'ArrowRight' ? (i + 1) % btns.length : e.key === 'ArrowLeft' ? (i + btns.length - 1) % btns.length : e.key === 'Home' ? 0 : e.key === 'End' ? btns.length - 1 : -1;
        if (n < 0) return;
        e.preventDefault();
        btns[n].focus(); btns[n].scrollIntoView({ block: 'nearest', inline: 'nearest' }); show(btns[n].dataset.sub);
      });
    });
    window.addEventListener('hashchange', () => { const k = fromHash(); if (k) show(k); });
    show(fromHash() || saved() || keys[0], { scroll: false });
  })();
</script>

"""

TAB_SCRIPT_ANCHOR = "<script>\n  // ---------- two pages: My holdings and Strategy ----------\n"

EDITS = [  # (old, new): small changes elsewhere, each must be found exactly once
    # the page tab keeps the part of My holdings in the address
    ("    window.__showTab = (name) => { if (location.hash !== HASH[name]) history.replaceState(null, '', HASH[name]); show(name); };",
     "    window.__showTab = (name) => { const h = name === 'holdings' && window.__holdSub ? window.__holdSub.hash() : HASH[name]; if (location.hash !== h) history.replaceState(null, '', h); show(name); };"),
    # a pick meant for the table and the detail opens the Every holding part first
    ("  function select(sym, scrollTable) {\n    state.sel = sym;\n",
     "  function select(sym, scrollTable) {\n    if (scrollTable !== false && scrollTable !== 'monthly' && window.__holdSub) window.__holdSub.show('table', { scroll: false });\n    state.sel = sym;\n"),
    ("Hover for details, click to open it in the table.</p>",
     "Hover for details, click to open it in Every holding.</p>"),
    ("Click a holding to see it in full.</p>",
     "Click a holding to see it in full in Every holding.</p>"),
    ('<p class="hs-note" id="det-empty">Pick a holding in the table or the chart to see all of its indicators here.</p>',
     '<p class="hs-note" id="det-empty">Pick a holding in the table above to see all of its indicators here. A click on a holding in Overview or ETFs brings you here too.</p>'),
]


def main():
    s = open(PAGE, encoding="utf-8").read()
    if 'id="hold-subtabs"' in s:
        print("My holdings already has its parts; nothing to do")
        return
    p0 = s.index('<div class="pane" id="pane-holdings"')
    h_end = s.index("  </header>\n", p0) + len("  </header>\n")
    tail = "\n  </div>\n\n  <div class=\"pane\" id=\"pane-strategy\""
    r_end = s.index(tail, h_end) + 1
    region = s[h_end:r_end]

    # every section of the page, by id; nothing else may be left between them
    secs = {}
    for m in re.finditer(r'  <section class="[^"]*" id="([\w-]+)">\n.*?\n  </section>\n', region, re.S):
        secs[m.group(1)] = m.group(0)
    rest = re.sub(r'  <section class="[^"]*" id="([\w-]+)">\n.*?\n  </section>\n', "", region, flags=re.S)
    if rest.strip():
        sys.exit("unexpected content between the sections of My holdings: %r" % rest.strip()[:200])
    want = [i for _, _, _, ids in PARTS for i in ids if not i.startswith("@")]
    if sorted(secs) != sorted(want):
        sys.exit("sections differ: page has %s, expected %s" % (sorted(secs), sorted(want)))

    # the setup tables leave the ETF card for their own parts
    etf = secs["etfs"]
    blocks = {}
    for key, b0, e0 in (("@setups2", B2, E2), ("@setups1", B1, E1)):
        assert etf.count(b0) == 1 and etf.count(e0) == 1, key
        i, j = etf.index(b0), etf.index(e0) + len(e0) + 1
        blocks[key] = etf[i:j]
        etf = etf[:i] + etf[j:]
    secs["etfs"] = etf
    secs["@setups2"] = '  <section class="hs-card hs-setups" id="hsetups-2m">\n' + blocks["@setups2"] + "  </section>\n"
    secs["@setups1"] = '  <section class="hs-card hs-setups" id="hsetups-1m">\n' + blocks["@setups1"] + "  </section>\n"

    nav = ['  <nav class="sub-tabs" id="hold-subtabs" data-page="holdings" data-hash="#my-holdings" role="tablist" aria-label="Parts of My holdings">\n']
    for n, (key, label, title, _) in enumerate(PARTS):
        nav.append('    <button type="button" role="tab" id="st-%s" data-sub="%s" aria-controls="sub-%s" aria-selected="%s" title="%s"%s>%s</button>\n'
                   % (key, key, key, "true" if n == 0 else "false", title, "" if n == 0 else ' tabindex="-1"', label))
    nav.append("  </nav>\n")
    out = ["\n"] + nav
    for n, (key, label, title, ids) in enumerate(PARTS):
        out.append('\n  <div class="subpane" id="sub-%s" role="tabpanel" aria-labelledby="st-%s"%s>\n' % (key, key, "" if n == 0 else " hidden"))
        out.append("\n".join(secs[i] for i in ids))
        out.append("  </div>\n")
    s = s[:h_end] + "".join(out) + s[r_end:]

    assert s.count(CSS_ANCHOR) == 1
    s = s.replace(CSS_ANCHOR, CSS_ANCHOR + CSS, 1)
    assert s.count(TAB_SCRIPT_ANCHOR) == 1
    s = s.replace(TAB_SCRIPT_ANCHOR, JS + TAB_SCRIPT_ANCHOR, 1)
    for old, new in EDITS:
        k = s.count(old)
        if k != 1:
            sys.exit("expected one of %r, found %d" % (old[:80], k))
        s = s.replace(old, new, 1)
    open(PAGE, "w", encoding="utf-8").write(s)
    print("My holdings split into", len(PARTS), "parts:", ", ".join(p[1] for p in PARTS))


if __name__ == "__main__":
    main()
