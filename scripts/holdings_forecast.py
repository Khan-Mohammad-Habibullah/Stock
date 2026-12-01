#!/usr/bin/env python3
"""Month-by-month price forecast for the two holdings tables (Rise setups / Fall patterns in your holdings). New module; it only reads setups_lib.

For each horizon h = 21, 42, ..., 126 trading days after the latest close:
  * target: the log change of the close over h days, divided by the stock's volatility over that span (60-day realised volatility x sqrt(h/252));
  * model (variant B, the one used): ridge regression of how much better or worse than the other stocks on the same day the stock did
    (the scaled change minus that day's average), on what is known on the day (the twelve setups and six fall rules, daily range, distance from
    the 52-week high, RSI, distance from the 50- and 200-day averages, slope of the 50-day, volume, the market washout reading, the last 1, 3
    and 6 months' change, the volatility itself and the market; not size, which is today's rank and would look ahead), fitted on days whose h-day outcome was known before SPLIT (build years);
  * forecast: the no-signal range (25th, 50th and 75th percentiles of the scaled change on the build years, which holds about half of the
    outcomes) shifted by the model's tilt for this stock; the market's own swings are not forecast;
  * variant A (first attempt, kept only for the record): the same inputs predicting the whole change with the model's own error spread.
    It did worse than the no-signal forecast on the check years at every horizon, so B was tried after seeing that result, which makes
    B's check less independent;
  * check: on the days from SPLIT (check years), unchanged, against a no-signal forecast (the same volatility scaling with the build years'
    average drift and spread). Pinball (quantile) loss over the three percentiles; B is used for a horizon only if it is lower.
"""
import numpy as np
import pandas as pd

import setups_lib as SL
import tv_rating as TR

H = [21 * m for m in range(1, 7)]
Q = [0.25, 0.5, 0.75]
RIDGE = 50.0
STEP = 5                     # every 5th trading day per stock (neighbouring days share almost the same future)
MARKETS = ["USA", "Sweden", "Denmark", "Germany", "Finland", "Norway", "Canada"]
NUM = ["atr", "from52h", "rsi", "vs50", "vs200", "slope50", "lvr", "breadth", "r21", "r63", "r126", "lvol", "vratio"]
TV_MIN_GAIN = 0.001          # variant C must cut the check loss by 0.1% more than the best of the others
NUM_TV = ["tv_ma", "tv_osc"]   # TradingView's moving-average and oscillator ratings (tv_rating.py); used only where they make the check better (variant C)


def add_inputs(df):
    """Adds the forecast inputs that setups_lib does not already compute (past data only), and the h-day outcomes."""
    c = df.c.astype(float)
    lr = np.log(c).diff()
    df["rv60"] = lr.rolling(60).std() * np.sqrt(252)
    df["sigma"] = df.rv60.clip(0.10, 1.50)
    for n in (21, 63, 126):
        df["r%d" % n] = np.log(c / c.shift(n))
    if {"h", "l", "v"} <= set(df.columns):
        R = TR.ratings(df)
        df["tv_ma"], df["tv_osc"] = R.tv_ma.values, R.tv_osc.values
    lc = np.log(c.values)
    for h in H:
        y = np.full(len(c), np.nan)
        if len(c) > h:
            y[:-h] = lc[h:] - lc[:-h]
        df["y%d" % h] = y
        end = df.date.shift(-h)
        df["end%d" % h] = end
    return df


def numeric(df):
    g = lambda col: pd.to_numeric(df[col], errors="coerce") if col in df else pd.Series(np.nan, index=df.index)
    out = {
        "atr": g("atr").clip(0, 0.25), "from52h": g("from52h").clip(-1, 0), "rsi": g("rsi") / 100, "vs50": g("vs50").clip(-0.5, 0.5),
        "vs200": g("vs200").clip(-0.9, 1.5), "slope50": g("slope50").clip(-0.3, 0.3), "lvr": np.log(g("vr").clip(0.05, 20)), "breadth": g("breadth"),
        "r21": g("r21").clip(-1, 1), "r63": g("r63").clip(-1.5, 1.5), "r126": g("r126").clip(-2, 2), "lvol": np.log(g("sigma")),
        "vratio": (g("rv20") / g("rv60")).clip(0.2, 5),
        "tv_ma": g("tv_ma").clip(-1, 1), "tv_osc": g("tv_osc").clip(-1, 1),
    }
    return out


def flag_cols(fall_order):
    return list(SL.ORDER) + list(fall_order)


def design(df, fall_order, mean=None, std=None, tv=False):
    num = numeric(df)
    cols = NUM + (NUM_TV if tv else [])
    N = np.column_stack([np.asarray(num[c], float) for c in cols])
    fill = np.array([0, -0.3, 0.5, 0, 0, 0, 0, 0.5, 0, 0, 0, np.log(0.3), 1.0] + ([0.0, 0.0] if tv else []))
    N = np.where(np.isnan(N), fill[None, :], N)
    if mean is None:
        mean, std = N.mean(axis=0), N.std(axis=0)
        std[std == 0] = 1.0
    Z = (N - mean) / std
    F = np.column_stack([df[k].fillna(False).astype(float).values if k in df else np.zeros(len(df)) for k in flag_cols(fall_order)])
    mk = df["market"].values
    M = np.column_stack([(mk == m).astype(float) for m in MARKETS])
    # no size input: "large" is today's rank, and companies that are large today are mostly the ones that rose, so it would look ahead
    return np.column_stack([np.ones(len(df)), Z, F, M]), mean, std


def names(fall_order, tv=False):
    return ["intercept"] + NUM + (NUM_TV if tv else []) + ["flag:" + k for k in flag_cols(fall_order)] + ["market:" + m for m in MARKETS]


def pinball(y, q, p):
    d = y - q
    return float(np.mean(np.maximum(p * d, (p - 1) * d)))


def fit_and_check(A, fall_order, cut):
    """A: stock-days (sampled) with features, flags, market, large, sigma and the y/end columns. Returns the 'forecast' block."""
    out = dict(horizons=H, quantiles=Q, ridge=RIDGE, step=STEP, features=names(fall_order), features_tv=names(fall_order, True), cut=str(pd.Timestamp(cut).date()), h={})
    X_all, mean, std = design(A, fall_order)
    out.update(mean=[float(x) for x in mean], std=[float(x) for x in std])
    has_tv = all(c in A for c in NUM_TV)
    if has_tv:
        XC_all, mean_c, std_c = design(A, fall_order, tv=True)
        out.update(mean_tv=[float(x) for x in mean_c], std_tv=[float(x) for x in std_c])
        penC = np.full(XC_all.shape[1], RIDGE)
        penC[0] = 0.0
    pen = np.full(X_all.shape[1], RIDGE)
    pen[0] = 0.0
    for h in H:
        y = A["y%d" % h].values
        sc = A["sigma"].values * np.sqrt(h / 252)
        ok = ~np.isnan(y) & ~np.isnan(sc)
        tr = ok & (A["end%d" % h] < cut).values              # outcome known before the check years began
        te = ok & (A.date >= cut).values
        z = np.where(ok, y / np.where(ok, sc, 1), np.nan)
        Xt, zt = X_all[tr], z[tr]
        # variant B: relative to the same day's average of all stocks (the market's own swings are not forecast)
        dmean = pd.Series(zt).groupby(A.date.values[tr]).transform("mean").values
        wB = np.linalg.solve(Xt.T @ Xt + np.diag(pen), Xt.T @ (zt - dmean))
        w = np.linalg.solve(Xt.T @ Xt + np.diag(pen), Xt.T @ zt)
        res = zt - Xt @ w
        rq = [float(np.quantile(res, p)) for p in Q]
        bq = [float(np.quantile(zt, p)) for p in Q]
        zh = X_all[te] @ w
        yte, ste = y[te], sc[te]
        lm = np.mean([pinball(yte, ste * (zh + rq[i]), p) for i, p in enumerate(Q)])
        lb = np.mean([pinball(yte, ste * bq[i], p) for i, p in enumerate(Q)])
        cov_m = float(np.mean((yte >= ste * (zh + rq[0])) & (yte <= ste * (zh + rq[2]))))
        cov_b = float(np.mean((yte >= ste * bq[0]) & (yte <= ste * bq[2])))
        # direction: how often the model's median and the outcome were on the same side of the no-signal median
        dm = float(np.mean(np.sign(zh + rq[1] - bq[1]) == np.sign(yte / ste - bq[1])))
        tB = X_all[te] @ wB
        tB = tB - np.mean(X_all[tr] @ wB)        # a tilt around zero on the build years
        lB = np.mean([pinball(yte, ste * (bq[i] + tB), p) for i, p in enumerate(Q)])
        cov_B = float(np.mean((yte >= ste * (bq[0] + tB)) & (yte <= ste * (bq[2] + tB))))
        dB = float(np.mean(np.sign(tB) == np.sign(yte / ste - bq[1])))
        rec = dict(coef=[float(x) for x in w], resid_q=rq, base_q=bq, n_build=int(tr.sum()), n_check=int(te.sum()),
                   loss_model=float(lm), loss_base=float(lb), gain=float(1 - lm / lb), cover_model=cov_m, cover_base=cov_b, side_right=dm,
                   use_A=bool(lm < lb), coefB=[float(x) for x in wB], tilt_mean=float(np.mean(X_all[tr] @ wB)), loss_B=float(lB), gain_B=float(1 - lB / lb),
                   cover_B=cov_B, side_right_B=dB)
        losses = {"none": lb, "B": lB}
        if has_tv:
            # variant C: B plus TradingView's two ratings
            XCt = XC_all[tr]
            wC = np.linalg.solve(XCt.T @ XCt + np.diag(penC), XCt.T @ (zt - dmean))
            mC = float(np.mean(XCt @ wC))
            tC = XC_all[te] @ wC - mC
            lC = np.mean([pinball(yte, ste * (bq[i] + tC), p) for i, p in enumerate(Q)])
            rec.update(coefC=[float(x) for x in wC], tilt_mean_C=mC, loss_C=float(lC), gain_C=float(1 - lC / lb),
                       cover_C=float(np.mean((yte >= ste * (bq[0] + tC)) & (yte <= ste * (bq[2] + tC)))),
                       side_right_C=float(np.mean(np.sign(tC) == np.sign(yte / ste - bq[1]))),
                       tv_weight=[float(x) for x in wC[1 + len(NUM):1 + len(NUM) + len(NUM_TV)]])
            losses["C"] = lC
        # the same with a drift that does NOT grow with the stock's volatility ("_abs"): the middle is the build years' median h-day change
        # of all stocks, and only the spread around it is scaled by the stock's volatility (in the older data the most volatile stocks did
        # not gain more than calm ones, so a drift in volatility units overstates the volatile stocks' middle forecast)
        m_abs = float(np.median(y[tr]))
        bqc = [b - bq[1] for b in bq]
        lna = np.mean([pinball(yte, ste * bqc[i] + m_abs, p) for i, p in enumerate(Q)])
        lBa = np.mean([pinball(yte, ste * (bqc[i] + tB) + m_abs, p) for i, p in enumerate(Q)])
        rec.update(m_abs=m_abs, loss_none_abs=float(lna), loss_B_abs=float(lBa), gain_none_abs=float(1 - lna / lb), gain_B_abs=float(1 - lBa / lb),
                   cover_B_abs=float(np.mean((yte >= ste * (bqc[0] + tB) + m_abs) & (yte <= ste * (bqc[2] + tB) + m_abs))),
                   side_right_B_abs=float(np.mean(np.sign(m_abs / ste + tB - bq[1]) == np.sign(yte / ste - bq[1]))))
        rec.update(_cand={"none": lb, "B": lB, "none_abs": lna, "B_abs": lBa, **({"C": lC} if "C" in losses else {})},
                   _side={"B": dB, "C": rec.get("side_right_C"), "B_abs": rec["side_right_B_abs"]},
                   _cov={"none": cov_b, "B": cov_B, "C": rec.get("cover_C"), "B_abs": rec["cover_B_abs"]})
        out["h"][str(h)] = rec
    # one drift for every horizon (mixing them would bend the month-by-month path): the volatility-scaled drift unless the other one
    # has a lower check loss summed over the six horizons by at least TV_MIN_GAIN (a tie keeps the original)
    tot_vol = sum(min(r["_cand"]["none"], r["_cand"]["B"]) for r in out["h"].values())
    tot_abs = sum(min(r["_cand"]["none_abs"], r["_cand"]["B_abs"]) for r in out["h"].values())
    fam_abs = tot_abs < tot_vol * (1 - TV_MIN_GAIN)
    out["drift"] = dict(kind="same for every stock" if fam_abs else "scaled with volatility", loss_vol=float(tot_vol), loss_abs=float(tot_abs))
    for r in out["h"].values():
        c = r.pop("_cand"); sd = r.pop("_side"); cv = r.pop("_cov")
        fam = ("none_abs", "B_abs") if fam_abs else ("none", "B")
        kind = min(fam, key=lambda k: c[k])
        # TradingView's ratings (C, volatility-scaled drift) only if they cut the loss by at least TV_MIN_GAIN more (a tie keeps the simpler model)
        if not fam_abs and "C" in c and c["C"] < c[kind] * (1 - TV_MIN_GAIN):
            kind = "C"
        r.update(kind=kind, use=kind not in ("none", "none_abs"), loss_chosen=float(c[kind]), gain_chosen=float(1 - c[kind] / c["none"]),
                 side_right_chosen=sd.get(kind), cover_chosen=cv.get(kind))
    return out


def forecast(fc, row_df, fall_order):
    """row_df: a one-row DataFrame with the inputs of the latest close. Returns per horizon [q25, q50, q75] log changes and the kind used."""
    X, _, _ = design(row_df, fall_order, np.array(fc["mean"]), np.array(fc["std"]))
    XCr = design(row_df, fall_order, np.array(fc["mean_tv"]), np.array(fc["std_tv"]), tv=True)[0] if "mean_tv" in fc else None
    sig = float(row_df["sigma"].iloc[0])
    out = []
    for h in H:
        m = fc["h"][str(h)]
        sc = sig * np.sqrt(h / 252)
        base = [sc * b for b in m["base_q"]]
        kind = m.get("kind", "B" if m["use"] else "none")
        if kind == "C" and XCr is not None:
            tilt = float(XCr[0] @ np.array(m["coefC"])) - m["tilt_mean_C"]
        elif kind in ("B", "C", "B_abs"):
            tilt = float(X[0] @ np.array(m["coefB"])) - m["tilt_mean"]
        else:
            tilt = None
        if kind.endswith("_abs"):    # drift independent of volatility, spread scaled by it
            b1 = m["base_q"][1]
            base = [sc * (b - b1) + m["m_abs"] for b in m["base_q"]]
            q = [sc * (b - b1 + (tilt or 0.0)) + m["m_abs"] for b in m["base_q"]]
        else:
            q = [sc * (b + tilt) for b in m["base_q"]] if tilt is not None else base
        out.append(dict(q=[round(x, 4) for x in q], base=[round(x, 4) for x in base], kind="model" if tilt is not None else "no_signal", variant=kind))
    return out
