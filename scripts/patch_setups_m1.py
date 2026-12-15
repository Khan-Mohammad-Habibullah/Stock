#!/usr/bin/env python3
"""index.html, Strategy tab: "Setups before 10% rises within a month" with Table D, the current candidates for a close at least 10% above
the setup-day close within 21 trading days (one month). The same twelve setups as "Setups before 20% rises"; the success rates, the
estimates, the signal strength, the target, the typical date and the deadline come from the one-month files (data/setups_m1.json,
data/setups_study_m1.json, data/setups_forecast_m1.json, written by the daily and monthly jobs with --goal m1).

Table D is built from Table C's own code: the helpers and the Table C part of the "Setups before 20% rises" script are copied from the page
each time this runs (so later changes to Table C carry over when it is run again), with its element ids moved to sd-, its files to the
one-month ones and every text and number of the goal changed (+10% within 21 trading days instead of +20% within 42). Its own notes, filters,
loading and live prices are written here. Running it again replaces the section and the script. Stops if a piece it expects is missing.
"""
import re
import sys

PAGE = "index.html"
H_BEGIN, H_END = "<!-- BEGIN Table D (scripts/patch_setups_m1.py) -->", "<!-- END Table D -->"
J_BEGIN, J_END = "  // BEGIN Table D (scripts/patch_setups_m1.py)\n", "  // END Table D\n"
SECTION_END = '    <h3>Data, period and limits</h3>\n    <div id="su-method"></div>\n  </section>\n'
SU_START = "  // ---------- Strategy tab: setups before 20% rises"
SU_NEXT = "  // ---------- Strategy tab: look up any stock"

HTML = H_BEGIN + '''
  <style>
    #sd-c td.su-mo { white-space: nowrap; min-width: 6.5rem; }
    #setups-m1 .sd-rates summary { cursor: pointer; }
  </style>
  <section class="hs-card" id="setups-m1">
    <h2>Setups before 10% rises within a month</h2>
    <p class="hs-note">The same twelve setups (and their variants) as &ldquo;Setups before 20% rises&rdquo; (the &ldquo;Setups: +20% in 2 months&rdquo; tab), judged on a smaller, quicker move: a close at least 10% above the setup-day close within one month (21 trading days). Their success rates, the estimates, the signal strength, the targets and the deadlines below are worked out for this goal from its own monthly study on the same stock list and daily bars; the rules themselves are unchanged. A past success rate does not mean a 10% rise will happen, and nothing here says what a stock will do next.</p>
    <p class="hs-note" id="sd-status" aria-live="polite">Loading&hellip;</p>
    <details class="scr-how sd-rates" id="sd-rates">
      <summary>How each setup did for +10% within a month (history, all markets or the market picked below)</summary>
      <p class="hs-note" id="sd-a-note"></p>
      <div class="tbl-wrap"><table class="hold scr" id="sd-a"><thead></thead><tbody></tbody></table></div>
    </details>

    <p class="su-band">Today &middot; current candidates &middot; the list is rebuilt once a trading day, Tuesday to Saturday at 06:00 Stockholm time</p>
    <h3>Table D &ndash; Current candidates for +10% within one month, as of the latest close</h3>
    <p class="hs-note" id="sd-c-note"></p>
    <p class="hs-note su-warn-box" id="sd-c-warn"></p>
    <div class="scr-tabs" id="sd-tabs-c" role="group" aria-label="Market for Table D"></div>
    <div class="ctl">
      <select id="sd-near" aria-label="Which matches to show in Table D">
        <option value="">All conditions met</option>
        <option value="1">Also one condition short</option>
      </select>
      <select id="sd-str" aria-label="Signal strength in Table D" hidden>
        <option value="">All signals</option>
        <option value="strong">Strong or very strong</option>
        <option value="very">Very strong only</option>
      </select>
      <span class="count" id="sd-c-shown"></span>
    </div>
    <div class="tbl-wrap"><table class="hold scr" id="sd-c"><thead></thead><tbody></tbody></table></div>
    <details class="su-ne-box" id="sd-c-ne-box" hidden>
      <summary id="sd-c-ne-sum">Setups with no edge over stocks of the same volatility</summary>
      <p class="hs-note" id="sd-c-ne-note"></p>
      <div class="tbl-wrap"><table class="hold scr" id="sd-c-ne"><thead></thead><tbody></tbody></table></div>
    </details>
    <p class="hs-note" id="sd-c-live"></p>
    <p class="hs-note" id="sd-c-sig"></p>
    <p class="hs-note" id="sd-c-fc"></p>
    <p class="hs-note" id="sd-c-how"></p>
    <h3>Removed from Table D in the last 5 rebuilds</h3>
    <p class="hs-note" id="sd-rm-note"></p>
    <div class="tbl-wrap"><table class="hold scr" id="sd-rm"><thead></thead><tbody></tbody></table></div>
  </section>
''' + H_END + "\n"

TAIL = r'''
    // ---- how each setup did for this goal (data/setups_study_m1.json)
    const drawRates = table('sd-a', SU.A, [
      { k: 'ord', label: 'Setup (rule)', val: (r) => r.ord, cell: (r) => { const c = document.createElement('td'); c.className = 'why'; const b = document.createElement('strong'); b.textContent = (varOf(r.k) ? '↳ ' : isNewGroup(r.k) ? NEW_KEYS[r.k] + ') ' : '') + (varOf(r.k) ? plainName(r.k) : setupName(r.k)); const p = document.createElement('div'); p.className = 'hs-note'; p.textContent = SU.study.setups[r.k].short; c.append(b); varChip(r.k, c); noEdgeChip(r.k, c); c.append(p); return c; } },
      { k: 'n', label: 'Times it appeared', cls: 'num', dir: -1, val: (r) => r.st && r.st.n, cell: (r) => String(r.st ? r.st.n : '—'), tip: 'Setup days over the five years, counting at most one per stock every 21 trading days. Days whose 21-day outcome is not yet known are left out.' },
      { k: 'rate', label: 'Success rate (+10% within 21 trading days)', cls: 'num', dir: -1, val: (r) => r.st && r.st.rate, cell: (r) => rateTxt(r.st), tip: 'Share of those days after which the highest close of the next 21 trading days was at least 10% above the setup-day close. Shown only from 30 cases.' },
      { k: 'rev', label: 'Reversal rate', cls: 'num', val: (r) => r.st && r.st.rev, cell: (r) => revTxt(r.st), tip: 'Share of those days after which a close fell at least 5% below the setup-day close within the 21 trading days (cases whose 21 days have all passed). A case can reach +10% and reverse too. Shown only from 30 cases.' },
      { k: 'matched', label: 'Base rate at the same volatility', cls: 'num sec', dir: -1, val: (r) => r.st && r.st.matched, cell: (r) => (r.st && r.st.matched != null ? fmtPct(r.st.matched) : '—'), tip: 'Volatile stocks rise 10% more often whatever the setup. This is the base rate among days with the same 20-day volatility as this setup’s days.' },
      { k: 'edge', label: 'Edge over same-volatility base (points)', cls: 'num', dir: -1, val: (r) => r.st && r.st.edge, cell: (r) => (r.st && r.st.edge != null ? (r.st.edge > 0 ? '+' : '') + (r.st.edge * 100).toFixed(1) + ' pts' : '—'), tip: 'Success rate minus the base rate among days with the same 20-day volatility, in percentage points. A setup with a negative edge did no better than any stock with the same volatility.' },
      { k: 'test', label: 'Since Jul 2024: success / reversal', cls: 'num sec', dir: -1, val: (r) => r.st && r.st.rate_test, cell: (r) => sinceCell(r.st), tip: 'Success rate (cases) and reversal rate on setup days from 1 July 2024. The twelve original rules were chosen for +20% within 42 trading days, so for this goal no threshold was tuned at all; the variants were chosen looking at both periods and both goals, so for them this is no untouched check (their live record is).' },
      { k: 'days', label: 'Median days to +10%', cls: 'num sec', val: (r) => r.st && r.st.days, cell: (r) => (r.st && r.st.days != null ? String(Math.round(r.st.days)) : '—'), tip: 'Trading days until the close first reached +10%, for the cases that did.' },
      { k: 'drop', label: 'Median largest drop before the peak', cls: 'num sec', dir: -1, val: (r) => r.st && r.st.drop, cell: (r) => (r.st && r.st.drop != null ? sgn(r.st.drop * 100) : '—'), tip: 'Lowest close between the setup day and the peak, against the setup-day close, for the cases that reached +10%.' },
      { k: 'live', label: 'Live record of Table D', cls: 'sm', dir: -1, val: (r) => { const l = live(r.k); return l && l.rate; }, cell: (r) => liveTxt(r.k), tip: 'Names Table D listed, checked 21 trading days after their setup day.' },
    ], () => (SU.study ? SU.study.order.map((k, i) => ({ k, ord: i, st: stat(k, SU.mC), _cls: varCls(k) })) : []), (r) => { const w = document.createElement('div'); w.append(para(SU.study.setups[r.k].short + '. Every condition must be true on the same day:'), checklist(SU.study.setups[r.k].conditions.map((t) => ({ t, ok: null })))); if (varOf(r.k)) w.appendChild(para(varTxt(r.k))); return w; }, (r) => r.k, () => (SU.study ? 'No setups.' : 'Loading…'));

    // ---- notes, status and method text (Table D)
    function paintNotes() {
      const st = SU.study, cu = SU.cur;
      if (st) {
        const pd = st.period;
        $('sd-a-note').textContent = 'Every rule was run on every stock and every day from ' + dTxt(pd.from_) + ' to ' + dTxt(pd.to) + ' (' + st.stock_days.toLocaleString('en-GB') + ' stock-days, ' + st.stocks.with_data + ' stocks). A rise = the highest close in the next 21 trading days at least 10% above the setup-day close. Base rate: how often any stock in the list did that from a random day (' + fmtPct(st.base.All) + ' over the period), so a setup earns its place only above the base rate at the same volatility. The rules were made for “Setups before 20% rises”, so this is a check of the same rules on another goal, not a search for the best rules for it. Last study run ' + dTxt(st.built.slice(0, 10)) + '.' + (SU.mC === 'All' ? '' : ' Market shown: ' + SU.mC + '.');
        $('sd-c-warn').textContent = '⚠ Setups a) to g) (marked “new setup”): ' + NEW_WARN + ' The estimated success rates are built from the same past cases, so this applies to them too.';
      }
      if (cu) {
        const cl = cu.carried && cu.carried.length ? ' Kept from the previous rebuild because those markets had no new daily candle (holiday) or too little data: ' + cu.carried.join(', ') + '.' : '';
        $('sd-c-note').textContent = 'Stocks whose latest completed daily candle shows one of the twelve setups, measured against the exact rules of “Setups before 20% rises” above. Names are added only at the daily rebuild, never during the trading day. Once listed, a name stays until its deadline (21 trading days after its setup day), even when it no longer matches, reaches +10% or falls below its invalidation level; the Status column shows where it stands, with the day it joined the list underneath, and after the deadline it moves to the removed names with its outcome. Between rebuilds only the price and the distances are refreshed (every minute, 15 minutes delayed). A stock that matches more than one setup is shown once, with every setup it matches, sorted by the highest historical success rate for +10% within a month; each setup match is logged separately, so every setup keeps its own live record.' + cl + (cu.first_run ? ' This is the first rebuild, so nothing is marked New yet and the live record starts empty.' : '');
        const le = cu.live_est, ml = st && st.model, lv = $('sd-c-live');
        if (le && le.resolved >= 30) {
          lv.className = 'hs-note' + (le.warn ? ' su-warn' : '');
          lv.textContent = (le.warn ? '⚠ The estimates are running too high: ' : 'Live check of the estimates: ') + 'of ' + le.resolved + ' candidates that have been judged since they were first listed, the average estimated success rate was ' + fmtPct(le.avg_est, 0) + ' and ' + fmtPct(le.actual, 0) + ' actually reached +10% within 21 trading days.';
        } else { lv.className = 'hs-note'; lv.textContent = 'Live check of the estimates: ' + (le ? le.resolved : 0) + ' candidates judged so far; the comparison with what actually happened is shown from 30.'; }
        if (ml) $('sd-c-how').textContent = 'How it is worked out: ' + (ml.kind === 'model'
          ? 'the estimated success rate comes from a statistical model fitted on past cases of all twelve setups before ' + dTxt(ml.cut) + ', judged on +10% within 21 trading days (the setup, daily range, distance from the 52-week high, RSI, volume, the market washout reading, market and size), and kept because on the later cases it scored better (' + ml.brier_model.toFixed(3) + ' against ' + ml.brier_setup.toFixed(3) + ' for the setup’s plain historical rate; lower is better)'
          : 'the model did not score better than each setup’s plain historical rate on the cases since ' + dTxt(ml.cut) + ', so the setup’s historical success rate is shown as “setup average”')
          + ', never above the highest actual rate in any of its five check groups, rounded to the nearest 5%, with a range of the average gap between estimated and actual there (' + (ml.gap * 100).toFixed(1) + ' points). The typical date takes the past cases of the stock’s highest-rate setup that reached +10% and counts the trading days they needed, on the stock’s own exchange calendar from the setup day; the target is the setup-day close plus 10% and the deadline is 21 trading days after the setup day. All of this is built from past cases in a stock list that leaves out companies that fell and dropped out, so it describes the past and is not a forecast.';
        $('sd-rm-note').textContent = 'Names that left Table D, for 5 rebuilds, with the reason: reached +10%, setup failed (a close below its invalidation level), deadline passed (21 trading days after the setup day) or conditions no longer met.';
        const age = tdSince(cu.built_local.slice(0, 10)), el = $('sd-status');
        el.className = 'hs-note';
        let txt = 'Candidates last rebuilt ' + dTxt(cu.built_local.slice(0, 10)) + ' at ' + cu.built_local.slice(11, 16) + ' Stockholm time (daily candles to ' + dTxt(cu.bar_date) + '). History last rerun ' + (st ? dTxt(st.built.slice(0, 10)) : 'n/a') + '.';
        if (age != null && age > 2) { el.className = 'hs-note su-warn'; txt = '⚠ The candidate list is ' + age + ' trading days old (last rebuild ' + dTxt(cu.built_local.slice(0, 10)) + '), so the latest rebuild may have failed. Prices still refresh but the names may be out of date. ' + txt; }
        if (cu.errors && cu.errors.length) txt += ' Notes: ' + cu.errors.join('; ') + '.';
        el.textContent = txt;
      } else if (SU.err) { const el = $('sd-status'); el.className = 'hs-note su-warn'; el.textContent = '⚠ ' + SU.err; }
    }
    function drawAll() {
      document.querySelectorAll('#sd-tabs-c button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.m === SU.mC)));
      drawRates(); const nc = drawC(); drawR();
      $('sd-c-shown').textContent = SU.cur ? nc + ' candidates shown' + (SU.neN ? ' · ' + SU.neN + ' with no edge in the group below the table' : '') : '';
    }
    ['All'].concat(MARKETS).forEach((m) => {
      const b = document.createElement('button'); b.type = 'button'; b.dataset.m = m; b.textContent = m === 'All' ? 'All markets' : m;
      b.addEventListener('click', () => { SU.mC = m; SU.C.open = null; paintNotes(); drawAll(); }); $('sd-tabs-c').appendChild(b);
    });
    $('sd-near').addEventListener('change', (e) => { SU.near = e.target.value; drawAll(); });
    $('sd-str').addEventListener('change', (e) => { SU.str = e.target.value; SU.C.open = null; drawAll(); });

    async function getJson(url) { const r = await fetch(url + '?t=' + Math.floor(Date.now() / 60000), { cache: 'no-cache' }); if (!r.ok) throw new Error(url + ' HTTP ' + r.status); return r.json(); }
    async function load() {
      const errs = [];
      try { SU.study = await getJson('data/setups_study_m1.json'); } catch (e) { errs.push('the one-month study'); }
      try { SU.cur = await getJson('data/setups_m1.json'); } catch (e) { errs.push('the current one-month candidates'); }
      try { SU.fc = await getJson('data/setups_forecast_m1.json'); } catch (e) { SU.fc = null; }
      fcNoteC(); sigNoteC();
      SU.err = errs.length ? 'Could not load ' + errs.join(' or ') + ' yet. They are written by the scheduled rebuilds; try again after the next one.' : null;
      paintNotes(); drawAll(); refreshLive();
    }
    async function refreshLive() {
      if (!SU.cur || document.hidden || (typeof LIVE !== 'undefined' && LIVE.paused)) return;
      const syms = Array.from(new Set(SU.cur.candidates.map((c) => c.sym)));
      if (!syms.length) return;
      try {
        const res = await fetch('https://scanner.tradingview.com/global/scan', { method: 'POST', headers: { 'Content-Type': 'text/plain;charset=UTF-8' }, body: JSON.stringify({ symbols: { tickers: syms }, columns: ['close', 'change'] }) });
        if (!res.ok) throw new Error('HTTP ' + res.status);
        const j = await res.json(); const m = new Map();
        (j.data || []).forEach((x) => m.set(x.s, { close: typeof x.d[0] === 'number' ? x.d[0] : null, change: x.d[1] }));
        if (m.size) { SU.live = m; SU.liveAt = new Date(); }
      } catch (e) { /* keep the last prices */ }
      drawAll();
      const b = SU.liveAt ? 'Prices live from TradingView (15 min delayed), updated ' + SU.liveAt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) + '.' : '';
      const c = $('sd-c-shown'); if (SU.cur) c.textContent = c.textContent.replace(/ · Prices.*$/, '') + (b ? ' · ' + b : '');
    }
    window.__sd = SU;
    window.addEventListener('live-setups', () => { if (SU.cur && !document.hidden) drawAll(); });   // live setup matching (scripts/patch_live_setups.py)
    load();
    setInterval(refreshLive, 60000);
    setInterval(() => { if (!document.hidden) { load(); } }, 3600000);
  })();
'''


def take(s, a, b, what):
    if s.count(a) != 1 or s.count(b) < 1:
        sys.exit("Table D: cannot find %s in the page (%r / %r)" % (what, a[:50], b[:50]))
    i = s.index(a)
    return s[i:s.index(b, i)]


def to_m1(code):
    """Table C's code -> Table D's: ids, the goal's texts and numbers."""
    exact = [
        ("the same model and tags as “Rise setups in your holdings” on the My holdings tab", "the same model and tags as “Rise setups in your holdings (+10% within one month)” on the My holdings tab"),
        ("like the Status column of “Rise setups in your holdings”", "like the Status column of “Rise setups in your holdings (+10% within one month)”"),
        ("console.error('Table C: ", "console.error('Table D: "),
        ("    // ---- Table C\n", "    // ---- Table D (Table C's code, for +10% within 21 trading days)\n"),
    ]
    for old, new in exact:
        if code.count(old) != 1:
            sys.exit("Table D: expected one %r in Table C's code, found %d" % (old[:70], code.count(old)))
        code = code.replace(old, new)
    for old, new in (("'su-c'", "'sd-c'"), ("'su-c-", "'sd-c-"), ("'su-str'", "'sd-str'"), ("'su-rm'", "'sd-rm'")):
        code = code.replace(old, new)
    code = re.sub(r"\b42\b", "21", code)
    code = code.replace("20%", "10%")
    left = re.findall(r"[^\n]{0,40}(?:20%|\b42\b|'su-(?:c|str|rm|near|tabs|status)\b)[^\n]{0,20}", code)
    if left:
        sys.exit("Table D: the original goal or ids are still in: %s" % left[:4])
    return code


def main():
    s = open(PAGE, encoding="utf-8").read()
    at = None   # where the section was: since 4 Dec 2026 it has its own tab on the Strategy page (scripts/patch_page_tabs.py)
    for b0, e0 in ((H_BEGIN, H_END), (J_BEGIN, J_END)):
        if b0 in s:
            i, j = s.index(b0), s.index(e0) + len(e0)
            j += s[j:j + 1] == "\n"
            s = s[:i] + s[j:]
            if b0 == H_BEGIN:
                at = i
    su = take(s, SU_START, SU_NEXT, "the script of “Setups before 20% rises”")
    head = take(su, "  (function () {\n", "    // ---- Table A\n", "the helpers")
    tc = take(su, "    // ---- Table C\n", "    // ---- notes, status and method text\n", "Table C's code")
    for need in ("const SU = {", "function table(", "const checklist", "const inMkt", "const NEW_WARN"):
        if need not in head:
            sys.exit("Table D: %s is not among the helpers" % need)
    for need in ("const drawC = table(", "const drawR = table(", "function sigNoteC()", "function fcNoteC()"):
        if need not in tc:
            sys.exit("Table D: %s is not in Table C's code" % need)
    js = (J_BEGIN + "  // ---------- Strategy tab: Table D, candidates for +10% within one month (data/setups_m1.json, data/setups_study_m1.json, "
          "data/setups_forecast_m1.json); helpers and Table C's code copied from the script above ----------\n"
          + head + to_m1(tc) + TAIL + J_END)
    if s.count(SECTION_END) != 1 or s.count(SU_NEXT) != 1:
        sys.exit("Table D: the end of “Setups before 20% rises” or the next script part is not where expected")
    s = s[:at] + HTML + s[at:] if at is not None else s.replace(SECTION_END, SECTION_END + HTML, 1)
    s = s.replace(SU_NEXT, js + "\n" + SU_NEXT, 1)
    open(PAGE, "w", encoding="utf-8").write(s)
    print("Table D: inserted", len(HTML), "+", len(js), "characters")


if __name__ == "__main__":
    main()
