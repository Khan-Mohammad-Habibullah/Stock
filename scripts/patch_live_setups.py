#!/usr/bin/env python3
"""index.html: live setup matching on the page, every minute, from TradingView's daily bars.

The daily rebuilds judge the twelve rise setups and the six fall rules on the latest completed close only, and GitHub can start them hours
late. This adds a script that does the same matching in the browser:

  * data/setups_live.json (written by scripts/holdings_setups.py) holds a short window of completed daily bars for every stock of the seven
    markets' lists and every holding (scripts/setups_live.py);
  * every minute the page reads each stock's daily bars from TradingView's screener (today's and the two before), finds the stored last bar
    among them, appends the newer ones and evaluates every setup and fall rule on the newest bar with scripts/live_setups_engine.js, the
    same formulas as scripts/setups_lib.py and scripts/holdings_falls.py (scripts/test_live_setups.py checks them against each other);
    the market washout is worked out the same way, from every stock of the market;
  * Tables C and D ("Current status") and the four holdings tables (Status) use that result whenever TradingView's bar is newer than their
    own latest close, marked "live" while the session is open; the "Setups: in both" tabs follow;
  * under each of those six tables, "Matching now, not in the table yet" lists the stocks (or holdings) whose newest bar meets every
    condition of a setup or fall rule that the table does not list yet; the next daily rebuild decides at the close;
  * and the page reloads itself when the site has been rebuilt (new data or code), when the tab is hidden or the reader has been idle.

Running it again replaces its block and its hooks. Then run scripts/patch_setups_m1.py (Table D is copied from Table C's code) and
scripts/patch_holdings_setups.py and scripts/patch_both_tabs.py if they changed.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import setups_lib as SL        # noqa: E402
import holdings_falls as HF    # noqa: E402

PAGE = "index.html"
BEGIN, END = "<!-- BEGIN live setup matching (scripts/patch_live_setups.py) -->", "<!-- END live setup matching -->"

NAMES = {"rise": {k: SL.SETUPS[k]["name"] for k in SL.LIST}, "fall": {k: HF.FALL_RULES[k]["name"] for k in HF.FALL_LIST}}   # the variants too

CSS = r'''
  <style>
    .lv-box { margin: 14px 0 6px; padding: 10px 12px; border: 1px dashed var(--color-border-line); border-radius: 8px; }
    .lv-box h4 { margin: 0 0 4px; font-size: 0.98rem; }
    .lv-box .hs-note { margin: 4px 0; }
    .lv-box table { margin-top: 6px; }
    .lv-box td.lv-stock p { margin: 0 0 2px; }
    .lv-box td.lv-stock .chart-link { font-weight: 600; text-align: left; }
    .lv-box td.lv-stock { cursor: pointer; }
    .lv-box td.lv-why { white-space: normal; min-width: 14rem; }
    .lv-box .lv-none { color: var(--color-fg-muted, inherit); opacity: 0.8; }
    #lv-reload { position: fixed; right: 14px; bottom: 14px; z-index: 50; max-width: 22rem; padding: 10px 12px; border-radius: 8px;
      background: var(--color-bg, #fff); border: 1px solid var(--color-border-line); box-shadow: 0 2px 10px rgba(0,0,0,.15); font-size: 0.9rem; }
    #lv-reload button { margin-left: 8px; }
  </style>
'''

MODULE = r'''
  <script>
  // ---------- live setup matching (scripts/patch_live_setups.py): the setups and fall rules re-checked every minute on TradingView's daily bars ----------
@@ENGINE@@
  (function () {
    'use strict';
    const E = window.LiveSetupsEngine;
    if (!E) return;
    const NAMES = @@NAMES@@;
    const TZ = { USA: 'America/New_York', Canada: 'America/Toronto', Sweden: 'Europe/Stockholm', Denmark: 'Europe/Copenhagen', Norway: 'Europe/Oslo', Germany: 'Europe/Berlin', Finland: 'Europe/Helsinki' };
    const COLS = ['close', 'high', 'low', 'volume', 'close[1]', 'high[1]', 'low[1]', 'volume[1]', 'close[2]', 'high[2]', 'low[2]', 'volume[2]', 'time'];
    const LS = { data: null, recs: new Map(), at: null, err: null, n: 0, aligned: 0, busy: false, breadth: {} };
    const $ = (id) => document.getElementById(id);
    const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
    const day = (iso) => (iso ? new Date(iso.slice(0, 10) + 'T12:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }) : '—');
    const money = (v, cur) => (v == null || !isFinite(v) ? '—' : v.toLocaleString('en-GB', { minimumFractionDigits: v >= 1000 ? 0 : 2, maximumFractionDigits: v >= 1000 ? 0 : 2 }) + (cur ? ' ' + cur : ''));
    const share = (x) => (x == null || !isFinite(x) ? '—' : Math.round(x * 100) + '%');
    const fmtDate = (ms, tz) => new Intl.DateTimeFormat('en-CA', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date(ms));
    const minutesIn = (ms, tz) => { const p = new Intl.DateTimeFormat('en-GB', { timeZone: tz, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(new Date(ms)); return +p.find((x) => x.type === 'hour').value * 60 + +p.find((x) => x.type === 'minute').value; };
    const paused = () => document.hidden || (typeof LIVE !== 'undefined' && LIVE.paused);

    async function getJson(url) { const r = await fetch(url + '?t=' + Math.floor(Date.now() / 60000), { cache: 'no-cache' }); if (!r.ok) throw new Error(url + ' HTTP ' + r.status); return r.json(); }
    async function load() {
      try { LS.data = await getJson('data/setups_live.json'); LS.err = null; } catch (e) { LS.err = 'not available yet'; }
      poll();
    }

    // one stock: TradingView's bars -> the bars after the stored window, dated, and the features of the newest bar
    function evaluate(sym, W, tv, now) {
      const cal = (LS.data.calendar || {})[W.mk] || [], i0 = cal.indexOf(W.d), tz = TZ[W.mk] || 'UTC';
      // how many sessions TradingView's newest bar is after the stored one: from that bar's own date (its time in the exchange's time zone) and the calendar
      const t0 = tv.time ? fmtDate(tv.time * 1000, tz) : null;
      const hint = t0 == null || i0 < 0 ? null : t0 <= W.d ? 0 : cal.filter((d) => d > W.d && d < t0).length + 1;
      const a = E.align(W, tv, hint);
      if (!a) return null;
      const dates = a.bars.map((b, i) => (i === a.bars.length - 1 && t0 && t0 > W.d ? t0 : i0 >= 0 ? cal[i0 + 1 + i] : null));
      if (dates.some((d) => !d)) return null;
      const date = a.bars.length ? dates[dates.length - 1] : W.d;
      const today = fmtDate(now, tz), ses = ((LS.data.session || {})[W.mk]) || [0, 1440], mins = minutesIn(now, tz);
      const final = date < today || mins >= ses[1] + 20;
      const f = E.build(W, a.bars);
      return { sym, mk: W.mk, date, final, n: a.bars.length, c: f.c, f, closes: a.bars.map((b, i) => ({ d: dates[i], c: b.c })) };
    }

    async function poll() {
      if (!LS.data || LS.busy || paused()) return;
      LS.busy = true;
      try {
        const S = LS.data.stocks, syms = Object.keys(S), tv = new Map(), now = Date.now();
        for (let i = 0; i < syms.length; i += 300) {
          const res = await fetch('https://scanner.tradingview.com/global/scan', { method: 'POST', headers: { 'Content-Type': 'text/plain;charset=UTF-8' }, body: JSON.stringify({ symbols: { tickers: syms.slice(i, i + 300) }, columns: COLS }) });
          if (!res.ok) throw new Error('HTTP ' + res.status);
          const j = await res.json();
          (j.data || []).forEach((x) => { const d = x.d; tv.set(x.s, { c: [d[0], d[4], d[8]], h: [d[1], d[5], d[9]], l: [d[2], d[6], d[10]], v: [d[3], d[7], d[11]], time: d[12] }); });
        }
        const recs = new Map(), groups = {};
        syms.forEach((s) => {
          const t = tv.get(s); if (!t || typeof t.c[0] !== 'number') return;
          let r = null; try { r = evaluate(s, S[s], t, now); } catch (e) { r = null; }
          if (!r) return;
          r.f.sec = S[s].sec || null;     // the stock's sector (the variants' sector strength)
          recs.set(s, r);
          if (S[s].u) (groups[r.mk + '|' + r.date] = groups[r.mk + '|' + r.date] || []).push(r.f);
        });
        const br = {}, cx = {};
        Object.entries(groups).forEach(([k, list]) => { br[k] = E.breadth(list); cx[k] = E.context(list); });
        recs.forEach((r) => {
          const b = br[r.mk + '|' + r.date], c = cx[r.mk + '|' + r.date] || {};
          const R = E.rules(r.f, b == null ? NaN : b, Object.assign({ br10: E.breadth10((LS.data.bh || {})[r.mk], (LS.data.calendar || {})[r.mk], r.date) }, c));
          r.breadth = b;
          r.match = {}; r.met = {}; r.conds = {};
          ['rise', 'fall'].forEach((side) => Object.entries(R[side]).forEach(([k, x]) => { r.match[k] = x.ok; r.met[k] = x.met; r.conds[k] = x.conds; }));
          r.maxAfter = (sd, base) => r.closes.filter((x) => !sd || x.d > sd).reduce((m, x) => Math.max(m, x.c), base == null ? -Infinity : base);
          r.minAfter = (sd, base) => r.closes.filter((x) => !sd || x.d > sd).reduce((m, x) => Math.min(m, x.c), base == null ? Infinity : base);
          delete r.f;
        });
        LS.recs = recs; LS.breadth = br; LS.at = new Date(); LS.n = syms.length; LS.aligned = recs.size; LS.err = null;
      } catch (e) {
        LS.err = 'TradingView could not be reached (' + e.message + ')';
      } finally { LS.busy = false; }
      try { paintAll(); } catch (e) { /* keep the page */ }
      window.dispatchEvent(new Event('live-setups'));
    }

    // ---- "Matching now, not in the table yet", under each table
    const rateRise = (study, k) => { const s = study && (study.stats || []).find((x) => x.setup === k && x.market === 'All'); return s ? { rate: s.rate, n: s.n } : null; };
    const rateFall = (hst, k) => { const r = hst && hst.fall && hst.fall.rules && hst.fall.rules[k]; const a = r && r.results && r.results.all && r.results.all.fall; return a ? { rate: a.rate, n: a.n } : null; };
    const SCOPES = [
      { id: 'lv-c', after: 'su-c', side: 'rise', g: 0.20, days: 42, what: 'Table C', who: 'stocks',
        listed: () => (window.__su && window.__su.cur ? window.__su.cur.candidates.map((c) => c.sym) : null), pool: (S) => Object.keys(S).filter((s) => S[s].u),
        rate: (k) => rateRise(window.__su && window.__su.study, k) },
      { id: 'lv-d', after: 'sd-c', side: 'rise', g: 0.10, days: 21, what: 'Table D', who: 'stocks',
        listed: () => (window.__sd && window.__sd.cur ? window.__sd.cur.candidates.map((c) => c.sym) : null), pool: (S) => Object.keys(S).filter((s) => S[s].u),
        rate: (k) => rateRise(window.__sd && window.__sd.study, k) },
      { id: 'lv-hxu', after: 'hsx-up-t', side: 'rise', g: 0.20, days: 42, what: 'the table above', who: 'holdings',
        listed: () => (window.__hsx && window.__hsx.d ? window.__hsx.d.up.map((r) => r.sym) : null), pool: () => (window.__hsx && window.__hsx.d ? (window.__hsx.d.stocks || []).map((r) => r.sym) : []),
        rate: (k) => rateRise(window.__hsx && window.__hsx.su, k) },
      { id: 'lv-hxf', after: 'hsx-fall-t', side: 'fall', g: 0.20, days: 42, what: 'the table above', who: 'holdings',
        listed: () => (window.__hsx && window.__hsx.d ? (window.__hsx.d.fall_all || []).map((r) => r.sym) : null), pool: () => (window.__hsx && window.__hsx.d ? (window.__hsx.d.stocks || []).map((r) => r.sym) : []),
        rate: (k) => rateFall(window.__hsx && window.__hsx.st, k) },
      { id: 'lv-hmu', after: 'hsm-up-t', side: 'rise', g: 0.10, days: 21, what: 'the table above', who: 'holdings',
        listed: () => (window.__hsm && window.__hsm.d ? window.__hsm.d.up.map((r) => r.sym) : null), pool: () => (window.__hsm && window.__hsm.d ? (window.__hsm.d.stocks || []).map((r) => r.sym) : []),
        rate: (k) => rateRise(window.__hsm && window.__hsm.su, k) },
      { id: 'lv-hmf', after: 'hsm-fall-t', side: 'fall', g: 0.10, days: 21, what: 'the table above', who: 'holdings',
        listed: () => (window.__hsm && window.__hsm.d ? (window.__hsm.d.fall_all || []).map((r) => r.sym) : null), pool: () => (window.__hsm && window.__hsm.d ? (window.__hsm.d.stocks || []).map((r) => r.sym) : []),
        rate: (k) => rateFall(window.__hsm && window.__hsm.st, k) },
      { id: 'lv-se', after: 'se-c', side: 'rise', g: 0.10, days: 10, what: 'Table E', who: 'stocks',
        listed: () => (window.__se && window.__se.cur ? window.__se.cur.candidates.map((c) => c.sym) : null), pool: (S) => Object.keys(S).filter((s) => S[s].u),
        rate: (k) => rateRise(window.__se && window.__se.study, k) },
      { id: 'lv-hw2u', after: 'hw2-up-t', side: 'rise', g: 0.10, days: 10, what: 'the table above', who: 'holdings', tab: '__hw2',
        listed: () => (window.__hw2 && window.__hw2.d ? window.__hw2.d.up.map((r) => r.sym) : null), pool: () => (window.__hw2 && window.__hw2.d ? (window.__hw2.d.stocks || []).map((r) => r.sym) : []),
        rate: (k) => rateRise(window.__hw2 && window.__hw2.su, k) },
      { id: 'lv-hw2f', after: 'hw2-fall-t', side: 'fall', g: 0.10, days: 10, what: 'the table above', who: 'holdings', tab: '__hw2',
        listed: () => (window.__hw2 && window.__hw2.d ? (window.__hw2.d.fall_all || []).map((r) => r.sym) : null), pool: () => (window.__hw2 && window.__hw2.d ? (window.__hw2.d.stocks || []).map((r) => r.sym) : []),
        rate: (k) => rateFall(window.__hw2 && window.__hw2.st, k) },
      { id: 'lv-sf', after: 'sf-c', side: 'rise', g: 0.10, days: 5, what: 'Table F', who: 'stocks',
        listed: () => (window.__sf && window.__sf.cur ? window.__sf.cur.candidates.map((c) => c.sym) : null), pool: (S) => Object.keys(S).filter((s) => S[s].u),
        rate: (k) => rateRise(window.__sf && window.__sf.study, k) },
      { id: 'lv-hw1u', after: 'hw1-up-t', side: 'rise', g: 0.10, days: 5, what: 'the table above', who: 'holdings', tab: '__hw1',
        listed: () => (window.__hw1 && window.__hw1.d ? window.__hw1.d.up.map((r) => r.sym) : null), pool: () => (window.__hw1 && window.__hw1.d ? (window.__hw1.d.stocks || []).map((r) => r.sym) : []),
        rate: (k) => rateRise(window.__hw1 && window.__hw1.su, k) },
      { id: 'lv-hw1f', after: 'hw1-fall-t', side: 'fall', g: 0.10, days: 5, what: 'the table above', who: 'holdings', tab: '__hw1',
        listed: () => (window.__hw1 && window.__hw1.d ? (window.__hw1.d.fall_all || []).map((r) => r.sym) : null), pool: () => (window.__hw1 && window.__hw1.d ? (window.__hw1.d.stocks || []).map((r) => r.sym) : []),
        rate: (k) => rateFall(window.__hw1 && window.__hw1.st, k) },
      { id: 'lv-sg', after: 'sg-c', side: 'rise', g: 0.05, days: 5, what: 'Table G', who: 'stocks',
        listed: () => (window.__sg && window.__sg.cur ? window.__sg.cur.candidates.map((c) => c.sym) : null), pool: (S) => Object.keys(S).filter((s) => S[s].u),
        rate: (k) => rateRise(window.__sg && window.__sg.study, k) },
      { id: 'lv-hw1su', after: 'hw1s-up-t', side: 'rise', g: 0.05, days: 5, what: 'the table above', who: 'holdings', tab: '__hw1s',
        listed: () => (window.__hw1s && window.__hw1s.d ? window.__hw1s.d.up.map((r) => r.sym) : null), pool: () => (window.__hw1s && window.__hw1s.d ? (window.__hw1s.d.stocks || []).map((r) => r.sym) : []),
        rate: (k) => rateRise(window.__hw1s && window.__hw1s.su, k) },
      { id: 'lv-hw1sf', after: 'hw1s-fall-t', side: 'fall', g: 0.05, days: 5, what: 'the table above', who: 'holdings', tab: '__hw1s',
        listed: () => (window.__hw1s && window.__hw1s.d ? (window.__hw1s.d.fall_all || []).map((r) => r.sym) : null), pool: () => (window.__hw1s && window.__hw1s.d ? (window.__hw1s.d.stocks || []).map((r) => r.sym) : []),
        rate: (k) => rateFall(window.__hw1s && window.__hw1s.st, k) },
    ];
    function box(sc) {
      let b = $(sc.id);
      if (b) return b;
      const t = $(sc.after); if (!t) return null;
      const wrap = t.closest('.tbl-wrap') || t;
      b = el('div', 'lv-box'); b.id = sc.id;
      wrap.parentNode.insertBefore(b, wrap.nextSibling);
      return b;
    }
    function paintScope(sc) {
      const b = box(sc); if (!b) return;
      const S = LS.data ? LS.data.stocks : null, listed = sc.listed();
      const head = el('h4', null, 'Matching now, not in ' + sc.what + ' yet');
      if (!S || !listed) { b.replaceChildren(head, el('p', 'hs-note lv-none', LS.err ? 'Live setup matching is ' + LS.err + '.' : 'Loading…')); return; }
      const inT = new Set(listed), keys = Object.keys(NAMES[sc.side]);
      const rows = [];
      sc.pool(S).forEach((s) => {
        const r = LS.recs.get(s);
        if (!r || !r.n || inT.has(s)) return;           // only a bar newer than the rebuild's, for a stock the table does not list
        const ks = keys.filter((k) => r.match[k]);
        if (ks.length) rows.push({ s, r, ks, w: S[s] });
      });
      rows.sort((x, y) => (y.ks.length - x.ks.length) || x.w.nm.localeCompare(y.w.nm));
      const fresh = sc.pool(S).map((x) => LS.recs.get(x)).filter((r) => r && r.n);    // TradingView bars newer than the rebuild's
      const dates = Array.from(new Set(fresh.map((r) => r.date))).sort(), anyLive = fresh.some((r) => !r.final);
      const goal = (sc.side === 'rise' ? '+' : '−') + Math.round(sc.g * 100) + '%';
      const note = el('p', 'hs-note', (sc.who === 'holdings' ? 'Your holdings' : 'Stocks of the seven markets’ lists') + ' whose newest daily bar on TradingView ' +
        (dates.length ? '(' + dates.map(day).join(', ') + ') ' : '') + 'meets every condition of a ' + (sc.side === 'rise' ? 'setup' : 'fall rule') +
        ' that ' + sc.what + ' does not list yet, re-checked every minute with the same rules' + (anyLive ? ' on the prices so far: nothing here is final until the close' : '') +
        '. The next daily rebuild decides on the close and adds the ones that still match, with their setup day, estimate and signal strength. The target and deadline are what they would be if that day were the setup day (' + goal + ' within ' + sc.days + ' trading days).');
      const parts = [head, note];
      if (!rows.length) parts.push(el('p', 'hs-note lv-none', !LS.recs.size ? 'Waiting for TradingView…' : fresh.length ? 'None right now.' : 'TradingView has no daily bar newer than the table’s latest close yet; this list fills in once the next session opens.'));
      else {
        const t = el('table', 'hold scr'), th = el('thead'), tb = el('tbody'), hr = el('tr');
        ['Stock', 'Price now', sc.side === 'rise' ? 'Matching setups (historical success rate)' : 'Matching fall rules (historical rate of a ' + goal + ' fall)', 'Target if it holds at the close', 'Deadline'].forEach((x) => hr.appendChild(el('th', null, x)));
        th.appendChild(hr); t.append(th, tb);
        rows.forEach(({ s, r, ks, w }) => {
          const tr = el('tr'), c0 = el('td', 'lv-stock'), p = el('p');
          if (typeof openChart === 'function') {
            const bt = el('button', 'chart-link', w.nm); bt.type = 'button'; bt.title = 'Open the chart of ' + w.nm;
            bt.addEventListener('click', (e) => { e.stopPropagation(); openChart(s, w.nm); });
            p.appendChild(bt); c0.addEventListener('click', () => openChart(s, w.nm));
          } else p.appendChild(el('b', null, w.nm));
          c0.append(p, el('p', 'mut', s.split(':')[1] + ' · ' + w.mk));
          if (window.__halal) c0.appendChild(window.__halal.slot(s));   // the halal chip of Every holding (scripts/patch_halal_everywhere.py)
          const why = el('td', 'lv-why');
          ks.forEach((k, i) => { const rt = sc.rate(k); why.appendChild(el('div', null, NAMES[sc.side][k] + (rt && rt.rate != null ? ' · ' + share(rt.rate) + ' of ' + rt.n : ''))); });
          why.appendChild(el('div', 'mut', (r.final ? 'close of ' : 'so far on ') + day(r.date)));
          const cal = (LS.data.calendar || {})[w.mk] || [], i0 = cal.indexOf(r.date), dl = i0 >= 0 ? cal[i0 + sc.days] : null;
          tr.append(c0, el('td', 'num', money(r.c, w.cur)), why, el('td', 'num', money(r.c * (sc.side === 'rise' ? 1 + sc.g : 1 - sc.g), w.cur)), el('td', 'sm', dl ? day(dl) : '—'));
          tb.appendChild(tr);
        });
        const wr = el('div', 'tbl-wrap'); wr.appendChild(t); parts.push(wr);
      }
      if (LS.at) parts.push(el('p', 'hs-note mut', 'Live setup matching: ' + LS.aligned + ' of ' + LS.n + ' stocks read from TradingView at ' + LS.at.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) + (LS.err ? ' · ' + LS.err : '') + '.'));
      b.replaceChildren(...parts);
    }
    function paintAll() { SCOPES.forEach((sc) => { try { paintScope(sc); } catch (e) { /* one list never stops the others */ } }); }

    window.__liveSetups = {
      // the result for a stock: { date, final, c, n (bars newer than the rebuild's), match{setup or rule: bool}, met, conds, breadth, maxAfter(setupDay, base), minAfter(...) }
      now: (sym) => LS.recs.get(sym) || null,
      at: () => LS.at, state: () => LS, names: NAMES, poll: poll, paint: paintAll,
    };
    load();
    setInterval(poll, 60000);
    setInterval(() => { if (!document.hidden) load(); }, 3600000);
    document.addEventListener('visibilitychange', () => { if (!document.hidden && (!LS.at || Date.now() - LS.at > 60000)) poll(); });
    window.addEventListener('hashchange', () => setTimeout(paintAll, 60));
  })();

  // ---------- reload when the site has been rebuilt (new daily data or new code): at once while the tab is hidden, otherwise after 3 idle minutes ----------
  (function () {
    const KEY = 'board-scroll';
    try { const s = JSON.parse(sessionStorage.getItem(KEY) || 'null'); sessionStorage.removeItem(KEY); if (s && s.hash === location.hash && Date.now() - s.t < 120000) window.addEventListener('load', () => setTimeout(() => window.scrollTo(0, s.y), 400)); } catch (e) { /* no storage */ }
    let first = null, fresh = false, last = Date.now();
    ['pointerdown', 'keydown', 'wheel', 'touchstart', 'scroll'].forEach((ev) => window.addEventListener(ev, () => { last = Date.now(); }, { passive: true }));
    const idle = () => Date.now() - last > 180000 && !(document.activeElement && /INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)) && !document.querySelector('#chart-modal:not([hidden])');
    function reload() { try { sessionStorage.setItem(KEY, JSON.stringify({ y: window.scrollY, hash: location.hash, t: Date.now() })); } catch (e) { /* no storage */ } location.reload(); }
    function notice() {
      if (document.getElementById('lv-reload')) return;
      const d = document.createElement('div'); d.id = 'lv-reload'; d.setAttribute('role', 'status');
      d.textContent = 'The board has been rebuilt with newer data. It refreshes by itself when you pause for a few minutes.';
      const b = document.createElement('button'); b.type = 'button'; b.textContent = 'Refresh now'; b.addEventListener('click', reload);
      d.appendChild(b); document.body.appendChild(d);
    }
    async function check() {
      try {
        const r = await fetch(location.pathname, { method: 'HEAD', cache: 'no-store' });
        const len = r.headers.get('content-length') || ((r.headers.get('etag') || '').split('-')[1] || '');
        if (!len) return;
        if (first == null) { first = len; return; }
        if (len !== first) fresh = true;
      } catch (e) { return; }
      if (!fresh) return;
      if (document.hidden || idle()) reload(); else notice();
    }
    setTimeout(check, 5000);
    setInterval(check, 300000);
    setInterval(() => { if (fresh && idle()) reload(); }, 30000);
    document.addEventListener('visibilitychange', () => { if (document.hidden && fresh) reload(); });
  })();
  </script>
'''

# ---- Table C's hooks (Table D gets them when scripts/patch_setups_m1.py copies Table C's code again)
NOWC_OLD = "    const nowC = (c) => { const h = fcOfC(c); return h && h.now ? h.now : null; };\n"
NOWC_NEW = ("    // the latest reading: the daily rebuild's close, or the page's own matching on TradingView's newer daily bar (scripts/patch_live_setups.py)\n"
            "    const nowC = (c) => {\n"
            "      const h = fcOfC(c), n = h && h.now ? h.now : null, L = window.__liveSetups ? window.__liveSetups.now(c.sym) : null;\n"
            "      if (!L || !L.n || (n && L.date <= n.date) || (!n && c.bar_date && L.date <= c.bar_date)) return n;\n"
            "      const sd = n && n.setup_day ? n.setup_day : c.stock_entry_bar, same = n && n.setup_day === sd;\n"
            "      return { date: L.date, close: L.c, match: L.match, live: !L.final, setup_day: sd, max_close: L.maxAfter(sd, same ? n.max_close : null), min_close: L.minAfter(sd, same ? n.min_close : null) };\n"
            "    };\n")
WHEN_OLD = "      const n = nowC(c), p = px(c), when = n ? ' (close of ' + dTxt(n.date) + ')' : '';\n"
WHEN_NEW = ("      const n = nowC(c), p = px(c), when = n ? (n.live ? ' (' + dTxt(n.date) + ', price so far)' : ' (close of ' + dTxt(n.date) + ')') : '';\n"
            "      const lat = n && n.live ? 'Today’s price so far (' + dTxt(n.date) + ', TradingView, re-checked every minute with the same rules; the close decides)' : 'The latest close' + when, lv = n && n.live ? ' · live' : '';\n")
STAT_OLD = [
    ("{ r: 2, t: 'Now matching', cls: 'b1', tip: 'It was one condition short when the list was built; on the latest close' + when + ' it meets every condition of: '",
     "{ r: 2, t: 'Now matching' + lv, cls: 'b1', tip: 'It was one condition short when the list was built; ' + (n && n.live ? lat.charAt(0).toLowerCase() + lat.slice(1) : 'on the latest close' + when) + ' it meets every condition of: '"),
    ("{ r: 4, t: 'One condition short', cls: 'am', tip: 'Still one condition short' + (fresh ? ' on the latest close' + when : '') + '.' }",
     "{ r: 4, t: 'One condition short' + (fresh ? lv : ''), cls: 'am', tip: 'Still one condition short' + (fresh ? (n.live ? ' at today’s price so far (' + dTxt(n.date) + ')' : ' on the latest close' + when) : '') + '.' }"),
    ("{ r: 2, t: 'Still matching', cls: 'b1', tip: 'The latest close' + (fresh ? when : ' (when the list was built)') + ' still meets every condition of: '",
     "{ r: 2, t: 'Still matching' + (fresh ? lv : ''), cls: 'b1', tip: (fresh ? lat : 'The latest close (when the list was built)') + ' still meets every condition of: '"),
    ("{ r: 3, t: 'No longer matching', cls: 'n', tip: 'The latest close' + when + ' no longer meets every condition of any listed setup. The row stays in the table until its deadline.' }",
     "{ r: 3, t: 'No longer matching' + lv, cls: 'n', tip: lat + ' no longer meets every condition of any listed setup. The row stays in the table until its deadline.' }"),
    ("Judged on the latest completed close, which can be newer than the list, and the live price.' },",
     "Judged on the latest completed close, which can be newer than the list, and the live price; while TradingView has a newer daily bar than the rebuild, every listed setup is re-checked on it every minute with the same rules (marked “live” until the close).' },",
     "(marked “live” until the close)."),   # the third item: the text that shows it is done (scripts/patch_setup_columns.py adds to this tip)
]
LISTEN_OLD = "    window.__su = SU;\n    load();\n"
LISTEN_NEW = "    window.__su = SU;\n    window.addEventListener('live-setups', () => { if (SU.cur && !document.hidden) drawAll(); });\n    load();\n"


def main():
    s = open(PAGE, encoding="utf-8").read()
    if BEGIN in s:
        i, j = s.index(BEGIN), s.index(END) + len(END)
        j += s[j:j + 1] == "\n"
        s = s[:i] + s[j:]
    engine = open(os.path.join(HERE, "live_setups_engine.js"), encoding="utf-8").read()
    engine = "\n".join("  " + ln if ln else ln for ln in engine.rstrip("\n").split("\n"))
    block = BEGIN + "\n" + CSS + MODULE.replace("@@ENGINE@@", engine).replace("@@NAMES@@", json.dumps(NAMES, ensure_ascii=False)) + END + "\n"
    if "</body>" in s:
        s = s.replace("</body>", block + "</body>", 1)
    else:   # the page has no closing body tag: the block goes at the very end
        s = s.rstrip("\n") + "\n" + block

    # Table C's hooks: only in Table C's own code (Table D is rebuilt from it by scripts/patch_setups_m1.py)
    cut = s.index("  // BEGIN Table D (scripts/patch_setups_m1.py)") if "  // BEGIN Table D (scripts/patch_setups_m1.py)" in s else len(s)
    head, tail = s[:cut], s[cut:]
    for item in [(NOWC_OLD, NOWC_NEW), (WHEN_OLD, WHEN_NEW)] + STAT_OLD + [(LISTEN_OLD, LISTEN_NEW)]:
        old, new = item[0], item[1]
        done = item[2] if len(item) > 2 else new
        if done in head:
            continue
        if head.count(old) != 1:
            sys.exit("Table C: expected one %r, found %d" % (old[:80], head.count(old)))
        head = head.replace(old, new)
    s = head + tail
    open(PAGE, "w", encoding="utf-8").write(s)
    print("live setup matching: %d characters" % len(block))


if __name__ == "__main__":
    main()
