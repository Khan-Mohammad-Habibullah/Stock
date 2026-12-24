#!/usr/bin/env python3
"""Offline test (24 Dec 2026): do earnings results and analyst rating changes raise the setups' success rate? Built like
scripts/test_insider_setups.py. Changes nothing on the page.

Data: the study dump (daily bars of the 490 study stocks) and data/earnings_history.json.gz (scripts/fetch_earnings.py: Yahoo through
yfinance; earnings reports with the EPS estimate and the reported EPS, analyst actions with the price-target change). No look-ahead: a
report or an action counts only from the trading day after its own date (its date is before the setup day); a report stamped 18:00 or later
in exchange time is dated the next calendar day (Yahoo shows some date-only stamps as the evening before).

Cases: for each of the five rise goals (+20% in 42 trading days, +10% in 21, +10% in 10, +10% in 5, +5% in 5), the study's setup days of
the twelve rise setups (and of all setups together), one case per stock per window, resolved outcomes. Reversal: a close 10% (2 months),
5% (1 month, 2 weeks, 1 week +10%) or 2.5% (1 week +5%) below the setup-day close within the window. Scopes: US, Canada, all markets.

Conditions (on the setup day):
  a) the last report (within 60 trading days) beat the estimate;  b) it beat by 5% or more;  c) the last two reports both beat;
  d) the last report (within 60 trading days) did not miss;  e) the setup day is within 10 trading days after a beat;
  f) at least one upgrade in the last 90 days;  g) more upgrades than downgrades in the last 90 days;  h) no downgrade in the last 90 days;
  i) more price-target raises than cuts in the last 90 days.
Coverage: a stock's setup day is in a condition's test only where the stock has the data around that day (earnings: a report with both
EPS figures 100+ days before and one within the 120 days before or any time after; analysts: an action 90+ days before; targets: a
raise or cut 90+ days before), so a condition is never "false" only because data is missing. The comparison ("all of the setup's
days") is over the same covered days.

Pass: success up AND reversal down against all of the setup's covered days, both before Jul 2024 and from Jul 2024, at least 30 cases from
Jul 2024, and the condition keeps at least 25% of the cases in both periods. Real only for all setups together, or for the same setup,
scope and condition on at least two goals.

Model test (2 months and 1 month): the signal-strength model (same factors, ridge logistic as edge_model._fit) fitted on the run starts'
setup days known before Apr/May 2024 (65 days before Jul 2024), judged on the run starts from Jul 2024: AUC, Very strong (top 10% of the
training run starts) and Strong-or-better (top 25%) hit rates, without and with the conditions (and coverage flags) as factors.

Careful picks test (all five goals): the list's rules a) to d) (scripts/careful.py) on a walk-forward check from Jan 2023 (each quarter's
model fitted only on data known before it), before Jul 2024 and from Jul 2024, alone and with each condition added.

  python3 scripts/test_earnings_setups.py STUDY_DUMP data/earnings_history.json.gz OUT.json [--goals m2,m1,w2,w1,w1s] [--no-model] [--no-careful]
"""
import argparse
import datetime as dt
import gzip
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import goals as G  # noqa: E402
import setups_lib as SL  # noqa: E402
import setups_data as SD  # noqa: E402
import setups_study as SS  # noqa: E402

COND = [("a", "last report beat (60 trading days)", "earn"), ("b", "beat by 5%+ (60 trading days)", "earn"), ("c", "last two reports beat", "earn"),
        ("d", "last report did not miss (60 trading days)", "earn"), ("e", "within 10 trading days after a beat", "earn"),
        ("f", "an upgrade in 90 days", "an"), ("g", "more upgrades than downgrades (90 days)", "an"), ("h", "no downgrade in 90 days", "an"),
        ("i", "more target raises than cuts (90 days)", "pt")]
SCOPES = ("USA", "Canada", "All")
MIN_SINCE, MIN_SHARE = 30, 0.25
EP = dt.date(1970, 1, 1)
day = lambda s: (dt.date.fromisoformat(s) - EP).days
# a report's own day: Yahoo's stamp in exchange time, where a stamp of 18:00 or later (an evening release, or a date-only stamp shown in an
# earlier time zone) is taken as the next calendar day, so a report never counts before the trading day after it was out
rday = lambda x: day(x[0]) + (1 if (x[1] or "") >= "18:00" else 0)
REV = {"m2": 0.10, "m1": 0.05, "w2": 0.05, "w1": 0.05, "w1s": 0.025}


class Conditions:
    """The nine conditions and the three coverage masks for (stock, setup day) pairs."""

    def __init__(self, H, bars, earnings_ok=True):
        self.T, self.E, self.A = {}, {}, {}
        for s, b in bars.items():
            self.T[s] = np.asarray(b["t"], dtype=np.int64)
        for s, e in H.items():
            R = [x for x in (e.get("earnings") or []) if x[3] is not None]
            R.sort(key=lambda x: x[0])
            if R and earnings_ok:
                est = np.array([np.nan if x[2] is None else x[2] for x in R], float)
                rep = np.array([x[3] for x in R], float)
                ok = ~np.isnan(est)
                with np.errstate(divide="ignore", invalid="ignore"):
                    rel = np.where(np.abs(est) > 1e-9, (rep - est) / np.abs(est), np.where(rep > est, np.inf, 0.0))
                rd = np.array([rday(x) for x in R])
                num = rd[ok]
                self.E[s] = dict(d=rd, beat=ok & (rep > est + 1e-9), beat5=ok & (rel >= 0.05 - 1e-9),
                                 miss=ok & (rep < est - 1e-9), known=ok, first=(num.min() if len(num) else None), last=(num.max() if len(num) else None))
            Ac = sorted(e.get("analysts") or [], key=lambda x: x[0])
            if Ac:
                d = np.array([day(x[0]) for x in Ac])
                pt = np.array([x[3] in ("raises", "lowers") for x in Ac])
                self.A[s] = dict(d=d, up=np.array([x[2] == "up" for x in Ac]), down=np.array([x[2] == "down" for x in Ac]),
                                 rai=np.array([x[3] == "raises" for x in Ac]), low=np.array([x[3] == "lowers" for x in Ac]),
                                 first=d.min(), first_pt=(d[pt].min() if pt.any() else None))

    def eval(self, syms, dates):
        """syms, dates (numpy datetime64 or Timestamps) -> DataFrame with the nine conditions and cov_earn, cov_an, cov_pt."""
        syms = np.asarray(syms)
        d0all = (pd.to_datetime(pd.Series(dates)).values.astype("datetime64[D]").astype(np.int64))
        out = {k: np.zeros(len(syms), bool) for k, _, _ in COND}
        for c in ("cov_earn", "cov_an", "cov_pt"):
            out[c] = np.zeros(len(syms), bool)
        for s in np.unique(syms):
            ix = np.where(syms == s)[0]
            d0 = d0all[ix]
            T = self.T.get(s)
            e = self.E.get(s)
            if e is not None and T is not None and e["first"] is not None:
                cov = (e["first"] <= d0 - 100) & (e["last"] >= d0 - 120)
                j = np.searchsorted(e["d"], d0, "left") - 1            # the last report dated before the setup day
                has = j >= 0
                jj = np.clip(j, 0, None)
                n = np.searchsorted(T, d0, "right") - np.searchsorted(T, e["d"][jj], "right")   # trading days after the report, up to the setup day
                rec = has & (n >= 1) & (n <= 60)
                beat, beat5, miss, known = e["beat"][jj], e["beat5"][jj], e["miss"][jj], e["known"][jj]
                prev_beat = np.where(j >= 1, e["beat"][np.clip(j - 1, 0, None)], False)
                out["a"][ix] = cov & rec & beat
                out["b"][ix] = cov & rec & beat5
                out["c"][ix] = cov & rec & beat & prev_beat
                out["d"][ix] = cov & rec & known & ~miss
                out["e"][ix] = cov & has & beat & (n >= 1) & (n <= 10)
                out["cov_earn"][ix] = cov
            a = self.A.get(s)
            if a is not None:
                lo, hi = np.searchsorted(a["d"], d0 - 90, "left"), np.searchsorted(a["d"], d0, "left")   # actions dated in [d0 - 90, d0)
                cu, cd = np.r_[0, np.cumsum(a["up"])], np.r_[0, np.cumsum(a["down"])]
                cr, cl = np.r_[0, np.cumsum(a["rai"])], np.r_[0, np.cumsum(a["low"])]
                ups, downs, rai, low = cu[hi] - cu[lo], cd[hi] - cd[lo], cr[hi] - cr[lo], cl[hi] - cl[lo]
                cov = a["first"] <= d0 - 90
                out["f"][ix] = cov & (ups >= 1)
                out["g"][ix] = cov & (ups > downs)
                out["h"][ix] = cov & (downs == 0)
                out["cov_an"][ix] = cov
                if a["first_pt"] is not None:
                    cpt = a["first_pt"] <= d0 - 90
                    out["i"][ix] = cpt & (rai > low)
                    out["cov_pt"][ix] = cpt
        return pd.DataFrame(out)


def stats(Z):
    R = Z[Z.rev.notna()]
    return dict(n=int(len(Z)), rate=(float(Z.hit.mean()) if len(Z) else None), n_rev=int(len(R)), rev=(float(R.rev.mean()) if len(R) else None))


def cond_tests(goal, A, C, market_of):
    """All the condition tests of one goal: setups x scopes x conditions."""
    cut = pd.Timestamp(SL.SPLIT)
    A = A[A.date >= SL.STUDY_FROM]
    rows = []
    for k in SL.ORDER + ["ALL"]:
        flag = A[SL.ORDER].fillna(False).any(axis=1) if k == "ALL" else A[k].fillna(False).astype(bool)
        sig = A[flag]
        keep = SL.decluster({s: list(g.index) for s, g in sig.groupby("sym", sort=False)})      # one case per stock per window
        X = A.loc[keep]
        X = X[X.hit.notna()].copy()
        X["market"] = X.sym.map(market_of)
        Cx = C.eval(X.sym.values, X.date.values)
        Cx.index = X.index
        X = pd.concat([X[["sym", "date", "hit", "rev", "market"]], Cx], axis=1)
        for scope in SCOPES:
            Y = X if scope == "All" else X[X.market == scope]
            for ck, cname, cov in COND:
                Yc = Y[Y["cov_" + cov]]
                per, q = {}, {}
                for p, Z in (("before", Yc[Yc.date < cut]), ("since", Yc[Yc.date >= cut])):
                    per[p] = stats(Z)
                    W = Z[Z[ck]]
                    q[p] = dict(stats(W), share=(len(W) / len(Z) if len(Z) else None))
                better = all(q[p]["rate"] is not None and per[p]["rate"] is not None and q[p]["rate"] > per[p]["rate"] and q[p]["rev"] is not None
                             and per[p]["rev"] is not None and q[p]["rev"] < per[p]["rev"] for p in q)
                enough = q["since"]["n"] >= MIN_SINCE and all(q[p]["share"] is not None and q[p]["share"] >= MIN_SHARE for p in q)
                rows.append(dict(goal=goal, setup=k, scope=scope, cond=ck, cond_name=cname, base=per, with_=q, better=bool(better), enough=bool(enough),
                                 passed=bool(better and enough)))
    return rows


# ---------------------------------------------------------------- the model test
def model_test(SALL, C):
    import edge_model as EM
    import setups_model as SM
    S = SALL[SALL.y_rise.notna() & (SALL.grp == "a")]
    flags = [k for k in SL.ORDER if k in S]
    T_ = S[S[flags].fillna(False).any(axis=1)].copy()
    stc = [k + "_st" for k in flags if k + "_st" in T_]
    T_["start"] = T_[stc].fillna(False).any(axis=1)
    Cx = C.eval(T_.sym.values, T_.date.values)
    Cx.index = T_.index
    extra = [k for k, _, _ in COND] + ["cov_earn", "cov_an", "cov_pt"]
    cut = pd.Timestamp(SL.SPLIT)
    known = cut - pd.Timedelta(days=65)
    tr, te = T_[T_.date < known], T_[(T_.date >= cut) & T_.start]
    res = {}
    for name, cols in (("without", []), ("with", extra)):
        def raw(rows):
            R = EM.raw(rows)
            for c in cols:
                R[c] = Cx.loc[rows.index, c].astype(float).values
            return R
        Rtr = raw(tr)
        mean, std = Rtr.mean(), Rtr.std().replace(0, 1).fillna(1)

        def design(R):
            Z = ((R.fillna(mean) - mean) / std).clip(-5, 5).values
            return np.column_stack([np.ones(len(R)), Z])
        w = SM.fit_logit(design(Rtr), tr.y_rise.values, lam=EM.LAM_SETUP)
        ptr = SM.predict(design(raw(tr[tr.start])), w)
        p = SM.predict(design(raw(te)), w)
        t10, t25 = np.quantile(ptr, 0.90), np.quantile(ptr, 0.75)
        y = te.y_rise.values.astype(float)
        res[name] = dict(n_train=int(len(tr)), n_check=int(len(te)), auc=float(EM.auc(y, p)), base=float(y.mean()),
                         very_strong=dict(n=int((p >= t10).sum()), hit=float(y[p >= t10].mean()) if (p >= t10).any() else None),
                         strong=dict(n=int((p >= t25).sum()), hit=float(y[p >= t25].mean()) if (p >= t25).any() else None),
                         weights={c: float(wv) for c, wv in zip(list(Rtr.columns), w[1:]) if c in extra})
    return res


# ---------------------------------------------------------------- the Careful picks test
def careful_test(SALL, paths, C, goal):
    import edge_model as EM
    import careful as CP
    f = G.path("data/setups_study.json")
    SU = json.load(open(f)) if os.path.exists(f) else {}
    ne = {k: bool(v.get("no_edge")) for k, v in (SU.get("setups") or {}).items()}
    EM.study_setups(SALL, "2023-01-01", {}, paths=None)
    OA = EM.LAST_OA_ALL["rise"]
    OA = OA[OA.grp == "a"].reset_index(drop=True)
    Cx = C.eval(OA.sym.values, OA.date.values)
    d = pd.to_datetime(OA.date)
    out = {}
    for per, m, cut in (("before", (d >= "2023-01-01") & (d < SL.SPLIT), "2023-01-01"), ("since", d >= SL.SPLIT, SL.SPLIT)):
        r = {}
        for name, mask in [("list", np.ones(len(OA), bool))] + [("cov_" + c, Cx["cov_" + c].values) for c in ("earn", "an", "pt")] + \
                          [(k, Cx[k].values) for k, _, _ in COND]:
            O = OA[m.values & mask].reset_index(drop=True)
            b = CP.careful_block(O, SALL, paths, ne, SL.HORIZON, SL.RISE, SL.REV, cut) if len(O) else {}
            L = b.get("list") or {}
            r[name] = dict(n=L.get("n", 0), hit=L.get("hit"), rev=L.get("rev"), per_year=L.get("per_year"),
                           vs=(b.get("very_strong") or {}).get("n", 0), vs_hit=(b.get("very_strong") or {}).get("hit"))
        out[per] = r
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dump")
    ap.add_argument("hist")
    ap.add_argument("out")
    ap.add_argument("--goals", default="m2,m1,w2,w1,w1s")
    ap.add_argument("--no-model", action="store_true")
    ap.add_argument("--no-careful", action="store_true")
    ap.add_argument("--placebo", type=int, default=None, help="chance check: give each stock the history of another stock of the same market (this seed)")
    a = ap.parse_args()
    Hf = json.load(gzip.open(a.hist, "rt"))
    H = Hf["stocks"]
    if a.placebo is not None:      # the same histories, each moved to another stock of its market: any pass is chance (the timing still matches the market)
        rng = np.random.default_rng(a.placebo)
        H2 = {}
        for mk in sorted({v.get("market") for v in H.values()}):
            ks = sorted(k for k, v in H.items() if v.get("market") == mk)
            perm = list(rng.permutation(ks))
            for k, k2 in zip(ks, perm):
                H2[k] = H[k2]
        H = H2
        print("placebo %d: histories moved between stocks of the same market" % a.placebo, flush=True)
    D = SD.load(a.dump)
    U = D["universe"]
    market_of = {d["sym"]: d["market"] for rows in U.values() for d in rows}
    sector_of = {d["sym"]: d.get("sector") for rows in U.values() for d in rows}
    bars = {s: dict(t=v["t"], o=v["o"], h=v["h"], l=v["l"], c=v["c"], v=v["v"]) for s, v in D["bars"].items() if s in market_of}
    C = Conditions(H, bars, earnings_ok=Hf.get("earnings_ok", True))
    print("earnings history: %d stocks; reports for %d, analyst actions for %d, target changes for %d of the %d study stocks with bars; earnings part %s" % (
        len(H), sum(s in C.E for s in bars), sum(s in C.A for s in bars), sum(s in C.A and C.A[s]["first_pt"] is not None for s in bars), len(bars),
        "used" if Hf.get("earnings_ok", True) else "NOT used (too few US reports)"), flush=True)
    res = dict(built=dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), dump_built=D.get("built"), hist_built=Hf.get("built"),
               earnings_ok=Hf.get("earnings_ok", True), coverage=Hf.get("coverage"), tests=[], model={}, careful={})
    for goal in a.goals.split(","):
        G.use(goal)
        assert abs(SL.REV - REV[goal]) < 1e-9, (goal, SL.REV)
        F = SS.build_frames(bars, market_of, sector_of)
        A = SL.run_study(F)
        res["tests"] += cond_tests(goal, A, C, market_of)
        del A
        print("goal %s: %d tests so far" % (goal, len(res["tests"])), flush=True)
        if a.no_model and a.no_careful:
            continue
        import holdings_study as HSY
        SALL, paths = HSY.setup_frame(F, market_of)
        del F
        if not a.no_model and goal in ("m2", "m1"):
            res["model"][goal] = model_test(SALL, C)
            print("model", goal, json.dumps({k: dict(auc=round(v["auc"], 4), vs=v["very_strong"], strong=v["strong"]) for k, v in res["model"][goal].items()}), flush=True)
        if not a.no_careful:
            res["careful"][goal] = careful_test(SALL, paths, C, goal)
        json.dump(res, open(a.out, "w"), default=float)
    json.dump(res, open(a.out, "w"), default=float)
    report(res)


def report(res):
    f = lambda v: "-" if v is None else "%.1f" % (v * 100)
    T = res["tests"]
    P = [t for t in T if t["passed"]]
    print("tests run: %d (setups x goals x scopes x conditions); with enough cases (30+ from Jul 2024, 25%%+ kept): %d; passed: %d" % (
        len(T), sum(t["enough"] for t in T), len(P)))
    for t in P:
        b, q = t["base"], t["with_"]
        print("  PASS %-4s %-11s %-6s %s %-44s base %s/%s | %s/%s (n %d)  with %s/%s (n %d) | %s/%s (n %d)" % (
            t["goal"], t["setup"], t["scope"], t["cond"], t["cond_name"], f(b["before"]["rate"]), f(b["before"]["rev"]), f(b["since"]["rate"]), f(b["since"]["rev"]),
            b["since"]["n"], f(q["before"]["rate"]), f(q["before"]["rev"]), q["before"]["n"], f(q["since"]["rate"]), f(q["since"]["rev"]), q["since"]["n"]))
    real = [t for t in P if t["setup"] == "ALL"]
    by = {}
    for t in P:
        by.setdefault((t["setup"], t["scope"], t["cond"]), set()).add(t["goal"])
    real += [t for t in P if t["setup"] != "ALL" and len(by[(t["setup"], t["scope"], t["cond"])]) >= 2]
    print("real passes (all setups together, or the same setup, scope and condition on 2+ goals): %d" % len(real))
    for t in real:
        print("  REAL", t["goal"], t["setup"], t["scope"], t["cond"])


if __name__ == "__main__":
    main()
