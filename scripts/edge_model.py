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


TIERS = (("very_strong", 0.90), ("strong", 0.75))   # top 10% and top 25% of the build years' setup days by the setup-day model's chance
LAM_SETUP = 50.0


def study_setups(S, cut, out):
    """S: EVERY setup day (rise setups or fall rules) from SL.STUDY_FROM with features and outcomes. For each table a model fitted only on that
    table's setup days (build years) gives the chance of the table's goal on the setup day; the Strong (top 25%) and Very strong (top 10%) tags
    are its top quarter and top tenth on the build years. A tag is used only if, on the check years, its cases reached the goal at least
    PASS_RATIO times as often as all setup days of the table."""
    cut = pd.Timestamp(cut)
    S = S[S.y_rise.notna() & S.y_fall.notna()]
    for side, flags, y, yo in (("rise", SL.ORDER, "y_rise", "y_fall"), ("fall", HF.FALL_ORDER, "y_fall", "y_rise")):
        flags = [k for k in flags if k in S]
        T_ = S[S[flags].fillna(False).any(axis=1)]
        trall = T_[T_.date < cut - pd.Timedelta(days=65)]
        Rtr = raw(trall)
        mean, std = Rtr.mean(), Rtr.std().replace(0, 1).fillna(1)
        w = SM.fit_logit(design(Rtr, mean, std), trall[y].values, lam=LAM_SETUP)      # fitted on every setup day of the build years
        # thresholds and checks on the FIRST day of each run (the table's setup day), so a long run is not counted many times
        stc = [k + "_st" for k in flags if k + "_st" in T_]
        start = T_[stc].fillna(False).any(axis=1) if stc else pd.Series(True, index=T_.index)
        tr = T_[start & (T_.date < cut - pd.Timedelta(days=65))]
        te = T_[start & (T_.date >= cut)]
        ptr, pte = SM.predict(design(raw(tr), mean, std), w), SM.predict(design(raw(te), mean, std), w)
        g = lambda m, col, fr: float(fr[col].values[m].mean()) if m.any() else None
        res = dict(coef=[float(x) for x in w], mean=[float(x) for x in mean], std=[float(x) for x in std], lam=LAM_SETUP,
                   auc=auc(te[y].values, pte), calibration=SM.groups(pte, te[y].values),
                   build=dict(all=dict(n=int(len(tr)), hit=float(tr[y].mean()), other=float(tr[yo].mean()))),
                   check=dict(all=dict(n=int(len(te)), hit=float(te[y].mean()), other=float(te[yo].mean()))), tiers={})
        for name, q in TIERS:
            T = float(np.quantile(ptr, q))
            mtr, mte = ptr >= T, pte >= T
            c = dict(n=int(mte.sum()), hit=g(mte, y, te), other=g(mte, yo, te))
            res["tiers"][name] = dict(threshold=T, build=dict(n=int(mtr.sum()), hit=g(mtr, y, tr), other=g(mtr, yo, tr)), check=c,
                                      passed=bool(c["n"] >= SL.MIN_CASES and c["hit"] is not None and c["hit"] >= PASS_RATIO * res["check"]["all"]["hit"]))
        imp = sorted(zip(columns(), w[1:]), key=lambda t: -abs(t[1]))[:12]
        res["top"] = [dict(feature=f, weight=float(x)) for f, x in imp]
        out["setup_" + side] = res
    return out


def score_setup(model, df, side):
    """Chance of the table's goal from the setup-day model, and the tag ('very_strong', 'strong' or None) where that tier passed."""
    m = model.get("setup_" + side)
    if not m:
        return None, None
    p = float(SM.predict(design(raw(df), m["mean"], m["std"]), np.array(m["coef"]))[0])
    tag = None
    for name, _ in TIERS:
        t = m["tiers"].get(name) or {}
        if t.get("passed") and p >= t["threshold"]:
            tag = name
            break
    return p, tag
