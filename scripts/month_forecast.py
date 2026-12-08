#!/usr/bin/env python3
"""The month forecast on the signal card ("<month> signal", top of the page), made ONCE at the start of each month and kept unchanged
until the next month starts -> data/month_forecast.json.

For the current month and the next eleven:
  * predicted change of the portfolio within the month (percent and SEK, from the previous month-end to this month-end): each holding's middle
    forecast from the holdings forecast model (scripts/holdings_forecast.py: the stock's volatility, its chart readings, the setups and fall rules,
    and TradingView's moving-average and oscillator ratings where they made the check better), applied to the holding's value at the base close;
    holdings the model does not cover (funds, short histories) get the no-signal forecast (their own volatility and the average drift);
    a smooth curve through the six horizons gives each month's share (beyond six months the curve is extended);
  * the highest and lowest point within the month (date, percent since the previous month-end, SEK), by the methods that were most accurate on
    past months (scripts/holdings_month_path.py, "methods");
  * the biggest one-day gain and the biggest one-day loss within the month ("up", "down": the day, that day's own move against the close
    before it, and that move in SEK on the value at the previous month-end), by the methods that were most accurate on past months
    (scripts/holdings_month_path.py, "day_methods").
A forecast made before the one-day moves existed gets them added once, from prices up to its own base close only (what it would have said
then); nothing else in it changes.
Inputs are the files the daily jobs write: data/holdings_setups.json (per-holding forecasts, made from the latest close), data/holdings_study.json
(the model and its check), data/holdings_month_path.json and data/portfolio.json (quantities). Prices for holdings the model does not cover and
the exchange rates come from Yahoo.

  python3 scripts/month_forecast.py [--force] [--out data/month_forecast.json]
"""
import argparse
import datetime as dt
import json
import os
import sys
import zoneinfo

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
import exchange_calendar as XC
import holdings_forecast as FC
import holdings_month_path as MPATH

OUT = "data/month_forecast.json"
HS, HSTUDY, HPATH, PORT = "data/holdings_setups.json", "data/holdings_study.json", "data/holdings_month_path.json", "data/portfolio.json"
STO = zoneinfo.ZoneInfo("Europe/Stockholm")
MONTHS = 12
MKT_OF = {"NASDAQ": "USA", "NYSE": "USA", "AMEX": "USA", "OMXSTO": "Sweden", "OSL": "Norway", "OMXCOP": "Denmark", "OMXHEX": "Finland",
          "XETR": "Germany", "TSX": "Canada", "TSXV": "Canada", "NGM": "Sweden", "FWB": "Germany", "LSE": "UK", "EURONEXT": "Germany"}


def ym(y, m):
    return "%d-%02d" % (y, m)


def add_months(y, m, k):
    return y + (m - 1 + k) // 12, (m - 1 + k) % 12 + 1


def month_end(market, y, m):
    """The last trading day of the month on the market (Sweden's calendar for markets the calendar does not know)."""
    mk = market if market in ("USA", "Sweden", "Denmark", "Norway", "Finland", "Germany", "Canada") else "Sweden"
    d = dt.date(*add_months(y, m, 1), 1) - dt.timedelta(days=1)
    while not XC.is_open(mk, d):
        d -= dt.timedelta(days=1)
    return d, mk


def q_at(fc, h):
    """Middle log change after h trading days. The model fits each horizon (21..126 days) separately, so the differences between
    neighbouring horizons, which are what a single month's change is made of, are mostly noise; a smooth curve q(h) = a*h + b*sqrt(h)
    (a drift plus a volatility-shaped part, zero at h = 0) is fitted through the six forecasts by least squares and used for every month."""
    hs = np.array(FC.H, float)
    qs = np.array([x["q"][1] for x in fc], float)
    X = np.column_stack([hs, np.sqrt(hs)])
    a, b = np.linalg.lstsq(X, qs, rcond=None)[0]
    return float(a * h + b * np.sqrt(h))


def no_signal(sigma, model):
    """The no-signal forecast at 21..126 days for a stock with this yearly volatility (the build years' typical scaled change)."""
    out = []
    for h in FC.H:
        mh = model["h"][str(h)]
        b = mh["base_q"]
        sc = sigma * np.sqrt(h / 252)
        if str(mh.get("kind", "")).endswith("_abs"):     # the model's drift does not grow with volatility: the same for the no-signal forecast
            q = [sc * (x - b[1]) + mh["m_abs"] for x in b]
        else:
            q = [sc * x for x in b]
        out.append(dict(q=q, base=q, kind="no_signal"))
    return out


def one_day(best, start):
    """The month's biggest one-day gain and loss from the month paths' best methods, with the SEK move on the value at the month's start."""
    out = {}
    for x in ("up", "down"):
        b = (best or {}).get(x)
        if b and b.get("pct") is not None:
            out[x] = dict(date=b["date"], day=b["day"], n_days=b.get("n_days"), pct=b["pct"], sek=round(b["pct"] * start),
                          date_method=b["date_method"], size_method=b["size_method"], top=b.get("top"))
    return out


def needs_fill(F):
    """This month's forecast was made before the one-day moves (or the five holdings under them) existed."""
    if not F.get("days_added") and any("up" not in v for v in F.get("months", {}).values()):
        return True
    return not (F.get("days_added") or {}).get("top") and any(v.get("up") and "top" not in v["up"] for v in F.get("months", {}).values())


def fill_one_day(F, path, now):
    """Add the one-day moves (and the five holdings under them) to this month's forecast, made before they existed, from prices up to its
    base close only; what is already there stays as it is."""
    PF = json.load(open(PORT))
    # the holdings the forecast was made for (stored with it), not today's
    positions = F.get("positions") or [p for p in PF["positions"] if float(p.get("qty") or 0) > 0]
    names = {p["sym"]: p["name"] for p in positions}
    qty = {p["sym"]: float(p["qty"]) for p in positions}
    S, miss = MPATH.load_live(positions)
    L = dict(MPATH.USED["loc"])
    if len(S) < 0.5 * len(positions):
        print("prices for only %d of %d holdings; the one-day moves wait for the next run" % (len(S), len(positions))); return
    base = dt.date.fromisoformat(F["base_date"])
    B = MPATH.build(S, qty, names, miss, positions, asof=base, L=L)
    if B["data_to"] > F["base_date"]:
        raise SystemExit("the prices used run to %s, after the forecast's base close %s" % (B["data_to"], F["base_date"]))
    n = 0
    for k, mrec in F["months"].items():
        pm_ = B["months"].get(k) or {}
        if pm_.get("enough"):
            add = one_day(pm_.get("best"), mrec["start_value"])
            for x, v in add.items():
                if x in mrec:
                    mrec[x]["top"] = v.get("top")      # only the five holdings are new
                else:
                    mrec[x] = v
            n += bool(add)
    F.setdefault("day_methods", B.get("day_methods"))
    F["top_check"], F["top_rules"] = B.get("top_check"), B.get("top_rules")
    da = F.get("days_added") or dict(made=now.isoformat(timespec="minutes"), data_to=B["data_to"], holdings=B["used"], same_holdings=bool(F.get("positions")))
    da.update(top=now.isoformat(timespec="minutes"))
    F["days_added"] = da
    json.dump(F, open(path, "w"), separators=(",", ":"))
    print("one-day moves added to the %s forecast for %d months, from prices to %s (%d holdings)" % (F["month"], n, B["data_to"], B["used"]))
    for k, v in F["months"].items():
        if v.get("up"):
            print(k, "biggest gain %s %+.2f%% %+d SEK" % (v["up"]["date"], v["up"]["pct"] * 100, v["up"]["sek"]), "biggest loss %s %+.2f%% %+d SEK" % (v["down"]["date"], v["down"]["pct"] * 100, v["down"]["sek"]))
    m0 = F["months"].get(F["month"]) or {}
    for x in ("up", "down"):
        print("five for the biggest %s day:" % x, ", ".join("%s %+.1f%%" % (z["name"], z["pct"] * 100) for z in ((m0.get(x) or {}).get("top") or [])))
    print("top five check:", json.dumps(F.get("top_check")))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    now = dt.datetime.now(dt.timezone.utc)
    local = now.astimezone(STO)
    y, m = local.year, local.month
    cur = ym(y, m)
    forced = a.force or (os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch" and os.environ.get("FORCE") == "true")
    prev = json.load(open(a.out)) if os.path.exists(a.out) else None
    if prev and prev.get("month") == cur and not forced:
        if needs_fill(prev):
            fill_one_day(prev, a.out, now); return
        print("the forecast for %s was made on %s; it stays until the next month" % (cur, prev.get("made_local", "?")[:10])); return

    HSd, ST, MP = json.load(open(HS)), json.load(open(HSTUDY)), json.load(open(HPATH))
    model = ST.get("forecast")
    if not model:
        raise SystemExit("no forecast model in %s" % HSTUDY)
    # the base close must be the previous month's last trading day or later (a run before the month's first rebuild waits)
    py, pm = add_months(y, m, -1)
    last_prev, _ = month_end("Sweden", py, pm)
    base_dates = sorted({s["last_date"] for s in HSd.get("stocks", []) if s.get("last_date")})
    if not base_dates or base_dates[-1] < last_prev.isoformat():
        print("the holdings data (latest close %s) is older than the end of last month (%s); waiting for the daily rebuild" % (base_dates[-1] if base_dates else None, last_prev)); return
    if cur not in MP.get("months", {}):
        print("the month paths do not include %s yet; waiting for their rebuild" % cur); return

    PF = json.load(open(PORT))
    pos = {p["sym"]: p for p in PF["positions"] if float(p.get("qty") or 0) > 0}
    fcs = {s["sym"]: s for s in HSd.get("stocks", []) if s.get("fc")}
    # prices and exchange rates: Yahoo (the same source as the daily jobs), latest close up to the base date
    import board_lib as L
    import setups_data as SD
    curs = sorted({(p.get("cur") or "SEK") for p in pos.values()} - {"SEK"})
    fx, fx_date = {"SEK": 1.0}, {}
    for c in curs:
        try:
            B, _, tz = L.retry(SD.fetch_adj, MPATH.FX_T[c], 1)
            S = MPATH.to_series(B, tz)
            S = S[S.index <= np.datetime64(base_dates[-1])]
            fx[c], fx_date[c] = float(S.iloc[-1]), S.index[-1].date().isoformat()
        except Exception as e:
            print("exchange rate %s failed: %s" % (c, e))
    rows, missing = [], []
    for s, p in pos.items():
        c = p.get("cur") or "SEK"
        if c not in fx:
            missing.append(dict(sym=s, name=p["name"], why="no %s/SEK exchange rate" % c)); continue
        f = fcs.get(s)
        if f:
            price, base_date, fc, src = float(f["last_close"]), f["last_date"], f["fc"], "model"
            mk = f["market"]
        else:
            # not covered by the model (funds, short histories, a price mismatch): the no-signal forecast from its own volatility
            try:
                S, ycur = MPATH.fetch(next(iter(L.yahoo_candidates(s, p.get("country")))))
                S = S[S.index <= np.datetime64(base_dates[-1])]
                lr = np.log(S).diff().dropna().tail(60)
                sigma = float(np.clip(lr.std() * np.sqrt(252), 0.10, 1.50))
                price, base_date, fc, src = float(S.iloc[-1]), S.index[-1].date().isoformat(), no_signal(sigma, model), "no_signal"
            except Exception as e:
                missing.append(dict(sym=s, name=p["name"], why="no prices (%s)" % str(e)[:80])); continue
            mk = MKT_OF.get(s.split(":")[0], "Sweden")
        value = float(p["qty"]) * price * fx[c]
        rows.append(dict(sym=s, name=p["name"], market=mk, value=value, price=price, base_date=base_date, fc=fc, src=src))
    if not rows:
        raise SystemExit("no holdings with a forecast")
    total = sum(r["value"] for r in rows)
    # predicted value at each month-end (sum of the holdings' middle forecasts), month by month
    V = [total]
    months = {}
    for k in range(MONTHS):
        yy, mm = add_months(y, m, k)
        vk = 0.0
        for r in rows:
            end, mk2 = month_end(r["market"], yy, mm)
            h = XC.trading_days_between(mk2, dt.date.fromisoformat(r["base_date"]), end)
            vk += r["value"] * float(np.exp(q_at(r["fc"], max(0, h))))
        key = ym(yy, mm)
        start = V[-1]
        V.append(vk)
        end_d, _ = month_end("Sweden", yy, mm)
        mrec = dict(pct=round(vk / start - 1, 5), sek=round(vk - start), start_value=round(start), end_value=round(vk), end_date=end_d.isoformat())
        pm_ = MP["months"].get(key) or {}
        if pm_.get("enough") and pm_.get("best"):
            for x in ("hi", "lo"):
                b = pm_["best"][x]
                mrec[x] = dict(date=b["date"], day=b["day"], n_days=pm_["n_days"], pct=b["pct"], sek=(round(b["pct"] * start) if b["pct"] is not None else None),
                               date_method=b["date_method"], amt_method=b["amt_method"])
            mrec["path_years"] = [pm_["from_"], pm_["to"], pm_["years"]]
        if pm_.get("enough"):
            mrec.update(one_day(pm_.get("best"), start))
        months[key] = mrec
    h21 = model["h"]["21"]
    acc = dict(kind=h21.get("kind"), gain=h21.get("gain_chosen", 0.0), side_right=h21.get("side_right_chosen"), n_check=h21.get("n_check"), cover=h21.get("cover_chosen"),
               drift_abs={h: str(model["h"][h].get("kind", "")).endswith("_abs") for h in model["h"]},
               tv_used={h: model["h"][h].get("kind") == "C" for h in model["h"]}, tv_agreement=model.get("tv_agreement"), cut=model.get("cut"),
               by_h={h: dict(kind=model["h"][h].get("kind"), gain=model["h"][h].get("gain_chosen"), gain_B=model["h"][h].get("gain_B"), gain_C=model["h"][h].get("gain_C"),
                             gain_B_abs=model["h"][h].get("gain_B_abs"), gain_none_abs=model["h"][h].get("gain_none_abs")) for h in model["h"]})
    tv_src = {}
    for r in rows:
        if r["src"] == "model":
            t = (r["fc"][0] or {}).get("tv_source")
            tv_src[t or "n/a"] = tv_src.get(t or "n/a", 0) + 1
    out = dict(month=cur, made=now.isoformat(timespec="minutes"), made_local=local.isoformat(timespec="minutes"), base_date=base_dates[-1],
               value_sek=round(total), holdings=len(rows), model_covered=sum(r["src"] == "model" for r in rows), no_signal=[r["name"] for r in rows if r["src"] != "model"],
               missing=missing, fx=fx, fx_date=fx_date, months=months, accuracy=acc, path_methods=MP.get("methods"), day_methods=MP.get("day_methods"),
               top_check=MP.get("top_check"), top_rules=MP.get("top_rules"), tv_source=tv_src,
               model_built=ST.get("built"), path_built=MP.get("built"),
               positions=[dict({k: p[k] for k in ("sym", "name", "cur", "market", "country") if p.get(k) is not None}, qty=float(p["qty"])) for p in pos.values()])
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    json.dump(out, open(a.out, "w"), separators=(",", ":"))
    print("forecast for %s made from the close of %s: value %.0f SEK, %d holdings (%d by the model)" % (cur, base_dates[-1], total, len(rows), out["model_covered"]))
    for k, v in months.items():
        print(k, "%+.2f%% %+.0f SEK" % (v["pct"] * 100, v["sek"]), "high", (v.get("hi") or {}).get("date"), (v.get("hi") or {}).get("pct"), "low", (v.get("lo") or {}).get("date"), (v.get("lo") or {}).get("pct"))


if __name__ == "__main__":
    main()
