#!/usr/bin/env python3
"""A stronger model behind the two holdings tables: the chance of a rise of 20% (a close at least 20% higher within 42 trading days) and of a
fall of 20% (a close at least 20% lower within 42 trading days), from many well-documented technical factors (edge_features.py), the twelve
rise setups, the six fall rules, the market and the stock's volatility. Ridge logistic regression, fitted on the build years (outcome known
before SPLIT), judged unchanged on the check years (from SPLIT). -> data/edge_model.json, written by holdings_study.py (monthly).

"Strong" tag: on setup days, the score = chance of the table's move minus the chance of the opposite move (so that a pick is not just a
volatile stock that moves a lot both ways). The tag threshold is the top quarter of the build years' setup days. The tag is used for a table
only if, on the check years, the tagged setups hit the target at least 1.25 times as often as all setups AND more often than they moved 20%
the other way.
"""
import math

import numpy as np
import pandas as pd

import edge_features as EF
import holdings_falls as HF
import setups_lib as SL
import setups_model as SM

MARKETS = ["Canada", "Denmark", "Finland", "Germany", "Norway", "Sweden", "USA"]
LAM = 20.0
STEP = 5
TOP = 0.75            # the Strong threshold: top quarter of the build years' setup days
PASS_RATIO = 1.25     # tagged setups must hit at least 1.25x as often as all setups on the check years


def columns():
    return EF.FEATURES + ["lrv20", "latr"] + ["f_" + k for k in SL.ORDER + HF.FALL_ORDER] + ["m_" + m for m in MARKETS]


def raw(df):
    df = df.loc[:, ~df.columns.duplicated()]
    X = pd.DataFrame({c: pd.to_numeric(df[c], errors="coerce") if c in df else np.nan for c in EF.FEATURES}, index=df.index)
    X["lrv20"] = np.log(pd.to_numeric(df["rv20"], errors="coerce").clip(0.05, 3))
    X["latr"] = np.log(pd.to_numeric(df["atr"], errors="coerce").clip(0.003, 0.3))
    for k in SL.ORDER + HF.FALL_ORDER:
        X["f_" + k] = df[k].fillna(False).astype(float) if k in df else 0.0
    mk = df["market"].values if "market" in df else np.array([""] * len(df))
    for m in MARKETS:
        X["m_" + m] = (mk == m).astype(float)
    return X[columns()]


def design(R, mean, std):
    mu, sd = pd.Series(mean, index=columns()), pd.Series(std, index=columns())
    Z = ((R.fillna(mu) - mu) / sd).clip(-5, 5).values
    return np.column_stack([np.ones(len(R)), Z])


def score(model, df):
    """df: rows with the features (and market) -> (chance of a 20% rise, chance of a 20% fall)."""
    R = raw(df)
    X = design(R, model["mean"], model["std"])
    return SM.predict(X, np.array(model["rise"]["coef"])), SM.predict(X, np.array(model["fall"]["coef"]))


def prepare(df, market):
    """One stock's full daily frame -> adds the factors, fall rules and outcomes; returns (frame, small cross-section frame for the market medians)."""
    df = EF.stock_features(df)
    if HF.FALL_ORDER[0] not in df:
        df = HF.apply_fall_rules(df)
    df = EF.outcomes(df, h=SL.HORIZON, up=SL.RISE, down=HF.FALL)     # the goal in use (goals.py): 42 days / 20% or 21 days / 10%
    df = df.copy()
    df["market"] = market
    return df, pd.DataFrame({"date": df.date.values, "market": market, "r21": df.r21.values, "r63": df.r63.values})


def add_market(df, M):
    key = pd.MultiIndex.from_arrays([df.market.values, df.date.values])
    mm = M.reindex(key)
    df = df.copy()
    df["mkt_r21"], df["mkt_r63"] = mm.r21.values, mm.r63.values
    df["rs63"] = df.r63 - df.mkt_r63
    return df


def auc(y, p):
    o = np.argsort(p)
    r = np.empty(len(p))
    r[o] = np.arange(1, len(p) + 1)
    n1 = y.sum()
    n0 = len(y) - n1
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else None


def study(D, cut):
    """D: sampled stock-days (every STEP-th day from SL.STUDY_FROM) with features, flags, market, y_rise, y_fall."""
    cut = pd.Timestamp(cut)
    D = D[D.y_rise.notna() & D.y_fall.notna()]
    tr = D[D.date < cut - pd.Timedelta(days=65)]          # outcome known before the check years began (42 trading days ~ 61 calendar days)
    te = D[D.date >= cut]
    Rtr, Rte = raw(tr), raw(te)
    mean, std = Rtr.mean(), Rtr.std().replace(0, 1).fillna(1)
    Xtr, Xte = design(Rtr, mean, std), design(Rte, mean, std)
    out = dict(features=columns(), mean=[float(x) for x in mean], std=[float(x) for x in std], lam=LAM, step=STEP, cut=str(cut.date()),
               n_build=int(len(tr)), n_check=int(len(te)))
    P = {}
    V = lambda R: np.column_stack([np.ones(len(R)), R[["lrv20", "latr"]].fillna(R[["lrv20", "latr"]].mean()).values])
    for side, y in (("rise", "y_rise"), ("fall", "y_fall")):
        w = SM.fit_logit(Xtr, tr[y].values, lam=LAM)
        ptr, pte = SM.predict(Xtr, w), SM.predict(Xte, w)
        wv = SM.fit_logit(V(Rtr), tr[y].values, lam=1.0)
        pv = SM.predict(V(Rte), wv)
        yte = te[y].values
        imp = sorted(zip(columns(), w[1:]), key=lambda t: -abs(t[1]))[:12]
        out[side] = dict(coef=[float(x) for x in w], auc=auc(yte, pte), auc_vol_only=auc(yte, pv), brier=SM.brier(pte, yte), brier_vol_only=SM.brier(pv, yte),
                         base_check=float(yte.mean()), top=[dict(feature=f, weight=float(x)) for f, x in imp], calibration=SM.groups(pte, yte))
        P[side] = (ptr, pte)
    return out


TIERS = (("very_strong", 0.90), ("strong", 0.75))   # top 10% and top 25% of past setup days (first day of each run) by the model's chance
LAM_SETUP = 50.0


def _fit(rows, y):
    R = raw(rows)
    mean, std = R.mean(), R.std().replace(0, 1).fillna(1)
    return SM.fit_logit(design(R, mean, std), rows[y].values, lam=LAM_SETUP), mean, std


def _pred(rows, w, mean, std):
    return SM.predict(design(raw(rows), mean, std), w)


# ---- direction check of the tags: the chance of the table's goal is mostly a chance of a big move either way (on rise setup days the
# chances of +20% and of -20% correlate about 0.7), so a tag also needs the goal's chance to be clearly larger than the chance of the
# opposite move (a 20% fall for a rise row, a 20% rise for a fall row; 10% within 21 days for the one-month goal) from a second model on
# the same setup days and factors: direction share = chance / (chance + opposite chance), both raw, at or above DIR_Q of the share among
# Strong-or-better setup days of the training data. Judged on the walk-forward check; used only where it passes direction_compare.
DIR_Q = 0.60
DIR_MIN = 30


def direction_compare(O, side):
    """The tiers with and without the direction check on the walk-forward check (O: setup days from SPLIT). Rise: in use only if Very strong
    reached the goal more often AND moved the other way less often, with at least DIR_MIN Very strong cases. Fall: only if it raises the
    Very strong hit rate (DIR_MIN cases)."""
    def g(G):
        return dict(n=int(len(G)), hit=(float(G.y.mean()) if len(G) else None), other=(float(G.yo.mean()) if len(G) else None))
    tiers = {}
    for name, _ in TIERS:
        G = O[O[name]]
        K = G[G.dir_ok]
        byq = {str(q): dict(without=g(Gq), with_=g(Gq[Gq.dir_ok])) for q, Gq in G.groupby("q")}
        tiers[name] = dict(without=g(G), with_=g(K), kept=(float(len(K) / len(G)) if len(G) else None), by_quarter=byq)
    vs = tiers["very_strong"]
    a, b = vs["without"], vs["with_"]
    ok = b["n"] >= DIR_MIN and a["hit"] is not None and b["hit"] is not None and b["hit"] > a["hit"]
    if side == "rise":
        ok = ok and b["other"] < a["other"]
    # calibration of the opposite chance on the same check (what the page shows as "chance of the opposite move")
    lp = _logit(O.po.values)
    ab = SM.fit_logit(np.column_stack([np.ones(len(lp)), lp]), O.yo.values.astype(float), lam=1e-6) if len(O) >= 200 else None
    rule = ("Very strong reaches the goal more often AND moves the other way less often, with at least %d Very strong cases" % DIR_MIN if side == "rise"
            else "Very strong reaches the goal more often, with at least %d Very strong cases" % DIR_MIN)
    print("direction check %s: Very strong reached %.3f -> %.3f, other way %.3f -> %.3f (n %d -> %d); Strong+ reached %.3f -> %.3f, other %.3f -> %.3f -> %s" % (
        side, a["hit"] or 0, b["hit"] or 0, a["other"] or 0, b["other"] or 0, a["n"], b["n"], tiers["strong"]["without"]["hit"] or 0, tiers["strong"]["with_"]["hit"] or 0,
        tiers["strong"]["without"]["other"] or 0, tiers["strong"]["with_"]["other"] or 0, "in use" if ok else "not used"))
    return dict(use=bool(ok), rule=rule, check=dict(tiers=tiers, n=int(len(O)), cut_median=float(np.median(O.dir_cut)), check_from=str(pd.to_datetime(O.date).min().date())),
                calib_opp=([float(ab[0]), float(ab[1])] if ab is not None else None))


def direction(model, df, side):
    """For one setup-day row: the direction share, the calibrated chance of the opposite move, the cut-off and whether the check is in use.
    None when the model file has no direction model."""
    m = (model or {}).get("setup_" + side) or {}
    D = m.get("direction")
    if not D or not m.get("coef"):
        return None
    R = raw(df)
    p = float(SM.predict(design(R, m["mean"], m["std"]), np.array(m["coef"]))[0])
    po = float(SM.predict(design(R, D["mean"], D["std"]), np.array(D["coef"]))[0])
    share = p / (p + po)
    opp = po
    if D.get("calib_opp"):
        a, b = D["calib_opp"]
        opp = float(1 / (1 + np.exp(-(a + b * float(_logit(po))))))
    return dict(share=round(share, 3), opp=round(opp, 3), cut=round(D["cut"], 3), ok=bool(share >= D["cut"]), use=bool(D.get("use")))


def study_setups(S, cut, out, paths=None):
    """S: EVERY setup day (rise setups or fall rules) from SL.STUDY_FROM with features, outcomes and the run starts (<flag>_st).
    For each table:
      * walk-forward check: for every quarter from SPLIT, a model fitted only on that table's setup days whose outcome was known before the
        quarter began, applied to the quarter's run starts (the table's setup days). This is how the monthly refit behaves, and it gives
        out-of-sample chances for every check quarter;
      * tiers: Very strong = top 10%, Strong = top 25% of the run starts known at the time (by that model's chance); judged on the check quarters,
        overall and quarter by quarter; a tier is used only if it reached the goal at least PASS_RATIO times as often as all setup days;
      * calibration: the out-of-sample chances against what happened (logistic recalibration), so the chance shown matches past outcomes;
      * the model used from now on is fitted on ALL setup days whose outcome is known (the latest data);
      * with paths (sym -> (dates, closes)): the daily re-check of listed rows (study_live), from walk-forward chances since LIVE_FROM."""
    cut = pd.Timestamp(cut)
    S = S[S.y_rise.notna() & S.y_fall.notna()]
    if "grp" not in S:
        S = S.assign(grp="a")
    for side, flags, y, yo in (("rise", SL.ORDER, "y_rise", "y_fall"), ("fall", HF.FALL_ORDER, "y_fall", "y_rise")):
        flags = [k for k in flags if k in S]
        T_ = S[S[flags].fillna(False).any(axis=1)].copy()
        stc = [k + "_st" for k in flags if k + "_st" in T_]
        T_["start"] = T_[stc].fillna(False).any(axis=1) if stc else True
        T_["q"] = T_.date.dt.to_period("Q")
        TA = T_[T_.grp == "a"]        # the champion (this model) learns from the study stocks only, as before the wider learning list
        oos = []
        start = min(cut, pd.Timestamp(LIVE_FROM)) if paths is not None else cut     # earlier quarters only feed the daily re-check (below)
        for q in sorted(TA[TA.date >= start].q.unique()):
            known = q.start_time - pd.Timedelta(days=65)          # outcome (42 trading days) known before the quarter began
            tr = TA[TA.date < known]
            if len(tr) < 500:
                continue
            w, mu, sd = _fit(tr, y)
            ptr = _pred(tr[tr.start], w, mu, sd)
            te = T_[(T_.q == q) & T_.start]                       # every group's run starts: the added stocks and holdings too, for the comparison
            if not len(te):
                continue
            p = _pred(te, w, mu, sd)
            t10, t25 = np.quantile(ptr, 0.90), np.quantile(ptr, 0.75)
            # the direction check: the same factors and setup days, the opposite outcome; its cut-off from the training rows (DIR_Q of the
            # direction share among Strong-or-better run starts)
            wo, muo, sdo = _fit(tr, yo)
            ptro = _pred(tr[tr.start], wo, muo, sdo)
            po = _pred(te, wo, muo, sdo)
            dcut = float(np.quantile((ptr / (ptr + ptro))[ptr >= t25], DIR_Q))
            share = p / (p + po)
            oos.append(pd.DataFrame({"q": str(q), "p": p, "y": te[y].values, "yo": te[yo].values, "very_strong": p >= t10, "strong": p >= t25,
                                     "thr_very_strong": t10, "thr_strong": t25, "sym": te.sym.values, "date": te.date.values, "rv20": te.rv20.values,
                                     "row": te.index.values, "po": po, "share": share, "dir_cut": dcut, "dir_ok": share >= dcut, "grp": te.grp.values}))
        OA = pd.concat(oos, ignore_index=True) if oos else pd.DataFrame(columns=["q", "p", "y", "yo", "very_strong", "strong", "date", "grp"])
        LAST_OA_ALL[side] = OA                                    # every group (study_challenger compares on the same setup days)
        OA = OA[OA.grp == "a"].reset_index(drop=True) if len(OA) else OA
        O = OA[pd.to_datetime(OA.date) >= cut] if len(OA) else OA
        res = dict(check=dict(all=dict(n=int(len(O)), hit=float(O.y.mean()) if len(O) else None, other=float(O.yo.mean()) if len(O) else None)),
                   auc=auc(O.y.values.astype(float), O.p.values) if len(O) else None, tiers={}, walk_forward=True, quarters=sorted(O.q.unique().tolist()))
        allq = O.groupby("q").y.mean() if len(O) else pd.Series(dtype=float)
        for name, qt in TIERS:
            G = O[O[name]] if len(O) else O
            byq = G.groupby("q").y.agg(["mean", "size"]) if len(G) else pd.DataFrame(columns=["mean", "size"])
            byq_all = byq
            byq = byq[byq["size"] >= 10]          # worst / median quarter only over quarters with at least 10 cases
            c = dict(n=int(len(G)), hit=float(G.y.mean()) if len(G) else None, other=float(G.yo.mean()) if len(G) else None,
                     worst_quarter=float(byq["mean"].min()) if len(byq) else None, median_quarter=float(byq["mean"].median()) if len(byq) else None,
                     quarters_better=int((byq["mean"] > allq.reindex(byq.index) * PASS_RATIO).sum()) if len(byq) else 0, quarters=int(len(byq)),
                     by_quarter={str(k): dict(hit=float(v["mean"]), n=int(v["size"])) for k, v in byq_all.iterrows()})
            res["tiers"][name] = dict(quantile=qt, check=c, passed=bool(c["n"] >= SL.MIN_CASES and c["hit"] is not None and res["check"]["all"]["hit"]
                                                                         and c["hit"] >= PASS_RATIO * res["check"]["all"]["hit"]))
        # calibration of the out-of-sample chances: logit(actual) = a + b * logit(chance)
        if len(O) >= 200:
            lp = np.log(np.clip(O.p.values, 1e-4, 1 - 1e-4) / (1 - np.clip(O.p.values, 1e-4, 1 - 1e-4)))
            ab = SM.fit_logit(np.column_stack([np.ones(len(lp)), lp]), O.y.values.astype(float), lam=1e-6)
            res["calib"] = [float(ab[0]), float(ab[1])]
            pc = SM.predict(np.column_stack([np.ones(len(lp)), lp]), ab)
            res["calibration_raw"] = SM.groups(O.p.values, O.y.values.astype(float))
            res["calibration"] = SM.groups(pc, O.y.values.astype(float))
            # the "Estimated success rate" column: the calibrated chance by tenths, its ceiling and range (estimate_block)
            res["estimate"] = estimate_block(pc, O.y.values.astype(float), cut)
            LAST_OOS[side] = O.assign(pc=pc)
        dirc = direction_compare(O, side) if len(O) else None
        # the model from now on: every setup day with a known outcome; tier thresholds from its chances on all run starts
        w, mu, sd = _fit(TA, y)
        pall = _pred(TA[TA.start], w, mu, sd)
        for name, qt in TIERS:
            res["tiers"][name]["threshold"] = float(np.quantile(pall, qt))
        wo, muo, sdo = _fit(TA, yo)
        pall_o = _pred(TA[TA.start], wo, muo, sdo)
        sh_all = pall / (pall + pall_o)
        res["direction"] = dict(coef=[float(x) for x in wo], mean=[float(x) for x in muo], std=[float(x) for x in sdo], quantile=DIR_Q,
                                cut=float(np.quantile(sh_all[pall >= res["tiers"]["strong"]["threshold"]], DIR_Q)),
                                outcome=("a fall" if side == "rise" else "a rise"), **(dirc or dict(use=False, why="no walk-forward check")))
        res.update(coef=[float(x) for x in w], mean=[float(x) for x in mu], std=[float(x) for x in sd], lam=LAM_SETUP, n_fit=int(len(TA)),
                   fit_to=str(TA.date.max().date()), all_starts=dict(n=int(TA.start.sum()), hit=float(TA[TA.start][y].mean())))
        imp = sorted(zip(columns(), w[1:]), key=lambda t: -abs(t[1]))[:12]
        res["top"] = [dict(feature=f, weight=float(x)) for f, x in imp]
        if paths is not None and len(OA):
            res["live"] = study_live(OA, paths, side, cut, res)
        out["setup_" + side] = res
    return out


# ---- the "Estimated success rate" column of the holdings tables and of Tables C and D: the calibrated chance on the setup day, capped at the
# actual rate of the best tenth of the walk-forward check (setup days from SPLIT, each quarter fitted only on earlier data; the best fifth when
# that tenth has fewer than EST_MIN_TENTH cases) and then rounded to the nearest EST_ROUND (so a ceiling of 19.2% shows as 20%); the range is
# the average gap between estimated and actual rates across the tenths. holdings_study.py compares it with the earlier estimate on the same check-year setup days and sets "use".
EST_ROUND = 0.05
EST_MIN_TENTH = 100
LAST_OOS = {}         # side -> the walk-forward check rows of the last study_setups call (with the calibrated chance "pc"), for the comparison
LAST_OA_ALL = {}      # side -> the champion's walk-forward chances on every group's run starts (study stocks, added stocks, holdings)


def estimate_block(pc, y, cut):
    tenths, fifths = SM.groups(pc, y, k=10), SM.groups(pc, y, k=5)
    best = max(tenths, key=lambda g: g["actual"])
    if best["n"] >= EST_MIN_TENTH:
        ceiling, src = best["actual"], "tenth"
    else:
        ceiling, src = max(g["actual"] for g in fifths), "fifth"
    return dict(tenths=tenths, fifths=fifths, ceiling=float(ceiling), ceiling_from=src, gap=float(np.mean([abs(g["est"] - g["actual"]) for g in tenths])),
                round_to=EST_ROUND, n=int(len(y)), base=float(np.mean(y)), check_from=str(pd.Timestamp(cut).date()), use=False)


def shown(p, cap, step, floor_cap=False):
    """The value the column shows: the chance capped at the ceiling, then rounded to the nearest step (vectorised). floor_cap: the earlier
    estimate's rule, which never rounded above its cap (used only to compare with what that column showed)."""
    p = np.minimum(np.asarray(p, float), cap)
    est = np.round(p / step) * step
    return np.where(est > cap + 1e-9, np.floor(cap / step + 1e-9) * step, est) if floor_cap else est


def estimate(model, side, df):
    """The column's estimate for one setup day (df: that day's row with the model inputs), or None when the study kept the earlier estimate
    for this goal and side (no "estimate" block, or it did not beat the earlier one on the check years)."""
    m = (model or {}).get("setup_" + side) or {}
    E = m.get("estimate")
    if not E or not E.get("use"):
        return None
    p, _ = score_setup(model, df, side)
    if p is None or not np.isfinite(p):
        return None
    est = float(shown([p], E["ceiling"], E["round_to"])[0])
    return dict(est=round(est, 2), lo=round(max(0.0, est - E["gap"]), 3), hi=round(min(1.0, est + E["gap"]), 3), kind="edge", p=round(float(p), 4))


# ---- daily re-check of listed rows. A row stays listed for 42 trading days after its setup day, but its setup-day chance is fixed while the
# price moves. The chance now (of reaching the same target, setup-day close +20% or -20%, by the same deadline) comes from a small logistic
# model on: the setup-day chance (logit), the move still needed in units of the stock's setup-day volatility over the days left (z), the
# change since the setup day (log) and the share of the 42 days gone. A tag is kept only while the chance now is at or above that tier's
# cut-off; on the check years this picked listed rows that reached the target far more often than tags fixed on the setup day.
LIVE_FROM = "2023-01-01"      # walk-forward chances from this quarter on feed the re-check (its own check uses only rows from SPLIT)


class _Goal(dict):
    """The target as a multiple of the setup-day close for the goal in use (read at call time, so goals.use() can switch it)."""
    def __getitem__(self, side):
        return 1 + SL.RISE if side == "rise" else 1 - HF.FALL


GOAL = _Goal()
LIVE_LAM = 1.0


def _logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def live_design(lp0, c0, ck, rv, k, side):
    """Inputs of the re-check for listed rows: k = trading days since the setup day (0 = the setup day), ck = close now."""
    c0, ck, rv, k = (np.asarray(v, float) for v in (c0, ck, rv, k))
    left = np.maximum(SL.HORIZON - k, 1)
    tgt = c0 * GOAL[side]
    gap = np.log(tgt / ck) if side == "rise" else np.log(ck / tgt)
    z = gap / (np.clip(rv, 0.05, 3) * np.sqrt(left / 252.0))
    lp0 = np.broadcast_to(np.asarray(lp0, float), z.shape)
    return np.column_stack([np.ones(z.shape), lp0, np.clip(z, -3, 8), np.log(ck / c0), k / SL.HORIZON])


def live_rows(OA, paths, side):
    """One row per listed day of every walk-forward run start: day k = 0..41 after the setup day, until the target is reached.
    y = the target is reached after day k by the deadline."""
    H = SL.HORIZON
    parts = []
    for sym, g in OA.groupby("sym", sort=False):
        if sym not in paths:
            continue
        d, c = paths[sym]
        idx = np.searchsorted(d, pd.to_datetime(g.date).values)
        for i, r in zip(idx, g.itertuples(index=False)):
            if i >= len(d) or d[i] != np.datetime64(pd.Timestamp(r.date)) or not np.isfinite(r.rv20) or r.rv20 <= 0:
                continue
            w = c[i + 1:i + 1 + H]
            if len(w) < H:
                continue
            c0 = c[i]
            hitv = w >= c0 * GOAL[side] if side == "rise" else w <= c0 * GOAL[side]
            hd = int(np.argmax(hitv)) + 1 if hitv.any() else H + 1
            ks = np.arange(0, min(hd, H))
            ck = np.concatenate([[c0], w])[ks]
            parts.append(pd.DataFrame({"sym": sym, "d0": r.date, "q": r.q, "k": ks, "c0": c0, "ck": ck, "rv": r.rv20, "lp0": float(_logit(r.p)),
                                       "very_strong": bool(r.very_strong), "strong": bool(r.strong), "thr_very_strong": r.thr_very_strong,
                                       "thr_strong": r.thr_strong, "y": float(hd <= H)}))
    return pd.concat(parts, ignore_index=True) if parts else None


def study_live(OA, paths, side, cut, res):
    """Fit the re-check on listed rows of setups before SPLIT (minus 65 days, so every outcome was known), judge it unchanged on the rows of
    setups from SPLIT: for each tier, the rows whose setup day was in the tier (tag fixed on the setup day) against the rows that also had
    a chance now at or above the tier's cut-off. Passed if the re-checked rows reached the target more often for every tier.
    The re-check used from now on is fitted on all rows (outcome known)."""
    R = live_rows(OA, paths, side)
    if R is None or not len(R):
        return None
    d0 = pd.to_datetime(R.d0)
    X = live_design(R.lp0, R.c0, R.ck, R.rv, R.k, side)
    trm = (d0 < cut - pd.Timedelta(days=65)).values
    tem = (d0 >= cut).values
    if trm.sum() < 2000 or tem.sum() < 2000:
        return dict(passed=False, why="too few rows", n_build=int(trm.sum()), n_check=int(tem.sum()))
    w = SM.fit_logit(X[trm], R.y.values[trm], lam=LIVE_LAM)
    pl = SM.predict(X, w)
    T = R[tem].assign(pl=pl[tem])

    def grp(G):
        return dict(row_days=int(len(G)), hit=(float(G.y.mean()) if len(G) else None), setups=int(G.groupby(["sym", "d0"]).ngroups) if len(G) else 0)
    tiers, ok = {}, True
    for name, _ in TIERS:
        fixed = T[T[name]]
        kept = fixed[fixed.pl >= fixed["thr_" + name]]
        dropped = fixed[fixed.pl < fixed["thr_" + name]]
        byq = kept.groupby("q").y.agg(["mean", "size"])
        byf = fixed.groupby("q").y.mean()
        tiers[name] = dict(fixed=grp(fixed), live=grp(kept), dropped=grp(dropped),
                           by_quarter={str(k_): dict(hit=float(v["mean"]), n=int(v["size"]), fixed=float(byf.get(k_, np.nan))) for k_, v in byq.iterrows()})
        if (res["tiers"].get(name) or {}).get("passed"):
            ok = ok and kept.groupby(["sym", "d0"]).ngroups >= SL.MIN_CASES and len(kept) and len(fixed) and kept.y.mean() > fixed.y.mean()
    wa = SM.fit_logit(X, R.y.values, lam=LIVE_LAM)          # used from now on: every listed row with a known outcome
    return dict(passed=bool(ok), coef=[float(x) for x in w], coef_now=[float(x) for x in wa], inputs=["const", "logit chance on the setup day", "z: move still needed / (volatility x sqrt(days left / 252))", "log change since the setup day", "share of the 42 days gone"],
                n_build=int(trm.sum()), n_check=int(tem.sum()), n_fit=int(len(R)), base_check=float(T.y.mean()), tiers=tiers,
                calibration=SM.groups(T.pl.values, T.y.values), build_from=str(d0[trm].min().date()), check_from=str(cut.date()))


def setup_raw(model, df, side):
    """The setup-day model's raw chance (the scale of the tier cut-offs) for one row."""
    m = model.get("setup_" + side)
    if not m:
        return None
    return float(SM.predict(design(raw(df), m["mean"], m["std"]), np.array(m["coef"]))[0])


def score_live(model, side, p_raw, c0, ck, rv, k):
    """Chance now of reaching the row's target by its deadline, and the tag that still holds now (None if none): a tier is kept only if the
    setup-day chance was in it AND the chance now is at or above its cut-off. Returns (None, None) when the re-check did not pass its test
    (then the setup-day tag is used as before) or the row is past its deadline."""
    m = model.get("setup_" + side) or {}
    lv = m.get("live")
    if not lv or not lv.get("passed") or p_raw is None or k >= SL.HORIZON or not (rv and rv > 0):
        return None, None
    X = live_design(_logit(p_raw), [c0], [ck], [rv], [k], side)
    p = float(SM.predict(X, np.array(lv["coef_now"]))[0])
    tag = None
    for name, _ in TIERS:
        t = m["tiers"].get(name) or {}
        if t.get("passed") and t.get("threshold") is not None and p_raw >= t["threshold"] and p >= t["threshold"]:
            tag = name
            break
    return p, tag


def calibrated(m, p, rv=None):
    if m.get("calib_vol"):          # the challenger: one calibration per 20-day volatility group on the setup day
        return float(calib_vol_apply(m["calib_vol"], [p], [rv if rv is not None else np.nan])[0])
    if not m.get("calib"):
        return p
    a, b = m["calib"]
    lp = np.log(np.clip(p, 1e-4, 1 - 1e-4) / (1 - np.clip(p, 1e-4, 1 - 1e-4)))
    return float(1 / (1 + np.exp(-(a + b * lp))))


def score_setup(model, df, side):
    """Chance of the table's goal from the setup-day model, and the tag ('very_strong', 'strong' or None) where that tier passed."""
    m = model.get("setup_" + side)
    if not m:
        return None, None
    p = float(SM.predict(design(raw(df), m["mean"], m["std"]), np.array(m["coef"]))[0])
    tag = None
    for name, _ in TIERS:
        t = m["tiers"].get(name) or {}
        if t.get("passed") and t.get("threshold") is not None and p >= t["threshold"]:
            tag = name
            break
    rv = float(pd.to_numeric(df["rv20"], errors="coerce").iloc[0]) if "rv20" in df else None
    return calibrated(m, p, rv), tag


# ---- the challenger (12 Dec 2026). The champion above learns from the study's 490 stocks. The challenger has the same factors and the same
# quarterly walk-forward but learns from every stock of the wider learning list too (the user's holdings and the companies ranked 71-200 in
# each market, learn_list.py), for the setup-day chance, the direction check and the daily re-check. Its chance is calibrated separately for
# three groups of 20-day volatility on the setup day (VOL_CUTS); its tier cut-offs follow the same rule as the champion's (top 10% / 25% of
# the study stocks' past run starts by the model's own chance). On the walk-forward check (setup days from SPLIT), both are compared on the
# same setup days for three groups of stocks: a = the study stocks, b = the added stocks, c = the holdings outside the study list. The
# challenger is used for a group only where it passes every test of adopt(); otherwise the champion stays.
VOL_CUTS = (0.40, 0.70)
VOL_KEYS = ("lt40", "40_70", "gt70")
VOL_TXT = {"lt40": "under 40% a year", "40_70": "40-70% a year", "gt70": "over 70% a year"}
CAL_MIN = 200
GROUPS = ("a", "b", "c")
GROUP_TXT = {"a": "the 490 study stocks", "b": "the added stocks (ranks 71-200)", "c": "holdings outside the study list"}
VS_MIN = 30
OTHER_SLACK = 0.01


def vol_key(rv):
    rv = np.asarray(rv, float)
    return np.where(np.isnan(rv), 1, np.where(rv < VOL_CUTS[0], 0, np.where(rv <= VOL_CUTS[1], 1, 2)))


def _cal_fit(p, y):
    lp = _logit(p)
    return [float(x) for x in SM.fit_logit(np.column_stack([np.ones(len(lp)), lp]), np.asarray(y, float), lam=1e-6)]


def _cal_apply(ab, p):
    return 1 / (1 + np.exp(-(ab[0] + ab[1] * _logit(p))))


def calib_vol_fit(p, y, rv):
    """Logistic recalibration of the challenger's chance, one per volatility group (all groups together where a group has too few rows)."""
    p, y = np.asarray(p, float), np.asarray(y, float)
    out = {"all": _cal_fit(p, y) if len(p) >= CAL_MIN else None}
    vk = vol_key(rv)
    for i, k in enumerate(VOL_KEYS):
        m = vk == i
        out[k] = _cal_fit(p[m], y[m]) if m.sum() >= CAL_MIN and 0 < y[m].sum() < m.sum() else None
    return out


def calib_vol_apply(C, p, rv):
    p = np.asarray(p, float)
    out = p.copy()
    vk = vol_key(rv)
    for i, k in enumerate(VOL_KEYS):
        ab = (C or {}).get(k) or (C or {}).get("all")
        m = vk == i
        if ab is not None and m.any():
            out[m] = _cal_apply(ab, p[m])
    return out


def _metrics(G, pc, pr, VS, SP):
    y, yo = G.y.values.astype(float), G.yo.values.astype(float)
    t = lambda m: dict(n=int(m.sum()), hit=(float(y[m].mean()) if m.any() else None), other=(float(yo[m].mean()) if m.any() else None))
    return dict(n=int(len(G)), base=(float(y.mean()) if len(G) else None), brier=(SM.brier(pc, y) if len(G) else None), auc=(auc(y, pr) if len(G) else None),
                mean_chance=(float(np.mean(pc)) if len(G) else None), strong=t(SP), very_strong=t(VS))


def adopt(c, x, grp):
    """The tests for using the challenger on a group (c, x: the champion's and the challenger's check metrics on the same setup days).
    b, c: lower Brier score; a Strong-or-better hit rate at least as high; a Very strong share that moved the other way no higher than the
    champion's plus 1 point; at least 30 Very strong cases. a (the study stocks): at least as good on every test: lower Brier score, ranking
    (AUC), Strong-or-better and Very strong hit rates at least as high, both shares that moved the other way no higher, 30+ Very strong cases."""
    f = lambda v: -1.0 if v is None else v
    g = lambda v: 9.0 if v is None else v
    T = [dict(test="lower Brier score", champion=c["brier"], challenger=x["brier"], ok=bool(c["brier"] is not None and x["brier"] is not None and x["brier"] < c["brier"])),
         dict(test="Strong-or-better reached the goal at least as often", champion=c["strong"]["hit"], challenger=x["strong"]["hit"], ok=bool(f(x["strong"]["hit"]) >= f(c["strong"]["hit"]) and x["strong"]["hit"] is not None)),
         dict(test="Very strong moved the other way no more often" + ("" if grp == "a" else " (1 point allowed)"), champion=c["very_strong"]["other"], challenger=x["very_strong"]["other"],
              ok=bool(x["very_strong"]["other"] is not None and g(x["very_strong"]["other"]) <= g(c["very_strong"]["other"]) + (0 if grp == "a" else OTHER_SLACK) + 1e-12)),
         dict(test="at least %d Very strong cases" % VS_MIN, champion=c["very_strong"]["n"], challenger=x["very_strong"]["n"], ok=bool(x["very_strong"]["n"] >= VS_MIN))]
    if grp == "a":
        T += [dict(test="ranking (AUC) at least as good", champion=c["auc"], challenger=x["auc"], ok=bool(f(x["auc"]) >= f(c["auc"]) and x["auc"] is not None)),
              dict(test="Very strong reached the goal at least as often", champion=c["very_strong"]["hit"], challenger=x["very_strong"]["hit"], ok=bool(f(x["very_strong"]["hit"]) >= f(c["very_strong"]["hit"]) and x["very_strong"]["hit"] is not None)),
              dict(test="Strong-or-better moved the other way no more often", champion=c["strong"]["other"], challenger=x["strong"]["other"], ok=bool(x["strong"]["other"] is not None and g(x["strong"]["other"]) <= g(c["strong"]["other"]) + 1e-12))]
    return T, all(t["ok"] for t in T)


def _tags(df, pre, use_dir, passed):
    ok = df[pre + "dir_ok"].values.astype(bool) if use_dir else np.ones(len(df), bool)
    vs = df[pre + "very_strong"].values.astype(bool) & bool(passed.get("very_strong")) & ok
    sp = ((df[pre + "very_strong"].values.astype(bool) & bool(passed.get("very_strong"))) | (df[pre + "strong"].values.astype(bool) & bool(passed.get("strong")))) & ok
    return vs, sp


def study_challenger(S, cut, out, paths=None):
    """S: every setup day of every stock (column grp: a / b / c) with features and outcomes; out: the result of study_setups (the champion,
    with LAST_OA_ALL holding its walk-forward chances on every group). Adds out["setup_<side>"]["challenger"] (the model used where adopted)
    and ["groups"] (the comparison and the choice per group)."""
    cut = pd.Timestamp(cut)
    S = S[S.y_rise.notna() & S.y_fall.notna()]
    if "grp" not in S or not (S.grp != "a").any():
        return out
    for side, flags, y, yo in (("rise", SL.ORDER, "y_rise", "y_fall"), ("fall", HF.FALL_ORDER, "y_fall", "y_rise")):
        champ = out.get("setup_" + side)
        OC = LAST_OA_ALL.get(side)
        if not champ or OC is None or not len(OC):
            continue
        flags = [k for k in flags if k in S]
        T_ = S[S[flags].fillna(False).any(axis=1)].copy()
        stc = [k + "_st" for k in flags if k + "_st" in T_]
        T_["start"] = T_[stc].fillna(False).any(axis=1) if stc else True
        T_["q"] = T_.date.dt.to_period("Q")
        start = min(cut, pd.Timestamp(LIVE_FROM)) if paths is not None else cut
        oos = []
        for q in sorted(T_[(T_.date >= start) & (T_.grp == "a")].q.unique()):
            known = q.start_time - pd.Timedelta(days=65)
            tr = T_[T_.date < known]
            trA = tr[(tr.grp == "a") & tr.start]
            if (tr.grp == "a").sum() < 500:      # the champion's rule, so both have the same quarters
                continue
            te = T_[(T_.q == q) & T_.start]
            if not len(te):
                continue
            w, mu, sd = _fit(tr, y)
            pA = _pred(trA, w, mu, sd)
            t10, t25 = np.quantile(pA, 0.90), np.quantile(pA, 0.75)
            wo, muo, sdo = _fit(tr, yo)
            poA = _pred(trA, wo, muo, sdo)
            dcut = float(np.quantile((pA / (pA + poA))[pA >= t25], DIR_Q))
            p, po = _pred(te, w, mu, sd), _pred(te, wo, muo, sdo)
            share = p / (p + po)
            oos.append(pd.DataFrame({"q": str(q), "p": p, "y": te[y].values, "yo": te[yo].values, "very_strong": p >= t10, "strong": p >= t25,
                                     "thr_very_strong": t10, "thr_strong": t25, "sym": te.sym.values, "date": te.date.values, "rv20": te.rv20.values,
                                     "row": te.index.values, "po": po, "share": share, "dir_cut": dcut, "dir_ok": share >= dcut, "grp": te.grp.values}))
        if not oos:
            continue
        OX = pd.concat(oos, ignore_index=True)
        OXc = OX[pd.to_datetime(OX.date) >= cut]
        # the challenger's own tiers and direction check on its walk-forward check (every group), with the champion's rules
        allhit = float(OXc.y.mean())
        tiers = {}
        for name, qt in TIERS:
            G_ = OXc[OXc[name]]
            c_ = dict(n=int(len(G_)), hit=(float(G_.y.mean()) if len(G_) else None), other=(float(G_.yo.mean()) if len(G_) else None))
            tiers[name] = dict(quantile=qt, check=c_, passed=bool(c_["n"] >= SL.MIN_CASES and c_["hit"] is not None and c_["hit"] >= PASS_RATIO * allhit))
        dirx = direction_compare(OXc, side)
        # the same setup days for both models; chances calibrated walk-forward too (each check quarter only with calibrations fitted on
        # walk-forward chances whose outcome was known before it began), so neither model is judged on a calibration fitted on its own check
        J = OC[["row", "q", "date", "grp", "sym", "rv20", "y", "yo", "p", "very_strong", "strong", "dir_ok"]].merge(
            OX[["row", "p", "po", "very_strong", "strong", "dir_ok"]].rename(columns={"p": "x_p", "po": "x_po", "very_strong": "x_very_strong", "strong": "x_strong", "dir_ok": "x_dir_ok"}), on="row")
        J = J.rename(columns={"p": "c_p", "very_strong": "c_very_strong", "strong": "c_strong", "dir_ok": "c_dir_ok"})
        J["date"] = pd.to_datetime(J.date)
        J = J[J.date >= cut].copy()
        J["c_pc"], J["x_pc"] = np.nan, np.nan
        OCd, OXd = pd.to_datetime(OC.date), pd.to_datetime(OX.date)
        for q in sorted(J.q.unique()):
            known = pd.Period(q).start_time - pd.Timedelta(days=65)
            hc = OC[(OC.grp == "a").values & (OCd < known).values]
            hx = OX[(OXd < known).values]
            m = (J.q == q).values
            J.loc[m, "c_pc"] = _cal_apply(_cal_fit(hc.p.values, hc.y.values), J.c_p.values[m]) if len(hc) >= CAL_MIN else J.c_p.values[m]
            J.loc[m, "x_pc"] = calib_vol_apply(calib_vol_fit(hx.p.values, hx.y.values, hx.rv20.values), J.x_p.values[m], J.rv20.values[m])
        cpass = {n_: bool((champ["tiers"].get(n_) or {}).get("passed")) for n_, _ in TIERS}
        xpass = {n_: tiers[n_]["passed"] for n_, _ in TIERS}
        cdir, xdir = bool((champ.get("direction") or {}).get("use")), bool(dirx.get("use"))
        groups = {}
        for g in GROUPS:
            G_ = J[J.grp == g]
            if not len(G_):
                groups[g] = dict(use="champion", why="no setup days of this group on the check", n=0)
                continue
            cvs, csp = _tags(G_, "c_", cdir, cpass)
            xvs, xsp = _tags(G_, "x_", xdir, xpass)
            mc, mx = _metrics(G_, G_.c_pc.values, G_.c_p.values, cvs, csp), _metrics(G_, G_.x_pc.values, G_.x_p.values, xvs, xsp)
            tests, ok = adopt(mc, mx, g)
            vk = vol_key(G_.rv20.values)
            byvol = {k: dict(n=int((vk == i).sum()), actual=(float(G_.y.values[vk == i].mean()) if (vk == i).any() else None),
                             champion=(float(G_.c_pc.values[vk == i].mean()) if (vk == i).any() else None),
                             challenger=(float(G_.x_pc.values[vk == i].mean()) if (vk == i).any() else None)) for i, k in enumerate(VOL_KEYS)}
            groups[g] = dict(use="challenger" if ok else "champion", adopted=bool(ok), n=int(len(G_)), stocks=int(G_.sym.nunique()), champion=mc, challenger=mx,
                             tests=tests, by_vol=byvol, label=GROUP_TXT[g])
            print("challenger %s %s (%s): n %d, Brier %.4f -> %.4f, AUC %.3f -> %.3f, Strong+ %s/%d -> %s/%d (other %s -> %s), Very strong %s/%d -> %s/%d (other %s -> %s) => %s" % (
                side, g, GROUP_TXT[g], len(G_), mc["brier"], mx["brier"], mc["auc"] or 0, mx["auc"] or 0,
                _f(mc["strong"]["hit"]), mc["strong"]["n"], _f(mx["strong"]["hit"]), mx["strong"]["n"], _f(mc["strong"]["other"]), _f(mx["strong"]["other"]),
                _f(mc["very_strong"]["hit"]), mc["very_strong"]["n"], _f(mx["very_strong"]["hit"]), mx["very_strong"]["n"], _f(mc["very_strong"]["other"]), _f(mx["very_strong"]["other"]),
                "CHALLENGER" if ok else "champion"))
        # the challenger used from now on: every setup day of every stock with a known outcome
        w, mu, sd = _fit(T_, y)
        TAs = T_[(T_.grp == "a") & T_.start]
        pA = _pred(TAs, w, mu, sd)
        for name, qt in TIERS:
            tiers[name]["threshold"] = float(np.quantile(pA, qt))
        wo, muo, sdo = _fit(T_, yo)
        poA = _pred(TAs, wo, muo, sdo)
        cv = calib_vol_fit(OX.p.values, OX.y.values, OX.rv20.values)
        est = estimate_block(calib_vol_apply(cv, OXc.p.values, OXc.rv20.values), OXc.y.values.astype(float), cut)
        res = dict(coef=[float(x) for x in w], mean=[float(x) for x in mu], std=[float(x) for x in sd], lam=LAM_SETUP, n_fit=int(len(T_)), fit_to=str(T_.date.max().date()),
                   n_fit_by_group={g: int((T_.grp == g).sum()) for g in GROUPS}, tiers=tiers, calib=None, calib_vol=cv, vol_cuts=list(VOL_CUTS),
                   check=dict(all=dict(n=int(len(OXc)), hit=allhit, other=float(OXc.yo.mean()))), auc=auc(OXc.y.values.astype(float), OXc.p.values),
                   direction=dict(coef=[float(x) for x in wo], mean=[float(x) for x in muo], std=[float(x) for x in sdo], quantile=DIR_Q,
                                  cut=float(np.quantile((pA / (pA + poA))[pA >= tiers["strong"]["threshold"]], DIR_Q)), outcome=("a fall" if side == "rise" else "a rise"), **dirx),
                   estimate=est)
        if paths is not None:
            res["live"] = study_live(OX, paths, side, cut, res)
            lv = res["live"] or {}
            print("  challenger daily re-check %s: passed %s" % (side, lv.get("passed")))
        champ["challenger"] = res
        champ["groups"] = groups
    return out


def _f(v):
    return "-" if v is None else "%.3f" % v


def view(model, side, grp, switched=False):
    """The model a row of group grp uses for this side: (model, 'champion' | 'challenger'). The challenger only where the study adopted it
    for that group and the live record has not switched the group back (switched)."""
    m = (model or {}).get("setup_" + side) or {}
    g = (m.get("groups") or {}).get(grp) or {}
    if g.get("use") == "challenger" and m.get("challenger") and not switched:
        v = dict(model)
        v["setup_" + side] = dict(m["challenger"], groups=m.get("groups"))
        return v, "challenger"
    return model, "champion"


def challenger_view(model, side):
    """The challenger for this side whatever the choice (for the side-by-side record), or None."""
    m = (model or {}).get("setup_" + side) or {}
    if not m.get("challenger"):
        return None
    v = dict(model)
    v["setup_" + side] = dict(m["challenger"], groups=m.get("groups"))
    return v


_GSETS = {}


def group_of(model, sym, holding=False, top=False):
    """a: a study stock (or a Table C / D candidate, which come from the same top-70 lists); c: a holding outside the study list; b: other."""
    gs = (model or {}).get("groups_syms") or {}
    key = id(gs)
    if key not in _GSETS:
        _GSETS[key] = {g: set(gs.get(g) or []) for g in GROUPS}
    if top or sym in _GSETS[key]["a"]:
        return "a"
    return "c" if holding else "b"
