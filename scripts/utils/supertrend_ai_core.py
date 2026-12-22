# -*- coding: utf-8 -*-
"""
SuperTrend AI (Clustering) de LuxAlgo: el cálculo, compartido por la prueba (scripts/auditoria/supertrend_ai.py) y el
bot. Réplica del script público de TradingView
(CC BY-NC-SA 4.0, © LuxAlgo), comprobada contra su código el 5-nov-2026.

  1. 9 SuperTrends a la vez (ATR 10; factores 1 a 5 de 0,5 en 0,5).
  2. Rendimiento de cada uno: media exponencial (alfa = 2/(memoria+1)) de (cierre − cierre anterior) × signo(cierre
     anterior − línea anterior de ese SuperTrend).
  3. K-means con 3 grupos sobre los 9 rendimientos (centros iniciales: percentiles 25, 50 y 75). Factor = media de
     los factores del grupo elegido (2 = «Best»); si el grupo queda vacío, se mantiene el factor anterior.
  4. SuperTrend final con ese factor; os = 1 alcista / 0 bajista; ts = la línea (trailing stop).
  5. Nota de la señal = int(10 × max(rendimiento medio del grupo, 0) / EMA(|cierre − cierre anterior|, memoria)).
Solo numpy.
"""
from __future__ import annotations

import numpy as np

FACTORES = np.arange(1.0, 5.0 + 1e-9, 0.5)
ATR_N = 10


def atr_ta(h, l, c, n):
    """ta.atr de Pine: RMA del rango verdadero, sembrada con la media de las n primeras."""
    tr = np.maximum(h - l, np.maximum(np.abs(h - np.r_[np.nan, c[:-1]]), np.abs(l - np.r_[np.nan, c[:-1]])))
    tr[0] = h[0] - l[0]
    out = np.full(len(tr), np.nan)
    if len(tr) < n:
        return out
    out[n - 1] = tr[:n].mean()
    a = 1.0 / n
    for i in range(n, len(tr)):
        out[i] = out[i - 1] + a * (tr[i] - out[i - 1])
    return out


def ema_ta(x, n):
    """ta.ema de Pine: sembrada con el primer valor."""
    out = np.full(len(x), np.nan)
    a = 2.0 / (n + 1)
    prev = np.nan
    for i, v in enumerate(x):
        if np.isnan(v):
            out[i] = prev
            continue
        prev = v if np.isnan(prev) else prev + a * (v - prev)
        out[i] = prev
    return out


def kmeans3(data, max_iter=1000):
    cent = np.percentile(data, [25, 50, 75])
    asig = None
    for _ in range(max_iter + 1):
        d = np.abs(data[:, None] - cent[None, :])
        d = np.where(np.isnan(d), np.inf, d)
        asig = d.argmin(axis=1)
        nuevo = np.array([data[asig == k].mean() if np.any(asig == k) else np.nan for k in range(3)])
        if np.allclose(nuevo, cent, equal_nan=True):
            break
        cent = nuevo
    return asig, cent


def supertrend_ai(h, l, c, memoria=10, grupo=2):
    """Devuelve (os, ts, nota, factor) por vela."""
    h, l, c = (np.asarray(x, dtype=float) for x in (h, l, c))
    n = len(c)
    hl2 = (h + l) / 2
    atr = atr_ta(h, l, c, ATR_N)
    den = ema_ta(np.r_[np.nan, np.abs(np.diff(c))], int(memoria))
    k = len(FACTORES)
    up_b, lo_b = hl2[0] * np.ones(k), hl2[0] * np.ones(k)
    trend = np.zeros(k)
    salida = np.full(k, np.nan)
    perf = np.zeros(k)
    alfa = 2.0 / (memoria + 1)
    target = np.nan
    upper = lower = hl2[0]
    os_ = 0
    os_arr = np.zeros(n, dtype=int)
    ts_arr = np.full(n, np.nan)
    nota = np.full(n, np.nan)
    factor_arr = np.full(n, np.nan)
    for i in range(1, n):
        if np.isnan(atr[i]):
            continue
        up = hl2[i] + atr[i] * FACTORES
        dn = hl2[i] - atr[i] * FACTORES
        trend = np.where(c[i] > up_b, 1, np.where(c[i] < lo_b, 0, trend))
        up_b = np.where(c[i - 1] < up_b, np.minimum(up, up_b), up)
        lo_b = np.where(c[i - 1] > lo_b, np.maximum(dn, lo_b), dn)
        diff = np.nan_to_num(np.sign(c[i - 1] - salida))
        perf = perf + alfa * ((c[i] - c[i - 1]) * diff - perf)
        salida = np.where(trend == 1, lo_b, up_b)
        asig, _ = kmeans3(perf.copy())
        en_grupo = asig == grupo
        # como el original: target = nz(media del grupo, target anterior); perf_idx = max(nz(media), 0) / den
        media_perf = perf[en_grupo].mean() if np.any(en_grupo) else 0.0
        if np.any(en_grupo):
            target = FACTORES[en_grupo].mean()
        p_idx = max(media_perf, 0.0) / den[i] if den[i] and not np.isnan(den[i]) else np.nan
        if np.isnan(target):
            continue
        up_f, dn_f = hl2[i] + atr[i] * target, hl2[i] - atr[i] * target
        upper = min(up_f, upper) if c[i - 1] < upper else up_f
        lower = max(dn_f, lower) if c[i - 1] > lower else dn_f
        os_ = 1 if c[i] > upper else (0 if c[i] < lower else os_)
        os_arr[i] = os_
        ts_arr[i] = lower if os_ else upper
        nota[i] = np.floor(p_idx * 10) if not np.isnan(p_idx) else np.nan
        factor_arr[i] = target
    return os_arr, ts_arr, nota, factor_arr
