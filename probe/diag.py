import sys, os, re, json, time, datetime as dt, urllib.parse
sys.path.insert(0, 'scripts')
import fetch_insiders as FI
def show(lbl, f):
    t0 = time.time()
    try:
        x = f()
        if isinstance(x, tuple): iss, x = x; lbl += ' issuer=%r' % iss
        ds = sorted(t[0] for t in x)
        print('%s: %d rows, filed %s .. %s, P %d S %d, %.0fs' % (lbl, len(x), ds[0] if ds else '-', ds[-1] if ds else '-', sum(t[2] == 'P' for t in x), sum(t[2] == 'S' for t in x), time.time() - t0), flush=True)
    except Exception as e:
        print('%s: FAILED %s' % (lbl, e), flush=True)
show('OpenInsider AAPL 2021-', lambda: FI.openinsider_hist('AAPL', '2021-01-01', '2026-12-15'))
show('OpenInsider NVDA 2021-', lambda: FI.openinsider_hist('NVDA', '2021-01-01', '2026-12-15'))
show('OpenInsider JPM 2021-', lambda: FI.openinsider_hist('JPM', '2021-01-01', '2026-12-15'))
show('OpenInsider BRK.B', lambda: FI.openinsider_hist('BRK.B', '2021-01-01', '2026-12-15'))
show('FI Volvo 2021-', lambda: FI.fi_hist('Volvo AB Class B', '2021-01-01', '2026-12-15'))
show('FI Investor 2021-', lambda: FI.fi_hist('Investor AB Class B', '2021-01-01', '2026-12-15'))
# BaFin: does the database give past years?
try:
    t0 = time.time()
    x = FI.bafin_tx('Siemens', '2021-01-01', dt.date(2021, 12, 31))
    print('BaFin Siemens 2021:', type(x), (len(x[1]) if isinstance(x, tuple) and len(x) > 1 else x)[:3] if not isinstance(x, tuple) else (x[0], len(x[1]), sorted(t['d'] for t in x[1])[:2]), '%.0fs' % (time.time() - t0))
except Exception as e:
    print('BaFin Siemens 2021: FAILED', e)
