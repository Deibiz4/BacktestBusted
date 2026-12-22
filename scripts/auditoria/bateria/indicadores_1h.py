#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Indicadores y utilidades para la bateria en 1 h (estrategias/BATERIA_1H_2026_10.md)."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view


def ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().to_numpy()


def sma(x, n):
    return pd.Series(x).rolling(n).mean().to_numpy()


def std(x, n):
    return pd.Series(x).rolling(n).std().to_numpy()


def wma(x, n):
    w = np.arange(1, n + 1, dtype=float)
    return pd.Series(x).rolling(n).apply(lambda v: np.dot(v, w) / w.sum(), raw=True).to_numpy()


def hma(x, n):
    return wma(2 * wma(x, n // 2) - wma(x, n), int(math.sqrt(n)))


def rsi(c, n=14):
    d = np.diff(c, prepend=np.nan)
    up = pd.Series(np.where(d > 0, d, 0.0)).ewm(alpha=1 / n, adjust=False).mean()
    dn = pd.Series(np.where(d < 0, -d, 0.0)).ewm(alpha=1 / n, adjust=False).mean()
    return (100 - 100 / (1 + up / dn.replace(0, np.nan))).to_numpy()


def dmi(h, l, c, n=14):
    up, dn = np.diff(h, prepend=np.nan), -np.diff(l, prepend=np.nan)
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    c1 = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - c1), np.abs(l - c1)]), axis=0)
    w = lambda x: pd.Series(x).ewm(alpha=1 / n, adjust=False).mean()
    atr = w(tr)
    pdi, mdi = 100 * w(pdm) / atr, 100 * w(mdm) / atr
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return pdi.to_numpy(), mdi.to_numpy(), w(dx.fillna(0)).to_numpy()


def macd(c, f=12, s=26, sig=9):
    m = ema(c, f) - ema(c, s)
    sg = ema(m, sig)
    return m, sg, m - sg


def rmax(x, n):
    return pd.Series(x).rolling(n).max().to_numpy()


def rmin(x, n):
    return pd.Series(x).rolling(n).min().to_numpy()


def previo(x, k=1):
    return np.r_[np.full(k, np.nan), x[:-k]]


def cruce_arriba(a, b):
    a1, b1 = previo(a), (previo(b) if np.ndim(b) else b)
    return (a > b) & (a1 <= b1)


def cruce_abajo(a, b):
    a1, b1 = previo(a), (previo(b) if np.ndim(b) else b)
    return (a < b) & (a1 >= b1)


def primera(cond):
    """True solo en la primera vela de cada racha de cond."""
    return cond & ~np.r_[False, cond[:-1]]


def supertrend(h, l, c, atr, m):
    n = len(c)
    hl2 = (h + l) / 2
    up, dn = hl2 - m * atr, hl2 + m * atr
    fu, fd = up.copy(), dn.copy()
    tend = np.ones(n)
    for i in range(1, n):
        fu[i] = max(up[i], fu[i - 1]) if c[i - 1] > fu[i - 1] else up[i]
        fd[i] = min(dn[i], fd[i - 1]) if c[i - 1] < fd[i - 1] else dn[i]
        if c[i] > fd[i - 1]:
            tend[i] = 1
        elif c[i] < fu[i - 1]:
            tend[i] = -1
        else:
            tend[i] = tend[i - 1]
    return tend


def kalman_tendencia(c, q=1e-4, r=1e-2):
    """Filtro de Kalman nivel + pendiente sobre log(precio). Devuelve la pendiente filtrada."""
    z = np.log(c)
    x = np.array([z[0], 0.0]); P = np.eye(2)
    F = np.array([[1, 1], [0, 1]]); H = np.array([[1, 0]]); Q = q * np.eye(2)
    pend = np.zeros(len(z))
    for i in range(len(z)):
        x = F @ x; P = F @ P @ F.T + Q
        y = z[i] - (H @ x)[0]
        S = (H @ P @ H.T)[0, 0] + r
        K = (P @ H.T)[:, 0] / S
        x = x + K * y
        P = (np.eye(2) - np.outer(K, H[0])) @ P
        pend[i] = x[1]
    return pend


def estocastico(h, l, c, n=14, s=3):
    k = 100 * (c - rmin(l, n)) / (rmax(h, n) - rmin(l, n))
    return sma(k, s)


def stoch_rsi(c, n=14, s=3):
    r = rsi(c, n)
    k = 100 * (r - rmin(r, n)) / (rmax(r, n) - rmin(r, n))
    return sma(k, s)


def kdj(h, l, c, n=9):
    rsv = 100 * (c - rmin(l, n)) / (rmax(h, n) - rmin(l, n))
    K = np.full(len(c), 50.0); D = np.full(len(c), 50.0)
    for i in range(1, len(c)):
        v = rsv[i] if np.isfinite(rsv[i]) else 50.0
        K[i] = 2 / 3 * K[i - 1] + v / 3
        D[i] = 2 / 3 * D[i - 1] + K[i] / 3
    return 3 * K - 2 * D


def regresion(c, n=100):
    """Valor de la recta de regresion en la ultima vela de cada ventana y desviacion de los residuos."""
    x = np.arange(n, dtype=float)
    out_l, out_s = np.full(len(c), np.nan), np.full(len(c), np.nan)
    if len(c) < n:
        return out_l, out_s
    w = sliding_window_view(c, n)
    xm = x.mean()
    b = ((w - w.mean(axis=1, keepdims=True)) * (x - xm)).sum(axis=1) / ((x - xm) ** 2).sum()
    a = w.mean(axis=1) - b * xm
    linea = a + b * (n - 1)
    resid = w - (a[:, None] + b[:, None] * x)
    out_l[n - 1:], out_s[n - 1:] = linea, resid.std(axis=1)
    return out_l, out_s


def cci(h, l, c, n):
    tp = (h + l + c) / 3
    out = np.full(len(c), np.nan)
    if len(c) < n:
        return out
    v = sliding_window_view(tp, n)
    m = v.mean(axis=1)
    mad = np.abs(v - m[:, None]).mean(axis=1)
    out[n - 1:] = (tp[n - 1:] - m) / (0.015 * mad + 1e-10)
    return out


def pivotes(h, l, k):
    """Pivotes de k velas a cada lado (se conocen k velas despues). Devuelve indices de maximos y minimos."""
    ph = np.where(pd.Series(h).rolling(2 * k + 1, center=True).max().to_numpy() == h)[0]
    pl = np.where(pd.Series(l).rolling(2 * k + 1, center=True).min().to_numpy() == l)[0]
    return ph, pl


def zigzag(h, l, k):
    """Secuencia alternada de pivotes [(idx, precio, tipo +1 max / -1 min)], conocida en idx + k."""
    ph, pl = pivotes(h, l, k)
    ev = sorted([(i, h[i], 1) for i in ph] + [(i, l[i], -1) for i in pl])
    zz = []
    for e in ev:
        if zz and zz[-1][2] == e[2]:
            if (e[2] == 1 and e[1] > zz[-1][1]) or (e[2] == -1 and e[1] < zz[-1][1]):
                zz[-1] = e
        else:
            zz.append(e)
    return zz


def hurst_rs(c, n=100):
    lr = np.diff(np.log(c), prepend=np.nan)
    out = np.full(len(c), np.nan)
    if len(c) <= n:
        return out
    w = sliding_window_view(np.nan_to_num(lr), n)
    dev = np.cumsum(w - w.mean(axis=1, keepdims=True), axis=1)
    rs = (dev.max(axis=1) - dev.min(axis=1)) / (w.std(axis=1) + 1e-12)
    out[n - 1:] = np.log(np.maximum(rs, 1e-9)) / math.log(n)
    return out


def choppiness(h, l, c, n=14):
    c1 = previo(c)
    tr = np.nanmax(np.vstack([h - l, np.abs(h - c1), np.abs(l - c1)]), axis=0)
    s = pd.Series(tr).rolling(n).sum().to_numpy()
    return 100 * np.log10(s / (rmax(h, n) - rmin(l, n))) / math.log10(n)


def horas(dt):
    return pd.DatetimeIndex(dt).hour.to_numpy()


def dias(dt):
    return pd.DatetimeIndex(dt).floor("D").to_numpy()
