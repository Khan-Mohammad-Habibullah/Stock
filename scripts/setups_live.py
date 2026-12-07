#!/usr/bin/env python3
"""Inputs for the page's live setup matching (scripts/live_setups_engine.js, scripts/patch_live_setups.py).

The page re-evaluates the twelve rise setups and six fall rules every minute on TradingView's latest bars. Everything a rule needs from
the sessions before can be rebuilt from a short window of each stock's completed daily bars, so the daily rebuilds write that window:

  c   the last 262 closes (200- and 252-day levels, the 50-day average 10 sessions back, Bollinger width over 120 sessions)
  h, l  the last 16 highs and lows (14-day average true range, the previous day's high, the lowest low of 10 sessions)
  v   the last 60 volumes (the 50-day average volume before a day, the 10 sessions before it)
  e   the running averages at the last bar, which cannot be rebuilt from a window: RSI's up and down averages (Wilder, 14) and MACD's
      12- and 26-day averages and its 9-day signal line
  mh1 the MACD histogram (share of the price) of the bar before the last (the rules compare it with the day before)
  fb  the most recent close above the 40-day high: that level and how many sessions ago (the failed-breakout fall rule)
  d   the date of the last bar

The page appends TradingView's bars after it (up to three missing sessions and today's, matched to the stored last bar by its close, high
and low) and evaluates the rules with the same formulas as scripts/setups_lib.py and scripts/holdings_falls.py.
"""
import numpy as np
import pandas as pd

NC, NH, NV = 262, 16, 60


def rnd(x, sig):
    if x is None:
        return None
    x = float(x)
    if not np.isfinite(x):
        return None
    y = float("%.*g" % (sig, x))
    return int(y) if y.is_integer() and abs(y) < 2 ** 53 else y


def r6(x):
    return rnd(x, 6)


def r8(x):
    return rnd(x, 8)


def r10(x):
    return rnd(x, 10)


def rp(x):
    """A price: Yahoo's prices are single-precision numbers (358.54 arrives as 358.54001...), so the shortest decimal of that
    single-precision number is the price itself; other numbers keep 8 significant digits."""
    if x is None:
        return None
    x = float(x)
    if not np.isfinite(x):
        return None
    y = float(str(np.float32(x)))
    if x == 0 or abs(y / x - 1) > 1e-6:
        return rnd(x, 8)
    return int(y) if y.is_integer() and abs(y) < 2 ** 53 else y


def window(df):
    """df: a scripts/setups_lib.features frame of completed bars (oldest first)."""
    if len(df) < 2:
        return None
    c = df.c.astype(float)
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    e12, e26 = c.ewm(span=12, adjust=False).mean(), c.ewm(span=26, adjust=False).mean()
    m = e12 - e26
    sig = m.ewm(span=9, adjust=False).mean()
    mh = (m - sig) / c
    brk = (df.c > df.hh40).values
    idx = np.flatnonzero(brk)
    fb = [rp(df.hh40.values[idx[-1]]), int(len(df) - 1 - idx[-1])] if len(idx) else None
    return {
        "d": pd.Timestamp(df.date.iloc[-1]).strftime("%Y-%m-%d"),
        "c": [rp(x) for x in df.c.values[-NC:]],
        "h": [rp(x) for x in df.h.values[-NH:]],
        "l": [rp(x) for x in df.l.values[-NH:]],
        "v": [r10(x) for x in df.v.astype(float).values[-NV:]],
        "e": [r10(up.iloc[-1]), r10(dn.iloc[-1]), r10(e12.iloc[-1]), r10(e26.iloc[-1]), r10(sig.iloc[-1])],
        "mh1": r10(mh.iloc[-2]),
        "fb": fb,
    }


def trading_days(XC, mk, first, n_after=12, n_before=8):
    """The market's trading days around its last bar (the page dates the bars it appends from TradingView with them)."""
    import datetime
    back = []
    d = first
    while len(back) < n_before:
        d -= datetime.timedelta(days=1)
        if XC.is_open(mk, d):
            back.append(d)
    return [x.isoformat() for x in sorted(back)] + [first.isoformat()] + list(XC.upcoming(mk, first, n_after))   # upcoming() gives ISO strings
