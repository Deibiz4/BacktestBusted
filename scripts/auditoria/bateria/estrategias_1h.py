#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bateria en velas de 1 hora (estrategias/BATERIA_1H_2026_10.md). Reglas canonicas fijadas antes de probar.
Todo pasa por motor.py (mismo metodo y liston que la bateria del 5-oct).

Uso: python scripts/auditoria/bateria/estrategias_1h.py [clave ...]   (sin claves: todas)
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor as M  # noqa: E402
import indicadores_1h as I  # noqa: E402
import estrategias_senal as E  # noqa: E402
from motor import Salida, Senales  # noqa: E402

import os
MARCO = os.environ.get("BATERIA_MARCO", "1H")   # 6-oct: tambien se usa para repetir familias en 4H
SLTP = [(1.5, 3.0), (2.0, 4.0), (2.0, 6.0)]
TOPE = 48
STOP_MIN_ATR = 0.5


def arr(datos, s):
    df = datos.df[s]
    h, l, c, atr = datos.arr[s]
    return df, df["open"].to_numpy(float), h, l, c, atr, df["volume"].to_numpy(float), df["dt"].to_numpy()


def ok(i, atr, desde=300):
    return i >= desde and np.isfinite(atr[i]) and atr[i] > 0


# ═══════════════════════ Generador comun: condicion de largo / corto + stop ATR ═══════════════════════

def simple(fn):
    """fn(df, o, h, l, c, atr, v, dt, p) -> (largo, corto[, salida_largo, salida_corto]). Stop SL x ATR, objetivo TP x ATR."""
    def gen(datos, p):
        sen = Senales()
        for s in datos.df:
            df, o, h, l, c, atr, v, dt = arr(datos, s)
            r = fn(df, o, h, l, c, atr, v, dt, p)
            largo, corto = np.nan_to_num(r[0]).astype(bool), np.nan_to_num(r[1]).astype(bool)
            if len(r) > 2:
                sen.salidas_ind[s] = (np.nan_to_num(r[2]).astype(bool), np.nan_to_num(r[3]).astype(bool))
            for i in np.where(largo)[0]:
                if ok(i, atr):
                    sen.add(df, s, i, 1, c[i], p["sl"] * atr[i])
            for i in np.where(corto)[0]:
                if ok(i, atr):
                    sen.add(df, s, i, -1, c[i], p["sl"] * atr[i])
        tp = p.get("tp")
        return sen, Salida(objetivo_r=(tp / p["sl"]) if tp else None, velas=p.get("velas", TOPE))
    return gen


def rej(variantes=None, sltp=SLTP, **fijos):
    variantes = variantes or [{}]
    out = {}
    for v in variantes:
        for sl, tp in sltp:
            p = dict(fijos, **v, sl=sl, tp=tp)
            etiqueta = " ".join(f"{k}={x}" for k, x in v.items()) + f" SL{sl}/TP{tp}"
            out[f"1H {etiqueta.strip()}"] = (MARCO, p)
    return out


def rej_sin_tp(variantes=None, sls=(1.5, 2.5), **fijos):
    """Para las de salida propia (indicador o tiempo): solo varia el stop."""
    variantes = variantes or [{}]
    out = {}
    for v in variantes:
        for sl in sls:
            p = dict(fijos, **v, sl=sl, tp=None)
            out[f"1H {' '.join(f'{k}={x}' for k, x in v.items())} SL{sl}".replace("  ", " ")] = (MARCO, p)
    return out


# ═══════════════════════ 1-15: tendencia y momentum ═══════════════════════

def f_adx(df, o, h, l, c, atr, v, dt, p):
    pdi, mdi, x = I.dmi(h, l, c)
    return I.cruce_arriba(pdi, mdi) & (x > p["a"]), I.cruce_abajo(pdi, mdi) & (x > p["a"])


def f_ema_cross(df, o, h, l, c, atr, v, dt, p):
    e20, e50, e200 = I.ema(c, 20), I.ema(c, 50), I.ema(c, 200)
    return I.cruce_arriba(e20, e50) & (c > e200), I.cruce_abajo(e20, e50) & (c < e200)


def f_ema_stack(df, o, h, l, c, atr, v, dt, p):
    e8, e21, e55, e200 = (I.ema(c, n) for n in (8, 21, 55, 200))
    return I.primera((e8 > e21) & (e21 > e55) & (e55 > e200)), I.primera((e8 < e21) & (e21 < e55) & (e55 < e200))


def f_hma(df, o, h, l, c, atr, v, dt, p):
    a, b = I.hma(c, 16), I.hma(c, 48)
    return I.cruce_arriba(a, b), I.cruce_abajo(a, b)


def f_supertrend(df, o, h, l, c, atr, v, dt, p):
    t = I.supertrend(h, l, c, atr, p["m"])
    t1 = I.previo(t)
    return (t == 1) & (t1 == -1), (t == -1) & (t1 == 1)


def f_ichimoku(df, o, h, l, c, atr, v, dt, p):
    ten = (I.rmax(h, 9) + I.rmin(l, 9)) / 2
    kij = (I.rmax(h, 26) + I.rmin(l, 26)) / 2
    sa = I.previo((ten + kij) / 2, 26)
    sb = I.previo((I.rmax(h, 52) + I.rmin(l, 52)) / 2, 26)
    techo, suelo = np.fmax(sa, sb), np.fmin(sa, sb)
    return I.cruce_arriba(ten, kij) & (c > techo), I.cruce_abajo(ten, kij) & (c < suelo)


def f_kalman(df, o, h, l, c, atr, v, dt, p):
    pend = I.kalman_tendencia(c)
    return I.cruce_arriba(pend, 0.0), I.cruce_abajo(pend, 0.0)


def f_macd(df, o, h, l, c, atr, v, dt, p):
    _, _, hist = I.macd(c)
    e200 = I.ema(c, 200)
    return I.cruce_arriba(hist, 0.0) & (c > e200), I.cruce_abajo(hist, 0.0) & (c < e200)


def f_roc(df, o, h, l, c, atr, v, dt, p):
    r = [c / I.previo(c, n) - 1 for n in (3, 8, 24)]
    return I.primera((r[0] > 0) & (r[1] > 0) & (r[2] > 0)), I.primera((r[0] < 0) & (r[1] < 0) & (r[2] < 0))


def f_chandelier(df, o, h, l, c, atr, v, dt, p):
    hi22, lo22 = I.previo(I.rmax(h, 22)), I.previo(I.rmin(l, 22))
    sal_l = c < I.rmax(h, 22) - 3 * atr
    sal_c = c > I.rmin(l, 22) + 3 * atr
    return c > hi22, c < lo22, sal_l, sal_c


def f_squeeze(df, o, h, l, c, atr, v, dt, p):
    m20, s20 = I.sma(c, 20), I.std(c, 20)
    atr20 = pd.Series(np.r_[np.nan, np.abs(np.diff(c))]).rolling(20).mean().to_numpy()   # aprox. del ATR del canal
    kc_rng = 1.5 * pd.Series(atr).rolling(20).mean().to_numpy()
    sq = (m20 + 2 * s20 < m20 + kc_rng) & (m20 - 2 * s20 > m20 - kc_rng)
    suelta = I.previo(sq.astype(float)) == 1
    suelta &= ~sq
    mom = c - I.previo(c, 12)
    return suelta & (mom > 0), suelta & (mom < 0)


def f_atr_break(df, o, h, l, c, atr, v, dt, p):
    c1, a1 = I.previo(c), I.previo(atr)
    return c > c1 + p["k"] * a1, c < c1 - p["k"] * a1


def f_renko(df, o, h, l, c, atr, v, dt, p):
    ladrillo = pd.Series(atr).rolling(24 * 14, min_periods=48).mean().to_numpy() * np.sqrt(24)   # ~ATR diario
    n = len(c)
    largo, corto = np.zeros(n, bool), np.zeros(n, bool)
    base, dirs = None, []
    for i in range(n):
        b = ladrillo[i]
        if not np.isfinite(b) or b <= 0:
            continue
        if base is None:
            base = c[i]; continue
        while c[i] >= base + b:
            base += b; dirs.append(1)
            if len(dirs) >= 3 and dirs[-3:] == [-1, 1, 1]:
                largo[i] = True
        while c[i] <= base - b:
            base -= b; dirs.append(-1)
            if len(dirs) >= 3 and dirs[-3:] == [1, -1, -1]:
                corto[i] = True
    return largo, corto


def f_confluencia(df, o, h, l, c, atr, v, dt, p):
    e200 = I.ema(c, 200)
    _, _, x = I.dmi(h, l, c)
    m, sg, _ = I.macd(c)
    return (c > e200) & (x > 20) & I.cruce_arriba(m, sg), (c < e200) & (x > 20) & I.cruce_abajo(m, sg)


def f_elder(df, o, h, l, c, atr, v, dt, p):
    e65 = I.ema(c, 65)
    k = I.estocastico(h, l, c)
    sube, baja = e65 > I.previo(e65), e65 < I.previo(e65)
    return sube & I.cruce_arriba(k, 20.0), baja & I.cruce_abajo(k, 80.0)


# ═══════════════════════ 16-20: sesiones, pivotes y referencias intradia ═══════════════════════

SESIONES = {"asia": (0, 8), "primera_hora": (0, 1), "londres": (7, 8)}


def g_sesion(datos, p):
    ini, fin = SESIONES[p["sesion"]]
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v, dt = arr(datos, s)
        hh, dd = I.horas(dt), I.dias(dt)
        sen.salidas_ind[s] = (hh == 23, hh == 23)
        n = len(c)
        i = 0
        while i < n:
            if hh[i] != ini:
                i += 1; continue
            j = i
            while j < n and dd[j] == dd[i] and hh[j] < fin:
                j += 1
            if j >= n or j == i:
                break
            alto, bajo = h[i:j].max(), l[i:j].min()
            hecho = False
            k = j
            while k < n and dd[k] == dd[i] and hh[k] < fin + 8 and not hecho:
                if h[k] > alto and ok(k - 1, atr):
                    e = max(o[k], alto)
                    sen.add(df, s, k - 1, 1, e, max(e - bajo, STOP_MIN_ATR * atr[k - 1])); hecho = True
                elif l[k] < bajo and ok(k - 1, atr):
                    e = min(o[k], bajo)
                    sen.add(df, s, k - 1, -1, e, max(alto - e, STOP_MIN_ATR * atr[k - 1])); hecho = True
                k += 1
            i = k
    return sen, Salida(objetivo_r=2.0, velas=24)


def _diarios(h, l, c, dt):
    """Maximo, minimo y cierre del DIA ANTERIOR para cada vela."""
    dd = pd.Series(I.dias(dt))
    g = pd.DataFrame({"d": dd, "h": h, "l": l, "c": c}).groupby("d").agg(h=("h", "max"), l=("l", "min"), c=("c", "last"))
    g = g.shift(1)
    m = dd.map(g["h"]).to_numpy(), dd.map(g["l"]).to_numpy(), dd.map(g["c"]).to_numpy()
    return m


def f_camarilla(df, o, h, l, c, atr, v, dt, p):
    H, L, C = _diarios(h, l, c, dt)
    h4, l4 = C + 1.1 * (H - L) / 2, C - 1.1 * (H - L) / 2
    dd = I.dias(dt)
    nuevo_dia = np.r_[True, dd[1:] != dd[:-1]]
    largo, corto = I.cruce_arriba(c, h4) & ~nuevo_dia, I.cruce_abajo(c, l4) & ~nuevo_dia
    return largo, corto


def g_amd(datos, p):
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v, dt = arr(datos, s)
        hh, dd = I.horas(dt), I.dias(dt)
        asia = pd.DataFrame({"d": dd, "h": np.where(hh < 8, h, np.nan), "l": np.where(hh < 8, l, np.nan)}).groupby("d").agg(h=("h", "max"), l=("l", "min"))
        ah, al = pd.Series(dd).map(asia["h"]).to_numpy(), pd.Series(dd).map(asia["l"]).to_numpy()
        sen.salidas_ind[s] = (c >= ah, c <= al)
        ventana = (hh >= 7) & (hh < 12)
        for i in np.where(ventana & (l < al) & (c > al))[0]:
            if ok(i, atr):
                sen.add(df, s, i, 1, c[i], max(c[i] - l[i], STOP_MIN_ATR * atr[i]))
        for i in np.where(ventana & (h > ah) & (c < ah))[0]:
            if ok(i, atr):
                sen.add(df, s, i, -1, c[i], max(h[i] - c[i], STOP_MIN_ATR * atr[i]))
    return sen, Salida(velas=24)


def _poc_dia_anterior(h, l, c, v, dt, nb=40):
    dd = I.dias(dt)
    out = np.full(len(c), np.nan)
    dias_u, idx = np.unique(dd, return_index=True)
    cortes = list(idx) + [len(c)]
    poc_por_dia = {}
    for k in range(len(dias_u)):
        a, b = cortes[k], cortes[k + 1]
        lo, hi = l[a:b].min(), h[a:b].max()
        if not (hi > lo) or np.isnan(v[a:b]).all():
            continue
        hist, bordes = np.histogram(c[a:b], bins=nb, range=(lo, hi), weights=np.nan_to_num(v[a:b]))
        j = int(np.argmax(hist))
        poc_por_dia[dias_u[k]] = (bordes[j] + bordes[j + 1]) / 2
    for k in range(1, len(dias_u)):
        a, b = cortes[k], cortes[k + 1]
        out[a:b] = poc_por_dia.get(dias_u[k - 1], np.nan)
    return out


def f_poc(df, o, h, l, c, atr, v, dt, p):
    poc = _poc_dia_anterior(h, l, c, v, dt)
    return (c < poc - p["k"] * atr), (c > poc + p["k"] * atr), (c >= poc), (c <= poc)


def f_vwap(df, o, h, l, c, atr, v, dt, p):
    dd = I.dias(dt)
    tp = (h + l + c) / 3
    vv = np.nan_to_num(v)
    g = pd.DataFrame({"d": dd, "pv": tp * vv, "v": vv, "p2v": tp * tp * vv})
    cs = g.groupby("d")[["pv", "v", "p2v"]].cumsum()
    vw = (cs["pv"] / cs["v"].replace(0, np.nan)).to_numpy()
    var = (cs["p2v"] / cs["v"].replace(0, np.nan)).to_numpy() - vw ** 2
    sd = np.sqrt(np.maximum(var, 0))
    z = (c - vw) / np.where(sd > 0, sd, np.nan)
    hh = I.horas(dt)
    return (z < -p["z"]) & (hh >= 4), (z > p["z"]) & (hh >= 4), c >= vw, c <= vw


# ═══════════════════════ 21-27: reversion y osciladores ═══════════════════════

def f_bollinger(df, o, h, l, c, atr, v, dt, p):
    m, sd = I.sma(c, 20), I.std(c, 20)
    r = I.rsi(c)
    return (c < m - 2 * sd) & (r < 30), (c > m + 2 * sd) & (r > 70), c > m, c < m


def f_zscore(df, o, h, l, c, atr, v, dt, p):
    z = (c - I.sma(c, 50)) / I.std(c, 50)
    return z < -p["z0"], z > p["z0"], z > 0, z < 0


def f_stochrsi(df, o, h, l, c, atr, v, dt, p):
    k = I.stoch_rsi(c)
    e200 = I.ema(c, 200)
    return I.cruce_arriba(k, 20.0) & (c > e200), I.cruce_abajo(k, 80.0) & (c < e200)


def f_div_rsi(df, o, h, l, c, atr, v, dt, p):
    r = I.rsi(c)
    ph, pl = I.pivotes(h, l, 3)
    n = len(c)
    largo, corto = np.zeros(n, bool), np.zeros(n, bool)
    for lst, precio, out, cond in ((pl, l, largo, lambda a, b, ra, rb: precio[a] < precio[b] and ra > rb and ra < p["u"]),
                                   (ph, h, corto, lambda a, b, ra, rb: precio[a] > precio[b] and ra < rb and ra > 100 - p["u"])):
        for k in range(1, len(lst)):
            a, b = lst[k], lst[k - 1]
            if 5 <= a - b <= 40 and a + 3 < n and cond(a, b, r[a], r[b]):
                out[a + 3] = True                       # se conoce 3 velas despues del pivote
    return largo, corto


def f_kdj(df, o, h, l, c, atr, v, dt, p):
    j = I.kdj(h, l, c)
    r = I.rsi(c)
    return I.primera((j < 0) & (r < 30)), I.primera((j > 100) & (r > 70))


def f_linreg(df, o, h, l, c, atr, v, dt, p):
    lin, sd = I.regresion(c, 100)
    return c < lin - 2 * sd, c > lin + 2 * sd, c > lin, c < lin


def f_velas(df, o, h, l, c, atr, v, dt, p):
    o1, c1 = I.previo(o), I.previo(c)
    cuerpo, rng = np.abs(c - o), h - l
    env_al = (c > o) & (c1 < o1) & (c >= o1) & (o <= c1)
    env_ba = (c < o) & (c1 > o1) & (c <= o1) & (o >= c1)
    pin_al = ((np.minimum(o, c) - l) >= 2 * cuerpo) & ((np.minimum(o, c) - l) >= 0.6 * rng)
    pin_ba = ((h - np.maximum(o, c)) >= 2 * cuerpo) & ((h - np.maximum(o, c)) >= 0.6 * rng)
    e200 = I.ema(c, 200)
    en_min, en_max = l <= I.rmin(l, 20), h >= I.rmax(h, 20)
    return (env_al | pin_al) & en_min & (c > e200), (env_ba | pin_ba) & en_max & (c < e200)


# ═══════════════════════ 28-37: estructura (pivotes, SMC, patrones) ═══════════════════════

def g_123(datos, p, k=3):
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v, dt = arr(datos, s)
        zz = I.zigzag(h, l, k)
        for t in range(2, len(zz)):
            (i1, p1, t1), (i2, p2, t2), (i3, p3, t3) = zz[t - 2], zz[t - 1], zz[t]
            conf = i3 + k
            if conf >= len(c) - 1:
                continue
            fin = zz[t + 1][0] + k if t + 1 < len(zz) else len(c) - 1
            if t1 == -1 and t3 == -1 and p3 > p1:          # 1 minimo, 2 maximo, 3 minimo mas alto -> rompe 2
                for j in range(conf, min(fin, conf + 48)):
                    if h[j] > p2 and ok(j - 1, atr):
                        e = max(o[j], p2); sen.add(df, s, j - 1, 1, e, max(e - p3, STOP_MIN_ATR * atr[j - 1])); break
            if t1 == 1 and t3 == 1 and p3 < p1:
                for j in range(conf, min(fin, conf + 48)):
                    if l[j] < p2 and ok(j - 1, atr):
                        e = min(o[j], p2); sen.add(df, s, j - 1, -1, e, max(p3 - e, STOP_MIN_ATR * atr[j - 1])); break
    return sen, Salida(objetivo_r=p["r"], velas=TOPE)


def g_bos_fib(datos, p, k=3):
    z1, z2 = p["zona"]
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v, dt = arr(datos, s)
        zz = I.zigzag(h, l, k)
        for t in range(1, len(zz)):
            (ia, pa, ta), (ib, pb, tb) = zz[t - 1], zz[t]
            conf = ib + k
            if conf >= len(c) - 1:
                continue
            if ta == -1 and tb == 1:                       # impulso alcista de A (minimo) a B (maximo)
                arriba, abajo = pb - z1 * (pb - pa), pb - z2 * (pb - pa)
                for j in range(conf, min(len(c), conf + 48)):
                    if l[j] < pa:
                        break
                    if l[j] <= arriba and ok(j - 1, atr):
                        e = min(o[j], arriba)
                        if e >= abajo:
                            sen.add(df, s, j - 1, 1, e, max(e - pa, STOP_MIN_ATR * atr[j - 1]), limite=True)
                        break
            if ta == 1 and tb == -1:
                abajo_, arriba_ = pb + z1 * (pa - pb), pb + z2 * (pa - pb)
                for j in range(conf, min(len(c), conf + 48)):
                    if h[j] > pa:
                        break
                    if h[j] >= abajo_ and ok(j - 1, atr):
                        e = max(o[j], abajo_)
                        if e <= arriba_:
                            sen.add(df, s, j - 1, -1, e, max(pa - e, STOP_MIN_ATR * atr[j - 1]), limite=True)
                        break
    return sen, Salida(objetivo_r=2.0, velas=TOPE)


def g_elliott(datos, p, k=3):
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v, dt = arr(datos, s)
        zz = I.zigzag(h, l, k)
        for t in range(2, len(zz)):
            (i0, p0, t0), (i1, p1, t1), (i2, p2, t2) = zz[t - 2], zz[t - 1], zz[t]
            conf = i2 + k
            if conf >= len(c) - 1:
                continue
            if t0 == -1 and t1 == 1 and 0.5 <= (p1 - p2) / (p1 - p0) <= 0.78:
                for j in range(conf, min(len(c), conf + 48)):
                    if l[j] < p2:
                        break
                    if h[j] > p1 and ok(j - 1, atr):
                        e = max(o[j], p1); sen.add(df, s, j - 1, 1, e, max(e - p2, STOP_MIN_ATR * atr[j - 1])); break
            if t0 == 1 and t1 == -1 and 0.5 <= (p2 - p1) / (p0 - p1) <= 0.78:
                for j in range(conf, min(len(c), conf + 48)):
                    if h[j] > p2:
                        break
                    if l[j] < p1 and ok(j - 1, atr):
                        e = min(o[j], p1); sen.add(df, s, j - 1, -1, e, max(p2 - e, STOP_MIN_ATR * atr[j - 1])); break
    return sen, Salida(objetivo_r=p["r"], velas=TOPE)


def _bos(h, l, c, k=3):
    """bool por vela: el cierre rompe el ultimo maximo (minimo) de giro confirmado."""
    ph, pl = I.pivotes(h, l, k)
    n = len(c)
    ult_h, ult_l = np.full(n, np.nan), np.full(n, np.nan)
    for lst, out, precio in ((ph, ult_h, h), (pl, ult_l, l)):
        for i in lst:
            if i + k < n:
                out[i + k] = precio[i]
    ult_h, ult_l = pd.Series(ult_h).ffill().to_numpy(), pd.Series(ult_l).ffill().to_numpy()
    return I.cruce_arriba(c, ult_h), I.cruce_abajo(c, ult_l)


def g_fvg(datos, p):
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v, dt = arr(datos, s)
        bos_al, bos_ba = _bos(h, l, c) if p["bos"] else (np.ones(len(c), bool), np.ones(len(c), bool))
        n = len(c)
        for i in range(2, n - 1):
            if l[i] > h[i - 2] and (bos_al[i] or bos_al[i - 1]):          # hueco alcista
                arriba, abajo = l[i], h[i - 2]
                for j in range(i + 1, min(n, i + 25)):
                    if l[j] <= arriba and ok(j - 1, atr):
                        e = min(o[j], arriba)
                        sen.add(df, s, j - 1, 1, e, max(e - abajo, STOP_MIN_ATR * atr[j - 1]), limite=True); break
            if h[i] < l[i - 2] and (bos_ba[i] or bos_ba[i - 1]):
                abajo, arriba = h[i], l[i - 2]
                for j in range(i + 1, min(n, i + 25)):
                    if h[j] >= abajo and ok(j - 1, atr):
                        e = max(o[j], abajo)
                        sen.add(df, s, j - 1, -1, e, max(arriba - e, STOP_MIN_ATR * atr[j - 1]), limite=True); break
    return sen, Salida(objetivo_r=2.0, velas=TOPE)


def _ema_diaria(c, dt, n=200):
    dd = pd.Series(I.dias(dt))
    cier = pd.Series(c).groupby(dd).last()
    e = cier.ewm(span=n, adjust=False).mean().shift(1)            # la de AYER
    return dd.map(e).to_numpy()


def g_ob(datos, p):
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v, dt = arr(datos, s)
        bos_al, bos_ba = _bos(h, l, c)
        filtro = p.get("filtro")
        ed = _ema_diaria(c, dt) if filtro == "ema_diaria" else None
        osc = I.cci(h, l, c, 125) if filtro == "cci" else (I.macd(c)[0] if filtro == "macd" else None)
        n = len(c)
        for b in np.where(bos_al | bos_ba)[0]:
            alc = bool(bos_al[b])
            rango = range(b - 1, max(b - 11, 0), -1)
            ob = next((i for i in rango if (c[i] < o[i] if alc else c[i] > o[i])), None)
            if ob is None:
                continue
            for j in range(b + 1, min(n, b + 49)):
                if alc and l[j] <= h[ob]:
                    if ok(j - 1, atr) and (ed is None or c[j - 1] > ed[j - 1]) and (osc is None or osc[j - 1] > 0):
                        e = min(o[j], h[ob]); sen.add(df, s, j - 1, 1, e, max(e - l[ob], STOP_MIN_ATR * atr[j - 1]), limite=True)
                    break
                if not alc and h[j] >= l[ob]:
                    if ok(j - 1, atr) and (ed is None or c[j - 1] < ed[j - 1]) and (osc is None or osc[j - 1] < 0):
                        e = max(o[j], l[ob]); sen.add(df, s, j - 1, -1, e, max(h[ob] - e, STOP_MIN_ATR * atr[j - 1]), limite=True)
                    break
    return sen, Salida(objetivo_r=2.0, velas=TOPE)


def f_cci125_vol(df, o, h, l, c, atr, v, dt, p):
    x = I.cci(h, l, c, 125)
    surge = v > 2 * I.sma(v, 20)
    return I.cruce_arriba(x, 0.0) & surge, I.cruce_abajo(x, 0.0) & surge


def g_oferta_demanda(datos, p):
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v, dt = arr(datos, s)
        rng = h - l
        n = len(c)
        for i in range(300, n - 1):
            if rng[i] <= 2 * atr[i - 1]:
                continue
            base = []
            for k in range(1, 4):
                if rng[i - k] < 0.5 * atr[i - k]:
                    base.append(i - k)
                else:
                    break
            if not base:
                continue
            bh_, bl_ = max(h[b] for b in base), min(l[b] for b in base)
            alc = c[i] > o[i]
            for j in range(i + 1, min(n, i + 49)):
                if alc and l[j] <= bh_:
                    if ok(j - 1, atr):
                        e = min(o[j], bh_); sen.add(df, s, j - 1, 1, e, max(e - bl_, STOP_MIN_ATR * atr[j - 1]), limite=True)
                    break
                if not alc and h[j] >= bl_:
                    if ok(j - 1, atr):
                        e = max(o[j], bl_); sen.add(df, s, j - 1, -1, e, max(bh_ - e, STOP_MIN_ATR * atr[j - 1]), limite=True)
                    break
    return sen, Salida(objetivo_r=2.0, velas=TOPE)


def g_wyckoff(datos, p):
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v, dt = arr(datos, s)
        lo100, hi100 = I.previo(I.rmin(l, 100)), I.previo(I.rmax(h, 100))
        vol_ok = v > 1.5 * I.sma(v, 20)
        for i in np.where((l < lo100) & (c > lo100) & vol_ok)[0]:
            if ok(i, atr):
                sen.add(df, s, i, 1, c[i], max(c[i] - l[i], STOP_MIN_ATR * atr[i]))
        for i in np.where((h > hi100) & (c < hi100) & vol_ok)[0]:
            if ok(i, atr):
                sen.add(df, s, i, -1, c[i], max(h[i] - c[i], STOP_MIN_ATR * atr[i]))
    return sen, Salida(objetivo_r=p["r"], velas=TOPE)


def g_abcd(datos, p, k=5):
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v, dt = arr(datos, s)
        zz = I.zigzag(h, l, k)
        n = len(c)
        for t in range(2, len(zz)):
            (ia, pa, ta), (ib, pb, tb), (ic, pc, tc) = zz[t - 2], zz[t - 1], zz[t]
            conf = ic + k
            if conf >= n - 1 or pa == pb:
                continue
            ret = abs(pc - pb) / abs(pa - pb)
            if not (0.618 <= ret <= 0.786):
                continue
            ab = abs(pa - pb)
            dur = max(ib - ia, 1)
            if ta == 1:                                    # A max, B min, C max -> D = C - AB (compra)
                d = pc - ab
                for j in range(conf, min(n, ic + 2 * dur + k)):
                    if h[j] > pa:
                        break
                    if l[j] <= d and ok(j - 1, atr):
                        e = min(o[j], d); sen.add(df, s, j - 1, 1, e, p["sl"] * atr[j - 1], limite=True); break
            else:                                          # A min, B max, C min -> D = C + AB (venta)
                d = pc + ab
                for j in range(conf, min(n, ic + 2 * dur + k)):
                    if l[j] < pa:
                        break
                    if h[j] >= d and ok(j - 1, atr):
                        e = max(o[j], d); sen.add(df, s, j - 1, -1, e, p["sl"] * atr[j - 1], limite=True); break
    return sen, Salida(objetivo_r=p["tp"] / p["sl"], velas=TOPE)


# ═══════════════════════ 38-39: regimen (dos ramas con cupo 2 cada una) ═══════════════════════

def ramas_regimen(medida):
    """medida(h, l, c) -> (tendencia_bool, reversion_bool). Rama tendencia: ruptura de 20 velas.
    Rama reversion: Bollinger(20,2), sale en la media."""
    def gen_tend(datos, p):
        sen = Senales()
        for s in datos.df:
            df, o, h, l, c, atr, v, dt = arr(datos, s)
            tend, _ = medida(h, l, c)
            hi20, lo20 = I.previo(I.rmax(h, 20)), I.previo(I.rmin(l, 20))
            for i in np.where(tend & (c > hi20))[0]:
                if ok(i, atr):
                    sen.add(df, s, i, 1, c[i], p["sl"] * atr[i])
            for i in np.where(tend & (c < lo20))[0]:
                if ok(i, atr):
                    sen.add(df, s, i, -1, c[i], p["sl"] * atr[i])
        return sen, Salida(objetivo_r=p["tp"] / p["sl"], velas=TOPE)

    def gen_rev(datos, p):
        sen = Senales()
        for s in datos.df:
            df, o, h, l, c, atr, v, dt = arr(datos, s)
            _, rev = medida(h, l, c)
            m, sd = I.sma(c, 20), I.std(c, 20)
            sen.salidas_ind[s] = (c > m, c < m)
            for i in np.where(rev & (c < m - 2 * sd))[0]:
                if ok(i, atr):
                    sen.add(df, s, i, 1, c[i], p["sl"] * atr[i])
            for i in np.where(rev & (c > m + 2 * sd))[0]:
                if ok(i, atr):
                    sen.add(df, s, i, -1, c[i], p["sl"] * atr[i])
        return sen, Salida(velas=TOPE)
    return gen_tend, gen_rev


def m_hurst(h, l, c):
    x = I.hurst_rs(c, 100)
    return x > 0.55, x < 0.45


def m_chop(h, l, c):
    x = I.choppiness(h, l, c, 14)
    return x < 38, x > 61


# ═══════════════════════ Registro ═══════════════════════

def d(titulo, origen, reglas, gen, rejilla, notas=()):
    return dict(titulo=titulo, origen=origen, reglas=reglas, gen=gen, rejilla=rejilla, notas=list(notas))


FAMILIAS = {
    "adx_di": d("ADX + DI (1H)", "adx_di_trend_filter_h1", ["DI+ cruza por encima de DI− con ADX(14) > a (corto simétrico)."], simple(f_adx), rej([{"a": 20}, {"a": 25}])),
    "ema_cruce": d("Cruce de EMAs 20/50 con filtro 200 (1H)", "ema_crossover_clasico_h4", ["EMA20 cruza EMA50 a favor de la EMA200."], simple(f_ema_cross), rej()),
    "ema_stack": d("EMA stack 8/21/55/200 (1H)", "ema_stack_trend_h4", ["Primera vela con las 4 EMAs alineadas."], simple(f_ema_stack), rej()),
    "hma": d("Cruce de HMA 16/48 (1H)", "hma_crossover_h4", ["HMA(16) cruza HMA(48)."], simple(f_hma), rej()),
    "supertrend": d("Supertrend (1H)", "supertrend_adaptativo_h4", ["Supertrend(10, m) cambia de dirección."], simple(f_supertrend), rej([{"m": 2}, {"m": 3}])),
    "ichimoku": d("Ichimoku (1H)", "ichimoku_trend_h4", ["Tenkan cruza Kijun con el cierre fuera de la nube a favor."], simple(f_ichimoku), rej()),
    "kalman": d("Filtro de Kalman (1H)", "kalman_filter_trend_h1", ["La pendiente del filtro de Kalman (nivel + tendencia sobre log precio) cambia de signo."], simple(f_kalman), rej()),
    "macd_hist": d("MACD histograma (1H)", "macd_histograma_h1", ["Histograma MACD(12,26,9) cruza 0 a favor de la EMA200."], simple(f_macd), rej()),
    "roc_multi": d("ROC multiperiodo 3/8/24 (1H)", "roc_multi_periodo_h1", ["Primera vela con ROC de 3, 8 y 24 velas del mismo signo."], simple(f_roc), rej()),
    "chandelier": d("Chandelier exit (1H)", "chandelier_exit_h4", ["Ruptura del máximo (mínimo) de 22 velas.", "Salida al cerrar más allá del máximo de 22 − 3 ATR (stop que sigue al precio); stop inicial SL × ATR."],
                    simple(f_chandelier), rej_sin_tp(velas=200)),
    "squeeze": d("Squeeze Momentum (1H)", "squeeze_momentum_h4", ["Las Bollinger(20,2) salen del Keltner(20, 1,5 ATR) con momentum de 12 velas a favor."], simple(f_squeeze), rej()),
    "atr_breakout": d("Ruptura de volatilidad ATR (1H)", "atr_volatility_breakout_h1", ["Cierre > cierre anterior + k × ATR (corto simétrico)."], simple(f_atr_break), rej([{"k": 1.5}, {"k": 2.0}])),
    "renko": d("Renko (1H)", "renko_breakout_h1", ["Ladrillos de ~1 ATR diario; 2 ladrillos a favor tras uno en contra."], simple(f_renko), rej()),
    "confluencia": d("Sistema de confluencia EMA200 + ADX + MACD (1H)", "confluence_trend_system_h4", ["Cierre a favor de la EMA200, ADX > 20 y cruce del MACD con su señal."], simple(f_confluencia), rej()),
    "elder": d("Triple pantalla de Elder (1H)", "elder_triple_screen_h4", ["EMA65 a favor (marco mayor) y estocástico(14) saliendo de sobreventa / sobrecompra."], simple(f_elder), rej()),
    "sesion": d("Ruptura de sesión (1H)", "asian_range_breakout_1h, london_orb_h1, london_session_breakout_h1, orb_intraday_h1",
                ["Rango de la sesión de referencia; primera ruptura en las 8 h siguientes (orden stop); stop en el otro extremo; objetivo 2 R; cierre a las 23 UTC."],
                g_sesion, {f"1H sesion={x}": (MARCO, {"sesion": x}) for x in SESIONES}),
    "camarilla": d("Camarilla H4/L4 (1H)", "cpr_camarilla_h1", ["Cierre que rompe el nivel H4 (L4) de Camarilla del día anterior."], simple(f_camarilla), rej()),
    "amd": d("ICT Power of 3 — AMD (1H)", "ict_power_of_3_amd_h1", ["Entre 07 y 12 UTC barre el mínimo (máximo) del rango asiático y cierra dentro.", "Objetivo el otro extremo asiático; stop tras el barrido (mín. 0,5 ATR); tope 24 velas."],
                g_amd, {"1H": (MARCO, {})}),
    "poc": d("Reversión al POC del día anterior (1H)", "volume_profile_poc_h1", ["Cierre a más de k ATR del POC del día anterior → hacia el POC; sale al tocarlo."], simple(f_poc), rej_sin_tp([{"k": 2}, {"k": 3}])),
    "vwap": d("Reversión al VWAP diario (1H)", "vwap_reversion_h1, vwap_stdev_h1", ["Cierre a más de z desviaciones del VWAP diario (desde 04 UTC) → hacia el VWAP; sale al tocarlo."], simple(f_vwap), rej_sin_tp([{"z": 2.0}, {"z": 2.5}])),
    "bollinger": d("Bollinger reversión + RSI (1H)", "bollinger_mean_reversion_h1", ["Cierre fuera de la Bollinger(20,2) con RSI extremo; sale en la media."], simple(f_bollinger), rej_sin_tp()),
    "zscore": d("Z-score (1H)", "zscore_mean_reversion_h1", ["z (50 velas) más allá de ±z0; sale al volver a 0."], simple(f_zscore), rej_sin_tp([{"z0": 2.0}, {"z0": 2.5}])),
    "stochrsi": d("Stoch RSI (1H)", "stoch_rsi_ob_os_h1", ["%K de Stoch RSI sale de < 20 (> 80) a favor de la EMA200."], simple(f_stochrsi), rej()),
    "div_rsi": d("Divergencia RSI (1H)", "rsi_divergence_h4, rsi_extremos_divergencia_h4", ["Mínimo de giro más bajo con RSI más alto (5-40 velas) y RSI < u (corto simétrico)."], simple(f_div_rsi), rej([{"u": 40}, {"u": 30}])),
    "kdj": d("KDJ + RSI (1H)", "kdj_rsi_combo_h4", ["J < 0 y RSI < 30 (corto: J > 100 y RSI > 70)."], simple(f_kdj), rej()),
    "linreg": d("Canal de regresión (1H)", "linreg_channel_reversion_h4", ["Cierre fuera de la regresión de 100 velas ± 2σ; sale en la línea."], simple(f_linreg), rej_sin_tp()),
    "velas": d("Patrones de velas en extremos (1H)", "price_action_patterns_h4", ["Envolvente o pin bar en el mínimo (máximo) de 20 velas a favor de la EMA200."], simple(f_velas), rej()),
    "p123": d("Patrón 1-2-3 / Ross Hook (1H)", "123_pattern_ross_hook_h1", ["Mínimo (1), máximo (2), mínimo más alto (3); orden stop en (2); stop bajo (3)."], g_123, {f"1H R={r}": (MARCO, {"r": r}) for r in (1.5, 2.0, 3.0)}),
    "bos_fib": d("BOS + Fibonacci / OTE (1H)", "bos_fibonacci_h4, ict_ote_fib_h4", ["Impulso confirmado; orden límite en la zona de retroceso; stop en el origen del impulso; objetivo 2 R."], g_bos_fib, {f"1H zona={z}": (MARCO, {"zona": z}) for z in ((0.5, 0.618), (0.62, 0.79))}),
    "elliott": d("Onda 3 de Elliott (1H)", "elliott_wave_3_h4", ["Onda 1, retroceso del 50-78 % (onda 2) y orden stop sobre el techo de la onda 1; stop bajo la onda 2."], g_elliott, {f"1H R={r}": (MARCO, {"r": r}) for r in (1.5, 2.0, 3.0)}),
    "fvg": d("Fair Value Gap (1H)", "smc_fvg_h1, smc_fvg_bos_h1", ["Hueco de 3 velas; orden límite al volver al hueco (24 velas); stop tras el hueco; objetivo 2 R."], g_fvg, {f"1H bos={b}": (MARCO, {"bos": b}) for b in (False, True)}),
    "order_blocks": d("Order Blocks tras BOS (1H)", "smc_order_blocks_bos_h1, smc_order_blocks_liquidez_h1, multitf_bias_smc_h4", ["Última vela contraria antes del BOS; orden límite al volver a ella (48 velas); stop tras ella; objetivo 2 R."],
                      g_ob, {f"1H filtro={f}": (MARCO, {"filtro": f}) for f in (None, "ema_diaria")}),
    "order_blocks_osc": d("Order Blocks + CCI(125) / MACD (1H)", "cci125_smc_order_blocks_h1, macd_smc_order_blocks_h1", ["Como Order Blocks, solo con CCI(125) o MACD a favor."], g_ob, {f"1H filtro={f}": (MARCO, {"filtro": f}) for f in ("cci", "macd")}),
    "cci125_vol": d("CCI(125) + volumen (1H)", "cci125_volume_surge_h1", ["CCI(125) cruza 0 con volumen > 2 × media de 20."], simple(f_cci125_vol), rej()),
    "oferta_demanda": d("Zonas de oferta y demanda (1H)", "supply_demand_zones_h4", ["Base de 1-3 velas pequeñas y vela de > 2 ATR; orden límite al volver a la base; stop tras la base; objetivo 2 R."], g_oferta_demanda, {"1H": (MARCO, {})}),
    "wyckoff": d("Wyckoff spring / UTAD (1H)", "wyckoff_spring_utad_h4, wyckoff_accum_dist_h4", ["Barre el mínimo (máximo) de 100 velas y cierra dentro con volumen > 1,5 × media; stop tras el barrido."], g_wyckoff, {f"1H R={r}": (MARCO, {"r": r}) for r in (1.5, 2.0, 3.0)}),
    "abcd": d("Patrón AB=CD (1H)", "harmonic_patterns_h4", ["Zigzag A-B-C con C en el 0,618-0,786 de AB; orden límite en D = C ∓ AB."], g_abcd, rej()),
}

REGIMEN = {
    "hurst": ("Régimen de Hurst (1H)", "hurst_exponent_regime_h4", m_hurst, ["Hurst R/S (100 velas) > 0,55: ruptura de 20 velas; < 0,45: reversión con Bollinger.", "Cada rama con 2 posiciones como máximo."]),
    "chop": ("Régimen Choppiness (1H)", "choppiness_index_regime_h1", m_chop, ["CHOP(14) < 38: ruptura de 20 velas; > 61: reversión con Bollinger.", "Cada rama con 2 posiciones como máximo."]),
}

# 40: la bateria del 5-oct en 1 h (mismos generadores, rejillas en 1H)
BATERIA_1H = {
    "rsi2": E.rej(["1H"], u=[5, 10], ambos=[False, True]), "turtle_soup": E.rej(["1H"], L=[20, 55], K=[5, 10]),
    "nr7": E.rej(["1H"], K=[3, 5, 10], filtro=[False, True]), "avwap": E.rej(["1H"], K=[10, 20], ambos=[False, True]),
    "fisher": E.rej(["1H"], z=[1.5, 2.0], n=[10, 20]), "sinewave": E.rej(["1H"], duracion=[20, 40]),
    "mama": E.rej(["1H"], rapido=[0.5, 0.3]), "donchian_adx": E.rej(["1H"], a=[20, 25, 30]),
}


def estudiar_regimen(clave):
    import random
    titulo, origen, medida, reglas = REGIMEN[clave]
    gt, gr = ramas_regimen(medida)
    datos = M.Datos.de(MARCO)
    res = {}
    for sl, tp in SLTP:
        p = {"sl": sl, "tp": tp}
        (st, at), (sr, ar) = gt(datos, p), gr(datos, p)
        total = sorted(M.cartera(datos, st, at, cupo=2) + M.cartera(datos, sr, ar, cupo=2), key=lambda x: x[0])
        res[f"1H SL{sl}/TP{tp}"] = (total, [(st, at), (sr, ar)], p)
    orden = sorted(res, key=lambda k: M.resumen(res[k][0], "train")["r"], reverse=True)
    eleg = orden[0]
    total, ramas, p = res[eleg]
    azar = []
    for s in range(M.SEMILLAS):
        tot = []
        for sen, sal in ramas:
            tot += M.cartera(datos, sen, sal, eventos=M.rm.eventos_momento_azar(sen.eventos, datos, random.Random(100 + s)), cupo=2)
        azar.append(tot)
    out = {"estrategia": titulo, "elegido": eleg, "marco": MARCO, "params": p, "tramos": {}}
    for tr in ("train", "val", "test"):
        x = M.resumen(total, tr)
        zs = [M.resumen(z, tr)["r_op"] for z in azar]
        x["azar_r_op"], x["gana_al_azar"] = round(float(np.mean(zs)), 4), int(sum(x["r_op"] > z for z in zs))
        out["tramos"][tr] = x
    otros = [k for k in res if k != eleg]
    pos = float(np.mean([M.resumen(res[k][0], "test")["r"] > 0 for k in otros])) * 100
    v, t = out["tramos"]["val"], out["tramos"]["test"]
    out["vecinos_test_positivos_pct"] = round(pos)
    out["aprobada"] = bool(v["r"] > 0 and t["r"] > 0 and v["gana_al_azar"] >= 16 and t["gana_al_azar"] >= 16 and pos >= 70)
    out["rejilla"] = {k: {tr: M.resumen(res[k][0], tr) for tr in ("train", "val", "test")} for k in res}
    out["por_moneda"] = M.por_moneda(total)
    return out, titulo, origen, reglas


def main(claves):
    resumen = {}
    for k in claves:
        if k in REGIMEN:
            out, titulo, origen, reglas = estudiar_regimen(k)
            notas = [f"Origen: `estrategias/metodo_antiguo/{origen}/` (agosto, método antiguo)."]
        elif k in BATERIA_1H:
            e = E.ESTRATEGIAS[k]
            titulo, reglas, origen = e["titulo"].split(" (")[0] + " (1H)", e["reglas"], e["carpeta"]
            out = M.estudiar(titulo, BATERIA_1H[k], e["gen"])
            notas = [f"Misma regla que `estrategias/{origen}/` (batería del 5-oct), en velas de 1 h."]
        else:
            f = FAMILIAS[k]
            titulo, reglas, origen = f["titulo"], f["reglas"], f["origen"]
            out = M.estudiar(titulo, f["rejilla"], f["gen"])
            notas = [f"Origen: `estrategias/metodo_antiguo/{origen.split(',')[0].strip()}/` (agosto, método antiguo)."] + f["notas"]
        if k in REGIMEN:
            t = out["tramos"]
            print(f"\n{'=' * 96}\n{titulo}: elegido {out['elegido']}")
            for tr in ("train", "val", "test"):
                x = t[tr]
                print(f"   {tr:<5} n={x['n']:>5} R={x['r']:+8.1f} R/op={x['r_op']:+.3f} | azar {x['azar_r_op']:+.3f} (gana {x['gana_al_azar']}/20)")
            print(f"   rejilla positiva en test: {out['vecinos_test_positivos_pct']} %  =>  {'APROBADA' if out['aprobada'] else 'NO APROBADA'}")
        M.escribir_carpeta(f"bateria_{MARCO.lower()}/{k}", titulo, f"Versión canónica en velas de {MARCO} (batería {MARCO}, {pd.Timestamp.now():%d-%m-%Y}).", reglas, out, notas)
        M.guardar_resultado(f"{MARCO.lower()}_{k}", out)
        resumen[k] = out
        t = out["tramos"]
        print(f"  >> {k:<16} val {t['val']['r']:+8.1f} R ({t['val']['gana_al_azar']}/20) | test {t['test']['r']:+8.1f} R ({t['test']['gana_al_azar']}/20) | "
              f"rejilla+ {out['vecinos_test_positivos_pct']}% => {'APROBADA' if out['aprobada'] else 'no'}", flush=True)
    print("\nRESUMEN")
    for k, o in resumen.items():
        t = o["tramos"]
        print(f"  {k:<16} {o['elegido']:<38} val {t['val']['r']:+8.1f} R ({t['val']['gana_al_azar']}/20) | test {t['test']['r']:+8.1f} R "
              f"({t['test']['gana_al_azar']}/20) | rejilla+ {o['vecinos_test_positivos_pct']}% => {'APROBADA' if o['aprobada'] else 'no'}")


if __name__ == "__main__":
    todas = list(FAMILIAS) + list(REGIMEN) + list(BATERIA_1H)
    main(sys.argv[1:] or todas)
