#!/usr/bin/env python3
"""index.html: the setup tables of My holdings and of Strategy in one "Setups" tab with a dropdown.

The six setup tabs of each page ("Setups: ±20% in 2 months" / "+20% in 2 months", "±10% in 1 month", "±10% in 2 weeks", "±10% in 1 week",
"±5% in 1 week" and "Setups: in all") become one pill in the bar of tabs, a dropdown in place of the first of them. It reads "Setups" until
one is picked, then the name of the one shown ("Setups: ±10% in 2 weeks"), highlighted like a chosen tab. Its list is made from the six tab
buttons, so their names and tooltips stay the source.

The six buttons stay in the page, hidden by the styles below, so everything that goes by them keeps working: the bar's own code
(scripts/patch_page_tabs.py), addresses such as #my-holdings/setupsw1 or #strategy/all, the part remembered from the last visit, and the
tables that draw when their part is shown. Picking from the dropdown does what clicking the tab did. The bar's arrow keys step over the
hidden buttons (a small change to its key handler); Tab reaches the dropdown.

Run it after scripts/patch_page_tabs.py, scripts/patch_goal_tabs.py and scripts/patch_all_tabs.py. Running it again replaces its parts.
"""

PAGE = "index.html"

PICKS = (  # (page, the first setup tab's button, which the dropdown goes before)
    ("holdings", '    <button type="button" role="tab" id="st-setups2" '),
    ("strategy", '    <button type="button" role="tab" id="st-strategy-setups2" '),
)
PICK = ('    <label class="sub-pick" data-page="%s" title="Pick which setups table to show"><select aria-label="Setups: pick which table to show">'
        '<option value="" disabled hidden>Setups</option></select></label>\n')

CSS_AFTER = "  .sub-tabs button:focus-visible { outline: 2px solid var(--color-fg); outline-offset: 2px; }\n"
CSS_MARK, CSS_END = '  /* the setups dropdown (scripts/patch_setup_menu.py) */\n', '  /* end the setups dropdown */\n'
CSS = CSS_MARK + """  .sub-tabs[data-page="holdings"] button[data-sub^="setups"], .sub-tabs[data-page="holdings"] button[data-sub="all"],
  .sub-tabs[data-page="strategy"] button[data-sub^="setups"], .sub-tabs[data-page="strategy"] button[data-sub="all"] { display: none; }
  .sub-pick { flex: none; position: relative; display: inline-flex; }
  .sub-pick select { -webkit-appearance: none; appearance: none; margin: 0; font: inherit; font-size: var(--cds-font-size-caption); font-weight: 500; padding: 6px 30px 6px 14px; border: 1px solid var(--color-border-line); border-radius: 999px; background: var(--color-bg); color: var(--color-fg-muted); cursor: pointer; white-space: nowrap; }
  .sub-pick::after { content: '▾'; position: absolute; right: 13px; top: 50%; transform: translateY(-50%); pointer-events: none; font-size: var(--cds-font-size-caption); color: var(--color-fg-muted); }
  .sub-pick select:hover { color: var(--color-fg); border-color: var(--color-fg-muted); }
  .sub-pick.on select { color: var(--color-fg); background: color-mix(in srgb, var(--color-fg) 10%, var(--color-bg)); border-color: var(--color-fg); font-weight: 600; }
  .sub-pick.on::after { color: var(--color-fg); }
  .sub-pick select:focus-visible { outline: 2px solid var(--color-fg); outline-offset: 2px; }
  .sub-pick option { color: var(--color-fg); background: var(--color-bg); font-weight: 400; }
""" + CSS_END

# the bar's arrow keys: step over buttons that are not shown
KEYS_OLD = """        b.addEventListener('keydown', (e) => {
          const n = e.key === 'ArrowRight' ? (i + 1) % btns.length : e.key === 'ArrowLeft' ? (i + btns.length - 1) % btns.length : e.key === 'Home' ? 0 : e.key === 'End' ? btns.length - 1 : -1;
          if (n < 0) return;
          e.preventDefault();
          btns[n].focus(); btns[n].scrollIntoView({ block: 'nearest', inline: 'nearest' }); show(btns[n].dataset.sub);
        });
"""
KEYS_NEW = """        b.addEventListener('keydown', (e) => {
          // tabs folded into a dropdown are not shown, so the arrows step over them (scripts/patch_setup_menu.py)
          const vis = btns.filter((x) => x === b || x.offsetParent !== null), j = vis.indexOf(b);
          const n = e.key === 'ArrowRight' ? (j + 1) % vis.length : e.key === 'ArrowLeft' ? (j + vis.length - 1) % vis.length : e.key === 'Home' ? 0 : e.key === 'End' ? vis.length - 1 : -1;
          if (n < 0) return;
          e.preventDefault();
          vis[n].focus(); vis[n].scrollIntoView({ block: 'nearest', inline: 'nearest' }); show(vis[n].dataset.sub);
        });
"""

JS_BEFORE = "<script>\n  // ---------- two pages: My holdings and Strategy ----------\n"
J_BEGIN, J_END = "<script>\n  // BEGIN the setups dropdown (scripts/patch_setup_menu.py)", "  // END the setups dropdown\n</script>\n"
JS = J_BEGIN + r"""
  (function () {
    'use strict';
    const isSetup = (k) => /^setups/.test(k || '') || k === 'all';
    document.querySelectorAll('.sub-pick[data-page]').forEach((wrap) => {
      const S = window.__sub && window.__sub[wrap.dataset.page];
      const nav = wrap.closest('.sub-tabs'), sel = wrap.querySelector('select');
      if (!S || !nav || !sel) return;
      // the list: the setup tabs of this bar, in their order, with their names and tooltips
      const btns = [...nav.querySelectorAll('button[role="tab"]')].filter((b) => isSetup(b.dataset.sub));
      btns.forEach((b) => { const o = document.createElement('option'); o.value = b.dataset.sub; o.textContent = b.textContent; if (b.title) o.title = b.title; sel.append(o); });
      // follow the part shown, however it was chosen (this list, the address, the last visit)
      const sync = () => {
        const k = S.current(), on = isSetup(k), b = btns.find((x) => x.dataset.sub === k);
        sel.value = on ? k : '';
        wrap.classList.toggle('on', on);
        wrap.title = on && b && b.title ? b.title : 'Pick which setups table to show';
      };
      sel.addEventListener('change', () => { if (sel.value) S.show(sel.value); sync(); });
      new MutationObserver(sync).observe(nav, { subtree: true, attributes: true, attributeFilter: ['aria-selected'] });
      sync();
    });
  })();
""" + J_END


def main():
    s = open(PAGE, encoding="utf-8").read()
    for page, before in PICKS:
        tag = '    <label class="sub-pick" data-page="%s"' % page
        if tag in s:                                               # already there: take it out first
            i = s.index(tag)
            s = s[:i] + s[s.index("\n", i) + 1:]
        assert s.count(before) == 1, before
        i = s.index(before)
        s = s[:i] + (PICK % page) + s[i:]
    if CSS_MARK in s:
        i = s.index(CSS_MARK)
        s = s[:i] + s[s.index(CSS_END, i) + len(CSS_END):]
    assert s.count(CSS_AFTER) == 1, CSS_AFTER
    s = s.replace(CSS_AFTER, CSS_AFTER + CSS, 1)
    if KEYS_NEW not in s:
        assert s.count(KEYS_OLD) == 1, "the bar's key handler"
        s = s.replace(KEYS_OLD, KEYS_NEW, 1)
    if J_BEGIN in s:
        i = s.index(J_BEGIN)
        s = s[:i] + s[s.index(J_END, i) + len(J_END) + 1:]
    assert s.count(JS_BEFORE) == 1, JS_BEFORE
    s = s.replace(JS_BEFORE, JS + "\n" + JS_BEFORE, 1)
    open(PAGE, "w", encoding="utf-8").write(s)
    print("Setups dropdown on My holdings and Strategy")


if __name__ == "__main__":
    main()
