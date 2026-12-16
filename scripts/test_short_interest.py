#!/usr/bin/env python3
"""Offline test (16 Dec 2026): does short interest improve the fall rules? For the six fall rules and the fall variant, all five goals, the
fall study's cases (one per stock and rule every window, setup days from 26 Nov 2021, resolved outcomes) of the US and Swedish study
stocks, with and without two conditions, counting only short data published on or before the setup day:
  short interest above 2% of the shares;  short interest higher than 30 calendar days earlier.
US: FINRA's consolidated short interest (twice a month), taken as published 8 business days after its settlement date, divided by the
    shares outstanding (the screener's market value / price; today's share count).
Sweden: Finansinspektionen's register of net short positions; only positions of 0.5% or more are public, so the total is the sum of
    each holder's latest public position (a position date counts from the next business day, when it is published).
A condition passes for a rule when, both before and from Jul 2024, its fall rate is higher and its reversal rate (a close FREV above the
setup-day close within the window) lower than all of the rule's covered cases, with at least 30 cases from Jul 2024 (US, Sweden and both
together). Second count: the rule plus the condition as a variant of its own (one case per stock every window from the days that meet both)
against the original on the same stocks, as holdings_study.fall_variants confirms a variant every month. Changes nothing on the page.
Result (16 Dec 2026): "rising" passed for two goals or more for the downtrend rule in the US (not as a variant: never confirmed), for the
downtrend and "weak and slipping" rules in Sweden (FI's files cannot be read from GitHub's servers) and for the stretched-stock variant with
both markets pooled (the US part alone fails), so nothing was added. Inputs: the probe-tests branch (probe/finra_si.json.gz, probe/fi_series.txt).

  python3 scripts/test_short_interest.py STUDY_DUMP FINRA.json.gz FI_SERIES.txt OUT.json
"""
import gc
import gzip
import json
import os
import sys
import time

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import goals as G
import holdings_falls as HF
import setups_data as SD
import setups_lib as SL
import setups_study as SS
from test_long_history import FALL_COLS, KEEP, outcomes, rates

DUMP, FINRA, FIS, OUT = sys.argv[1:5]
GOALS = ["m2", "m1", "w2", "w1", "w1s"]
MARKETS = ("USA", "Sweden")
PUB_LAG_US = 8          # business days from FINRA's settlement date to publication (FINRA publishes on about the 7th)
SI_MIN = 0.02
LOOKBACK = 30           # calendar days
CN = ["short interest above 2%", "short interest rising (30 days)"]
log = lambda *a: print(*a, flush=True)


def short_tables(U):
    """{sym: (pub_days sorted array, si fraction array)} for the US (FINRA) and Sweden (FI), days since 1970."""
    ep = np.datetime64("1970-01-01")
    T = {}
    shares = {d["sym"]: (d["market_cap_basic"] / d["close"]) for d in U["USA"] if d.get("market_cap_basic") and d.get("close")}
    F = json.load(gzip.open(FINRA, "rt"))
    for d in U["USA"]:
        t = d["sym"].split(":")[1]
        recs = F.get(t)
        if not recs or d["sym"] not in shares:
            continue
        recs = sorted(recs, key=lambda r: r["settlementDate"])
        sd = np.array([np.datetime64(r["settlementDate"]) for r in recs])
        pub = np.busday_offset(sd, PUB_LAG_US, roll="forward")
        T[d["sym"]] = ((pub - ep).astype(int), np.array([float(r["currentShortPositionQuantity"] or 0) for r in recs]) / shares[d["sym"]], "USA")
    d0 = np.datetime64("2021-10-01")
    for line in open(FIS):
        if not line.strip():
            continue
        sym, init, pts, _ = line.strip().split("|")
        days = [d0 - np.timedelta64(1, "D")] + [d0 + np.timedelta64(int(p.split(":")[0]), "D") for p in (pts.split(",") if pts else [])]
        vals = [int(init)] + [int(p.split(":")[1]) for p in (pts.split(",") if pts else [])]
        pub = np.busday_offset(np.array(days, dtype="datetime64[D]"), 1, roll="forward")     # published the next business day
        T["OMXSTO:" + sym] = ((pub - ep).astype(int), np.array(vals, dtype=float) / 10000.0, "Sweden")
    return T


def value_at(tab, day):
    pub, v, _ = tab
    i = np.searchsorted(pub, day, side="right") - 1
    return v[i] if i >= 0 else np.nan


def main():
    t0 = time.time()
    D = SD.load(DUMP)
    U = D["universe"]
    market_of = {d["sym"]: d["market"] for rows in U.values() for d in rows}
    sector_of = {d["sym"]: d.get("sector") for rows in U.values() for d in rows}
    bars = {s: dict(t=v["t"], o=v["o"], h=v["h"], l=v["l"], c=v["c"], v=v["v"]) for s, v in D["bars"].items() if market_of.get(s) in MARKETS}
    del D
    T = short_tables(U)
    log("short data: %d stocks (%s)" % (len(T), {m: sum(1 for x in T.values() if x[2] == m) for m in MARKETS}))
    frames = {}
    for mk in MARKETS:
        sub = {s: b for s, b in bars.items() if market_of[s] == mk}
        for s, df in SS.build_frames(sub, market_of, sector_of).items():
            frames[s] = df[[c for c in KEEP + SL.LIST if c in df]].copy()
        gc.collect()
    log("frames: %d stocks (%.0f s)" % (len(frames), time.time() - t0))
    cut = pd.Timestamp(SL.SPLIT)
    ep = pd.Timestamp("1970-01-01")
    res = dict(built=time.strftime("%Y-%m-%d %H:%M"), conditions=CN, si_min=SI_MIN, lookback=LOOKBACK, pub_lag_us=PUB_LAG_US, coverage={}, goals={})
    for goal in GOALS:
        G.use(goal)
        for s in frames:
            outcomes(frames[s])
        SL.STUDY_FROM = "2021-11-26"
        A = SL.run_study(frames)
        A["market"] = A.sym.map(market_of)
        parts = []
        for _, g in A[["sym", "date", "c"] + FALL_COLS].groupby("sym", sort=False):
            g = HF.outcomes(HF.apply_fall_rules(g.copy(), HF.FALL_LIST))
            parts.append(g[["fall", "frev"] + HF.FALL_LIST])
        Fx = pd.concat(parts).reindex(A.index)
        B = A[["sym", "date", "market"]].join(Fx)
        # every row's short data (for the second count: the condition as a variant of its own, as the monthly study counts variants)
        B["si"], B["si30"] = np.nan, np.nan
        for s_, idx in B.groupby("sym", sort=False).groups.items():
            if s_ in T:
                dd = ((B.loc[idx, "date"] - ep).dt.days).values
                pub, v, _ = T[s_]
                i_ = np.searchsorted(pub, dd, side="right") - 1
                j_ = np.searchsorted(pub, dd - LOOKBACK, side="right") - 1
                B.loc[idx, "si"] = np.where(i_ >= 0, v[np.clip(i_, 0, None)], np.nan)
                B.loc[idx, "si30"] = np.where(j_ >= 0, v[np.clip(j_, 0, None)], np.nan)
        B["known"] = np.isfinite(B.si) & np.isfinite(B.si30)
        B["k0"] = B.known & (B.si > SI_MIN)
        B["k1"] = B.known & (B.si > B.si30)
        P = B[B.date >= SL.STUDY_FROM]
        rows = []
        for k in HF.FALL_LIST:
            sig = P[P[k].fillna(False).astype(bool)]
            keep = SL.decluster({s: list(g.index) for s, g in sig.groupby("sym", sort=False)}, gap=HF.FALL_GAP)
            X = B.loc[keep]
            X = X[X.fall.notna() & X.sym.isin(list(T))].copy()
            day = ((X.date - ep).dt.days).values
            now = np.array([value_at(T[s], d) for s, d in zip(X.sym, day)])
            then = np.array([value_at(T[s], d - LOOKBACK) for s, d in zip(X.sym, day)])
            X["si"], X["si30"] = now, then
            X = X[np.isfinite(now) & np.isfinite(then)]
            X["c0"] = X.si > SI_MIN
            X["c1"] = X.si > X.si30
            for scope in ("USA", "Sweden", "Both"):
                Y = X if scope == "Both" else X[X.market == scope]
                base = {p: rates(Z, "fall", "frev", "none") for p, Z in (("before", Y[Y.date < cut]), ("since", Y[Y.date >= cut]))}
                row = dict(goal=goal, rule=k, scope=scope, base=base, conds={}, si_median=(float(Y.si.median()) if len(Y) else None))
                for i, cn in enumerate(CN):
                    q = {p: rates(Z[Z["c%d" % i]], "fall", "frev", "none") for p, Z in (("before", Y[Y.date < cut]), ("since", Y[Y.date >= cut]))}
                    for p in q:
                        q[p]["share"] = (q[p]["n"] / base[p]["n"]) if base[p]["n"] else None
                    ok = all(q[p]["rate"] is not None and base[p]["rate"] is not None and q[p]["rate"] > base[p]["rate"] and
                             q[p]["rev"] is not None and base[p]["rev"] is not None and q[p]["rev"] < base[p]["rev"] for p in q)
                    q["pass"] = bool(ok and q["since"]["n"] >= SL.MIN_CASES)
                    row["conds"][cn] = q
                # second count: the rule plus the condition as a variant of its own (one case per stock every window from the days that meet
                # both), against the original's cases on the rows with short data, as holdings_study.fall_variants confirms a variant
                PK = P[P.known & (P.market.isin(MARKETS) if scope == "Both" else (P.market == scope))]
                dec = lambda M: B.loc[SL.decluster({s_: list(g.index) for s_, g in M.groupby("sym", sort=False)}, gap=HF.FALL_GAP)]
                Xo = dec(PK[PK[k].fillna(False).astype(bool)])
                Xo = Xo[Xo.fall.notna()]
                ob = {p: rates(Z, "fall", "frev", "none") for p, Z in (("before", Xo[Xo.date < cut]), ("since", Xo[Xo.date >= cut]))}
                row["own_base"] = ob
                row["own"] = {}
                for i, cn in enumerate(CN):
                    Xv = dec(PK[PK[k].fillna(False).astype(bool) & PK["k%d" % i]])
                    Xv = Xv[Xv.fall.notna()]
                    q = {p: rates(Z, "fall", "frev", "none") for p, Z in (("before", Xv[Xv.date < cut]), ("since", Xv[Xv.date >= cut]))}
                    ok = all(q[p]["rate"] is not None and ob[p]["rate"] is not None and q[p]["rate"] > ob[p]["rate"] and
                             q[p]["rev"] is not None and ob[p]["rev"] is not None and q[p]["rev"] < ob[p]["rev"] for p in q)
                    q["pass"] = bool(ok and q["since"]["n"] >= SL.MIN_CASES)
                    row["own"][cn] = q
                rows.append(row)
        res["goals"][goal] = rows
        if goal == "m2":
            res["coverage"] = {mk: dict(stocks=int(X[X.market == mk].sym.nunique())) for mk in MARKETS}
        del A, B, P, Fx
        gc.collect()
        log("%s done (%.0f s): passes %s; as own variants %s" % (goal, time.time() - t0, [(r["rule"], r["scope"], cn) for r in rows for cn, q in r["conds"].items() if q["pass"]],
                                                                [(r["rule"], r["scope"], cn) for r in rows for cn, q in r["own"].items() if q["pass"]]))
    # a condition is added only if it passes for the same rule (all US and Swedish cases together) for at least two goals
    tally, own = {}, {}
    for g, rows in res["goals"].items():
        for r in rows:
            for cn, q in r["conds"].items():
                if q["pass"]:
                    tally.setdefault((r["rule"], r["scope"], cn), []).append(g)
            for cn, q in r["own"].items():
                if q["pass"]:
                    own.setdefault((r["rule"], r["scope"], cn), []).append(g)
    res["passes"] = [dict(rule=k, scope=sc, cond=c, goals=v, own_goals=own.get((k, sc, c), [])) for (k, sc, c), v in tally.items()]
    res["own_passes"] = [dict(rule=k, scope=sc, cond=c, goals=v) for (k, sc, c), v in own.items()]
    res["two_goals"] = [x for x in res["passes"] if len(x["goals"]) >= 2]
    json.dump(res, open(OUT, "w"), default=float)
    log("passing for two goals or more:", res["two_goals"] or "none", "| as own variants:", res["own_passes"] or "none", "| written", OUT, "%.0f s" % (time.time() - t0))


if __name__ == "__main__":
    main()
