#!/usr/bin/env python3
"""index.html: the Gold page (a fifth page tab), built like the stock and crypto pages: a header with a live TradingView status line and
a bar of tabs (Forecasts, Charts, Price by month, Signals, Track record). Its data come from data/gold.json (scripts/gold.py, every
morning); the price, the kronor-per-gram figure and TradingView's readings are read live from TradingView's screener every minute while
the page is open (spot gold TVC:GOLD and USD/SEK FX_IDC:USDSEK).

Running it again replaces the page between its markers.
"""
import sys

PAGE = "index.html"
H_BEGIN, H_END = "<!-- BEGIN Gold page (scripts/patch_gold_page.py) -->", "<!-- END Gold page -->"
J_BEGIN, J_END = "<script>\n  // BEGIN Gold page (scripts/patch_gold_page.py)", "  // END Gold page\n</script>\n"
C_BEGIN, C_END = "  /* BEGIN Gold page (scripts/patch_gold_page.py) */", "  /* END Gold page */\n"
PANE_AFTER = '  <section class="hs-card" id="method">'      # the page goes just before the stock method notes (hidden on this page)
JS_BEFORE = "<script>\n  // ---------- parts of each page: the bar of tabs under the header (scripts/patch_page_tabs.py) ----------\n"
CSS_AFTER = "  .pane[hidden] { display: none; }\n"

NAV_OLD = '    <a href="#crypto-strategy" role="tab" id="tab-cryptostrategy" data-tab="cryptostrategy" aria-controls="pane-cryptostrategy" aria-selected="false">Crypto strategy</a>\n'
NAV_NEW = NAV_OLD + '    <a href="#gold" role="tab" id="tab-gold" data-tab="gold" aria-controls="pane-gold" aria-selected="false">Gold</a>\n'
TAB_EDITS = [
    ("crypto: document.getElementById('pane-crypto'), cryptostrategy: document.getElementById('pane-cryptostrategy') };",
     "crypto: document.getElementById('pane-crypto'), cryptostrategy: document.getElementById('pane-cryptostrategy'), gold: document.getElementById('pane-gold') };"),
    ("const HASH = { holdings: '#my-holdings', strategy: '#strategy', crypto: '#crypto-holdings', cryptostrategy: '#crypto-strategy' };",
     "const HASH = { holdings: '#my-holdings', strategy: '#strategy', crypto: '#crypto-holdings', cryptostrategy: '#crypto-strategy', gold: '#gold' };"),
    ("h === '#crypto-strategy' ? 'cryptostrategy' : 'holdings'; };",
     "h === '#crypto-strategy' ? 'cryptostrategy' : h === '#gold' ? 'gold' : 'holdings'; };"),
    ("name === 'cryptostrategy' ? 'Crypto strategy' : 'My holdings'",
     "name === 'cryptostrategy' ? 'Crypto strategy' : name === 'gold' ? 'Gold' : 'My holdings'"),
]

CSS = C_BEGIN + r"""
  body:has(#pane-gold:not([hidden])) #method { display: none; }
  #pane-gold .g-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(255px, 1fr)); gap: var(--cds-gap-md); }
  #pane-gold .g-card { border: 1px solid var(--color-border-line); border-radius: var(--cds-radius); padding: 14px 16px; display: grid; gap: 6px; align-content: start; background: var(--color-bg); }
  #pane-gold .g-card h3 { margin: 0; font-size: var(--cds-font-size-body); font-weight: var(--cds-font-weight-medium); }
  #pane-gold .g-when, #pane-gold .g-foot { margin: 0; color: var(--color-fg-muted); font-size: var(--cds-font-size-caption); }
  #pane-gold .g-mid { margin: 2px 0 0; font-family: var(--font-anthropic-serif); font-size: var(--cds-font-size-heading); font-variant-numeric: tabular-nums; }
  #pane-gold .g-mid small { font-family: var(--font-anthropic-sans); font-size: var(--cds-font-size-caption); color: var(--color-fg-muted); margin-left: 6px; }
  #pane-gold table.hold th { padding: 8px; white-space: normal; vertical-align: bottom; line-height: 1.3; }
  #pane-gold table.hold th.num { min-width: 5.5rem; }
  #pane-gold table.hold tr.g-base td { background: color-mix(in srgb, var(--color-fg) 4%, transparent); font-weight: 500; }
  #pane-gold .g-row { display: flex; justify-content: space-between; gap: 10px; font-size: var(--cds-font-size-caption); font-variant-numeric: tabular-nums; }
  #pane-gold .g-row > span:first-child { color: var(--color-fg-muted); }
  #pane-gold .g-row > span:last-child { text-align: right; }
  #pane-gold .g-bar { display: block; width: 100%; height: 34px; }
  #pane-gold .g-now { font-size: var(--cds-font-size-caption); margin: 0; }
  #pane-gold .g-alt { font-size: var(--cds-font-size-caption); color: var(--color-fg-muted); margin: 0; }
  #pane-gold .g-key { display: flex; flex-wrap: wrap; gap: 6px 16px; font-size: var(--cds-font-size-caption); color: var(--color-fg-muted); }
  #pane-gold .g-key i { display: inline-block; width: 14px; height: 10px; border-radius: 2px; margin-right: 5px; vertical-align: -1px; }
  #pane-gold .g-ctl { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; font-size: var(--cds-font-size-caption); }
  #pane-gold .g-ctl select { font: inherit; padding: 4px 8px; border: 1px solid var(--color-border-line); border-radius: var(--cds-radius); background: var(--color-bg); color: var(--color-fg); }
  #pane-gold table.hold td.wrap { white-space: normal; min-width: 14rem; }
  #pane-gold table.hold tbody tr { cursor: default; }
  #pane-gold .tbl-wrap { max-height: none; }
  #pane-gold .g-chart { position: relative; min-height: 300px; }
  #pane-gold .g-chart svg { display: block; }
  #pane-gold .g-tip { position: absolute; pointer-events: none; background: var(--color-panel); border: 1px solid var(--color-border-line); border-radius: var(--cds-radius); padding: 6px 8px; font-size: var(--cds-font-size-caption); font-variant-numeric: tabular-nums; white-space: nowrap; box-shadow: 0 2px 8px color-mix(in srgb, var(--color-fg) 12%, transparent); }
  #pane-gold .g-tip[hidden] { display: none; }
  #pane-gold .g-big { font-family: var(--font-anthropic-serif); font-size: 1.15em; }
""" + C_END

HTML = H_BEGIN + r"""
  <div class="pane" id="pane-gold" role="tabpanel" aria-labelledby="tab-gold" hidden>
  <header class="hs-head" id="gold-top">
    <h1>Gold</h1>
    <p class="hs-extracted"><span class="dot"></span><span id="g-stamp">Loading&hellip;</span></p>
    <p class="hs-take" id="g-take">Loading the forecasts&hellip;</p>
    <p class="hs-asof">Spot gold (XAU/USD) in US dollars per troy ounce, with kronor per gram at today&rsquo;s exchange rate. The forecasts are made every morning from gold&rsquo;s price history and each stays fixed for its period; the price and TradingView&rsquo;s readings are live while this page is open. These are estimates to weigh, not advice on what to buy or sell.</p>
    <div class="live" id="live-g" role="status" aria-live="polite"><span class="dot"></span><b id="live-msg-g">Connecting to TradingView&hellip;</b><span class="sep">&middot;</span><span id="live-pv-g"></span><button type="button" id="live-btn-g">Pause</button></div>
  </header>

  <nav class="sub-tabs" id="gold-subtabs" data-page="gold" data-hash="#gold" role="tablist" aria-label="Parts of Gold">
    <button type="button" role="tab" id="st-gold-forecasts" data-sub="forecasts" aria-controls="sub-gold-forecasts" aria-selected="true" title="Next trading day, this week, this month, the next 12 months, 3, 5 and 10 years">Forecasts</button>
    <button type="button" role="tab" id="st-gold-charts" data-sub="charts" aria-controls="sub-gold-charts" aria-selected="false" title="The next 12 months, and gold since 1971 with the next 10 years" tabindex="-1">Charts</button>
    <button type="button" role="tab" id="st-gold-months" data-sub="months" aria-controls="sub-gold-months" aria-selected="false" title="Possible price at each month-end over the next year" tabindex="-1">Price by month</button>
    <button type="button" role="tab" id="st-gold-signals" data-sub="signals" aria-controls="sub-gold-signals" aria-selected="false" title="TradingView&rsquo;s readings on the daily, weekly and monthly chart, the board&rsquo;s stock setups run on gold, and the calendar" tabindex="-1">Signals</button>
    <button type="button" role="tab" id="st-gold-record" data-sub="record" aria-controls="sub-gold-record" aria-selected="false" title="How the forecasts did in testing and since this page started, and how they are made" tabindex="-1">Track record</button>
  </nav>

  <div class="subpane" id="sub-gold-forecasts" role="tabpanel" aria-labelledby="st-gold-forecasts">
  <section class="hs-card" id="g-fc">
    <h2>Forecasts</h2>
    <p class="hs-note" id="g-fc-note"></p>
    <div class="g-key" aria-hidden="true"><span><i style="background:color-mix(in srgb, var(--series-1) 18%, transparent)"></i>8 in 10 range</span><span><i style="background:color-mix(in srgb, var(--series-1) 45%, transparent)"></i>middle half</span><span><i style="background:var(--color-fg);width:3px"></i>middle</span><span><i style="background:var(--color-warn);border-radius:50%;width:10px"></i>price now</span></div>
    <div class="g-grid" id="g-cards"></div>
  </section>
  <section class="hs-card" id="g-fc-tbl">
    <h2>All forecasts in one table</h2>
    <p class="hs-note">Prices in US dollars per ounce; the last column in kronor per gram at today&rsquo;s exchange rate. &ldquo;Middle&rdquo; is as likely to be beaten as not; the middle half and the 8-in-10 range are where gold ended that share of the time in testing.</p>
    <div class="tbl-wrap"><table class="hold" id="g-fc-t"><thead><tr><th>Forecast</th><th>From</th><th>To</th><th class="num">Middle</th><th class="num">Middle half</th><th class="num">8 in 10</th><th class="num">Chance higher</th><th class="num">Now, since the start</th><th class="num">Middle, SEK/g</th></tr></thead><tbody></tbody></table></div>
  </section>
  </div>

  <div class="subpane" id="sub-gold-charts" role="tabpanel" aria-labelledby="st-gold-charts" hidden>
  <section class="hs-card" id="g-ch1">
    <h2>The last 12 months and the next 12</h2>
    <p class="hs-note" id="g-ch1-note"></p>
    <div class="g-chart" id="g-c1"></div>
  </section>
  <section class="hs-card" id="g-ch2">
    <h2>Gold since 1971, and the next 10 years</h2>
    <div class="g-ctl"><label for="g-c2-mode">Show</label><select id="g-c2-mode"><option value="nom">Prices as they were, with the forecast</option><option value="real">Prices after inflation (today&rsquo;s dollars)</option></select></div>
    <p class="hs-note" id="g-ch2-note"></p>
    <div class="g-chart" id="g-c2"></div>
  </section>
  </div>

  <div class="subpane" id="sub-gold-months" role="tabpanel" aria-labelledby="st-gold-months" hidden>
  <section class="hs-card" id="g-months">
    <h2>Possible price, month by month</h2>
    <p class="hs-note" id="g-months-note"></p>
    <div class="tbl-wrap"><table class="hold" id="g-months-t"><thead><tr><th>Month-end</th><th class="num">1 in 10 below</th><th class="num">Likely low (1 in 4 below)</th><th class="num">Middle</th><th class="num">Likely high (1 in 4 above)</th><th class="num">1 in 10 above</th><th class="num">Chance above the start</th><th class="num">Middle, SEK/g</th></tr></thead><tbody></tbody></table></div>
  </section>
  </div>

  <div class="subpane" id="sub-gold-signals" role="tabpanel" aria-labelledby="st-gold-signals" hidden>
  <section class="hs-card" id="g-tv">
    <h2>TradingView&rsquo;s readings on gold</h2>
    <p class="hs-note" id="g-tv-note">Spot gold (TVC:GOLD) on the daily, weekly and monthly chart, read live from TradingView every minute while this page is open.</p>
    <div class="tbl-wrap"><table class="hold" id="g-tv-t"><thead><tr><th>Reading</th><th>Daily</th><th>Weekly</th><th>Monthly</th></tr></thead><tbody></tbody></table></div>
    <div class="tbl-wrap"><table class="hold" id="g-perf-t"><thead><tr><th>Change over</th><th class="num">1 week</th><th class="num">1 month</th><th class="num">3 months</th><th class="num">6 months</th><th class="num">This year</th><th class="num">1 year</th><th class="num">5 years</th></tr></thead><tbody></tbody></table></div>
    <div class="tbl-wrap"><table class="hold" id="g-lvl-t"><thead><tr><th>Level</th><th class="num">Price</th><th class="num">Gold now against it</th></tr></thead><tbody></tbody></table></div>
    <p class="hs-note" id="g-tv-how"></p>
  </section>
  <section class="hs-card" id="g-setups">
    <h2>The board&rsquo;s stock setups, run on gold</h2>
    <p class="hs-note" id="g-setups-note"></p>
    <div class="tbl-wrap"><table class="hold" id="g-setups-t"><thead><tr><th>Setup</th><th>Today</th><th class="num">Cases since 2001</th><th class="num">Change a month later</th><th class="num">Higher a month later</th><th class="num">Rose 10% within a month</th><th class="num">Fell 10% within a month</th><th>Last seen</th></tr></thead><tbody></tbody></table></div>
  </section>
  <section class="hs-card" id="g-season">
    <h2>Gold by calendar month</h2>
    <p class="hs-note" id="g-season-note"></p>
    <div class="g-chart" id="g-c3" style="min-height:240px"></div>
  </section>
  </div>

  <div class="subpane" id="sub-gold-record" role="tabpanel" aria-labelledby="st-gold-record" hidden>
  <section class="hs-card" id="g-check">
    <h2>How the forecasts did in testing</h2>
    <p class="hs-note" id="g-check-note"></p>
    <div class="tbl-wrap"><table class="hold" id="g-check-t"><thead><tr><th>Forecast</th><th>Tested on forecasts made</th><th class="num">Forecasts</th><th class="num">Gold went up</th><th class="num">Inside the middle half (aim 50%)</th><th class="num">Inside 8 in 10 (aim 80%)</th><th class="num">Typical miss of the middle</th></tr></thead><tbody></tbody></table></div>
    <p class="hs-note" id="g-tested-note"></p>
  </section>
  <section class="hs-card" id="g-rec">
    <h2>Recent tested forecasts and what happened</h2>
    <div class="g-ctl"><label for="g-rec-h">Forecast</label><select id="g-rec-h"></select></div>
    <p class="hs-note" id="g-rec-note"></p>
    <div class="tbl-wrap"><table class="hold" id="g-rec-t"><thead><tr><th>Made from the close of</th><th>To</th><th class="num">Middle</th><th class="num">Middle half</th><th class="num">8 in 10</th><th class="num">Chance higher</th><th class="num">What happened</th><th>Inside</th></tr></thead><tbody></tbody></table></div>
  </section>
  <section class="hs-card" id="g-log">
    <h2>Forecasts made by this page</h2>
    <p class="hs-note" id="g-log-note"></p>
    <div class="tbl-wrap"><table class="hold" id="g-log-t"><thead><tr><th>Forecast</th><th>From</th><th>To</th><th class="num">Start</th><th class="num">Middle</th><th class="num">Middle half</th><th class="num">Ended at</th><th class="num">Change</th><th>Inside</th></tr></thead><tbody></tbody></table></div>
  </section>
  <section class="hs-card" id="g-how">
    <h2>How the forecasts are made</h2>
    <div id="g-how-body" class="hs-note" style="display:grid;gap:10px;max-width:90ch"></div>
  </section>
  </div>
  </div>
""" + H_END + "\n\n"

JS = J_BEGIN + r"""
  (function () {
    'use strict';
    const $ = (id) => document.getElementById(id);
    const pane = $('pane-gold');
    if (!pane) return;
    const G = { d: null, live: null, liveAt: null, paused: false, err: null, loadErr: null };
    const COLS = ['close', 'change', 'change_abs', 'open', 'high', 'low',
      'Recommend.All', 'Recommend.MA', 'Recommend.Other', 'Recommend.All|1W', 'Recommend.MA|1W', 'Recommend.Other|1W', 'Recommend.All|1M', 'Recommend.MA|1M', 'Recommend.Other|1M',
      'RSI', 'RSI|1W', 'RSI|1M', 'MACD.macd', 'MACD.signal', 'MACD.macd|1W', 'MACD.signal|1W', 'MACD.macd|1M', 'MACD.signal|1M',
      'SMA20', 'SMA50', 'SMA200', 'SMA20|1W', 'SMA50|1W', 'SMA200|1W', 'SMA20|1M', 'SMA50|1M', 'ADX', 'ADX|1W', 'ADX|1M',
      'Perf.W', 'Perf.1M', 'Perf.3M', 'Perf.6M', 'Perf.YTD', 'Perf.Y', 'Perf.5Y', 'price_52_week_high', 'price_52_week_low', 'High.All',
      'Pivot.M.Classic.Middle', 'Pivot.M.Classic.R1', 'Pivot.M.Classic.S1', 'BB.upper', 'BB.lower'];
    const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
    const num = (v, d) => v == null || !isFinite(v) ? '—' : v.toLocaleString('en-GB', { minimumFractionDigits: d || 0, maximumFractionDigits: d || 0 });
    const pct = (x, d) => x == null || !isFinite(x) ? '—' : (x > 0 ? '+' : x < 0 ? '−' : '') + Math.abs(x * 100).toFixed(d == null ? 1 : d) + '%';
    const share = (x) => x == null ? '—' : Math.round(x * 100) + '%';
    const ex = (lr) => Math.exp(lr) - 1;
    const day = (iso, long) => new Date(iso + 'T12:00:00Z').toLocaleDateString('en-GB', long ? { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' } : { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
    const dayNoYear = (iso) => new Date(iso + 'T12:00:00Z').toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' });
    const fx = () => (G.live && G.live.fx) || (G.d && G.d.usdsek);
    const perGram = (usdOz) => usdOz * fx() / G.d.oz_g;
    const nowPx = () => (G.live && G.live.close) || null;
    const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
    const td = (text, cls) => el('td', cls, text);
    const NAMES = { day: 'Next trading day', week: 'This week', month: 'This month', year: 'Next 12 months', y3: '3 years', y5: '5 years', y10: '10 years' };
    const lean = (p) => p >= 0.7 ? ['Likely higher', 'b2'] : p >= 0.56 ? ['Leans higher', 'b1'] : p <= 0.3 ? ['Likely lower', 'e2'] : p <= 0.44 ? ['Leans lower', 'e1'] : ['No clear lean', 'n'];
    const ended = (f) => Date.now() > Date.parse(f.target + 'T22:00:00Z');

    // ------------------------------------------------------------ live price and readings from TradingView
    async function scan(market, tickers, cols) {
      const r = await fetch('https://scanner.tradingview.com/' + market + '/scan', { method: 'POST', body: JSON.stringify({ symbols: { tickers: tickers }, columns: cols }) });
      if (!r.ok) throw new Error('TradingView HTTP ' + r.status);
      const j = await r.json();
      const row = (j.data || [])[0];
      if (!row) throw new Error('no quote');
      return Object.fromEntries(cols.map((c, i) => [c, row.d[i]]));
    }
    async function poll(force) {
      if (G.paused && !force) return;
      if (pane.hidden && !force) return;
      try {
        const [g, f] = await Promise.all([scan('cfd', ['TVC:GOLD'], COLS), scan('forex', ['FX_IDC:USDSEK'], ['close']).catch(() => null)]);
        G.live = g; G.live.fx = f ? f.close : null; G.liveAt = new Date(); G.err = null;
      } catch (e) { G.err = e.message || String(e); }
      paintLive();
    }
    function paintLive() {
      const box = $('live-g'), msg = $('live-msg-g'), pv = $('live-pv-g');
      box.classList.toggle('ok', !!G.live && !G.err && !G.paused);
      box.classList.toggle('err', !!G.err);
      if (G.paused) msg.textContent = 'Live prices paused';
      else if (G.err && !G.live) msg.textContent = 'TradingView did not answer (' + G.err + '); showing the morning update';
      else if (G.live) msg.textContent = 'Live from TradingView · updated ' + G.liveAt.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) + (G.err ? ' (last try failed)' : '');
      if (G.live && G.d) {
        pv.replaceChildren();
        pv.append('Spot gold ', el('b', null, num(G.live.close, 2) + ' USD/oz'), ' · ', el('b', null, num(perGram(G.live.close), 0) + ' SEK/g'), ' · ');
        const ch = el('span', G.live.change >= 0 ? 'pos' : 'neg', pct(G.live.change / 100, 2) + ' today');
        pv.append(ch);
      }
      if (G.d) { paintTake(); paintCards(); paintTable(); paintMonths(); paintSignals(); drawC1(); }
    }
    $('live-btn-g').addEventListener('click', () => { G.paused = !G.paused; $('live-btn-g').textContent = G.paused ? 'Resume' : 'Pause'; if (!G.paused) poll(true); else paintLive(); });
    setInterval(() => poll(false), 60000);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) poll(false); });
    new MutationObserver(() => { if (!pane.hidden && (!G.liveAt || Date.now() - G.liveAt > 50000)) poll(false); }).observe(pane, { attributes: true, attributeFilter: ['hidden'] });

    // ------------------------------------------------------------ header
    function paintTake() {
      const d = G.d, p = nowPx(), m = d.forecasts.find((f) => f.key === 'month');
      const t = $('g-take');
      t.replaceChildren();
      if (p) {
        t.append('Spot gold is ', el('b', null, num(p, 0) + ' USD'), ' an ounce (', el('b', null, num(perGram(p), 0) + ' SEK'), ' a gram)');
        if (G.live['High.All']) t.append(', ' + pct(p / G.live['High.All'] - 1, 0).replace('−', '') + ' below its all-time high of ' + num(G.live['High.All'], 0) + '. ');
        else t.append('. ');
      }
      t.append('Nothing tested foresaw gold’s direction better than its long-run average rise (about ' + Math.round(d.drift_since71 * 100) + '% a year since 1971), so each forecast below is that average with a range that held about as often as it says. ');
      if (m) t.append('This month: middle ', el('b', null, num(m.prices[2], 0)), ', half the chance between ' + num(m.prices[1], 0) + ' and ' + num(m.prices[3], 0) + '.');
      const b = new Date(d.built);
      $('g-stamp').textContent = 'Forecasts updated ' + b.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }) + ', ' + b.toISOString().slice(11, 16) + ' UTC (prices to ' + day(d.data_to) + ')';
    }

    // ------------------------------------------------------------ forecast cards
    function rangeBar(f, p) {
      const W = 300, H = 34, pad = 8;
      const lo = Math.min(f.prices[0], p || Infinity, f.origin_price), hi = Math.max(f.prices[4], p || -Infinity, f.origin_price);
      const span = hi - lo || 1;
      const x = (v) => pad + (v - lo) / span * (W - 2 * pad);
      const ns = 'http://www.w3.org/2000/svg';
      const svg = document.createElementNS(ns, 'svg');
      svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H); svg.setAttribute('class', 'g-bar'); svg.setAttribute('preserveAspectRatio', 'none');
      svg.setAttribute('role', 'img');
      svg.setAttribute('aria-label', '8 in 10 range ' + num(f.prices[0], 0) + ' to ' + num(f.prices[4], 0) + ', middle half ' + num(f.prices[1], 0) + ' to ' + num(f.prices[3], 0) + (p ? ', price now ' + num(p, 0) : ''));
      const rect = (a, b, op) => { const r = document.createElementNS(ns, 'rect'); r.setAttribute('x', x(a)); r.setAttribute('width', Math.max(1, x(b) - x(a))); r.setAttribute('y', 10); r.setAttribute('height', 14); r.setAttribute('rx', 3); r.setAttribute('style', 'fill:color-mix(in srgb, var(--series-1) ' + op + '%, transparent)'); svg.appendChild(r); };
      rect(f.prices[0], f.prices[4], 18); rect(f.prices[1], f.prices[3], 45);
      const line = (v, y1, y2, st) => { const l = document.createElementNS(ns, 'line'); l.setAttribute('x1', x(v)); l.setAttribute('x2', x(v)); l.setAttribute('y1', y1); l.setAttribute('y2', y2); l.setAttribute('style', st); svg.appendChild(l); };
      line(f.prices[2], 7, 27, 'stroke:var(--color-fg);stroke-width:2.5');
      line(f.origin_price, 4, 30, 'stroke:var(--color-fg-muted);stroke-width:1;stroke-dasharray:2 2');
      if (p) { const c = document.createElementNS(ns, 'circle'); c.setAttribute('cx', x(p)); c.setAttribute('cy', 17); c.setAttribute('r', 5.5); c.setAttribute('style', 'fill:var(--color-warn);stroke:var(--color-bg);stroke-width:1.5'); svg.appendChild(c); }
      return svg;
    }
    function whereNow(f, p) {
      if (!p) return '';
      if (p < f.prices[0]) return 'below the 8-in-10 range';
      if (p > f.prices[4]) return 'above the 8-in-10 range';
      if (p < f.prices[1]) return 'below the middle half';
      if (p > f.prices[3]) return 'above the middle half';
      return 'inside the middle half';
    }
    function paintCards() {
      const box = $('g-cards'), p = nowPx(), d = G.d;
      box.replaceChildren();
      d.forecasts.forEach((f) => {
        const c = el('article', 'g-card');
        const lg = lean(f.p_up);
        const head = el('div', 'g-row');
        head.append(el('h3', null, NAMES[f.key] || f.label));
        const chip = el('span', 'chip ' + lg[1], lg[0]);
        head.append(chip);
        c.append(head);
        const isLong = ['year', 'y3', 'y5', 'y10'].includes(f.key);
        c.append(el('p', 'g-when', (f.key === 'day' ? dayNoYear(f.target) : 'to ' + (isLong ? day(f.target) : dayNoYear(f.target))) + ' · from ' + num(f.origin_price, 0) + ', the close of ' + (isLong || f.key === 'month' ? day(f.origin) : dayNoYear(f.origin))));
        const mid = el('p', 'g-mid', num(f.prices[2], 0));
        mid.append(el('small', null, pct(ex(f.q[2]), isLong ? 0 : 1) + ' · ' + num(perGram(f.prices[2]), 0) + ' SEK/g'));
        c.append(mid);
        c.append(rangeBar(f, ended(f) ? null : p));
        const row = (a, b) => { const r = el('div', 'g-row'); r.append(el('span', null, a), el('span', null, b)); c.append(r); };
        row('Middle half', num(f.prices[1], 0) + ' – ' + num(f.prices[3], 0));
        row('8 in 10', num(f.prices[0], 0) + ' – ' + num(f.prices[4], 0));
        row('Chance it ends higher', share(f.p_up));
        if (f.inflation_mu != null) c.append(el('p', 'g-alt', 'If gold only kept pace with inflation (as over 1990–2004): middle ' + num(f.origin_price * Math.exp(f.inflation_mu), 0) + ' (' + pct(ex(f.inflation_mu), 0) + ').'));
        if (ended(f)) c.append(el('p', 'g-now mut', 'This period has ended; its result and the next forecast come with the next morning update.'));
        else if (p) {
          const s = el('p', 'g-now');
          const ch = p / f.origin_price - 1;
          s.append('Now ' + num(p, 0) + ' (', el('span', ch >= 0 ? 'pos' : 'neg', pct(ch, 1)), ' since the start), ' + whereNow(f, p) + '.');
          c.append(s);
        }
        box.appendChild(c);
      });
      const o = d.forecasts.find((f) => f.key === 'month');
      $('g-fc-note').textContent = 'Each forecast was made when its period started and stays fixed until it ends: the next trading day from the last close, this week from the last close of the week before, the rest from the close of ' + day(o.origin) + '. ' +
        'The middle is gold’s long-run average rise for that span, because nothing tested did better (see Track record); the width of each range comes from gold’s recent swings (short spans) or its swings since 1971 (long spans), set so that in testing about half of outcomes fell in the middle half and about 8 in 10 in the wider range. The dot shows the live price.';
    }
    function paintTable() {
      const tb = $('g-fc-t').querySelector('tbody'), p = nowPx();
      tb.replaceChildren();
      G.d.forecasts.forEach((f) => {
        const tr = el('tr');
        const now = el('td', 'num');
        if (p && !ended(f)) { const ch = p / f.origin_price - 1; now.append(el('span', ch >= 0 ? 'pos' : 'neg', pct(ch, 1)), ' · ' + whereNow(f, p).replace('inside ', 'in ')); }
        else now.textContent = ended(f) ? 'ended' : '—';
        tr.append(td(NAMES[f.key]), td(day(f.origin) + ' · ' + num(f.origin_price, 0)), td(day(f.target)), td(num(f.prices[2], 0) + ' (' + pct(ex(f.q[2]), 1) + ')', 'num ml'),
          td(num(f.prices[1], 0) + ' – ' + num(f.prices[3], 0), 'num'), td(num(f.prices[0], 0) + ' – ' + num(f.prices[4], 0), 'num'), td(share(f.p_up), 'num'), now, td(num(perGram(f.prices[2]), 0), 'num'));
        tb.appendChild(tr);
      });
    }

    // ------------------------------------------------------------ month by month
    function paintMonths() {
      const d = G.d, tb = $('g-months-t').querySelector('tbody');
      tb.replaceChildren();
      d.by_month.forEach((r) => {
        const tr = el('tr');
        tr.append(td(r.month), td(num(r.prices[0], 0), 'num mut'), td(num(r.prices[1], 0), 'num'), td(num(r.prices[2], 0), 'num ml'), td(num(r.prices[3], 0), 'num'), td(num(r.prices[4], 0), 'num mut'), td(share(r.p_up), 'num'), td(num(perGram(r.prices[2]), 0), 'num'));
        tb.appendChild(tr);
      });
      const m = d.forecasts.find((f) => f.key === 'month');
      $('g-months-note').textContent = 'From the close of ' + day(m.origin) + ' (' + num(m.origin_price, 0) + ' USD an ounce). Each month-end has a 1 in 4 chance of ending below the likely low and 1 in 4 of ending above the likely high, so half of the outcomes fall between them; 1 in 10 below and above mark the 8-in-10 range. The ranges widen with time: the first month uses gold’s recent swings, month 12 its swings since 1971, and the months between are blended. The SEK figures use today’s exchange rate, so they also move with the krona.';
    }

    // ------------------------------------------------------------ charts
    function axisText(g, x, y, t, anchor) { return g.append('text').attr('x', x).attr('y', y).attr('text-anchor', anchor || 'middle').style('fill', 'var(--color-fg-muted)').style('font-size', 'var(--cds-font-size-caption)').text(t); }
    function drawC1() {
      const box = $('g-c1');
      if (!box || !G.d || typeof d3 === 'undefined') return;
      box.replaceChildren();
      if (pane.hidden || $('sub-gold-charts').hidden) return;
      const d = G.d, m = d.forecasts.find((f) => f.key === 'month');
      const o = new Date(m.origin + 'T00:00:00Z');
      const from = new Date(o); from.setUTCFullYear(from.getUTCFullYear() - 1);
      const hist = d.daily.filter((r) => new Date(r[0] + 'T00:00:00Z') >= from).map((r) => ({ t: new Date(r[0] + 'T00:00:00Z'), v: r[1] }));
      const cone = [{ t: o, q: [m.origin_price, m.origin_price, m.origin_price, m.origin_price, m.origin_price] }].concat(d.by_month.map((r) => ({ t: new Date(r.date + 'T00:00:00Z'), q: r.prices })));
      const W = Math.max(320, box.clientWidth || 640), narrow = W < 560, H = 340, mg = { l: 56, r: narrow ? 50 : 150, t: 12, b: 28 };
      const svg = d3.select(box).append('svg').attr('width', '100%').attr('viewBox', `0 0 ${W} ${H}`).attr('height', H).attr('role', 'img')
        .attr('aria-label', 'Gold over the last 12 months and the forecast ranges for the next 12');
      const x = d3.scaleUtc([hist[0].t, cone[cone.length - 1].t], [mg.l, W - mg.r]);
      const p = nowPx();
      const lo = d3.min([d3.min(hist, (r) => r.v), d3.min(cone, (r) => r.q[0])]), hi = d3.max([d3.max(hist, (r) => r.v), d3.max(cone, (r) => r.q[4]), p || 0]);
      const y = d3.scaleLinear([lo * 0.97, hi * 1.02], [H - mg.b, mg.t]).nice();
      const g = svg.append('g');
      y.ticks(5).forEach((t) => { g.append('line').attr('x1', mg.l).attr('x2', W - mg.r).attr('y1', y(t)).attr('y2', y(t)).style('stroke', 'var(--cds-chart-grid)'); axisText(g, mg.l - 8, y(t) + 4, num(t, 0), 'end'); });
      x.ticks(W < 560 ? 4 : 8).forEach((t) => axisText(g, x(t), H - 8, d3.utcFormat('%b %y')(t)));
      const band = (a, b, op) => g.append('path').datum(cone).attr('d', d3.area().x((r) => x(r.t)).y0((r) => y(r.q[a])).y1((r) => y(r.q[b]))).style('fill', 'color-mix(in srgb, var(--series-1) ' + op + '%, transparent)');
      band(0, 4, 16); band(1, 3, 38);
      g.append('path').datum(cone).attr('d', d3.line().x((r) => x(r.t)).y((r) => y(r.q[2]))).style('fill', 'none').style('stroke', 'var(--color-fg)').style('stroke-width', 1.5).style('stroke-dasharray', '5 4');
      g.append('path').datum(hist).attr('d', d3.line().x((r) => x(r.t)).y((r) => y(r.v))).style('fill', 'none').style('stroke', 'var(--color-fg)').style('stroke-width', 1.6).style('stroke-linejoin', 'round');
      g.append('line').attr('x1', x(o)).attr('x2', x(o)).attr('y1', mg.t).attr('y2', H - mg.b).style('stroke', 'var(--cds-chart-muted)').style('stroke-dasharray', '2 3');
      const last = cone[cone.length - 1];
      [[4, '1 in 10 above'], [3, 'likely high'], [2, 'middle'], [1, 'likely low'], [0, '1 in 10 below']].forEach(([k, lab]) => {
        const t = axisText(g, W - mg.r + 6, y(last.q[k]) + 4, num(last.q[k], 0) + (narrow ? '' : ' ' + lab), 'start');
        t.style('fill', k === 2 ? 'var(--color-fg)' : 'var(--color-fg-muted)');
      });
      if (p) {
        const now = new Date();
        g.append('circle').attr('cx', x(now)).attr('cy', y(p)).attr('r', 5).style('fill', 'var(--color-warn)').style('stroke', 'var(--color-bg)').style('stroke-width', 1.5);
      }
      // hover readout
      const tip = el('div', 'g-tip'); tip.hidden = true; box.appendChild(tip);
      svg.on('mousemove', (ev) => {
        const [mx] = d3.pointer(ev); const t = x.invert(mx);
        let txt;
        if (t <= hist[hist.length - 1].t) { const i = d3.bisector((r) => r.t).center(hist, t); txt = day(hist[i].t.toISOString().slice(0, 10)) + ': ' + num(hist[i].v, 0); }
        else { const i = Math.max(1, d3.bisector((r) => r.t).center(cone, t)); const r = cone[i]; txt = day(r.t.toISOString().slice(0, 10)) + ': middle ' + num(r.q[2], 0) + ', half between ' + num(r.q[1], 0) + ' and ' + num(r.q[3], 0); }
        tip.textContent = txt; tip.hidden = false;
        tip.style.left = Math.min(mx + 12, box.clientWidth - tip.offsetWidth - 4) + 'px'; tip.style.top = '8px';
      }).on('mouseleave', () => { tip.hidden = true; });
      $('g-ch1-note').textContent = 'Daily closes for the last 12 months, then the forecast from the close of ' + day(m.origin) + ': the dashed line is the middle, the dark band the middle half and the light band the 8-in-10 range at each month-end. The orange dot is the live price. History is COMEX gold futures, shifted onto the spot price by the small gap between the two (' + pct(d.basis - 1, 2) + ' on ' + (d.anchor ? day(d.anchor) : 'the last day') + ').';
    }
    function drawC2() {
      const box = $('g-c2');
      if (!box || !G.d || typeof d3 === 'undefined') return;
      box.replaceChildren();
      if (pane.hidden || $('sub-gold-charts').hidden) return;
      const d = G.d, real = $('g-c2-mode').value === 'real';
      const m = d.forecasts.find((f) => f.key === 'month');
      const hist = d.monthly.map((r) => ({ t: new Date(r[0] + '-15T00:00:00Z'), v: real ? r[2] : r[1] })).filter((r) => r.v);
      const o = new Date(m.origin + 'T00:00:00Z');
      const cone = real ? [] : [{ t: o, q: [m.origin_price, m.origin_price, m.origin_price, m.origin_price, m.origin_price] }].concat(d.cone.map((r) => ({ t: new Date(r.date + 'T00:00:00Z'), q: r.prices })));
      const W = Math.max(320, box.clientWidth || 640), narrow = W < 560, H = 360, mg = { l: 56, r: real ? 16 : narrow ? 56 : 150, t: 12, b: 28 };
      const svg = d3.select(box).append('svg').attr('width', '100%').attr('viewBox', `0 0 ${W} ${H}`).attr('height', H).attr('role', 'img')
        .attr('aria-label', real ? 'Gold since 1971 after inflation' : 'Gold since 1971 and the forecast ranges for the next 10 years, on a ratio scale');
      const tEnd = cone.length ? cone[cone.length - 1].t : hist[hist.length - 1].t;
      const x = d3.scaleUtc([hist[0].t, tEnd], [mg.l, W - mg.r]);
      const lo = d3.min(hist, (r) => r.v), hi = d3.max([d3.max(hist, (r) => r.v), cone.length ? d3.max(cone, (r) => r.q[4]) : 0]);
      const y = d3.scaleLog([lo * 0.85, hi * 1.15], [H - mg.b, mg.t]);
      const g = svg.append('g');
      [20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000].filter((t) => t >= lo * 0.85 && t <= hi * 1.15).forEach((t) => {
        g.append('line').attr('x1', mg.l).attr('x2', W - mg.r).attr('y1', y(t)).attr('y2', y(t)).style('stroke', 'var(--cds-chart-grid)');
        axisText(g, mg.l - 8, y(t) + 4, num(t, 0), 'end');
      });
      x.ticks(W < 560 ? 5 : 10).forEach((t) => axisText(g, x(t), H - 8, d3.utcFormat('%Y')(t)));
      if (cone.length) {
        const band = (a, b, op) => g.append('path').datum(cone).attr('d', d3.area().x((r) => x(r.t)).y0((r) => y(r.q[a])).y1((r) => y(r.q[b]))).style('fill', 'color-mix(in srgb, var(--series-1) ' + op + '%, transparent)');
        band(0, 4, 16); band(1, 3, 38);
        g.append('path').datum(cone).attr('d', d3.line().x((r) => x(r.t)).y((r) => y(r.q[2]))).style('fill', 'none').style('stroke', 'var(--color-fg)').style('stroke-width', 1.5).style('stroke-dasharray', '5 4');
        const last = cone[cone.length - 1];
        [[4, '1 in 10 above'], [2, 'middle'], [0, '1 in 10 below']].forEach(([k, lab]) => { const t = axisText(g, W - mg.r + 6, y(last.q[k]) + 4, num(last.q[k], 0) + (narrow ? '' : ' ' + lab), 'start'); t.style('fill', k === 2 ? 'var(--color-fg)' : 'var(--color-fg-muted)'); });
      }
      g.append('path').datum(hist).attr('d', d3.line().x((r) => x(r.t)).y((r) => y(r.v))).style('fill', 'none').style('stroke', 'var(--color-fg)').style('stroke-width', 1.4).style('stroke-linejoin', 'round');
      const tip = el('div', 'g-tip'); tip.hidden = true; box.appendChild(tip);
      svg.on('mousemove', (ev) => {
        const [mx] = d3.pointer(ev); const t = x.invert(mx);
        let txt;
        if (t <= hist[hist.length - 1].t || !cone.length) { const i = d3.bisector((r) => r.t).center(hist, t); const dt = hist[i].t; txt = MONTHS[dt.getUTCMonth()] + ' ' + dt.getUTCFullYear() + ': ' + num(hist[i].v, 0) + (real ? ' in today’s dollars' : ''); }
        else { const i = Math.max(1, d3.bisector((r) => r.t).center(cone, t)); const r = cone[i]; txt = day(r.t.toISOString().slice(0, 10)) + ': middle ' + num(r.q[2], 0) + ', 8 in 10 between ' + num(r.q[0], 0) + ' and ' + num(r.q[4], 0); }
        tip.textContent = txt; tip.hidden = false;
        tip.style.left = Math.min(mx + 12, box.clientWidth - tip.offsetWidth - 4) + 'px'; tip.style.top = '8px';
      }).on('mouseleave', () => { tip.hidden = true; });
      const y10 = d.forecasts.find((f) => f.key === 'y10');
      $('g-ch2-note').textContent = real
        ? 'Gold’s monthly average price since August 1971, in today’s dollars (US consumer prices to ' + d.cpi_to + '). After inflation, gold’s earlier peaks were January 1980 and September 2011; it has spent long stretches, such as 1980–2001, losing value. Ratio scale: equal heights are equal percentage moves.'
        : 'Gold’s monthly average price since August 1971, when the dollar stopped being convertible into gold, then the forecast from the close of ' + day(m.origin) + ' to ' + day(y10.target) + '. Ratio scale: equal heights are equal percentage moves, so a steady rise is a straight line. The range is wide because gold has had decade-long rises and falls: on these monthly averages it rose about 15-fold from 1971 to January 1980, then lost about 60% by 2001.';
    }
    function drawC3() {
      const box = $('g-c3');
      if (!box || !G.d || typeof d3 === 'undefined') return;
      box.replaceChildren();
      if (pane.hidden || $('sub-gold-signals').hidden) return;
      const s = G.d.seasonality;
      const W = Math.max(320, box.clientWidth || 640), H = 240, mg = { l: 48, r: 12, t: 22, b: 26 };
      const svg = d3.select(box).append('svg').attr('width', '100%').attr('viewBox', `0 0 ${W} ${H}`).attr('height', H).attr('role', 'img').attr('aria-label', 'Gold’s average change in each calendar month');
      const x = d3.scaleBand(s.map((r) => r.m), [mg.l, W - mg.r]).padding(0.25);
      const ext = d3.max(s, (r) => Math.abs(r.avg)) * 1.25;
      const y = d3.scaleLinear([-ext, ext], [H - mg.b, mg.t]);
      const g = svg.append('g');
      y.ticks(5).forEach((t) => { g.append('line').attr('x1', mg.l).attr('x2', W - mg.r).attr('y1', y(t)).attr('y2', y(t)).style('stroke', t === 0 ? 'var(--cds-chart-axis)' : 'var(--cds-chart-grid)'); axisText(g, mg.l - 6, y(t) + 4, pct(t, 0), 'end'); });
      s.forEach((r) => {
        g.append('rect').attr('x', x(r.m)).attr('width', x.bandwidth()).attr('y', y(Math.max(0, r.avg))).attr('height', Math.abs(y(r.avg) - y(0))).attr('rx', 2).style('fill', r.avg >= 0 ? 'var(--color-ok)' : 'var(--color-bad)').style('opacity', 0.8)
          .append('title').text(MONTHS[r.m - 1] + ': average ' + pct(r.avg, 1) + ', higher in ' + share(r.up) + ' of ' + r.n + ' years');
        axisText(g, x(r.m) + x.bandwidth() / 2, H - 8, MONTHS[r.m - 1].slice(0, 3));
        axisText(g, x(r.m) + x.bandwidth() / 2, r.avg >= 0 ? y(r.avg) - 5 : y(r.avg) + 13, share(r.up));
      });
      const n = s[0].n;
      $('g-season-note').textContent = 'Average change of gold futures in each calendar month (month-end to month-end), ' + (G.d.daily_from || '2000') + ' to ' + day(G.d.data_to) + ', about ' + n + ' years each; the figure on each bar is how often that month ended higher. Shown for context only: using the same month in earlier years did not improve the monthly forecast in testing.';
    }
    $('g-c2-mode').addEventListener('change', drawC2);
    const drawCharts = () => { drawC1(); drawC2(); drawC3(); };

    // ------------------------------------------------------------ signals (TradingView, live)
    const recLabel = (v) => v == null ? '—' : v > 0.5 ? 'Strong buy' : v > 0.1 ? 'Buy' : v >= -0.1 ? 'Neutral' : v >= -0.5 ? 'Sell' : 'Strong sell';
    const recCls = (v) => v == null ? 'n' : v > 0.5 ? 'b2' : v > 0.1 ? 'b1' : v >= -0.1 ? 'n' : v >= -0.5 ? 'e1' : 'e2';
    function paintSignals() {
      const L = G.live, tb = $('g-tv-t').querySelector('tbody');
      tb.replaceChildren();
      if (!L) { const tr = el('tr'); const c = td('Waiting for TradingView…', 'mut'); c.colSpan = 4; tr.append(c); tb.append(tr); return; }
      const sfx = ['', '|1W', '|1M'];
      const row = (name, f) => { const tr = el('tr'); tr.append(td(name)); sfx.forEach((s) => { const c = el('td'); const v = f(s); if (v instanceof Node) c.append(v); else c.textContent = v; tr.append(c); }); tb.appendChild(tr); };
      const chip = (v) => { const sp = el('span', 'chip ' + recCls(v), recLabel(v)); sp.title = v == null ? '' : v.toFixed(2) + ' on a scale from −1 (strong sell) to +1 (strong buy)'; return sp; };
      row('Technical rating (summary)', (s) => chip(L['Recommend.All' + s]));
      row('Moving averages', (s) => chip(L['Recommend.MA' + s]));
      row('Oscillators', (s) => chip(L['Recommend.Other' + s]));
      row('RSI (14)', (s) => { const v = L['RSI' + s]; return v == null ? '—' : v.toFixed(0) + (v >= 70 ? ' · overbought' : v <= 30 ? ' · oversold' : v >= 55 ? ' · firm' : v <= 45 ? ' · weak' : ''); });
      row('MACD (12, 26, 9)', (s) => { const a = L['MACD.macd' + s], b = L['MACD.signal' + s]; if (a == null || b == null) return '—'; return (a > b ? 'Above its signal line' : 'Below its signal line') + (a > 0 ? ', above zero' : ', below zero'); });
      row('Price against the 20-period average', (s) => { const v = L['SMA20' + s]; return v == null ? '—' : pct(L.close / v - 1, 1) + ' (' + num(v, 0) + ')'; });
      row('Price against the 50-period average', (s) => { const v = L['SMA50' + s]; return v == null ? '—' : pct(L.close / v - 1, 1) + ' (' + num(v, 0) + ')'; });
      row('Price against the 200-period average', (s) => { const v = L['SMA200' + s]; return v == null ? '—' : pct(L.close / v - 1, 1) + ' (' + num(v, 0) + ')'; });
      row('Trend strength (ADX 14)', (s) => { const v = L['ADX' + s]; return v == null ? '—' : v.toFixed(0) + (v >= 25 ? ' · trending' : ' · no strong trend'); });
      const pb = $('g-perf-t').querySelector('tbody'); pb.replaceChildren();
      const tr = el('tr'); tr.append(td('Spot gold'));
      ['Perf.W', 'Perf.1M', 'Perf.3M', 'Perf.6M', 'Perf.YTD', 'Perf.Y', 'Perf.5Y'].forEach((k) => { const v = L[k]; tr.append(td(v == null ? '—' : pct(v / 100, 1), 'num ' + (v >= 0 ? 'pos' : 'neg'))); });
      pb.appendChild(tr);
      const lb = $('g-lvl-t').querySelector('tbody'); lb.replaceChildren();
      [['All-time high', L['High.All']], ['52-week high', L.price_52_week_high], ['52-week low', L.price_52_week_low], ['This month’s pivot (middle of the central pivot range)', L['Pivot.M.Classic.Middle']],
        ['Monthly resistance R1', L['Pivot.M.Classic.R1']], ['Monthly support S1', L['Pivot.M.Classic.S1']], ['Upper Bollinger band (daily)', L['BB.upper']], ['Lower Bollinger band (daily)', L['BB.lower']]].forEach(([n, v]) => {
        const r = el('tr'); r.append(td(n), td(num(v, 0), 'num'), td(v ? pct(L.close / v - 1, 1) + (L.close >= v ? ' above' : ' below') : '—', 'num')); lb.appendChild(r);
      });
      $('g-tv-how').textContent = 'The ratings are TradingView’s own (the gauges under each chart on TradingView): every moving average and oscillator votes buy, sell or neutral, and the rating is the average vote, from −1 to +1; above +0.5 is strong buy, +0.1 to +0.5 buy, −0.1 to +0.1 neutral. These readings are shown for what they say about the trend now; recomputed from gold’s history, the daily ratings (summary, moving averages and oscillators) did not improve any of the forecasts in testing, so the forecasts do not use them.';
    }
    function paintSetups() {
      const S = G.d.setups, tb = $('g-setups-t').querySelector('tbody');
      tb.replaceChildren();
      const b = S.base;
      const rows = S.rows.slice().sort((a, c) => (c.n || 0) - (a.n || 0));
      const base = el('tr', 'g-base');
      base.append(td('Any day, for comparison'), td(''), td(num(b.n, 0) + ' days', 'num'), td(pct(ex(b.r21), 1), 'num'), td(share(b.up21), 'num'), td(share(b.rise10), 'num'), td(share(b.fall10), 'num'), td(''));
      tb.appendChild(base);
      rows.forEach((r) => {
        const tr = el('tr');
        const nm = td(null, 'wrap'); nm.append(el('b', null, r.name), el('br'), el('span', 'mut', (r.side === 'rise' ? 'Rise setup' : 'Fall rule') + ' · ' + r.short));
        nm.title = r.conds.join('\n');
        const now = el('td');
        if (r.active5) now.append(el('span', 'chip ' + (r.side === 'rise' ? 'b1' : 'e1'), 'Seen in the last 5 sessions'));
        else now.textContent = r.met_now + ' of ' + r.need + ' conditions met';
        const f = (v) => td(v == null ? '—' : share(v), 'num');
        tr.append(nm, now, td(String(r.n || 0), 'num'), td(r.n ? pct(ex(r.r21), 1) : '—', 'num'),
          f(r.n ? r.up21 : null), f(r.n ? r.rise10 : null), f(r.n ? r.fall10 : null), td(r.last ? day(r.last) : 'never', 'mut'));
        tb.appendChild(tr);
      });
      const fired = rows.filter((r) => r.n).length;
      $('g-setups-note').textContent = 'The twelve rise setups and six fall rules from the Strategy and My holdings tabs, applied unchanged to gold’s daily bars since 2001, one case per setup at most every 21 sessions, with what gold did over the next month compared with any day. ' +
        'Only ' + fired + ' of the 18 have ever fired on gold: most need daily swings of 2% or more, which gold rarely has (its typical daily move is under 1%), and the three washout rules need a whole stock market’s breadth. ' +
        'The fall rules did not mark weak spells for gold: it rose about as often as usual after them. None of the setups improved any forecast in testing, so none is used; they are listed so you can see what the stock rules say about gold. Hover over a name for its conditions. Volume rules use the front futures contract, whose volume drops around each roll.';
    }

    // ------------------------------------------------------------ track record
    function periodText(key, part) {
      const d = G.d, long = ['y3', 'y5', 'y10'].includes(key);
      if (long) return part === 'choose' ? d.long_choose[0].slice(0, 4) + '–' + d.long_choose[1].slice(0, 4) + ' (methods chosen here)' : d.long_confirm_from.slice(0, 4) + ' onwards (check)';
      return part === 'choose' ? d.choose[0].slice(0, 4) + '–' + d.choose[1].slice(0, 4) + ' (methods chosen here)' : d.confirm_from.slice(0, 4) + ' onwards (check)';
    }
    function paintRecord() {
      const d = G.d, tb = $('g-check-t').querySelector('tbody');
      tb.replaceChildren();
      Object.keys(NAMES).forEach((k) => {
        ['choose', 'confirm'].forEach((part, i) => {
          const c = d.checks[k][part]; if (!c) return;
          const tr = el('tr');
          const off50 = Math.abs(c.in50 - 0.5) > 0.1, off80 = Math.abs(c.in80 - 0.8) > 0.1;
          tr.append(td(i === 0 ? NAMES[k] : ''), td(periodText(k, part)), td(num(c.n, 0), 'num'), td(share(c.up), 'num'), td(share(c.in50), 'num' + (off50 ? ' neg' : '')), td(share(c.in80), 'num' + (off80 ? ' neg' : '')), td(pct(Math.exp(c.mae) - 1, 1).replace('+', '±'), 'num'));
          tb.appendChild(tr);
        });
      });
      $('g-check-note').textContent = 'Every forecast here was made walk-forward: on each past date, with only the prices known on that date. The methods were chosen on the first period and then checked on a later one they had not been chosen on. A good range holds about as often as it says: 50% of outcomes inside the middle half and 80% inside the 8-in-10 range (figures more than 10 points off are in red). ' +
        'For 3, 5 and 10 years the forecasts overlap heavily (one every month, each spanning years), so the ' + (d.checks.y10.confirm.n) + ' ten-year forecasts checked are really only a handful of separate decades: their record says little.';
      const nm = { drift: 'the long-run average', drift_same: 'the average of the horizon’s own past changes since 2000', zero: 'no change', inflation: 'inflation only',
        r1: 'the last day’s change', r5: 'the last week’s change', r21: 'the last month’s change', r63: 'the last 3 months', r126: 'the last 6 months', r252: 'the last 12 months', m12_1: '12-month momentum (last month left out)', sgn12: 'the direction of the last 12 months',
        ma50: 'distance from the 50-day average', ma200: 'distance from the 200-day average', hi252: 'distance from the 52-week high', rsi: 'RSI', tv_all: 'TradingView’s technical rating', tv_ma: 'TradingView’s moving-average rating', tv_osc: 'TradingView’s oscillator rating',
        season: 'the same month in earlier years', value: 'gold’s price after inflation against its average', r60: 'the last 5 years', r12: 'the last 12 months' };
      const setupName = (key) => { const k2 = key.replace(/^s5?_/, ''); if (k2 === 'rise') return 'any rise setup'; if (k2 === 'fall') return 'any fall rule'; if (k2 === 'net') return 'rise setups minus fall rules';
        const row = d.setups.rows.find((x) => x.key === k2); return row ? '\u201c' + row.name + '\u201d' : k2; };
      const parts = Object.keys(NAMES).filter((k) => d.checks[k].runner_up).map((k) => { const r = d.checks[k].runner_up; const n = nm[r.key] || (/^s5?_/.test(r.key) ? 'the setup ' + setupName(r.key) + (r.key.startsWith('s5_') ? ' in the last 5 sessions' : ' on the day') : r.key); return NAMES[k].toLowerCase() + ': ' + n + ' (' + (r.choose_r2 * 100).toFixed(1) + '% better on the first period, ' + (r.confirm_r2 * 100).toFixed(1) + '% on the check)'; });
      $('g-tested-note').textContent = 'Tested for the middle of each forecast, each added to the long-run average as a tilt fitted on past data: the change over the last day, week, month, 3, 6 and 12 months, 12-month momentum and its direction, distance from the 50- and 200-day averages and from the 52-week high, RSI, TradingView’s three technical ratings recomputed from daily bars, the same calendar month in earlier years, each of the board’s rise setups and fall rules, no change, and the average of the horizon’s own changes since 2000; for 3, 5 and 10 years also inflation only, gold’s price after inflation against its average, and the last 1 and 5 years. ' +
        'A method had to beat the long-run average on the first period and again on the check. None did. The best on the first period for each forecast, and how it then did on the check (the share of the average’s squared error it removed): ' + parts.join('; ') + '.';
      const sel = $('g-rec-h');
      if (!sel.options.length) { Object.keys(NAMES).forEach((k) => sel.append(new Option(NAMES[k], k))); sel.value = 'month'; sel.addEventListener('change', paintRec); }
      paintRec(); paintLog(); paintHow();
    }
    function paintRec() {
      const k = $('g-rec-h').value, recs = G.d.records[k].slice().reverse(), tb = $('g-rec-t').querySelector('tbody');
      tb.replaceChildren();
      recs.forEach((r) => {
        const tr = el('tr'), a = r.actual;
        const in50 = a >= r.q[1] && a <= r.q[3], in80 = a >= r.q[0] && a <= r.q[4];
        tr.append(td(day(r.origin)), td(day(r.target)), td(pct(ex(r.mid), 1), 'num'), td(pct(ex(r.q[1]), 1) + ' to ' + pct(ex(r.q[3]), 1), 'num'), td(pct(ex(r.q[0]), 1) + ' to ' + pct(ex(r.q[4]), 1), 'num'),
          td(share(r.p_up), 'num'), td(pct(ex(a), 1), 'num ' + (a >= 0 ? 'pos' : 'neg')), td(in50 ? 'Middle half' : in80 ? '8 in 10' : 'Outside', in80 ? '' : 'neg'));
        tb.appendChild(tr);
      });
      $('g-rec-note').textContent = 'The latest ' + recs.length + ' tested forecasts of this kind, each made with only the prices known at its start, newest first (changes from the starting close; futures prices).';
    }
    function paintLog() {
      const L = G.d.log.slice().reverse(), tb = $('g-log-t').querySelector('tbody');
      tb.replaceChildren();
      if (!L.length) { const tr = el('tr'); const c = td('None has ended yet. The first, the next-trading-day forecast, is checked at the morning update after its session.', 'mut'); c.colSpan = 9; tr.append(c); tb.append(tr); }
      L.forEach((e) => {
        const tr = el('tr');
        tr.append(td(NAMES[e.key]), td(day(e.origin)), td(day(e.target)), td(num(e.origin_price, 0), 'num'), td(num(e.prices ? e.prices[2] : e.origin_price * Math.exp(e.q[2]), 0), 'num'),
          td(num(e.origin_price * Math.exp(e.q[1]), 0) + ' – ' + num(e.origin_price * Math.exp(e.q[3]), 0), 'num'), td(num(e.actual_price, 0), 'num'), td(pct(ex(e.actual), 1), 'num ' + (e.actual >= 0 ? 'pos' : 'neg')),
          td(e.in50 ? 'Middle half' : e.in80 ? '8 in 10' : 'Outside', e.in80 ? '' : 'neg'));
        tb.appendChild(tr);
      });
      const n = L.length, h50 = L.filter((e) => e.in50).length, h80 = L.filter((e) => e.in80).length;
      $('g-log-note').textContent = 'Every forecast this page has made since it started (' + day('2026-12-05') + '), once its last day has closed: ' + (n ? h50 + ' of ' + n + ' ended inside the middle half and ' + h80 + ' inside the 8-in-10 range.' : 'none yet.') + ' Results use TradingView’s spot closes where both ends were recorded, otherwise the change in gold futures.';
    }
    function paintHow() {
      const d = G.d, box = $('g-how-body');
      box.replaceChildren();
      const P = (b, t) => { const p = el('p'); p.style.margin = '0'; if (b) p.append(el('b', null, b + ' ')); p.append(t); box.append(p); };
      P('Prices.', 'Gold’s daily history is COMEX gold futures (the front contract, from Yahoo Finance) since August 2000; its long history is the monthly average price since 1833 (github.com/datasets/gold-prices), used from August 1971, with US consumer prices for the figures after inflation. The page shows spot gold from TradingView (TVC:GOLD), which differs from futures by a small, slowly changing gap. Each forecast is a percentage change applied to spot gold at its starting close: TradingView’s own close, recorded every morning, or before those records began, the latest spot close moved back by the futures’ change.');
      P('The middle.', 'Gold’s average monthly change since August 1971 (about ' + Math.round(d.drift_since71 * 100) + '% a year), scaled to the span of each forecast. The last ten years’ US inflation has been about ' + (d.inflation10 * 100).toFixed(1) + '% a year, so the long-run average assumes gold keeps beating inflation by several points a year, as it has since 1971 on average, though not over 1980–2001. Many readings were tested as tilts on top of this average (see the track record); none improved it on the later check.');
      P('The ranges.', 'Next trading day and this week: gold’s recent daily swings (an average that weights the last few weeks most; now ' + Math.round(d.vol_now.ewma * 100) + '% a year), with the shape of past one-day misses (more big days than a bell curve would have). This month: half recent swings, half swings since 2000. Twelve months to 10 years: gold’s swings since 1971 (from monthly averages, scaled up by a known factor because averaging smooths them), spread as a bell curve on the log scale. Each choice was the one whose ranges fitted best in testing.');
      P('Fixed periods.', 'Each forecast is made when its period starts and stays until it ends, so you can see how it does: the day’s from the last close, the week’s on its first session from the Friday before, the month’s and the longer ones from the last close of the month before. The study behind them is redone on the first day of each month with data to the end of the month before.');
      P('Limits.', 'Gold’s day-to-day and month-to-month direction was not predictable from any reading tested, so a forecast’s middle is no better than a long-run average and the useful part is its range. Gold reacts to interest rates, the dollar, central-bank buying and crises, none of which is forecast here. Ranges assume the future swings like the past; in a crash they can break, as in April 2013 or January 2026. Long-term figures rest on few independent decades. The SEK figures use today’s exchange rate, while the krona moves too.');
    }

    // ------------------------------------------------------------ load
    async function load() {
      try {
        const r = await fetch('data/gold.json?t=' + Math.floor(Date.now() / 60000), { cache: 'no-cache' });
        if (!r.ok) throw new Error('HTTP ' + r.status);
        G.d = await r.json();
        G.d.daily_from = '2000';
      } catch (e) {
        $('g-take').textContent = 'The gold forecasts could not be loaded (' + (e.message || e) + '). They are written by the morning update; try again after it.';
        return;
      }
      paintTake(); paintCards(); paintTable(); paintMonths(); paintSignals(); paintSetups(); paintRecord();
      dash.onData(drawCharts);
      poll(true);
    }
    load();
  })();
""" + J_END


def main():
    s = open(PAGE, encoding="utf-8").read()
    for b0, e0 in ((H_BEGIN, H_END + "\n\n"), (J_BEGIN, J_END), (C_BEGIN, C_END)):
        if b0 in s:
            i, j = s.index(b0), s.index(e0, s.index(b0)) + len(e0)
            s = s[:i] + s[j:]
    if NAV_NEW not in s:
        assert s.count(NAV_OLD) == 1
        s = s.replace(NAV_OLD, NAV_NEW, 1)
    for old, new in TAB_EDITS:
        if new not in s:
            if s.count(old) != 1:
                sys.exit("expected one of %r" % old[:70])
            s = s.replace(old, new, 1)
    assert s.count(PANE_AFTER) == 1 and s.count(JS_BEFORE) == 1 and s.count(CSS_AFTER) == 1
    s = s.replace(PANE_AFTER, HTML + PANE_AFTER, 1)
    s = s.replace(JS_BEFORE, JS + "\n" + JS_BEFORE, 1)
    s = s.replace(CSS_AFTER, CSS_AFTER + CSS, 1)
    open(PAGE, "w", encoding="utf-8").write(s)
    print("Gold page: %d + %d + %d characters" % (len(HTML), len(JS), len(CSS)))


if __name__ == "__main__":
    main()
