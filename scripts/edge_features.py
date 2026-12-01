#!/usr/bin/env python3
"""Extra inputs for the rise / fall models of the two holdings tables: well-documented technical factors, computed from past data only.

  Momentum (Jegadeesh & Titman 1993): 12-month return skipping the last month, 6- and 3-month returns.
  Short-term reversal (Jegadeesh 1990, Lehmann 1990): last week's and last month's return.
  52-week high and low (George & Hwang 2004): distance from both.
  Trend following / moving averages (Brock, Lakonishok & LeBaron 1992): close vs 50- and 200-day averages, their slopes, 50 above 200.
  Volatility (incl. the low-volatility effect): 20- and 60-day realised volatility, their ratio (contraction), Bollinger-band width rank (squeeze), ATR.
  Volume (Gervais, Kaniel & Mingelgrin 2001, high-volume return premium; on-balance volume): volume vs its 50-day average, OBV slope, up-volume share.
  Oscillators: RSI 14 and RSI 2 (Connors), stochastic %K, Williams %R, MACD histogram (scaled by price), ADX and the +DI/-DI gap.
  TradingView's technical ratings (moving averages, oscillators), recomputed (tv_rating.py).
  Market: share of the market's stocks above their 50-day average (washout), the market's median 1- and 3-month return, and the stock's
  3-month return relative to its market (relative strength).
  Candles: gap from the previous close, close position in the day's range, a bullish / bearish engulfing day.
"""
import numpy as np
import pandas as pd

import tv_rating as TR

FEATURES = ["mom12_1", "r126", "r63", "r21", "r5", "from52h", "from52l", "vs50", "vs200", "slope50", "slope200", "above_200x",
            "rv20", "rv60", "vratio", "bbw_pct", "atr", "vr", "obv20", "upvol20", "rsi", "rsi2", "stoch", "willr", "macdn", "adx", "di_gap",
            "tv_ma", "tv_osc", "breadth", "mkt_r21", "mkt_r63", "rs63", "gap", "clv", "engulf"]


def stock_features(df):
    """df: one stock's daily frame (o, h, l, c, v and the setups_lib features) -> adds the per-stock factors."""
    c, h, l, o = df.c.astype(float), df.h.astype(float), df.l.astype(float), df.o.astype(float)
    v = df.v.astype(float).fillna(0)
    lc = np.log(c)
    df["mom12_1"] = lc.shift(21) - lc.shift(252)
    for n in (126, 63, 21, 5):
        df["r%d" % n] = lc - lc.shift(n)
    s50, s200 = c.rolling(50).mean(), c.rolling(200).mean()
    lr = lc.diff()
    # columns setups_lib already has (used by the setups' rules) are kept as they are; only missing ones are added
    add = {"from52h": lambda: c / c.rolling(252, min_periods=120).max() - 1, "vs50": lambda: c / s50 - 1, "vs200": lambda: c / s200 - 1,
           "slope50": lambda: s50 / s50.shift(10) - 1, "slope200": lambda: s200 / s200.shift(20) - 1,
           "rv20": lambda: lr.rolling(20).std() * np.sqrt(252)}
    for k, f in add.items():
        if k not in df:
            df[k] = f()
    df["from52l"] = c / c.rolling(252, min_periods=120).min() - 1
    df["above_200x"] = (s50 > s200).astype(float)
    df["rv60"] = lr.rolling(60).std() * np.sqrt(252)
    df["vratio"] = df.rv20 / df.rv60
    if "bbw_pct" not in df:
        sd20 = c.rolling(20).std()
        bbw = 4 * sd20 / c.rolling(20).mean()
        df["bbw_pct"] = bbw.rolling(252, min_periods=120).rank(pct=True)
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    if "atr" not in df:
        df["atr"] = tr.rolling(14).mean() / c
    if "vr" not in df:
        df["vr"] = v / v.rolling(50).mean()
    obv = (np.sign(c.diff()).fillna(0) * v).cumsum()
    df["obv20"] = (obv - obv.shift(20)) / v.rolling(20).sum().replace(0, np.nan)
    upv = (v * (c > c.shift())).rolling(20).sum()
    df["upvol20"] = upv / v.rolling(20).sum().replace(0, np.nan)
    d = c.diff()
    up, dn = d.clip(lower=0), (-d).clip(lower=0)
    if "rsi" not in df:
        df["rsi"] = 100 - 100 / (1 + up.ewm(alpha=1 / 14, adjust=False).mean() / dn.ewm(alpha=1 / 14, adjust=False).mean().replace(0, np.nan))
    df["rsi2"] = 100 - 100 / (1 + up.ewm(alpha=1 / 2, adjust=False).mean() / dn.ewm(alpha=1 / 2, adjust=False).mean().replace(0, np.nan))
    ll, hh = l.rolling(14).min(), h.rolling(14).max()
    df["stoch"] = (100 * (c - ll) / (hh - ll).replace(0, np.nan)).rolling(3).mean()
    df["willr"] = -100 * (hh - c) / (hh - ll).replace(0, np.nan)
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    df["macdn"] = (macd - macd.ewm(span=9, adjust=False).mean()) / c
    upm, dnm = h.diff(), -l.diff()
    pdm = pd.Series(np.where((upm > dnm) & (upm > 0), upm, 0.0), index=c.index)
    ndm = pd.Series(np.where((dnm > upm) & (dnm > 0), dnm, 0.0), index=c.index)
    atr14 = tr.ewm(alpha=1 / 14, adjust=False).mean()
    pdi = 100 * pdm.ewm(alpha=1 / 14, adjust=False).mean() / atr14.replace(0, np.nan)
    ndi = 100 * ndm.ewm(alpha=1 / 14, adjust=False).mean() / atr14.replace(0, np.nan)
    df["adx"] = (100 * (pdi - ndi).abs() / (pdi + ndi).replace(0, np.nan)).ewm(alpha=1 / 14, adjust=False).mean()
    df["di_gap"] = pdi - ndi
    if "tv_ma" not in df:
        R = TR.ratings(df)
        df["tv_ma"], df["tv_osc"] = R.tv_ma.values, R.tv_osc.values
    df["gap"] = o / c.shift() - 1
    df["clv"] = ((c - l) - (h - c)) / (h - l).replace(0, np.nan)
    bull = (c > o) & (c.shift() < o.shift()) & (c >= o.shift()) & (o <= c.shift())
    bear = (c < o) & (c.shift() > o.shift()) & (c <= o.shift()) & (o >= c.shift())
    df["engulf"] = np.where(bull, 1.0, np.where(bear, -1.0, 0.0))
    return df


def market_features(frames, market_of):
    """Adds the market's median 1- and 3-month return and the stock's relative strength (needs r21 / r63 on every frame)."""
    rows = []
    for s, df in frames.items():
        rows.append(pd.DataFrame({"date": df.date.values, "market": market_of[s], "r21": df.r21.values, "r63": df.r63.values}))
    M = pd.concat(rows, ignore_index=True).groupby(["market", "date"])[["r21", "r63"]].median()
    for s, df in frames.items():
        key = pd.MultiIndex.from_arrays([[market_of[s]] * len(df), df.date.values])
        mm = M.reindex(key)
        df["mkt_r21"], df["mkt_r63"] = mm.r21.values, mm.r63.values
        df["rs63"] = df.r63 - df.mkt_r63
    return frames


def outcomes(df, h=42, up=0.20, down=0.20):
    """rise: a close at least 20% above within h days; fall: a close at least 20% below within h days (NaN until known)."""
    c = df.c.values.astype(float)
    n = len(c)
    rev = pd.Series(c[::-1])
    fmax = rev.shift(1).rolling(h, min_periods=1).max().values[::-1] / c - 1
    fmin = rev.shift(1).rolling(h, min_periods=1).min().values[::-1] / c - 1
    avail = np.minimum(np.arange(n)[::-1], h)
    rise = np.where((avail >= h) | (fmax >= up), (fmax >= up).astype(float), np.nan)
    fall = np.where((avail >= h) | (fmin <= -down), (fmin <= -down).astype(float), np.nan)
    rise[-1] = np.nan
    fall[-1] = np.nan
    df["y_rise"], df["y_fall"] = rise, fall
    return df
