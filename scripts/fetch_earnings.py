#!/usr/bin/env python3
"""Earnings results and analyst rating changes of the setup study's stocks since Nov 2021 (24 Dec 2026), for an offline test of whether
they raise the setups' success rate (scripts/test_earnings_setups.py). Writes data/earnings_history.json.gz; the page does not read it.

Source: Yahoo Finance through yfinance (no key), with the study's Yahoo symbols (scripts/setups_data.py: the 70 largest companies of each of
the board's seven markets, the TradingView screener's list; board_lib.yahoo_candidates for the Yahoo ticker):
  * earnings: Ticker.get_earnings_dates(limit=40): for each report, its date and time (exchange time), the EPS estimate, the reported EPS
    and the surprise in %;
  * analysts: Ticker.upgrades_downgrades: for each action, its date, the firm and the action (up / down / main / init / reit), and the
    price-target change where Yahoo gives one (raises / lowers / maintains / announces, with the prior and new target). The grade names
    are not kept.
About one request a second, each tried up to four times. Later runs refetch everything Yahoo gives and keep the stored records older than
120 days before the last fetch that Yahoo no longer returns (a merge, so the history only grows).

If most US study stocks have fewer than 8 past reports since Nov 2021, the earnings part is marked unusable ("earnings_ok": false). Then,
only if the environment has ALPHAVANTAGE_KEY, the US reports are fetched from Alpha Vantage (EARNINGS endpoint) instead.

  python3 scripts/fetch_earnings.py [--out data/earnings_history.json.gz] [--only NASDAQ:AAPL,...]
"""
import argparse
import datetime as dt
import gzip
import json
import math
import os
import statistics
import sys
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import board_lib as BL  # noqa: E402

SINCE = "2021-11-01"
KEEP_DAYS = 120
PAUSE = 1.0          # seconds between requests
MIN_REPORTS = 8      # the earnings part needs most US stocks to have at least this many past reports
OUT = "data/earnings_history.json.gz"
E_COLS = ["date (exchange)", "time (exchange)", "EPS estimate", "reported EPS", "surprise %"]
A_COLS = ["date", "firm", "action (up / down / main / init / reit)", "price-target change (raises / lowers / maintains / announces)", "prior target", "new target"]


def num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) or math.isinf(v) else round(v, 4)


def retry(f, *a, tries=4):
    """f(*a) with waits of 5, 20 and 60 seconds between tries (Yahoo answers bursts with rate limits)."""
    last = None
    for i in range(tries):
        try:
            return f(*a)
        except Exception as e:      # yfinance raises its own errors (rate limits, missing data) as well as network errors
            last = e
            if i < tries - 1:
                time.sleep((5, 20, 60)[i])
    raise last


def earnings_rows(df):
    """yfinance get_earnings_dates frame -> [[date, time, estimate, reported, surprise %], ...] since SINCE, past reports only."""
    if df is None or not len(df):
        return []
    out = []
    today = dt.date.today().isoformat()
    cols = {c.lower().replace(" ", ""): c for c in df.columns}
    ce, cr, cs = cols.get("epsestimate"), cols.get("reportedeps"), cols.get("surprise(%)")
    for ts, r in df.iterrows():
        try:
            d, t = ts.strftime("%Y-%m-%d"), ts.strftime("%H:%M")
        except Exception:
            continue
        if d < SINCE or d > today:
            continue
        est, rep = num(r[ce]) if ce else None, num(r[cr]) if cr else None
        sur = num(r[cs]) if cs else None
        if rep is None and d >= today:
            continue
        out.append([d, t, est, rep, sur])
    return sorted({x[0]: x for x in out}.values())


def analyst_rows(df):
    """yfinance upgrades_downgrades frame -> [[date, firm, action, price-target change, prior target, new target], ...] since SINCE."""
    if df is None or not len(df):
        return []
    out = []
    has_pt = "priceTargetAction" in df.columns
    for ts, r in df.iterrows():
        try:
            d = ts.strftime("%Y-%m-%d")
        except Exception:
            continue
        if d < SINCE:
            continue
        act = str(r.get("Action") or "").strip().lower() or None
        pa = str(r.get("priceTargetAction") or "").strip().lower() if has_pt else ""
        p0, p1 = num(r.get("priorPriceTarget")), num(r.get("currentPriceTarget"))
        if p0 is not None and p0 <= 0:
            p0 = None
        if p1 is not None and p1 <= 0:
            p1 = None
        if pa not in ("raises", "lowers", "maintains", "announces"):
            pa = "raises" if (p0 and p1 and p1 > p0) else "lowers" if (p0 and p1 and p1 < p0) else None
        out.append([d, str(r.get("Firm") or "").strip(), act, pa, p0, p1])
    return sorted(out, key=lambda x: (x[0], x[1], x[2] or ""))


def merge(old, new, key, fetched_before):
    """Keep the old records older than KEEP_DAYS before the last fetch that the new fetch no longer has; the new fetch wins elsewhere."""
    if not old:
        return new
    cut = (dt.date.fromisoformat(fetched_before) - dt.timedelta(days=KEEP_DAYS)).isoformat() if fetched_before else ""
    have = {key(x) for x in new}
    kept = [x for x in old if x[0] < cut and key(x) not in have]
    return sorted(kept + new, key=lambda x: tuple("" if v is None else str(v) for v in x[:3]))


def alpha_vantage(ticker, key):
    """Alpha Vantage EARNINGS (quarterlyEarnings) -> the same rows as earnings_rows."""
    url = "https://www.alphavantage.co/query?function=EARNINGS&symbol=%s&apikey=%s" % (urllib.parse.quote(ticker), urllib.parse.quote(key))
    with urllib.request.urlopen(url, timeout=45) as r:
        j = json.load(r)
    if "quarterlyEarnings" not in j:
        raise RuntimeError(str(j.get("Note") or j.get("Information") or j.get("Error Message") or "no quarterlyEarnings")[:160])
    out = []
    for q in j["quarterlyEarnings"]:
        d = q.get("reportedDate")
        if not d or d < SINCE:
            continue
        t = {"pre-market": "08:00", "post-market": "16:30"}.get(q.get("reportTime"), "")
        out.append([d, t, num(q.get("estimatedEPS")), num(q.get("reportedEPS")), num(q.get("surprisePercentage"))])
    return sorted({x[0]: x for x in out}.values())


def coverage(S, U):
    """Per market: stocks with data (of the market's study stocks), and the median number of past reports / analyst actions per stock."""
    cov = {}
    for mk, rows in U.items():
        es = [len([x for x in (S.get(d["sym"], {}).get("earnings") or []) if x[2] is not None and x[3] is not None]) for d in rows]
        an = [len(S.get(d["sym"], {}).get("analysts") or []) for d in rows]
        cov[mk] = dict(stocks=len(rows), with_reports=sum(n > 0 for n in es), with_8_reports=sum(n >= MIN_REPORTS for n in es),
                       median_reports=statistics.median(es) if es else 0, median_reports_covered=statistics.median([n for n in es if n]) if any(es) else 0,
                       with_actions=sum(n > 0 for n in an), median_actions=statistics.median(an) if an else 0,
                       median_actions_covered=statistics.median([n for n in an if n]) if any(an) else 0,
                       with_target_changes=sum(any(x[3] in ("raises", "lowers") for x in (S.get(d["sym"], {}).get("analysts") or [])) for d in rows))
    return cov


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--only", default="", help="comma-separated TradingView symbols (a test run)")
    a = ap.parse_args()
    import setups_data as SD
    import yfinance as yf
    print("yfinance", getattr(yf, "__version__", "?"), flush=True)
    U = SD.universe()
    print({k: len(v) for k, v in U.items()}, flush=True)
    prev, prev_meta = {}, {}
    if os.path.exists(a.out):
        try:
            prev_meta = json.load(gzip.open(a.out, "rt", encoding="utf-8"))
            prev = prev_meta.get("stocks", {})
        except Exception:
            prev = {}
    todo = [d for rows in U.values() for d in rows]
    if a.only:
        keep = set(a.only.split(","))
        todo = [d for d in todo if d["sym"] in keep]
    today = dt.date.today().isoformat()
    S, log, t0 = {}, [], time.time()
    for i, d in enumerate(todo):
        sym = d["sym"]
        old = prev.get(sym) or {}
        yt = (BL.yahoo_candidates(sym, d.get("country")) or [None])[0]
        e = dict(name=d.get("description") or d["name"], market=d["market"], yt=yt, fetched=today)
        if yt is None:
            log.append("%s: no Yahoo ticker" % sym)
            continue
        tk = yf.Ticker(yt)
        for part, call, parse, key in (("earnings", lambda: tk.get_earnings_dates(limit=40), earnings_rows, lambda x: x[0]),
                                       ("analysts", lambda: tk.upgrades_downgrades, analyst_rows, lambda x: (x[0], x[1], x[2]))):
            try:
                rows = parse(retry(call))
                e[part] = merge(old.get(part) or [], rows, key, old.get(part + "_fetched"))
                e[part + "_fetched"] = today
            except Exception as ex:
                log.append("%s %s: %s" % (sym, part, str(ex)[:160]))
                e[part] = old.get(part) or []
                e[part + "_fetched"] = old.get(part + "_fetched")
                e[part + "_stale"] = True
            time.sleep(PAUSE)
        S[sym] = e
        if (i + 1) % 25 == 0:
            print("%d / %d stocks, %.0f s" % (i + 1, len(todo), time.time() - t0), flush=True)
    in_list = {d["sym"] for rows in U.values() for d in rows}
    for sym, old in prev.items():          # a stock not fetched this time keeps its history (marked when it left the study list)
        S.setdefault(sym, dict(old, left_list=True) if sym not in in_list else old)
    # the earnings part needs most US stocks to have MIN_REPORTS past reports
    us = [d["sym"] for d in U.get("USA", [])]
    n8 = sum(len([x for x in (S.get(s, {}).get("earnings") or []) if x[3] is not None and x[2] is not None]) >= MIN_REPORTS for s in us)
    earnings_ok, earnings_src = n8 * 2 > len(us), "yahoo"
    if not earnings_ok:
        key = os.environ.get("ALPHAVANTAGE_KEY", "").strip()
        print("earnings part: only %d of %d US study stocks have %d or more past reports on Yahoo%s" % (
            n8, len(us), MIN_REPORTS, "; trying Alpha Vantage" if key else "; no ALPHAVANTAGE_KEY, so the earnings part stops here"), flush=True)
        if key:
            for s in us:
                try:
                    S[s]["earnings"] = alpha_vantage(s.split(":")[1].replace("/", "."), key)
                    S[s]["earnings_src"] = "alphavantage"
                except Exception as ex:
                    log.append("%s Alpha Vantage: %s" % (s, str(ex)[:160]))
                time.sleep(PAUSE)
            n8 = sum(len([x for x in (S.get(s, {}).get("earnings") or []) if x[3] is not None and x[2] is not None]) >= MIN_REPORTS for s in us)
            earnings_ok, earnings_src = n8 * 2 > len(us), "alphavantage (US)"
    cov = coverage(S, U)
    out = dict(built=dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), since=SINCE, source="Yahoo Finance through yfinance " + getattr(yf, "__version__", "?"),
               earnings_ok=earnings_ok, earnings_source=earnings_src, us_with_8_reports=n8, us_stocks=len(us), earnings_columns=E_COLS, analyst_columns=A_COLS,
               note="A report or action is dated by its own day (exchange time for reports); a test counts it only from the next trading day. Grade names are not kept.",
               coverage=cov, stocks=S, log=log)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with gzip.open(a.out, "wt", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))
    print("earnings history: %d stocks, %d reports, %d analyst actions, %d problems, %.0f s; earnings part %s (%d of %d US stocks with %d+ reports)" % (
        len(S), sum(len(v.get("earnings") or []) for v in S.values()), sum(len(v.get("analysts") or []) for v in S.values()), len(log), time.time() - t0,
        "usable" if earnings_ok else "NOT usable", n8, len(us), MIN_REPORTS))
    print("coverage (stocks with data of 70; median per stock over all 70 / over the covered ones):")
    for mk, c in cov.items():
        print("  %-8s reports: %2d stocks (%2d with %d+), median %s / %s | analyst actions: %2d stocks, median %s / %s | with target changes: %d" % (
            mk, c["with_reports"], c["with_8_reports"], MIN_REPORTS, c["median_reports"], c["median_reports_covered"], c["with_actions"], c["median_actions"],
            c["median_actions_covered"], c["with_target_changes"]))
    for x in log[:60]:
        print("  " + x)


if __name__ == "__main__":
    main()
