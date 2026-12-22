"""Careful picks and the price-based status of listed rows (22 Dec 2026). Background: claude/careful-picks-2026-12-22.md and
claude/matching-longer-2026-12-15.md in the project.

Status of a listed row, the first that applies (the daily rebuild, scripts/holdings_setups.py, and the page's live status use the same rule):
  reached / fell              a close at the goal since the setup day
  below / above               under (rise) / over (fall) the invalidation level
  still                       a listed setup still fully met, or kept by its chance now (scripts/patch_still_chance.py)
  holding                     rise: the latest close at or above the setup-day close; fall: at or below it
  below_sd / above_sd         otherwise (rise: below the setup-day close; fall: above it)
"No longer matching" ("gone") is no longer given to new rows; finished rows that ended with it keep it.

Careful picks: the rise rows that pass ALL of these checks
  a) at least one of the row's setups is not marked "no edge" (setups_study.no_edge of the goal)
  b) setup-day signal strength Strong or Very strong (the tier on the setup day, before the direction check)
  c) the direction check passed on the setup day (direction share at or above the goal's cut-off), even where the check is not used for tags
  d) 20-day volatility on the setup day under 70% a year
  e) status Still matching or Holding
  f) goal not yet reached and deadline not passed
On the walk-forward check (setup days from SPLIT; every quarter's model fitted only on data known before it; the same check as the tags) the
list's rules a) to d) are judged on the setup day, where e) and f) hold by construction, one case per stock per window. The list is shown for a
goal only when its success rate there is higher than the goal's Strong-or-better rate (the same check, b) alone), with at least MIN_CASES cases.
"""
import numpy as np
import pandas as pd

import holdings_falls as HF
import setups_lib as SL

VOL_CUT = 0.70        # d) 20-day volatility on the setup day (annualised) under this
MIN_CASES = 20        # the list is shown only with at least this many check cases
HOLD_DAYS = (2, 5, 10)
TIERS = ("very_strong", "strong")


# ---------------------------------------------------------------- the rules, for one listed row (the daily rebuild)
def tier_of(edge):
    """The setup-day tier (Very strong / Strong) before the direction check: a row whose tier failed an in-use direction check keeps it in
    'unclear'. None without a tier (or with the tags suspended by their live record)."""
    e = edge or {}
    t = e.get("tag") or e.get("unclear")
    return t if t in TIERS else None


def dir_ok(edge):
    e = edge or {}
    return e.get("share") is not None and e.get("dir_cut") is not None and float(e["share"]) >= float(e["dir_cut"])


def checks(edge, rv20, setups, no_edge, status, deadline, last_date, today=None):
    """dict of the six checks (True / False) for a rise row; setups: its setup keys; no_edge: key -> bool. f): the deadline's close is not yet in
    (deadline after the latest bar) and the deadline is today or later (the page uses the same two tests)."""
    return dict(a=any(not no_edge.get(k) for k in setups), b=tier_of(edge) is not None, c=dir_ok(edge),
                d=rv20 is not None and not (isinstance(rv20, float) and np.isnan(rv20)) and float(rv20) < VOL_CUT,
                e=status in ("still", "holding"), f=status != "reached" and bool(deadline) and deadline > last_date and (today is None or deadline >= today))


def holding_status(side, last_close, setup_close):
    """The status that replaces "No longer matching": holding, or below_sd (rise) / above_sd (fall)."""
    if side == "rise":
        return "holding" if last_close >= setup_close else "below_sd"
    return "holding" if last_close <= setup_close else "above_sd"


# ---------------------------------------------------------------- outcomes on the daily closes (the monthly study)
def _windows(paths, syms, dates, h):
    """For cases (sym, date): the trading-day index on the stock's path, the setup-day close and the next h closes (NaN when not yet known)."""
    n = len(syms)
    idx = np.full(n, -1, dtype=np.int64)
    c0 = np.full(n, np.nan)
    W = np.full((n, h), np.nan)
    dates = pd.to_datetime(pd.Series(dates)).values.astype("datetime64[ns]")
    by = pd.Series(np.arange(n)).groupby(pd.Series(syms).values)
    for s, ii in by:
        if s not in paths:
            continue
        d_, c_ = paths[s]
        ii = ii.values
        j = np.searchsorted(d_, dates[ii])
        ok = (j < len(d_)) & (d_[np.minimum(j, len(d_) - 1)] == dates[ii])
        for i_, j_, o_ in zip(ii, j, ok):
            if not o_:
                continue
            idx[i_], c0[i_] = j_, c_[j_]
            w = c_[j_ + 1:j_ + 1 + h]
            W[i_, :len(w)] = w
    return idx, c0, W


def _decluster(syms, idx, keep, h):
    """One case per stock per window: a stock's first kept case, then none of its cases for h trading days."""
    out = np.zeros(len(syms), bool)
    order = np.lexsort((idx, np.asarray(syms)))
    last_s, last_i = None, -10 ** 9
    for i in order:
        if not keep[i] or idx[i] < 0:
            continue
        if syms[i] != last_s:
            last_s, last_i = syms[i], -10 ** 9
        if idx[i] - last_i >= h:
            out[i] = True
            last_i = idx[i]
    return out


def _stats(hit, rev, years):
    n = int(len(hit))
    return dict(n=n, per_year=(round(n / years, 1) if years else None), hit=(float(np.mean(hit)) if n else None), rev=(float(np.mean(rev)) if n else None))


def holding_block(SALL, paths, h, up, down, rev, frev, cut):
    """Success and reversal of past cases that were holding against those that were not, on trading day 2, 5 and (2-month goal only) 10
    after the setup day: every run start of the study stocks (one case per stock per window), judged from the setup-day close. A case that had
    already reached its goal by that day is left out (it shows "Reached"). Rise: holding = the close that day at or above the setup-day close;
    fall: at or below it. The day the deadline falls on, or after it, is not counted (the row has finished by then)."""
    days = [d for d in HOLD_DAYS if d != 10 or h == 42]
    out = dict(days=days, horizon=h, from_=SL.STUDY_FROM, check_from=SL.SPLIT, rule="one case per stock per window, judged from the setup-day close")
    S = SALL[SALL.grp == "a"] if "grp" in SALL else SALL
    for side, flags in (("rise", SL.ORDER), ("fall", HF.FALL_ORDER)):
        stc = [k + "_st" for k in flags if k + "_st" in S]
        T = S[S[stc].fillna(False).any(axis=1)] if stc else S.iloc[0:0]
        syms, dts = T.sym.values, T.date.values
        idx, c0, W = _windows(paths, syms, dts, h)
        known = idx >= 0
        known &= ~np.isnan(W).any(axis=1)
        keep = _decluster(syms, idx, known, h)
        c0k, Wk, dk = c0[keep], W[keep], pd.to_datetime(dts[keep])
        if side == "rise":
            hit = (np.nanmax(Wk, axis=1) >= c0k * (1 + up)) if len(Wk) else np.array([], bool)
            rv = (np.nanmin(Wk, axis=1) <= c0k * (1 - rev)) if len(Wk) else np.array([], bool)
        else:
            hit = (np.nanmin(Wk, axis=1) <= c0k * (1 - down)) if len(Wk) else np.array([], bool)
            rv = (np.nanmax(Wk, axis=1) >= c0k * (1 + frev)) if len(Wk) else np.array([], bool)
        by = {}
        for N in days:
            if N >= h:
                by[str(N)] = None      # the deadline (or later): the row has finished by then
                continue
            seen = Wk[:, :N]
            done = (seen.max(axis=1) >= c0k * (1 + up)) if side == "rise" else (seen.min(axis=1) <= c0k * (1 - down))
            hold = (Wk[:, N - 1] >= c0k) if side == "rise" else (Wk[:, N - 1] <= c0k)
            blk = {}
            for per, P in (("all", np.ones(len(c0k), bool)), ("check", dk >= pd.Timestamp(cut))):
                a_, b_ = P & ~done & hold, P & ~done & ~hold
                blk[per] = dict(holding=_stats(hit[a_], rv[a_], None), below=_stats(hit[b_], rv[b_], None), reached=int((P & done).sum()), cases=int(P.sum()))
            by[str(N)] = blk
        out[side] = dict(cases=int(keep.sum()), hit=(float(hit.mean()) if len(hit) else None), rev=(float(rv.mean()) if len(rv) else None), by_day=by)
        print("holding check %s: %d cases; %s" % (side, int(keep.sum()), "; ".join(
            "day %s: holding %s, below %s" % (N, ("n %d hit %.3f rev %.3f" % (b["all"]["holding"]["n"], b["all"]["holding"]["hit"] or 0, b["all"]["holding"]["rev"] or 0)) if b else "-",
                                              ("n %d hit %.3f rev %.3f" % (b["all"]["below"]["n"], b["all"]["below"]["hit"] or 0, b["all"]["below"]["rev"] or 0)) if b else "-")
            for N, b in by.items())))
    return out


def careful_block(OA, SALL, paths, no_edge, h, up, rev, cut, no_edge_built=None):
    """The list's rules a) to d) on the walk-forward check (OA: edge_model.LAST_OA_ALL["rise"], the run starts from cut with each quarter's
    out-of-sample chance, tier, direction share and cut-off), one case per stock per window, judged on the goal and the reversal (a close
    `rev` below the setup-day close) within h trading days of the setup day."""
    cut = pd.Timestamp(cut)
    O = OA[(OA.grp == "a") & (pd.to_datetime(OA.date) >= cut)].reset_index(drop=True) if len(OA) else OA
    if not len(O):
        return dict(check_from=str(cut.date()), why="no walk-forward check", shown=False)
    flags = [k for k in SL.LIST if k in SALL]
    Fm = SALL.loc[O.row.values, flags].fillna(False).astype(bool).values
    edge_ok = (Fm & np.array([not no_edge.get(k) for k in flags])[None, :]).any(axis=1)
    rv20 = pd.to_numeric(O.rv20, errors="coerce").values
    vol_ok = np.nan_to_num(rv20, nan=9.0) < VOL_CUT
    strong, vs, dok = O.strong.values.astype(bool), O.very_strong.values.astype(bool), O.dir_ok.values.astype(bool)
    syms, dts = O.sym.values, O.date.values
    idx, c0, W = _windows(paths, syms, dts, h)
    known = (idx >= 0) & ~np.isnan(W).any(axis=1)
    y = O.y.values.astype(float)
    hit_p = np.where(known, np.nanmax(np.where(np.isnan(W), -np.inf, W), axis=1) >= c0 * (1 + up), False)
    rvv = np.where(known, np.nanmin(np.where(np.isnan(W), np.inf, W), axis=1) <= c0 * (1 - rev), False)
    agree = float(np.mean(hit_p[known] == (y[known] == 1))) if known.any() else None
    d_ = pd.to_datetime(dts)
    years = max((d_[known].max() - cut).days / 365.25, 0.25) if known.any() else None
    steps = [("all", "every rise setup day (run start)", np.ones(len(O), bool)),
             ("a", "+ a) at least one setup not marked no edge", edge_ok),
             ("b", "+ b) Strong or Very strong on the setup day", edge_ok & strong),
             ("c", "+ c) direction check passed", edge_ok & strong & dok),
             ("d", "+ d) volatility under 70% a year (the list)", edge_ok & strong & dok & vol_ok)]
    out = dict(check_from=str(cut.date()), check_to=(str(d_[known].max().date()) if known.any() else None), years=(round(years, 2) if years else None),
               min_cases=MIN_CASES, vol_cut=VOL_CUT, horizon=h, move=up, reversal=rev, outcome_agreement=agree, no_edge_built=no_edge_built,
               rule="one case per stock per window (" + str(h) + " trading days); rules a) to d) on the setup day, where e) and f) hold by construction",
               steps=[])
    res = {}
    for k, lab, m in steps + [("list_vs", "the list with Very strong only", edge_ok & vs & dok & vol_ok), ("strong", "Strong or Very strong alone (b only)", strong)]:
        keep = _decluster(syms, idx, m & known, h)
        st = _stats(hit_p[keep], rvv[keep], years)
        st["label"] = lab
        res[k] = st
        if k in ("all", "a", "b", "c", "d"):
            out["steps"].append(dict(step=k, **st))
    out["list"], out["very_strong"], out["strong"] = res["d"], res["list_vs"], res["strong"]
    L, B = res["d"], res["strong"]
    shown = bool(L["n"] >= MIN_CASES and L["hit"] is not None and B["hit"] is not None and L["hit"] > B["hit"])
    out["shown"] = shown
    out["why"] = ("success rate %.1f%% over %d cases, above the Strong-or-better rate %.1f%% (%d cases)" % (L["hit"] * 100, L["n"], B["hit"] * 100, B["n"]) if shown else
                  "fewer than %d cases (%d)" % (MIN_CASES, L["n"]) if L["n"] < MIN_CASES else
                  "success rate %s, not above the Strong-or-better rate %s" % ("%.1f%%" % (L["hit"] * 100) if L["hit"] is not None else "n/a",
                                                                                "%.1f%%" % (B["hit"] * 100) if B["hit"] is not None else "n/a"))
    print("careful picks check: %s | %s | Very strong only n %d hit %s | Strong+ n %d hit %s | outcome agreement %s -> %s" % (
        "; ".join("%s n %d (%s/yr) hit %s rev %s" % (s["step"], s["n"], s["per_year"], None if s["hit"] is None else round(s["hit"], 3), None if s["rev"] is None else round(s["rev"], 3)) for s in out["steps"]),
        out["why"], res["list_vs"]["n"], None if res["list_vs"]["hit"] is None else round(res["list_vs"]["hit"], 3), B["n"], None if B["hit"] is None else round(B["hit"], 3),
        None if agree is None else round(agree, 4), "shown" if shown else "not shown"))
    return out


def study_blocks(OA, SALL, paths, no_edge, cut, h, up, down, rev, frev, no_edge_built=None):
    return dict(careful=careful_block(OA, SALL, paths, no_edge, h, up, rev, cut, no_edge_built),
                holding=holding_block(SALL, paths, h, up, down, rev, frev, cut))


# ---------------------------------------------------------------- the live record (the daily rebuild)
def judge(e, df, today):
    """An open pick judged on the closes after its setup day up to its deadline, once the deadline has passed: hit (a close at the target),
    and the reversal (a close `rev_level` or lower). Returns True when it changed."""
    if e.get("status") != "open":
        return False
    if df is None:
        if e["deadline"] < (today - pd.Timedelta(days=10)).date().isoformat():
            e.update(status="unjudged", judged=today.date().isoformat())
            return True
        return False
    if df.date.iloc[-1] < pd.Timestamp(e["deadline"]):
        if e["deadline"] < (today - pd.Timedelta(days=10)).date().isoformat():     # no bars up to the deadline (a stock no longer traded)
            e.update(status="unjudged", judged=today.date().isoformat())
            return True
        return False
    w = df[(df.date > pd.Timestamp(e["setup_day"])) & (df.date <= pd.Timestamp(e["deadline"]))].c.values
    if not len(w):
        return False
    e.update(status=("hit" if w.max() >= e["target"] else "missed"), reversal=bool(w.min() <= e["rev_level"]), best=round(float(w.max() / e["setup_close"] - 1), 4),
             judged=today.date().isoformat())
    return True


def record(picks):
    """The live record: every logged pick, and the ones logged while the list was shown, with the Very strong ones apart."""
    def g(es):
        d = [e for e in es if e.get("status") in ("hit", "missed")]
        return dict(logged=len(es), judged=len(d), hits=sum(e["status"] == "hit" for e in d), reversals=sum(bool(e.get("reversal")) for e in d),
                    rate=(float(np.mean([e["status"] == "hit" for e in d])) if d else None), rev=(float(np.mean([bool(e.get("reversal")) for e in d])) if d else None),
                    open=sum(e.get("status") == "open" for e in es))
    out = {}
    for src in ("holdings", "table", "all"):
        es = [e for e in picks if src == "all" or e["src"] == src]
        out[src] = dict(all=g(es), shown=g([e for e in es if e.get("shown")]), very_strong=g([e for e in es if e.get("tier") == "very_strong"]),
                        since=min([e["first_listed"] for e in es] or [None]))
    return out
