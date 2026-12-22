#!/usr/bin/env python3
"""Monthly study behind the two holdings tables on the My holdings tab -> data/holdings_study.json (a NEW file).

  1. The next six months, month by month, after past cases of each of the twelve setups of "Setups before 20% rises"
     (same stock list, same bars, same rules and the same declustering as that study, which is only read, never changed).
  2. The fall study: six fixed rules written down before testing (scripts/holdings_falls.py), tested on every stock and day,
     build years before SPLIT and check years from it, against the base rate at the same volatility. A rule is kept only if it
     beats that base rate by 5 points for a fall of 20% within two months in BOTH periods, with 30+ cases in each, and no single market,
     year or calendar month holds more than half of its cases.
  3. Estimated rates for a fall (logistic regression fitted on the build years only, kept only if it beats the plain rule rate on the check years).

  python3 scripts/holdings_study.py [--dump FILE] [--out data/holdings_study.json]
  python3 scripts/holdings_study.py --goal w2 --careful-only   # only add the Careful picks check and the holding rates (scripts/careful.py) to
                                                # the existing study file: no refit, the models and the edge model file are left as they are
  python3 scripts/holdings_study.py --goal m1   # the one-month tables: the same rules judged on 10% within 21 trading days
                                                # -> data/holdings_study_m1.json and data/edge_model_m1.json (the forecast model is the
                                                # original goal's, it does not depend on the goal, so it is not refitted here)
"""
import argparse
import datetime
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import goals as G
import holdings_falls as HF
import holdings_forecast as FC
import careful as CP
import edge_model as EM
import learn_list as LL
import setups_data as SD
import setups_lib as SL
import setups_model as SM
import setups_study as SS

OUT = "data/holdings_study.json"
MARKETS = [m["k"] for m in SD.MARKETS]
KEEP = ["sym", "date", "c", "rv20", "atr", "from52h", "rsi", "vr", "breadth", "hit", "fall", "dfall"] + ["m%d" % m for m in range(1, 7)]


def rnd(x, d=4):
    if isinstance(x, float):
        return None if np.isnan(x) else round(x, d)
    if isinstance(x, dict):
        return {k: rnd(v, d) for k, v in x.items()}
    if isinstance(x, list):
        return [rnd(v, d) for v in x]
    return x


def tv_agreement(tv_last):
    """How close the recomputed ratings come to TradingView's own (Recommend.MA / .Other / .All) on the latest bar; only stocks whose
    TradingView close matches the latest bar's close within 0.5% (the same day's candle) are compared."""
    try:
        import board_lib as L
        syms = sorted(tv_last)
        live = {}
        for i in range(0, len(syms), 300):
            j = L.retry(L.scan, {"symbols": {"tickers": syms[i:i + 300]}, "columns": ["close", "Recommend.All", "Recommend.MA", "Recommend.Other"]})
            for row in j.get("data", []):
                live[row["s"]] = row["d"]
        pairs = []
        for s, (c, ma, osc) in tv_last.items():
            d = live.get(s)
            if not d or d[0] is None or not c or abs(d[0] / c - 1) > 0.005 or None in d[1:]:
                continue
            pairs.append(((ma + osc) / 2, d[1], ma, d[2], osc, d[3]))
        import tv_rating as TR
        out = TR.agreement(pairs)
        print("TradingView rating agreement:", out)
        return out
    except Exception as e:
        print("TradingView rating agreement failed:", e)
        return None


def paths_block(X, cut):
    out = {"All": dict(all=HF.month_stats(X), build=HF.month_stats(X[X.date < cut]), check=HF.month_stats(X[X.date >= cut]), n=int(len(X)))}
    for mk in MARKETS:
        Y = X[X.market == mk]
        out[mk] = dict(all=HF.month_stats(Y), build=HF.month_stats(Y[Y.date < cut]), check=HF.month_stats(Y[Y.date >= cut]), n=int(len(Y)))
    return out


def rate_part(X, col, bcol):
    R = X[X[col].notna()]
    n = len(R)
    return dict(n=int(n), hits=int(R[col].sum()) if n else 0, rate=(float(R[col].mean()) if n else None),
                matched=(float(R[bcol].mean()) if n else None), edge=(float(R[col].mean() - R[bcol].mean()) if n else None))


UNCONF = " (not confirmed this month)"   # added to the name of a fall variant that failed this month's check (as setups_study.UNCONF)


def fall_variants(A, cut, rules):
    """Each fall variant (holdings_falls.FALL_VARIANTS) against its original rule, counted as the fall study counts: one case per stock and rule
    every FALL_GAP trading days, all markets, with the same-volatility base rate. "Confirmed" only while, both before and from Jul 2024 (SPLIT),
    it has a higher fall rate and a lower reversal rate (a close at least FREV above the setup-day close within the window, cases whose window
    has passed) than its original, with at least MIN_CASES cases from Jul 2024. Returns {variant: entry for fall.rules}; the six rules' own
    entries, the pass test and the models are not touched."""
    P = A[A.date >= SL.STUDY_FROM]
    out = {}
    for k in HF.FALL_VARIANTS:
        of = HF.FALL_RULES[k]["of"]
        blk, Xk = {}, None
        for kk in (k, of):
            sig = P[P[kk].fillna(False).astype(bool)]
            keep = SL.decluster({s_: list(g.index) for s_, g in sig.groupby("sym", sort=False)}, gap=HF.FALL_GAP)
            X = A.loc[keep]
            if kk == k:
                Xk = X
            res = {}
            for per, Y in (("all", X), ("build", X[X.date < cut]), ("check", X[X.date >= cut])):
                r = rate_part(Y, "fall", "b_fall")
                R = Y[Y.frev.notna()]
                r.update(n_rev=int(len(R)), revs=int(R.frev.sum()) if len(R) else 0, rev=(float(R.frev.mean()) if len(R) else None))
                res[per] = r
            blk[kk] = res
        v, o = blk[k], blk[of]
        why = []
        for per, txt in (("build", "before Jul 2024"), ("check", "from Jul 2024")):
            a_, b_ = v[per], o[per]
            if a_["rate"] is None or b_["rate"] is None or not a_["rate"] > b_["rate"]:
                why.append("fall rate %s not higher" % txt)
            if a_["rev"] is None or b_["rev"] is None or not a_["rev"] < b_["rev"]:
                why.append("reversal rate %s not lower" % txt)
        if v["check"]["n"] < SL.MIN_CASES:
            why.append("fewer than %d cases from Jul 2024 (%d)" % (SL.MIN_CASES, v["check"]["n"]))
        dv = Xk.loc[Xk.fall == 1, "dfall"].dropna().values
        po = (rules.get(of) or {})
        name = HF.FALL_RULES[k]["name"]
        out[k] = dict(name=name + ("" if not why else UNCONF), name_plain=name, short=HF.FALL_RULES[k]["short"],
                      conditions=[t for _, t, _ in HF.FALL_RULES[k]["conds"]], of=of, group="variant", added=HF.FALL_RULES[k].get("added"),
                      results={per: dict(fall=v[per]) for per in v}, original={per: o[per] for per in o}, rev=HF.FREV,
                      confirmed=not why, why=why, pending=int(Xk.fall.isna().sum()),
                      # the pass test is the six rules': the variant is used where its original is
                      passed=bool(po.get("passed")), why_not=(["as its original rule (%s): %s" % (po.get("name") or of, "; ".join(po.get("why_not") or []))] if po and not po.get("passed") else []),
                      days_q=([float(np.percentile(dv, q)) for q in (25, 50, 75)] if len(dv) >= SL.MIN_CASES else None))
        print("fall variant %-12s %s  before %s/%s vs %s/%s  since %s/%s vs %s/%s (n %d)%s" % (k, "CONFIRMED" if not why else "not confirmed",
              *[("%.1f%%" % (x * 100) if x is not None else "-") for x in (v["build"]["rate"], v["build"]["rev"], o["build"]["rate"], o["build"]["rev"],
                                                                          v["check"]["rate"], v["check"]["rev"], o["check"]["rate"], o["check"]["rev"])],
              v["check"]["n"], "" if not why else ": " + "; ".join(why)))
    return out


def fall_no_edge(A, cut, prev=None):
    """"No edge" for the six fall rules and the fall variant (the rise setups' rule of setups_study.no_edge, for the fall goal): a rule whose
    share of cases reaching the fall goal is below the same-volatility base rate both before and from Jul 2024 (SPLIT) is marked; a marked
    rule keeps the mark until it beats that base rate in both periods (periods that disagree keep last month's mark; none before the first
    check). Cases as the fall study counts them (one per stock and rule every FALL_GAP trading days, all markets, resolved outcomes). The base
    rate of a period: the fall rate of every stock-day of that period in the same volatility bucket (vb), averaged over the rule's cases of
    the period. prev: {rule: last month's mark}. Changes nothing else (the pass test, the models)."""
    P = A[A.date >= SL.STUDY_FROM]
    R = P[P.fall.notna()]
    bb = {"before": R[R.date < cut].groupby("vb").fall.mean(), "since": R[R.date >= cut].groupby("vb").fall.mean()}
    out = {}
    for k in HF.FALL_LIST:
        if k not in A:
            continue
        sig = P[P[k].fillna(False).astype(bool)]
        keep = SL.decluster({s_: list(g.index) for s_, g in sig.groupby("sym", sort=False)}, gap=HF.FALL_GAP)
        X = A.loc[keep]
        X = X[X.fall.notna()]
        e = {}
        for per, Y in (("before", X[X.date < cut]), ("since", X[X.date >= cut])):
            base = Y.vb.map(bb[per]).dropna()
            e[per] = dict(rate=(float(Y.fall.mean()) if len(Y) else None), base=(float(base.mean()) if len(base) else None), n=int(len(Y)), hits=int(Y.fall.sum()))
        ok = all(e[p]["rate"] is not None and e[p]["base"] is not None for p in e)
        below = ok and all(e[p]["rate"] < e[p]["base"] for p in e)
        above = ok and all(e[p]["rate"] > e[p]["base"] for p in e)
        was = bool((prev or {}).get(k))
        mark = True if below else False if above else was
        out[k] = dict(e, no_edge=mark, was=was, state=("below" if below else "above" if above else "mixed" if ok else "few"),
                      why=("below its same-volatility base rate before and from Jul 2024" if below else "above its same-volatility base rate before and from Jul 2024" if above
                           else ("below in one period only: kept from last month" if was else "below in one period only") if ok else "too few cases"))
        print("fall no edge %-12s %-5s before %.1f%% vs %.1f%% (n %d)  since %.1f%% vs %.1f%% (n %d)  %s" % (k, mark, *(x * 100 for x in (e["before"]["rate"] or 0, e["before"]["base"] or 0)), e["before"]["n"],
              *(x * 100 for x in (e["since"]["rate"] or 0, e["since"]["base"] or 0)), e["since"]["n"], out[k]["why"]))
    return out


def apply_no_edge(fall, ne):
    for k, v in ne.items():
        if k in fall["rules"]:
            fall["rules"][k].update(no_edge=v["no_edge"], edge_check={x: v[x] for x in ("before", "since", "state", "why", "was")})
    fall["no_edge"] = [k for k in HF.FALL_LIST if (ne.get(k) or {}).get("no_edge")]


def variants_only(a, bars, market_of):
    """--variants-only: add this month's fall-variant check and the fall rules' "no edge" marks to the existing study file
    (holdings_study.json / _m1) without rerunning the study: the six rules' results, the pass test, the models and the forecast stay as the last
    monthly study left them."""
    out = json.load(open(a.out))
    F = SS.build_frames(bars, market_of)
    for s_ in list(F):
        df = HF.outcomes(HF.apply_fall_rules(F[s_], HF.FALL_LIST))
        F[s_] = df[KEEP + ["frev"] + SL.ORDER + HF.FALL_LIST].copy()
    A = SL.run_study(F)
    A["market"] = A.sym.map(market_of)
    P = A[A.date >= SL.STUDY_FROM]
    b = P[P.fall.notna()].groupby("vb").fall.mean()
    A["b_fall"] = A.vb.map(b)
    fv = fall_variants(A, pd.Timestamp(SL.SPLIT), out["fall"]["rules"])
    out["fall"]["rules"].update(fv)
    apply_no_edge(out["fall"], fall_no_edge(A, pd.Timestamp(SL.SPLIT), {k: v.get("no_edge") for k, v in out["fall"]["rules"].items()}))
    out["fall"].update(list=HF.FALL_LIST, variants=HF.FALL_VARIANTS, variants_built=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"),
                       variants_data_to=str(A.date.max().date()))
    json.dump(rnd(out), open(a.out, "w"), separators=(",", ":"))
    print("fall variants and no-edge marks written to", a.out)


def careful_blocks(SALL, paths):
    """The Careful picks check (the list's rules on the walk-forward check) and the holding rates of the status column (scripts/careful.py),
    from the champion's walk-forward chances of study_setups (the same check as the tags). Never stops the study."""
    try:
        f = G.path("data/setups_study.json")
        SU = json.load(open(f)) if os.path.exists(f) else {}
        ne = {k: bool(v.get("no_edge")) for k, v in (SU.get("setups") or {}).items()}
        OA = EM.LAST_OA_ALL.get("rise")
        if OA is None:
            return {}
        return CP.study_blocks(OA, SALL, paths, ne, SL.SPLIT, SL.HORIZON, SL.RISE, HF.FALL, SL.REV, HF.FREV, no_edge_built=SU.get("built"))
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("careful picks check failed: %s" % e)
        return {}


def setup_frame(F, market_of):
    """Every setup day of the study stocks with the model inputs and the run starts (as main() builds SALL for group a), and the daily closes."""
    e_cs, e_setup, paths = [], [], {}
    ECOLS = list(dict.fromkeys(["sym", "date", "market", "rv20", "atr", "y_rise", "y_fall"] + [c for c in EM.EF.FEATURES if c not in ("mkt_r21", "mkt_r63", "rs63")] + SL.ORDER + HF.FALL_ORDER
                               + [k for k in SL.LIST if k not in SL.ORDER]))
    for s in list(F):
        df = HF.apply_fall_rules(F[s])
        df = HF.outcomes(df)
        df = FC.add_inputs(df)
        paths[s] = (df.date.values.astype("datetime64[ns]"), df.c.values.astype(float))
        de, cs = EM.prepare(df, market_of[s])
        e_cs.append(cs)
        ks_ = [k for k in SL.ORDER + HF.FALL_ORDER if k in de]
        anyset = de[ks_].fillna(False).any(axis=1)
        stc = {k + "_st": (de[k].fillna(False).astype(bool) & ~de[k].fillna(False).astype(bool).shift(1, fill_value=False)) for k in ks_}
        de2 = de[[c for c in ECOLS if c in de]].assign(**stc, grp="a")
        e_setup.append(de2[(de.date >= SL.STUDY_FROM).values & anyset.values].copy())
        F[s] = None
    M = pd.concat(e_cs, ignore_index=True).groupby(["market", "date"])[["r21", "r63"]].median()
    return EM.add_market(pd.concat(e_setup, ignore_index=True), M), paths


def careful_only(a, bars, market_of):
    """--careful-only: add the Careful picks check and the holding rates to the existing study file without rerunning the study: the
    walk-forward check is recomputed (each quarter's model fitted only on data known before it, as the monthly study does), its chances
    are used only for these two blocks, and nothing else in the study file or the edge model file changes."""
    out = json.load(open(a.out))
    F = SS.build_frames(bars, market_of)
    SALL, paths = setup_frame(F, market_of)
    del F
    EM.study_setups(SALL, SL.SPLIT, {}, paths=None)        # fills EM.LAST_OA_ALL; its models are not kept
    CB = careful_blocks(SALL, paths)
    if not CB:
        raise SystemExit("careful picks check failed; the study file is left as it is")
    out.update(CB, careful_built=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"))
    json.dump(rnd(out), open(a.out, "w"), separators=(",", ":"))
    print("careful picks check and holding rates written to", a.out)


def fifths_actual(score, y, seed=0):
    """Actual rate of the bottom and the top fifth by score (ties broken at random with a fixed seed, so rule averages split fairly)."""
    sc = np.asarray(score, float) + np.random.default_rng(seed).uniform(0, 1e-9, len(score))
    g = pd.qcut(pd.Series(sc).rank(method="first"), 5, labels=False).values
    y = np.asarray(y, float)
    return float(y[g == 0].mean()), float(y[g == 4].mean())


def old_raw(model, R, size_of, side):
    """The earlier estimate's chance before its cap and rounding: its logistic model, or the highest build-year rate of the setups (rules)
    matched that day when it fell back to the plain rate."""
    order = SL.ORDER if side == "rise" else HF.FALL_ORDER
    flags = R[order].fillna(False).astype(int).values
    if model["kind"] == "model":
        large = (R.sym.map(size_of) == "Large").astype(int).values
        X, _, _ = (SM.design if side == "rise" else HF.design)(flags, SM.numeric(R), list(R.market.values), large, np.array(model["mean"]), np.array(model["std"]))
        return SM.predict(X, np.array(model["coef"]))
    rt = np.array([(model.get("build_rates") or {}).get(k) or 0.0 for k in order])
    return np.max(np.where(flags == 1, rt[None, :], 0.0), axis=1)


def compare_estimates(E, O, SALL, side, old_model, size_of):
    """New (calibrated chance, capped at the best tenth) against the earlier estimate (capped and rounded as the column showed it) on the
    walk-forward check's setup days. Beats = lower Brier score on the values shown AND a top fifth that reached the goal at least as often
    AND a bottom fifth that reached it no more often (fifths by the chance before capping and rounding). Sets E["use"] and E["compare"]."""
    y = O.y.values.astype(float)
    new_raw = O.pc.values
    new_shown = EM.shown(new_raw, E["ceiling"], E["round_to"])
    b_n, t_n = fifths_actual(new_raw, y)
    new = dict(brier=SM.brier(new_shown, y), brier_raw=SM.brier(new_raw, y), top5=t_n, bottom5=b_n, mean_shown=float(new_shown.mean()), max_shown=float(new_shown.max()))
    if not old_model:
        E.update(use=True, compare=dict(n=int(len(y)), new=new, old=None, beats=True, why="no earlier estimate for this goal and side"))
        return E["compare"]
    R = SALL.loc[O.row.values]
    o_raw = old_raw(old_model, R, size_of, side)
    o_shown = EM.shown(o_raw, old_model["cap"], old_model["round_to"], floor_cap=True)
    b_o, t_o = fifths_actual(o_raw, y)
    old = dict(kind=old_model["kind"], brier=SM.brier(o_shown, y), brier_raw=SM.brier(o_raw, y), top5=t_o, bottom5=b_o, mean_shown=float(o_shown.mean()),
               max_shown=float(o_shown.max()), cap=float(old_model["cap"]))
    beats = bool(new["brier"] < old["brier"] and t_n >= t_o and b_n <= b_o)
    E.update(use=beats, compare=dict(n=int(len(y)), base=float(y.mean()), new=new, old=old, beats=beats,
                                    rule="lower Brier score on the values shown, top fifth at least as high and bottom fifth at most as high"))
    print("estimate %s: ceiling %.3f (%s), gap %.3f; new Brier %.4f (raw %.4f) top5 %.3f bottom5 %.3f | old %s Brier %.4f (raw %.4f) top5 %.3f bottom5 %.3f -> %s" % (
        side, E["ceiling"], E["ceiling_from"], E["gap"], new["brier"], new["brier_raw"], t_n, b_n, old["kind"], old["brier"], old["brier_raw"], t_o, b_o,
        "new" if beats else "earlier kept"))
    print("  tenths %s: %s" % (side, ", ".join("%.3f/%.3f (%d)" % (g["est"], g["actual"], g["n"]) for g in E["tenths"])))
    return E["compare"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump")
    ap.add_argument("--out")
    ap.add_argument("--edge")
    ap.add_argument("--goal", default="m2", help="m2: 20%% within 42 trading days; m1: 10%% within 21; w2: 10%% within 10; w1: 10%% within 5; w1s: 5%% within 5")
    ap.add_argument("--learn-cache", default=LL.CACHE, help="cached bars of the wider learning list (fetched when missing or older than 3 days)")
    ap.add_argument("--learn-dump", help="offline: use this wider learning list file as it is")
    ap.add_argument("--rank-to", type=int, default=LL.RANK_TO, help="the wider learning list's last rank per market (71-200)")
    ap.add_argument("--no-learn", action="store_true", help="the champion only (no wider learning list, no challenger)")
    ap.add_argument("--variants-only", action="store_true", help="only add this month's check of the fall variants to the existing study file (no rerun of the study or the models)")
    ap.add_argument("--careful-only", action="store_true", help="only add the Careful picks check and the holding rates to the existing study file (no rerun of the study or the models)")
    a = ap.parse_args()
    GL = G.use(a.goal)
    a.out, a.edge = a.out or G.path(OUT), a.edge or G.path("data/edge_model.json")
    if a.dump:
        D = SD.load(a.dump)
        U = D["universe"]
        bars = {s: dict(t=v["t"], o=v["o"], h=v["h"], l=v["l"], c=v["c"], v=v["v"]) for s, v in D["bars"].items()}
    else:
        U = SD.universe()
        raw, err = SD.fetch_all(U)
        bars = {s: dict(t=[b[0] // 86400 for b in v["bars"]], o=[b[1] for b in v["bars"]], h=[b[2] for b in v["bars"]], l=[b[3] for b in v["bars"]],
                        c=[b[4] for b in v["bars"]], v=[b[5] for b in v["bars"]]) for s, v in raw.items()}
    market_of = {d["sym"]: d["market"] for rows in U.values() for d in rows}
    size_of = {d["sym"]: d["size"] for rows in U.values() for d in rows}
    bars = {s_: b_ for s_, b_ in bars.items() if s_ in market_of}
    if a.variants_only:
        return variants_only(a, bars, market_of)
    if a.careful_only:
        return careful_only(a, bars, market_of)
    # the wider learning list (learn_list.py): the holdings outside the study list and the companies ranked 71-200 in each market, for the
    # challenger only; the champion, the fall study, the paths and the forecast keep the study's 490 stocks
    WL = None
    if not a.no_learn:
        try:
            WL = LL.load(a.learn_dump) if a.learn_dump else LL.get(set(market_of), path=a.learn_cache, rank_to=a.rank_to)
            WL["rows"] = [r for r in WL["rows"] if r["sym"] not in market_of and r["sym"] in WL["bars"]]
        except Exception as e:
            print("learning list failed (%s): the champion only this month" % e)
            WL = None
    F = SS.build_frames(bars, market_of)                 # the existing study's frames: features, market washout, the twelve rules
    BR = pd.concat([pd.DataFrame({"mk": market_of[s_], "date": df_.date.values, "breadth": df_.breadth.values}) for s_, df_ in F.items()]).drop_duplicates(["mk", "date"]).set_index(["mk", "date"]).breadth
    FCK = ["sym", "date", "c", "atr", "from52h", "rsi", "vs50", "vs200", "slope50", "vr", "breadth", "r21", "r63", "r126", "sigma", "rv20", "rv60", "tv_ma", "tv_osc"] + \
          ["y%d" % h for h in FC.H] + ["end%d" % h for h in FC.H]
    fc_parts, tv_last, e_parts, e_cs, e_setup, paths = [], {}, [], [], [], {}
    ECOLS = list(dict.fromkeys(["sym", "date", "market", "rv20", "atr", "y_rise", "y_fall"] + [c for c in EM.EF.FEATURES if c not in ("mkt_r21", "mkt_r63", "rs63")] + SL.ORDER + HF.FALL_ORDER
                               + [k for k in SL.LIST if k not in SL.ORDER]))     # the variants' flags too: only for the Careful picks check (the models use fixed columns)
    for s in list(F):
        df = HF.apply_fall_rules(F[s])
        df = HF.outcomes(df)
        df = FC.add_inputs(df)
        tv_last[s] = (float(df.c.iloc[-1]), float(df.tv_ma.iloc[-1]), float(df.tv_osc.iloc[-1]))
        paths[s] = (df.date.values.astype("datetime64[ns]"), df.c.values.astype(float))     # the daily closes, for the re-check of listed rows
        part = df[df.date >= SL.STUDY_FROM].iloc[::FC.STEP][FCK + SL.ORDER + HF.FALL_ORDER].copy()
        part["market"], part["large"] = market_of[s], int(size_of.get(s) == "Large")
        fc_parts.append(part)
        # the stronger rise/fall model's inputs (edge_model.py): every STEP-th day from the start of the study
        de, cs = EM.prepare(df, market_of[s])
        e_cs.append(cs)
        e_parts.append(de[de.date >= SL.STUDY_FROM].iloc[::EM.STEP][[c for c in ECOLS if c in de]].copy())
        ks_ = [k for k in SL.ORDER + HF.FALL_ORDER if k in de]
        anyset = de[ks_].fillna(False).any(axis=1)
        stc = {k + "_st": (de[k].fillna(False).astype(bool) & ~de[k].fillna(False).astype(bool).shift(1, fill_value=False)) for k in ks_}   # the first day of a run
        de2 = de[[c for c in ECOLS if c in de]].assign(**stc, grp="a")
        e_setup.append(de2[(de.date >= SL.STUDY_FROM).values & anyset.values].copy())     # every setup day (models) with the run starts marked (checks)
        df = HF.apply_fall_rules(df, HF.FALL_VARIANTS)      # the fall variant's flags (after the models' inputs above, which use the six rules only)
        F[s] = df[KEEP + ["frev"] + SL.ORDER + HF.FALL_LIST].copy()
    # the wider learning list's stocks: the same features, rules and outcomes, with their market's washout reading from the study list
    # (as the daily rebuild does for holdings); group b = added (ranks 71-200), c = holdings outside the study list
    n_extra = {"b": 0, "c": 0}
    for r_ in (WL or {}).get("rows", []):
        s, mk_ = r_["sym"], r_["market"]
        try:
            v = WL["bars"][s]
            df = SL.features(s, dict(t=v["t"], o=v["o"], h=v["h"], l=v["l"], c=v["c"], v=v["v"]))
            df["breadth"] = BR.reindex(pd.MultiIndex.from_arrays([[mk_] * len(df), df.date.values])).values
            df["wash"] = (df.breadth < SL.WASH_BELOW).fillna(False)
            df = SL.apply_rules(df)
            df = FC.add_inputs(HF.apply_fall_rules(df))
            de, _ = EM.prepare(df, mk_)
        except Exception as e:
            print("learning list: %s skipped (%s)" % (s, e))
            continue
        g_ = "c" if r_["grp"] == "holding" else "b"
        paths[s] = (de.date.values.astype("datetime64[ns]"), de.c.values.astype(float))
        ks_ = [k for k in SL.ORDER + HF.FALL_ORDER if k in de]
        anyset = de[ks_].fillna(False).any(axis=1)
        stc = {k + "_st": (de[k].fillna(False).astype(bool) & ~de[k].fillna(False).astype(bool).shift(1, fill_value=False)) for k in ks_}
        de2 = de[[c for c in ECOLS if c in de]].assign(**stc, grp=g_)
        e_setup.append(de2[(de.date >= SL.STUDY_FROM).values & anyset.values].copy())
        n_extra[g_] += 1
    M = pd.concat(e_cs, ignore_index=True).groupby(["market", "date"])[["r21", "r63"]].median()
    ED = EM.add_market(pd.concat(e_parts, ignore_index=True), M)
    del e_parts, e_cs
    edge = EM.study(ED, SL.SPLIT)
    SALL = EM.add_market(pd.concat(e_setup, ignore_index=True), M)       # every setup day (rise setups and fall rules) with the model inputs
    del e_setup
    edge = EM.study_setups(SALL, SL.SPLIT, edge, paths=paths)            # the champion: the study stocks only (column grp == "a")
    CB = careful_blocks(SALL, paths)                                     # the Careful picks check and the holding rates (scripts/careful.py)
    if WL and (n_extra["b"] or n_extra["c"]):
        edge = EM.study_challenger(SALL, SL.SPLIT, edge, paths=paths)    # the challenger: every stock, compared group by group
        edge["learn"] = dict(LL.summary(WL), used=n_extra, study=int(SALL[SALL.grp == "a"].sym.nunique()),
                             survivorship="Today's lists contain only companies that still exist and are listed: companies that were delisted, merged or went bankrupt are missing from the past data of the study stocks and of the added stocks alike, which makes past success rates look better than they really were.")
        edge["groups_syms"] = {g: sorted(SALL[SALL.grp == g].sym.unique().tolist()) for g in EM.GROUPS}
    edge["cc_version"] = 1      # the champion / challenger study ran (with or without a usable learning list); the workflow checks for it
    del paths
    for sd_ in ("rise", "fall"):
        m_ = edge["setup_" + sd_]
        print("setup-day model %s (walk-forward): AUC %.3f; all setup days check %.3f (opposite %.3f, n %d); %s; calibration %s" % (sd_, m_["auc"] or 0, m_["check"]["all"]["hit"] or 0, m_["check"]["all"]["other"] or 0, m_["check"]["all"]["n"],
              "; ".join("%s: check %.3f (opposite %.3f, n %d), worst quarter %.3f, median quarter %.3f, passed %s" % (k, t["check"]["hit"] or 0, t["check"]["other"] or 0, t["check"]["n"], t["check"]["worst_quarter"] or 0, t["check"]["median_quarter"] or 0, t["passed"]) for k, t in m_["tiers"].items()),
              m_.get("calibration")))
        lv = m_.get("live") or {}
        print("  daily re-check %s: passed %s; %s" % (sd_, lv.get("passed"), "; ".join("%s: fixed tag %.3f (%d rows, %d setups) -> kept %.3f (%d rows, %d setups), dropped %.3f" % (
              k, t["fixed"]["hit"] or 0, t["fixed"]["row_days"], t["fixed"]["setups"], t["live"]["hit"] or 0, t["live"]["row_days"], t["live"]["setups"], t["dropped"]["hit"] or 0)
              for k, t in (lv.get("tiers") or {}).items())))
    edge["built"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes")
    json.dump(rnd(edge, 6), open(a.edge, "w"), separators=(",", ":"))
    for sd_ in ("rise", "fall"):
        print("edge model %s: AUC %.3f (volatility only %.3f), Brier %.4f (%.4f); top inputs %s" % (sd_, edge[sd_]["auc"], edge[sd_]["auc_vol_only"], edge[sd_]["brier"], edge[sd_]["brier_vol_only"],
              ", ".join("%s %+.2f" % (t["feature"], t["weight"]) for t in edge[sd_]["top"][:8])))
    del ED
    if a.goal == "m2":
        FA = pd.concat(fc_parts, ignore_index=True)
        fcast = FC.fit_and_check(FA, HF.FALL_ORDER, pd.Timestamp(SL.SPLIT))
        fcast["tv_agreement"] = tv_agreement(tv_last)
        del FA
    else:
        fcast = None     # the forecast columns do not depend on the goal: the tables use the original study's model
    del fc_parts
    A = SL.run_study(F)                                  # adds the volatility bucket (vb) exactly as the study does
    A["market"] = A.sym.map(market_of)
    A["large"] = (A.sym.map(size_of) == "Large").astype(int)
    P = A[A.date >= SL.STUDY_FROM]
    edges = np.nanquantile(P.rv20.dropna(), np.linspace(0, 1, 21))
    cut = pd.Timestamp(SL.SPLIT)

    # ---- 1. six-month paths after the twelve setups (declustered like the study: one case per stock and setup every 42 sessions)
    up = {}
    for k in SL.ORDER:
        sig = P[P[k]]
        keep = SL.decluster({s: list(g.index) for s, g in sig.groupby("sym", sort=False)})
        X = A.loc[keep]
        up[k] = paths_block(X, cut)
        up[k]["resolved_hits"] = int(X.hit.notna().sum())
    base_paths = dict(All=HF.month_stats(P), by_vb={str(int(v)): HF.month_stats(g) for v, g in P.groupby("vb")})

    # ---- 2. the fall study
    base_fall = {}
    for col in ("fall",):
        b = P[P[col].notna()].groupby("vb")[col].mean()
        A["b_" + col] = A.vb.map(b)
        base_fall[col] = dict(All=float(P[col].mean()), by_vb={str(int(v)): float(x) for v, x in b.items()})
    P = A[A.date >= SL.STUDY_FROM]
    rules, cases, fall_paths = {}, {}, {}
    for k in HF.FALL_ORDER:
        sig = P[P[k]]
        keep = SL.decluster({s: list(g.index) for s, g in sig.groupby("sym", sort=False)}, gap=HF.FALL_GAP)
        X = A.loc[keep].copy()
        cases[k] = X
        res = {}
        for per, Y in (("all", X), ("build", X[X.date < cut]), ("check", X[X.date >= cut])):
            res[per] = {col: rate_part(Y, col, "b_" + col) for col in ("fall",)}
        R10 = X[X.fall.notna()]
        conc = {}
        if len(R10):
            conc = dict(market=float(R10.market.value_counts(normalize=True).iloc[0]), market_top=str(R10.market.value_counts().index[0]),
                        year=float(R10.date.dt.year.value_counts(normalize=True).iloc[0]), year_top=int(R10.date.dt.year.value_counts().index[0]),
                        month=float(R10.date.dt.strftime("%Y-%m").value_counts(normalize=True).iloc[0]), month_top=str(R10.date.dt.strftime("%Y-%m").value_counts().index[0]))
        b, c = res["build"]["fall"], res["check"]["fall"]
        why = []
        if b["n"] < SL.MIN_CASES or c["n"] < SL.MIN_CASES:
            why.append("fewer than 30 cases in the build or the check years (%d / %d)" % (b["n"], c["n"]))
        if b["edge"] is None or b["edge"] < HF.EDGE_MIN:
            why.append("build years: %s points over the same-volatility base rate (needs 5)" % ("n/a" if b["edge"] is None else "%+.1f" % (b["edge"] * 100)))
        if c["edge"] is None or c["edge"] < HF.EDGE_MIN:
            why.append("check years: %s points over the same-volatility base rate (needs 5)" % ("n/a" if c["edge"] is None else "%+.1f" % (c["edge"] * 100)))
        for key, lab in (("market", "market"), ("year", "year"), ("month", "calendar month")):
            if conc and conc[key] > HF.MAX_SHARE:
                why.append("%.0f%% of its cases in one %s (%s)" % (conc[key] * 100, lab, conc[key + "_top"]))
        # how many trading days the falls took among past cases that did fall (quartiles; none when fewer than 30 cases)
        dv = X.loc[X.fall == 1, "dfall"].dropna().values
        dq = [float(np.percentile(dv, q)) for q in (25, 50, 75)] if len(dv) >= SL.MIN_CASES else None
        rules[k] = dict(name=HF.FALL_RULES[k]["name"], short=HF.FALL_RULES[k]["short"], conditions=[t for _, t, _ in HF.FALL_RULES[k]["conds"]],
                        results=res, concentration=conc, pending=int(X.fall.isna().sum()), passed=not why, why_not=why, days_q=dq)
        fall_paths[k] = paths_block(X, cut)

    fvar = fall_variants(A, cut, rules)       # the fall variant against its original (the six rules' cases and models below are unchanged)
    try:      # last month's "no edge" marks of the fall rules
        prev_ne = {k: v.get("no_edge") for k, v in json.load(open(a.out))["fall"]["rules"].items()}
    except Exception:
        prev_ne = {}
    fne = fall_no_edge(A, cut, prev_ne)

    # ---- 3. estimated rates for a fall: every declustered resolved case of the six rules (one row per stock-day, all its rule flags)
    idx = sorted(set().union(*[set(X.index) for X in cases.values()]))
    R = A.loc[idx]
    models = {}
    for col in ("fall",):
        br = {k: (float(cases[k][(cases[k].date < cut) & cases[k][col].notna()][col].mean()) if len(cases[k][(cases[k].date < cut) & cases[k][col].notna()]) else None) for k in HF.FALL_ORDER}
        models[col] = HF.fit_and_check(R, col, cut, br)
        models[col]["build_rates"] = br

    # ---- the "Estimated success rate" column: the signal-strength model's calibrated chance (edge_model.estimate) against the earlier estimate
    # (setups_model for a rise, the fall-rule model for a fall) on the same check-year setup days; the new one is used only where it beats it
    est_cmp = {}
    old_models = {"rise": (json.load(open(G.path("data/setups_study.json"))).get("model") if os.path.exists(G.path("data/setups_study.json")) else None),
                  "fall": models.get("fall")}
    for sd_ in ("rise", "fall"):
        m_ = edge.get("setup_" + sd_) or {}
        if m_.get("estimate") and sd_ in EM.LAST_OOS:
            est_cmp[sd_] = compare_estimates(m_["estimate"], EM.LAST_OOS[sd_], SALL, sd_, old_models[sd_], size_of)
            if (m_.get("challenger") or {}).get("estimate"):      # the challenger's estimate follows the champion's choice of estimate
                m_["challenger"]["estimate"]["use"] = bool(m_["estimate"].get("use"))
    del SALL
    json.dump(rnd(edge, 6), open(a.edge, "w"), separators=(",", ":"))
    rules.update(fvar)

    last = A.date.max()
    out = dict(
        built=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"),
        period=dict(from_=SL.STUDY_FROM, split=SL.SPLIT, data_to=str(last.date())),
        months=HF.MONTHS, vb_edges=[float(x) for x in edges],
        up_paths=up, base_paths=base_paths,
        fall=dict(rules=rules, order=HF.FALL_ORDER, list=HF.FALL_LIST, variants=HF.FALL_VARIANTS, passed=[k for k in HF.FALL_ORDER if rules[k]["passed"]], base=base_fall, paths=fall_paths, models=models,
                  bar=dict(edge_min=HF.EDGE_MIN, max_share=HF.MAX_SHARE, min_cases=SL.MIN_CASES, horizon=HF.M2, fall=HF.FALL, gap=HF.FALL_GAP)),
        stock_days=int(len(P)), stocks=int(P.sym.nunique()), forecast=fcast, goal=a.goal, horizon=HF.M2, move=HF.FALL,
        estimate={sd_: (edge.get("setup_" + sd_) or {}).get("estimate") for sd_ in ("rise", "fall")},
        challenger=(dict(learn=edge.get("learn"), **{sd_: (edge.get("setup_" + sd_) or {}).get("groups") for sd_ in ("rise", "fall")}) if edge.get("learn") else None),
        **CB)
    apply_no_edge(out["fall"], fne)
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    json.dump(rnd(out), open(a.out, "w"), separators=(",", ":"))
    for k in HF.FALL_ORDER:
        r = rules[k]["results"]
        print(("%-10s pass=%-5s fall of " + G.pct(HF.FALL).replace("%", "%%") + " in " + str(HF.M2) + "d: build %s (n %d, base %s) check %s (n %d, base %s) all %s | %s") % (
            k, rules[k]["passed"], r["build"]["fall"]["rate"], r["build"]["fall"]["n"], r["build"]["fall"]["matched"],
            r["check"]["fall"]["rate"], r["check"]["fall"]["n"], r["check"]["fall"]["matched"], r["all"]["fall"]["rate"], "; ".join(rules[k]["why_not"])))
    print("fall models:", {c: (m["kind"], round(m["brier_model"], 4), round(m["brier_setup"], 4)) for c, m in models.items()})
    for h, m in ((fcast or {}).get("h") or {}).items():
        print("forecast h=%s: chosen %s, loss none %.5f / B %.5f / C (with TradingView ratings) %s / none_abs %.5f / B_abs %.5f, gain chosen %+.2f%%, side right C %s, TradingView weights %s" % (
            h, m["kind"], m["loss_base"], m["loss_B"], ("%.5f" % m["loss_C"]) if "loss_C" in m else "-", m["loss_none_abs"], m["loss_B_abs"], m["gain_chosen"] * 100,
            ("%.1f%%" % (m["side_right_C"] * 100)) if "side_right_C" in m else "-", m.get("tv_weight")))
        print("forecast h=%s: loss A %.5f / B %.5f vs no-signal %.5f (gain A %+.2f%%, B %+.2f%%), middle-half coverage A %.1f%% B %.1f%% none %.1f%%, side right A %.1f%% B %.1f%%, n %d/%d" % (
            h, m["loss_model"], m["loss_B"], m["loss_base"], m["gain"] * 100, m["gain_B"] * 100, m["cover_model"] * 100, m["cover_B"] * 100, m["cover_base"] * 100, m["side_right"] * 100, m["side_right_B"] * 100, m["n_build"], m["n_check"]))
    print("up paths month 6 median:", {k: up[k]["All"]["all"][5].get("med") for k in SL.ORDER})


if __name__ == "__main__":
    main()
