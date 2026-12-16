#!/usr/bin/env python3
"""Offline test (16 Dec 2026): the setup statistics on a long history against the five-year study, for all five goals.

The same stocks and the same adjusted daily bars (a dump from scripts/setups_data.py fetched from Jan 2004), with setup days counted
  long: from 3 Jan 2005 (the first year of bars only warms up the averages), and
  five years: from 26 Nov 2021 (setups_lib.STUDY_FROM, as the monthly study),
and the study's own code for each: setups_study.study (success and reversal rates, same-volatility base rates, the Jul 2024 split),
setups_study.combos, setups_study.confirm (the variants) and setups_study.no_edge. Also the six fall rules and the fall variant (one case
per stock and rule every window, holdings_falls.outcomes), and every rule's results in 2008-2009, 2011, 2018 and 2020.

The switch test: a setup's five-year success rate (all markets) is "outside the long history's 95% range" when it lies outside
    p_long +/- 1.96 * sqrt(p_long * (1 - p_long) / n_five)
the range in which a five-year result with that many cases would fall 19 times in 20 if the long-history rate were the true rate.

  python3 scripts/test_long_history.py LONG_DUMP OUT.json [goals, e.g. m2,m1]
Changes nothing on the page. Result (16 Dec 2026): setups outside the range for every goal (Oversold reversal in all five), so the board
keeps the five-year history. Input: the probe-tests branch (probe/study_long.json.gz, from scripts/setups_data.py with bars from Jan 2004).
"""
import gc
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

LONG_FROM, FIVE_FROM = "2005-01-03", SL.STUDY_FROM
PERIODS = {"2008-2009": ("2008-01-01", "2009-12-31"), "2011": ("2011-01-01", "2011-12-31"), "2018": ("2018-01-01", "2018-12-31"),
           "2020": ("2020-01-01", "2020-12-31")}
SS.EX_PER = 0      # no Table B examples (they need every feature column)
FALL_COLS = ["sma50", "sma200", "macdh", "ll40", "hh40", "vr", "rsi", "slope50", "atr", "vs50", "breadth", "breadth10"]
KEEP = ["sym", "date", "c", "rv20"] + FALL_COLS
log = lambda *a: print(*a, flush=True)


def outcomes(df):
    """hit / rev of setups_lib.features for the goal in use (only these depend on the goal)."""
    ca = df.c.values.astype(float)
    n = len(ca)
    rev = pd.Series(ca[::-1])
    nxt = rev.shift(1).rolling(SL.HORIZON, min_periods=1).max().values[::-1]
    avail = np.minimum(np.arange(n)[::-1], SL.HORIZON)
    fmax = nxt / ca - 1
    done = avail >= SL.HORIZON
    hit = fmax >= SL.RISE
    h = np.where(done | hit, hit.astype(float), np.nan)
    nmin = rev.shift(1).rolling(SL.HORIZON, min_periods=1).min().values[::-1]
    r = np.where(done, ((nmin / ca - 1) <= -SL.REV).astype(float), np.nan)
    h[-1], r[-1] = np.nan, np.nan
    df["hit"], df["rev"] = h, r
    return df


def rates(Y, y="hit", r="rev", b="mbase"):
    R = Y[Y[r].notna()]
    return dict(n=int(len(Y)), hits=int(Y[y].sum()), rate=(float(Y[y].mean()) if len(Y) else None), n_rev=int(len(R)),
                rev=(float(R[r].mean()) if len(R) else None), base=(float(Y[b].mean()) if len(Y) and b in Y else None))


def fall_cases(A, frm):
    """{rule: declustered fall cases from frm} with fall / frev / b_fall (the same-volatility base rate of the fall goal)."""
    parts = []
    for _, g in A[["sym", "date", "c", "vb"] + FALL_COLS].groupby("sym", sort=False):
        g = HF.outcomes(HF.apply_fall_rules(g.copy(), HF.FALL_LIST))
        parts.append(g[["fall", "frev"] + HF.FALL_LIST])
    Fx = pd.concat(parts).reindex(A.index)
    B = A[["sym", "date", "vb", "market"]].join(Fx)
    P = B[B.date >= frm]
    bf = P[P.fall.notna()].groupby("vb").fall.mean()
    B["b_fall"] = B.vb.map(bf)
    P = B[B.date >= frm]
    out = {}
    for k in HF.FALL_LIST:
        sig = P[P[k].fillna(False).astype(bool)]
        keep = SL.decluster({s: list(g.index) for s, g in sig.groupby("sym", sort=False)}, gap=HF.FALL_GAP)
        X = B.loc[keep]
        out[k] = X[X.fall.notna()]
    return out, float(P.fall.mean())


def main():
    DUMP, OUT = sys.argv[1], sys.argv[2]
    GOALS = sys.argv[3].split(",") if len(sys.argv) > 3 else ["m2", "m1", "w2", "w1", "w1s"]
    t0 = time.time()
    D = SD.load(DUMP)
    U = D["universe"]
    market_of = {d["sym"]: d["market"] for rows in U.values() for d in rows}
    sector_of = {d["sym"]: d.get("sector") for rows in U.values() for d in rows}
    bars = {s: dict(t=v["t"], o=v["o"], h=v["h"], l=v["l"], c=v["c"], v=v["v"]) for s, v in D["bars"].items() if s in market_of}
    firsts = {s: int(b["t"][0]) for s, b in bars.items()}
    del D
    # frames once (only hit / rev depend on the goal), one market at a time to keep the memory down
    frames = {}
    for mk in sorted(set(market_of.values())):
        sub = {s: b for s, b in bars.items() if market_of[s] == mk}
        Fm = SS.build_frames(sub, market_of, sector_of)
        for s, df in Fm.items():
            cols = [c for c in KEEP + SL.LIST if c in df]
            x = df[cols].copy()
            for c in cols:
                if x[c].dtype == np.float64 and c not in ("c",):
                    x[c] = x[c].astype(np.float32)
            frames[s] = x
        del Fm
        gc.collect()
        log("frames %s: %d stocks (%.0f s)" % (mk, len(sub), time.time() - t0))
    cov = {}
    for y in (2005, 2008, 2011, 2018, 2020, 2021):
        d0 = (pd.Timestamp("%d-01-01" % y) - pd.Timestamp("1970-01-01")).days
        cov[y] = {mk: sum(1 for s in frames if market_of[s] == mk and firsts[s] <= d0) for mk in sorted(set(market_of.values()))}
    log("stocks with bars by 1 Jan:", cov)
    res = dict(built=time.strftime("%Y-%m-%d %H:%M"), long_from=LONG_FROM, five_from=FIVE_FROM, split=SL.SPLIT, stocks=len(frames), coverage=cov, goals={})
    for goal in GOALS:
        G.use(goal)
        for s in frames:
            outcomes(frames[s])
        R = dict(horizon=SL.HORIZON, rise=SL.RISE, rev=SL.REV)
        for label, frm in (("long", LONG_FROM), ("five", FIVE_FROM)):
            SL.STUDY_FROM = frm
            A = SL.run_study(frames)
            A["market"] = A.sym.map(market_of)
            stats, _, base, cases = SS.study(A, U, bars)
            cmb = SS.combos(A)
            chk = SS.confirm(stats)
            ne = SS.no_edge(stats, None)
            al = {x["setup"]: x for x in stats if x["market"] == "All"}
            per = {}
            if label == "long":
                for pk, (a_, b_) in PERIODS.items():
                    m = (A.date >= a_) & (A.date <= b_) & A.hit.notna()
                    per[pk] = dict(base=float(A[m].hit.mean()), setups={k: rates(cases[k][(cases[k].date >= a_) & (cases[k].date <= b_)]) for k in SL.LIST})
            fc, fbase = fall_cases(A, frm)
            cut = pd.Timestamp(SL.SPLIT)
            fall = {}
            for k, X in fc.items():
                e = dict(all=rates(X, "fall", "frev", "b_fall"), before=rates(X[X.date < cut], "fall", "frev", "b_fall"), since=rates(X[X.date >= cut], "fall", "frev", "b_fall"))
                if label == "long":
                    e["periods"] = {pk: rates(X[(X.date >= a_) & (X.date <= b_)], "fall", "frev", "b_fall") for pk, (a_, b_) in PERIODS.items()}
                fall[k] = e
            R[label] = dict(base=base, base_rev={mk: x for mk, x in [("All", float(A[(A.date >= frm) & A.rev.notna()].rev.mean()))]},
                            stats={k: {f: al[k].get(f) for f in ("n", "hits", "rate", "matched", "edge", "n_rev", "revs", "rev", "n_train", "hits_train", "n_test", "hits_test",
                                                                 "matched_train", "matched_test", "n_rev_train", "revs_train", "n_rev_test", "revs_test")} for k in SL.LIST},
                            confirm={k: dict(confirmed=v["confirmed"], why=v["why"], before=v.get("before"), since=v.get("since")) for k, v in chk.items()},
                            no_edge={k: dict(no_edge=v["no_edge"], why=v["why"], before=v["before"], since=v["since"]) for k, v in ne.items()},
                            combos=dict(rise=cmb["rise"], fall=cmb["fall"]), periods=per, fall=fall, fall_base=fbase,
                            stock_days=int(A[(A.date >= frm) & A.hit.notna()].shape[0]))
            del A, stats, cases, cmb
            gc.collect()
            log("%s %s done (%.0f s)" % (goal, label, time.time() - t0))
        # the switch test
        L5 = R["long"]["stats"], R["five"]["stats"]
        chk_ = {}
        for k in SL.LIST:
            lg, fv = L5[0][k], L5[1][k]
            if not lg["n"] or not fv["n"]:
                continue
            p, n5 = lg["hits"] / lg["n"], fv["n"]
            half = 1.96 * np.sqrt(p * (1 - p) / n5)
            r5 = fv["hits"] / fv["n"]
            pr = lg["revs"] / lg["n_rev"] if lg["n_rev"] else None
            r5r = fv["revs"] / fv["n_rev"] if fv["n_rev"] else None
            halfr = 1.96 * np.sqrt(pr * (1 - pr) / fv["n_rev"]) if pr is not None and fv["n_rev"] else None
            chk_[k] = dict(long=p, five=r5, n_long=lg["n"], n_five=n5, lo=p - half, hi=p + half, outside=bool(r5 < p - half or r5 > p + half),
                           rev_long=pr, rev_five=r5r, rev_lo=(pr - halfr if halfr is not None else None), rev_hi=(pr + halfr if halfr is not None else None),
                           rev_outside=(bool(r5r < pr - halfr or r5r > pr + halfr) if halfr is not None else None))
        R["range"] = chk_
        R["switch"] = not any(v["outside"] for v in chk_.values())
        res["goals"][goal] = R
        log("%s: outside the 95%% range: %s" % (goal, [k for k, v in chk_.items() if v["outside"]] or "none"))
        json.dump(res, open(OUT, "w"), default=float)     # after every goal, so a stopped run keeps the finished goals
    SL.STUDY_FROM = FIVE_FROM
    json.dump(res, open(OUT, "w"), default=float)
    log("written", OUT, "%.0f s" % (time.time() - t0))


if __name__ == "__main__":
    main()
