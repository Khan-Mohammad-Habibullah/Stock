#!/usr/bin/env python3
"""Three more setup goals on the page (15 Dec 2026): "±10% in 2 weeks" (w2), "±10% in 1 week" (w1) and "±5% in 1 week" (w1s).

Each new goal gets a copy of the one-month tabs, with its own ids, data files (*_w2.json, *_w1.json, *_w1s.json) and goal texts:
  * My holdings: "Setups: ±10% in 2 weeks", "Setups: ±10% in 1 week", "Setups: ±5% in 1 week" after "Setups: ±10% in 1 month" (a copy of the
    one-month holdings setup tables: rise, fall and finished tables, signal strength, estimates, no-edge groups, variants, colors, Still
    matching, live records; element ids hw2-, hw1-, hw1s- instead of hsm-);
  * Strategy: "Setups: +10% in 2 weeks", "Setups: +10% in 1 week", "Setups: +5% in 1 week" after "Setups: +10% in 1 month" (a copy of
    Table D's section: the setups and how they did, current candidates Table E, F and G with their no-edge group; ids se-, sf-, sg-),
    plus historical examples for the goal (Table B of the two-month tab, from the goal's study; the one-month section has none).
The copies are made from the one-month blocks as the other patches leave them, so they carry every feature those blocks have. Run this
patch LAST, and run it with --remove FIRST in the patch sequence: the other patches expect only the two original goals on the page (they
count the one-month blocks' texts), so the copies are taken out before them and made again after them. The shared parts (live matching,
finished setups of the tables, champion/challenger notes, variant notes, the holdings sub-tabs) list the new tables in their own patches.
Running it again changes nothing.
"""
import re
import sys

PAGE = "index.html"
NG = [dict(g="w2", hp="hw2", sp="se", tab="Table E", sub="setupsw2", pct="10%", frac="0.10", days=10, rev="5%",
           span="two weeks", span1="2 weeks", spanA="two-week", a_span="two weeks", hlabel="Setups: ±10% in 2 weeks", slabel="Setups: +10% in 2 weeks"),
      dict(g="w1", hp="hw1", sp="sf", tab="Table F", sub="setupsw1", pct="10%", frac="0.10", days=5, rev="5%",
           span="one week", span1="1 week", spanA="one-week", a_span="a week", hlabel="Setups: ±10% in 1 week", slabel="Setups: +10% in 1 week"),
      dict(g="w1s", hp="hw1s", sp="sg", tab="Table G", sub="setupsw1s", pct="5%", frac="0.05", days=5, rev="2.5%",
           span="one week", span1="1 week", spanA="one-week", a_span="a week", hlabel="Setups: ±5% in 1 week", slabel="Setups: +5% in 1 week")]

H_BEGIN, H_END = "<!-- BEGIN one-month holdings setup tables (scripts/patch_holdings_setups.py) -->", "<!-- END one-month holdings setup tables -->"
D_BEGIN, D_END = "<!-- BEGIN Table D (scripts/patch_setups_m1.py) -->", "<!-- END Table D -->"
J_BEGIN, J_END = "  // BEGIN Table D (scripts/patch_setups_m1.py)\n", "  // END Table D\n"
HB_AT = '    <button type="button" role="tab" id="st-setups1"'
SB_AT = '    <button type="button" role="tab" id="st-strategy-setups1"'
HP_AT = H_END + "\n  </section>\n  </div>\n"
SP_AT = D_END + "\n  </div>\n"
MB = "<!-- BEGIN goal tabs: %s (scripts/patch_goal_tabs.py) -->\n"
ME = "<!-- END goal tabs: %s -->\n"
JB = "  // BEGIN goal tabs: %s (scripts/patch_goal_tabs.py)\n"
JE = "  // END goal tabs: %s\n"

# sentences of the one-month copy that are about how the fall rules were first tested: not true of the newer goals
FALLHIST = ("and a 10% fall within a month was one of the three outcomes they were first tested against (the fall table in “Setups: ±20% in 2 months” "
            "uses a 20% fall within 2 months), so the test is less independent than it looks.")
FALLHIST_NEW = ("and they were first tested against other outcomes (a 10% fall within a month, a 20% fall within two months and a fall of more than 20% "
                "within three); this shorter goal was added on 15 Dec 2026 without changing them.")
THREE = " rules were tested against three different outcomes, this one among them, so one passing can be luck"
THREE_NEW = " rules were tested against three other outcomes before this goal was added, so one passing can be luck"
KEEP = [("@@F21M@@", "21 * (m + 1)"), ("@@F21T@@", "21 to 126"), ("@@TOP10A@@", "Top 10%"), ("@@TOP10B@@", "top 10%"), ("@@R5A@@", "rounded to the nearest 5%"),
        ("@@R5B@@", "rounded to 5%"), ("@@R5C@@", "nearest 5%")]


def goalify(t, x, ids):
    """The one-month text t -> the same for goal x. ids: 'h' for the holdings block (hsm-), 's' for Table D's section and script (sd-)."""
    t = t.replace(FALLHIST, "@@FALLHIST@@").replace(THREE, "@@THREE@@")
    for k, v in KEEP:
        t = t.replace(v, k)
    t = t.replace("one-month", x["spanA"]).replace("one month", x["span"]).replace("One month", x["span"].capitalize())
    t = re.sub(r"\b1 month\b", x["span1"], t)
    t = re.sub(r"\ba month\b", x["a_span"], t)
    t = re.sub(r"\b21\b", str(x["days"]), t)
    t = t.replace("_m1", "_" + x["g"]).replace("Table D", x["tab"])
    if x["pct"] == "5%":
        t = re.sub(r"(?<![\d.])5%", "2.5%", t)       # the reversal first (half the goal)
        t = t.replace("10%", "5%").replace("0.10", "0.05")
    if ids == "h":
        t = t.replace("hsm", x["hp"])
    else:
        t = t.replace("sd-", x["sp"] + "-").replace("__sd", "__" + x["sp"]).replace("setups-m1", "setups-" + x["g"])
    for k, v in KEEP:
        t = t.replace(k, v)
    left = [m.group(0) for m in re.finditer(r"[^\n]{0,40}(?:\b21\b(?! \* \(m| to 126)|one-month|one month|\b1 month\b|_m1|Table D|\bhsm|\bsd-|__sd\b)[^\n]{0,20}", t)]
    if x["pct"] == "5%":
        left += [m.group(0) for m in re.finditer(r"[^\n]{0,40}(?<![Tt]op )10%[^\n]{0,20}", t)]
    if left:
        sys.exit("goal tabs (%s): the one-month goal is still in: %s" % (x["g"], left[:6]))
    return t.replace("@@FALLHIST@@", FALLHIST_NEW).replace("@@THREE@@", THREE_NEW)


def css(x):
    p, s = x["hp"], x["sp"]
    return ("  <style>\n"
            "    /* the global rules of the one-month tabs, for this goal's copy (scripts/patch_goal_tabs.py) */\n"
            "    :is(#pane-holdings, #pane-strategy) table.hold td.sm :is(.%(p)s-sub, .%(p)s-ml) { white-space: normal; }\n"
            "    #%(p)s-fall-test, #%(p)s-up-cov, #%(p)s-fall-cov { overflow-x: auto; max-width: 100%%; }\n"
            "    :is(#%(p)s-up, #%(p)s-fall, #%(p)s-dn) { grid-template-columns: minmax(0, 1fr); border-top: 0; }\n"
            "    :is(#%(p)s-up, #%(p)s-fall, #%(p)s-dn) .ctl { flex-wrap: wrap; }\n"
            "    :is(#%(p)s-up, #%(p)s-fall, #%(p)s-dn) .ctl select { max-width: 100%%; min-width: 0; }\n"
            "    :is(#%(p)s-up-t, #%(p)s-fall-t, #%(p)s-dn-t, #%(p)s-up-ne-t, #%(p)s-fall-ne-t, #%(s)s-c, #%(s)s-c-ne) > tbody > tr > td { vertical-align: top; }\n"
            "    :is(#%(p)s-up-t, #%(p)s-fall-t, #%(p)s-dn-t) td.%(p)s-mo { min-width: 0; }\n"
            "    .hs-setups > .%(p)s-block:first-of-type { border-top: 0; padding-top: 0; }\n"
            "    .%(p)s-block[hidden] { display: none !important; }\n"
            "    #%(s)s-c-ne td.su-mo { white-space: nowrap; min-width: 6.5rem; }\n"
            "    #%(s)s-a :is(tr.su-var, tr.su-unconf) td.why strong { font-weight: 600; }\n"
            "    #%(s)s-a :is(tr.su-var, tr.su-unconf) td.why { padding-left: 1.4em; }\n"
            "    #%(s)s-a tr.su-unconf td { opacity: 0.55; }\n"
            "    #%(s)s-a tr.su-unconf:hover td, #%(s)s-a tr.su-unconf.sel td { opacity: 0.85; }\n"
            "  </style>\n") % dict(p=p, s=s)


def examples_html(x):
    """Historical examples for goal x (Table B of the two-month tab, for this goal): after "How each setup did"."""
    return ('    <details class="scr-how %(s)s-rates" id="%(s)s-ex-box">\n'
            '      <summary>Historical examples for +%(pct)s within %(a)s: recent past setup days that reached it and that did not (all markets or the market picked below)</summary>\n'
            '      <p class="hs-note" id="%(s)s-b-note"></p>\n'
            '      <div class="tbl-wrap"><table class="hold scr" id="%(s)s-b"><thead></thead><tbody></tbody></table></div>\n'
            '    </details>\n') % dict(s=x["sp"], pct=x["pct"], a=x["a_span"])


def examples_js(x):
    """The script of examples_html(x), inside the copied Table D script (its helpers and state). Drawn only while the box is open,
    and again only when the market or the study changes (the table is redrawn every minute for the live prices)."""
    return ("""    // ---- historical examples for this goal (scripts/patch_goal_tabs.py): the study's most recent hits and misses per setup and market
    const exRows = () => (SU.study && SU.study.examples ? SU.study.examples.filter((e) => inMkt(e.market, SU.mC)).map((e) => Object.assign(e, { _k: e.setup + e.sym + e.date })) : []);
    SU.B = SU.B || { k: 'date', dir: -1, open: null };
    const drawB = table('%(s)s-b', SU.B, [
      { k: 'name', label: 'Stock', val: (e) => e.name, cell: (e) => nameTd(e.sym, e.name) },
      { k: 'market', label: 'Market', cls: 'sec', val: (e) => e.market, cell: (e) => e.market },
      { k: 'setup', label: 'Setup', cls: 'sm', val: (e) => setupName(e.setup), cell: (e) => setupName(e.setup) },
      { k: 'date', label: 'Setup date', dir: -1, val: (e) => e.date, cell: (e) => dTxt(e.date) },
      { k: 'price', label: 'Price at setup', cls: 'num sec', val: (e) => e.price, cell: (e) => pxTxt(e.price, e.cur) },
      { k: 'peak', label: 'Peak price (within %(d)d trading days)', cls: 'num sec', val: (e) => e.peak, cell: (e) => pxTxt(e.peak, e.cur) },
      { k: 'gain', label: 'Gain to peak', cls: 'num', dir: -1, val: (e) => e.gain, cell: (e) => sgn(e.gain) },
      { k: 'days', label: 'Days to +%(pct)s', cls: 'num sec', val: (e) => e.days, cell: (e) => (e.days == null ? '—' : String(e.days)) },
      { k: 'why', label: 'Before the move', cls: 'why sec', val: (e) => e.why, cell: (e) => { const c = td(e.why.length > 120 ? e.why.slice(0, 117) + '…' : e.why, 'why sec'); c.title = e.why; return c; } },
      { k: 'earn', label: 'Earnings in the %(d)d trading days', cls: 'sec', val: (e) => (e.earnings ? 1 : 0), cell: (e) => (e.earnings == null ? '—' : e.earnings ? 'Likely yes' : 'No sign'), tip: 'Inferred: a day with a price gap of 4%% or more on at least 2.5 times the usual volume. Past earnings dates are not in the data.' },
      { k: 'out', label: 'Outcome (+%(pct)s within %(d)d trading days)', val: (e) => e.outcome, cell: (e) => chipTd(e.outcome === 'hit' ? 'Reached' : 'Missed', e.outcome === 'hit' ? 'b2' : 'e1') },
    ], exRows, (e) => {
      const w = document.createElement('div');
      w.append(para(setupName(e.setup) + ' · ' + e.market + ' · setup day ' + dTxt(e.date) + ' at ' + pxTxt(e.price, e.cur) + (e.breakout ? ' · level crossed ' + pxTxt(e.breakout, e.cur) : '') + ' · highest close in the next %(d)d trading days ' + pxTxt(e.peak, e.cur) + ' (' + sgn(e.gain) + '), largest dip on the way ' + sgn(e.drop) + ' · goal +%(pct)s within %(d)d trading days: ' + (e.outcome === 'hit' ? 'reached' : 'missed') + '.'));
      const ul = document.createElement('ul'); ul.className = 'su-list'; e.why.split('; ').forEach((t) => { const li = document.createElement('li'); li.textContent = t; ul.appendChild(li); });
      w.appendChild(ul); return w;
    }, (e) => e._k, () => (SU.study ? 'No examples match.' : 'Loading…'));
    let exKey = null;
    function drawEx() {
      const box = $('%(s)s-ex-box'); if (!box || !box.open || !SU.study) return;
      const k = SU.mC + '|' + (SU.study.built || ''); if (k === exKey) return; exKey = k;
      $('%(s)s-b-note').textContent = 'For each setup and market, the six most recent past setup days that reached +%(pct)s within %(d)d trading days and the six most recent that did not (three of each for a variant), from this goal’s monthly study; not picked for how good they look. Click a row for what the chart looked like going in, using only data up to the setup day.';
      drawB();
    }
    $('%(s)s-ex-box').addEventListener('toggle', drawEx);
""") % dict(s=x["sp"], pct=x["pct"], d=x["days"])


EX_CALL = "      drawRates(); const nc = drawC(); drawR();\n"
EX_FN = "    function drawAll() {\n"


def remove(s):
    s = re.sub(r"<!-- BEGIN goal tabs: ([\w-]+) \(scripts/patch_goal_tabs\.py\) -->\n.*?<!-- END goal tabs: \1 -->\n", "", s, flags=re.S)
    s = re.sub(r"  // BEGIN goal tabs: ([\w-]+) \(scripts/patch_goal_tabs\.py\)\n.*?  // END goal tabs: \1\n", "", s, flags=re.S)
    return s


def take(s, a, b):
    if s.count(a) != 1 or s.count(b) != 1:
        sys.exit("goal tabs: cannot find %r" % a[:60])
    i = s.index(a)
    return s[i:s.index(b, i) + len(b)]


def line_at(s, a):
    if s.count(a) != 1:
        sys.exit("goal tabs: cannot find %r" % a[:60])
    i = s.index(a)
    return s[i:s.index("\n", i) + 1]


def main():
    s = remove(open(PAGE, encoding="utf-8").read())
    if "--remove" in sys.argv:
        open(PAGE, "w", encoding="utf-8").write(s)
        print("goal tabs: removed")
        return
    H = take(s, H_BEGIN, H_END)
    DH = take(s, D_BEGIN, D_END)
    DJ = take(s, J_BEGIN, J_END)
    hb, sb = line_at(s, HB_AT), line_at(s, SB_AT)
    for x in NG:
        if s.count(HP_AT) != 1 or s.count(SP_AT) != 1 or s.count(J_END) != 1:
            sys.exit("goal tabs: the one-month sections are not where expected")
    hbtn, sbtn, hpane, spane, sjs = [], [], [], [], []
    for x in NG:
        b = goalify(hb, x, "h").replace('id="st-setups1"', 'id="st-%s"' % x["sub"]).replace('data-sub="setups1"', 'data-sub="%s"' % x["sub"]) \
            .replace('aria-controls="sub-setups1"', 'aria-controls="sub-%s"' % x["sub"])
        b = re.sub(r">[^<>]*</button>", ">%s</button>" % x["hlabel"], b)
        hbtn.append(b)
        b = goalify(sb, x, "s").replace('id="st-strategy-setups1"', 'id="st-strategy-%s"' % x["sub"]).replace('data-sub="setups1"', 'data-sub="%s"' % x["sub"]) \
            .replace('aria-controls="sub-strategy-setups1"', 'aria-controls="sub-strategy-%s"' % x["sub"])
        b = re.sub(r">[^<>]*</button>", ">%s</button>" % x["slabel"], b)
        sbtn.append(b)
        h = goalify(H, x, "h").replace(goalify(H_BEGIN, x, "h"), "<!-- the %s holdings setup tables: a copy of the one-month tables -->" % x["span1"]) \
            .replace(goalify(H_END, x, "h"), "<!-- end of the %s holdings setup tables -->" % x["span1"])
        hpane.append(MB % x["g"] + '  <div class="subpane" id="sub-%s" role="tabpanel" aria-labelledby="st-%s" hidden>\n' % (x["sub"], x["sub"]) + css(x)
                     + '  <section class="hs-card hs-setups" id="hsetups-%s">\n' % x["g"] + h + "\n  </section>\n  </div>\n" + ME % x["g"])
        d = goalify(DH, x, "s").replace(goalify(D_BEGIN, x, "s"), "<!-- %s: a copy of Table D's section -->" % x["tab"]).replace(goalify(D_END, x, "s"), "<!-- end of %s -->" % x["tab"])
        ra = d.find('id="%s-rates"' % x["sp"])
        rz = d.find("    </details>\n", ra)
        if ra < 0 or rz < 0:
            sys.exit("goal tabs: cannot find the rates box of %s" % x["tab"])
        d = d[:rz + len("    </details>\n")] + examples_html(x) + d[rz + len("    </details>\n"):]
        spane.append(MB % x["g"] + '  <div class="subpane" id="sub-strategy-%s" role="tabpanel" aria-labelledby="st-strategy-%s" hidden>\n' % (x["sub"], x["sub"])
                     + d + "\n  </div>\n" + ME % x["g"])
        j = goalify(DJ, x, "s").replace(goalify(J_BEGIN, x, "s"), "  // %s: a copy of Table D's script (scripts/patch_goal_tabs.py)\n" % x["tab"]) \
            .replace(goalify(J_END, x, "s"), "  // end of %s\n" % x["tab"])
        if j.count(EX_FN) != 1 or j.count(EX_CALL) != 1:
            sys.exit("goal tabs: cannot find where %s's script draws its tables" % x["tab"])
        j = j.replace(EX_FN, examples_js(x) + EX_FN).replace(EX_CALL, EX_CALL.replace("drawR();", "drawR(); drawEx();"))
        sjs.append(JB % x["g"] + j + JE % x["g"])
    s = s.replace(hb, hb + MB % "holdings-buttons" + "".join(hbtn) + ME % "holdings-buttons", 1)
    s = s.replace(sb, sb + MB % "strategy-buttons" + "".join(sbtn) + ME % "strategy-buttons", 1)
    s = s.replace(HP_AT, HP_AT + "".join(hpane), 1)
    s = s.replace(SP_AT, SP_AT + "".join(spane), 1)
    s = s.replace(J_END, J_END + "".join(sjs), 1)
    open(PAGE, "w", encoding="utf-8").write(s)
    print("goal tabs: %s" % ", ".join("%s (%s, %s)" % (x["hlabel"], x["hp"], x["tab"]) for x in NG))


if __name__ == "__main__":
    main()
