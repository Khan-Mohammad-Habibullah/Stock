#!/usr/bin/env python3
"""Fetch gold's price history for the Gold page (scripts/gold.py) -> data/gold_history.json.

  daily     COMEX gold futures, front month (Yahoo GC=F), open/high/low/close/volume since August 2000
  usdsek    US dollars in Swedish kronor (Yahoo SEK=X), daily
  monthly   gold's monthly average price since 1833 (github.com/datasets/gold-prices; World Bank Pink Sheet as a fallback),
            extended with month-end closes from the daily series, so the long-term study can use 1971 onwards
  cpi       US consumer prices (FRED CPIAUCSL), monthly, for gold's price after inflation
  tv        a check of TradingView's screener for gold (TVC:GOLD and others): which columns it returns, for the live page

Public data only; run by .github/workflows/gold.yml. Each part that fails is reported and left out, never invented.
"""
import csv
import http.cookiejar
import io
import json
import os
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "data", "gold_history.json")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36"
_opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))   # as the stock rebuild does


def get(url, body=None, timeout=40):
    hdr = {"User-Agent": UA}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        hdr["Content-Type"] = "text/plain;charset=UTF-8"
    for k in range(5):
        try:
            with _opener.open(urllib.request.Request(url, data=data, headers=hdr), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (400, 404) or k == 4:
                raise
            if e.code == 429:   # Yahoo asks to slow down: wait longer each time
                time.sleep(15 * (k + 1))
                continue
        except Exception:
            if k == 4:
                raise
        time.sleep(3 * (k + 1))


def yahoo_daily(sym):
    err = None
    for host in ("query1", "query2"):
        try:
            # an explicit date range: with range=max Yahoo quietly returns monthly bars instead of daily ones
            j = json.loads(get("https://%s.finance.yahoo.com/v8/finance/chart/%s?period1=946684800&period2=%d&interval=1d&events=history"
                               % (host, urllib.parse.quote(sym), int(time.time()) + 86400)))
            break
        except Exception as e:
            err = e
            time.sleep(5)
    else:
        raise err
    res = j["chart"]["result"][0]
    if res["meta"].get("dataGranularity", "1d") != "1d":
        raise Exception("Yahoo gave %s bars, not daily" % res["meta"].get("dataGranularity"))
    q = res["indicators"]["quote"][0]
    rows = []
    for i, t in enumerate(res.get("timestamp") or []):
        o, h, l, c, v = (q[k][i] for k in ("open", "high", "low", "close", "volume"))
        if c is None or c <= 0:
            continue
        d = time.strftime("%Y-%m-%d", time.gmtime(t + res["meta"].get("gmtoffset", 0)))
        rows.append([d, o if o else c, h if h else c, l if l else c, c, v or 0])
    # one row per date (the latest wins)
    seen = {}
    for r in rows:
        seen[r[0]] = r
    return [seen[d] for d in sorted(seen)], res["meta"]


def stooq_daily(sym):
    """Daily bars from Stooq's CSV download (spot gold xauusd since 1793 in monthly steps, daily in recent decades)."""
    txt = get("https://stooq.com/q/d/l/?s=%s&i=d" % sym).decode("utf-8", "replace")
    rows = []
    for r in list(csv.reader(io.StringIO(txt)))[1:]:
        try:
            o, h, l, c = (float(x) for x in r[1:5])
            rows.append([r[0], o, h, l, c, float(r[5]) if len(r) > 5 and r[5] else 0])
        except (ValueError, IndexError):
            pass
    if len(rows) < 100:
        raise Exception("Stooq %s: %r" % (sym, txt[:120]))
    return rows


def long_monthly():
    for url in ("https://raw.githubusercontent.com/datasets/gold-prices/main/data/monthly.csv",
                "https://raw.githubusercontent.com/datasets/gold-prices/master/data/monthly.csv"):
        try:
            txt = get(url).decode("utf-8")
            rows = [(r[0][:7], float(r[1])) for r in csv.reader(io.StringIO(txt)) if r and r[0][:1].isdigit() and r[1]]
            if rows:
                return rows, url
        except Exception as e:
            print("  long monthly from %s failed: %s" % (url, e))
    # fallback: the World Bank's commodity price data (monthly averages since 1960)
    try:
        import openpyxl
        url = "https://thedocs.worldbank.org/en/doc/5d903e848db1d1b83e0ec8f744e55570-0350012021/related/CMO-Historical-Data-Monthly.xlsx"
        wb = openpyxl.load_workbook(io.BytesIO(get(url, timeout=120)), read_only=True, data_only=True)
        ws = wb["Monthly Prices"]
        col, rows = None, []
        for r in ws.iter_rows(values_only=True):
            if col is None:
                for i, v in enumerate(r):
                    if isinstance(v, str) and v.strip().lower() == "gold":
                        col = i
                continue
            if isinstance(r[0], str) and "M" in r[0] and isinstance(r[col], (int, float)):
                y, m = r[0].split("M")
                rows.append(("%s-%s" % (y, m.zfill(2)), float(r[col])))
        if rows:
            return rows, url
    except Exception as e:
        print("  World Bank fallback failed: %s" % e)
    return [], None


def cpi_us():
    """US consumer prices, monthly since 1913: github.com/datasets/cpi-us (from the BLS), FRED as a fallback."""
    for url in ("https://raw.githubusercontent.com/datasets/cpi-us/main/data/cpiai.csv",
                "https://raw.githubusercontent.com/datasets/cpi-us/master/data/cpiai.csv"):
        try:
            txt = get(url).decode("utf-8")
            rows = []
            for r in list(csv.reader(io.StringIO(txt)))[1:]:
                try:
                    rows.append((r[0][:7], float(r[1])))
                except (ValueError, IndexError):
                    pass
            if rows:
                return rows, url
        except Exception as e:
            print("  CPI from %s failed: %s" % (url, e))
    return fred("CPIAUCSL"), "FRED CPIAUCSL"


def fred(series):
    txt = get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + series).decode("utf-8")
    out = []
    for r in list(csv.reader(io.StringIO(txt)))[1:]:
        try:
            out.append((r[0][:7], float(r[1])))
        except (ValueError, IndexError):
            pass
    return out


TV_COLS = ["name", "description", "close", "open", "high", "low", "change", "change_abs", "volume", "currency", "type",
           "RSI", "RSI[1]", "MACD.macd", "MACD.signal", "SMA20", "SMA50", "SMA100", "SMA200", "EMA20", "EMA50", "EMA200",
           "BB.upper", "BB.lower", "ADX", "ADX+DI", "ADX-DI", "Stoch.K", "Stoch.D", "CCI20", "Mom", "AO", "W.R", "UO", "VWMA",
           "Ichimoku.BLine", "HullMA9", "Recommend.All", "Recommend.MA", "Recommend.Other",
           "Recommend.All|1W", "Recommend.MA|1W", "Recommend.Other|1W", "RSI|1W", "MACD.macd|1W", "MACD.signal|1W", "SMA20|1W", "SMA50|1W", "SMA200|1W", "close|1W",
           "Recommend.All|1M", "Recommend.MA|1M", "Recommend.Other|1M", "RSI|1M", "MACD.macd|1M", "MACD.signal|1M", "SMA20|1M", "SMA50|1M", "close|1M",
           "Perf.W", "Perf.1M", "Perf.3M", "Perf.6M", "Perf.YTD", "Perf.Y", "Perf.5Y", "Perf.All", "High.1M", "Low.1M", "High.3M", "Low.3M",
           "price_52_week_high", "price_52_week_low", "High.All", "Low.All", "Volatility.D", "Volatility.W", "Volatility.M", "ATR",
           "Pivot.M.Classic.Middle", "Pivot.M.Classic.R1", "Pivot.M.Classic.S1"]
TV_SYMS = {"cfd": ["TVC:GOLD", "OANDA:XAUUSD", "FOREXCOM:XAUUSD", "TVC:DXY", "TVC:US10Y"],
           "forex": ["FX_IDC:USDSEK", "FX_IDC:XAUSEK", "OANDA:XAUSEK", "FX_IDC:XAUUSD"],
           "futures": ["COMEX:GC1!"]}


def tv_check():
    out = {}
    for market, syms in TV_SYMS.items():
        url = "https://scanner.tradingview.com/%s/scan" % market
        good = []
        for c in TV_COLS:   # find the columns this market accepts, one by one (a bad column fails the whole request)
            try:
                get(url, {"symbols": {"tickers": syms[:1]}, "columns": [c]}, timeout=20)
                good.append(c)
            except Exception:
                pass
        try:
            j = json.loads(get(url, {"symbols": {"tickers": syms}, "columns": good}))
            out[market] = {"columns": good, "rows": [{"s": r["s"], "d": dict(zip(good, r["d"]))} for r in j.get("data", [])]}
        except Exception as e:
            out[market] = {"columns": good, "error": str(e)}
        print("  TradingView %s: %d columns, %d symbols" % (market, len(good), len(out[market].get("rows", []))))
    return out


def main():
    out = {"fetched": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "sources": {}}
    try:
        old = json.load(open(OUT))
    except Exception:
        old = {}
    try:
        d, meta = yahoo_daily("GC=F")
        out["daily"], out["sources"]["daily"] = d, "Yahoo Finance GC=F (COMEX gold futures, front month), %s" % meta.get("currency")
        if len(d) < 5000:
            raise Exception("only %d daily bars" % len(d))
        print("daily gold: %d bars %s .. %s, last %.2f" % (len(d), d[0][0], d[-1][0], d[-1][4]))
    except Exception as e:
        print("daily gold from Yahoo failed: %s" % e)
        try:
            d = stooq_daily("xauusd")
            out["daily"], out["sources"]["daily"] = d, "Stooq XAUUSD (spot gold, USD per troy ounce)"
            print("daily gold from Stooq: %d bars %s .. %s, last %.2f" % (len(d), d[0][0], d[-1][0], d[-1][4]))
        except Exception as e2:
            print("daily gold from Stooq failed: %s" % e2)
    # spot gold (XAU/USD), the price TradingView's live page shows (TVC:GOLD): forecasts are built on it when it is there
    try:
        sp = stooq_daily("xauusd")
        sp = [r for r in sp if r[0] >= "1990-01-01"]
        if len(sp) < 5000:
            raise Exception("only %d spot bars" % len(sp))
        out["spot"], out["sources"]["spot"] = sp, "Stooq XAUUSD (spot gold, USD per troy ounce)"
        print("spot gold: %d bars %s .. %s, last %.2f" % (len(sp), sp[0][0], sp[-1][0], sp[-1][4]))
    except Exception as e:
        print("spot gold from Stooq failed: %s" % e)
    try:
        d, _ = yahoo_daily("SEK=X")
        out["usdsek"] = [[r[0], r[4]] for r in d]
        out["sources"]["usdsek"] = "Yahoo Finance SEK=X"
        print("USD/SEK: %d days, last %.4f" % (len(d), d[-1][4]))
    except Exception as e:
        print("USD/SEK from Yahoo failed: %s" % e)
        try:
            d = stooq_daily("usdsek")
            out["usdsek"], out["sources"]["usdsek"] = [[r[0], r[4]] for r in d], "Stooq USDSEK"
            print("USD/SEK from Stooq: %d days, last %.4f" % (len(d), d[-1][4]))
        except Exception as e2:
            print("USD/SEK from Stooq failed: %s" % e2)
    rows, url = long_monthly()
    if rows:
        out["monthly"], out["sources"]["monthly"] = rows, url
        print("long monthly gold: %d months %s .. %s" % (len(rows), rows[0][0], rows[-1][0]))
    try:
        c, src = cpi_us()
        out["cpi"], out["sources"]["cpi"] = c, src
        print("CPI: %d months to %s" % (len(c), c[-1][0]))
    except Exception as e:
        print("CPI failed: %s" % e)
    if "--tv" in sys.argv:
        try:
            out["tv"] = tv_check()
        except Exception as e:
            print("TradingView check failed: %s" % e)
    for k in ("daily", "spot", "usdsek", "monthly", "cpi", "tv"):
        if k not in out and k in old:   # a source failed today: keep the last good copy, and say so
            out[k] = old[k]
            out["sources"][k] = old.get("sources", {}).get(k)
            out.setdefault("stale", []).append(k)
            print("  kept the earlier copy of", k)
    if "daily" not in out:
        sys.exit("no daily gold prices")
    json.dump(out, open(OUT, "w"), separators=(",", ":"))
    print("wrote", OUT, os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    main()
