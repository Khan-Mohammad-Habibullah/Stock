#!/usr/bin/env python3
"""Daily rebuild of the current candidates for "Setups before 20% rises" -> data/setups.json (Table C and the live record).

Runs from GitHub Actions at 06:00 Stockholm time, Tuesday to Saturday (after all seven markets have closed). Only completed daily
candles are used: a bar dated today in its exchange's time zone is dropped.

  python3 scripts/setups_daily.py [--dump FILE] [--force] [--out data/setups.json] [--study data/setups_study.json] [--log data/setups_log.json]
  python3 scripts/setups_daily.py --goal m1   # Table D: the same setups judged on +10% within 21 trading days -> data/setups_m1.json, data/setups_log_m1.json
"""
import argparse
import datetime
import json
import os
import statistics
import sys
import zoneinfo

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import goals as G
import setups_data as SD
import exchange_calendar as XC
import setups_lib as SL
import setups_model as SM
import setups_study as SS
import edge_features as EF
import edge_model as EM
import holdings_falls as HF
import holdings_forecast as FC

STO = zoneinfo.ZoneInfo("Europe/Stockholm")
KEEP_REMOVED = 5          # rebuilds a removed name stays listed
NEAR_MAX = 6              # one-condition-short names kept per setup and market
SCHEMA = 6                # 6 = a variant is also listed on its original's row when its extra conditions held on that row's setup day; 5 = the nine variants listed too (setups_lib.VARIANTS); 4 = adds setup day, target, estimate and deadline to each candidate (3 = twelve setups incl. the market washout); an older saved file is recomputed in full, never carried over
STALE_DAYS = 6            # a stock whose last bar is older than its market's is left out


def fmt(x):
    return float("%.5g" % x) if x is not None and not (isinstance(x, float) and np.isnan(x)) else None


def cond_value(k, key, r):
    """The number behind each condition, for 'why it matches'."""
    pc = lambda x: "%+.1f%%" % (x * 100)
    g = lambda x: "%.4g" % x
    if k in SL.VARIANTS:        # a variant: its original's conditions and one or two extra ones
        try:
            x = {"macd0": lambda: "MACD histogram %+.2f%% of price" % (r.macdh * 100),
                 "hlow": lambda: "lowest low of the last 5 sessions %s, of the 5 before %s" % (g(r.l5), g(r.l5p)),
                 "mkt_up": lambda: "%.0f%% of the market's stocks above their 50-day average, %.0f%% 10 trading days earlier" % (r.breadth * 100, r.breadth10 * 100),
                 "sec": lambda: "sector %s over 63 days, the market's list %s" % (pc(r.sec63), pc(r.mkt63)),
                 "rs12": lambda: "%s over 252 days, the market's median %s" % (pc(r.sr252), pc(r.med252))}.get(key)
            return x() if x else cond_value(SL.SETUPS[k]["of"], key, r)
        except Exception:
            return ""
    try:
        m = {
            ("base", "brk"): "close %s, 40-day high %s (%s)" % (g(r.c), g(r.hh40), pc(r.c / r.hh40 - 1)),
            ("base", "tight"): "40-day range %.0f%%" % ((r.hh40 - r.ll40) / r.hh40 * 100),
            ("base", "vol"): "volume %.1f× average" % r.vr,
            ("base", "t200"): "%s vs 200-day" % pc(r.vs200),
            ("base", "x50"): "50-day %s vs 200-day" % pc(r.sma50 / r.sma200 - 1),
            ("base", "atr"): "daily range %.1f%%" % (r.atr * 100),
            ("pull", "rise50"): "50-day %s over 10 sessions" % pc(r.slope50),
            ("pull", "t200"): "%s vs 200-day" % pc(r.vs200),
            ("pull", "near50"): "%s vs 50-day" % pc(r.vs50),
            ("pull", "rsi"): "RSI %.0f" % r.rsi,
            ("pull", "hi"): "%s from 52-week high" % pc(r.from52h),
            ("pull", "atr"): "daily range %.1f%%" % (r.atr * 100),
            ("squeeze", "squeeze"): "width %.1f%%, narrower than %d%% of last 120 sessions" % (r.bbw * 100, round((1 - r.bbw_pct) * 100)),
            ("squeeze", "brk"): "close %s, 20-day high %s (%s)" % (g(r.c), g(r.hh20), pc(r.c / r.hh20 - 1)),
            ("squeeze", "vol"): "volume %.1f× average" % r.vr,
            ("squeeze", "t50"): "%s vs 50-day" % pc(r.vs50),
            ("squeeze", "atr"): "daily range %.1f%%" % (r.atr * 100),
            ("oversold", "deep"): "%s from 52-week high" % pc(r.from52h),
            ("oversold", "rsi"): "RSI %.0f" % r.rsi,
            ("oversold", "macd"): "MACD histogram %+.2f%% of price (day before %+.2f%%)" % (r.macdh * 100, r.macdh_1 * 100),
            ("oversold", "up"): "close %s, previous high %s" % (g(r.c), g(r.h_1)),
            ("oversold", "vol"): "volume %.1f× average" % r.vr,
            ("high52", "brk"): "close %s, 252-day high %s (%s)" % (g(r.c), g(r.hh252), pc(r.c / r.hh252 - 1)),
            ("high52", "vol"): "volume %.1f× average" % r.vr,
            ("high52", "x50"): "50-day %s vs 200-day" % pc(r.sma50 / r.sma200 - 1),
        }
        if (k, key) in m:
            return m[(k, key)]
        if k in SL.NEW:   # the seven newer setups share their condition keys
            gen = {
                "wash": "market washout: only %.0f%% of the market's stocks close above their 50-day average" % (r.breadth * 100),
                "deep60": "%s from 52-week high" % pc(r.from52h), "deep40": "%s from 52-week high" % pc(r.from52h),
                "macd": "MACD histogram %+.2f%% of price (day before %+.2f%%)" % (r.macdh * 100, r.macdh_1 * 100),
                "up": "close %s, previous high %s" % (g(r.c), g(r.h_1)), "rsi": "RSI %.0f" % r.rsi,
                "atr5": "daily range %.1f%%" % (r.atr * 100), "vol": "volume %.1f× average" % r.vr,
                "quiet": "previous 10 sessions' volume %.2f× the 50-day average" % r.vdry,
                "brk": "close %s, 40-day high %s (%s)" % (g(r.c), g(r.hh40), pc(r.c / r.hh40 - 1)),
            }
            return gen.get(key, "")
        return ""
    except Exception:
        return ""


def to_local_date(ts_days, tz):
    return datetime.date.fromordinal(datetime.date(1970, 1, 1).toordinal() + int(ts_days))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--now")
    ap.add_argument("--out")
    ap.add_argument("--study")
    ap.add_argument("--log")
    ap.add_argument("--edge", help="the signal-strength model (default data/edge_model.json, _m1 for the one-month goal)")
    ap.add_argument("--goal", default="m2", help="m2: +20%% within 42 trading days (Table C); m1: +10%% within 21 (Table D); w2: +10%% within 10 (Table E); w1: +10%% within 5 (Table F); w1s: +5%% within 5 (Table G)")
    a = ap.parse_args()
    GL = G.use(a.goal)
    a.out, a.study, a.log = a.out or G.path("data/setups.json"), a.study or G.path("data/setups_study.json"), a.log or G.path("data/setups_log.json")
    UP = GL["up_txt"]
    now = datetime.datetime.fromisoformat(a.now) if a.now else datetime.datetime.now(datetime.timezone.utc)
    local = now.astimezone(STO)
    prev = json.load(open(a.out)) if os.path.exists(a.out) else None
    forced = a.force or os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
    if not forced:
        if local.hour < 6:
            print("before 06:00 Stockholm; the later cron run will do it"); return
        if prev and prev.get("built_local", "")[:10] == local.date().isoformat():
            print("already rebuilt today"); return

    # ---- stock list and daily bars
    if a.dump:
        D = SD.load(a.dump)
        U, err = D["universe"], D["errors"]
        raw = {s: dict(bars=list(zip([t * 86400 for t in v["t"]], v["o"], v["h"], v["l"], v["c"], v["v"])), tz=v["tz"]) for s, v in D["bars"].items()}
    else:
        U = SD.universe()
        raw, err = SD.fetch_all(U, years=6)
    uni = {d["sym"]: d for rows in U.values() for d in rows}
    bars, skipped = {}, []
    for s, v in raw.items():
        B = v["bars"]
        tz = zoneinfo.ZoneInfo(v["tz"] or "UTC")
        today_ex = now.astimezone(tz).date()
        while B and datetime.datetime.fromtimestamp(B[-1][0], datetime.timezone.utc).date() >= today_ex:   # session open falls on the same UTC date as the local date
            B = B[:-1]   # a bar dated today is not finished
        if len(B) < 250:
            err[s] = "only %d completed bars" % len(B); continue
        bars[s] = dict(t=[b[0] // 86400 for b in B], o=[b[1] for b in B], h=[b[2] for b in B], l=[b[3] for b in B], c=[b[4] for b in B], v=[b[5] for b in B])
    F = {s: SL.features(s, b) for s, b in bars.items()}
    SL.add_washout(F, {d["sym"]: mk for mk, rows in U.items() for d in rows}, {d["sym"]: d.get("sector") for rows in U.values() for d in rows})   # market washout and the variants' market context, per market and day, from completed candles
    for s in list(F):
        df = SL.apply_rules(F[s])
        for col in ("macdh", "h"):
            df[col + "_1"] = df[col].shift(1)
        F[s] = df
    # ---- each market's latest completed day (the most common last date among its stocks)
    last_bar = {}
    for mk, rows in U.items():
        ds = [F[d["sym"]].date.iloc[-1] for d in rows if d["sym"] in F]
        if ds:
            last_bar[mk] = pd.Series(ds).mode().iloc[0].strftime("%Y-%m-%d")
    study = json.load(open(a.study)) if os.path.exists(a.study) else None
    rate = {}
    if study:
        for st in study["stats"]:
            rate[(st["setup"], st["market"])] = st
    old_schema = bool(prev) and prev.get("schema") != SCHEMA   # the file was written before the twelve-setup rules: recompute every market
    prev_c = {(c["sym"], c["setup"]): c for c in (prev or {}).get("candidates", [])}
    seq = (prev or {}).get("seq", 0) + 1
    today_s = local.date().isoformat()
    carried, new_c, notes_err, expired = [], [], [], []
    for mk, rows in U.items():
        have = [d for d in rows if d["sym"] in F]
        if mk not in last_bar or len(have) < 0.6 * len(rows):
            carried.append(mk); notes_err.append("%s: too little data (%d of %d stocks), kept the previous list" % (mk, len(have), len(rows)))
            new_c += [c for c in (prev or {}).get("candidates", []) if c["market"] == mk]; continue
        if prev and not old_schema and prev.get("last_bar", {}).get(mk) == last_bar[mk]:
            carried.append(mk)   # no new daily candle: the market was closed (holiday), keep its candidates
            new_c += [c for c in prev["candidates"] if c["market"] == mk]; continue
        for d in have:
            s = d["sym"]; df = F[s]; r = df.iloc[-1]
            if (pd.Timestamp(last_bar[mk]) - r.date).days > STALE_DAYS:
                continue
            listed = {}                # this stock's listed rows so far, by setup (an original comes before its variants in SL.LIST)
            for k in SL.LIST:          # the twelve setups and their variants
                total = len(SL.SETUPS[k]["conds"])
                met = int(r[k + "_met"])
                matching = met == total
                # a name listed before stays until its deadline (42 trading days after its setup day), even when it no longer matches
                old = prev_c.get((s, k))
                eb_old, alive = None, False
                if old and old.get("complete"):
                    eb_old = old.get("entry_bar") or df[df.date < pd.Timestamp(old["first_seen"])].date.max().strftime("%Y-%m-%d")   # the setup day (a bar date)
                    alive = int((df.date > pd.Timestamp(eb_old)).sum()) < SL.HORIZON
                # a variant on its original's listed row: every condition of the variant (the original's and the extra ones) held on that row's
                # setup day, not necessarily today. It is listed with the same setup day, close, levels, target and deadline as the original row
                o = listed.get(SL.SETUPS[k].get("of")) if k in SL.VARIANTS else None
                on_row = False
                if o is not None and not (old and old.get("complete") and alive):
                    i_sd = np.flatnonzero((df.date == pd.Timestamp(o["entry_bar"])).values)
                    on_row = bool(len(i_sd)) and bool(df[k].iloc[int(i_sd[0])])
                kept = (alive or on_row) and not matching    # listed, no longer matching, deadline not passed
                if not matching and not kept and not (total >= 5 and met == total - 1 and k in SL.ORDER):   # one condition short: the twelve only
                    continue
                complete = matching or kept              # "complete" = listed in the table (kept names included); "matching" = all conditions met today
                conds = []
                for ck, text, _ in SL.SETUPS[k]["conds"]:
                    ok = bool(r["%s_%s" % (k, ck)])
                    conds.append(dict(t=text, ok=ok, v=cond_value(k, ck, r) if True else ""))
                lv = SL.levels(k, r)
                if on_row:   # the original row's levels (a variant uses its original's levels)
                    lv = {x: o.get(x) for x in ("breakout", "support", "resistance", "invalid")}
                elif kept:   # keep the levels of the listed case (they describe the setup, not today's reading)
                    lv = {x: old.get(x) for x in ("breakout", "support", "resistance", "invalid")}
                # this stock's last earlier signal of the same setup, before the current run of consecutive days
                flag = df[k].values
                j = len(flag) - 1
                if on_row:   # the run around the original row's setup day
                    j = int(i_sd[0])
                while j >= 0 and flag[j] and complete:
                    j -= 1
                prior = np.where(flag[: j + 1 if complete else len(flag) - 1])[0]
                last_prev = None
                if kept and not on_row:
                    prior = []
                    last_prev = old.get("last_prev")
                if len(prior):
                    q = df.iloc[prior[-1]]
                    pk = SL.peak_info(df.c.values, int(prior[-1]))
                    oc = "pending" if pd.isna(q.hit) else ("hit" if q.hit == 1 else "missed")
                    last_prev = dict(date=q.date.strftime("%Y-%m-%d"), price=fmt(q.c), outcome=oc, gain=(round(pk["gain"] * 100, 1) if pk else None))
                nxt = d.get("earnings_release_next_date")
                nxt_d = datetime.datetime.fromtimestamp(nxt, datetime.timezone.utc).date().isoformat() if nxt and nxt > now.timestamp() else None
                reuse = bool(old and old.get("complete") and complete)
                eb = eb_old
                if reuse and not alive:    # matching again, but the 42 trading days of the old case are over: it closes and a new case starts
                    expired.append((old, eb)); reuse = False
                first_seen = old["first_seen"] if reuse else today_s
                entry_close = old["entry_close"] if reuse else fmt(r.c)
                entry_bar = eb if reuse else r.date.strftime("%Y-%m-%d")
                # "back": a variant row added for a setup day before the latest close (listed after the fact, so it is not in the live record and
                # does not change the stock's estimate, best setup or typical dates)
                back = bool(reuse and old.get("back"))
                if on_row:
                    first_seen, entry_close, entry_bar = o["first_seen"], o["entry_close"], o["entry_bar"]
                    back = entry_bar < r.date.strftime("%Y-%m-%d")
                new_c.append(dict(
                    sym=s, name=d["description"] or d["name"], market=mk, size=d["size"], rank=d["rank"], cur=d["currency"], setup=k,
                    met=met, total=total, complete=complete, matching=matching, bar_date=r.date.strftime("%Y-%m-%d"), close=fmt(r.c),
                    conds=conds, why="; ".join(c["v"] for c in conds if c["ok"] and c["v"]),
                    missing=[c["t"] for c in conds if not c["ok"]],
                    breakout=fmt(lv["breakout"]), support=fmt(lv["support"]), resistance=fmt(lv["resistance"]), invalid=fmt(lv["invalid"]),
                    rate=(rate.get((k, "All")) or {}).get("rate"), rate_mkt=(rate.get((k, mk)) or {}).get("rate"),
                    base=(rate.get((k, "All")) or {}).get("matched"), n_hist=(rate.get((k, "All")) or {}).get("n"),
                    last_prev=last_prev, earnings_next=nxt_d,
                    first_seen=first_seen, entry_close=entry_close, entry_bar=entry_bar, new=bool(prev) and complete and first_seen == today_s,
                    **(dict(back=True) if back else {})))
                if complete:
                    listed[k] = new_c[-1]
    # near misses: keep the closest few per setup and market
    out_c = []
    for mk in U:
        mine = [c for c in new_c if c["market"] == mk]
        out_c += [c for c in mine if c["complete"] or mk in carried]
        for k in SL.ORDER:
            near = sorted([c for c in mine if (not c["complete"]) and c["setup"] == k and mk not in carried], key=lambda c: c["rank"])[:NEAR_MAX]
            out_c += near
        if mk in carried:
            pass
    # carried markets already contributed their previous rows (complete and near) through new_c above
    seen = set(); fin = []
    for c in out_c:
        kk = (c["sym"], c["setup"], c["complete"])
        if kk not in seen:
            seen.add(kk); fin.append(c)
    # ---- the estimate: the signal-strength model's calibrated chance on the setup day (edge_model.estimate, the same as the holdings tables),
    # where the monthly study found it better than the earlier estimate for this goal; otherwise the earlier estimate (setups_model)
    edge_file = a.edge or G.path("data/edge_model.json")
    EDGE = json.load(open(edge_file)) if os.path.exists(edge_file) else None
    use_edge = bool((((EDGE or {}).get("setup_rise") or {}).get("estimate") or {}).get("use"))
    # champion or challenger for the candidates (group a, edge_model.view); switched back by the side-by-side record (holdings_setups.cc_state)
    try:
        HC = json.load(open(G.path("data/holdings_setups.json"))).get("challenger") or {}
        cc_back = bool(HC.get("study_built") == (EDGE or {}).get("built") and ((HC.get("sides") or {}).get("rise") or {}).get("a", {}).get("use") == "champion"
                       and (((EDGE or {}).get("setup_rise") or {}).get("groups") or {}).get("a", {}).get("use") == "challenger")
    except Exception:
        cc_back = False
    M_edge = None
    if use_edge:
        mk_of = {d["sym"]: mk for mk, rows in U.items() for d in rows}
        xs = []
        for s_, f_ in F.items():
            lc_ = np.log(f_.c.astype(float))
            xs.append(pd.DataFrame({"market": mk_of.get(s_), "date": f_.date.values, "r21": (lc_ - lc_.shift(21)).values, "r63": (lc_ - lc_.shift(63)).values}))
        M_edge = pd.concat(xs, ignore_index=True).groupby(["market", "date"])[["r21", "r63"]].median()

    def edge_est(sym, mk, day):
        """The same inputs as the holdings tables (holdings_setups.py): fall rules, forecast inputs, the model's factors, market medians."""
        try:
            dfe = FC.add_inputs(HF.apply_fall_rules(F[sym].copy()))
            dfe = EF.stock_features(dfe)
            dfe["market"] = mk
            dfe = EM.add_market(dfe, M_edge)
            row = dfe[dfe.date == pd.Timestamp(day)]
            return EM.estimate(EM.view(EDGE, "rise", "a", switched=cc_back)[0], "rise", row) if len(row) else None   # candidates: the study stocks' model (group a)
        except Exception as e:
            print("estimate for %s failed: %s" % (sym, e))
            return None

    # ---- one setup day, target, estimate, typical dates and deadline per stock (all its complete matches share them)
    model = (study or {}).get("model")
    srate = lambda k: ((rate.get((k, "All")) or {}).get("hits", 0) / (rate.get((k, "All")) or {}).get("n", 1)) if (rate.get((k, "All")) or {}).get("rate") is not None else None
    d2 = lambda x: datetime.date.fromisoformat(x)
    by_sym = {}
    for c in fin:
        # a market kept from the last rebuild (no new candle) keeps its rows as they were, except when the estimate's method has changed
        # since (the monthly study switched it): then its estimate is worked out again from the same setup day
        redo = use_edge and c["sym"] in F and (c.get("est") or {}).get("kind") not in (None, "edge")
        if c["complete"] and (c["market"] not in carried or redo):
            by_sym.setdefault(c["sym"], []).append(c)
    for sym, ms_all in by_sym.items():
        ms = [c for c in ms_all if not c.get("back")] or ms_all     # the variant rows listed after the fact share the stock's values but do not set them
        ent = min(ms, key=lambda c: c["entry_bar"])
        best = max(ms, key=lambda c: (srate(c["setup"]) if srate(c["setup"]) is not None else -1, -SL.LIST.index(c["setup"])))
        mk, eb = ent["market"], d2(ent["entry_bar"])
        dq = (rate.get((best["setup"], "All")) or {}).get("days_q")
        typ = [XC.trading_days_after(mk, eb, max(1, int(round(q)))).isoformat() for q in dq] if dq else None
        row = F[sym][F[sym].date == pd.Timestamp(ent["entry_bar"])]
        est = edge_est(sym, mk, ent["entry_bar"]) if (use_edge and len(row)) else None
        if est is None and len(row) and model:
            est = SM.estimate(model, {c["setup"] for c in ms}, row.iloc[0], mk, ent["size"], srate(best["setup"]))
        info = (rate.get((best["setup"], "All")) or {})
        for c in ms_all:
            c.update(stock_entry_bar=ent["entry_bar"], stock_entry_close=ent["entry_close"], target=fmt(ent["entry_close"] * (1 + SL.RISE)),
                     best_setup=best["setup"], typ=typ, deadline=XC.trading_days_after(mk, eb, SL.HORIZON).isoformat(),
                     est=(dict(est, n=info.get("n"), setup=best["setup"]) if est else None))
    cal = {mk: XC.upcoming(mk, d2(last_bar[mk]), 70) for mk in U if mk in last_bar}
    # ---- removed names: complete before, gone now (only for markets that were recomputed)
    removed = [dict(x) for x in (prev or {}).get("removed", []) if seq - x["seq"] < KEEP_REMOVED]
    now_keys = {(c["sym"], c["setup"]) for c in fin if c["complete"]}
    for (s, k), oc in prev_c.items():
        if not oc.get("complete") or (s, k) in now_keys or oc["market"] in carried or s not in F:
            continue
        df = F[s]
        after = df[df.date > pd.Timestamp(oc.get("entry_bar") or oc["first_seen"])].head(SL.HORIZON)
        # names now stay until their deadline, so a name leaves when its 42 trading days are over (or when its data stops)
        if len(after) < SL.HORIZON:
            reason = "no recent prices or left the stock list"
        elif after.c.max() >= oc["entry_close"] * (1 + SL.RISE):
            reason = "deadline passed: reached " + UP
        elif oc.get("invalid") and (after.c < oc["invalid"]).any():
            reason = "deadline passed: missed " + UP + " (closed below its invalidation level on the way)"
        else:
            reason = "deadline passed: missed " + UP
        removed.append(dict(sym=s, name=oc["name"], market=oc["market"], setup=k, removed_on=today_s, seq=seq, reason=reason,
                            first_seen=oc["first_seen"], entry_close=oc["entry_close"], cur=oc["cur"], last_close=fmt(df.c.iloc[-1])))
    for oc, eb in expired:   # still matching, but the 42 trading days of the old case are over: it leaves with its outcome and the stock re-enters as a new case
        df = F[oc["sym"]]
        after = df[df.date > pd.Timestamp(eb)].head(SL.HORIZON)
        reason = "deadline passed: reached " + UP if len(after) and after.c.max() >= oc["entry_close"] * (1 + SL.RISE) else "deadline passed: missed " + UP
        removed.append(dict(sym=oc["sym"], name=oc["name"], market=oc["market"], setup=oc["setup"], removed_on=today_s, seq=seq, reason=reason,
                            first_seen=oc["first_seen"], entry_close=oc["entry_close"], cur=oc["cur"], last_close=fmt(df.c.iloc[-1])))
    # ---- the log of every complete candidate and what became of it
    LOG = json.load(open(a.log)) if os.path.exists(a.log) else []
    logged = {(e["sym"], e["setup"]): e for e in LOG}   # latest entry per pair
    for c in fin:
        if not c["complete"] or c.get("back"):
            continue
        e = logged.get((c["sym"], c["setup"]))
        if e is not None:
            df = F[c["sym"]]
            n_since = int((df.date > pd.Timestamp(e.get("entry_bar") or e["first_seen"])).sum())
            if n_since < SL.HORIZON:
                continue   # the earlier entry is still within its 42 sessions
        entry = dict(sym=c["sym"], name=c["name"], market=c["market"], setup=c["setup"], first_seen=c["first_seen"], entry_close=c["entry_close"],
                     invalid=c["invalid"], cur=c["cur"], status="open", entry_bar=c["entry_bar"], est=(c["est"]["est"] if c.get("est") else None),
                     est_kind=(c["est"].get("kind") if c.get("est") else None))
        LOG.append(entry); logged[(c["sym"], c["setup"])] = entry
    for e in LOG:
        if e["status"] != "open" or e["sym"] not in F:
            continue
        df = F[e["sym"]]
        after = df[df.date > pd.Timestamp(e.get("entry_bar") or e["first_seen"])].head(SL.HORIZON)
        if not len(after):
            continue
        top = after.c.max()
        if top >= e["entry_close"] * (1 + SL.RISE):
            hit_day = int(np.argmax(after.c.values >= e["entry_close"] * (1 + SL.RISE))) + 1
            e.update(status="hit", resolved_on=after.date.iloc[min(hit_day, len(after)) - 1].strftime("%Y-%m-%d"), peak=fmt(top), gain=round((top / e["entry_close"] - 1) * 100, 1), days=hit_day)
        elif len(after) >= SL.HORIZON:
            e.update(status="missed", resolved_on=after.date.iloc[-1].strftime("%Y-%m-%d"), peak=fmt(top), gain=round((top / e["entry_close"] - 1) * 100, 1))
    live = {}
    for k in SL.LIST:
        L = [e for e in LOG if e["setup"] == k]
        done = [e for e in L if e["status"] in ("hit", "missed")]
        h = sum(e["status"] == "hit" for e in done)
        live[k] = dict(logged=len(L), resolved=len(done), hits=h, open=len(L) - len(done), rate=(h / len(done) if len(done) >= SL.MIN_CASES else None))
    seen_e, ests = set(), []
    for e in LOG:   # one entry per stock and entry day (a stock matching two setups is logged twice with the same outcome)
        if e.get("est") is not None and e["status"] in ("hit", "missed") and (e["sym"], e["first_seen"]) not in seen_e:
            seen_e.add((e["sym"], e["first_seen"])); ests.append((e["est"], 1.0 if e["status"] == "hit" else 0.0))
    live_est = dict(resolved=len(ests), avg_est=(float(np.mean([x[0] for x in ests])) if ests else None), actual=(float(np.mean([x[1] for x in ests])) if ests else None))
    live_est["warn"] = bool(len(ests) >= 30 and live_est["actual"] < live_est["avg_est"] - 0.10)   # the estimates are running too high
    out = dict(
        schema=SCHEMA, goal=a.goal, horizon=SL.HORIZON, rise=SL.RISE, built=now.isoformat(timespec="minutes"), built_local=local.isoformat(timespec="minutes"), seq=seq,
        bar_date=max(last_bar.values()) if last_bar else None, last_bar=last_bar, carried=carried, errors=notes_err,
        skipped=[dict(sym=s, reason=r) for s, r in sorted(err.items())],
        universe={k: len(v) for k, v in U.items()}, first_run=prev is None,
        candidates=fin, removed=removed, live=live, live_est=live_est, calendar=cal,
        estimate=(dict((EDGE.get("setup_rise") or {}).get("estimate") or {}, model_built=EDGE.get("built")) if EDGE and (EDGE.get("setup_rise") or {}).get("estimate") else None))
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    json.dump(out, open(a.out, "w"), separators=(",", ":"))
    json.dump(LOG, open(a.log, "w"), separators=(",", ":"))
    comp = [c for c in fin if c["complete"]]
    print("candidates", len(comp), "complete,", len(fin) - len(comp), "one short; removed", len(removed), "; carried", carried, "; log", len(LOG))


if __name__ == "__main__":
    main()
