#!/usr/bin/env python3
"""Gold forecast study -> data/gold_study.json (run on the first day of each month by .github/workflows/gold.yml).

Which way, and how far, is gold likely to move over the next trading day, week, month, 12 months, 3, 5 and 10 years?
Every candidate method is tested walk-forward: each past forecast is made with only the data that was available on its own date
(models are refitted on every date, on the pairs whose outcome was already known). A method is chosen on one period and must also
do better than the plain average drift on the later period it had not been chosen on; otherwise the average drift is used.

  Middle (the most likely change):  the baseline is gold's average monthly change since August 1971, scaled to the period (the
                                    same for every horizon); candidates: no change · the average of the horizon's own past changes since
                                    2000 · the baseline plus a tilt from one reading, slope fitted on past data: recent returns (1 day to 12 months), 12-1 month momentum and its sign, distance from the 50-
                                    and 200-day averages and from the 52-week high, RSI, TradingView's technical rating recomputed from
                                    daily bars (moving averages, oscillators, summary), the same calendar month in past years; for 3, 5
                                    and 10 years also gold's price after inflation against its average since 1971, and the last 5 years.
  Spread (the likely ranges):       recent volatility (EWMA, 3 months, 1 year), all-history volatility and a blend, scaled to the
                                    horizon, with the shape of past forecast errors (gold's moves have fat tails) instead of a bell curve.

Daily prices: COMEX gold futures since 2000 (data/gold_history.json). Long horizons: gold's monthly average price since August 1971
(the end of the dollar's gold convertibility) and US consumer prices. The study uses data up to the end of the previous month.
"""
import bisect
import datetime
import json
import math
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tv_rating as TV  # noqa: E402
import setups_lib as SL  # noqa: E402
import holdings_falls as HF  # noqa: E402

HIST = os.path.join(HERE, "..", "data", "gold_history.json")
OUT = os.path.join(HERE, "..", "data", "gold_study.json")
TAUS = (0.10, 0.25, 0.50, 0.75, 0.90)
CHOOSE = ("2006-01-01", "2015-12-31")      # daily-based horizons: methods are chosen on these origins ...
CONFIRM_FROM = "2016-01-01"                # ... and must also beat the drift on these
LONG_CHOOSE = ("1990-01", "2004-12")       # 3, 5 and 10 years (monthly series)
LONG_CONFIRM_FROM = "2005-01"
SINCE = "1971-08"                          # long series start: the dollar stopped being convertible into gold on 15 Aug 1971
HORIZONS = [  # key, label, kind, size
    ("day", "Next trading day", "daily", 1),
    ("week", "This week", "daily", "W"),
    ("month", "This month", "daily", "M"),
    ("year", "Next 12 months", "daily", "Y"),
    ("y3", "3 years", "monthly", 36),
    ("y5", "5 years", "monthly", 60),
    ("y10", "10 years", "monthly", 120),
]


# ------------------------------------------------------------------ data
def load(cutoff=None):
    h = json.load(open(HIST))
    d = pd.DataFrame(h["daily"], columns=["date", "o", "h", "l", "c", "v"])
    d["date"] = pd.to_datetime(d["date"])
    d = d.set_index("date").astype(float)
    d = d[d.index.dayofweek < 5]          # a few stray weekend rows in the futures series
    # gold trades through the night: a bar dated today is still open until the session ends (22:00 UTC; 21:00 in summer)
    now = datetime.datetime.now(datetime.timezone.utc)
    last_done = now.date() if now.hour >= 22 else now.date() - datetime.timedelta(days=1)
    d = d[d.index <= pd.Timestamp(last_done)]
    m = pd.Series({pd.Period(k, "M"): v for k, v in h["monthly"]}).sort_index()
    cpi = pd.Series({pd.Period(k, "M"): v for k, v in h["cpi"]}).sort_index()
    fx = pd.Series({pd.Timestamp(k): v for k, v in h.get("usdsek", [])}).sort_index()
    if cutoff is not None:
        d = d[d.index <= pd.Timestamp(cutoff)]
        m = m[m.index <= pd.Period(cutoff, "M")]
    return d, m, cpi, fx, h


def month_end_cutoff(today=None):
    today = today or datetime.date.today()
    return today.replace(day=1) - datetime.timedelta(days=1)


# ------------------------------------------------------------------ features on daily bars
def rsi(c, n=14):
    dlt = c.diff()
    up = dlt.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-dlt.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def daily_features(d):
    c = d.c
    lc = np.log(c)
    r = lc.diff()
    F = pd.DataFrame(index=d.index)
    F["r1"] = r
    F["r5"] = lc - lc.shift(5)
    F["r21"] = lc - lc.shift(21)
    F["r63"] = lc - lc.shift(63)
    F["r126"] = lc - lc.shift(126)
    F["r252"] = lc - lc.shift(252)
    F["m12_1"] = lc.shift(21) - lc.shift(252)
    F["sgn12"] = np.sign(F["r252"])
    F["ma50"] = lc - np.log(c.rolling(50).mean())
    F["ma200"] = lc - np.log(c.rolling(200).mean())
    F["hi252"] = lc - np.log(c.rolling(252).max())
    F["rsi"] = (rsi(c) - 50) / 50
    tv = TV.ratings(d)
    F["tv_all"], F["tv_ma"], F["tv_osc"] = tv.tv_all, tv.tv_ma, tv.tv_osc
    # volatility of daily log returns, per day
    F["v_ewma"] = np.sqrt((r ** 2).ewm(alpha=0.06, adjust=False).mean())
    F["v63"] = r.rolling(63).std()
    F["v252"] = r.rolling(252).std()
    F["v_all"] = r.expanding(252).std()
    F["v_blend"] = np.sqrt(0.5 * F.v_ewma ** 2 + 0.5 * F.v_all ** 2)
    return F


def gold_setups(d):
    """The board's twelve rise setups and six fall rules (Strategy and My holdings tabs) run on gold's daily bars, unchanged.
    The two market-washout setups and the washout fall rule need a market's breadth and never fire for gold."""
    b = {"t": d.index.values.astype("datetime64[D]").astype(np.int64), "o": d.o.values, "h": d.h.values, "l": d.l.values,
         "c": d.c.values, "v": d.v.values}
    G = SL.features("GOLD", b)
    G["breadth"] = np.nan
    G["wash"] = False
    G = SL.apply_rules(G)
    G = HF.apply_fall_rules(G)
    G.index = d.index
    return G


RISE_KEYS = list(SL.ORDER)
FALL_KEYS = list(HF.FALL_ORDER)


def add_setup_features(F, G):
    any_r = G[RISE_KEYS].any(axis=1).astype(float)
    any_f = G[FALL_KEYS].any(axis=1).astype(float)
    F["s_rise"] = any_r                                          # a rise setup on the day
    F["s_fall"] = any_f                                          # a fall rule on the day
    F["s_net"] = any_r - any_f
    F["s5_rise"] = any_r.rolling(5).max()                        # ... in the last 5 sessions
    F["s5_fall"] = any_f.rolling(5).max()
    F["s5_net"] = F.s5_rise - F.s5_fall
    for k in RISE_KEYS + FALL_KEYS:
        F["s5_" + k] = G[k].astype(float).rolling(5).max()
    return F


FEATURES_D = ["r1", "r5", "r21", "r63", "r126", "r252", "m12_1", "sgn12", "ma50", "ma200", "hi252", "rsi", "tv_all", "tv_ma", "tv_osc",
              "s_rise", "s_fall", "s_net", "s5_rise", "s5_fall", "s5_net"] + ["s5_" + k for k in RISE_KEYS + FALL_KEYS]
VOLS = ["v_ewma", "v63", "v252", "v_all", "v_blend"]


def origins_daily(idx, size):
    """Positions of the origin and target of each period in a daily index: size 1 = next day, W = week, M = month, Y = 12 months."""
    n = len(idx)
    if size == 1:
        o = np.arange(n - 1)
        return o, o + 1
    if size in ("W", "M"):
        key = idx.to_period(size)
        last = np.flatnonzero(key[1:] != key[:-1])          # last trading day of each period (but the final one)
        return last[:-1], last[1:]
    if size == "Y":
        key = idx.to_period("M")
        last = np.flatnonzero(key[1:] != key[:-1])
        return last[:-12], last[12:]
    raise ValueError(size)


# ------------------------------------------------------------------ walk-forward machinery
def walk(o_dates, t_dates, y, X, base=None):
    """Expanding fits for each origin with the pairs whose target date is not after it.
    Returns per origin: the average of the changes seen so far ("drift_same", for this horizon's own past periods) and, for each
    feature, the baseline drift plus a tilt: slope x (reading - its average so far), the slope fitted on the past pairs."""
    order = np.argsort(t_dates, kind="stable")
    ts = t_dates[order]
    ys = y[order]
    out = {"drift": np.full(len(y), np.nan)}
    if base is None:
        base = None
    cs1 = np.concatenate([[0], np.cumsum(np.ones_like(ys))])
    csy = np.concatenate([[0], np.cumsum(ys)])
    k_at = np.searchsorted(ts, o_dates, side="right")         # usable pairs at each origin
    with np.errstate(invalid="ignore", divide="ignore"):
        out["drift"] = np.where(k_at > 0, csy[k_at] / np.maximum(cs1[k_at], 1), np.nan)
    for f, x in X.items():
        xs = x[order]
        ok = np.isfinite(xs) & np.isfinite(ys)
        xo, yo = np.where(ok, xs, 0.0), np.where(ok, ys, 0.0)
        c1 = np.concatenate([[0], np.cumsum(ok.astype(float))])
        cx = np.concatenate([[0], np.cumsum(xo)])
        cy = np.concatenate([[0], np.cumsum(yo)])
        cxx = np.concatenate([[0], np.cumsum(xo * xo)])
        cxy = np.concatenate([[0], np.cumsum(xo * yo)])
        n_, sx, sy, sxx, sxy = c1[k_at], cx[k_at], cy[k_at], cxx[k_at], cxy[k_at]
        with np.errstate(invalid="ignore", divide="ignore"):
            den = n_ * sxx - sx * sx
            b = np.where(den > 1e-12 * np.maximum(n_, 1) ** 2, (n_ * sxy - sx * sy) / np.where(den == 0, 1, den), np.nan)
            xbar = sx / n_
            lvl = base if base is not None else out["drift"]
            pred = lvl + b * (x - xbar)
        pred = np.where(np.isfinite(b), pred, lvl)                # nothing to fit yet: the baseline
        pred[(n_ < 40) | ~np.isfinite(x)] = np.nan
        out[f] = pred
    return out


def score(y, pred, base, mask):
    ok = mask & np.isfinite(pred) & np.isfinite(base) & np.isfinite(y)
    if ok.sum() < 20:
        return None
    e, e0 = y[ok] - pred[ok], y[ok] - base[ok]
    r2 = 1 - (e ** 2).sum() / (e0 ** 2).sum()
    tilt = pred[ok] - base[ok]
    side = np.mean(np.sign(tilt[tilt != 0]) == np.sign((y[ok] - base[ok])[tilt != 0])) if (tilt != 0).any() else None
    hit = np.mean(np.sign(pred[ok]) == np.sign(y[ok]))
    return {"n": int(ok.sum()), "r2": float(r2), "side": None if side is None else float(side), "hit": float(hit),
            "up": float(np.mean(y[ok] > 0)), "mae": float(np.mean(np.abs(e))), "mae0": float(np.mean(np.abs(e0)))}


def choose_middle(y, preds, m_choose, m_confirm):
    """Best method on the choosing period; kept only if it also beats the drift there and on the confirming period."""
    base = preds["drift"]
    table = {}
    for k, p in preds.items():
        table[k] = {"choose": score(y, p, base, m_choose), "confirm": score(y, p, base, m_confirm)}
    best, best_r2 = "drift", 0.0
    for k, s in table.items():
        if k == "drift" or not s["choose"] or not s["confirm"]:
            continue
        if s["choose"]["r2"] > best_r2:
            best, best_r2 = k, s["choose"]["r2"]
    confirmed = best != "drift" and table[best]["confirm"]["r2"] > 0 and (table[best]["confirm"]["side"] or 0) > 0.5
    return (best if confirmed else "drift"), best, table


def spread_walk(o_dates, t_dates, y, mid, sig, warm=60, shape="errors"):
    """Quantile forecasts: from the shape of earlier standardised errors (only errors whose outcome was known), or a bell curve."""
    z = (y - mid) / sig
    order = np.argsort(t_dates, kind="stable")
    seen = []          # sorted z of resolved pairs
    j = 0
    Q = np.full((len(y), len(TAUS)), np.nan)
    P = np.full(len(y), np.nan)
    norm_q = np.array([-1.2816, -0.6745, 0.0, 0.6745, 1.2816])
    for i in np.argsort(o_dates, kind="stable"):
        while j < len(order) and t_dates[order[j]] <= o_dates[i]:
            zz = z[order[j]]
            if np.isfinite(zz):
                bisect.insort(seen, float(zz))
            j += 1
        if not (np.isfinite(mid[i]) and np.isfinite(sig[i])):
            continue
        if len(seen) < warm or shape == "normal":
            zq = norm_q
            pz = 0.5 * math.erfc((-mid[i] / sig[i]) / math.sqrt(2))
        else:
            a = np.array(seen)
            zq = np.quantile(a, TAUS)
            pz = 1 - bisect.bisect_left(seen, -mid[i] / sig[i]) / len(seen)
        Q[i] = mid[i] + sig[i] * zq
        P[i] = pz
    return Q, P


def pinball(y, Q, mask):
    ok = mask & np.isfinite(y) & np.isfinite(Q).all(axis=1)
    if ok.sum() < 20:
        return None
    L = 0.0
    for k, t in enumerate(TAUS):
        e = y[ok] - Q[ok, k]
        L += np.mean(np.maximum(t * e, (t - 1) * e))
    cov50 = np.mean((y[ok] >= Q[ok, 1]) & (y[ok] <= Q[ok, 3]))
    cov80 = np.mean((y[ok] >= Q[ok, 0]) & (y[ok] <= Q[ok, 4]))
    return {"n": int(ok.sum()), "loss": float(L / len(TAUS)), "in50": float(cov50), "in80": float(cov80)}


def brier(y, P, mask):
    ok = mask & np.isfinite(y) & np.isfinite(P)
    if ok.sum() < 20:
        return None
    u = (y[ok] > 0).astype(float)
    b = np.mean((P[ok] - u) ** 2)
    b0 = np.mean((np.mean(u) - u) ** 2)
    return {"brier": float(b), "brier_base": float(b0)}


# ------------------------------------------------------------------ one daily-based horizon
def study_daily(d, F, key, size):
    idx = d.index
    o, t = origins_daily(idx, size)
    lc = np.log(d.c.values)
    y = lc[t] - lc[o]
    days = (t - o).astype(float)                          # trading days in the period
    od, td = idx[o].values.astype("datetime64[D]").astype(np.int64), idx[t].values.astype("datetime64[D]").astype(np.int64)
    X = {f: F[f].values[o] for f in FEATURES_D}
    if size == "M":                                       # the same calendar month in earlier years (its average change)
        mon = idx[t].month.values
        seas = np.full(len(y), np.nan)
        for i in range(len(y)):
            prev = (mon == mon[i]) & (td <= od[i])
            if prev.sum() >= 5:
                seas[i] = y[prev].mean()
        X["season"] = seas
    # the baseline: gold's average monthly change since August 1971 (complete months before the origin's month), scaled to the period
    mm = LONG["mean_by_month"]
    per = idx[o].to_period("M") - 1
    base = np.array([mm.get(p_, np.nan) for p_ in per]) * (days / 21.0)
    preds = walk(od, td, y, X, base)
    preds["drift_same"] = preds.pop("drift")              # the average of this horizon's own past changes since 2000: a candidate
    preds["drift"] = base
    preds["zero"] = np.zeros(len(y))
    odt = idx[o]
    m_choose = (odt >= CHOOSE[0]) & (odt <= CHOOSE[1])
    m_confirm = odt >= CONFIRM_FROM
    chosen, best, table = choose_middle(y, preds, m_choose, m_confirm)
    mid = preds[chosen]
    # spread: volatility per day x sqrt(days in the period), with the shape of past errors
    sp = {}
    for v in VOLS:
        sig = F[v].values[o] * np.sqrt(days)
        for shape in ("errors", "normal"):
            Q, P = spread_walk(od, td, y, mid, sig, shape=shape)
            sp[v + "/" + shape] = {"choose": pinball(y, Q, m_choose), "confirm": pinball(y, Q, m_confirm), "Q": Q, "P": P}
    vbest = min((v for v in sp if sp[v]["choose"]), key=lambda v: sp[v]["choose"]["loss"])
    Q, P = sp[vbest]["Q"], sp[vbest]["P"]
    z = (y - mid) / (F[vbest.split("/")[0]].values[o] * np.sqrt(days))
    zr = z[np.isfinite(z)]
    res = {
        "key": key, "origins": int(len(y)), "first": str(odt[0].date()), "last": str(odt[-1].date()),
        "middle": chosen, "best_on_choose": best,
        "middle_table": {k: v for k, v in table.items()},
        "spread": vbest,
        "spread_table": {v: {"choose": sp[v]["choose"], "confirm": sp[v]["confirm"]} for v in sp},
        "check": {"choose": {"middle": table[chosen]["choose"], "ranges": pinball(y, Q, m_choose), "chance": brier(y, P, m_choose)},
                  "confirm": {"middle": table[chosen]["confirm"], "ranges": pinball(y, Q, m_confirm), "chance": brier(y, P, m_confirm)}},
        "z": [float(x) for x in np.quantile(zr, TAUS)],
        "z_sorted": [round(float(x), 4) for x in np.sort(zr)[:: max(1, len(zr) // 400)]],
        "days_avg": float(np.mean(days)),
    }
    # the record of every walk-forward forecast (for the page's track record and charts)
    rec = []
    for i in range(len(y)):
        if not (np.isfinite(Q[i]).all() and odt[i] >= pd.Timestamp(CHOOSE[0])):
            continue
        rec.append([str(odt[i].date()), str(idx[t[i]].date()), round(float(mid[i]), 5), [round(float(q), 5) for q in Q[i]], round(float(P[i]), 3), round(float(y[i]), 5)])
    res["record"] = rec
    return res


# ------------------------------------------------------------------ long horizons (monthly series since 1971)
def long_frame(m, cpi):
    s = m[m.index >= pd.Period(SINCE, "M")]
    lp = np.log(s)
    cp = cpi.reindex(s.index).ffill()
    real = lp - np.log(cp)
    F = pd.DataFrame(index=s.index)
    F["lp"] = lp
    F["r12"] = lp - lp.shift(12)
    F["r60"] = lp - lp.shift(60)
    F["value"] = real - real.expanding(60).mean()         # real price against its average so far (needs 5 years)
    r = lp.diff()
    # monthly averages smooth the month-to-month changes: their variance is about 2/3 of the month-end variance (Working, 1960)
    F["v_all"] = r.expanding(60).std() * math.sqrt(1.5)
    F["v60"] = r.rolling(60).std() * math.sqrt(1.5)
    F["mu"] = r.expanding(60).mean()                        # average monthly change since 1971
    infl = np.log(cp).diff(120) / 120                     # last 10 years' inflation per month
    F["infl"] = infl
    return F


def study_long(m, cpi, key, months):
    F = long_frame(m, cpi)
    idx = F.index
    lp = F.lp.values
    o = np.arange(0, len(idx) - months)
    t = o + months
    y = lp[t] - lp[o]
    od, td = o.astype(np.int64), t.astype(np.int64)        # month numbers
    X = {f: F[f].values[o] for f in ("r12", "r60", "value")}
    base = F["mu"].values[o] * months                       # average monthly change since 1971 x months ahead
    preds = walk(od, td, y, X, base)
    # the average of past h-month changes rests on a handful of independent periods: kept only as a candidate
    preds["drift_same"] = preds.pop("drift")
    preds["drift"] = base
    preds["zero"] = np.zeros(len(y))
    preds["inflation"] = F["infl"].values[o] * months       # keeps its purchasing power: the last 10 years' inflation x months ahead
    odt = idx[o]
    m_choose = (odt >= pd.Period(LONG_CHOOSE[0], "M")) & (odt <= pd.Period(LONG_CHOOSE[1], "M"))
    m_confirm = odt >= pd.Period(LONG_CONFIRM_FROM, "M")
    chosen, best, table = choose_middle(y, preds, m_choose, m_confirm)
    mid = preds[chosen]
    sp = {}
    for v in ("v_all", "v60"):
        sig = F[v].values[o] * np.sqrt(months)
        for shape in ("errors", "normal"):
            Q, P = spread_walk(od, td, y, mid, sig, warm=120, shape=shape)
            sp[v + "/" + shape] = {"choose": pinball(y, Q, m_choose), "confirm": pinball(y, Q, m_confirm), "Q": Q, "P": P}
    ok = [v for v in sp if sp[v]["choose"]]
    vbest = min(ok, key=lambda v: sp[v]["choose"]["loss"]) if ok else "v_all/normal"
    Q, P = sp[vbest]["Q"], sp[vbest]["P"]
    z = (y - mid) / (F[vbest.split("/")[0]].values[o] * np.sqrt(months))
    zr = z[np.isfinite(z)]
    return {
        "key": key, "origins": int(len(y)), "first": str(odt[0]), "last": str(odt[-1]), "independent": round(len(y) / months, 1),
        "middle": chosen, "best_on_choose": best, "middle_table": table, "spread": vbest,
        "spread_table": {v: {"choose": sp[v]["choose"], "confirm": sp[v]["confirm"]} for v in sp},
        "check": {"choose": {"middle": table[chosen]["choose"], "ranges": pinball(y, Q, m_choose), "chance": brier(y, P, m_choose)},
                  "confirm": {"middle": table[chosen]["confirm"], "ranges": pinball(y, Q, m_confirm), "chance": brier(y, P, m_confirm)}},
        "z": [float(x) for x in np.quantile(zr, TAUS)] if len(zr) else None,
        "z_sorted": [round(float(x), 4) for x in np.sort(zr)[:: max(1, len(zr) // 400)]],
        "record": [[str(odt[i]), str(idx[t[i]]), round(float(mid[i]), 5), [round(float(q), 5) for q in Q[i]], round(float(P[i]), 3), round(float(y[i]), 5)]
                   for i in range(len(y)) if np.isfinite(Q[i]).all() and odt[i] >= pd.Period(LONG_CHOOSE[0], "M")],
    }


# ------------------------------------------------------------------ the forecast for a new origin (used by scripts/gold.py)
def fit_now(y, x, o_date, t_dates):
    use = t_dates <= o_date
    if x is None:
        return float(np.mean(y[use]))
    ok = use & np.isfinite(x) & np.isfinite(y)
    b, a = np.polyfit(x[ok], y[ok], 1)
    return a, b


def setup_table(d, G):
    """For each setup and fall rule on gold: cases since 2001 (one per 21 sessions), what followed, and gold's own rates on any day."""
    c = d.c.values
    n = len(c)
    lc = np.log(c)
    def fwd(k):
        out = np.full(n, np.nan)
        out[:n - k] = lc[k:] - lc[:n - k]
        return out
    def fmax(k):
        s_ = pd.Series(c[::-1]).shift(1).rolling(k, min_periods=k).max().values[::-1]
        return s_ / c - 1
    def fmin(k):
        s_ = pd.Series(c[::-1]).shift(1).rolling(k, min_periods=k).min().values[::-1]
        return s_ / c - 1
    R5, R21, R63 = fwd(5), fwd(21), fwd(63)
    MX21, MN21, MX42, MN42 = fmax(21), fmin(21), fmax(42), fmin(42)
    start = np.searchsorted(d.index.values, np.datetime64("2001-06-01"))
    def stats(idx):
        idx = np.array(idx, dtype=int)
        ok = idx[np.isfinite(R21[idx])] if len(idx) else idx
        if len(ok) == 0:
            return {"n": 0}
        f = lambda a: round(float(np.nanmean(a[ok])), 5)
        g = lambda a, thr, up: round(float(np.nanmean((a[ok] >= thr) if up else (a[ok] <= thr))), 3)
        return {"n": int(len(ok)), "r5": f(R5), "r21": f(R21), "r63": f(R63), "up21": round(float(np.mean(R21[ok] > 0)), 3),
                "rise10": g(MX21, 0.10, True), "rise20": g(MX42, 0.20, True), "fall10": g(MN21, -0.10, False), "fall20": g(MN42, -0.20, False)}
    base = stats(range(start, n))
    rows = []
    for k in RISE_KEYS + FALL_KEYS:
        fl = G[k].values.astype(bool)
        cases, last = [], -10 ** 9
        for i in np.flatnonzero(fl):
            if i >= start and i - last >= 21:
                cases.append(i)
                last = i
        alln = np.flatnonzero(fl)
        meta = SL.SETUPS[k] if k in SL.SETUPS else HF.FALL_RULES[k]
        row = {"key": k, "side": "rise" if k in RISE_KEYS else "fall", "name": meta["name"], "short": meta.get("short", ""),
               "conds": [t for _, t, _ in meta["conds"]], "last": str(d.index[alln[-1]].date()) if len(alln) else None,
               "met_now": int(G[k + "_met"].values[-1]), "need": len(meta["conds"]),
               "active5": bool(fl[-5:].any()), "days": int(fl[start:].sum())}
        row.update(stats(cases))
        rows.append(row)
    return {"base": base, "rows": rows, "from": str(d.index[start].date())}


def seasonality(d):
    """Average change of each calendar month (month-end to month-end) and how often it rose, from the daily series."""
    me = d.c.groupby(d.index.to_period("M")).last()
    r = np.log(me).diff().dropna()
    out = []
    for mo in range(1, 13):
        x = r[r.index.month == mo]
        out.append({"m": mo, "avg": round(float(x.mean()), 5), "up": round(float((x > 0).mean()), 3), "n": int(len(x)),
                    "med": round(float(x.median()), 5)})
    return out


LONG = None


def main():
    global LONG
    cutoff = month_end_cutoff()
    if "--cutoff" in sys.argv:
        cutoff = datetime.date.fromisoformat(sys.argv[sys.argv.index("--cutoff") + 1])
    d, m, cpi, fx, h = load(cutoff)
    F = daily_features(d)
    G = gold_setups(d)
    F = add_setup_features(F, G)
    LF = long_frame(m, cpi)
    LONG = {"mean_by_month": {p_: v for p_, v in LF["mu"].items() if np.isfinite(v)}}
    res = {"made": datetime.date.today().isoformat(), "data_to": str(d.index[-1].date()), "monthly_to": str(m.index[-1]),
           "choose": list(CHOOSE), "confirm_from": CONFIRM_FROM, "long_choose": list(LONG_CHOOSE), "long_confirm_from": LONG_CONFIRM_FROM,
           "since": SINCE, "taus": TAUS, "sources": h.get("sources"), "horizons": {}}
    for key, label, kind, size in HORIZONS:
        r = study_daily(d, F, key, size) if kind == "daily" else study_long(m, cpi, key, size)
        r["label"] = label
        res["horizons"][key] = r
        c = r["check"]["confirm"]
        print("%-5s middle %-7s (best on choosing period: %-7s) spread %-7s | confirm: R2 %+.3f side %s hit %.2f up %.2f | in50 %.2f in80 %.2f | brier %.4f vs %.4f"
              % (key, r["middle"], r["best_on_choose"], r["spread"], c["middle"]["r2"], ("%.3f" % c["middle"]["side"]) if c["middle"]["side"] is not None else "-",
                 c["middle"]["hit"], c["middle"]["up"], c["ranges"]["in50"], c["ranges"]["in80"], c["chance"]["brier"], c["chance"]["brier_base"]))
    res["seasonality"] = seasonality(d)
    res["setups"] = setup_table(d, G)
    json.dump(res, open(OUT, "w"), separators=(",", ":"))
    print("wrote", OUT, os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    main()
