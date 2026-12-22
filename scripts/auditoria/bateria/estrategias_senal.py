#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Las estrategias de señal de la bateria (1-4 y 6-13 de estrategias/BATERIA_PENDIENTES_2026_10.md).
Cada una: generador de señales + rejilla + textos para su carpeta. Todo pasa por motor.py.

Uso: python scripts/auditoria/bateria/estrategias_senal.py [clave1 clave2 ...]   (sin claves: todas)
"""
from __future__ import annotations

import itertools
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor as M  # noqa: E402
from motor import Salida, Senales, ema, sma, rsi, adx  # noqa: E402

STOP_MIN_ATR = 0.5   # stop minimo en las de stop en el extremo de una vela (si no, la comision en R se dispara)


def _base(datos, s):
    h, l, c, atr = datos.arr[s]
    df = datos.df[s]
    return df, df["open"].to_numpy(float), h, l, c, atr, df["volume"].to_numpy(float)


def _cruce_arriba(x, nivel):
    return np.r_[False, (x[:-1] <= nivel) & (x[1:] > nivel)]


def _cruce_abajo(x, nivel):
    return np.r_[False, (x[:-1] >= nivel) & (x[1:] < nivel)]


# ═══════════════════════ 1. IBS ═══════════════════════

def g_ibs(datos, p):
    u, N, ambos = p["u"], p["N"], p["ambos"]
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v = _base(datos, s)
        rng = h - l
        ibs = np.where(rng > 0, (c - l) / np.where(rng > 0, rng, 1), np.nan)
        sen.salidas_ind[s] = (ibs > 0.7, ibs < 0.3)
        for i in np.where(ibs < u)[0]:
            if i > 250:
                sen.add(df, s, i, 1, c[i], 2 * atr[i])
        if ambos:
            for i in np.where(ibs > 1 - u)[0]:
                if i > 250:
                    sen.add(df, s, i, -1, c[i], 2 * atr[i])
    return sen, Salida(velas=N)


# ═══════════════════════ 2. RSI(2) de Connors ═══════════════════════

def g_rsi2(datos, p):
    u, ambos = p["u"], p["ambos"]
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v = _base(datos, s)
        r2, s200, s5 = rsi(c, 2), sma(c, 200), sma(c, 5)
        sen.salidas_ind[s] = (c > s5, c < s5)
        for i in np.where((r2 < u) & (c > s200))[0]:
            sen.add(df, s, i, 1, c[i], 3 * atr[i], prio=-r2[i])
        if ambos:
            for i in np.where((r2 > 100 - u) & (c < s200))[0]:
                sen.add(df, s, i, -1, c[i], 3 * atr[i], prio=r2[i] - 100)
    return sen, Salida(velas=20)


# ═══════════════════════ 3. Turtle Soup ═══════════════════════

def g_turtle_soup(datos, p):
    L, K = p["L"], p["K"]
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v = _base(datos, s)
        n = len(c)
        for i in range(L + 5, n):
            win_l, win_h = l[i - L:i], h[i - L:i]
            jl, jh = int(np.argmin(win_l)), int(np.argmax(win_h))
            lo, hi = win_l[jl], win_h[jh]
            if l[i] < lo and c[i] > lo and (L - jl) >= 4:          # el minimo anterior tiene >= 4 velas
                sen.add(df, s, i, 1, c[i], max(c[i] - l[i], STOP_MIN_ATR * atr[i]))
            if h[i] > hi and c[i] < hi and (L - jh) >= 4:
                sen.add(df, s, i, -1, c[i], max(h[i] - c[i], STOP_MIN_ATR * atr[i]))
    return sen, Salida(objetivo_r=2.0, velas=K)


# ═══════════════════════ 4. NR7 ═══════════════════════

def g_nr7(datos, p):
    K, filtro = p["K"], p["filtro"]
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v = _base(datos, s)
        rng = h - l
        e200 = ema(c, 200)
        minimo7 = M.media_movil_min(rng, 7)
        for i in np.where(rng == minimo7)[0]:
            j = i + 1
            if i < 250 or j >= len(c):
                continue
            arriba, abajo = h[j] > h[i], l[j] < l[i]
            # La operacion se registra en la vela NR7 (i) con entrada en el nivel de ruptura: asi el
            # simulador revisa el stop YA en la vela de entrada (j). Si j rompe los dos lados, con ordenes
            # a ambos lados una se ejecuta y la otra rotura salta su stop: se cuenta como la perdida que
            # seria (corregido el 5-oct-2026: antes esos casos se descartaban y el backtest se quitaba
            # justo las perdidas, un sesgo de mirar el futuro).
            if arriba and (not filtro or c[i] > e200[i]):
                e = max(o[j], h[i])
                sen.add(df, s, i, 1, e, e - l[i])
            elif abajo and (not filtro or c[i] < e200[i]):
                e = min(o[j], l[i])
                sen.add(df, s, i, -1, e, h[i] - e)
    return sen, Salida(velas=K)


# ═══════════════════════ 6. Anchored VWAP desde un giro ═══════════════════════

def _avwap(h, l, c, v, piv):
    """AVWAP anclado en el ultimo pivote CONFIRMADO (piv = bool en la vela del pivote, confirmado 10 velas despues)."""
    n = len(c)
    tp = (h + l + c) / 3
    vv = np.nan_to_num(v)
    cpv, cv = np.cumsum(tp * vv), np.cumsum(vv)
    ancla = np.full(n, -1)
    ult = -1
    idx = np.where(piv)[0]
    k = 0
    for i in range(n):
        while k < len(idx) and idx[k] + 10 <= i:
            ult = idx[k]
            k += 1
        ancla[i] = ult
    out = np.full(n, np.nan)
    ok = ancla > 0
    a = ancla[ok]
    den = cv[ok] - cv[a - 1]
    out[ok] = np.where(den > 0, (cpv[ok] - cpv[a - 1]) / np.where(den > 0, den, 1), np.nan)
    return out


def g_avwap(datos, p):
    K, ambos = p["K"], p["ambos"]
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v = _base(datos, s)
        if np.isnan(v).all():
            continue
        e200 = ema(c, 200)
        piv_lo = (pd.Series(l).rolling(21, center=True).min().to_numpy() == l)
        piv_hi = (pd.Series(h).rolling(21, center=True).max().to_numpy() == h)
        av_lo, av_hi = _avwap(h, l, c, v, piv_lo), _avwap(h, l, c, v, piv_hi)
        for i in range(250, len(c)):
            a = av_lo[i]
            if np.isfinite(a) and c[i] > e200[i] and l[i] <= a < c[i] and c[i - 1] > av_lo[i - 1]:
                sen.add(df, s, i, 1, c[i], c[i] - (a - atr[i]))
            if ambos:
                b = av_hi[i]
                if np.isfinite(b) and c[i] < e200[i] and h[i] >= b > c[i] and c[i - 1] < av_hi[i - 1]:
                    sen.add(df, s, i, -1, c[i], (b + atr[i]) - c[i])
    return sen, Salida(objetivo_r=2.0, velas=K)


# ═══════════════════════ 7. Donchian 55 + ADX ═══════════════════════

def g_donchian_adx(datos, p):
    a = p["a"]
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v = _base(datos, s)
        hi55 = np.r_[np.nan, M.media_movil_max(h, 55)[:-1]]
        lo55 = np.r_[np.nan, M.media_movil_min(l, 55)[:-1]]
        hi20 = np.r_[np.nan, M.media_movil_max(h, 20)[:-1]]
        lo20 = np.r_[np.nan, M.media_movil_min(l, 20)[:-1]]
        x = adx(h, l, c, 14)
        sen.salidas_ind[s] = (c < lo20, c > hi20)
        for i in np.where((c > hi55) & (x > a))[0]:
            sen.add(df, s, i, 1, c[i], 2 * atr[i], prio=x[i])
        for i in np.where((c < lo55) & (x > a))[0]:
            sen.add(df, s, i, -1, c[i], 2 * atr[i], prio=x[i])
    return sen, Salida()


# ═══════════════════════ 8. Fisher Transform ═══════════════════════

def fisher(h, l, n):
    p = (h + l) / 2
    hi, lo = M.media_movil_max(p, n), M.media_movil_min(p, n)
    val = np.zeros(len(p)); fish = np.zeros(len(p))
    for i in range(1, len(p)):
        if not np.isfinite(hi[i]) or hi[i] == lo[i]:
            continue
        x = 0.66 * ((p[i] - lo[i]) / (hi[i] - lo[i]) - 0.5) + 0.67 * val[i - 1]
        x = min(max(x, -0.999), 0.999)
        val[i] = x
        fish[i] = 0.5 * math.log((1 + x) / (1 - x)) + 0.5 * fish[i - 1]
    return fish


def g_fisher(datos, p):
    z, n = p["z"], p["n"]
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v = _base(datos, s)
        f = fisher(h, l, n)
        f1 = np.r_[np.nan, f[:-1]]
        gira_arriba = np.r_[False, False, (f[2:] > f[1:-1]) & (f[1:-1] <= f[:-2])]
        gira_abajo = np.r_[False, False, (f[2:] < f[1:-1]) & (f[1:-1] >= f[:-2])]
        largo = gira_arriba & (f1 < -z)
        corto = gira_abajo & (f1 > z)
        sen.salidas_ind[s] = (corto, largo)
        for i in np.where(largo)[0]:
            if i > 250:
                sen.add(df, s, i, 1, c[i], 2 * atr[i], prio=-f1[i])
        for i in np.where(corto)[0]:
            if i > 250:
                sen.add(df, s, i, -1, c[i], 2 * atr[i], prio=f1[i])
    return sen, Salida(velas=20)


# ═══════════════════════ 9. Even Better Sinewave ═══════════════════════

def ebsw(c, duracion=40, suav=10):
    n = len(c)
    ang = 2 * math.pi / duracion
    a1 = (1 - math.sin(ang)) / math.cos(ang)
    hp = np.zeros(n); filt = np.zeros(n); wave = np.full(n, np.nan)
    b = math.exp(-1.414 * math.pi / suav)
    c2, c3 = 2 * b * math.cos(1.414 * math.pi / suav), -b * b
    c1 = 1 - c2 - c3
    for i in range(2, n):
        hp[i] = 0.5 * (1 + a1) * (c[i] - c[i - 1]) + a1 * hp[i - 1]
        filt[i] = c1 * (hp[i] + hp[i - 1]) / 2 + c2 * filt[i - 1] + c3 * filt[i - 2]
        w = (filt[i] + filt[i - 1] + filt[i - 2]) / 3
        pw = (filt[i] ** 2 + filt[i - 1] ** 2 + filt[i - 2] ** 2) / 3
        wave[i] = w / math.sqrt(pw) if pw > 0 else np.nan
    return wave


def g_sinewave(datos, p):
    dur = p["duracion"]
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v = _base(datos, s)
        w = ebsw(c, dur)
        largo, corto = _cruce_arriba(w, -0.9), _cruce_abajo(w, 0.9)
        sen.salidas_ind[s] = (corto, largo)
        for i in np.where(largo)[0]:
            if i > 250:
                sen.add(df, s, i, 1, c[i], 2 * atr[i])
        for i in np.where(corto)[0]:
            if i > 250:
                sen.add(df, s, i, -1, c[i], 2 * atr[i])
    return sen, Salida(velas=20)


# ═══════════════════════ 10. MAMA / FAMA ═══════════════════════

def mama_fama(h, l, rapido=0.5, lento=0.05):
    p = (h + l) / 2
    n = len(p)
    smooth, det, I1, Q1, I2, Q2, Re, Im, per, sper, phase, mama, fama = (np.zeros(n) for _ in range(13))
    for i in range(6, n):
        smooth[i] = (4 * p[i] + 3 * p[i - 1] + 2 * p[i - 2] + p[i - 3]) / 10
        k = 0.075 * per[i - 1] + 0.54
        det[i] = (0.0962 * smooth[i] + 0.5769 * smooth[i - 2] - 0.5769 * smooth[i - 4] - 0.0962 * smooth[i - 6]) * k
        Q1[i] = (0.0962 * det[i] + 0.5769 * det[i - 2] - 0.5769 * det[i - 4] - 0.0962 * det[i - 6]) * k
        I1[i] = det[i - 3]
        jI = (0.0962 * I1[i] + 0.5769 * I1[i - 2] - 0.5769 * I1[i - 4] - 0.0962 * I1[i - 6]) * k
        jQ = (0.0962 * Q1[i] + 0.5769 * Q1[i - 2] - 0.5769 * Q1[i - 4] - 0.0962 * Q1[i - 6]) * k
        I2[i] = 0.2 * (I1[i] - jQ) + 0.8 * I2[i - 1]
        Q2[i] = 0.2 * (Q1[i] + jI) + 0.8 * Q2[i - 1]
        Re[i] = 0.2 * (I2[i] * I2[i - 1] + Q2[i] * Q2[i - 1]) + 0.8 * Re[i - 1]
        Im[i] = 0.2 * (I2[i] * Q2[i - 1] - Q2[i] * I2[i - 1]) + 0.8 * Im[i - 1]
        pr = 2 * math.pi / math.atan(Im[i] / Re[i]) if Im[i] != 0 and Re[i] != 0 else per[i - 1]
        pr = min(max(pr, 0.67 * per[i - 1] if per[i - 1] else pr), 1.5 * per[i - 1] if per[i - 1] else pr)
        pr = min(max(pr, 6), 50)
        per[i] = 0.2 * pr + 0.8 * per[i - 1]
        sper[i] = 0.33 * per[i] + 0.67 * sper[i - 1]
        phase[i] = math.degrees(math.atan(Q1[i] / I1[i])) if I1[i] != 0 else phase[i - 1]
        dphase = max(phase[i - 1] - phase[i], 1.0)
        alpha = min(max(rapido / dphase, lento), rapido)
        mama[i] = alpha * p[i] + (1 - alpha) * (mama[i - 1] if mama[i - 1] else p[i])
        fama[i] = 0.5 * alpha * mama[i] + (1 - 0.5 * alpha) * (fama[i - 1] if fama[i - 1] else mama[i])
    return mama, fama


def g_mama(datos, p):
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v = _base(datos, s)
        m, f = mama_fama(h, l, p["rapido"], 0.05)
        dif = m - f
        largo, corto = _cruce_arriba(dif, 0.0), _cruce_abajo(dif, 0.0)
        sen.salidas_ind[s] = (corto, largo)
        for i in np.where(largo)[0]:
            if i > 250:
                sen.add(df, s, i, 1, c[i], 3 * atr[i])
        for i in np.where(corto)[0]:
            if i > 250:
                sen.add(df, s, i, -1, c[i], 3 * atr[i])
    return sen, Salida()


# ═══════════════════════ 11. Variance ratio como selector de regimen ═══════════════════════

def variance_ratio(c, q=5, w=100):
    import pandas as pd
    lr = pd.Series(np.log(c)).diff()
    v1 = lr.rolling(w).var()
    vq = pd.Series(np.log(c)).diff(q).rolling(w).var()
    return (vq / (q * v1)).to_numpy()


def g_vr(datos, p, rama):
    m = p["m"]
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v = _base(datos, s)
        vr = variance_ratio(c)
        if rama == "tendencia":
            hi20 = np.r_[np.nan, M.media_movil_max(h, 20)[:-1]]
            lo20 = np.r_[np.nan, M.media_movil_min(l, 20)[:-1]]
            ok = vr > 1 + m
            for i in np.where(ok & (c > hi20))[0]:
                sen.add(df, s, i, 1, c[i], 2 * atr[i])
            for i in np.where(ok & (c < lo20))[0]:
                sen.add(df, s, i, -1, c[i], 2 * atr[i])
        else:
            r2, s200, s5 = rsi(c, 2), sma(c, 200), sma(c, 5)
            ok = vr < 1 - m
            sen.salidas_ind[s] = (c > s5, c < s5)
            for i in np.where(ok & (r2 < 10) & (c > s200))[0]:
                sen.add(df, s, i, 1, c[i], 3 * atr[i])
            for i in np.where(ok & (r2 > 90) & (c < s200))[0]:
                sen.add(df, s, i, -1, c[i], 3 * atr[i])
    return sen, Salida(velas=20)


# ═══════════════════════ 12. Volume climax reversal ═══════════════════════

def _zvol(v, n=50):
    import pandas as pd
    s = pd.Series(v)
    return ((s - s.shift(1).rolling(n).mean()) / s.shift(1).rolling(n).std()).to_numpy()


def g_climax(datos, p):
    k, K = p["k"], p["K"]
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v = _base(datos, s)
        if np.isnan(v).all():
            continue
        z = _zvol(v)
        rng = np.where(h - l > 0, h - l, np.nan)
        mecha_inf = (np.minimum(o, c) - l) / rng
        mecha_sup = (h - np.maximum(o, c)) / rng
        c5 = np.r_[np.full(5, np.nan), c[:-5]]
        for i in np.where((z > k) & (mecha_inf >= 0.5) & (c < c5))[0]:
            if i > 250:
                sen.add(df, s, i, 1, c[i], max(c[i] - l[i], STOP_MIN_ATR * atr[i]), prio=z[i])
        for i in np.where((z > k) & (mecha_sup >= 0.5) & (c > c5))[0]:
            if i > 250:
                sen.add(df, s, i, -1, c[i], max(h[i] - c[i], STOP_MIN_ATR * atr[i]), prio=z[i])
    return sen, Salida(objetivo_r=2.0, velas=K)


# ═══════════════════════ 13. Cascada de liquidaciones (proxy) ═══════════════════════

def g_cascada(datos, p):
    cm, K = p["c"], p["K"]
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v = _base(datos, s)
        if np.isnan(v).all():
            continue
        z = _zvol(v)
        rng = np.where(h - l > 0, h - l, np.nan)
        mecha_inf = (np.minimum(o, c) - l) / rng
        mecha_sup = (h - np.maximum(o, c)) / rng
        c3 = np.r_[np.full(3, np.nan), c[:-3]]
        a3 = np.r_[np.full(3, np.nan), atr[:-3]]
        caida, subida = (c3 - c) > cm * a3, (c - c3) > cm * a3
        for i in np.where(caida & (z > 2.5) & (mecha_inf >= 0.4))[0]:
            if i > 250:
                sen.add(df, s, i, 1, c[i], max(c[i] - l[i], STOP_MIN_ATR * atr[i]), prio=z[i])
        for i in np.where(subida & (z > 2.5) & (mecha_sup >= 0.4))[0]:
            if i > 250:
                sen.add(df, s, i, -1, c[i], max(h[i] - c[i], STOP_MIN_ATR * atr[i]), prio=z[i])
    return sen, Salida(velas=K)


# ═══════════════════════ Registro ═══════════════════════

def rej(marcos, **ejes):
    claves = list(ejes)
    out = {}
    for marco in marcos:
        for combo in itertools.product(*[ejes[k] for k in claves]):
            p = dict(zip(claves, combo))
            out[f"{marco} " + " ".join(f"{k}={v}" for k, v in p.items())] = (marco, p)
    return out


ESTRATEGIAS = {
    "ibs": dict(carpeta="ibs_reversion_d1", titulo="IBS — Internal Bar Strength (D1)", gen=g_ibs,
                rejilla=rej(["1D"], u=[0.1, 0.2], N=[1, 3], ambos=[False, True]),
                desc="Reversión a la media de un día: compra cuando el cierre queda muy cerca del mínimo del día.",
                reglas=["IBS = (cierre − mínimo) / (máximo − mínimo).", "Largo si IBS < u; sale cuando IBS > 0,7 o tras N velas.",
                        "Variante con corto simétrico (IBS > 1 − u; sale con IBS < 0,3).", "Stop 2 ATR."]),
    "rsi2": dict(carpeta="rsi2_connors", titulo="RSI(2) de Connors (D1 y 4H)", gen=g_rsi2,
                 rejilla=rej(["1D", "4H"], u=[5, 10], ambos=[False, True]),
                 desc="Reversión a la media de Larry Connors: compra retrocesos fuertes dentro de una tendencia alcista.",
                 reglas=["Largo si RSI(2) < u y cierre > SMA200; sale al cerrar por encima de la SMA5.",
                         "Corto simétrico: RSI(2) > 100 − u bajo la SMA200; sale al cerrar bajo la SMA5.", "Stop 3 ATR; tope de 20 velas."]),
    "turtle_soup": dict(carpeta="turtle_soup", titulo="Turtle Soup — Linda Raschke (D1 y 4H)", gen=g_turtle_soup,
                        rejilla=rej(["1D", "4H"], L=[20, 55], K=[5, 10]),
                        desc="Opera la ruptura falsa: el precio marca un nuevo mínimo de L velas y vuelve a cerrar por encima.",
                        reglas=["Nuevo mínimo de L velas (el anterior con ≥ 4 velas de antigüedad) y cierre de nuevo por encima → largo.",
                                "Stop bajo el mínimo de la vela (mínimo 0,5 ATR); salida a 2 R o a K velas.", "Corto simétrico en máximos."]),
    "nr7": dict(carpeta="nr7_breakout", titulo="NR7 — Toby Crabel (D1 y 4H)", gen=g_nr7,
                rejilla=rej(["1D", "4H"], K=[3, 5, 10], filtro=[False, True]),
                desc="Compresión y expansión: la vela de menor rango de las últimas 7 anticipa un movimiento fuerte.",
                reglas=["Vela NR7 (menor rango de 7). En la siguiente: largo si rompe su máximo, corto si rompe su mínimo (si rompe los dos, no se opera).",
                        "Stop en el extremo contrario de la NR7; salida a K velas.", "Variante con filtro EMA200."]),
    "avwap": dict(carpeta="anchored_vwap", titulo="Anchored VWAP desde un giro (4H y D1)", gen=g_avwap,
                  rejilla=rej(["4H", "1D"], K=[10, 20], ambos=[False, True]),
                  desc="Rebote en el VWAP anclado al último giro del precio.",
                  reglas=["Ancla en el último mínimo de giro confirmado (pivote de 10 velas a cada lado).",
                          "Con cierre > EMA200: largo cuando el mínimo toca el AVWAP y el cierre queda por encima, viniendo de arriba.",
                          "Stop 1 ATR bajo el AVWAP; salida a 2 R o a K velas.", "Corto simétrico desde máximos de giro."]),
    "donchian_adx": dict(carpeta="donchian_adx", titulo="Donchian 55 con filtro ADX (D1)", gen=g_donchian_adx,
                         rejilla=rej(["1D"], a=[20, 25, 30]),
                         desc="Sistema tortuga con filtro de régimen: solo rompe cuando el ADX dice que hay tendencia.",
                         reglas=["Ruptura del máximo (mínimo) de 55 días con ADX(14) > a.",
                                 "Salida en la ruptura contraria de 20 días o con stop de 2 ATR."]),
    "fisher": dict(carpeta="ehlers_fisher", titulo="Fisher Transform — John Ehlers (4H y D1)", gen=g_fisher,
                   rejilla=rej(["4H", "1D"], z=[1.5, 2.0], n=[10, 20]),
                   desc="Transforma el precio en una distribución casi gaussiana para marcar extremos y giros.",
                   reglas=["Fisher(n) gira al alza desde < −z → largo; gira a la baja desde > +z → corto.",
                           "Salida en la señal contraria o a 20 velas; stop 2 ATR."]),
    "sinewave": dict(carpeta="ehlers_sinewave", titulo="Even Better Sinewave — John Ehlers (4H y D1)", gen=g_sinewave,
                     rejilla=rej(["4H", "1D"], duracion=[20, 40]),
                     desc="Indicador de ciclo: detecta giros del ciclo dominante en mercados cíclicos.",
                     reglas=["Onda EBSW (paso alto + super suavizador 10, normalizada).",
                             "Largo cuando cruza al alza −0,9; corto cuando cruza a la baja +0,9.", "Salida en el cruce contrario o a 20 velas; stop 2 ATR."]),
    "mama": dict(carpeta="ehlers_mama", titulo="MAMA / FAMA — John Ehlers (4H y D1)", gen=g_mama,
                 rejilla=rej(["4H", "1D"], rapido=[0.5, 0.3]),
                 desc="Media adaptativa de Ehlers (MESA): su cruce con la seguidora da señales con poco retraso.",
                 reglas=["MAMA cruza por encima de FAMA → largo; por debajo → corto (límite lento 0,05).",
                         "Salida en el cruce contrario; stop 3 ATR."]),
    "climax": dict(carpeta="volume_climax_reversal", titulo="Volume Climax Reversal (4H y 1H)", gen=g_climax,
                   rejilla=rej(["4H", "1H"], k=[2.5, 3.0], K=[5, 10]),
                   desc="Vela de volumen extremo con mecha larga tras un movimiento: agotamiento y giro.",
                   reglas=["Volumen > media + k·σ (50 velas), mecha en contra ≥ 50 % del rango y movimiento previo de 5 velas en esa dirección.",
                           "Entrada en la reversión; stop en el extremo de la mecha (mínimo 0,5 ATR); salida a 2 R o a K velas."]),
    "cascada": dict(carpeta="liquidation_cascade_proxy", titulo="Cascada de liquidaciones — proxy (1H y 4H)", gen=g_cascada,
                    rejilla=rej(["1H", "4H"], c=[3, 4], K=[6, 12]),
                    desc="Compra el rebote tras una caída brusca con pico de volumen y mecha (aproximación a una cascada de liquidaciones).",
                    reglas=["Caída de las últimas 3 velas > c·ATR, volumen > media + 2,5σ y mecha inferior ≥ 40 % → largo.",
                            "Stop bajo el mínimo (mínimo 0,5 ATR); salida a K velas.", "Simétrico en subidas bruscas (corto)."]),
}


def estudiar_vr():
    """Variance ratio: dos ramas (tendencia y reversion) con cupo 2 cada una, sumadas."""
    rejilla = {f"1D m={m}": ("1D", {"m": m}) for m in (0.0, 0.1)}
    import random
    out_ramas = {}
    datos = M.Datos.de("1D")
    res_por_clave = {}
    for k, (marco, p) in rejilla.items():
        total = []
        sens = []
        for rama in ("tendencia", "reversion"):
            sen, sal = g_vr(datos, p, rama)
            total += M.cartera(datos, sen, sal, cupo=2)
            sens.append((sen, sal))
        res_por_clave[k] = (sorted(total, key=lambda x: x[0]), sens, p)
    orden = sorted(res_por_clave, key=lambda k: M.resumen(res_por_clave[k][0], "train")["r"], reverse=True)
    eleg = orden[0]
    res, sens, p = res_por_clave[eleg]
    azar = []
    for s in range(M.SEMILLAS):
        tot = []
        for sen, sal in sens:
            tot += M.cartera(datos, sen, sal, eventos=M.rm.eventos_momento_azar(sen.eventos, datos, random.Random(100 + s)), cupo=2)
        azar.append(tot)
    out = {"estrategia": "Variance ratio como régimen", "elegido": eleg, "marco": "1D", "params": p, "tramos": {}}
    for tr in ("train", "val", "test"):
        x = M.resumen(res, tr)
        zs = [M.resumen(z, tr)["r_op"] for z in azar]
        x["azar_r_op"], x["gana_al_azar"] = round(float(np.mean(zs)), 4), int(sum(x["r_op"] > z for z in zs))
        out["tramos"][tr] = x
    otros = [k for k in res_por_clave if k != eleg]
    pos = float(np.mean([M.resumen(res_por_clave[k][0], "test")["r"] > 0 for k in otros])) * 100
    v, t = out["tramos"]["val"], out["tramos"]["test"]
    out["vecinos_test_positivos_pct"] = round(pos)
    out["aprobada"] = bool(v["r"] > 0 and t["r"] > 0 and v["gana_al_azar"] >= 16 and t["gana_al_azar"] >= 16 and pos >= 70)
    out["rejilla"] = {k: {tr: M.resumen(res_por_clave[k][0], tr) for tr in ("train", "val", "test")} for k in res_por_clave}
    out["por_moneda"] = M.por_moneda(res)
    print(f"\n{'=' * 96}\nVariance ratio: elegido {eleg}")
    for tr in ("train", "val", "test"):
        x = out["tramos"][tr]
        print(f"   {tr:<5} n={x['n']:>5} R={x['r']:+8.1f} R/op={x['r_op']:+.3f} PF={x['pf']} DD={x['dd']}R | azar {x['azar_r_op']:+.3f} (gana {x['gana_al_azar']}/20)")
    print(f"   rejilla positiva en test: {pos:.0f} %  =>  {'APROBADA' if out['aprobada'] else 'NO APROBADA'}")
    M.escribir_carpeta("variance_ratio_regimen", "Variance Ratio como selector de régimen (D1)",
                       "Mide si la serie se comporta como tendencia o como reversión y activa la estrategia que toca.",
                       ["VR(q = 5) en 100 días.", "Si VR > 1 + m: ruptura Donchian de 20 días (stop 2 ATR, tope de 20 velas).",
                        "Si VR < 1 − m: RSI(2) de Connors (sale al cruzar la SMA5; stop 3 ATR).", "Cada rama con 2 posiciones como máximo."], out)
    M.guardar_resultado("variance_ratio_regimen", out)
    return out


def main(claves):
    resumen = {}
    for k in claves:
        if k == "vr":
            resumen[k] = estudiar_vr()
            continue
        e = ESTRATEGIAS[k]
        out = M.estudiar(e["titulo"], e["rejilla"], e["gen"])
        notas = ["Stop mínimo de 0,5 ATR cuando el stop va en el extremo de una vela (si no, la comisión medida en R se dispara)."] \
            if k in ("turtle_soup", "climax", "cascada") else []
        M.escribir_carpeta(e["carpeta"], e["titulo"], e["desc"], e["reglas"], out, notas)
        M.guardar_resultado(e["carpeta"], out)
        resumen[k] = out
    print("\nRESUMEN")
    for k, o in resumen.items():
        t = o["tramos"]
        print(f"  {k:<14} {o['elegido']:<34} val {t['val']['r']:+7.1f} R ({t['val']['gana_al_azar']}/20) | test {t['test']['r']:+7.1f} R "
              f"({t['test']['gana_al_azar']}/20) | rejilla+ {o['vecinos_test_positivos_pct']}% => {'APROBADA' if o['aprobada'] else 'no'}")


if __name__ == "__main__":
    pedidas = sys.argv[1:] or (list(ESTRATEGIAS) + ["vr"])
    main(pedidas)
