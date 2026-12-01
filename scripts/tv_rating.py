#!/usr/bin/env python3
"""TradingView's technical ratings ("Moving averages", "Oscillators" and the summary "Technical rating" shown under every chart and in the
screener as Recommend.MA, Recommend.Other and Recommend.All), recomputed from daily bars the way TradingView describes them, so they can be
tested on past data. Each indicator votes +1 (buy), -1 (sell) or 0 (neutral); a rating is the average vote, from -1 (strong sell) to +1 (strong buy).

  Moving averages (15 votes): close above/below SMA and EMA 10, 20, 30, 50, 100, 200, the Ichimoku base line (26), VWMA 20 and Hull MA 9.
  Oscillators (11 votes): RSI 14, Stochastic 14/3/3, CCI 20, ADX 14, Awesome Oscillator, Momentum 10, MACD 12/26/9, Stochastic RSI 3/3/14/14,
  Williams %R 14, Bull Bear Power 13 and Ultimate Oscillator 7/14/28.
Summary = (MA rating + oscillator rating) / 2. The rules follow TradingView's help page on technical ratings, simplified where it describes
patterns (for example the Awesome Oscillator's "saucer"); study.agreement() measures how close they come to TradingView's live values.
"""
import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view


def _sma(x, n):
    return x.rolling(n, min_periods=n).mean()


def _ema(x, n):
    return x.ewm(span=n, adjust=False, min_periods=n).mean()


def _wma(x, n):
    w = np.arange(1, n + 1, dtype=float)
    a = x.values.astype(float)
    out = np.full(len(a), np.nan)
    if len(a) >= n:
        out[n - 1:] = sliding_window_view(a, n) @ w / w.sum()
    return pd.Series(out, index=x.index)


def _mad(x, n):
    a = x.values.astype(float)
    out = np.full(len(a), np.nan)
    if len(a) >= n:
        W = sliding_window_view(a, n)
        out[n - 1:] = np.mean(np.abs(W - W.mean(axis=1, keepdims=True)), axis=1)
    return pd.Series(out, index=x.index)


def _vote(buy, sell):
    return np.where(buy, 1.0, np.where(sell, -1.0, 0.0))


def ratings(df):
    """df with o, h, l, c, v (daily, oldest first) -> DataFrame with tv_ma, tv_osc, tv_all (same index)."""
    c, h, l = df.c.astype(float), df.h.astype(float), df.l.astype(float)
    v = df.v.astype(float).fillna(0)
    votes_ma = []
    for n in (10, 20, 30, 50, 100, 200):
        for m in (_sma(c, n), _ema(c, n)):
            votes_ma.append(_vote(c > m, c < m))
    base = (h.rolling(26).max() + l.rolling(26).min()) / 2
    votes_ma.append(_vote(c > base, c < base))
    vwma = (c * v).rolling(20).sum() / v.rolling(20).sum().replace(0, np.nan)
    votes_ma.append(_vote(c > vwma, c < vwma))
    hull = _wma(2 * _wma(c, 4) - _wma(c, 9), 3)
    votes_ma.append(_vote(c > hull, c < hull))

    votes_o = []
    d = c.diff()
    up, dn = d.clip(lower=0), (-d).clip(lower=0)
    rsi = 100 - 100 / (1 + up.ewm(alpha=1 / 14, adjust=False).mean() / dn.ewm(alpha=1 / 14, adjust=False).mean().replace(0, np.nan))
    votes_o.append(_vote((rsi < 30) & (rsi > rsi.shift()), (rsi > 70) & (rsi < rsi.shift())))
    ll, hh = l.rolling(14).min(), h.rolling(14).max()
    k = _sma(100 * (c - ll) / (hh - ll).replace(0, np.nan), 3)
    dd = _sma(k, 3)
    votes_o.append(_vote((k < 20) & (dd < 20) & (k > dd), (k > 80) & (dd > 80) & (k < dd)))
    tp = (h + l + c) / 3
    md = _mad(tp, 20)
    cci = (tp - _sma(tp, 20)) / (0.015 * md.replace(0, np.nan))
    votes_o.append(_vote((cci < -100) & (cci > cci.shift()), (cci > 100) & (cci < cci.shift())))
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    upm, dnm = h.diff(), -l.diff()
    pdm = pd.Series(np.where((upm > dnm) & (upm > 0), upm, 0.0), index=c.index)
    ndm = pd.Series(np.where((dnm > upm) & (dnm > 0), dnm, 0.0), index=c.index)
    atr = tr.ewm(alpha=1 / 14, adjust=False).mean()
    pdi = 100 * pdm.ewm(alpha=1 / 14, adjust=False).mean() / atr.replace(0, np.nan)
    ndi = 100 * ndm.ewm(alpha=1 / 14, adjust=False).mean() / atr.replace(0, np.nan)
    adx = (100 * (pdi - ndi).abs() / (pdi + ndi).replace(0, np.nan)).ewm(alpha=1 / 14, adjust=False).mean()
    votes_o.append(_vote((adx > 20) & (pdi > ndi), (adx > 20) & (pdi < ndi)))
    mp = (h + l) / 2
    ao = _sma(mp, 5) - _sma(mp, 34)
    votes_o.append(_vote(((ao > 0) & (ao > ao.shift())) | ((ao > 0) & (ao.shift() <= 0)), ((ao < 0) & (ao < ao.shift())) | ((ao < 0) & (ao.shift() >= 0))))
    mom = c - c.shift(10)
    votes_o.append(_vote(mom > mom.shift(), mom < mom.shift()))
    macd = _ema(c, 12) - _ema(c, 26)
    sig = _ema(macd, 9)
    votes_o.append(_vote(macd > sig, macd < sig))
    rmin, rmax = rsi.rolling(14).min(), rsi.rolling(14).max()
    sk = _sma(100 * (rsi - rmin) / (rmax - rmin).replace(0, np.nan), 3)
    sd = _sma(sk, 3)
    votes_o.append(_vote((sk < 20) & (sd < 20) & (sk > sd), (sk > 80) & (sd > 80) & (sk < sd)))
    wr = -100 * (hh - c) / (hh - ll).replace(0, np.nan)
    votes_o.append(_vote((wr < -80) & (wr > wr.shift()), (wr > -20) & (wr < wr.shift())))
    e13 = _ema(c, 13)
    bbp = (h - e13) + (l - e13)
    votes_o.append(_vote((bbp > 0) & (bbp > bbp.shift()), (bbp < 0) & (bbp < bbp.shift())))
    bp = c - pd.concat([l, c.shift()], axis=1).min(axis=1)
    trr = pd.concat([h, c.shift()], axis=1).max(axis=1) - pd.concat([l, c.shift()], axis=1).min(axis=1)
    av = lambda n: bp.rolling(n).sum() / trr.rolling(n).sum().replace(0, np.nan)
    uo = 100 * (4 * av(7) + 2 * av(14) + av(28)) / 7
    votes_o.append(_vote(uo > 70, uo < 30))

    ma = np.nanmean(np.column_stack(votes_ma), axis=1)
    osc = np.nanmean(np.column_stack(votes_o), axis=1)
    ok = c.notna().values & (np.arange(len(c)) >= 200)
    out = pd.DataFrame({"tv_ma": np.where(ok, ma, np.nan), "tv_osc": np.where(ok, osc, np.nan)}, index=df.index)
    out["tv_all"] = (out.tv_ma + out.tv_osc) / 2
    return out


def agreement(pairs):
    """pairs: list of (replica_all, tv_all, replica_ma, tv_ma, replica_osc, tv_osc) -> correlations and mean absolute gaps."""
    A = np.array([p for p in pairs if all(x is not None and np.isfinite(x) for x in p)], dtype=float)
    if len(A) < 20:
        return None
    out = dict(n=int(len(A)))
    for i, name in ((0, "all"), (2, "ma"), (4, "osc")):
        out[name] = dict(corr=float(np.corrcoef(A[:, i], A[:, i + 1])[0, 1]), gap=float(np.mean(np.abs(A[:, i] - A[:, i + 1]))))
    return out
