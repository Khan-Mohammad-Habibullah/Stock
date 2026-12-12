#!/usr/bin/env python3
"""The wider learning list of the monthly study (12 Dec 2026): stocks like the user's holdings, for the challenger model (edge_model.py).

On top of the study's 490 stocks (the 70 largest of each of the seven markets, setups_data.py), the challenger is also fitted on:
  * every current holding (data/portfolio.json) that is a company share listed in one of the seven markets and not in the study list;
  * the companies ranked RANK_FROM to RANK_TO (71-200) by market value in each of the seven markets, with the same screener rule as the
    study list (common stocks listed in the market and based in that country, one share class per company), as listed on the study date.
A stock is kept only with at least MIN_BARS daily bars (2 years) and a median daily traded value (close x volume over its last year) of at
least MIN_USD (USD 1 million). Bars are fetched the same way as the study's (Yahoo Finance, 6 years, split- and dividend-adjusted, checked
against the screener's close) and stored in a cached file (CACHE), which the second goal's study and reruns within MAX_AGE days reuse.
If fetching takes longer than FETCH_BUDGET seconds the list is cut to ranks 71-150 (RANK_SHORT) to keep the monthly run inside its time
limit; the cut stocks are reported as dropped with that reason.

Survivorship: the lists are today's, so they contain only companies that still exist and are listed; companies that fell away (delisted,
merged, bankrupt) are missing from the past, which flatters past success rates. The study note says so.

  python3 scripts/learn_list.py [--out cache/learn_bars.json.gz] [--rank-to 200]   # fetch and write the cached file (runs on Actions)
"""
import argparse
import concurrent.futures
import datetime
import gzip
import json
import os
import sys
import threading
import time

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import board_lib as L
import holdings_falls as HF
import setups_data as SD

RANK_FROM, RANK_TO, RANK_SHORT = 71, 200, 150
MIN_BARS = 504            # two years of daily bars
MIN_USD = 1e6             # median daily traded value over the last 252 sessions, in USD
CACHE = "cache/learn_bars.json.gz"
MAX_AGE = 3               # days a cached file is reused
FETCH_BUDGET = 20 * 60    # seconds; beyond it the list is cut to ranks 71-150
PORT = "data/portfolio.json"


def ranked(rank_from=RANK_FROM, rank_to=RANK_TO):
    """{market: [row, ...]}: the companies ranked rank_from..rank_to by market value, same rule as the study list (SD.universe)."""
    out = {}
    for m in SD.MARKETS:
        body = {"filter": [{"left": "type", "operation": "in_range", "right": ["stock"]}, {"left": "typespecs", "operation": "has", "right": ["common"]},
                           {"left": "exchange", "operation": "in_range", "right": m["ex"]}, {"left": "country", "operation": "equal", "right": m["c"]},
                           {"left": "volume", "operation": "greater", "right": 0}],
                "markets": [m["m"]], "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"}, "range": [0, rank_to + 120], "columns": SD.COLS}
        j = L.retry(L.http_json, "https://scanner.tradingview.com/%s/scan" % m["m"], body)
        rows = []
        for x in j.get("data") or []:
            d = dict(zip(SD.COLS, x["d"]))
            d["sym"] = x["s"]
            if d.get("close") is None or d.get("market_cap_basic") is None:
                continue
            rows.append(d)
        best = {}
        for d in rows:
            k = SD.base_name(d["description"] or d["name"])
            if k not in best or (d.get("volume") or 0) > (best[k].get("volume") or 0):
                best[k] = d
        keep = sorted(best.values(), key=lambda d: -d["market_cap_basic"])
        sel = []
        for i, d in enumerate(keep):
            if rank_from <= i + 1 <= rank_to:
                d.update(rank=i + 1, market=m["k"], grp="added")
                sel.append(d)
        out[m["k"]] = sel
    return out


def holdings(skip):
    """Current holdings that are company shares in one of the seven markets and not in the study list (skip)."""
    P = json.load(open(PORT))
    syms = [p["sym"] for p in P["positions"] if p["sym"] not in skip]
    name = {p["sym"]: p["name"] for p in P["positions"]}
    tv = L.scan_symbols(syms) if syms else {}
    out, dropped = [], []
    for s in syms:
        t = tv.get(s)
        ex = s.split(":")[0]
        mk = HF.MKT_OF_EXCHANGE.get(ex)
        why = (None if t else "not found on TradingView")
        if t and t.get("type") not in ("stock", "dr"):
            why = "fund or ETF: the setups are measured on company shares"
        elif t and not mk:
            why = "listed on %s, a market the study does not cover" % ex
        if why:
            dropped.append(dict(sym=s, name=name.get(s, s), grp="holding", why=why))
            continue
        out.append(dict(sym=s, name=t.get("description") or name.get(s, s), description=t.get("description"), market=mk, rank=None, grp="holding",
                        close=t.get("close"), currency=t.get("currency"), country=t.get("country"), market_cap_basic=t.get("market_cap_basic")))
    return out, dropped


def fetch_one(d, years=6):
    """(bars, yt, tz) for one row: each plausible Yahoo ticker, the one whose last close agrees with the screener's (as SD.bars_adj)."""
    last = None
    for yt in L.yahoo_candidates(d["sym"], d.get("country")):
        try:
            B, cur, tz = L.retry(SD.fetch_adj, yt, years)
        except Exception as e:
            last = e
            continue
        if not B:
            last = Exception("no bars")
            continue
        if d.get("close"):
            ratio = B[-1][4] / d["close"]
            if not 0.9 < ratio < 1.1:
                last = Exception("%s close %.4g vs screener %.4g" % (yt, B[-1][4], d["close"]))
                continue
        return B, yt, tz
    raise last or Exception("no Yahoo ticker")


def build(study_syms, rank_to=RANK_TO, budget=FETCH_BUDGET, workers=6):
    t0 = time.time()
    R = ranked(RANK_FROM, rank_to)
    H, dropped = holdings(set(study_syms))
    hs = {h["sym"] for h in H}
    items = list(H)
    # ranks in order across the markets (71 of every market first), so a cut at the time budget drops the highest ranks
    allr = sorted([d for rows in R.values() for d in rows if d["sym"] not in hs and d["sym"] not in study_syms], key=lambda d: (d["rank"], d["market"]))
    items += allr
    fx = L.fx_to_usd()
    got, lock, cut = {}, threading.Lock(), {"on": False}

    def one(d):
        if d["grp"] == "added" and d["rank"] > RANK_SHORT and (cut["on"] or time.time() - t0 > budget):
            cut["on"] = True
            with lock:
                got[d["sym"]] = ("cut", None)
            return
        try:
            B, yt, tz = fetch_one(d)
            res = ("ok", (B, yt, tz))
        except Exception as e:
            res = ("err", str(e)[:140])
        with lock:
            got[d["sym"]] = res
        time.sleep(0.05)

    with concurrent.futures.ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, items))
    rows, bars = [], {}
    for d in items:
        st, v = got.get(d["sym"], ("err", "not fetched"))
        base = dict(sym=d["sym"], name=d.get("description") or d.get("name") or d["sym"], market=d["market"], rank=d.get("rank"), grp=d["grp"])
        if st == "cut":
            dropped.append(dict(base, why="left out to keep the monthly run within its time limit (ranks %d-%d only)" % (RANK_FROM, RANK_SHORT)))
            continue
        if st == "err":
            dropped.append(dict(base, why="no matching daily bars on Yahoo Finance (%s)" % v))
            continue
        B, yt, tz = v
        if len(B) < MIN_BARS:
            dropped.append(dict(base, why="fewer than 2 years of daily bars (%d)" % len(B), bars=len(B)))
            continue
        try:
            usd = L.usd_per(d.get("currency") or "USD", fx)
        except Exception:
            usd = None
        tv_ = [b[4] * b[5] for b in B[-252:]]
        med = float(np.median(tv_)) * usd if usd else None
        if med is None:
            dropped.append(dict(base, why="no exchange rate for %s" % d.get("currency")))
            continue
        if med < MIN_USD:
            dropped.append(dict(base, why="median daily traded value USD %.2f million (needs 1 million)" % (med / 1e6), med_usd=round(med)))
            continue
        rows.append(dict(base, bars=len(B), med_usd=round(med), currency=d.get("currency")))
        bars[d["sym"]] = dict(bars=B, yt=yt, tz=tz)
    rank_used = RANK_SHORT if cut["on"] else rank_to
    return dict(built=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"), list_date=datetime.date.today().isoformat(),
                rank_from=RANK_FROM, rank_to=rank_used, rank_asked=rank_to, min_bars=MIN_BARS, min_usd=MIN_USD, seconds=round(time.time() - t0),
                rows=rows, dropped=dropped, study_n=len(study_syms)), bars


def save(path, meta, bars):
    r = lambda x: float("%.5g" % x)
    D = dict(meta, bars={})
    for s, v in bars.items():
        B = v["bars"]
        D["bars"][s] = {"yt": v["yt"], "tz": v["tz"], "t": [b[0] // 86400 for b in B], "o": [r(b[1]) for b in B], "h": [r(b[2]) for b in B],
                        "l": [r(b[3]) for b in B], "c": [r(b[4]) for b in B], "v": [int(b[5]) for b in B]}
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", compresslevel=6) as f:
        json.dump(D, f, separators=(",", ":"))


def load(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def get(study_syms, path=CACHE, rank_to=RANK_TO, max_age=MAX_AGE):
    """The cached list when it is fresh (built within max_age days, for the same ranks), else a new fetch written to the cache.
    Returns the loaded dict (meta + bars as column arrays)."""
    if os.path.exists(path):
        try:
            D = load(path)
            age = (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(D["built"])).total_seconds() / 86400
            if age <= max_age and D.get("rank_asked") == rank_to:
                print("learning list: cached file of %s reused (%d stocks)" % (D["built"], len(D["rows"])))
                return D
        except Exception as e:
            print("learning list: cached file unreadable (%s), fetching again" % e)
    meta, bars = build(set(study_syms), rank_to=rank_to)
    save(path, meta, bars)
    print("learning list: fetched in %ds, %d kept, %d dropped (ranks %d-%d)" % (meta["seconds"], len(meta["rows"]), len(meta["dropped"]), meta["rank_from"], meta["rank_to"]))
    return load(path)


def summary(D):
    """Counts for the report and the study note: kept and dropped by group and reason."""
    from collections import Counter
    kept = Counter(r["grp"] for r in D["rows"])
    why = Counter()
    for x in D["dropped"]:
        w = x["why"]
        key = ("fewer than 2 years of daily bars" if w.startswith("fewer than 2 years") else "median daily traded value under USD 1 million" if w.startswith("median daily")
               else "no matching daily bars on Yahoo Finance" if w.startswith("no matching") else w)
        why[(x["grp"], key)] += 1
    return dict(kept=dict(kept), dropped=[dict(grp=g, why=w, n=n) for (g, w), n in sorted(why.items(), key=lambda t: -t[1])],
                rank_from=D["rank_from"], rank_to=D["rank_to"], rank_asked=D.get("rank_asked"), list_date=D["list_date"], built=D["built"],
                by_market={m: sum(1 for r in D["rows"] if r["market"] == m) for m in sorted({r["market"] for r in D["rows"]})})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=CACHE)
    ap.add_argument("--rank-to", type=int, default=RANK_TO)
    ap.add_argument("--study-dump", help="also write the study list's bars (setups_data dump) to this file, for offline tests")
    a = ap.parse_args()
    U = SD.universe()
    study_syms = {d["sym"] for rows in U.values() for d in rows}
    if a.study_dump:
        raw, err = SD.fetch_all(U)
        SD.dump(a.study_dump, U, raw, err)
        print("study dump: %d stocks, %d errors" % (len(raw), len(err)))
    meta, bars = build(study_syms, rank_to=a.rank_to)
    save(a.out, meta, bars)
    print(json.dumps(summary(dict(meta, bars=None)), indent=1))
