#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Barras no temporales construidas a partir de las velas de 15 m (Binance). Cada barra guarda:
  open  = apertura de la primera vela de 15 m de la barra (el precio al que se puede entrar de verdad)
  high/low = extremos reales de esas velas de 15 m (para comprobar stops con honradez)
  close = cierre de la última vela de 15 m; volume = suma; el índice es la hora de CIERRE de la barra.
Así «entrar a la apertura de la barra siguiente» equivale a entrar en la primera vela de 15 m después de la señal.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import motor_sol as M


def _agrupar(d15: pd.DataFrame, fin: np.ndarray) -> pd.DataFrame:
    """fin = índices (posiciones) de la última vela de 15 m de cada barra, crecientes."""
    ini = np.concatenate([[0], fin[:-1] + 1])
    o, h, l, c, v = (d15[k].to_numpy() for k in ("open", "high", "low", "close", "volume"))
    hmax = np.maximum.reduceat(h, ini)
    lmin = np.minimum.reduceat(l, ini)
    vs = np.add.reduceat(v, ini)
    t = d15.index[fin] + pd.Timedelta("15min")
    out = pd.DataFrame({"open": o[ini], "high": hmax, "low": lmin, "close": c[fin], "volume": vs}, index=t)
    return out[~out.index.duplicated()]


def horas_media(b: pd.DataFrame) -> float:
    return float(pd.Series(b.index).diff().dt.total_seconds().median() / 3600)


def barras_rango(d15, pct):
    """Cierra la barra cuando (máx − mín) desde su inicio ≥ pct % del precio de apertura de la barra."""
    h, l, o = d15["high"].to_numpy(), d15["low"].to_numpy(), d15["open"].to_numpy()
    fin = []
    hi, lo, ref = h[0], l[0], o[0]
    for i in range(len(h)):
        hi, lo = max(hi, h[i]), min(lo, l[i])
        if hi - lo >= pct / 100 * ref:
            fin.append(i)
            if i + 1 < len(h):
                ref = o[i + 1]
            hi, lo = -np.inf, np.inf
    return _agrupar(d15, np.array(fin))


def barras_volatilidad(d15, pct):
    """Cierra la barra cuando la suma de |rendimientos| de 15 m dentro de ella ≥ pct %."""
    r = np.abs(np.diff(np.log(d15["close"].to_numpy()), prepend=np.log(d15["open"].iloc[0])))
    fin, acc = [], 0.0
    for i, x in enumerate(r):
        acc += x
        if acc >= pct / 100:
            fin.append(i)
            acc = 0.0
    return _agrupar(d15, np.array(fin))


def barras_volumen(d15, horas_obj=4.0):
    """Cada barra = el volumen medio de `horas_obj` horas de los 30 días anteriores (umbral adaptativo, sin mirar al futuro)."""
    v = d15["volume"].to_numpy()
    umbral = (pd.Series(v).rolling(96 * 30, min_periods=96 * 5).mean().shift(1) * 4 * horas_obj).to_numpy()
    fin, acc = [], 0.0
    for i in range(len(v)):
        acc += v[i]
        if np.isfinite(umbral[i]) and acc >= umbral[i]:
            fin.append(i)
            acc = 0.0
    return _agrupar(d15, np.array(fin))


def renko(d15, k_atr=1.0):
    """Ladrillos de tamaño k × ATR14 diario (el del día anterior). Una barra por cada vela de 15 m que completa
    al menos un ladrillo; columna 'dir' = +1/−1 (dirección del último ladrillo)."""
    dia = d15.resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    atr_d = M.atr(dia).shift(1).reindex(d15.index, method="ffill").to_numpy()
    c = d15["close"].to_numpy()
    fin, dirs = [], []
    base = c[0]
    for i in range(len(c)):
        tam = k_atr * atr_d[i]
        if not np.isfinite(tam) or tam <= 0:
            base = c[i]
            continue
        if c[i] >= base + tam:
            base += tam * np.floor((c[i] - base) / tam)
            fin.append(i); dirs.append(1)
        elif c[i] <= base - tam:
            base -= tam * np.floor((base - c[i]) / tam)
            fin.append(i); dirs.append(-1)
    b = _agrupar(d15, np.array(fin))
    b["dir"] = np.array(dirs)[: len(b)]
    return b


def kagi(c: pd.Series, pct):
    """Estado yang (+1) / yin (−1) de Kagi con giro de pct %. Yang cuando el precio supera el último hombro
    (máximo anterior); yin cuando cae bajo la última cintura (mínimo anterior). Devuelve la serie de estados."""
    x = c.to_numpy()
    est = np.zeros(len(x))
    direc, ext = 1, x[0]          # dirección de la línea actual y su extremo
    hombro, cintura = x[0], x[0]
    estado = 0
    for i in range(1, len(x)):
        p = x[i]
        if direc == 1:
            if p > ext:
                ext = p
            elif p <= ext * (1 - pct / 100):
                hombro, direc, ext = ext, -1, p
        else:
            if p < ext:
                ext = p
            elif p >= ext * (1 + pct / 100):
                cintura, direc, ext = ext, 1, p
        if p > hombro and hombro != x[0]:
            estado = 1
        elif p < cintura and cintura != x[0]:
            estado = -1
        est[i] = estado
    return pd.Series(est, c.index)


def punto_figura(c: pd.Series, caja_pct, giro=3):
    """Señal de doble techo (+1) / doble suelo (−1) de punto y figura con cajas logarítmicas de caja_pct %
    (solo cierres). +1 cuando una columna de X supera el tope de la columna de X anterior; −1 al revés."""
    lc = np.log(c.to_numpy())
    niv = np.floor(lc / np.log(1 + caja_pct / 100))
    sen = np.zeros(len(lc))
    direc, tope, fondo = 1, niv[0], niv[0]
    prev_x, prev_o = np.inf, -np.inf
    for i in range(1, len(lc)):
        n = niv[i]
        if direc == 1:
            if n > tope:
                if tope <= prev_x < n:
                    sen[i] = 1
                tope = n
            elif n <= tope - giro:
                prev_x, direc, fondo = tope, -1, n
        else:
            if n < fondo:
                if fondo >= prev_o > n:
                    sen[i] = -1
                fondo = n
            elif n >= fondo + giro:
                prev_o, direc, tope = fondo, 1, n
    return pd.Series(sen, c.index)


def heikin_ashi(d):
    ha_c = (d["open"] + d["high"] + d["low"] + d["close"]) / 4
    ha_o = ha_c.copy()
    ha_o.iloc[0] = (d["open"].iloc[0] + d["close"].iloc[0]) / 2
    hc, ho = ha_c.to_numpy().copy(), ha_o.to_numpy().copy()
    for i in range(1, len(d)):
        ho[i] = (ho[i - 1] + hc[i - 1]) / 2
    ha_o = pd.Series(ho, d.index)
    ha_h = pd.concat([d["high"], ha_o, ha_c], axis=1).max(axis=1)
    ha_l = pd.concat([d["low"], ha_o, ha_c], axis=1).min(axis=1)
    return pd.DataFrame({"open": ha_o, "high": ha_h, "low": ha_l, "close": ha_c})
