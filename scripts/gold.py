#!/usr/bin/env python3
"""Gold forecasts for the Gold page -> data/gold.json (and data/gold_log.json, data/gold_tv.json). Run every day by .github/workflows/gold.yml.

Each forecast is fixed when its period starts and stays until the period ends, like the month card on My holdings:
  Next trading day   from the last close
  This week          from the last close of the week before (Friday)
  This month         from the last close of the month before
  Next 12 months, 3, 5 and 10 years   from the last close of the month before (made again at the start of each month)

The numbers come from scripts/gold_study.py: the method each horizon uses was the one that tested best walk-forward (in the end, gold's
average drift in every case, since no reading could tell its direction better), with ranges whose width matched how often past
outcomes fell inside them. Changes are worked out on gold futures (COMEX, Yahoo GC=F) and applied to spot gold (TradingView TVC:GOLD),
the price the page shows live: TradingView's spot close is recorded every morning in data/gold_tv.json, and where a forecast starts on a
day before those records, its spot starting price is the latest spot close moved back by the futures' change since then.
Every forecast is logged in data/gold_log.json and checked once its last day has closed.
"""
import datetime
import json
import math
import os
import sys
import urllib.request

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gold_study as GS  # noqa: E402

DATA = os.path.join(HERE, "..", "data")
OUT = os.path.join(DATA, "gold.json")
LOG = os.path.join(DATA, "gold_log.json")
TVF = os.path.join(DATA, "gold_tv.json")
OZ = 31.1034768      # grams in a troy ounce
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36"
NORM_Z = [-1.2815516, -0.6744898, 0.0, 0.6744898, 1.2815516]


# ------------------------------------------------------------------ trading calendar (COMEX: no daily close on these days)
def easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    mo = (h + l_ - 7 * m + 114) // 31
    da = ((h + l_ - 7 * m + 114) % 31) + 1
    return datetime.date(y, mo, da)


def _nth(y, mo, wd, n):
    d = datetime.date(y, mo, 1)
    d += datetime.timedelta(days=(wd - d.weekday()) % 7)
    return d + datetime.timedelta(weeks=n - 1)


def _last(y, mo, wd):
    d = datetime.date(y, mo + 1, 1) - datetime.timedelta(days=1) if mo < 12 else datetime.date(y, 12, 31)
    return d - datetime.timedelta(days=(d.weekday() - wd) % 7)


def _observed(d):
    return d - datetime.timedelta(days=1) if d.weekday() == 5 else d + datetime.timedelta(days=1) if d.weekday() == 6 else d


HOL = {}


def holidays(y):
    if y not in HOL:
        s = {_observed(datetime.date(y, 1, 1)), _nth(y, 1, 0, 3), _nth(y, 2, 0, 3), easter(y) - datetime.timedelta(days=2),
             _last(y, 5, 0), _observed(datetime.date(y, 7, 4)), _nth(y, 9, 0, 1), _nth(y, 11, 3, 4), _observed(datetime.date(y, 12, 25))}
        if y >= 2022:
            s.add(_observed(datetime.date(y, 6, 19)))
        HOL[y] = s
    return HOL[y]


def trading(d):
    return d.weekday() < 5 and d not in holidays(d.year)


def next_trading(d):
    d += datetime.timedelta(days=1)
    while not trading(d):
        d += datetime.timedelta(days=1)
    return d


def last_trading_of_month(y, m):
    d = (datetime.date(y + (m == 12), m % 12 + 1, 1)) - datetime.timedelta(days=1)
    while not trading(d):
        d -= datetime.timedelta(days=1)
    return d


def last_trading_of_week(d):
    f = d + datetime.timedelta(days=4 - d.weekday())        # that week's Friday
    while not trading(f):
        f -= datetime.timedelta(days=1)
    return f


def count_trading(a, b):
    """Trading days after a, up to and including b."""
    n, d = 0, a
    while d < b:
        d += datetime.timedelta(days=1)
        n += trading(d)
    return n


def add_months(y, m, k):
    t = y * 12 + (m - 1) + k
    return t // 12, t % 12 + 1


# ------------------------------------------------------------------ TradingView: spot gold and USD/SEK now
def tv_scan(market, tickers, cols):
    body = json.dumps({"symbols": {"tickers": tickers}, "columns": cols}).encode()
    req = urllib.request.Request("https://scanner.tradingview.com/%s/scan" % market, data=body,
                                 headers={"User-Agent": UA, "Content-Type": "text/plain;charset=UTF-8"})
    with urllib.request.urlopen(req, timeout=30) as r:
        j = json.loads(r.read().decode())
    return {x["s"]: dict(zip(cols, x["d"])) for x in j.get("data", [])}


def spot_session_close(now, q):
    """(date, close) of the last finished spot session, from TradingView's quote at time `now` (UTC).
    Spot gold trades from Sunday 23:00 to Friday 22:00 UTC with a break from 22:00 to 23:00 (winter; an hour earlier in summer)."""
    if q.get("close") is None:
        return None
    wd, hr = now.weekday(), now.hour
    if (wd == 4 and hr >= 21) or wd == 5 or (wd == 6 and hr < 23):         # weekend: the quote is Friday's close
        last = now.date() - datetime.timedelta(days=(wd - 4) % 7)
        while spot_holiday(last):                                            # a holiday Friday: the week's last session was earlier
            last -= datetime.timedelta(days=1)
        return last, q["close"]
    if 21 <= hr < 23:                                                        # the daily break: unclear which session the quote is
        return None
    if q.get("change_abs") is None:
        return None
    session = now.date() + datetime.timedelta(days=1 if hr >= 23 else 0)
    if spot_holiday(session):                                                # no session today: the quote is still the last one's
        return None
    prev = session - datetime.timedelta(days=1)
    while spot_holiday(prev):
        prev -= datetime.timedelta(days=1)
    return prev, q["close"] - q["change_abs"]


def spot_holiday(d):
    """Days without a spot gold session: weekends, New Year's Day, Good Friday and Christmas Day."""
    return d.weekday() >= 5 or (d.month, d.day) in ((1, 1), (12, 25)) or d == easter(d.year) - datetime.timedelta(days=2)


# ------------------------------------------------------------------ forecasts
def quantiles(mu, sig, shape, H):
    if shape == "errors" and H.get("z"):
        zq = H["z"]
        zs = H["z_sorted"]
        p_up = 1 - np.searchsorted(zs, -mu / sig, side="left") / len(zs)
    else:
        zq = NORM_Z
        p_up = 0.5 * math.erfc((-mu / sig) / math.sqrt(2))
    return [mu + sig * z for z in zq], float(p_up)


def drift_at(LF, origin, days):
    """The baseline middle for a period starting at `origin` with `days` trading days, as in the study: gold's average monthly change
    since August 1971 (months before the origin's month) x days / 21."""
    per = pd.Period(origin.strftime("%Y-%m"), "M") - 1
    mu = LF["mu"].get(per, np.nan)
    if not np.isfinite(mu):
        mu = float(LF["mu"].dropna().iloc[-1])
    return float(mu) * days / 21.0


def main():
    today = datetime.datetime.now(datetime.timezone.utc)
    S = json.load(open(os.path.join(DATA, "gold_study.json")))
    d, m, cpi, fx, h = GS.load()
    F = GS.daily_features(d)
    LF = GS.long_frame(m, cpi)
    idx = d.index
    lc = np.log(d.c.values)
    dates = [x.date() for x in idx]
    L = dates[-1]
    pos = {x: i for i, x in enumerate(dates)}
    HZ = S["horizons"]

    # TradingView spot close of the last session (recorded every run), and USD/SEK
    tvs = json.load(open(TVF)) if os.path.exists(TVF) else {"closes": {}, "usdsek": {}}
    live = {}
    try:
        g = tv_scan("cfd", ["TVC:GOLD"], ["close", "change_abs", "open", "high", "low"]).get("TVC:GOLD", {})
        fxq = tv_scan("forex", ["FX_IDC:USDSEK"], ["close"]).get("FX_IDC:USDSEK", {})
        live = {"gold": g.get("close"), "usdsek": fxq.get("close")}
        sc = spot_session_close(today, g)
        if sc and sc[0] <= today.date():
            tvs["closes"][sc[0].isoformat()] = round(float(sc[1]), 2)
            if fxq.get("close"):
                tvs["usdsek"][sc[0].isoformat()] = round(float(fxq["close"]), 4)
            print("TradingView spot close %s: %.2f" % sc)
    except Exception as e:
        print("TradingView quote failed: %s" % e)
    json.dump(tvs, open(TVF, "w"), indent=0, sort_keys=True)
    closes = {datetime.date.fromisoformat(k): v for k, v in tvs["closes"].items()}

    # spot level of a futures date: TradingView's own close where recorded, else the latest recorded spot close moved by the futures' change
    anchor = None
    for k in sorted(closes, reverse=True):
        if k in pos:
            anchor = k
            break
    def spot_at(day):
        if day in closes:
            return closes[day], "TradingView"
        if anchor is not None and day in pos:
            return closes[anchor] * math.exp(lc[pos[day]] - lc[pos[anchor]]), "estimated from futures"
        return float(d.c.values[pos[day]]), "futures"
    basis = (closes[anchor] / d.c.values[pos[anchor]]) if anchor else 1.0

    log = json.load(open(LOG)) if os.path.exists(LOG) else []
    have = {(e["key"], e["origin"]): e for e in log}

    def make(key, origin, target, mu, sig, shape, extra=None):
        H = HZ[key]
        q, p_up = quantiles(mu, sig, shape, H)
        s0, src = spot_at(origin)
        e = {"key": key, "label": H["label"], "origin": origin.isoformat(), "target": target.isoformat(),
             "days": count_trading(origin, target), "made": today.date().isoformat(), "mu": round(mu, 6), "sigma": round(sig, 6),
             "q": [round(x, 6) for x in q], "p_up": round(p_up, 4), "origin_price": round(s0, 2), "origin_src": src,
             "method": H["middle"], "spread": H["spread"]}
        if extra:
            e.update(extra)
        old = have.get((key, e["origin"]))
        if old:                     # fixed for its period: keep what was made when the period started
            if old.get("origin_src") != "TradingView" and src == "TradingView":
                old["origin_price"], old["origin_src"] = e["origin_price"], src   # the starting price, now from TradingView's own close
            for k in ("made", "mu", "sigma", "q", "p_up", "origin_price", "origin_src", "inflation_mu"):
                if k in old:
                    e[k] = old[k]
        else:
            log.append(e)
            have[(key, e["origin"])] = e
        e["prices"] = [round(e["origin_price"] * math.exp(x), 2) for x in e["q"]]
        return e

    # ---- the current period of each horizon
    nxt = next_trading(L)                                   # the session the day forecast is for
    fc = []
    # next trading day
    Hd = HZ["day"]
    mu = drift_at(LF, L, count_trading(L, nxt))
    sig = float(F[Hd["spread"].split("/")[0]].values[-1]) * math.sqrt(count_trading(L, nxt))
    fc.append(make("day", L, nxt, mu, sig, Hd["spread"].split("/")[1]))
    # this week: the week of the next session, from the last close before it
    wk_start = nxt - datetime.timedelta(days=nxt.weekday())
    o_w = max(x for x in dates if x < wk_start)
    t_w = last_trading_of_week(nxt)
    Hw = HZ["week"]
    mu = drift_at(LF, o_w, count_trading(o_w, t_w))
    sig = float(F[Hw["spread"].split("/")[0]].values[pos[o_w]]) * math.sqrt(count_trading(o_w, t_w))
    fc.append(make("week", o_w, t_w, mu, sig, Hw["spread"].split("/")[1]))
    # this month and the longer horizons: from the last close of the month before
    o_m = max(x for x in dates if (x.year, x.month) < (nxt.year, nxt.month))
    Hm = HZ["month"]
    t_m = last_trading_of_month(nxt.year, nxt.month)
    mu_m = drift_at(LF, o_m, count_trading(o_m, t_m))
    sig_m = float(F[Hm["spread"].split("/")[0]].values[pos[o_m]]) * math.sqrt(count_trading(o_m, t_m))
    fc.append(make("month", o_m, t_m, mu_m, sig_m, Hm["spread"].split("/")[1]))
    Hy = HZ["year"]
    ty, tm = add_months(o_m.year, o_m.month, 12)
    t_y = last_trading_of_month(ty, tm)
    mu_y = drift_at(LF, o_m, count_trading(o_m, t_y))
    sig_y = float(F[Hy["spread"].split("/")[0]].values[pos[o_m]]) * math.sqrt(count_trading(o_m, t_y))
    fc.append(make("year", o_m, t_y, mu_y, sig_y, Hy["spread"].split("/")[1]))
    per = pd.Period(o_m.strftime("%Y-%m"), "M")
    lrow = LF.loc[per] if per in LF.index else LF.iloc[-1]
    for key, months in (("y3", 36), ("y5", 60), ("y10", 120)):
        H = HZ[key]
        ty, tm = add_months(o_m.year, o_m.month, months)
        mu = float(lrow["mu"]) * months
        sig = float(lrow[H["spread"].split("/")[0]]) * math.sqrt(months)
        fc.append(make(key, o_m, last_trading_of_month(ty, tm), mu, sig, H["spread"].split("/")[1],
                       {"inflation_mu": round(float(lrow["infl"]) * months, 6)}))

    # ---- month by month for 12 months (between the month and the 12-month forecasts)
    by_month = []
    d1 = count_trading(o_m, t_m)
    d12 = count_trading(o_m, t_y)
    s0 = fc[2]["origin_price"]
    for k in range(1, 13):
        yy, mm = add_months(o_m.year, o_m.month, k)
        tk = last_trading_of_month(yy, mm)
        dk = count_trading(o_m, tk)
        w = (dk - d1) / (d12 - d1)
        mu = mu_m + (mu_y - mu_m) * w
        sig = math.sqrt(sig_m ** 2 + (sig_y ** 2 - sig_m ** 2) * w)
        q = [mu + sig * z for z in NORM_Z]
        by_month.append({"month": tk.strftime("%B %Y"), "date": tk.isoformat(), "q": [round(x, 5) for x in q],
                         "prices": [round(s0 * math.exp(x), 2) for x in q], "p_up": round(0.5 * math.erfc((-mu / sig) / math.sqrt(2)), 4)})
    # ---- the 10-year cone (every 6 months)
    cone = []
    for k in range(12, 121, 6):
        yy, mm = add_months(o_m.year, o_m.month, k)
        mu = float(lrow["mu"]) * k
        sig = float(lrow[HZ["y10"]["spread"].split("/")[0]]) * math.sqrt(k)
        cone.append({"date": last_trading_of_month(yy, mm).isoformat(), "prices": [round(s0 * math.exp(mu + sig * z), 2) for z in NORM_Z]})

    # ---- check every logged forecast whose last day has closed (futures change, or TradingView's spot closes when both are recorded)
    for e in log:
        if e.get("actual") is not None:
            continue
        o, t = datetime.date.fromisoformat(e["origin"]), datetime.date.fromisoformat(e["target"])
        if t > L or o not in pos:
            continue
        tt = max(x for x in dates if x <= t)
        if o in closes and tt in closes:
            ch = math.log(closes[tt] / closes[o])
            e["actual_src"] = "TradingView"
        else:
            ch = float(lc[pos[tt]] - lc[pos[o]])
            e["actual_src"] = "futures"
        q = e["q"]
        e["actual"] = round(ch, 6)
        e["actual_price"] = round(e["origin_price"] * math.exp(ch), 2)
        e["in50"] = bool(q[1] <= ch <= q[3])
        e["in80"] = bool(q[0] <= ch <= q[4])
        e["up"] = bool(ch > 0)
        e["checked"] = today.date().isoformat()
    log.sort(key=lambda e: (e["origin"], e["key"]))
    json.dump(log, open(LOG, "w"), separators=(",", ":"))

    # ---- what the page needs
    def rec_tail(key, n):
        return [{"origin": r[0], "target": r[1], "mid": r[2], "q": r[3], "p_up": r[4], "actual": r[5]} for r in HZ[key]["record"][-n:]]
    def check(key):
        H = HZ[key]
        out = {}
        for part in ("choose", "confirm"):
            c = H["check"][part]
            mid, rng = c["middle"], c["ranges"]
            out[part] = {"n": mid["n"], "up": round(mid["up"], 3), "hit": round(mid["hit"], 3), "in50": round(rng["in50"], 3),
                         "in80": round(rng["in80"], 3), "mae": round(mid["mae"], 5)}
        # the best other method on the choosing period, and how it did on the check period
        b = H["best_on_choose"]
        if b != H["middle"]:
            bt = H["middle_table"][b]
            out["runner_up"] = {"key": b, "choose_r2": round(bt["choose"]["r2"], 4), "confirm_r2": round(bt["confirm"]["r2"], 4)}
        out["tested"] = sorted(k for k in H["middle_table"] if k not in ("drift",))
        return out
    hist_start = idx[-1] - pd.Timedelta(days=3 * 366)
    hd = d[idx >= hist_start]
    long = m[m.index >= pd.Period(GS.SINCE, "M")]
    cpi_now = float(cpi.iloc[-1])
    cp = cpi.reindex(long.index).ffill()
    out = {
        "built": today.strftime("%Y-%m-%dT%H:%M:%SZ"), "data_to": L.isoformat(), "next_session": nxt.isoformat(),
        "study_made": S["made"], "study_data_to": S["data_to"], "choose": S["choose"], "confirm_from": S["confirm_from"],
        "long_choose": S["long_choose"], "long_confirm_from": S["long_confirm_from"], "since": S["since"],
        "sources": S.get("sources"), "basis": round(basis, 5), "anchor": anchor.isoformat() if anchor else None,
        "tv_last": live, "usdsek": float(fx.iloc[-1]) if len(fx) else None, "oz_g": OZ,
        "forecasts": fc, "by_month": by_month, "cone": cone,
        "checks": {k: check(k) for k in HZ},
        "records": {"day": rec_tail("day", 20), "week": rec_tail("week", 16), "month": rec_tail("month", 18), "year": rec_tail("year", 12),
                    "y3": rec_tail("y3", 8), "y5": rec_tail("y5", 8), "y10": rec_tail("y10", 8)},
        "log": [e for e in log if e.get("actual") is not None][-60:],
        "seasonality": S["seasonality"], "setups": S["setups"],
        "daily": [[x.date().isoformat(), round(float(c) * basis, 2)] for x, c in zip(hd.index, hd.c.values)],
        "monthly": [[str(p), float(v), round(float(v) * cpi_now / float(c), 1) if np.isfinite(c) else None] for p, v, c in zip(long.index, long.values, cp.values)],
        "cpi_to": str(cpi.index[-1]),
        "vol_now": {"ewma": round(float(F.v_ewma.values[-1]) * math.sqrt(252), 4), "y1": round(float(F.v252.values[-1]) * math.sqrt(252), 4),
                    "all": round(float(F.v_all.values[-1]) * math.sqrt(252), 4)},
        "drift_year": round(mu_y, 5), "drift_since71": round(float(lrow["mu"]) * 12, 5), "inflation10": round(float(lrow["infl"]) * 12, 5),
    }
    json.dump(out, open(OUT, "w"), separators=(",", ":"))
    for e in fc:
        print("%-6s %s -> %s  from %.2f (%s)  middle %+.2f%%  50%%: %.0f-%.0f  80%%: %.0f-%.0f  up %.0f%%"
              % (e["key"], e["origin"], e["target"], e["origin_price"], e["origin_src"], (math.exp(e["q"][2]) - 1) * 100,
                 e["prices"][1], e["prices"][3], e["prices"][0], e["prices"][4], e["p_up"] * 100))
    print("wrote", OUT, os.path.getsize(OUT), "bytes;", len(log), "forecasts in the log")


if __name__ == "__main__":
    main()
