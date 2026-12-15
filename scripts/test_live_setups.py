#!/usr/bin/env python3
"""Parity test: the page's live setup matching (scripts/live_setups_engine.js) against the Python rules.

For many stocks and days t, the stored window is cut k = 0..3 sessions before t and the bars after it are appended in JavaScript, as the
page does with TradingView's bars. Every rise setup and fall rule (each condition, the count met and the result) must equal what
scripts/setups_lib.py and scripts/holdings_falls.py give on day t. Breadth (the share of a market's stocks above their 50-day average) is
checked separately, computed in JavaScript from the appended bars of every stock in the market.

usage: python3 scripts/test_live_setups.py path/to/study_data.json.gz [days]
"""
import gzip
import json
import os
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import setups_lib as SL           # noqa: E402
import holdings_falls as HF       # noqa: E402
import setups_live as LV          # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
KMAX = 3


def main():
    src = sys.argv[1]
    days = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    D = json.load(gzip.open(src))
    market_of = {r["sym"]: mk for mk, rows in D["universe"].items() for r in rows}
    sector_of = {r["sym"]: r.get("sector") for rows in D["universe"].values() for r in rows}
    bars = {s: b for s, b in D["bars"].items() if s in market_of and len(b["c"]) >= 300}
    F = {s: SL.features(s, b) for s, b in bars.items()}
    SL.add_washout(F, market_of, sector_of)
    for s in F:
        F[s] = HF.apply_fall_rules(SL.apply_rules(F[s]), HF.FALL_LIST)
    # the test days: the last `days` dates that most stocks share, per market
    cases, stocks = [], {}
    for s, df in F.items():
        n = len(df)
        st = {"mk": market_of[s], "sec": sector_of.get(s), "c": [LV.rp(x) for x in df.c.values], "h": [LV.rp(x) for x in df.h.values],
              "l": [LV.rp(x) for x in df.l.values], "v": [LV.r10(x) for x in df.v.astype(float).values],
              "date": [str(x)[:10] for x in df.date.values], "w": {}}
        for t in range(n - days, n):
            for k in range(KMAX + 1):
                i = t - k
                if str(i) not in st["w"]:
                    w = LV.window(df.iloc[:i + 1])
                    # the window's arrays must be the tail of the full arrays (checked here once per stock)
                    if t == n - 1 and k == 0:
                        assert w["c"] == st["c"][i + 1 - len(w["c"]):i + 1] and w["v"] == st["v"][i + 1 - len(w["v"]):i + 1]
                    st["w"][str(i)] = {"e": w["e"], "mh1": w["mh1"], "fb": w["fb"], "d": w["d"]}
                cases.append([s, t, k])
        stocks[s] = st
    # what Python says on each test day
    rise_keys, fall_keys = SL.LIST, HF.FALL_LIST      # the twelve setups, their variants, the fall rules and the fall variant
    nz = lambda x: None if x is None or (isinstance(x, float) and np.isnan(x)) else float(x)
    exp = {}
    for s, df in F.items():
        n = len(df)
        for t in range(n - days, n):
            r = df.iloc[t]
            e = {}
            for k in rise_keys:
                e[k] = [bool(r[k]), int(r[k + "_met"])] + [bool(r["%s_%s" % (k, ck)]) for ck, _, _ in SL.SETUPS[k]["conds"]]
            for k in fall_keys:
                e[k] = [bool(r[k]), int(r[k + "_met"])] + [bool(r["%s_%s" % (k, ck)]) for ck, _, _ in HF.FALL_RULES[k]["conds"]]
            exp["%s|%d" % (s, t)] = {"rules": e, "breadth": None if np.isnan(r.breadth) else float(r.breadth), "date": str(r.date)[:10],
                                     "ctx": {"br10": nz(r.breadth10), "mkt63": nz(r.mkt63), "med252": nz(r.med252), "sec63": nz(r.sec63)}}
    order = {"rise": {k: [ck for ck, _, _ in SL.SETUPS[k]["conds"]] for k in rise_keys},
             "fall": {k: [ck for ck, _, _ in HF.FALL_RULES[k]["conds"]] for k in fall_keys}}
    tmp = tempfile.mkdtemp()
    inp, out = os.path.join(tmp, "in.json"), os.path.join(tmp, "out.json")
    json.dump({"stocks": stocks, "cases": cases, "exp": exp, "order": order, "KMAX": KMAX}, open(inp, "w"))
    subprocess.run(["node", os.path.join(HERE, "test_live_setups_run.js"), inp, out], check=True)
    R = json.load(open(out))
    print(json.dumps(R["summary"], indent=1))
    for m in R["mismatches"][:25]:
        print(m)
    sys.exit(1 if R["summary"]["mismatched_cases"] or R["summary"]["breadth_mismatch"] or R["summary"].get("context_mismatch") else 0)


if __name__ == "__main__":
    main()
