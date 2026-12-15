#!/usr/bin/env python3
"""index.html: inside "Setups: ±20% in 2 months" and "Setups: ±10% in 1 month" (My holdings), one tab per table (8 Dec 2026):
Rise setups, Fall patterns and Finished setups, instead of the three tables one under the other.

The tables themselves are written by scripts/patch_holdings_setups.py (blocks #hsx-up, #hsx-fall, #hsx-dn and the one-month #hsm-...).
This script adds a small block at the end of the page that puts a row of tabs above the first table of each part and shows one table at a
time; it does not touch the tables, so either script can be run again on its own. The choice is kept in the browser (localStorage), and
each tab shows how many rows its table lists now. Running it again replaces its block.
"""
import sys

PAGE = "index.html"
BEGIN, END = "<!-- BEGIN setup table tabs (scripts/patch_setup_subtabs.py) -->", "<!-- END setup table tabs -->"
BEFORE = "<!-- BEGIN live setup matching (scripts/patch_live_setups.py) -->"

BLOCK = BEGIN + r'''
  <style>
    .hs-inner-tabs { display: flex; gap: 2px; overflow-x: auto; scrollbar-width: thin; border-bottom: 1px solid var(--color-border-line); margin: 2px 0 0; }
    .hs-inner-tabs button { flex: none; font: inherit; font-weight: 500; padding: 9px 14px 8px; border: 0; border-bottom: 2px solid transparent; margin-bottom: -1px;
      background: none; color: var(--color-fg-muted); cursor: pointer; }
    .hs-inner-tabs button:hover { color: var(--color-fg); }
    .hs-inner-tabs button[aria-selected="true"] { color: var(--color-fg); border-bottom-color: var(--color-fg); font-weight: 600; }
    .hs-inner-tabs button:focus-visible { outline: 2px solid var(--color-fg); outline-offset: -2px; }
    .hs-inner-tabs .n { margin-left: 7px; color: var(--color-fg-muted); font-weight: 400; font-variant-numeric: tabular-nums; }
    :is(.hsx-block, .hsm-block)[hidden] { display: none !important; }
    :is(#hsx-up, #hsx-fall, #hsx-dn, #hsm-up, #hsm-fall, #hsm-dn) { border-top: 0; }
  </style>
  <script>
  // ---------- one tab per holdings setup table: Rise setups, Fall patterns, Finished setups (scripts/patch_setup_subtabs.py) ----------
  (function () {
    const GROUPS = [
      { pre: 'hsx', store: 'hs.inner.setups2', name: 'the two-month setup tables', labels: ['Rise setups (+20%)', 'Fall patterns (−20%)', 'Finished setups'] },
      { pre: 'hsm', store: 'hs.inner.setups1', name: 'the one-month setup tables', labels: ['Rise setups (+10%)', 'Fall patterns (−10%)', 'Finished setups'] },
      { pre: 'hw2', store: 'hs.inner.setupsw2', name: 'the two-week ±10% setup tables', labels: ['Rise setups (+10%)', 'Fall patterns (−10%)', 'Finished setups'] },
      { pre: 'hw1', store: 'hs.inner.setupsw1', name: 'the one-week ±10% setup tables', labels: ['Rise setups (+10%)', 'Fall patterns (−10%)', 'Finished setups'] },
      { pre: 'hw1s', store: 'hs.inner.setupsw1s', name: 'the one-week ±5% setup tables', labels: ['Rise setups (+5%)', 'Fall patterns (−5%)', 'Finished setups'] },
    ];
    const KEYS = ['up', 'fall', 'dn'];
    GROUPS.forEach((g) => {
      const blocks = KEYS.map((k) => document.getElementById(g.pre + '-' + k));
      if (blocks.some((b) => !b)) return;
      const nav = document.createElement('div');
      nav.className = 'hs-inner-tabs'; nav.setAttribute('role', 'tablist'); nav.setAttribute('aria-label', 'Tables of ' + g.name);
      const nums = [];
      const btns = KEYS.map((k, i) => {
        const b = document.createElement('button'), n = document.createElement('span');
        b.type = 'button'; b.id = g.pre + '-' + k + '-tab'; b.setAttribute('role', 'tab'); b.setAttribute('aria-controls', g.pre + '-' + k);
        b.textContent = g.labels[i]; n.className = 'n'; b.appendChild(n); nums.push(n);
        blocks[i].setAttribute('role', 'tabpanel'); blocks[i].setAttribute('aria-labelledby', b.id);
        nav.appendChild(b);
        return b;
      });
      blocks[0].parentNode.insertBefore(nav, blocks[0]);
      const stickyTop = () => {
        let h = 0;
        document.querySelectorAll('.site-tabs, .sub-tabs[data-page]').forEach((x) => { if (x.offsetParent && getComputedStyle(x).position === 'sticky') h += x.offsetHeight; });
        return h;
      };
      let cur = -1;
      function show(i, opt) {
        opt = opt || {};
        if (!(i >= 0 && i < KEYS.length)) i = 0;
        const changed = cur !== i; cur = i;
        btns.forEach((b, j) => { b.setAttribute('aria-selected', String(j === i)); b.tabIndex = j === i ? 0 : -1; });
        blocks.forEach((bl, j) => { bl.hidden = j !== i; });
        try { localStorage.setItem(g.store, KEYS[i]); } catch (e) { /* private mode */ }
        if (changed && opt.scroll !== false) {   // scrolled down past the tabs: start the table at its top
          const y = nav.getBoundingClientRect().top + window.scrollY - stickyTop() - 8;
          if (window.scrollY > y) window.scrollTo({ top: Math.max(0, y) });
        }
      }
      btns.forEach((b, i) => {
        b.addEventListener('click', () => show(i));
        b.addEventListener('keydown', (e) => {
          const n = e.key === 'ArrowRight' ? (i + 1) % btns.length : e.key === 'ArrowLeft' ? (i + btns.length - 1) % btns.length : e.key === 'Home' ? 0 : e.key === 'End' ? btns.length - 1 : -1;
          if (n < 0) return;
          e.preventDefault(); btns[n].focus(); show(n);
        });
      });
      // how many rows each table lists now (its own "… shown" count, which follows its filters)
      const counts = () => KEYS.forEach((k, i) => {
        const c = document.getElementById(g.pre + '-' + k + '-shown'), m = c && c.textContent.match(/^\s*(\d+)/);
        nums[i].textContent = m ? m[1] : '';
      });
      KEYS.forEach((k) => { const c = document.getElementById(g.pre + '-' + k + '-shown'); if (c && window.MutationObserver) new MutationObserver(counts).observe(c, { childList: true, characterData: true, subtree: true }); });
      counts();
      let saved = null;
      try { saved = localStorage.getItem(g.store); } catch (e) { /* private mode */ }
      show(Math.max(0, KEYS.indexOf(saved)), { scroll: false });
    });
  })();
  </script>
''' + END + "\n"


def main():
    s = open(PAGE, encoding="utf-8").read()
    if BEGIN in s:
        i, j = s.index(BEGIN), s.index(END) + len(END)
        j += s[j:j + 1] == "\n"
        s = s[:i] + s[j:]
    for need in ('id="hsx-up"', 'id="hsx-fall"', 'id="hsx-dn"', 'id="hsm-up"', 'id="hsm-fall"', 'id="hsm-dn"'):
        if need not in s:
            sys.exit("setup table tabs: %s is not in the page" % need)
    if s.count(BEFORE) == 1:
        s = s.replace(BEFORE, BLOCK + BEFORE, 1)
    else:
        s = s.rstrip("\n") + "\n" + BLOCK
    open(PAGE, "w", encoding="utf-8").write(s)
    print("setup table tabs: %d characters" % len(BLOCK))


if __name__ == "__main__":
    main()
