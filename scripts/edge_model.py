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
    df = EF.outcomes(df)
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


def study_setups(S, cut, out):
    """S: EVERY setup day (rise setups or fall rules) from SL.STUDY_FROM with features, outcomes and the run starts (<flag>_st).
    For each table:
      * walk-forward check: for every quarter from SPLIT, a model fitted only on that table's setup days whose outcome was known before the
        quarter began, applied to the quarter's run starts (the table's setup days). This is how the monthly refit behaves, and it gives
        out-of-sample chances for every check quarter;
      * tiers: Very strong = top 10%, Strong = top 25% of the run starts known at the time (by that model's chance); judged on the check quarters,
        overall and quarter by quarter; a tier is used only if it reached the goal at least PASS_RATIO times as often as all setup days;
      * calibration: the out-of-sample chances against what happened (logistic recalibration), so the chance shown matches past outcomes;
      * the model used from now on is fitted on ALL setup days whose outcome is known (the latest data)."""
    cut = pd.Timestamp(cut)
    S = S[S.y_rise.notna() & S.y_fall.notna()]
    for side, flags, y, yo in (("rise", SL.ORDER, "y_rise", "y_fall"), ("fall", HF.FALL_ORDER, "y_fall", "y_rise")):
        flags = [k for k in flags if k in S]
        T_ = S[S[flags].fillna(False).any(axis=1)].copy()
        stc = [k + "_st" for k in flags if k + "_st" in T_]
        T_["start"] = T_[stc].fillna(False).any(axis=1) if stc else True
        T_["q"] = T_.date.dt.to_period("Q")
        oos = []
        for q in sorted(T_[T_.date >= cut].q.unique()):
            known = q.start_time - pd.Timedelta(days=65)          # outcome (42 trading days) known before the quarter began
            tr = T_[T_.date < known]
            if len(tr) < 500:
                continue
            w, mu, sd = _fit(tr, y)
            ptr = _pred(tr[tr.start], w, mu, sd)
            te = T_[(T_.q == q) & T_.start]
            if not len(te):
                continue
            p = _pred(te, w, mu, sd)
            oos.append(pd.DataFrame({"q": str(q), "p": p, "y": te[y].values, "yo": te[yo].values,
                                     "very_strong": p >= np.quantile(ptr, 0.90), "strong": p >= np.quantile(ptr, 0.75)}))
        O = pd.concat(oos, ignore_index=True) if oos else pd.DataFrame(columns=["q", "p", "y", "yo", "very_strong", "strong"])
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
        # the model from now on: every setup day with a known outcome; tier thresholds from its chances on all run starts
        w, mu, sd = _fit(T_, y)
        pall = _pred(T_[T_.start], w, mu, sd)
        for name, qt in TIERS:
            res["tiers"][name]["threshold"] = float(np.quantile(pall, qt))
        res.update(coef=[float(x) for x in w], mean=[float(x) for x in mu], std=[float(x) for x in sd], lam=LAM_SETUP, n_fit=int(len(T_)),
                   fit_to=str(T_.date.max().date()), all_starts=dict(n=int(T_.start.sum()), hit=float(T_[T_.start][y].mean())))
        imp = sorted(zip(columns(), w[1:]), key=lambda t: -abs(t[1]))[:12]
        res["top"] = [dict(feature=f, weight=float(x)) for f, x in imp]
        out["setup_" + side] = res
    return out


def calibrated(m, p):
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
    return calibrated(m, p), tag
