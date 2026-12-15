#!/usr/bin/env python3
"""Monthly historical study for "Setups before 20% rises" -> data/setups_study.json (Tables A and B).

  python3 scripts/setups_study.py                 # fetch universe + bars, run, write
  python3 scripts/setups_study.py --dump FILE     # use a saved dump (scripts/setups_data.py output) instead of fetching
  python3 scripts/setups_study.py --goal m1       # the same setups judged on +10% within 21 trading days -> data/setups_study_m1.json (Table D)
Runs on the first weekend of each month from GitHub Actions (see .github/workflows/setups-study.yml).
"""
import argparse
import datetime
import itertools
import json
import os
import statistics
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import goals as G
import holdings_falls as HF
import setups_data as SD
import setups_lib as SL
import setups_model as SM

OUT = "data/setups_study.json"
MARKETS = [m["k"] for m in SD.MARKETS]
EX_PER = 6   # most recent hits and misses kept per setup and market for Table B
COMBO_MIN = 25   # combinations of setups (fall rules) on the same day: a rate is kept from this many cases
COMBO_MAX = 3    # singles, pairs and trios
UNCONF = " (not confirmed this month)"   # added to the name of a variant that failed this month's check (confirm)


def build_frames(bars, market_of, sector_of=None):
    F = {sym: SL.features(sym, b) for sym, b in bars.items()}
    SL.add_washout(F, market_of, sector_of)   # per market and day, from the same stock list (with sectors: the variants' sector strength)
    return {sym: SL.apply_rules(df) for sym, df in F.items()}


def med(x):
    x = [v for v in x if v is not None and not (isinstance(v, float) and np.isnan(v))]
    return float(np.median(x)) if x else None


def study(A, U, bars):
    uni = {d["sym"]: d for rows in U.values() for d in rows}
    A["market"] = A.sym.map(lambda s: uni[s]["market"])
    P = A[(A.date >= SL.STUDY_FROM) & A.hit.notna()]
    cut = pd.Timestamp(SL.SPLIT)
    closes = {s: g.c.values for s, g in A.groupby("sym", sort=False)}
    first_idx = {s: g.index[0] for s, g in A.groupby("sym", sort=False)}
    stats, examples, cases = [], [], {}
    base = {"All": float(P.hit.mean())}
    for mk in MARKETS:
        base[mk] = float(P[P.market == mk].hit.mean())
    Pr = A[(A.date >= SL.STUDY_FROM) & A.rev.notna()]
    base_rev = {"All": float(Pr.rev.mean())}
    for mk in MARKETS:
        base_rev[mk] = float(Pr[Pr.market == mk].rev.mean())
    rr = lambda Y: (float(Y.rev.mean()) if Y.rev.notna().sum() >= SL.MIN_CASES else None)
    for k in SL.LIST:
        sig = A[A[k] & (A.date >= SL.STUDY_FROM)]
        by = {s: list(g.index) for s, g in sig.groupby("sym", sort=False)}
        keep = SL.decluster(by)
        X = A.loc[keep]
        pending = int(X.hit.isna().sum())
        X = X[X.hit.notna()].copy()
        cases[k] = X
        info = {}
        for i, r in X.iterrows():
            ci = closes[r.sym]
            info[i] = SL.peak_info(ci, i - first_idx[r.sym])
        X["gain"] = [info[i]["gain"] for i in X.index]
        X["days"] = [info[i]["days"] for i in X.index]
        X["drop"] = [info[i]["drop"] for i in X.index]
        for mk in ["All"] + MARKETS:
            Y = X if mk == "All" else X[X.market == mk]
            n = len(Y)
            w = Y[Y.hit == 1]
            tr, te = Y[Y.date < cut], Y[Y.date >= cut]
            ym = Y.date.dt.strftime("%Y-%m")
            mo = ym.value_counts()
            top = [dict(m=m, n=int(c), hits=int(Y[ym == m].hit.sum())) for m, c in mo.head(3).items()]
            years = {str(y): dict(n=int(len(g)), hits=int(g.hit.sum())) for y, g in Y.groupby(Y.date.dt.year)}
            iso = Y.date.dt.isocalendar()
            weeks = int(len(set(zip(iso.year, iso.week)))) if n else 0
            st = dict(setup=k, market=mk, n=n, hits=int(len(w)), pending=int((pending if mk == "All" else 0)),
                      rate=(float(Y.hit.mean()) if n >= SL.MIN_CASES else None),
                      base=base[mk], matched=(float(Y.mbase.mean()) if n else None),
                      gain=med(w.gain), days=med(w.days), drop=med(w["drop"]),
                      days_q=([float(np.percentile(w.days.dropna(), q)) for q in (25, 50, 75)] if w.days.notna().sum() >= 10 else None),   # trading days to the first close at +20%: 25th, 50th, 75th percentile
                      n_train=len(tr), rate_train=(float(tr.hit.mean()) if len(tr) >= SL.MIN_CASES else None),
                      n_test=len(te), rate_test=(float(te.hit.mean()) if len(te) >= SL.MIN_CASES else None),
                      matched_test=(float(te.mbase.mean()) if len(te) else None), matched_train=(float(tr.mbase.mean()) if len(tr) else None),
                      edge=(float(Y.hit.mean() - Y.mbase.mean()) if n >= SL.MIN_CASES else None),   # success rate minus the same-volatility base rate
                      weeks=weeks, busy=(float(mo.iloc[0] / n) if n else None), top_months=top, years=years,
                      # reversal: a close at least SL.REV below the setup-day close within the window (cases whose window is complete)
                      n_rev=int(Y.rev.notna().sum()), revs=int(Y.rev.sum()), rev=rr(Y), base_rev=base_rev[mk],
                      hits_train=int(tr.hit.sum()), n_rev_train=int(tr.rev.notna().sum()), revs_train=int(tr.rev.sum()), rev_train=rr(tr),
                      hits_test=int(te.hit.sum()), n_rev_test=int(te.rev.notna().sum()), revs_test=int(te.rev.sum()), rev_test=rr(te))
            stats.append(st)
        # examples: the most recent resolved hits and misses per market (not picked for how good they look)
        ex_n = EX_PER if k in SL.ORDER else EX_PER // 2      # the variants: half as many (their cases are mostly their original's)
        for mk in MARKETS:
            Y = X[X.market == mk].sort_values("date", ascending=False)
            for outcome, sel in (("hit", Y[Y.hit == 1].head(ex_n)), ("missed", Y[Y.hit == 0].head(ex_n))):
                for i, r in sel.iterrows():
                    ci = closes[r.sym]
                    j = i - first_idx[r.sym]
                    pk = SL.peak_info(ci, j)
                    nxt = A.loc[i + 1: i + SL.HORIZON]
                    nxt = nxt[nxt.sym == r.sym]
                    d = uni[r.sym]
                    examples.append(dict(
                        setup=k, market=mk, sym=r.sym, name=d["description"] or d["name"], cur=d["currency"],
                        date=r.date.strftime("%Y-%m-%d"), price=float("%.5g" % r.c), peak=float("%.5g" % pk["peak"]),
                        gain=round(pk["gain"] * 100, 1), days=pk["days"], drop=round(pk["drop"] * 100, 1), outcome=outcome,
                        why=SL.characteristics(r), earnings=bool(nxt.earn_like.sum() > 0) if len(nxt) else None,
                        breakout=(float("%.5g" % lv) if (lv := SL.levels(k, r)["breakout"]) else None)))
    return stats, examples, base, cases


def combos(A):
    """The goal-hit rate of every setup, pair and trio of setups present on the same day, and the same for the six fall rules against the
    fall goal (the holdings tabs color a row's stock name by the best combination it had on its setup day).

    Cases are counted as the study above counts them: days from the start of the study on which every setup of the combination is met
    (others may be met too), one per stock and combination, the next ignored for the goal's window (SL.decluster), resolved outcomes only.
    Rise: the goal is a close at least SL.RISE above the setup-day close within SL.HORIZON trading days ("hit"); the opposite move a close
    at least as far below it in the same window. Fall rules: the goal is that fall (holdings_falls.outcomes), the opposite move that rise.
    Kept from COMBO_MIN cases, with the cases, hits, number of stocks, opposite-move rate and the months the cases came from."""
    cols = ["sym", "date", "c", "hit", "sma50", "sma200", "macdh", "ll40", "hh40", "vr", "rsi", "slope50", "atr", "vs50", "breadth"]
    parts = []
    for _, g in A[cols + SL.LIST].groupby("sym", sort=False):
        g = HF.apply_fall_rules(g.copy())
        g = HF.outcomes(g)
        parts.append(g[["fall"] + HF.FALL_ORDER])
    Fx = pd.concat(parts).reindex(A.index)
    sym, date = A.sym.values, A.date
    ym = date.dt.strftime("%Y-%m").values
    inP = (date >= SL.STUDY_FROM).values
    hit, fall = A.hit.values, Fx["fall"].values

    def run(keys, flags, y, opp):
        out = []
        for r in range(1, COMBO_MAX + 1):
            for ks in itertools.combinations(keys, r):
                fam = [SL.SETUPS[k].get("of", k) if k in SL.SETUPS else k for k in ks]
                if len(set(fam)) < len(fam):
                    continue          # a variant with its own original (or two variants of one setup): the same days as the narrower one
                m = inP.copy()
                for k in ks:
                    m &= flags[k]
                if m.sum() < COMBO_MIN:
                    continue
                by = {}
                for i in np.flatnonzero(m):
                    by.setdefault(sym[i], []).append(int(i))
                keep = np.array(sorted(SL.decluster(by)), dtype=int)
                keep = keep[~np.isnan(y[keep])]
                n = len(keep)
                if n < COMBO_MIN:
                    continue
                hits = int(np.nansum(y[keep]))
                months = {}
                for i in keep:
                    e = months.setdefault(ym[i], [0, 0])
                    e[0] += 1
                    e[1] += int(y[i] == 1)
                out.append(dict(k=list(ks), n=n, hits=hits, rate=round(hits / n, 4), stocks=len({sym[i] for i in keep}),
                                opp=round(float(np.mean(opp[keep] == 1)), 4), months=dict(sorted(months.items()))))
        out.sort(key=lambda x: (-x["rate"], -x["n"]))
        return out

    rise = run(SL.LIST, {k: A[k].fillna(False).astype(bool).values for k in SL.LIST}, hit, fall)
    fallc = run(HF.FALL_ORDER, {k: Fx[k].fillna(False).astype(bool).values for k in HF.FALL_ORDER}, fall, hit)
    names = {k: SL.SETUPS[k]["name"] for k in SL.LIST}
    names.update({k: HF.FALL_RULES[k]["name"] for k in HF.FALL_ORDER})
    return dict(min_cases=COMBO_MIN, max_size=COMBO_MAX, gap=SL.HORIZON, move=SL.RISE, names=names, rise=rise, fall=fallc)


def confirm(stats):
    """Each variant against its original, all markets together: "confirmed" only while, both before and from Jul 2024 (SL.SPLIT), it has a
    higher success rate and a lower reversal rate than its original, with at least SL.MIN_CASES cases from Jul 2024. Rates here from any
    number of cases (the before period always has plenty)."""
    st = {s["setup"]: s for s in stats if s["market"] == "All"}
    r = lambda h, n: (h / n if n else None)
    out = {}
    for k in SL.VARIANTS:
        v, o = st.get(k), st.get(SL.SETUPS[k]["of"])
        if not v or not o:
            out[k] = dict(confirmed=False, why=["no cases"])
            continue
        x = dict(before=dict(variant=dict(n=v["n_train"], rate=r(v["hits_train"], v["n_train"]), rev=r(v["revs_train"], v["n_rev_train"]), n_rev=v["n_rev_train"]),
                             original=dict(n=o["n_train"], rate=r(o["hits_train"], o["n_train"]), rev=r(o["revs_train"], o["n_rev_train"]), n_rev=o["n_rev_train"])),
                 since=dict(variant=dict(n=v["n_test"], rate=r(v["hits_test"], v["n_test"]), rev=r(v["revs_test"], v["n_rev_test"]), n_rev=v["n_rev_test"]),
                            original=dict(n=o["n_test"], rate=r(o["hits_test"], o["n_test"]), rev=r(o["revs_test"], o["n_rev_test"]), n_rev=o["n_rev_test"])))
        why = []
        for per, txt in (("before", "before Jul 2024"), ("since", "from Jul 2024")):
            a, b = x[per]["variant"], x[per]["original"]
            if a["rate"] is None or b["rate"] is None or not a["rate"] > b["rate"]:
                why.append("success rate %s not higher" % txt)
            if a["rev"] is None or b["rev"] is None or not a["rev"] < b["rev"]:
                why.append("reversal rate %s not lower" % txt)
        if x["since"]["variant"]["n"] < SL.MIN_CASES:
            why.append("fewer than %d cases from Jul 2024 (%d)" % (SL.MIN_CASES, x["since"]["variant"]["n"]))
        out[k] = dict(x, confirmed=not why, why=why, of=SL.SETUPS[k]["of"])
    return out


def no_edge(stats, prev=None):
    """"No edge": a setup (or variant) whose success rate is below the base rate at the same volatility both before and from Jul 2024 (SPLIT),
    all markets, for this goal. Rechecked every month: a setup marked last month stays marked until it beats that base rate in both periods
    (mixed periods keep last month's mark; none before the first check). prev: {setup: the last study's mark}. Rates from the raw counts."""
    st = {x["setup"]: x for x in stats if x["market"] == "All"}
    out = {}
    for k in SL.LIST:
        x = st.get(k)
        if not x:
            continue
        mt = x.get("matched_train")
        if mt is None and x.get("n_train") and x.get("matched") is not None and x.get("matched_test") is not None:   # an older file: from the all-years and check-years means
            mt = (x["matched"] * x["n"] - x["matched_test"] * x["n_test"]) / x["n_train"]
        b = dict(rate=(x["hits_train"] / x["n_train"] if x.get("n_train") else None), base=mt, n=x.get("n_train"))
        a = dict(rate=(x["hits_test"] / x["n_test"] if x.get("n_test") else None), base=x.get("matched_test"), n=x.get("n_test"))
        al = dict(rate=(x["hits"] / x["n"] if x.get("n") else None), base=x.get("matched"), n=x.get("n"))
        ok = all(v["rate"] is not None and v["base"] is not None for v in (b, a))
        below = ok and b["rate"] < b["base"] and a["rate"] < a["base"]
        above = ok and b["rate"] > b["base"] and a["rate"] > a["base"]
        was = bool((prev or {}).get(k))
        mark = True if below else False if above else was
        out[k] = dict(no_edge=mark, before=b, since=a, all=al, was=was,
                      why=("below its same-volatility base rate before and from Jul 2024" if below else "above its same-volatility base rate before and from Jul 2024" if above
                           else ("below in one period only: kept from last month" if was else "below in one period only") if ok else "too few cases"))
    return out


def marks_only(a):
    """--marks-only: add this month's "no edge" marks to the existing study file from its own counts, without rerunning the study (the rates,
    the model, the combinations and the variants' check stay as the last study left them)."""
    D = json.load(open(a.out))
    prev = {k: v.get("no_edge") for k, v in D["setups"].items()}
    ne = no_edge(D["stats"], prev)
    for k, v in ne.items():
        D["setups"][k].update(no_edge=v["no_edge"], edge_check=v)
    D["no_edge"] = [k for k in D["order"] if (D["setups"].get(k) or {}).get("no_edge")]
    D["no_edge_built"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes")
    json.dump(D, open(a.out, "w"), separators=(",", ":"))
    print("no edge (%s):" % a.goal, ", ".join("%s %s" % (k, ne[k]["why"]) for k in D["no_edge"]) or "none")


def notes(U, bars, err):
    out = []
    for mk, rows in U.items():
        for d in rows:
            s = d["sym"]
            if s in err:
                out.append(dict(sym=s, name=d["description"] or d["name"], market=mk, reason="no usable daily history (%s)" % err[s]))
            elif s in bars:
                first = datetime.datetime.fromtimestamp(bars[s]["bars"][0][0], datetime.timezone.utc).date() if "bars" in bars[s] else None
                if first and first > datetime.date.fromisoformat(SL.STUDY_FROM) + datetime.timedelta(days=60):
                    out.append(dict(sym=s, name=d["description"] or d["name"], market=mk, reason="history starts %s, so earlier years are missing" % first.isoformat()))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump")
    ap.add_argument("--out")
    ap.add_argument("--goal", default="m2", help="m2: +20%% within 42 trading days (Tables A-C); m1: +10%% within 21 (Table D); w2: +10%% within 10 (Table E); w1: +10%% within 5 (Table F); w1s: +5%% within 5 (Table G)")
    ap.add_argument("--marks-only", action="store_true", help="only add this month's \"no edge\" marks to the existing study file (no rerun)")
    a = ap.parse_args()
    G.use(a.goal)
    a.out = a.out or G.path(OUT)
    if a.marks_only:
        return marks_only(a)
    try:      # last month's "no edge" marks (a setup stays marked until it beats its same-volatility base rate in both periods)
        prev_ne = {k: v.get("no_edge") for k, v in json.load(open(a.out if os.path.exists(a.out) else G.path(OUT)))["setups"].items()}
    except Exception:
        prev_ne = {}
    if a.dump:
        D = SD.load(a.dump)
        U, err = D["universe"], D["errors"]
        bars = {s: dict(t=v["t"], o=v["o"], h=v["h"], l=v["l"], c=v["c"], v=v["v"], first=v["t"][0] * 86400) for s, v in D["bars"].items()}
        bar_notes = {s: dict(bars=[(v["t"][0] * 86400,)]) for s, v in D["bars"].items()}
    else:
        U = SD.universe()
        raw, err = SD.fetch_all(U)
        bars = {s: dict(t=[b[0] // 86400 for b in v["bars"]], o=[b[1] for b in v["bars"]], h=[b[2] for b in v["bars"]], l=[b[3] for b in v["bars"]],
                        c=[b[4] for b in v["bars"]], v=[b[5] for b in v["bars"]]) for s, v in raw.items()}
        bar_notes = {s: dict(bars=[(v["bars"][0][0],)]) for s, v in raw.items()}
    market_of = {d["sym"]: d["market"] for rows in U.values() for d in rows}
    sector_of = {d["sym"]: d.get("sector") for rows in U.values() for d in rows}
    F = build_frames(bars, market_of, sector_of)
    A = SL.run_study(F)
    stats, examples, base, cases = study(A, U, bars)
    uni_size = {d["sym"]: d["size"] for rows in U.values() for d in rows}
    model = SM.fit_and_check(A, {k: cases[k] for k in SL.ORDER}, uni_size, pd.Timestamp(SL.SPLIT))   # the earlier estimate: the twelve originals only, as before
    cmb = combos(A)
    chk = confirm(stats)
    for k in SL.VARIANTS:     # the combination colors' names say it too
        if not chk[k]["confirmed"] and k in cmb["names"]:
            cmb["names"][k] += UNCONF
    for k, x in chk.items():
        print("variant %-10s %s  before %s/%s vs %s/%s  since %s/%s vs %s/%s (n %d)%s" % (k, "CONFIRMED" if x["confirmed"] else "not confirmed",
              *[("%.0f%%" % (v * 100) if v is not None else "-") for v in (x["before"]["variant"]["rate"], x["before"]["variant"]["rev"], x["before"]["original"]["rate"], x["before"]["original"]["rev"],
                                                                     x["since"]["variant"]["rate"], x["since"]["variant"]["rev"], x["since"]["original"]["rate"], x["since"]["original"]["rev"])],
              x["since"]["variant"]["n"], "" if x["confirmed"] else ": " + "; ".join(x["why"])) if "before" in x else "variant %s: %s" % (k, x["why"]))
    ne = no_edge(stats, prev_ne)
    print("no edge:", ", ".join("%s (%s)" % (k, v["why"]) for k, v in ne.items() if v["no_edge"]) or "none")
    last = A.date.max()
    out = dict(
        built=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes"),
        period=dict(from_=SL.STUDY_FROM, to=str(A[A.hit.notna()].date.max().date()), data_to=str(last.date()), split=SL.SPLIT),
        goal=a.goal, horizon=SL.HORIZON, rise=SL.RISE, min_cases=SL.MIN_CASES,
        stocks=dict(total=sum(len(v) for v in U.values()), with_data=len(bars), per_market={k: len(v) for k, v in U.items()}),
        stock_days=int(A[(A.date >= SL.STUDY_FROM) & A.hit.notna()].shape[0]),
        setups={k: dict(name=SL.SETUPS[k]["name"] + (UNCONF if k in SL.VARIANTS and not chk[k]["confirmed"] else ""), name_plain=SL.SETUPS[k]["name"], short=SL.SETUPS[k]["short"], conditions=[c[1] for c in SL.SETUPS[k]["conds"]], group=SL.SETUPS[k].get("group", "core"), added=SL.SETUPS[k].get("added"),
                        **(dict(of=SL.SETUPS[k]["of"], confirmed=chk[k]["confirmed"], check=chk[k]) if k in SL.VARIANTS else {}),
                        **(dict(no_edge=ne[k]["no_edge"], edge_check=ne[k]) if k in ne else {})) for k in SL.LIST},
        no_edge=[k for k in SL.LIST if (ne.get(k) or {}).get("no_edge")], order=SL.LIST, original=SL.ORDER, variants=SL.VARIANTS, rev=SL.REV, base=base, model=model, stats=stats, examples=examples, left_out=notes(U, bar_notes, err), combos=cmb)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(out, open(a.out, "w"), separators=(",", ":"))
    # Table C always uses the latest study's success rates: update them in the current candidate file without touching its names
    cur = os.path.join(os.path.dirname(a.out) or ".", G.path("setups.json"))
    if os.path.exists(cur):
        C = json.load(open(cur))
        rt = {(s["setup"], s["market"]): s for s in stats}
        for c in C["candidates"]:
            allm, mkt = rt.get((c["setup"], "All")) or {}, rt.get((c["setup"], c["market"])) or {}
            c.update(rate=allm.get("rate"), rate_mkt=mkt.get("rate"), base=allm.get("matched"), n_hist=allm.get("n"))
        json.dump(C, open(cur, "w"), separators=(",", ":"))
    print("written", a.out, len(stats), "stat rows", len(examples), "examples", os.path.getsize(a.out) // 1024, "KB")


if __name__ == "__main__":
    main()
