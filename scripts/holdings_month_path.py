#!/usr/bin/env python3
"""Path within each month for the signal card at the top of the page ("<month> signal", month dropdown) -> data/holdings_month_path.json (a NEW file).

The month-by-month model gives one price per month-end, so it cannot say on which day inside a month the portfolio is highest or lowest.
This file gives that from history instead: the current holdings (today's quantities, weights by today's value in SEK) are run through
about ten years of daily prices, converted to SEK with the daily exchange rates. For each past month the portfolio's change since the
previous month-end is followed day by day; for each calendar month (all past Marches, say) the day-by-day median across the years is taken.
Its highest and lowest points, mapped onto the trading days of the coming month, are the "highest point" and "lowest point" shown on the card.

Check: for each month of the last five years, the same pattern built only from the years before it is compared with where that month
actually peaked and bottomed, against two plain guesses (the last trading day for the high, the first for the low, and mid-month).

  python3 scripts/holdings_month_path.py [--out data/holdings_month_path.json] [--test PICKLE]
"""
import argparse
import concurrent.futures
import datetime as dt
import json
import os
import sys
import threading
import time
import urllib.parse
import zoneinfo

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import board_lib as L
import exchange_calendar as XC
import setups_data as SD

PORT = "data/portfolio.json"
OUT = "data/holdings_month_path.json"
YEARS = 11
FX_T = {"USD": "USDSEK=X", "EUR": "EURSEK=X", "DKK": "DKKSEK=X", "NOK": "NOKSEK=X", "CAD": "CADSEK=X", "GBP": "GBPSEK=X", "CHF": "CHFSEK=X"}
MIN_COVER = 0.5      # a past month is used only if holdings with prices then make up at least half of today's value
MIN_YEARS = 5        # a calendar-month pattern needs at least five past years
CHECK_YEARS = 5      # the check covers the months of the last five years
CALS = ("USA", "Sweden")   # the coming month's trading days: days when the US or the Swedish market is open (most of the value trades there)
STO = zoneinfo.ZoneInfo("Europe/Stockholm")
USED = {"yt": {}, "fx": {}, "loc": {}, "raw_loc": {}, "raw_cur": {}}  # filled by load_live / load_raw: the Yahoo ticker that worked for each holding, the
# exchange-rate series, and each holding's closes in its own currency (adjusted, and as on TradingView's daily chart)


def to_series(B, tz):
    """Yahoo bars (t, o, h, l, c, v) -> close by session date."""
    idx = pd.to_datetime([b[0] for b in B], unit="s", utc=True).tz_convert(tz or "UTC").tz_localize(None).normalize()
    s = pd.Series([b[4] for b in B], index=idx, dtype=float)
    return s[~s.index.duplicated(keep="last")].sort_index()


def fetch(yt):
    B, cur, tz = L.retry(SD.fetch_adj, yt, YEARS)
    return to_series(B, tz), cur


def fetch_raw(yt, days=80):
    """Daily closes as the exchange printed them (split-adjusted, not adjusted for dividends): the closes of TradingView's daily chart."""
    p2 = int(time.time()) + 86400
    p1 = p2 - days * 86400
    j = L.http_json("https://query1.finance.yahoo.com/v8/finance/chart/%s?period1=%d&period2=%d&interval=1d" % (urllib.parse.quote(yt), p1, p2))
    res = j["chart"]["result"][0]
    cl = res["indicators"]["quote"][0]["close"]
    B = [(t, 0, 0, 0, c, 0) for t, c in zip(res.get("timestamp") or [], cl) if c]
    return to_series(B, res["meta"].get("exchangeTimezoneName")), res["meta"].get("currency")


def load_live(positions):
    """-> ({sym: SEK close series}, {sym: reason it is missing})."""
    curs = sorted({p.get("cur") or "SEK" for p in positions} - {"SEK"})
    fx, miss = {}, {}
    for c in curs:
        if c not in FX_T:
            continue
        try:
            fx[c] = fetch(FX_T[c])[0]
        except Exception as e:
            print("fx %s failed: %s" % (c, e))
    out, lock = {}, threading.Lock()

    def one(p):
        sym, cur = p["sym"], p.get("cur") or "SEK"
        last = None
        for yt in L.yahoo_candidates(sym, p.get("country")):
            try:
                s, ycur = fetch(yt)
            except Exception as e:
                last = str(e)[:120]
                continue
            if len(s) < 60:
                last = "only %d days of prices" % len(s)
                continue
            if ycur and cur and ycur.upper() != cur.upper():
                last = "%s is quoted in %s, the holding in %s" % (yt, ycur, cur)
                continue
            USED["yt"][sym] = yt
            USED["loc"][sym] = s
            if cur != "SEK":
                if cur not in fx:
                    last = "no %s/SEK exchange rate" % cur
                    break
                r = fx[cur].reindex(fx[cur].index.union(s.index)).ffill().reindex(s.index)
                s = (s * r).dropna()
            with lock:
                out[sym] = s
            return
        with lock:
            miss[sym] = last or "no Yahoo ticker for %s" % sym.split(":")[0]
        time.sleep(0.05)

    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        list(ex.map(one, positions))
    USED["fx"] = fx
    return out, miss


def load_raw(positions):
    """This month's closes as on TradingView's daily chart, in SEK at each day's exchange rate: {sym: series} for the holdings load_live found."""
    fx, out, lock = USED["fx"], {}, threading.Lock()

    def one(p):
        sym, cur = p["sym"], p.get("cur") or "SEK"
        yt = USED["yt"].get(sym)
        if not yt:
            return
        try:
            s, ycur = L.retry(fetch_raw, yt)
        except Exception as e:
            print("raw closes for %s failed: %s" % (sym, str(e)[:100]))
            return
        USED["raw_loc"][sym] = s
        USED["raw_cur"][sym] = ycur or cur      # the quote's own currency, as on TradingView's chart
        if cur != "SEK":
            if cur not in fx:
                return
            r = fx[cur].reindex(fx[cur].index.union(s.index)).ffill().reindex(s.index)
            s = (s * r).dropna()
        with lock:
            out[sym] = s

    with concurrent.futures.ThreadPoolExecutor(6) as ex:
        list(ex.map(one, positions))
    return out


def fmt5(x):
    return float("%.5g" % float(x))


def day_movers(Rloc, syms, names, d, high, k=5):
    """The k holdings that moved most up (high) or down on day d: that day's close against the holding's previous close, in its own currency
    (the closes of TradingView's daily chart). Holdings that did not trade that day are left out."""
    ts, out = pd.Timestamp(d), []
    for s in syms:
        x = Rloc.get(s)
        if x is None:
            continue
        x = x.dropna()
        if ts not in x.index:
            continue
        i = x.index.get_loc(ts)
        if not isinstance(i, int) or i < 1:
            continue
        out.append(dict(sym=s, name=names.get(s, s), pct=round(float(x.iloc[i] / x.iloc[i - 1] - 1), 4), close=fmt5(x.iloc[i]), prev=fmt5(x.iloc[i - 1]),
                        cur=USED["raw_cur"].get(s)))
    out = [z for z in out if (z["pct"] > 0 if high else z["pct"] < 0)]
    out.sort(key=lambda z: -z["pct"] if high else z["pct"])
    return out[:k]


def current_month(R, qty, now_local, Rloc=None, names=None):
    """The month so far, for the signal card's second value: today's holdings (today's quantities) on each COMPLETED trading day of the month
    (a day on which the US or the Swedish market is open, as the forecast counts them), valued at that day's close as on TradingView's daily
    chart and that day's exchange rate, against the previous month-end; with the highest and the lowest of those closes so far.
    R: {sym: SEK close series} from load_raw."""
    y, m = now_local.year, now_local.month
    days = trading_days(y, m)
    done = [d for d in days if d < now_local.date()]
    syms = [s for s in R if qty.get(s)]
    if not syms or not days:
        return None
    P = pd.DataFrame({s: R[s] for s in syms}).sort_index()
    start = pd.Timestamp(y, m, 1)
    before = P.index[P.index < start]
    if not len(before):
        return None
    P = P.reindex(P.index.union(pd.DatetimeIndex([pd.Timestamp(d) for d in days]))).sort_index().ffill(limit=5)
    b_date = before[-1]
    base = P.loc[b_date]
    ok = [s for s in syms if pd.notna(base[s])]
    q = pd.Series({s: qty[s] for s in ok})
    v0 = float((base[ok] * q).sum())
    if v0 <= 0:
        return None
    pts, v_prev = [], v0
    for i, d in enumerate(days):
        if d not in done:
            continue
        row = P.loc[pd.Timestamp(d), ok]
        v = float((row.fillna(base[ok]) * q).sum())
        # chg / chg_sek: that day's own move, against the close of the trading day before it (the first day: the previous month-end)
        pts.append(dict(date=d.isoformat(), day=i + 1, pct=round(v / v0 - 1, 5), sek=round(v - v0), chg=round(v / v_prev - 1, 5), chg_sek=round(v - v_prev)))
        v_prev = v
    out = dict(month="%d-%02d" % (y, m), base_date=b_date.date().isoformat(), n_days=len(days), holdings=len(ok), days=pts,
               source="daily closes as on the exchange (split-adjusted, not adjusted for dividends: the closes of TradingView's daily chart), "
                      "from Yahoo Finance, in SEK at each day's exchange rate")
    if pts:
        out["hi"] = max(pts, key=lambda x: x["pct"])
        out["lo"] = min(pts, key=lambda x: x["pct"])
        out["last"] = pts[-1]
        # the biggest one-day gain and loss so far (the card's second and third box); none while no day has gained (lost)
        ups, downs = [x for x in pts if x["chg"] > 0], [x for x in pts if x["chg"] < 0]
        out["up"] = max(ups, key=lambda x: x["chg"]) if ups else None
        out["down"] = min(downs, key=lambda x: x["chg"]) if downs else None
        if Rloc:   # the five holdings that moved most that day
            for key_, high in (("up", True), ("down", False)):
                if out.get(key_):
                    out[key_] = dict(out[key_], top=day_movers(Rloc, ok, names or {}, out[key_]["date"], high))
    if Rloc:
        # each holding's close in its own currency (TradingView's daily chart) at the month-end before and on each completed day (its last
        # close on or before that day): the page prices the five holdings under the one-day boxes from these
        dts = [b_date.date()] + [d for d in days if d in done]
        idx = pd.DatetimeIndex([pd.Timestamp(d) for d in dts])
        cl = {}
        for s in ok:
            x = Rloc.get(s)
            if x is None or not len(x.dropna()):
                continue
            v = x.dropna().sort_index().reindex(idx, method="ffill")
            cl[s] = [fmt5(z) if pd.notna(z) else None for z in v.values]
        out["px"] = dict(dates=[d.isoformat() for d in dts], c=cl, cur={s: USED["raw_cur"].get(s) for s in cl})
    return out


def month_paths(P, w, today=None):
    """P: SEK closes (dates x holdings, forward-filled a few days); w: today's value per holding.
    -> list of dict(ym, year, month, dates, path) for every complete past month with enough coverage."""
    total = float(w.sum())
    first = P.apply(lambda c: c.first_valid_index())
    out = []
    months = pd.PeriodIndex(P.index, freq="M").unique().sort_values()
    today = pd.Timestamp(today or dt.date.today())
    for per in months[1:]:
        if per >= today.to_period("M"):
            break
        start = per.start_time
        before = P.index[P.index < start]
        if not len(before):
            continue
        b_date = before[-1]
        inm = P.index[(P.index >= start) & (P.index <= per.end_time)]
        if len(inm) < 15:
            continue
        base = P.loc[b_date]
        ok = base.notna() & (first <= b_date) & P.loc[inm].notna().all()
        cover = float(w[ok].sum() / total) if total else 0
        if cover < MIN_COVER:
            continue
        ww = w[ok] / w[ok].sum()
        rel = P.loc[inm, ok.index[ok]].div(base[ok]) - 1
        path = (rel * ww).sum(axis=1).values
        out.append(dict(ym=str(per), year=per.year, month=per.month, dates=[d.date().isoformat() for d in inm], path=path, cover=cover))
    return out


def resample(path, n):
    """A past month's path (its own trading days) -> n points by position in the month."""
    k = len(path)
    idx = np.clip(np.round(np.arange(1, n + 1) / n * k).astype(int) - 1, 0, k - 1)
    return np.asarray(path)[idx]


def pattern(paths, n):
    R = np.vstack([resample(p["path"], n) for p in paths])
    return np.median(R, axis=0), np.percentile(R, 25, axis=0), np.percentile(R, 75, axis=0)


def trading_days(y, m):
    d = dt.date(y, m, 1)
    out = []
    while d.month == m:
        if any(XC.is_open(c, d) for c in CALS):
            out.append(d)
        d += dt.timedelta(days=1)
    return out


def check(MP):
    """Out-of-sample: patterns built only from earlier years, judged on each month of the last CHECK_YEARS years."""
    if not MP:
        return None
    last_year = max(p["year"] for p in MP)
    rows = []
    for p in MP:
        if p["year"] <= last_year - CHECK_YEARS:
            continue
        prior = [q for q in MP if q["month"] == p["month"] and q["year"] < p["year"]]
        if len(prior) < MIN_YEARS:
            continue
        n = len(p["path"])
        med, _, _ = pattern(prior, n)
        ph, pl = int(np.argmax(med)), int(np.argmin(med))
        ah, al = int(np.argmax(p["path"])), int(np.argmin(p["path"]))
        f = lambda i: (i + 1) / n
        rows.append(dict(ym=p["ym"], n=n, eh=abs(f(ph) - f(ah)), el=abs(f(pl) - f(al)),
                         eh_last=abs(1 - f(ah)), el_first=abs(f(0) - f(al)), eh_mid=abs(0.5 - f(ah)), el_mid=abs(0.5 - f(al)),
                         dh=abs(ph - ah), dl=abs(pl - al),
                         gap_h=float(p["path"][ah] - p["path"][ph]), gap_l=float(p["path"][pl] - p["path"][al]), act_h=float(p["path"][ah]), act_l=float(p["path"][al])))
    if not rows:
        return None
    R = pd.DataFrame(rows)
    m = lambda c: float(R[c].mean())
    out = dict(months=int(len(R)), first=R.ym.min(), last=R.ym.max(),
               high=dict(err=m("eh"), err_last_day=m("eh_last"), err_mid=m("eh_mid"), within3=float((R.dh <= 3).mean()), days_off=float(R.dh.mean()),
                         missed_by=float(R.gap_h.median()), actual=float(R.act_h.median())),
               low=dict(err=m("el"), err_first_day=m("el_first"), err_mid=m("el_mid"), within3=float((R.dl <= 3).mean()), days_off=float(R.dl.mean()),
                        missed_by=float(R.gap_l.median()), actual=float(R.act_l.median())))
    out["high"]["beats_plain"] = out["high"]["err"] < min(out["high"]["err_last_day"], out["high"]["err_mid"])
    out["low"]["beats_plain"] = out["low"]["err"] < min(out["low"]["err_first_day"], out["low"]["err_mid"])
    return out


# ---- the most accurate way to place and size the month's highest and lowest point, chosen on past months (out of sample)
DATE_METHODS = ("pattern", "first", "mid", "last")          # where the median past same-month path peaks / bottoms, or a fixed day
AMT_METHODS = ("pattern", "same_month", "all_months", "volatility")
SQ2PI = float(np.sqrt(2 / np.pi))


def port_returns(P, w):
    """Daily change of today's portfolio (today's weights, holdings with a price that day)."""
    R = P.pct_change()
    have = R.notna().mul(w, axis=1).sum(axis=1)
    return (R.fillna(0).mul(w, axis=1).sum(axis=1) / have.replace(0, np.nan)).dropna()


def pick_day(method, med, n, high):
    if method == "pattern":
        return int(np.argmax(med) if high else np.argmin(med))
    return {"first": 0, "mid": (n - 1) // 2, "last": n - 1}[method]


def pick_amt(method, med, i, prior_same, prior_all, sd, n, high):
    sgn = 1 if high else -1
    if method == "pattern":
        return float(med[i])
    if method == "same_month":
        v = [max(q["path"]) if high else min(q["path"]) for q in prior_same]
        return float(np.median(v)) if v else None
    if method == "all_months":
        v = [max(q["path"]) if high else min(q["path"]) for q in prior_all[-36:]]
        return float(np.median(v)) if v else None
    return sgn * sd * np.sqrt(n) * SQ2PI if sd else None      # expected highest (lowest) point of a random walk with this volatility


def method_check(MP, PR):
    """Each date method and amount method judged on every month of the last CHECK_YEARS years, using only what was known before it."""
    if not MP:
        return None
    last_year = max(p["year"] for p in MP)
    E = {("hi", "d", m): [] for m in DATE_METHODS}
    E.update({("lo", "d", m): [] for m in DATE_METHODS})
    E.update({(x, "a", m): [] for x in ("hi", "lo") for m in AMT_METHODS})
    D = {(x, m): [] for x in ("hi", "lo") for m in DATE_METHODS}
    months = []
    for j, p in enumerate(MP):
        if p["year"] <= last_year - CHECK_YEARS:
            continue
        prior = [q for q in MP if q["month"] == p["month"] and q["year"] < p["year"]]
        if len(prior) < MIN_YEARS:
            continue
        n = len(p["path"])
        med, _, _ = pattern(prior, n)
        start = pd.Timestamp(p["dates"][0])
        past = PR[PR.index < start].tail(60)
        sd = float(past.std()) if len(past) >= 40 else None
        prior_all = MP[:j]
        months.append(p["ym"])
        for x, high in (("hi", True), ("lo", False)):
            act_i = int(np.argmax(p["path"]) if high else np.argmin(p["path"]))
            act_v = float(p["path"][act_i])
            for m in DATE_METHODS:
                i = pick_day(m, med, n, high)
                E[(x, "d", m)].append(abs((i - act_i) / n))
                D[(x, m)].append(abs(i - act_i))
            for m in AMT_METHODS:
                v = pick_amt(m, med, int(np.argmax(med) if high else np.argmin(med)), prior, prior_all, sd, n, high)
                E[(x, "a", m)].append(abs(v - act_v) if v is not None else np.nan)
    if not months:
        return None
    out = dict(months=len(months), first=min(months), last=max(months))
    for x in ("hi", "lo"):
        de = {m: float(np.mean(E[(x, "d", m)])) for m in DATE_METHODS}
        ae = {m: float(np.nanmean(E[(x, "a", m)])) for m in AMT_METHODS}
        bd, ba = min(de, key=de.get), min(ae, key=ae.get)
        out[x] = dict(date_err=de, date_method=bd, days_off={m: float(np.mean(D[(x, m)])) for m in DATE_METHODS},
                      within3={m: float(np.mean(np.array(D[(x, m)]) <= 3)) for m in DATE_METHODS},
                      amt_err=ae, amt_method=ba, pattern_rank=sorted(de, key=de.get).index("pattern") + 1)
    return out


# ---- the biggest ONE-DAY gain and loss inside each month (the card's second and third box): which day, and how big that day's own move is
# (against the close of the trading day before it, not the total since the month started). Each way of picking the day and the size is
# judged on every month of the last CHECK_YEARS years with only what was known before that month; the most accurate is used.
DAY_METHODS = ("pattern", "often", "first", "mid", "last", "us_jobs", "opex")
SIZE_METHODS = ("volatility", "scaled", "same_month", "all_months", "last_month")
_EMAX = {}


def daily_moves(path):
    """A month's path (change since the previous month-end, day by day) -> each day's own move."""
    c = np.concatenate([[0.0], np.asarray(path, float)])
    return (1 + c[1:]) / (1 + c[:-1]) - 1


def emax(n):
    """Expected largest of n independent standard normal draws (fixed seed, so the file does not change from run to run)."""
    if n not in _EMAX:
        _EMAX[n] = float(np.random.default_rng(0).standard_normal((20000, n)).max(axis=1).mean())
    return _EMAX[n]


def us_jobs_day(y, m):
    """The US jobs report (BLS Employment Situation) of month m: the third Friday after the week that includes the 12th of the month before."""
    py, pm = (y, m - 1) if m > 1 else (y - 1, 12)
    d = dt.date(py, pm, 12)
    d = d + dt.timedelta(days=(5 - d.weekday()) % 7 + 20)
    if not XC.is_open("USA", d):    # a holiday: the Thursday before (4 July), or a week later when that is in the month before (1 January)
        d = d - dt.timedelta(days=1) if d.day > 1 and XC.is_open("USA", d - dt.timedelta(days=1)) else d + dt.timedelta(days=7)
    return d


def opex_day(y, m):
    """Monthly options expiry: the third Friday (the 15th to the 21st)."""
    d = dt.date(y, m, 15)
    return d + dt.timedelta(days=(4 - d.weekday()) % 7)


def day_index(dates, d):
    """Position of the first trading day on or after d."""
    for i, x in enumerate(dates):
        if x >= d:
            return i
    return len(dates) - 1


def day_ctx(prior, dates, y, m):
    """What the day methods need for a month with these trading days, from the same month in earlier years (prior)."""
    n = len(dates)
    D = np.vstack([resample(daily_moves(q["path"]), n) for q in prior])
    oh, ol = np.zeros(n), np.zeros(n)
    for q in prior:
        mv = daily_moves(q["path"])
        k = len(mv)
        for arr, a in ((oh, int(np.argmax(mv))), (ol, int(np.argmin(mv)))):
            arr[min(n - 1, max(0, int(round((a + 1) / k * n)) - 1))] += 1
    sm = lambda v: np.convolve(v, [1, 1, 1], mode="same")
    return dict(n=n, dates=dates, y=y, m=m, med=np.median(D, axis=0), often_hi=sm(oh), often_lo=sm(ol))


def pick_day1(method, c, high):
    if method == "pattern":     # the day with the best (worst) typical move in past years' same month
        return int(np.argmax(c["med"]) if high else np.argmin(c["med"]))
    if method == "often":       # the day that most often had the month's biggest gain (loss) in past years' same month
        return int(np.argmax(c["often_hi"] if high else c["often_lo"]))
    if method == "us_jobs":
        return day_index(c["dates"], us_jobs_day(c["y"], c["m"]))
    if method == "opex":
        return day_index(c["dates"], opex_day(c["y"], c["m"]))
    return {"first": 0, "mid": (c["n"] - 1) // 2, "last": c["n"] - 1}[method]


def ext(q, high):
    mv = daily_moves(q["path"])
    return float(mv.max() if high else mv.min())


def pick_size(method, high, prior_same, prior_all, sd, n, msd):
    sgn = 1 if high else -1
    if method == "volatility":  # the biggest of n days of a normal random walk with the portfolio's recent volatility
        return sgn * sd * emax(n) if sd else None
    if method == "scaled":      # past months' biggest move measured in that time's volatility, times today's volatility
        v = [ext(q, high) / msd[q["ym"]] * sd for q in prior_all[-36:] if msd.get(q["ym"])]
        return float(np.median(v)) if v and sd else None
    if method == "same_month":
        v = [ext(q, high) for q in prior_same]
        return float(np.median(v)) if v else None
    if method == "all_months":
        v = [ext(q, high) for q in prior_all[-36:]]
        return float(np.median(v)) if v else None
    return ext(prior_all[-1], high) if prior_all else None      # last_month


def pre_sd(PR, start):
    past = PR[PR.index < pd.Timestamp(start)].tail(60)
    return float(past.std()) if len(past) >= 40 else None


def day_check(MP, PR):
    """Each day method and size method for the biggest one-day gain and loss, judged on every month of the last CHECK_YEARS years with
    only what was known before it."""
    if not MP:
        return None
    last_year = max(p["year"] for p in MP)
    msd = {p["ym"]: pre_sd(PR, p["dates"][0]) for p in MP}
    R = {x: dict(off={m: [] for m in DAY_METHODS}, size={m: [] for m in SIZE_METHODS}, chance=[], act=[]) for x in ("up", "down")}
    months = []
    for j, p in enumerate(MP):
        if p["year"] <= last_year - CHECK_YEARS:
            continue
        prior = [q for q in MP if q["month"] == p["month"] and q["year"] < p["year"]]
        if len(prior) < MIN_YEARS:
            continue
        dates = [dt.date.fromisoformat(d) for d in p["dates"]]
        n = len(dates)
        c = day_ctx(prior, dates, p["year"], p["month"])
        sd = msd.get(p["ym"])
        mv = daily_moves(p["path"])
        months.append(p["ym"])
        for x, high in (("up", True), ("down", False)):
            a = int(np.argmax(mv) if high else np.argmin(mv))
            R[x]["act"].append(float(mv[a]))
            R[x]["chance"].append(len([i for i in range(n) if abs(i - a) <= 1]) / n)
            for m in DAY_METHODS:
                R[x]["off"][m].append(abs(pick_day1(m, c, high) - a))
            for m in SIZE_METHODS:
                v = pick_size(m, high, prior, MP[:j], sd, n, msd)
                R[x]["size"][m].append(abs(v - mv[a]) if v is not None else np.nan)
    if not months:
        return None
    out = dict(months=len(months), first=min(months), last=max(months))
    for x in ("up", "down"):
        off = {m: np.array(R[x]["off"][m]) for m in DAY_METHODS}
        se = {m: float(np.nanmean(R[x]["size"][m])) for m in SIZE_METHODS}
        out[x] = dict(hit1={m: float((off[m] <= 1).mean()) for m in DAY_METHODS}, exact={m: float((off[m] == 0).mean()) for m in DAY_METHODS},
                      days_off={m: float(off[m].mean()) for m in DAY_METHODS}, chance1=float(np.mean(R[x]["chance"])),
                      size_err=se, size_method=min(se, key=se.get), actual_median=float(np.median(R[x]["act"])))
    # the size: ONE method for both the gain and the loss (the smallest error on the two together), so the two sizes are on the same footing
    joint = {m: out["up"]["size_err"][m] + out["down"]["size_err"][m] for m in SIZE_METHODS}
    out["size_method"] = min(joint, key=joint.get)
    for x in ("up", "down"):
        out[x]["size_best_alone"] = out[x]["size_method"]
        out[x]["size_method"] = out["size_method"]
    # the day methods for the gain and for the loss: the pair that most often came within one trading day of the actual day (summed over
    # the two), fewer days off on average breaking ties; build() takes the first pair that gives two different days
    out["pairs"] = [list(pr) for pr in sorted(((a, b) for a in DAY_METHODS for b in DAY_METHODS),
                                               key=lambda pr: (-(out["up"]["hit1"][pr[0]] + out["down"]["hit1"][pr[1]]),
                                                               out["up"]["days_off"][pr[0]] + out["down"]["days_off"][pr[1]]))]
    return out


# ---- the five holdings most likely to move most on the month's biggest one-day gain (loss): each holding's typical (median) move, in its own
# currency, on the portfolio's biggest up (down) day of each of the last TOP_MONTHS months, with at least TOP_MIN such days of prices
TOP_MONTHS, TOP_MIN, TOP_K = 36, 12, 5


def moves_table(L, syms, asof=None):
    """Each holding's daily move against its own previous close, in its own currency (NaN on days it did not trade)."""
    cols = {}
    for s in syms:
        x = L.get(s)
        if x is None:
            continue
        x = x.dropna()
        if asof is not None:
            x = x[x.index <= pd.Timestamp(asof)]
        cols[s] = x.pct_change()
    return pd.DataFrame(cols).sort_index()


def big_days(MP, high):
    """The date of the portfolio's biggest one-day gain (loss) in each of these months."""
    out = []
    for p in MP:
        mv = daily_moves(p["path"])
        out.append(p["dates"][int(np.argmax(mv) if high else np.argmin(mv))])
    return out


def typical_movers(RL, dates, names, high, k=TOP_K):
    M = RL.reindex(pd.DatetimeIndex([pd.Timestamp(d) for d in dates]))
    out = []
    for s in M.columns:
        v = M[s].dropna()
        if len(v) < TOP_MIN:
            continue
        out.append(dict(sym=s, name=names.get(s, s), pct=round(float(v.median()), 4), hit=round(float((v > 0).mean() if high else (v < 0).mean()), 3), n=int(len(v))))
    out = [z for z in out if (z["pct"] > 0 if high else z["pct"] < 0)]
    out.sort(key=lambda z: -z["pct"] if high else z["pct"])
    return out[:k]


def top_check(MP, RL, names):
    """Out of sample: for each month of the last CHECK_YEARS years, the five picked from the months before it, against all holdings, on the
    month's actual biggest up (down) day."""
    if not MP or RL.empty:
        return None
    last_year = max(p["year"] for p in MP)
    res = {"up": [], "down": []}
    for j, p in enumerate(MP):
        if p["year"] <= last_year - CHECK_YEARS:
            continue
        prior = MP[max(0, j - TOP_MONTHS):j]
        if len(prior) < TOP_MIN:
            continue
        mv = daily_moves(p["path"])
        for x, high in (("up", True), ("down", False)):
            d = pd.Timestamp(p["dates"][int(np.argmax(mv) if high else np.argmin(mv))])
            if d not in RL.index:
                continue
            row = RL.loc[d].dropna()
            pick = [z["sym"] for z in typical_movers(RL, big_days(prior, high), names, high) if z["sym"] in row.index]
            if len(row) < 10 or len(pick) < 3:
                continue
            t, a = float(row[pick].mean()), float(row.mean())
            res[x].append(dict(top=t, all=a, beat=(t > a) if high else (t < a)))
    out = {}
    for x, R in res.items():
        if R:
            out[x] = dict(months=len(R), top_avg=float(np.mean([r["top"] for r in R])), all_avg=float(np.mean([r["all"] for r in R])), beat=float(np.mean([r["beat"] for r in R])))
    return out or None


def build(S, qty, names, miss, positions, asof=None, L=None):
    """asof (a date): use only prices up to that close, as if built the morning after it (to remake a forecast made then).
    L: each holding's closes in its own currency (for the five holdings under the one-day boxes); S when not given."""
    syms = [s for s in S if qty.get(s)]
    P = pd.DataFrame({s: S[s] for s in syms}).sort_index()
    if asof is not None:
        P = P[P.index <= pd.Timestamp(asof)]
    P = P.ffill(limit=5)
    last = P.ffill().iloc[-1]
    w = pd.Series({s: qty[s] * float(last[s]) for s in syms})
    w = w[(w > 0) & w.notna()]
    P = P[w.index]
    today = (asof + dt.timedelta(days=1)) if asof is not None else dt.date.today()
    MP = month_paths(P, w, today)
    PR = port_returns(P, w)
    MC = method_check(MP, PR)
    DC = day_check(MP, PR)
    msd = {p["ym"]: pre_sd(PR, p["dates"][0]) for p in MP}
    sd_now = float(PR.tail(60).std()) if len(PR) >= 40 else None
    RL = moves_table(L if L is not None else S, list(w.index), asof)
    TC = top_check(MP, RL, names)
    TOP = {"up": typical_movers(RL, big_days(MP[-TOP_MONTHS:], True), names, True), "down": typical_movers(RL, big_days(MP[-TOP_MONTHS:], False), names, False)}
    y, m = today.year, today.month
    nxt = {}
    for i in range(0, 13):          # the current month too (its path is cut to the days still to come on the page)
        mm = (m - 1 + i) % 12 + 1
        yy = y + (m - 1 + i) // 12
        past = [p for p in MP if p["month"] == mm]
        days = trading_days(yy, mm)
        key = "%d-%02d" % (yy, mm)
        if len(past) < MIN_YEARS or not days:
            nxt[key] = dict(years=len(past), enough=False)
            continue
        med, p25, p75 = pattern(past, len(days))
        hi, lo = int(np.argmax(med)), int(np.argmin(med))
        nxt[key] = dict(years=len(past), enough=True, from_=min(p["year"] for p in past), to=max(p["year"] for p in past),
                        dates=[d.isoformat() for d in days], med=[round(float(x), 5) for x in med], p25=[round(float(x), 5) for x in p25], p75=[round(float(x), 5) for x in p75],
                        hi=dict(i=hi, date=days[hi].isoformat(), day=hi + 1, pct=round(float(med[hi]), 5)),
                        lo=dict(i=lo, date=days[lo].isoformat(), day=lo + 1, pct=round(float(med[lo]), 5)),
                        end=round(float(med[-1]), 5), n_days=len(days))
        if MC:   # the methods that were most accurate on past months
            # the day of the high and the day of the low: the pair of methods with the fewest days off on past months (summed)
            # that gives two DIFFERENT days (the same day for both, e.g. mid-month for each, says nothing)
            n_d = len(days)
            pairs = sorted(((a, b) for a in DATE_METHODS for b in DATE_METHODS), key=lambda pr: MC["hi"]["days_off"][pr[0]] + MC["lo"]["days_off"][pr[1]])
            dm_pair = next(pr for pr in pairs if pick_day(pr[0], med, n_d, True) != pick_day(pr[1], med, n_d, False))
            best = {}
            for x, high in (("hi", True), ("lo", False)):
                dm, am = dm_pair[0 if high else 1], MC[x]["amt_method"]
                i = pick_day(dm, med, len(days), high)
                v = pick_amt(am, med, int(np.argmax(med) if high else np.argmin(med)), past, MP, sd_now, len(days), high)
                best[x] = dict(i=i, date=days[i].isoformat(), day=i + 1, pct=(round(float(v), 5) if v is not None else None), date_method=dm, amt_method=am)
            nxt[key]["best"] = best
        if DC:   # the biggest one-day gain and loss: the day (two different days) and that day's own move
            c = day_ctx(past, days, yy, mm)
            pr = next((pr for pr in DC["pairs"] if pick_day1(pr[0], c, True) != pick_day1(pr[1], c, False)), DC["pairs"][0])
            for x, high, dm in (("up", True, pr[0]), ("down", False, pr[1])):
                i = pick_day1(dm, c, high)
                sm_ = DC[x]["size_method"]
                v = pick_size(sm_, high, past, MP, sd_now, len(days), msd)
                nxt[key].setdefault("best", {})[x] = dict(i=i, date=days[i].isoformat(), day=i + 1, n_days=len(days), pct=(round(float(v), 5) if v is not None else None),
                                                          date_method=dm, size_method=sm_, top=TOP[x])
    total = float(w.sum())
    return dict(built=dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), data_to=P.index.max().date().isoformat(),
                holdings=len(positions), used=int(len(w)), value_sek=round(total),
                missing=[dict(sym=s, name=names.get(s, s), why=miss[s]) for s in sorted(miss)],
                past_months=len(MP), first_month=(MP[0]["ym"] if MP else None), months=nxt, check=check(MP), methods=MC, day_methods=DC, daily_vol=sd_now,
                top_check=TC, top_rules=dict(months=TOP_MONTHS, min_days=TOP_MIN, k=TOP_K),
                asof=(asof.isoformat() if asof is not None else None),
                rules=dict(min_cover=MIN_COVER, min_years=MIN_YEARS, check_years=CHECK_YEARS, calendars=list(CALS), years=YEARS))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--test", help="pickle with columns sym, date, c (local test without the network)")
    ap.add_argument("--asof", help="use only prices up to this close (YYYY-MM-DD), as if built the morning after; no month so far")
    a = ap.parse_args()
    asof = dt.date.fromisoformat(a.asof) if a.asof else None
    PF = json.load(open(PORT))
    positions = PF["positions"]
    names = {p["sym"]: p["name"] for p in positions}
    if a.test:
        A = pd.read_pickle(a.test)[["sym", "date", "c"]]
        S = {s: g.set_index("date").c.astype(float) for s, g in A.groupby("sym") if s in names}
        miss = {p["sym"]: "not in the test file" for p in positions if p["sym"] not in S}
    else:
        S, miss = load_live(positions)
    qty = {p["sym"]: float(p.get("qty") or 0) for p in positions}
    if not a.test and len(S) < 0.5 * len(positions):
        raise SystemExit("prices for only %d of %d holdings; keeping the last good file" % (len(S), len(positions)))
    out = build(S, qty, names, miss, positions, asof, None if a.test else USED["loc"])
    if not a.test and asof is None:   # the month so far (the signal card's second value), from the closes of TradingView's daily chart
        try:
            cm = current_month(load_raw(positions), qty, dt.datetime.now(dt.timezone.utc).astimezone(STO), USED["raw_loc"], names)
        except Exception as e:
            cm = None
            print("the month so far failed: %s" % e)
        if cm:
            out["current"] = cm
            print("this month so far: %d completed days, latest %s %+.2f%%" % (len(cm["days"]), (cm.get("last") or {}).get("date"), 100 * (cm.get("last") or {}).get("pct", 0)))
    json.dump(out, open(a.out, "w"), separators=(",", ":"))
    ck = out["check"]
    print("holdings used %d of %d, past months %d from %s" % (out["used"], out["holdings"], out["past_months"], out["first_month"]))
    for k, v in out["months"].items():
        if v.get("enough"):
            print(k, "years %d" % v["years"], "high day %d (%s) %+.2f%%" % (v["hi"]["day"], v["hi"]["date"], v["hi"]["pct"] * 100),
                  "low day %d (%s) %+.2f%%" % (v["lo"]["day"], v["lo"]["date"], v["lo"]["pct"] * 100), "end %+.2f%%" % (v["end"] * 100))
        else:
            print(k, "not enough years", v["years"])
    print("check:", json.dumps(ck))
    print("methods:", json.dumps(out["methods"]))
    dc = out.get("day_methods")
    if dc:
        for x in ("up", "down"):
            r = dc[x]
            print("one-day %s: months %d, within 1 day %s (chance %.2f), size error %s -> %s, actual median %+.2f%%" % (
                x, dc["months"], {k: round(v, 2) for k, v in r["hit1"].items()}, r["chance1"], {k: round(v * 100, 2) for k, v in r["size_err"].items()},
                r["size_method"], r["actual_median"] * 100))
        print("pair order:", dc["pairs"][:5])
    print("top five check:", json.dumps(out.get("top_check")))
    b0 = next((v.get("best") for v in out["months"].values() if (v.get("best") or {}).get("up")), None)
    if b0:
        for x in ("up", "down"):
            print("five for the biggest %s day:" % x, ", ".join("%s %+.1f%% (%d%% of %d)" % (z["name"], z["pct"] * 100, z["hit"] * 100, z["n"]) for z in b0[x]["top"]))
    for k, v in out["months"].items():
        b = v.get("best") or {}
        if b.get("up"):
            print(k, "biggest gain %s %+.2f%% (%s/%s)" % (b["up"]["date"], b["up"]["pct"] * 100, b["up"]["date_method"], b["up"]["size_method"]),
                  "biggest loss %s %+.2f%% (%s/%s)" % (b["down"]["date"], b["down"]["pct"] * 100, b["down"]["date_method"], b["down"]["size_method"]))


if __name__ == "__main__":
    main()
