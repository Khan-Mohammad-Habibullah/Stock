#!/usr/bin/env python3
"""Offline test (15 Dec 2026): does insider buying improve the setups? For every rise setup (the twelve originals, and all setups together)
and both goals (+20% within 42 trading days, +10% within 21), the study's setup days (one per stock and setup every window, resolved
outcomes) of the US and Swedish study stocks, with and without three conditions on the 90 calendar days before the setup day, counting only
trades whose filing (US) or publication (Sweden) date is on or before the setup day:
  net insider buying (purchase value above sale value); 2 or more different insiders buying; no insider selling.
A condition passes for a setup when, both before and from Jul 2024, its success rate is higher and its reversal rate (a close 10% / 5%
below the setup-day close within the window) lower than all of the setup's days, with at least 30 cases from Jul 2024 (the rule of the
Table A refinements). US, Sweden and both together. Changes nothing on the page.

  python3 scripts/test_insider_setups.py STUDY_DUMP data/insider_history.json.gz OUT.json
"""
import sys, json, gzip, bisect, datetime as dt
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import numpy as np, pandas as pd
import goals as G, setups_lib as SL, setups_data as SD, setups_study as SS

DUMP, HIST, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
H = json.load(gzip.open(HIST, 'rt'))['stocks']
D = SD.load(DUMP)
U = D['universe']
bars = {s: dict(t=v['t'], o=v['o'], h=v['h'], l=v['l'], c=v['c'], v=v['v']) for s, v in D['bars'].items()}
market_of = {d['sym']: d['market'] for rows in U.values() for d in rows}
sector_of = {d['sym']: d.get('sector') for rows in U.values() for d in rows}
bars = {s: b for s, b in bars.items() if s in market_of}
ep = dt.date(1970, 1, 1)
day = lambda s: (dt.date.fromisoformat(s) - ep).days
# per stock: filing days and trades
IX = {}
for s, e in H.items():
    if not e.get('ok') or s not in market_of:
        continue
    tx = sorted(e['tx'], key=lambda t: t[0])
    IX[s] = dict(d=[day(t[0]) for t in tx], tx=tx)
print('insider history: %d covered stocks (%s)' % (len(IX), {m: sum(market_of[s] == m for s in IX) for m in ('USA', 'Sweden')}))

def conds(sym, d0):
    """(net buying, 2+ buyers, no selling) for a setup day (days since epoch)."""
    x = IX.get(sym)
    if x is None:
        return None
    i, j = bisect.bisect_left(x['d'], d0 - 90), bisect.bisect_right(x['d'], d0)
    w = x['tx'][i:j]
    pv = sum((t[4] or 0) for t in w if t[2] == 'P'); sv = sum((t[4] or 0) for t in w if t[2] == 'S')
    buyers = {t[3] for t in w if t[2] == 'P'}
    sells = sum(1 for t in w if t[2] == 'S')
    return (pv - sv > 0, len(buyers) >= 2, sells == 0)

CN = ['net insider buying (90 days)', '2+ insiders buying (90 days)', 'no insider selling (90 days)']
res = {}
for goal in ('m2', 'm1'):
    G.use(goal)
    F = SS.build_frames(bars, market_of, sector_of)
    A = SL.run_study(F)
    A['market'] = A.sym.map(market_of)
    cut = pd.Timestamp(SL.SPLIT)
    out = []
    allc = []
    for k in SL.ORDER + ['ALL']:
        if k == 'ALL':
            X = pd.concat(allc).drop_duplicates(subset=['sym', 'date'])
        else:
            sig = A[A[k] & (A.date >= SL.STUDY_FROM)]
            keep = SL.decluster({s: list(g.index) for s, g in sig.groupby('sym', sort=False)})
            X = A.loc[keep]
            X = X[X.hit.notna() & X.sym.isin(IX)].copy()
            allc.append(X)
        if k != 'ALL':
            C = [conds(s, int((d - pd.Timestamp('1970-01-01')).days)) for s, d in zip(X.sym, X.date)]
            for i in range(3):
                X['c%d' % i] = [c[i] for c in C]
            allc[-1] = X
        for scope in ('USA', 'Sweden', 'Both'):
            Y = X if scope == 'Both' else X[X.market == scope]
            per = {}
            for p, Z in (('before', Y[Y.date < cut]), ('since', Y[Y.date >= cut])):
                R = Z[Z.rev.notna()]
                per[p] = dict(n=len(Z), rate=(Z.hit.mean() if len(Z) else None), n_rev=len(R), rev=(R.rev.mean() if len(R) else None))
            row = dict(goal=goal, setup=k, scope=scope, base=per, conds={})
            for i, cn in enumerate(CN):
                q = {}
                for p, Z in (('before', Y[Y.date < cut]), ('since', Y[Y.date >= cut])):
                    W = Z[Z['c%d' % i]]
                    R = W[W.rev.notna()]
                    q[p] = dict(n=len(W), rate=(W.hit.mean() if len(W) else None), rev=(R.rev.mean() if len(R) else None), share=(len(W) / len(Z) if len(Z) else None))
                ok = all(q[p]['rate'] is not None and per[p]['rate'] is not None and q[p]['rate'] > per[p]['rate'] and q[p]['rev'] is not None and per[p]['rev'] is not None and q[p]['rev'] < per[p]['rev'] for p in q)
                q['pass'] = bool(ok and q['since']['n'] >= 30)
                row['conds'][cn] = q
            out.append(row)
    res[goal] = out
json.dump(res, open(OUT, 'w'), default=float)
# summary
f = lambda v: '-' if v is None else '%.1f' % (v * 100)
for goal in ('m2', 'm1'):
    print('==== goal', goal)
    for row in res[goal]:
        b = row['base']
        line = '%-11s %-6s base %s/%s (n %d) | %s/%s (n %d)' % (row['setup'], row['scope'], f(b['before']['rate']), f(b['before']['rev']), b['before']['n'], f(b['since']['rate']), f(b['since']['rev']), b['since']['n'])
        parts = []
        for cn, q in row['conds'].items():
            parts.append('%s%s %s/%s n%d | %s/%s n%d' % ('PASS ' if q['pass'] else '', cn.split(' (')[0][:12], f(q['before']['rate']), f(q['before']['rev']), q['before']['n'], f(q['since']['rate']), f(q['since']['rev']), q['since']['n']))
        print(line); print('      ' + ' || '.join(parts))
passes = [(g, r['setup'], r['scope'], cn) for g in res for r in res[g] for cn, q in r['conds'].items() if q['pass']]
print('passes:', len(passes))
for p in passes: print('  ', p)
both = {(s, sc, cn) for g, s, sc, cn in passes if g == 'm2'} & {(s, sc, cn) for g, s, sc, cn in passes if g == 'm1'}
print('passing for both goals:', sorted(both))
