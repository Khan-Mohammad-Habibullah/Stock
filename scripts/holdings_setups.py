#!/usr/bin/env python3
"""Daily rebuild of the two holdings tables on the My holdings tab -> data/holdings_setups.json and data/holdings_log.json (NEW files).

  * "Rise setups in your holdings (+20% within 42 trading days)": which of my stock holdings had one of the twelve setups of "Setups before 20% rises"
    on one of their last 10 completed trading days, with the same levels, estimate, target, typical date and deadline as Table C.
  * "Fall patterns in your holdings (−20% within two months)": the same for the fall rules (all six; the page marks those that did not pass the test).
  * "Finished setups in your holdings" -> data/holdings_setups_done.json: a row whose deadline has passed stays in its table while it still
    matches; otherwise it moves to this list with everything it showed on its last day in the table (columns, setups or rules, conditions,
    signal strength, estimates, levels and the forecast columns), which table it came from and whether it reached the goal by the deadline
    (a close at least 20% above / below the setup-day close within the 42 trading days), judged on the same daily closes.
  * "Finished setups" of Table C on the Strategy tab -> data/setups_done.json (Table D: data/setups_done_m1.json): the same for the stocks of
    Table C, which leave it when their deadline passes (table_done()).

Readings: TradingView's screener (type, latest close, RSI, MACD, averages, ATR, 52-week high, volume, market value, next earnings) for every
holding; the history behind the rules from the same adjusted Yahoo daily bars as the rest of the board. A holding whose latest Yahoo close
differs from TradingView's by more than 1%, or whose latest bar is not its market's latest trading day, is flagged "data mismatch" and skipped.
Only completed daily candles are used. This script only READS the existing setups files and modules; it never writes to them.

  python3 scripts/holdings_setups.py [--dump FILE (offline test)] [--force] [--now ISO]
"""
import argparse
import datetime
import json
import os
import sys
import zoneinfo

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import board_lib as L
import careful as CP                # Careful picks and the price-based status (22 Dec 2026)
import exchange_calendar as XC
import holdings_falls as HF
import holdings_forecast as FC
import edge_features as EF
import edge_model as EM
import goals as G
import setups_daily as SDLY          # read-only: the 'why it matches' texts
import setups_data as SD
import setups_lib as SL
import setups_model as SM
import setups_live as LV           # the page's live setup matching: a short window of each stock's bars

STO = zoneinfo.ZoneInfo("Europe/Stockholm")
OUT, LOG, STUDY, HSTUDY, PORT = "data/holdings_setups.json", "data/holdings_log.json", "data/setups_study.json", "data/holdings_study.json", "data/portfolio.json"
LIVE_OUT = "data/setups_live.json"   # written by the m2 run only: the inputs of the page's live setup matching (scripts/setups_live.py)
SETUPS_CUR, CFC_OUT = "data/setups.json", "data/setups_forecast.json"
DONE = "data/holdings_setups_done.json"   # finished rows (deadline passed, no longer matching) and the last snapshot of every listed row
CDONE = "data/setups_done.json"   # finished rows of Table C on the Strategy tab (data/setups_done_m1.json: Table D): see table_done()
CAREFUL = "data/careful_picks.json"   # Careful picks: every rise row (holdings) and Table C candidate that passed all six checks, judged at its deadline (scripts/careful.py)
EDGE_FILE = "data/edge_model.json"   # the stronger rise/fall model (edge_model.py, written by holdings_study.py)   # Table C's candidates (read only) and their forecast (written)
SCHEMA = 3
TV_COLS = ["name", "description", "type", "exchange", "country", "currency", "close", "open", "high", "low", "volume", "RSI", "MACD.macd", "MACD.signal",
           "ATR", "SMA50", "SMA200", "price_52_week_high", "average_volume_60d_calc", "market_cap_basic", "earnings_release_next_date",
           "Recommend.MA", "Recommend.Other", "Recommend.All"]   # TradingView's technical ratings (moving averages, oscillators, summary)
TV_MIN = ["name", "description", "type", "exchange", "country", "currency", "close", "volume", "RSI", "MACD.macd", "MACD.signal", "SMA50", "SMA200",
          "market_cap_basic", "earnings_release_next_date"]
MISMATCH = 0.01
SESSION = {"USA": (570, 960), "Canada": (570, 960), "Sweden": (540, 1050), "Denmark": (540, 1050), "Norway": (540, 1050), "Germany": (540, 1050),
           "Finland": (600, 1110)}   # regular session in the exchange's own time, minutes after midnight


def use_live_tv(fcm, tvr, live_now, tvc, close):
    """Which TradingView ratings feed the forecast: TradingView's own (live screener values) when the recomputed ones were shown to agree
    closely with them (correlation 0.8+ in the monthly study), the market is closed and TradingView's close is the same candle; else the recomputed ones."""
    ag = (fcm or {}).get("tv_agreement") or {}
    good = all((ag.get(k) or {}).get("corr", 0) >= 0.8 for k in ("ma", "osc"))
    if good and not live_now and tvr.get("tv_ma") is not None and tvr.get("tv_osc") is not None and tvc and close and abs(close / tvc - 1) <= 0.005:
        return "tradingview"
    return "recomputed"


def in_session(mk, tzname, now):
    """True while the exchange is trading (plus 20 minutes for the closing prices to settle): TradingView's close is then a live price."""
    t = now.astimezone(zoneinfo.ZoneInfo(tzname or "UTC"))
    if not XC.is_open(mk, t.date()):
        return False
    o, c = SESSION[mk]
    return o <= t.hour * 60 + t.minute < c + 20
fmt = SDLY.fmt


def tv_scan(syms):
    """TradingView screener readings for the given symbols. Falls back to a shorter column list if a column is refused."""
    for cols in (TV_COLS, TV_MIN):
        try:
            out = {}
            for i in range(0, len(syms), 200):
                j = L.retry(L.scan, {"symbols": {"tickers": syms[i:i + 200]}, "columns": cols})
                for x in j.get("data") or []:
                    d = dict(zip(cols, x["d"]))
                    out[x["s"]] = d
            return out, cols
        except Exception as e:
            last = e
    raise last


def num(x):
    return float(x) if isinstance(x, (int, float)) and not (isinstance(x, float) and np.isnan(x)) else None


def runs_in_window(df, keys, W=HF.WINDOW):
    """For each setup key: the days it matched within the last W bars and the start of each run. Returns {k: dict}."""
    n = len(df)
    lo = max(0, n - W)
    out = {}
    for k in keys:
        f = df[k].values.astype(bool)
        days = [i for i in range(lo, n) if f[i]]
        if not days:
            continue
        starts = []
        for i in days:
            if i == 0 or not f[i - 1]:
                starts.append(i)
        first = days[0]
        run_start = first
        while run_start > 0 and f[run_start - 1]:
            run_start -= 1
        out[k] = dict(days=days, starts_in=[s for s in starts if s >= lo], run_start=run_start, first=first, last=days[-1], today=bool(f[n - 1]))
    return out


def vbucket(edges, rv):
    if rv is None or np.isnan(rv):
        return None
    e = np.array(edges, float)
    e[0], e[-1] = -1, 99
    return int(np.clip(np.searchsorted(e, rv, side="right") - 1, 0, len(e) - 2))


STILL_P = 0.55   # "Still matching" by chance (11 Dec 2026): the chance now of the goal strictly above this ...
STILL_SHARE = (7, 10)   # ... and strictly more than 7 of 10 of the conditions of a setup (fall rule) met on the setup day still met


def still_pick(cands, p):
    """A row that no longer meets every condition of a listed setup (fall rule) is still shown as "Still matching" when its chance now of
    the goal (the daily re-check, edge_live.p) is above STILL_P and more than 70% of the conditions of one of the setups (rules) it met on
    its setup day are met on the latest close. cands: [(key, met now, total)]; the setup with the highest share met (ties: more met).
    Returns dict(setup, met, tot, p) or None."""
    if p is None or not p > STILL_P:
        return None
    best = None
    for k, m, t in cands:
        if t > 0 and m * STILL_SHARE[1] > t * STILL_SHARE[0] and (best is None or m * best[2] > best[1] * t or (m * best[2] == best[1] * t and m > best[1])):
            best = (k, m, t)
    return dict(setup=best[0], met=int(best[1]), tot=int(best[2]), p=round(float(p), 3)) if best else None


def met_on(row, order, rules):
    """every setup's (or rule's) count of conditions met on one day (a row of the stock's frame): {key: [met, total]}"""
    out = {}
    for k in order:
        v = row.get(k + "_met")
        out[k] = [int(v) if v is not None and v == v else 0, len(rules[k]["conds"])]
    return out


def cond_list(rules, k, r, valfn):
    out = []
    for ck, text, _ in rules[k]["conds"]:
        ok = bool(r["%s_%s" % (k, ck)])
        out.append(dict(t=text, ok=ok, v=valfn(k, ck, r) if valfn else ""))
    return out


def fall_value(k, ck, r):
    pc = lambda x: "%+.1f%%" % (x * 100)
    try:
        return {"t50": "%s vs 50-day" % pc(r.vs50), "t200": "%s vs 200-day" % pc(r.vs200),
                "macd": "MACD histogram %+.2f%% of price (day before %+.2f%%)" % (r.macdh * 100, r.macdh_1 * 100),
                "low40": "close %.4g, lowest close of previous 40 sessions %.4g" % (r.c, r.ll40), "vol": "volume %.1f× average" % r.vr,
                "fail": "close %.4g, 40-day high %.4g" % (r.c, r.hh40), "rsi": "RSI %.0f" % r.rsi, "slope": "50-day %s over 10 sessions" % pc(r.slope50),
                "atr5": "daily range %.1f%%" % (r.atr * 100), "ext": "%s vs 50-day" % pc(r.vs50),
                "wash": "%.0f%% of the market's stocks above their 50-day average" % (r.breadth * 100),
                "mkt_dn": "%.0f%% of the market's stocks above their 50-day average, %.0f%% 10 trading days earlier" % (r.breadth * 100, r.breadth10 * 100)}.get(ck, "")
    except Exception:
        return ""


def outcome(df, snap):
    """Did the row reach its goal by the deadline? Closes after the setup day up to and including the deadline (the same daily closes as the table)."""
    if df is None:
        return None
    rise = snap["side"] == "rise"
    c0 = float(snap["setup_close"])
    w = df[(df.date > pd.Timestamp(snap["setup_day"])) & (df.date <= pd.Timestamp(snap["deadline"]))]
    if not len(w):
        return None
    cl = w.c.astype(float).values
    ds = w.date.dt.strftime("%Y-%m-%d").values
    goal = c0 * (1 + SL.RISE) if rise else c0 * (1 - HF.FALL)
    hit = np.where(cl >= goal)[0] if rise else np.where(cl <= goal)[0]
    j = int(np.argmax(cl)) if rise else int(np.argmin(cl))
    return dict(achieved=bool(len(hit)), hit_date=(ds[hit[0]] if len(hit) else None), hit_after=(int(hit[0]) + 1 if len(hit) else None),
                goal=fmt(goal), best=fmt(cl[j] / c0 - 1), best_close=fmt(cl[j]), best_date=ds[j], end_close=fmt(cl[-1]), end_date=ds[-1],
                end_chg=fmt(cl[-1] / c0 - 1), sessions=len(cl), complete=bool(ds[-1] >= snap["deadline"]))


CC_MIN = 20    # judged setups in a group before the side-by-side record can switch it back to the champion
CC_LAG = 2     # the record counts only rows logged within 2 trading days of their setup day (as the other live records)


def cc_state(LOGD, EDGE, local):
    """The side-by-side live record of champion and challenger (log entries cc_rise / cc_fall: one per listed row and setup day, with both
    models' setup-day chance and tag and which one was shown, judged at the deadline), by side and group. A group that uses the challenger
    goes back to the champion when, after CC_MIN judged setups in it, the challenger's tags reached the goal less often than the champion's
    tags on the same rows; the switch (log entry cc_switch) holds until the next monthly study."""
    built = (EDGE or {}).get("built")
    rec, switched = {}, {}
    for side in ("rise", "fall"):
        groups = ((EDGE or {}).get("setup_" + side) or {}).get("groups") or {}
        for g in EM.GROUPS:
            es = [e for e in LOGD if e.get("kind") == "cc_" + side and e.get("grp") == g and e.get("lag", 99) <= CC_LAG]
            done = [e for e in es if e.get("status") in ("hit", "missed")]

            def t(who):
                tg = [e for e in done if (e.get(who) or {}).get("tag")]
                h = sum(e["status"] == "hit" for e in tg)
                return dict(n=len(tg), hits=h, rate=(h / len(tg) if tg else None))
            c_, x_ = t("champion"), t("challenger")
            bad = bool(len(done) >= CC_MIN and c_["n"] and x_["n"] and x_["rate"] < c_["rate"])
            key = side + "|" + g
            sw = [e for e in LOGD if e.get("kind") == "cc_switch" and e.get("key") == key and e.get("study_built") == built]
            if bad and (groups.get(g) or {}).get("use") == "challenger" and not sw and built:
                e_ = dict(kind="cc_switch", key=key, side=side, grp=g, study_built=built, date=local.date().isoformat(), champion=c_, challenger=x_,
                          judged=len(done), status="info", sym="", setup_day="", first_seen=local.date().isoformat())
                LOGD.append(e_)
                sw = [e_]
            switched[key] = bool(sw)
            rec[key] = dict(logged=len(es), judged=len(done), champion=c_, challenger=x_, shown_challenger=sum(1 for e in es if e.get("shown") == "challenger"),
                            since=min([e["first_seen"] for e in es] or [None]), switched=bool(sw), switched_on=(sw[0]["date"] if sw else None), worse=bad)
    return dict(rec=rec, switched=switched, built=built)


def cc_summary(EDGE, CCX):
    """For the notes under the setup tables: which model each group uses, the study's before-and-after numbers and the live record."""
    if not EDGE or not EDGE.get("learn"):
        return None
    out = dict(study_built=EDGE.get("built"), max_lag=CC_LAG, learn={k: EDGE["learn"].get(k) for k in ("kept", "dropped", "rank_from", "rank_to", "rank_asked", "list_date", "used", "study", "by_market", "survivorship")},
               min_judged=CC_MIN, sides={})
    for side in ("rise", "fall"):
        m = EDGE.get("setup_" + side) or {}
        G = m.get("groups") or {}
        sd = {}
        for g in EM.GROUPS:
            x = G.get(g) or {}
            keep = lambda r: {k: r.get(k) for k in ("n", "base", "brier", "auc", "mean_chance", "strong", "very_strong")} if r else None
            key = side + "|" + g
            sd[g] = dict(label=EM.GROUP_TXT[g], study_use=x.get("use", "champion"), use=("champion" if CCX["switched"].get(key) else x.get("use", "champion")),
                         n=x.get("n"), stocks=x.get("stocks"), champion=keep(x.get("champion")), challenger=keep(x.get("challenger")),
                         tests=x.get("tests"), by_vol=x.get("by_vol"), record=CCX["rec"].get(key))
        sd["challenger_direction_use"] = bool(((m.get("challenger") or {}).get("direction") or {}).get("use"))
        sd["challenger_live_passed"] = bool(((m.get("challenger") or {}).get("live") or {}).get("passed"))
        out["sides"][side] = sd
    return out


def table_status(ms, n, target):
    """Where a listed Table C (D) stock stands on the rebuild's latest close, as the page's Status column shows it without a live price:
    reached (a close at the target since the setup day), below (a close under a listed setup's invalidation level), still (a listed setup fully
    met, or kept by its chance now: still_by_chance), otherwise holding (the latest close at or above the setup-day close) or below_sd (scripts/careful.py;
    "gone", no longer matching, until 22 Dec 2026)."""
    tgt = target
    n = n or {}
    lc = n.get("close")
    if lc is None:
        lc = ms[0].get("close")
    sd_ok = bool(n) and n.get("setup_day") == ms[0].get("stock_entry_bar")
    vals = [x for x in (lc, n.get("max_close") if sd_ok else None) if x is not None]
    hi = max(vals) if vals else None
    if tgt is not None and hi is not None and hi >= tgt:
        return "reached"
    if lc is not None and any(m.get("invalid") is not None and lc < m["invalid"] for m in ms):
        return "below"
    if n and n.get("match"):
        if any(n["match"].get(m["setup"]) for m in ms):
            return "still"
    elif any(m.get("matching") is not False for m in ms):
        return "still"
    if n and n.get("still_by_chance"):
        return "still"
    c0 = ms[0].get("stock_entry_close")
    if lc is None or c0 is None:
        return "gone"
    return CP.holding_status("rise", float(lc), float(c0))


def table_done(CD, SCUR, cfc, frame_of, last_bar, local):
    """Finished setups of Table C (Table D): every rebuild keeps the last snapshot of each listed stock (one row per stock and setup day, as the
    table groups it: its listed setups with their conditions and levels, the estimate, target, typical date, deadline, the signal strength and
    forecast of setups_forecast.json, and its status on the latest close). A stock leaves the table when its deadline passes (42 trading days
    after the setup day; 21 for Table D), and one still matching then starts a new case with a new setup day. A snapshot no longer in the list
    whose deadline has passed moves to the finished list with whether it reached the goal by the deadline (a close at least 20% (10%) above
    the setup-day close within the 42 (21) trading days), judged on the same daily closes. Returns (moved, listed)."""
    groups = {}
    for c in SCUR.get("candidates", []):
        if c.get("complete") and c.get("stock_entry_bar") and c.get("stock_entry_close"):
            groups.setdefault(c["sym"], []).append(c)
    seen = local.date().isoformat()
    cur_keys = set()
    for s_, ms in groups.items():
        ms = sorted(ms, key=lambda c: (-(c["rate"] if c.get("rate") is not None else -1), SL.LIST.index(c["setup"]) if c["setup"] in SL.LIST else 99))
        c0 = ms[0]
        k_ = s_ + "|" + c0["stock_entry_bar"]
        cur_keys.add(k_)
        h = cfc.get(s_) or {}
        n = h.get("now") or {}
        old = CD["pending"].get(k_) or {}
        st = table_status(ms, n, c0.get("target"))
        CD["pending"][k_] = dict(
            side="rise", sym=s_, name=c0.get("name"), market=c0.get("market"), cur=c0.get("cur"), size=c0.get("size"), rank=c0.get("rank"),
            setup_day=c0["stock_entry_bar"], setup_close=c0["stock_entry_close"], target=c0.get("target"), typ=c0.get("typ"), deadline=c0.get("deadline"),
            est=c0.get("est"), best=c0.get("best_setup") or c0["setup"], earnings_next=c0.get("earnings_next"),
            first_seen=min(m.get("first_seen") or seen for m in ms),
            setups=[dict(setup=m["setup"], rate=m.get("rate"), n=m.get("n_hist"), matching=m.get("matching"), met=m.get("met"), total=m.get("total"),
                         conds=m.get("conds"), missing=m.get("missing"), first_seen=m.get("first_seen"), entry_close=m.get("entry_close"), bar_date=m.get("bar_date"),
                         now_met=(n.get("met") or {}).get(m["setup"]),
                         levels=dict(breakout=m.get("breakout"), support=m.get("support"), resistance=m.get("resistance"), invalid=m.get("invalid"))) for m in ms],
            last_close=(n.get("close") if n.get("close") is not None else c0.get("close")), last_date=(n.get("date") or c0.get("bar_date")),
            max_since=n.get("max_close"), min_since=n.get("min_close"), status=st,
            **(dict(still_by_chance=True, still_chance=n.get("still_chance")) if st == "still" and n.get("still_by_chance") else {}),
            edge=(h.get("edge") if h.get("edge") is not None else old.get("edge")),
            fc_snap=(dict(last_close=h["last_close"], last_date=h["last_date"], fc=h["fc"]) if h.get("fc") else old.get("fc_snap")),
            list_built=SCUR.get("built_local"), seen=seen)
    moved = 0
    for k_, snap in list(CD["pending"].items()):
        if k_ in cur_keys or not snap.get("deadline"):
            continue
        df_ = frame_of(snap["sym"])
        last = df_.date.iloc[-1].strftime("%Y-%m-%d") if df_ is not None else last_bar.get(snap.get("market")) or seen
        if snap["deadline"] > last:
            continue   # not listed now (data gap, or left the stock list) but the deadline is still ahead: it can come back
        out_ = outcome(df_, snap)
        if out_ is None:   # no daily bars any more: judged on what the table last showed
            out_ = dict(achieved=snap.get("status") == "reached", from_snapshot=True, complete=False,
                        best=(fmt(snap["max_since"] / snap["setup_close"] - 1) if snap.get("max_since") else None))
        CD["done"].append(dict(snap, outcome=out_, moved=seen, end_status=snap.get("status")))
        del CD["pending"][k_]
        moved += 1
    CD["done"].sort(key=lambda e: (e["deadline"], e["sym"]), reverse=True)
    return moved, len(groups)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--now")
    ap.add_argument("--out")
    ap.add_argument("--log")
    ap.add_argument("--done")
    ap.add_argument("--hstudy")
    ap.add_argument("--cfc", help="forecasts for the current candidates of Table C (Strategy tab)")
    ap.add_argument("--cdone", help="finished rows of Table C (Strategy tab): the last snapshot of every listed stock and the stocks whose deadline has passed")
    ap.add_argument("--edge", help="the setup-day model and its daily re-check (written monthly by holdings_study.py)")
    ap.add_argument("--setups", help="Table C's current candidates (read only)")
    ap.add_argument("--study", help="the setups study (success rates, estimate model)")
    ap.add_argument("--careful", help="Careful picks: the log of every pick, judged at its deadline (scripts/careful.py)")
    ap.add_argument("--goal", default="m2", help="m2: the tables for 20%% within 42 trading days (files as named above); m1: the one-month "
                    "tables, 10%% within 21 trading days (every file with _m1: holdings_setups_m1.json, ..., setups_forecast_m1.json for Table D)")
    a = ap.parse_args()
    G.use(a.goal)
    for k_, v_ in (("out", OUT), ("log", LOG), ("done", DONE), ("hstudy", HSTUDY), ("cfc", CFC_OUT), ("cdone", CDONE), ("edge", EDGE_FILE), ("setups", SETUPS_CUR), ("study", STUDY), ("careful", CAREFUL)):
        if getattr(a, k_) is None:
            setattr(a, k_, G.path(v_))
    now = datetime.datetime.fromisoformat(a.now) if a.now else datetime.datetime.now(datetime.timezone.utc)
    local = now.astimezone(STO)
    prev = json.load(open(a.out)) if os.path.exists(a.out) else None
    forced = a.force or os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
    if not forced:
        if local.hour * 60 + local.minute < 6 * 60 + 15:
            print("before 06:15 Stockholm; a later run will do it"); return
        if prev and prev.get("built_local", "")[:10] == local.date().isoformat() and prev.get("built_local", "")[11:16] >= "06:15":
            print("already rebuilt today"); return
    study = json.load(open(a.study))
    hstudy = json.load(open(a.hstudy)) if os.path.exists(a.hstudy) else None
    if a.goal != "m2" and not (hstudy or {}).get("forecast") and os.path.exists(HSTUDY):
        hstudy = dict(hstudy or {}, forecast=json.load(open(HSTUDY)).get("forecast"))     # the forecast columns do not depend on the goal: the original study's model
    stats = {(s["setup"], s["market"]): s for s in study["stats"]}
    srate = lambda k: (stats[(k, "All")]["hits"] / stats[(k, "All")]["n"]) if (k, "All") in stats and stats[(k, "All")].get("rate") is not None else None
    model = study.get("model")
    PF = json.load(open(PORT))
    LOGD = json.load(open(a.log)) if os.path.exists(a.log) else []
    pos = {p["sym"]: p for p in PF["positions"]}
    if os.path.exists(a.done):
        DS = json.load(open(a.done))
    else:   # first run: the rows of the last rebuild are the starting snapshots, so the ones whose deadline has just passed are not lost
        DS = dict(pending={}, done=[])
        if prev and prev.get("schema") == SCHEMA:
            pf = {h["sym"]: h for h in prev.get("stocks", [])}
            for side_, key_ in (("rise", "up"), ("fall", "fall_all")):
                for r in prev.get(key_) or []:
                    h = pf.get(r["sym"])
                    DS["pending"][side_ + "|" + r["sym"] + "|" + r["setup_day"]] = dict(r, side=side_, seen=prev.get("built_local", "")[:10],
                        fc_snap=(dict(last_close=h["last_close"], last_date=h["last_date"], fc=h["fc"]) if h and h.get("fc") else None))
    CPD = json.load(open(a.careful)) if os.path.exists(a.careful) else dict(picks=[])
    log_syms = sorted(({e["sym"] for e in LOGD if e.get("status") == "open" and e.get("src") != "table"} | {v["sym"] for v in DS["pending"].values()}
                       | {e["sym"] for e in CPD["picks"] if e.get("status") == "open" and e.get("src") == "holdings"}) - set(pos))

    # ---- TradingView readings
    if a.dump:
        D = SD.load(a.dump)
        U = D["universe"]
        rawb = {s: dict(bars=list(zip([t * 86400 for t in v["t"]], v["o"], v["h"], v["l"], v["c"], v["v"])), tz=v["tz"]) for s, v in D["bars"].items()}
        uni = {d["sym"]: d for rows in U.values() for d in rows}
        tv = {}
        for s in list(pos) + log_syms:
            if s in rawb:
                u = uni.get(s) or dict(name=s.split(":")[1], description=pos.get(s, {}).get("name") or s, currency=pos.get(s, {}).get("cur"))   # a holding outside the market lists (test dumps)
                tv[s] = dict(name=u["name"], description=u["description"], type="stock", exchange=s.split(":")[0], country=u.get("country"), currency=u.get("currency"),
                             close=rawb[s]["bars"][-1][4], market_cap_basic=u.get("market_cap_basic"), earnings_release_next_date=u.get("earnings_release_next_date"))
            elif pos.get(s, {}).get("market", "").endswith("ETF"):
                tv[s] = dict(type="fund", description=pos[s]["name"], exchange=s.split(":")[0])
        tv_cols = TV_COLS
    else:
        tv, tv_cols = tv_scan(list(pos) + log_syms)
        if len(tv) < 0.5 * len(pos):
            raise SystemExit("TradingView returned readings for only %d of %d holdings; keeping the last good data" % (len(tv), len(pos)))
        U = SD.universe()
        rawb = None

    covered, not_covered = {}, []
    for s, p in pos.items():
        t = tv.get(s)
        ex = s.split(":")[0]
        if not t:
            not_covered.append(dict(sym=s, name=p["name"], reason="not found on TradingView")); continue
        if (t.get("type") not in ("stock", "dr")) or p.get("market", "").endswith("ETF"):
            not_covered.append(dict(sym=s, name=p["name"], reason="fund or ETF: the setups are measured on company shares")); continue
        mk = HF.MKT_OF_EXCHANGE.get(ex)
        if not mk:
            not_covered.append(dict(sym=s, name=p["name"], reason="listed on %s, a market the study does not cover" % ex)); continue
        covered[s] = dict(sym=s, name=p["name"], market=mk, tv=t)
    for s in log_syms:
        t = tv.get(s)
        ex = s.split(":")[0]
        if t and HF.MKT_OF_EXCHANGE.get(ex):
            covered.setdefault(s, dict(sym=s, name=t.get("description") or s, market=HF.MKT_OF_EXCHANGE[ex], tv=t, log_only=True))
    # the current candidates of Table C on the Strategy tab: their markets' stock lists are fetched too, so they get the same forecast as the holdings
    try:
        SCUR = json.load(open(a.setups))
        cand = {c["sym"]: c["market"] for c in SCUR.get("candidates", []) if c.get("market") in {m["k"] for m in SD.MARKETS}}
    except Exception:
        SCUR, cand = {}, {}
    need = sorted({c["market"] for c in covered.values()} | set(cand.values()))

    # ---- daily bars: the stock list of each needed market (for the market washout) and every covered holding
    if rawb is None:
        Uneed = {mk: U[mk] for mk in need if mk in U}
        rb, berr = SD.fetch_all(Uneed, years=2)
        rawb = {s: dict(bars=v["bars"], tz=v["tz"]) for s, v in rb.items()}
        for s, c in covered.items():
            if s in rawb:
                continue
            try:
                B, yt, tz = SD.bars_adj(dict(sym=s, close=c["tv"].get("close"), country=c["tv"].get("country")), years=2)
                rawb[s] = dict(bars=B, tz=tz)
            except Exception as e:
                c["err"] = str(e)[:140]
    uni_mk = {d["sym"]: mk for mk, rows in U.items() for d in rows if mk in need}
    bars, last_raw = {}, {}
    for s, v in rawb.items():
        B = v["bars"]
        if not B:
            continue
        last_raw[s] = B[-1]
        tz = zoneinfo.ZoneInfo(v["tz"] or "UTC")
        today_ex = now.astimezone(tz).date()
        while B and datetime.datetime.fromtimestamp(B[-1][0], datetime.timezone.utc).date() >= today_ex:
            B = B[:-1]   # a bar dated today is not finished
        if len(B) < 260:
            continue
        bars[s] = dict(t=[b[0] // 86400 for b in B], o=[b[1] for b in B], h=[b[2] for b in B], l=[b[3] for b in B], c=[b[4] for b in B], v=[b[5] for b in B])
    Fu = {s: SL.features(s, bars[s]) for s in uni_mk if s in bars}
    CTX = {}
    SL.add_washout(Fu, uni_mk, {d["sym"]: d.get("sector") for rows in U.values() for d in rows}, ctx=CTX)   # with the variants' market context
    br = pd.concat([pd.DataFrame({"mk": uni_mk[s], "date": df.date.values, "breadth": df.breadth.values}) for s, df in Fu.items()]).drop_duplicates(["mk", "date"]).set_index(["mk", "date"]).breadth
    # the stronger rise/fall model (edge_model.py, fitted monthly): market medians of the 1- and 3-month returns for its inputs
    EDGE = json.load(open(a.edge)) if os.path.exists(a.edge) else None
    M_edge = None
    if EDGE:
        xs = []
        for s_, f_ in Fu.items():
            lc_ = np.log(f_.c.astype(float))
            xs.append(pd.DataFrame({"market": uni_mk[s_], "date": f_.date.values, "r21": (lc_ - lc_.shift(21)).values, "r63": (lc_ - lc_.shift(63)).values}))
        M_edge = pd.concat(xs, ignore_index=True).groupby(["market", "date"])[["r21", "r63"]].median()

    # live record of the tags (logged within 2 trading days of their setup day, judged at the deadline); a side's tags are suspended when,
    # after 20 judged cases, they reached the goal less often than all setup days did on the check years
    LIVE_LAG_T = 2
    live_tags, suspended = {}, {}
    for side_ in ("rise", "fall"):
        es = [e for e in LOGD if e.get("kind") == "tag_" + side_ and e.get("lag", 99) <= LIVE_LAG_T]
        done = [e for e in es if e.get("status") in ("hit", "missed")]
        base = (((EDGE or {}).get("setup_" + side_) or {}).get("check") or {}).get("all", {}).get("hit")
        rate = float(np.mean([e["status"] == "hit" for e in done])) if done else None
        suspended[side_] = bool(len(done) >= 20 and base is not None and rate < base)
        live_tags[side_] = dict(logged=len(es), judged=len(done), hits=sum(e["status"] == "hit" for e in done), rate=rate,
                                avg_p=(float(np.mean([e["p"] for e in done])) if done else None), base=base, suspended=suspended[side_],
                                by_tag={t: dict(judged=len([e for e in done if e["tag"] == t]), hits=sum(e["status"] == "hit" for e in done if e["tag"] == t)) for t in ("very_strong", "strong")})

    # ---- champion and challenger (edge_model.study_challenger): each row uses the model the monthly study adopted for its group (a = the
    # study stocks and Table C / D candidates, b = other stocks, c = holdings outside the study list), unless the side-by-side live record
    # switched the group back to the champion (cc_state)
    CCX = cc_state(LOGD, EDGE, local)

    def mview(side, sym, holding=True, top=False):
        if not EDGE:
            return EDGE, "champion", None
        g = EM.group_of(EDGE, sym, holding=holding, top=top)
        M_, which = EM.view(EDGE, side, g, switched=CCX["switched"].get(side + "|" + g, False))
        return M_, which, g

    def _setup_edge(M_, df_, i, side):
        p, tag = EM.score_setup(M_, df_.iloc[[i]], side)
        if suspended.get(side):
            tag = None
        out_ = dict(p=round(p, 3), tag=tag, strong=bool(tag))
        # the direction check (edge_model.direction): where it is in use, a tier counts only if the goal's chance is clearly larger than
        # the chance of the opposite move on the same setup day; a row in a tier that fails it shows Normal, "direction unclear"
        dr = EM.direction(M_, df_.iloc[[i]], side)
        if dr:
            out_.update(opp=dr["opp"], share=dr["share"], dir_cut=dr["cut"], dir_use=dr["use"])
            if dr["use"] and tag and not dr["ok"]:
                out_.update(tag=None, strong=False, unclear=tag)
        return out_

    def edge_at(df_, i, side, now=False, sym=None, holding=True, top=False):
        """The table's goal only (a 20% rise for the rise table, a 20% fall for the fall table): on the setup day the chance from the
        setup-day model and its tag (Very strong / Strong, only where that tier held up on the check years); for the latest close (now=True)
        the chance from the all-days model. With a challenger in the model file, cc holds both models' chance and tag and which is shown."""
        if not EDGE:
            return None
        if not now and EDGE.get("setup_" + side):
            M_, which, g = mview(side, sym, holding, top)
            out_ = _setup_edge(M_, df_, i, side)
            XV = EM.challenger_view(EDGE, side)
            if XV is not None:
                c_ = out_ if which == "champion" else _setup_edge(EDGE, df_, i, side)
                x_ = out_ if which == "challenger" else _setup_edge(XV, df_, i, side)
                ec_, ex_ = EM.estimate(EDGE, side, df_.iloc[[i]]), EM.estimate(XV, side, df_.iloc[[i]])
                out_["cc"] = dict(grp=g, shown=which, champion=dict(p=c_["p"], tag=c_["tag"], est=(ec_ or {}).get("est")), challenger=dict(p=x_["p"], tag=x_["tag"], est=(ex_ or {}).get("est")))
            return out_
        pr, pf = EM.score(EDGE, df_.iloc[[i]])
        return dict(p=round(float(pr[0] if side == "rise" else pf[0]), 3))

    # the daily re-check of listed rows (edge_model.study_live): the chance now of reaching the row's own target by its deadline, and the tag
    # that still holds (a tier is kept only while the chance now is at or above its cut-off). Its own live record (one entry per tagged row
    # and day, judged at the deadline) suspends a side's re-checked tags if, after 20 judged setups, they reached the target less often than
    # all listed rows did on the check years.
    live_rec, live_susp = {}, {}
    for side_ in ("rise", "fall"):
        es = [e for e in LOGD if e.get("kind") == "live_" + side_]
        done = [e for e in es if e.get("status") in ("hit", "missed")]
        lvm = (((EDGE or {}).get("setup_" + side_) or {}).get("live") or {})
        base = lvm.get("base_check")
        nset = len({(e["sym"], e["setup_day"]) for e in done})
        rate = float(np.mean([e["status"] == "hit" for e in done])) if done else None
        live_susp[side_] = bool(nset >= 20 and base is not None and rate < base)
        live_rec[side_] = dict(logged=len(es), judged=len(done), setups=nset, hits=sum(e["status"] == "hit" for e in done), rate=rate,
                               avg_p=(float(np.mean([e["p"] for e in done])) if done else None), base=base, suspended=live_susp[side_],
                               since=min([e["date"] for e in es] or [None]) if es else None,
                               by_tag={t: dict(judged=len([e for e in done if e["tag"] == t]), hits=sum(e["status"] == "hit" for e in done if e["tag"] == t)) for t in ("very_strong", "strong")})

    def edge_live(df_, sd, side, done_, sym=None, holding=True, top=False):
        """The chance now of the row's target by its deadline and the tag that still holds; None when the re-check is not in use.
        why: 'reached' (target already met), 'deadline' (past it), 'below' (the setup-day tag no longer holds: the chance now is under its cut-off).
        The re-check of the model the row uses (champion or challenger, mview)."""
        M_ = mview(side, sym, holding, top)[0]
        m_ = (M_ or {}).get("setup_" + side) or {}
        if not (m_.get("live") or {}).get("passed"):
            return None
        k_ = len(df_) - 1 - sd
        if done_:
            return dict(p=None, tag=None, why="reached")
        if k_ >= SL.HORIZON:
            return dict(p=None, tag=None, why="deadline")
        pr_ = EM.setup_raw(M_, df_.iloc[[sd]], side)
        p_, tag_ = EM.score_live(M_, side, pr_, float(df_.c.iloc[sd]), float(df_.c.iloc[-1]), float(df_.rv20.iloc[sd]), k_)
        if p_ is None:
            return None
        if live_susp.get(side):
            tag_ = None
        t0 = EM.score_setup(M_, df_.iloc[[sd]], side)[1]
        dr = EM.direction(M_, df_.iloc[[sd]], side)
        if dr and dr["use"] and not dr["ok"]:      # the direction check fails on the setup day: no tag, now or later
            return dict(p=round(p_, 3), tag=None, why=("direction" if t0 else None), k=int(k_))
        return dict(p=round(p_, 3), tag=tag_, why=("below" if t0 and not tag_ else None), k=int(k_))

    last_bar = {}
    for mk in need:
        ds = [Fu[s].date.iloc[-1] for s in Fu if uni_mk[s] == mk]
        if ds:
            last_bar[mk] = pd.Series(ds).mode().iloc[0]
    size_cut = {mk: sorted([d.get("market_cap_basic") or 0 for d in U[mk]], reverse=True)[29] for mk in need if mk in U and len(U[mk]) >= 30}

    rows_up, rows_fall, rows_fall_all, held, mism, notes = [], [], [], [], [], []
    passed = (hstudy or {}).get("fall", {}).get("passed", [])
    fmodels = (hstudy or {}).get("fall", {}).get("models", {})
    frules = (hstudy or {}).get("fall", {}).get("rules", {})
    # the fall variant (holdings_falls.FALL_VARIANTS): listed with its original rule; in the table of rules that passed the test when its original did
    passed_l = list(passed) + [v for v in HF.FALL_VARIANTS if HF.FALL_RULES[v]["of"] in passed and v in frules]
    all_l = [k for k in HF.FALL_LIST if k in HF.FALL_ORDER or k in frules]
    edges = (hstudy or {}).get("vb_edges")
    frames, evaluated, deferred = {}, 0, []
    for s, c in covered.items():
        mk, t = c["market"], c["tv"]
        if s not in bars:
            if not c.get("log_only"):
                e = c.get("err") or ""
                not_covered.append(dict(sym=s, name=c["name"], reason=("not enough daily history on Yahoo (%s; the rules need a year)" % e) if e.startswith("only") else
                                        "no daily history from Yahoo matching TradingView's price" + (" (%s)" % e if e else "")))
            continue
        df = Fu[s].copy() if s in Fu else SL.features(s, bars[s])
        if s not in Fu:      # a holding outside its market's list: that list's washout and market context, and its own sector
            SL.apply_context(df, mk, t.get("sector"), CTX)
        df = SL.apply_rules(df)
        for col in ("macdh", "h"):
            df[col + "_1"] = df[col].shift(1)
        df = HF.apply_fall_rules(df, HF.FALL_LIST)     # the six rules and the fall variant
        df = FC.add_inputs(df)
        if EDGE:
            df = EF.stock_features(df)
            df["market"] = mk
            df = EM.add_market(df, M_edge)
        frames[s] = df
        if c.get("log_only"):
            continue
        # ---- cross-check against TradingView
        tvc, lr = num(t.get("close")), last_raw.get(s)
        why = None
        live_now = in_session(mk, rawb[s].get("tz"), now)
        if live_now:
            deferred.append(c["name"])   # both prices are moving during the session; the scheduled morning run checks them
        if tvc and lr and not live_now and abs(lr[4] / tvc - 1) > MISMATCH:
            why = "latest close %.4g (Yahoo) against %.4g (TradingView): %+.1f%%" % (lr[4], tvc, (lr[4] / tvc - 1) * 100)
        elif mk in last_bar and df.date.iloc[-1] != last_bar[mk]:
            why = "latest daily bar %s, the market's latest trading day is %s" % (df.date.iloc[-1].date(), last_bar[mk].date())
        elif not tvc:
            why = "no close from TradingView"
        if why:
            mism.append(dict(sym=s, name=c["name"], market=mk, reason=why)); continue
        evaluated += 1
        n = len(df)
        r_now = df.iloc[-1]
        cap = num(t.get("market_cap_basic"))
        size = "Large" if (cap and mk in size_cut and cap >= size_cut[mk]) else "Mid"
        nxt = num(t.get("earnings_release_next_date"))
        nxt_d = datetime.datetime.fromtimestamp(nxt, datetime.timezone.utc).date().isoformat() if nxt and nxt > now.timestamp() else None
        tvr = dict(close=tvc, rsi=num(t.get("RSI")), macdh=((num(t.get("MACD.macd")) - num(t.get("MACD.signal"))) / tvc if num(t.get("MACD.macd")) is not None and num(t.get("MACD.signal")) is not None and tvc else None),
                   atr=(num(t.get("ATR")) / tvc if num(t.get("ATR")) and tvc else None), sma50=num(t.get("SMA50")), sma200=num(t.get("SMA200")),
                   hi52=num(t.get("price_52_week_high")), tv_ma=num(t.get("Recommend.MA")), tv_osc=num(t.get("Recommend.Other")), tv_all=num(t.get("Recommend.All")), vr=(num(t.get("volume")) / num(t.get("average_volume_60d_calc")) if num(t.get("volume")) and num(t.get("average_volume_60d_calc")) else None))
        comp = dict(close=fmt(r_now.c), rsi=fmt(r_now.rsi), macdh=fmt(r_now.macdh), atr=fmt(r_now.atr), sma50=fmt(r_now.sma50), sma200=fmt(r_now.sma200), hi52=fmt(r_now.hi52), vr=fmt(r_now.vr))
        common = dict(sym=s, name=c["name"], market=mk, cur=t.get("currency"), size=size, last_date=r_now.date.strftime("%Y-%m-%d"), last_close=fmt(r_now.c),
                      earnings_next=nxt_d, tv={k: fmt(v) for k, v in tvr.items()}, computed=comp)
        dates = df.date.dt.strftime("%Y-%m-%d").values

        # ---- upside: the twelve setups
        def make_up(W, sd):
            rsd = df.iloc[sd]
            ks = sorted(W, key=lambda k: (-(srate(k) if srate(k) is not None else -1), SL.LIST.index(k)))
            best = ks[0]
            sd_date = datetime.date.fromisoformat(dates[sd])
            # the estimate column: the signal-strength model's calibrated chance (capped, rounded) where the monthly study found it better than
            # the earlier estimate for this goal; otherwise the earlier estimate (setups_model) as before
            est = EM.estimate(mview("rise", s)[0], "rise", df.iloc[[sd]]) if EDGE else None
            if est is None:
                est = SM.estimate(model, set(ks), rsd, mk, size, srate(best)) if model else None
            dq = (stats.get((best, "All")) or {}).get("days_q")
            lv = SL.levels(best, df.iloc[W[best]["first"]])
            target = float(rsd.c) * (1 + SL.RISE)
            after = df.c.values[sd + 1:]
            mx = float(after.max()) if len(after) else None
            status = ("reached" if mx and mx >= target else "below" if lv["invalid"] and r_now.c < lv["invalid"] else "still" if any(W[k]["today"] for k in ks) else "gone")
            setups = []
            for k in ks:
                w = W[k]
                setups.append(dict(setup=k, rate=srate(k), n=(stats.get((k, "All")) or {}).get("n"), run_start=dates[w["run_start"]], first=dates[w["first"]], last=dates[w["last"]],
                                   days=[dates[i] for i in w["days"]], today=w["today"], conds=cond_list(SL.SETUPS, k, r_now, SDLY.cond_value),
                                   levels={kk: fmt(vv) for kk, vv in SL.levels(k, df.iloc[w["first"]]).items()}))
            el_ = edge_live(df, sd, "rise", status == "reached", sym=s)
            # "Still matching" by chance: no listed setup is fully met, but the chance now is above 55% and more than 70% of the conditions of a
            # setup met on the setup day still hold on the latest close
            msd = met_on(rsd, SL.LIST, SL.SETUPS)      # the conditions met on the setup day, the variants included (the page's counts)
            # "Still matching" by chance looks at the twelve original setups only, as before (a variant is met only with its original)
            sbc = still_pick([(k, int(r_now[k + "_met"]), v[1]) for k, v in msd.items() if k in SL.ORDER and v[1] > 0 and v[0] == v[1]], (el_ or {}).get("p")) if status == "gone" else None
            if sbc:
                status = "still"
            if status == "gone":      # the price-based status instead of "No longer matching" (scripts/careful.py)
                status = CP.holding_status("rise", float(r_now.c), float(rsd.c))
            return dict(common, setup_day=dates[sd], setup_close=fmt(rsd.c), days_since=int(n - 1 - sd), best=best, setups=setups, met_sd=msd, rv20=fmt(rsd.rv20),
                        **(dict(still_by_chance=True, still_chance=sbc) if sbc else {}),
                        est=(dict(est, n=(stats.get((best, "All")) or {}).get("n"), setup=best) if est else None),
                        target=fmt(target), typ=([XC.trading_days_after(mk, sd_date, max(1, int(round(q)))).isoformat() for q in dq] if dq else None),
                        deadline=XC.trading_days_after(mk, sd_date, SL.HORIZON).isoformat(), since=fmt(r_now.c / rsd.c - 1), max_since=fmt(mx),
                        levels={kk: fmt(vv) for kk, vv in lv.items()}, status=status, vb=(vbucket(edges, rsd.rv20) if edges else None),
                        edge=edge_at(df, sd, "rise", sym=s), edge_now=edge_at(df, n - 1, "rise", now=True), edge_live=el_)
        W = runs_in_window(df, SL.LIST, W=SL.HORIZON)     # listed until the deadline: any setup (or variant) that started within the last 42 trading days
        if any(w["starts_in"] for w in W.values()):
            rows_up.append(make_up(W, min(st for w in W.values() for st in w["starts_in"])))

        # ---- falls: the rules that passed the test (the table), and all six rules (shown only when asked for, marked as not passed)
        fres = lambda k: frules.get(k, {}).get("results", {}).get("all", {}).get("fall", {})
        rf = lambda k: fres(k).get("rate")
        # typical dates: the quartiles of the trading days past cases of the rule took to fall 20%, counted from this setup day
        fall_dates = lambda k, mk_, d0: ([XC.trading_days_after(mk_, d0, max(1, int(round(q)))).isoformat() for q in dq_] if (dq_ := frules.get(k, {}).get("days_q")) else None)
        def make_fall(Wf, sd):
            rsd = df.iloc[sd]
            ks = sorted(Wf, key=lambda k: (-(k in passed_l), -(rf(k) or -1), HF.FALL_LIST.index(k)))
            best = next((k for k in ks if k in HF.FALL_ORDER), ks[0])   # the six rules decide the estimate and the typical dates, as before (a variant comes with its original)
            sd_date = datetime.date.fromisoformat(dates[sd])
            lvl = float(HF.fall_level(df).iloc[sd])
            ef = EM.estimate(mview("fall", s)[0], "fall", df.iloc[[sd]]) if EDGE else None
            if ef is None:
                ef = HF.estimate(fmodels.get("fall"), set(ks), rsd, mk, size, rf(best))
            after = df.c.values[sd + 1:]
            mn1 = float(after[:HF.M2].min()) if len(after) else None
            status = ("fell" if mn1 and mn1 <= rsd.c * (1 - HF.FALL) else "above" if r_now.c > lvl else "still" if any(Wf[k]["today"] for k in ks) else "gone")
            el_ = edge_live(df, sd, "fall", status == "fell", sym=s)
            msd = met_on(rsd, HF.FALL_LIST, HF.FALL_RULES)     # the same "Still matching" by chance as the rise rows, for the fall rules (the variant's counts too)
            sbc = still_pick([(k, int(r_now[k + "_met"]), v[1]) for k, v in msd.items() if k in HF.FALL_ORDER and v[1] > 0 and v[0] == v[1]], (el_ or {}).get("p")) if status == "gone" else None
            if sbc:
                status = "still"
            if status == "gone":      # the price-based status instead of "No longer matching" (scripts/careful.py)
                status = CP.holding_status("fall", float(r_now.c), float(rsd.c))
            return dict(common, setup_day=dates[sd], setup_close=fmt(rsd.c), days_since=int(n - 1 - sd), best=best, any_passed=any(k in passed_l for k in ks), rv20=fmt(rsd.rv20),
                        met_sd=msd, **(dict(still_by_chance=True, still_chance=sbc) if sbc else {}),
                        rules=[dict(rule=k, passed=k in passed_l, rate=rf(k), n=fres(k).get("n"),
                                    run_start=dates[Wf[k]["run_start"]], days=[dates[i] for i in Wf[k]["days"]], today=Wf[k]["today"],
                                    conds=cond_list(HF.FALL_RULES, k, r_now, fall_value)) for k in ks],
                        typ=fall_dates(best, mk, sd_date),
                        est=ef, level=fmt(lvl), deadline=XC.trading_days_after(mk, sd_date, HF.M2).isoformat(),
                        since=fmt(r_now.c / rsd.c - 1), min_since=(fmt(float(after.min())) if len(after) else None), status=status,
                        edge=edge_at(df, sd, "fall", sym=s), edge_now=edge_at(df, n - 1, "fall", now=True), edge_live=el_,
                        vb=(vbucket(edges, rsd.rv20) if edges else None))
        for allowed, sink in ((passed_l, rows_fall), (all_l if frules else [], rows_fall_all)):
            Wf = runs_in_window(df, allowed, W=HF.M2) if allowed else {}     # listed until the deadline (42 trading days)
            if not any(w["starts_in"] for w in Wf.values()):
                continue
            sink.append(make_fall(Wf, min(st for w in Wf.values() for st in w["starts_in"])))

        # ---- after the deadline a row stays in its table while it still matches (same setup day, same target); otherwise it moves to
        # "Finished setups" (below). A stock listed again with a newer setup day finishes its older row.
        for key_, snap in list(DS["pending"].items()):
            if snap["sym"] != s or snap["deadline"] >= dates[-1]:
                continue
            side_ = snap["side"]
            sink = rows_up if side_ == "rise" else rows_fall_all
            if any(r["sym"] == s for r in sink) or (side_ == "fall" and not frules):
                continue
            idx = np.where(dates == snap["setup_day"])[0]
            if not len(idx):
                continue
            sd_c = int(idx[0])
            Wc = runs_in_window(df, SL.LIST if side_ == "rise" else all_l, W=n - sd_c)
            if not Wc:
                continue
            row = make_up(Wc, sd_c) if side_ == "rise" else make_fall(Wc, sd_c)
            if row["status"] == "still" and not row.get("still_by_chance"):   # a full match only (past the deadline there is no chance now)
                row["carried"] = True
                sink.append(row)

        # ---- re-entry: a stock whose row on a side has finished (moved to "Finished setups", or moving there today) comes back to that table
        # with a new setup day when it matches a setup (fall rule) again: the first day after its last day in the table on which it met one,
        # if that is within the window and the stock is not listed on that side otherwise. Without this, a stock that kept matching after its
        # row finished (for example because it had reached its target or fallen below its invalidation level) had no new run start, so the
        # window above never listed it again.
        def ended_on(side_, sink_):
            ends = [e.get("last_date") or e["deadline"] for e in DS["done"] if e["sym"] == s and e["side"] == side_]
            ends += [v.get("last_date") or v["deadline"] for v in DS["pending"].values() if v["sym"] == s and v["side"] == side_ and v["deadline"] < dates[-1]
                     and not any(r["sym"] == s and r["setup_day"] == v["setup_day"] for r in sink_)]
            return max(ends) if ends else None

        def reentry(side_, keys_, horizon_, sink_):
            keys_ = [k for k in keys_ if k in df]
            end = ended_on(side_, sink_) if keys_ else None
            if not end:
                return None
            f = df[keys_].fillna(False).astype(bool).any(axis=1).values
            for i in range(max(1, n - horizon_), n):
                if dates[i] > end and f[i]:
                    return i
            return None

        if not any(r["sym"] == s for r in rows_up):
            sd_r = reentry("rise", SL.ORDER, SL.HORIZON, rows_up)
            if sd_r is not None:
                row = make_up(runs_in_window(df, SL.LIST, W=n - sd_r), sd_r)
                row["reentry"] = True
                rows_up.append(row)
        for allowed, sink in ((passed_l, rows_fall), (all_l if frules else [], rows_fall_all)):
            if allowed and not any(r["sym"] == s for r in sink):
                sd_r = reentry("fall", allowed, HF.M2, rows_fall_all)
                Wr = runs_in_window(df, allowed, W=n - sd_r) if sd_r is not None else {}
                if Wr:
                    row = make_fall(Wr, sd_r)
                    row["reentry"] = True
                    sink.append(row)

        # ---- how many of each setup's and each fall rule's conditions the latest close meets (for the "k conditions met" filter)
        def near(order, rules, valfn):
            out = []
            for k in order:
                tot = len(rules[k]["conds"])
                met = int(r_now[k + "_met"])
                if 1 <= met < tot:
                    cl = cond_list(rules, k, r_now, valfn)
                    out.append([k, met, tot, "".join("1" if c["ok"] else "0" for c in cl), [c["v"] for c in cl]])
            return out

        fcm = (hstudy or {}).get("forecast")
        fc = None
        if fcm:
            one = df.iloc[[-1]].copy()
            one["market"] = mk
            tv_src = use_live_tv(fcm, tvr, live_now, tvc, float(r_now.c))
            if tv_src == "tradingview":   # TradingView's own ratings for the same (completed) candle, as on its chart
                one["tv_ma"], one["tv_osc"] = tvr["tv_ma"], tvr["tv_osc"]
            fc = FC.forecast(fcm, one, HF.FALL_ORDER)
            for x in fc:
                x["tv_source"] = tv_src
            ld = r_now.date.date()
            for x, h in zip(fc, FC.H):
                x["date"] = XC.trading_days_after(mk, ld, h).isoformat()
        held.append(dict(sym=s, name=c["name"], market=mk, cur=t.get("currency"), last_close=fmt(r_now.c), last_date=r_now.date.strftime("%Y-%m-%d"), fc=fc,
                         near_up=near(SL.ORDER, SL.SETUPS, SDLY.cond_value), near_fall=near(HF.FALL_ORDER, HF.FALL_RULES, fall_value),
                         met_up=met_on(r_now, SL.LIST, SL.SETUPS), met_fall=met_on(r_now, HF.FALL_LIST, HF.FALL_RULES)))

    # ---- forecasts for Table C's current candidates (same model and inputs as the holdings' forecast columns), written to their own file
    fcm_c = (hstudy or {}).get("forecast")
    cfc, cmiss, recent, still_cand, cc_cand = {}, [], {}, [], []
    for s, mk in sorted(cand.items()):
        if not fcm_c:
            break
        try:
            df = frames.get(s)
            if df is None:
                if s not in Fu:
                    cmiss.append(s)
                    continue
                df = SL.apply_rules(Fu[s].copy())
                for col in ("macdh", "h"):
                    df[col + "_1"] = df[col].shift(1)
                df = HF.apply_fall_rules(df)
                df = FC.add_inputs(df)
            one = df.iloc[[-1]].copy()
            one["market"] = mk
            f = FC.forecast(fcm_c, one, HF.FALL_ORDER)
            ld = one.date.iloc[0].date()
            for x, h in zip(f, FC.H):
                x["date"] = XC.trading_days_after(mk, ld, h).isoformat()
            # current status on the latest completed close (Table C's list can be older): does each listed setup still match,
            # and the highest and lowest close since the setup day (for "reached +20%" and "below invalidation")
            rs = [c for c in SCUR.get("candidates", []) if c.get("sym") == s]
            eb = min([c["stock_entry_bar"] for c in rs if c.get("stock_entry_bar")] or [None]) if rs else None
            last = df.iloc[-1]
            after = df[df.date > pd.Timestamp(eb)] if eb else df.iloc[0:0]
            now_s = dict(date=ld.isoformat(), close=fmt(last.c), match={c["setup"]: bool(last.get(c["setup"], False)) for c in rs if c.get("setup") in df},
                         met={c["setup"]: [int(last[c["setup"] + "_met"]), len(SL.SETUPS[c["setup"]]["conds"])] for c in rs if c.get("setup") in SL.SETUPS and c["setup"] + "_met" in df},
                         max_close=(fmt(after.c.max()) if len(after) else None), min_close=(fmt(after.c.min()) if len(after) else None), setup_day=eb)
            # signal strength, as in "Rise setups in your holdings": the setup-day chance of +20% and its tag, and the daily re-check
            ce = None
            if EDGE and eb and (df.date == pd.Timestamp(eb)).any():
                dfe = df
                if "market" not in dfe or "mom12_1" not in dfe:
                    dfe = EF.stock_features(df.copy())
                    dfe["market"] = mk
                    dfe = EM.add_market(dfe, M_edge)
                sd_c = int(np.where(dfe.date.values == np.datetime64(pd.Timestamp(eb)))[0][0])
                e0 = edge_at(dfe, sd_c, "rise", sym=s, holding=False, top=True)
                tgt_c = float(dfe.c.iloc[sd_c]) * (1 + SL.RISE)
                ce = dict(e0 or {}, setup_day=eb, live=edge_live(dfe, sd_c, "rise", bool(len(after) and after.c.max() >= tgt_c), sym=s, holding=False, top=True),
                          rv20=fmt(dfe.rv20.iloc[sd_c]))
                if (e0 or {}).get("cc") and rs[0].get("deadline"):
                    cc_cand.append(dict(sym=s, name=rs[0].get("name"), market=mk, setup_day=eb, entry_close=float(dfe.c.iloc[sd_c]), deadline=rs[0]["deadline"], cc=e0["cc"],
                                        lag=int(len(dfe) - 1 - sd_c)))
                # "Still matching" by chance, as in the holdings tables: no listed setup is fully met on the latest close, the goal is not reached,
                # the price is not under an invalidation level, the chance now is above 55% and more than 70% of a listed setup's conditions hold
                listed = sorted([c for c in rs if c.get("complete") and c.get("setup") in now_s["met"]], key=lambda c: -(c["rate"] if c.get("rate") is not None else -1))   # as the page lists them
                inval = [float(c["invalid"]) for c in listed if c.get("invalid") is not None]
                if listed and not any(now_s["match"].get(c["setup"]) for c in listed) and not (len(after) and after.c.max() >= tgt_c) and not any(float(last.c) < v for v in inval):
                    sbc_c = still_pick([(c["setup"],) + tuple(now_s["met"][c["setup"]]) for c in listed if c["setup"] in SL.ORDER], ((ce.get("live") or {}).get("p")))   # the twelve originals, as before
                    if sbc_c:
                        now_s.update(still_by_chance=True, still_chance=sbc_c)
                        still_cand.append(dict(sym=s, name=rs[0].get("name"), market=mk, setup_day=eb, date=ld.isoformat(), **sbc_c))
            cfc[s] = dict(last_close=fmt(one.c.iloc[0]), last_date=ld.isoformat(), fc=f, now=now_s, edge=ce)
            if mk not in recent:
                recent[mk] = [d.strftime("%Y-%m-%d") for d in df.date.iloc[-80:]]
        except Exception as e:
            cmiss.append(s)
            print("forecast for %s failed: %s" % (s, e))
    if cand:
        json.dump(dict(built=now.isoformat(timespec="minutes"), built_local=local.isoformat(timespec="minutes"), setups_built=SCUR.get("built_local"),
                       cut=(fcm_c or {}).get("cut"), stocks=cfc, missing=cmiss, recent_days=recent, live_recheck=live_rec.get("rise"),
                       edge=((lambda m_: {k: v for k, v in m_.items() if k not in ("coef", "mean", "std", "challenger", "groups")})((EDGE or {}).get("setup_rise") or {}) or None)),
                  open(a.cfc, "w"), separators=(",", ":"))
        print("Table C forecasts: %d of %d candidates (missing %s)" % (len(cfc), len(cand), ", ".join(cmiss) or "none"))

    # ---- finished setups of Table C (Table D with --goal m1), like "Finished setups" of the holdings tables
    if SCUR.get("candidates"):
        CD = json.load(open(a.cdone)) if os.path.exists(a.cdone) else dict(pending={}, done=[])
        frame_of = lambda s_: frames[s_] if s_ in frames else Fu.get(s_)
        m_, n_ = table_done(CD, SCUR, cfc, frame_of, {mk: d.strftime("%Y-%m-%d") for mk, d in last_bar.items()}, local)
        json.dump(dict(built=now.isoformat(timespec="minutes"), built_local=local.isoformat(timespec="minutes"), setups_built=SCUR.get("built_local"),
                       goal=a.goal, move=SL.RISE, horizon=SL.HORIZON, done=CD["done"], pending=CD["pending"]), open(a.cdone, "w"), separators=(",", ":"))
        print("Table %s finished rows: %d moved today, %d in all; %d listed stocks snapshotted" % ({"m2": "C", "m1": "D", "w2": "E", "w1": "F", "w1s": "G"}.get(a.goal, a.goal), m_, len(CD["done"]), n_))

    # ---- tagged holdings that move together (60-day daily returns, correlation 0.6 or more) count as one bet: they are shown as linked
    def cur_tag(r):
        """The tag shown now: the re-checked one when the re-check is in use, otherwise the setup-day tag."""
        return (r["edge_live"] or {}).get("tag") if r.get("edge_live") is not None else (r.get("edge") or {}).get("tag")

    def link_groups(rows):
        tagged = [r for r in rows if cur_tag(r) and r["sym"] in frames]
        if len(tagged) < 2:
            return
        R = pd.concat({r["sym"]: frames[r["sym"]].set_index("date").c.astype(float).pct_change().tail(60) for r in tagged}, axis=1)
        C = R.corr(min_periods=30)
        par = {r["sym"]: r["sym"] for r in tagged}
        def root(x):
            while par[x] != x:
                par[x] = par[par[x]]
                x = par[x]
            return x
        syms = [r["sym"] for r in tagged]
        for i_, a_ in enumerate(syms):
            for b_ in syms[i_ + 1:]:
                if pd.notna(C.loc[a_, b_]) and C.loc[a_, b_] >= 0.6:
                    par[root(a_)] = root(b_)
        name_of = {r["sym"]: r["name"] for r in tagged}
        for r in tagged:
            r["edge"]["linked"] = [name_of[x] for x in syms if x != r["sym"] and root(x) == root(r["sym"])]
    link_groups(rows_up)
    link_groups(rows_fall_all)

    # ---- Careful picks (scripts/careful.py): the rise rows of the holdings table and Table C's candidates that pass all six checks on the
    # latest close; each is logged once per stock, table and setup day and judged at its deadline (its own live record). "shown": the
    # monthly check (holdings_study careful) showed the list for this goal when it was logged.
    ne_up = {k: bool(v.get("no_edge")) for k, v in (study.get("setups") or {}).items()}
    cchk = (hstudy or {}).get("careful") or {}
    cshown = bool(cchk.get("shown"))
    picks = []
    for r in rows_up:
        ck = CP.checks(r.get("edge"), r.get("rv20"), [x["setup"] for x in r["setups"]], ne_up, r["status"], r["deadline"], r["last_date"], local.date().isoformat())
        if all(ck.values()):
            picks.append(dict(src="holdings", sym=r["sym"], name=r["name"], market=r["market"], setup_day=r["setup_day"], setup_close=r["setup_close"], target=r["target"],
                              deadline=r["deadline"], tier=CP.tier_of(r.get("edge")), tag_now=cur_tag(r), p=((r.get("edge_live") or {}).get("p") if r.get("edge_live") else (r.get("edge") or {}).get("p")),
                              status_at=r["status"], date=r["last_date"], setups=[x["setup"] for x in r["setups"]]))
    if SCUR.get("candidates"):
        for k_, snap in CD["pending"].items():
            if snap.get("seen") != local.date().isoformat() or snap.get("list_built") != SCUR.get("built_local"):
                continue       # not in today's list
            e_ = snap.get("edge") or {}
            ck = CP.checks(e_, e_.get("rv20"), [x["setup"] for x in snap["setups"]], ne_up, snap["status"], snap.get("deadline"), snap.get("last_date") or "", local.date().isoformat())
            if all(ck.values()) and snap.get("target") is not None:
                lv_ = e_.get("live") or {}
                picks.append(dict(src="table", sym=snap["sym"], name=snap["name"], market=snap["market"], setup_day=snap["setup_day"], setup_close=snap["setup_close"],
                                  target=snap["target"], deadline=snap["deadline"], tier=CP.tier_of(e_), tag_now=(lv_.get("tag") if e_.get("live") is not None else e_.get("tag")),
                                  p=(lv_.get("p") if lv_.get("p") is not None else e_.get("p")), status_at=snap["status"], date=snap.get("last_date"), setups=[x["setup"] for x in snap["setups"]]))
    # a pick logged after its deadline had passed never showed on the page (the first version of check f, 22 Dec 2026, compared the deadline
    # with the latest bar only): dropped from the record
    CPD["picks"] = [e for e in CPD["picks"] if not (e.get("status") == "open" and e["first_listed"] > e["deadline"])]
    have_cp = {(e["src"], e["sym"], e["setup_day"]): e for e in CPD["picks"]}
    for x in picks:
        e = have_cp.get((x["src"], x["sym"], x["setup_day"]))
        if e is None:
            e = dict(x, first_listed=local.date().isoformat(), last_listed=local.date().isoformat(), days_listed=1, shown=cshown, status="open",
                     rev_level=fmt(x["setup_close"] * (1 - SL.REV)))
            CPD["picks"].append(e)
            have_cp[(x["src"], x["sym"], x["setup_day"])] = e
        elif e.get("last_listed") != local.date().isoformat():
            e.update(last_listed=local.date().isoformat(), days_listed=int(e.get("days_listed", 1)) + 1, shown=bool(e.get("shown") or cshown))
    for e in CPD["picks"]:
        CP.judge(e, frames.get(e["sym"]) if e["sym"] in frames else Fu.get(e["sym"]), pd.Timestamp(local.date()))
    CPD.update(built=now.isoformat(timespec="minutes"), built_local=local.isoformat(timespec="minutes"), goal=a.goal, move=SL.RISE, horizon=SL.HORIZON, reversal=SL.REV,
               shown=cshown, check=cchk or None, today=dict(date=local.date().isoformat(), holdings=[x["sym"] for x in picks if x["src"] == "holdings"],
                                                          table=[x["sym"] for x in picks if x["src"] == "table"]),
               record=CP.record(CPD["picks"]))
    CPD["picks"].sort(key=lambda e: (e["first_listed"], e["sym"]), reverse=True)
    json.dump(CPD, open(a.careful, "w"), separators=(",", ":"))
    print("careful picks today: holdings %s; table %s (list %s for this goal)" % (", ".join(x["name"] for x in picks if x["src"] == "holdings") or "none",
          ", ".join(x["name"] for x in picks if x["src"] == "table") or "none", "shown" if cshown else "not shown"))

    # ---- finished rows kept before the setup-day condition counts were stored: from the daily bars, where the stock still has them
    for e in DS["done"]:
        if "met_sd" in e or e["sym"] not in frames:
            continue
        df_ = frames[e["sym"]]
        i_ = np.where(df_.date.dt.strftime("%Y-%m-%d").values == e["setup_day"])[0]
        if len(i_):
            e["met_sd"] = met_on(df_.iloc[int(i_[0])], *((SL.LIST, SL.SETUPS) if e["side"] == "rise" else (HF.FALL_LIST, HF.FALL_RULES)))

    # ---- finished rows: refresh the last snapshot of every listed row; a row that is no longer listed and whose deadline has passed is
    # judged on the closes up to its deadline and moved to the finished list with everything it showed on its last day in the table
    fc_of = {h["sym"]: h for h in held}
    cur_keys = set()
    for side_, rows_ in (("rise", rows_up), ("fall", rows_fall_all)):
        for r in rows_:
            k_ = side_ + "|" + r["sym"] + "|" + r["setup_day"]
            cur_keys.add(k_)
            h = fc_of.get(r["sym"])
            DS["pending"][k_] = dict(r, side=side_, seen=local.date().isoformat(),
                                     fc_snap=(dict(last_close=h["last_close"], last_date=h["last_date"], fc=h["fc"]) if h and h.get("fc") else (DS["pending"].get(k_) or {}).get("fc_snap")))
    moved = 0
    for k_, snap in list(DS["pending"].items()):
        if k_ in cur_keys:
            continue
        df_ = frames.get(snap["sym"])
        last = (df_.date.iloc[-1].strftime("%Y-%m-%d") if df_ is not None else
                last_bar[snap["market"]].strftime("%Y-%m-%d") if snap.get("market") in last_bar else local.date().isoformat())
        if snap["deadline"] > last:
            continue   # not listed today (skipped, or sold) but the deadline is still ahead: it can come back
        out_ = outcome(df_, snap)
        if out_ is None:   # no daily bars any more: judged on what the table last showed
            rise_ = snap["side"] == "rise"
            out_ = dict(achieved=snap.get("status") == ("reached" if rise_ else "fell"), from_snapshot=True, complete=False,
                        best=(fmt(snap["max_since"] / snap["setup_close"] - 1) if rise_ and snap.get("max_since") else
                              fmt(snap["min_since"] / snap["setup_close"] - 1) if not rise_ and snap.get("min_since") else None))
        DS["done"].append(dict(snap, outcome=out_, moved=local.date().isoformat(), end_status=snap.get("status"), held_now=snap["sym"] in pos))
        del DS["pending"][k_]
        moved += 1
    DS["done"].sort(key=lambda e: (e["deadline"], e["sym"]), reverse=True)

    # ---- the log (one entry per stock, table and setup day) and the live records
    have = {(e["kind"], e["sym"], e["setup_day"]) for e in LOGD}
    for side_, rows_ in (("rise", rows_up), ("fall", rows_fall_all)):
        for r in rows_:
            e_ = r.get("edge") or {}
            if e_.get("tag") and ("tag_" + side_, r["sym"], r["setup_day"]) not in have:
                LOGD.append(dict(kind="tag_" + side_, sym=r["sym"], name=r["name"], market=r["market"], setup_day=r["setup_day"], tag=e_["tag"], p=e_["p"],
                                 entry_close=r["setup_close"], first_seen=local.date().isoformat(), status="open",
                                 dir_share=e_.get("share"), dir_check=e_.get("dir_use")))
    have_live = {(e["kind"], e["sym"], e["setup_day"], e["date"]) for e in LOGD if e["kind"].startswith("live_")}
    for side_, rows_ in (("rise", rows_up), ("fall", rows_fall_all)):
        for r in rows_:
            el_ = r.get("edge_live") or {}
            if el_.get("tag") and ("live_" + side_, r["sym"], r["setup_day"], r["last_date"]) not in have_live:
                LOGD.append(dict(kind="live_" + side_, sym=r["sym"], name=r["name"], market=r["market"], setup_day=r["setup_day"], date=r["last_date"],
                                 tag=el_["tag"], p=el_["p"], close=r["last_close"], target=fmt(r["setup_close"] * (1 + SL.RISE if side_ == "rise" else 1 - HF.FALL)),
                                 deadline=r["deadline"], first_seen=local.date().isoformat(), status="open",
                                 dir_share=(r.get("edge") or {}).get("share"), dir_check=(r.get("edge") or {}).get("dir_use")))
    # rows (and Table C/D candidates) shown as "Still matching" by chance rather than on a full match: one entry per row and day
    have_sc = {(e["kind"], e["sym"], e["setup_day"], e.get("date")) for e in LOGD if e["kind"].startswith("still_")}
    sc_rows = [("still_" + side_, r["sym"], r["name"], r["market"], r["setup_day"], r["last_date"], r["still_chance"])
               for side_, rows_ in (("rise", rows_up), ("fall", rows_fall_all)) for r in rows_ if r.get("still_by_chance")]
    sc_rows += [("still_cand", x["sym"], x["name"], x["market"], x["setup_day"], x["date"], {k: x[k] for k in ("setup", "met", "tot", "p")}) for x in still_cand]
    for kind_, sym_, name_, mk_, sd_, dt_, sc_ in sc_rows:
        if (kind_, sym_, sd_, dt_) not in have_sc:
            LOGD.append(dict(kind=kind_, sym=sym_, name=name_, market=mk_, setup_day=sd_, date=dt_, still_by_chance=True, setup=sc_["setup"], met=sc_["met"],
                             tot=sc_["tot"], p=sc_["p"], first_seen=local.date().isoformat(), status="info"))
            have_sc.add((kind_, sym_, sd_, dt_))
    # the side-by-side record: one entry per listed row (holdings tables and Table C / D) and setup day, both models' setup-day chance and tag
    for side_, rows_ in (("rise", rows_up), ("fall", rows_fall_all)):
        for r in rows_:
            cc_ = (r.get("edge") or {}).get("cc")
            if cc_ and ("cc_" + side_, r["sym"], r["setup_day"]) not in have:
                LOGD.append(dict(kind="cc_" + side_, sym=r["sym"], name=r["name"], market=r["market"], setup_day=r["setup_day"], src="holdings", grp=cc_["grp"],
                                 shown=cc_["shown"], champion=cc_["champion"], challenger=cc_["challenger"], entry_close=r["setup_close"],
                                 target=fmt(r["setup_close"] * (1 + SL.RISE if side_ == "rise" else 1 - HF.FALL)), deadline=r["deadline"],
                                 study_built=CCX["built"], first_seen=local.date().isoformat(), status="open", lag=int(r["days_since"])))
                have.add(("cc_" + side_, r["sym"], r["setup_day"]))
    for x in cc_cand:
        if ("cc_rise", x["sym"], x["setup_day"]) not in have:
            LOGD.append(dict(kind="cc_rise", sym=x["sym"], name=x["name"], market=x["market"], setup_day=x["setup_day"], src="table", grp=x["cc"]["grp"],
                             shown=x["cc"]["shown"], champion=x["cc"]["champion"], challenger=x["cc"]["challenger"], entry_close=fmt(x["entry_close"]),
                             target=fmt(x["entry_close"] * (1 + SL.RISE)), deadline=x["deadline"], study_built=CCX["built"], first_seen=local.date().isoformat(), status="open",
                             lag=x["lag"]))
            have.add(("cc_rise", x["sym"], x["setup_day"]))
    for e in LOGD:
        if not e["kind"].startswith("cc_") or e["kind"] == "cc_switch" or e["status"] != "open":
            continue
        df = frames.get(e["sym"]) if e["sym"] in frames else Fu.get(e["sym"])
        if df is None:
            if e["deadline"] < (local.date() - datetime.timedelta(days=10)).isoformat():
                e.update(status="unjudged", judged=local.date().isoformat())     # no bars any more (left the stock list)
            continue
        w = df[(df.date > pd.Timestamp(e["setup_day"])) & (df.date <= pd.Timestamp(e["deadline"]))].c.values
        if len(w) and (w.max() >= e["target"] if e["kind"] == "cc_rise" else w.min() <= e["target"]):
            e.update(status="hit", judged=local.date().isoformat())
        elif df.date.iloc[-1] >= pd.Timestamp(e["deadline"]):
            e.update(status="missed", judged=local.date().isoformat())
    for r in rows_up:
        if ("up", r["sym"], r["setup_day"]) not in have:
            LOGD.append(dict(kind="up", sym=r["sym"], name=r["name"], market=r["market"], setup_day=r["setup_day"], setups=[x["setup"] for x in r["setups"]], best=r["best"],
                             entry_close=r["setup_close"], est=(r["est"]["est"] if r["est"] else None), est_kind=(r["est"]["kind"] if r["est"] else None),
                             hist=srate(r["best"]), first_seen=local.date().isoformat(), status="open",
                             dir_share=(r.get("edge") or {}).get("share"), dir_check=(r.get("edge") or {}).get("dir_use")))
    for r in rows_fall:
        if ("fall", r["sym"], r["setup_day"]) not in have:
            LOGD.append(dict(kind="fall", sym=r["sym"], name=r["name"], market=r["market"], setup_day=r["setup_day"], rules=[x["rule"] for x in r["rules"]], best=r["best"],
                             entry_close=r["setup_close"], est=(r["est"]["est"] if r["est"] else None), est_kind=(r["est"]["kind"] if r["est"] else None),
                             hist=next((x["rate"] for x in r["rules"] if x["rule"] == r["best"]), r["rules"][0]["rate"]), first_seen=local.date().isoformat(), status="open",
                             dir_share=(r.get("edge") or {}).get("share"), dir_check=(r.get("edge") or {}).get("dir_use")))
    for e in LOGD:
        if e["sym"] in frames and "lag" not in e:   # trading days between the setup day and the rebuild that first logged it
            df = frames[e["sym"]]
            e["lag"] = int(((df.date > pd.Timestamp(e["setup_day"])) & (df.date < pd.Timestamp(e["first_seen"]))).sum())
        if e["status"] != "open" or e["sym"] not in frames or e["kind"].startswith("cc_"):
            continue
        df = frames[e["sym"]]
        if e["kind"].startswith("live_"):     # a re-checked tag on one day: did a close after that day reach the target by the deadline?
            w = df[(df.date > pd.Timestamp(e["date"])) & (df.date <= pd.Timestamp(e["deadline"]))].c.values
            if len(w) and (w.max() >= e["target"] if e["kind"] == "live_rise" else w.min() <= e["target"]):
                e.update(status="hit")
            elif df.date.iloc[-1] >= pd.Timestamp(e["deadline"]):
                e.update(status="missed")
            continue
        after = df[df.date > pd.Timestamp(e["setup_day"])].c.values
        if e["kind"] == "tag_rise" or e["kind"] == "tag_fall":
            w = after[:SL.HORIZON]
            hit = len(w) and (w.max() >= e["entry_close"] * (1 + SL.RISE) if e["kind"] == "tag_rise" else w.min() <= e["entry_close"] * (1 - HF.FALL))
            if hit:
                e.update(status="hit")
            elif len(w) >= SL.HORIZON:
                e.update(status="missed")
            continue
        if e["kind"] == "up":
            w = after[:SL.HORIZON]
            if len(w) and w.max() >= e["entry_close"] * (1 + SL.RISE):
                e.update(status="hit", resolved_after=int(np.argmax(w >= e["entry_close"] * (1 + SL.RISE))) + 1)
            elif len(w) >= SL.HORIZON:
                e.update(status="missed", gain=round(float(w.max() / e["entry_close"] - 1) * 100, 1))
        else:
            w = after[:HF.M2]
            if e.get("fall") is None and ((len(w) and w.min() <= e["entry_close"] * (1 - HF.FALL)) or len(w) >= HF.M2):
                e["fall"] = int(bool(len(w) and w.min() <= e["entry_close"] * (1 - HF.FALL)))
                e["status"] = "closed"
    LIVE_LAG = 2   # the live records count only setups logged within 2 trading days of their setup day (older ones were filled in after the fact)
    up_done = [e for e in LOGD if e["kind"] == "up" and e["status"] in ("hit", "missed") and e.get("lag", 99) <= LIVE_LAG]
    live_up = dict(logged=sum(e["kind"] == "up" and e.get("lag", 99) <= LIVE_LAG for e in LOGD), resolved=len(up_done), hits=sum(e["status"] == "hit" for e in up_done))
    ests = [e for e in up_done if e.get("est") is not None]
    live_up.update(avg_est=(float(np.mean([e["est"] for e in ests])) if ests else None), actual=(float(np.mean([e["status"] == "hit" for e in ests])) if ests else None), n_est=len(ests))
    live_up["warn"] = bool(len(ests) >= 30 and live_up["actual"] < live_up["avg_est"] - 0.10)
    f_done = [e for e in LOGD if e["kind"] == "fall" and e.get("fall") is not None and e.get("lag", 99) <= LIVE_LAG]
    live_fall = dict(logged=sum(e["kind"] == "fall" and e.get("lag", 99) <= LIVE_LAG for e in LOGD), resolved=len(f_done), hits=sum(e["fall"] for e in f_done),
                     rate=(float(np.mean([e["fall"] for e in f_done])) if f_done else None),
                     hist=(float(np.mean([e["hist"] for e in f_done if e.get("hist") is not None])) if any(e.get("hist") is not None for e in f_done) else None))
    live_fall["warn"] = bool(len(f_done) >= 20 and live_fall["hist"] is not None and live_fall["rate"] < live_fall["hist"] - 0.10)

    if deferred:
        notes.append("rebuilt while the markets of %d holdings were trading, so their latest close is checked against TradingView at the next scheduled morning rebuild" % len(deferred))
    for mk in need:
        if prev and prev.get("built_local", "")[:10] != local.date().isoformat() and mk in last_bar and (prev.get("last_bar") or {}).get(mk) == last_bar[mk].strftime("%Y-%m-%d"):
            notes.append("%s: no new daily candle since the last rebuild (market closed)" % mk)
    out = dict(schema=SCHEMA, goal=a.goal, move_up=SL.RISE, move_down=HF.FALL, built=now.isoformat(timespec="minutes"), built_local=local.isoformat(timespec="minutes"), test=bool(a.dump),
               last_bar={mk: d.strftime("%Y-%m-%d") for mk, d in last_bar.items()}, window=SL.HORIZON, window_fall=HF.M2,
               checked=evaluated, held=len(pos),
               up=sorted(rows_up, key=lambda r: -(srate(r["best"]) or 0)), fall=rows_fall, fall_all=rows_fall_all, stocks=held, not_covered=sorted(not_covered, key=lambda x: x["name"]), mismatch=mism,
               fall_passed=passed, live_up=live_up, live_fall=live_fall, notes=notes, tv_columns=tv_cols, live_tags=live_tags, live_recheck=live_rec,
               edge=(dict(built=EDGE.get("built"), cut=EDGE.get("cut"), rise={k: EDGE["rise"][k] for k in ("auc", "auc_vol_only", "brier", "brier_vol_only", "base_check", "top")},
                          fall={k: EDGE["fall"][k] for k in ("auc", "auc_vol_only", "brier", "brier_vol_only", "base_check", "top")},
                          strong_rise=EDGE.get("strong_rise"), strong_fall=EDGE.get("strong_fall"), n_check=EDGE.get("n_check"),
                          setup_rise={k: v for k, v in (EDGE.get("setup_rise") or {}).items() if k not in ("coef", "mean", "std", "challenger", "groups")} or None,
                          setup_fall={k: v for k, v in (EDGE.get("setup_fall") or {}).items() if k not in ("coef", "mean", "std", "challenger", "groups")} or None) if EDGE else None),
               challenger=cc_summary(EDGE, CCX),
               calendar={mk: XC.upcoming(mk, last_bar[mk].date(), 140) for mk in last_bar})
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    json.dump(out, open(a.out, "w"), separators=(",", ":"))
    if a.goal == "m2" and not a.dump:
        write_live(now, local, Fu, uni_mk, frames, covered, U, last_bar, ctx=CTX)
    json.dump(LOGD, open(a.log, "w"), separators=(",", ":"))
    json.dump(dict(built=now.isoformat(timespec="minutes"), built_local=local.isoformat(timespec="minutes"), done=DS["done"], pending=DS["pending"]),
              open(a.done, "w"), separators=(",", ":"))
    print("holdings checked %d of %d; up rows %d, fall rows %d, mismatches %d, not covered %d; fall rules in use %s" % (
        out["checked"], len(pos), len(rows_up), len(rows_fall), len(mism), len(not_covered), passed))
    print("finished rows: %d moved today, %d in all; %d listed rows kept past their deadline because they still match" % (
        moved, len(DS["done"]), sum(1 for r in rows_up + rows_fall_all if r.get("carried"))))


def write_live(now, local, Fu, uni_mk, frames, covered, U, last_bar, path=LIVE_OUT, ctx=None):
    """The inputs of the page's live setup matching: for every stock of the seven markets' lists (their share above the 50-day average is
    the market washout) and every holding, a short window of completed daily bars (scripts/setups_live.py), plus each market's trading days
    around the last bar (to date the bars the page appends from TradingView) and the regular session hours."""
    uni = {d["sym"]: d for rows in U.values() for d in rows}
    stocks = {}
    for s_, df_ in list(Fu.items()) + [(s_, f_) for s_, f_ in frames.items() if s_ not in Fu]:
        try:
            w = LV.window(df_)
        except Exception as e:
            print("live window for %s failed: %s" % (s_, e)); continue
        if not w:
            continue
        mk = uni_mk.get(s_) or (covered.get(s_) or {}).get("market")
        u = uni.get(s_) or {}
        t = (covered.get(s_) or {}).get("tv") or {}
        w.update(mk=mk, nm=u.get("description") or (covered.get(s_) or {}).get("name") or s_, cur=u.get("currency") or t.get("currency"),
                 u=1 if s_ in uni_mk else 0, sec=u.get("sector") or t.get("sector"))
        stocks[s_] = w
    cal = {mk: LV.trading_days(XC, mk, d.date(), n_after=70, n_before=8) for mk, d in last_bar.items()}
    # each market's breadth on its last 25 days (the variants' "market turning up" compares the newest day with 10 trading days earlier)
    bh = {}
    if ctx and "br" in ctx:
        for mk_ in last_bar:
            try:
                ser = ctx["br"].xs(mk_, level=0).sort_index().iloc[-25:]
                bh[mk_] = [[pd.Timestamp(d_).strftime("%Y-%m-%d"), (None if pd.isna(v_) else round(float(v_), 6))] for d_, v_ in ser.items()]
            except KeyError:
                pass
    out = dict(built=now.isoformat(timespec="minutes"), built_local=local.isoformat(timespec="minutes"), calendar=cal,
               session={mk: list(v) for mk, v in SESSION.items()}, stocks=stocks, bh=bh)
    json.dump(out, open(path, "w"), separators=(",", ":"))
    print("live setup windows: %d stocks, %.0f kB" % (len(stocks), os.path.getsize(path) / 1024))


if __name__ == "__main__":
    main()
