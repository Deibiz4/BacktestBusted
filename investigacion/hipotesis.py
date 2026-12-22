#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Catálogo de hipótesis (HIPOTESIS.md). Cada una es una función f(p, sym) -> dict con:
  d       DataFrame de velas o barras (ya recortado: nunca contiene el test final)
  senal   array +1/-1/0 al cierre de cada vela
  reglas  motor_sol.Reglas
  salida  (opcional) array bool de salida
  hv      horas por vela (para el funding)
  peso    (opcional) array de pesos por vela de señal (tamaño por régimen)
Y una rejilla REJILLA[nombre] = {param: valores}. Como mucho 3 parámetros optimizables por hipótesis; las salidas fijas
cuentan para el máximo de 4 (ver DECISIONES.md).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import barras as B
import motor_sol as M

R = M.Reglas


CORTE = M.VAL_FIN          # solo final.py lo cambia, y únicamente tras congelar la selección


def V(d):
    """Recorta en el inicio del test final: la fase 3 nunca ve el 20 % final."""
    return d[d.index < CORTE]


def C(sym, marco):
    return V(M.cargar(sym, marco))


def TEND():
    return R(sl_atr=2.0, trail_atr=3.0, max_velas=200)


def cruce_arriba(a, b):
    return (a > b) & (a.shift(1) <= b.shift(1))


def s_(larg, cort):
    return (larg.fillna(False).astype(int) - cort.fillna(False).astype(int)).to_numpy()


def donch(d, n):
    hh, ll = d["high"].rolling(n).max().shift(1), d["low"].rolling(n).min().shift(1)
    return d["close"] > hh, d["close"] < ll


def vol_pct(d, ventana):
    ap = M.atr(d) / d["close"]
    return ap.rolling(ventana, min_periods=200).rank(pct=True)


def horas(marco):
    return pd.Timedelta(marco).total_seconds() / 3600


H, REJILLA = {}, {}


def hip(nombre, rejilla, rara=False):
    def deco(f):
        f.rara = rara
        H[nombre] = f
        REJILLA[nombre] = rejilla
        return f
    return deco


# ═══════════════ A. darle la vuelta a lo que pierde ═══════════════

@hip("H01_continuacion_zscore_4h", {"n": [20, 50], "k": [1.5, 2.0, 2.5]})
def h01(p, sym="SOL"):
    d = C(sym, "4h")
    c = d["close"]
    z = (c - M.sma(c, p["n"])) / c.rolling(p["n"]).std()
    return dict(d=d, senal=s_(cruce_arriba(z, pd.Series(p["k"], d.index)), cruce_arriba(-z, pd.Series(p["k"], d.index))),
                reglas=TEND(), hv=4)


@hip("H02_continuacion_rsi2_tiempo", {"t": [80, 90, 95], "K": [6, 12, 24]})
def h02(p, sym="SOL"):
    d = C(sym, "4h")
    r = M.rsi(d["close"], 2)
    return dict(d=d, senal=s_(cruce_arriba(r, pd.Series(p["t"], d.index)), cruce_arriba(100 - r, pd.Series(p["t"], d.index))),
                reglas=R(sl_atr=2.0, max_velas=p["K"]), hv=4)


@hip("H03_barrido_que_no_vuelve", {"n": [20, 50]})
def h03(p, sym="SOL"):
    d = C(sym, "4h")
    hh, ll = d["high"].rolling(p["n"]).max().shift(1), d["low"].rolling(p["n"]).min().shift(1)
    c = d["close"]
    rompe_arr, rompe_ab = (c > hh), (c < ll)
    # confirmación: la vela siguiente cierra sin recuperar el nivel roto
    larg = rompe_arr.shift(1).fillna(False) & (c > hh.shift(1))
    cort = rompe_ab.shift(1).fillna(False) & (c < ll.shift(1))
    return dict(d=d, senal=s_(larg, cort), reglas=TEND(), hv=4)


@hip("H04_inversa_nr7", {"tp": [1.0, 1.5, 2.0], "K": [6, 12]})
def h04(p, sym="SOL"):
    d = C(sym, "4h")
    rg = d["high"] - d["low"]
    nr7 = (rg == rg.rolling(7).min()).shift(1).fillna(False)
    c = d["close"]
    return dict(d=d, senal=s_(nr7 & (c < d["low"].shift(1)), nr7 & (c > d["high"].shift(1))),
                reglas=R(sl_atr=2.0, tp_atr=p["tp"], max_velas=p["K"]), hv=4)


# ═══════════════ B. tendencia desde el silencio ═══════════════

@hip("H05_donchian_desde_quietud", {"n": [20, 40], "p": [0.33, 0.5]})
def h05(p, sym="SOL"):
    d = C(sym, "4h")
    l, s = donch(d, p["n"])
    q = vol_pct(d, 6 * 180) < p["p"]
    return dict(d=d, senal=s_(l & q, s & q), reglas=TEND(), hv=4)


@hip("H06_keltner_3h_adx", {"m": [2.0, 2.5], "a": [20, 25, 100]})
def h06(p, sym="SOL"):
    d = C(sym, "3h")
    c = d["close"]
    mid, a10, e200, ax = M.ema(c, 20), M.atr(d, 10), M.ema(c, 200), M.adx(d)
    f = ax < p["a"]
    return dict(d=d, senal=s_(cruce_arriba(c, mid + p["m"] * a10) & (c > e200) & f,
                               cruce_arriba(mid - p["m"] * a10, c) & (c < e200) & f), reglas=TEND(), hv=3)


@hip("H07_velas_de_silencio", {"n": [2, 3, 4], "x": [0.8, 1.0]}, rara=True)
def h07(p, sym="SOL"):
    d = C(sym, "4h")
    a = M.atr(d).shift(1)
    rg = d["high"] - d["low"]
    quieta = (rg < 0.6 * a).astype(int)
    racha = quieta.shift(1).rolling(p["n"]).sum() == p["n"]
    cuerpo = d["close"] - d["open"]
    return dict(d=d, senal=s_(racha & (cuerpo > p["x"] * a), racha & (cuerpo < -p["x"] * a)), reglas=TEND(), hv=4)


@hip("H08_barras_volatilidad_donchian", {"pct": [3.0, 5.0, 8.0], "n": [20, 40]}, rara=True)
def h08(p, sym="SOL"):
    d = V(B.barras_volatilidad(M.cargar(sym, "15m"), p["pct"]))
    l, s = donch(d, p["n"])
    return dict(d=d, senal=s_(l, s), reglas=TEND(), hv=B.horas_media(d))


# ═══════════════ C. barras no temporales ═══════════════

@hip("H09_heikin_ashi_4h", {"n": [2, 3, 4]}, rara=True)
def h09(p, sym="SOL"):
    d = C(sym, "4h")
    ha = B.heikin_ashi(d)
    verde = (ha["close"] > ha["open"]) & (np.isclose(ha["low"], np.minimum(ha["open"], ha["close"])))
    roja = (ha["close"] < ha["open"]) & (np.isclose(ha["high"], np.maximum(ha["open"], ha["close"])))
    rv = verde.astype(int).rolling(p["n"]).sum() == p["n"]
    rr = roja.astype(int).rolling(p["n"]).sum() == p["n"]
    larg = rv & ~rv.shift(1).fillna(False)
    cort = rr & ~rr.shift(1).fillna(False)
    color = np.sign(ha["close"] - ha["open"])
    # salida: primera vela HA de color contrario (la simulación cierra si senal[j] == -lado; usamos salida genérica)
    return dict(d=d, senal=s_(larg, cort), reglas=R(sl_atr=2.0, max_velas=200, salida_senal=True),
                salida_lado=color.to_numpy(), hv=4)


@hip("H10_renko", {"k": [0.5, 1.0, 1.5]}, rara=True)
def h10(p, sym="SOL"):
    d = V(B.renko(M.cargar(sym, "15m"), p["k"]))
    di = d["dir"]
    larg = (di == 1) & (di.shift(1) == 1) & (di.shift(2) == -1)
    cort = (di == -1) & (di.shift(1) == -1) & (di.shift(2) == 1)
    return dict(d=d, senal=s_(larg, cort), reglas=R(sl_atr=2.0, max_velas=60, salida_senal=True),
                salida_lado=di.to_numpy(), salida_racha=2, hv=B.horas_media(d))


@hip("H11_barras_rango", {"pct": [2.0, 3.0, 5.0], "n": [20, 50]}, rara=True)
def h11(p, sym="SOL"):
    d = V(B.barras_rango(M.cargar(sym, "15m"), p["pct"]))
    l, s = donch(d, p["n"])
    return dict(d=d, senal=s_(l, s), reglas=TEND(), hv=B.horas_media(d))


@hip("H12_barras_volumen_ema", {"h": [4.0, 8.0], "par": [(10, 30), (20, 50)]}, rara=True)
def h12(p, sym="SOL"):
    d = V(B.barras_volumen(M.cargar(sym, "15m"), p["h"]))
    f, s = M.ema(d["close"], p["par"][0]), M.ema(d["close"], p["par"][1])
    return dict(d=d, senal=s_(cruce_arriba(f, s), cruce_arriba(s, f)), reglas=TEND(), hv=B.horas_media(d))


@hip("H13_kagi", {"pct": [3.0, 5.0, 8.0]}, rara=True)
def h13(p, sym="SOL"):
    d = C(sym, "4h")
    k = B.kagi(d["close"], p["pct"])
    larg = (k == 1) & (k.shift(1) != 1)
    cort = (k == -1) & (k.shift(1) != -1)
    return dict(d=d, senal=s_(larg, cort), reglas=R(sl_atr=3.0, max_velas=300, salida_senal=True),
                salida_lado=k.to_numpy(), hv=4)


@hip("H14_punto_figura", {"caja": [1.0, 2.0, 3.0]}, rara=True)
def h14(p, sym="SOL"):
    d = C(sym, "4h")
    pf = B.punto_figura(d["close"], p["caja"])
    return dict(d=d, senal=pf.astype(int).to_numpy(), reglas=R(sl_atr=3.0, max_velas=300, salida_senal=True), hv=4)


# ═══════════════ D. líneas y niveles ═══════════════

def kama(c, n=10, f=2, s=30):
    er = M.eficiencia(c, n).fillna(0).to_numpy()
    sc = (er * (2 / (f + 1) - 2 / (s + 1)) + 2 / (s + 1)) ** 2
    x = c.to_numpy()
    k = np.full(len(x), np.nan)
    k[n] = x[n]
    for i in range(n + 1, len(x)):
        k[i] = k[i - 1] + sc[i] * (x[i] - k[i - 1])
    return pd.Series(k, c.index)


@hip("H15_kama_eficiencia", {"e": [0.2, 0.3, 0.4], "n": [10, 20]})
def h15(p, sym="SOL"):
    d = C(sym, "4h")
    c = d["close"]
    k = kama(c, p["n"])
    pend = np.sign(k - k.shift(1))
    er = M.eficiencia(c, p["n"]) > p["e"]
    return dict(d=d, senal=s_((pend == 1) & (pend.shift(1) == -1) & er, (pend == -1) & (pend.shift(1) == 1) & er),
                reglas=TEND(), hv=4)


def hma(x, n):
    w = lambda s, m: s.rolling(m).apply(lambda v: np.dot(v, np.arange(1, m + 1)) / (m * (m + 1) / 2), raw=True)
    return w(2 * w(x, n // 2) - w(x, n), int(np.sqrt(n)))


@hip("H16_hull_6h", {"n": [20, 40, 80]})
def h16(p, sym="SOL"):
    d = C(sym, "6h")
    c = d["close"]
    h_ = hma(c, p["n"])
    pend = np.sign(h_ - h_.shift(1))
    e200 = M.ema(c, 200)
    return dict(d=d, senal=s_((pend == 1) & (pend.shift(1) == -1) & (c > e200), (pend == -1) & (pend.shift(1) == 1) & (c < e200)),
                reglas=TEND(), hv=6)


@hip("H17_vwap_anclado_volumen_max", {"L": [90, 180]}, rara=True)
def h17(p, sym="SOL"):
    d = C(sym, "4h")
    tp_ = (d["high"] + d["low"] + d["close"]) / 3
    v = d["volume"].to_numpy()
    pv = (tp_ * d["volume"]).cumsum().to_numpy()
    vv = d["volume"].cumsum().to_numpy()
    L = p["L"]
    aw = np.full(len(d), np.nan)
    for i in range(L, len(d)):
        a = i - L + int(np.argmax(v[i - L:i + 1]))
        base_pv = pv[a - 1] if a > 0 else 0
        base_v = vv[a - 1] if a > 0 else 0
        aw[i] = (pv[i] - base_pv) / (vv[i] - base_v)
    aw = pd.Series(aw, d.index)
    c = d["close"]
    return dict(d=d, senal=s_(cruce_arriba(c, aw), cruce_arriba(aw, c)), reglas=TEND(), hv=4)


@hip("H18_aceptacion_fuera_area_valor", {"W": [42, 84], "k": [1, 2]}, rara=True)
def h18(p, sym="SOL"):
    d = C(sym, "4h")
    tp_ = ((d["high"] + d["low"] + d["close"]) / 3).to_numpy()
    v = d["volume"].to_numpy()
    W = p["W"]
    vah = np.full(len(d), np.nan)
    val = np.full(len(d), np.nan)
    for i in range(W, len(d)):
        x, w = tp_[i - W:i], v[i - W:i]        # perfil de las W velas ANTERIORES
        hist, bordes = np.histogram(x, bins=24, weights=w)
        orden = np.argsort(hist)[::-1]
        acum, sel = 0.0, []
        for b in orden:
            sel.append(b)
            acum += hist[b]
            if acum >= 0.7 * hist.sum():
                break
        vah[i], val[i] = bordes[max(sel) + 1], bordes[min(sel)]
    c = d["close"]
    arriba = (c > pd.Series(vah, d.index)).astype(int).rolling(p["k"]).sum() == p["k"]
    abajo = (c < pd.Series(val, d.index)).astype(int).rolling(p["k"]).sum() == p["k"]
    return dict(d=d, senal=s_(arriba & ~arriba.shift(1).fillna(False), abajo & ~abajo.shift(1).fillna(False)),
                reglas=TEND(), hv=4)


@hip("H19_pullback_regresion", {"n": [50, 100], "r2": [0.6, 0.8]})
def h19(p, sym="SOL"):
    d = C(sym, "4h")
    c = d["close"].to_numpy()
    n = p["n"]
    xs = np.arange(n)
    lin = np.full(len(c), np.nan)
    pend = np.full(len(c), np.nan)
    r2 = np.full(len(c), np.nan)
    for i in range(n - 1, len(c)):
        y = c[i - n + 1:i + 1]
        b, a = np.polyfit(xs, y, 1)
        f = a + b * xs
        lin[i], pend[i] = f[-1], b
        r2[i] = 1 - ((y - f) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    lin, pend, r2 = (pd.Series(x, d.index) for x in (lin, pend, r2))
    ok = r2 > p["r2"]
    larg = ok & (pend > 0) & (d["low"] <= lin) & (d["close"] > lin)
    cort = ok & (pend < 0) & (d["high"] >= lin) & (d["close"] < lin)
    return dict(d=d, senal=s_(larg, cort), reglas=TEND(), hv=4)


@hip("H20_fuerza_relativa_sol_eth", {"n": [20, 50]}, rara=True)
def h20(p, sym="SOL", ref="ETH"):
    d = C(sym, "4h")
    e = C(ref, "4h")["close"].reindex(d.index).ffill()
    ratio = d["close"] / e
    hh, ll = ratio.rolling(p["n"]).max().shift(1), ratio.rolling(p["n"]).min().shift(1)
    return dict(d=d, senal=s_(cruce_arriba(ratio, hh), cruce_arriba(ll, ratio)), reglas=TEND(), hv=4)


# ═══════════════ E. temporalidad ═══════════════

@hip("H21_confluencia_diario_4h", {"n": [20, 40], "D": [20, 50]})
def h21(p, sym="SOL"):
    d = C(sym, "4h")
    dia = M.cargar(sym, "1d")
    e = M.ema(dia["close"], p["D"])
    ok_l = ((dia["close"] > e) & (e > e.shift(1))).shift(1)      # día anterior completo
    ok_s = ((dia["close"] < e) & (e < e.shift(1))).shift(1)
    ok_l = ok_l.reindex(d.index, method="ffill").fillna(False).astype(bool)
    ok_s = ok_s.reindex(d.index, method="ffill").fillna(False).astype(bool)
    l, s = donch(d, p["n"])
    return dict(d=d, senal=s_(l & ok_l, s & ok_s), reglas=TEND(), hv=4)


@hip("H22_donchian_8h_12h", {"marco": ["8h", "12h"], "n": [20, 40]})
def h22(p, sym="SOL"):
    d = C(sym, p["marco"])
    l, s = donch(d, p["n"])
    return dict(d=d, senal=s_(l, s), reglas=TEND(), hv=horas(p["marco"]))


@hip("H23_rupturas_sesion_asiatica_4h", {"n": [20, 40]})
def h23(p, sym="SOL"):
    d = C(sym, "4h")
    l, s = donch(d, p["n"])
    asia = pd.Series(d.index.hour.isin([0, 4]), d.index)
    return dict(d=d, senal=s_(l & asia, s & asia), reglas=TEND(), hv=4)


@hip("H24_donchian_sin_finde", {"n": [20, 40]})
def h24(p, sym="SOL"):
    d = C(sym, "4h")
    l, s = donch(d, p["n"])
    t = d.index + pd.Timedelta("4h")         # hora del cierre de la vela (cuando se decide)
    finde = pd.Series(((t.dayofweek == 4) & (t.hour >= 20)) | (t.dayofweek == 5) | ((t.dayofweek == 6) & (t.hour < 20)), d.index)
    return dict(d=d, senal=s_(l & ~finde, s & ~finde), reglas=TEND(), hv=4)


@hip("H25_rango_del_lunes", {"b": [0.0, 0.25]}, rara=True)
def h25(p, sym="SOL"):
    d = C(sym, "4h")
    semana = (d.index - pd.to_timedelta(d.index.dayofweek, unit="D")).normalize()
    lunes = d.index.dayofweek == 0
    hi = d["high"].where(lunes).groupby(semana).transform("max")
    lo = d["low"].where(lunes).groupby(semana).transform("min")
    a = M.atr(d)
    ventana = pd.Series(d.index.dayofweek.isin([1, 2, 3]), d.index)
    c = d["close"]
    larg = ventana & (c > hi + p["b"] * a)
    cort = ventana & (c < lo - p["b"] * a)
    # una entrada por semana: la primera ruptura
    prim = pd.Series(0, d.index)
    sen = s_(larg, cort)
    vista = set()
    for i, (t, s) in enumerate(zip(semana, sen)):
        if s != 0 and t not in vista:
            vista.add(t)
            prim.iloc[i] = s
    sal = ((d.index.dayofweek == 6) & (d.index.hour == 20))
    return dict(d=d, senal=prim.to_numpy(), reglas=R(sl_atr=2.0, max_velas=42, salida_senal=True), salida=sal, hv=4)


# ═══════════════ F. combinaciones ═══════════════

@hip("H26_keltner_entrada_salida_ema20", {"m": [2.0, 2.5]})
def h26(p, sym="SOL"):
    d = C(sym, "4h")
    c = d["close"]
    mid, a10, e200 = M.ema(c, 20), M.atr(d, 10), M.ema(c, 200)
    return dict(d=d, senal=s_(cruce_arriba(c, mid + p["m"] * a10) & (c > e200), cruce_arriba(mid - p["m"] * a10, c) & (c < e200)),
                reglas=R(sl_atr=2.0, max_velas=200, salida_senal=True), salida_lado=np.sign(c - mid).to_numpy(), hv=4)


@hip("H27_conmutador_regimen", {"p": [0.4, 0.5], "k": [1.5, 2.0]}, rara=True)
def h27(p, sym="SOL"):
    d = C(sym, "4h")
    c = d["close"]
    vp = vol_pct(d, 6 * 180)
    l, s = donch(d, 20)
    z = (c - M.sma(c, 20)) / c.rolling(20).std()
    baja, alta = vp < p["p"], vp > 1 - p["p"]
    larg = (l & baja) | (cruce_arriba(z, pd.Series(p["k"], d.index)) & alta)
    cort = (s & baja) | (cruce_arriba(-z, pd.Series(p["k"], d.index)) & alta)
    return dict(d=d, senal=s_(larg, cort), reglas=TEND(), hv=4)


@hip("H28_reentrada_tras_stop", {"n": [20, 40], "v": [3, 6]})
def h28(p, sym="SOL"):
    d = C(sym, "4h")
    l, s = donch(d, p["n"])
    base = s_(l, s)
    ops = M.simular(d, base, TEND(), horas_vela=4)
    extra = np.zeros(len(d))
    pos = {t: i for i, t in enumerate(d.index)}
    h, lo = d["high"].to_numpy(), d["low"].to_numpy()
    for _, o in ops[ops["motivo"] == "stop"].iterrows():
        i0, j = pos[o["t"]], pos[o["t_fin"]]
        ext = h[i0 + 1:j + 1].max() if o["lado"] > 0 else lo[i0 + 1:j + 1].min()
        for k in range(j + 1, min(j + 1 + p["v"], len(d))):
            if (o["lado"] > 0 and h[k] > ext) or (o["lado"] < 0 and lo[k] < ext):
                extra[k] = o["lado"]
                break
    sen = np.where(base != 0, base, extra).astype(int)
    return dict(d=d, senal=sen, reglas=TEND(), hv=4)


@hip("H29_btc_adelantado", {"n": [20, 40]}, rara=True)
def h29(p, sym="SOL", lider="BTC"):
    d = C(sym, "4h")
    b = C(lider, "4h").reindex(d.index).ffill()
    bl, bs = donch(b, p["n"])
    sl_, ss_ = donch(d, p["n"])
    sol_ya_l = sl_.astype(int).rolling(3).sum() > 0
    sol_ya_s = ss_.astype(int).rolling(3).sum() > 0
    return dict(d=d, senal=s_(bl & ~sol_ya_l, bs & ~sol_ya_s), reglas=TEND(), hv=4)


# ═══════════════ G. gestión ═══════════════

def keltner4h(d, m=2.5):
    c = d["close"]
    mid, a10, e200 = M.ema(c, 20), M.atr(d, 10), M.ema(c, 200)
    return s_(cruce_arriba(c, mid + m * a10) & (c > e200), cruce_arriba(mid - m * a10, c) & (c < e200))


@hip("H30_keltner_salida_tiempo", {"K": [12, 24, 48], "base": ["keltner", "donchian"]})
def h30(p, sym="SOL"):
    d = C(sym, "4h")
    sen = keltner4h(d) if p["base"] == "keltner" else s_(*donch(d, 20))
    return dict(d=d, senal=sen, reglas=R(sl_atr=2.0, max_velas=p["K"]), hv=4)


@hip("H31_stop_por_tiempo", {"K": [24, 48, 96]})
def h31(p, sym="SOL"):
    d = C(sym, "4h")
    # 1 R = 6 ATR (el stop de emergencia) para que el R sea comparable en riesgo
    return dict(d=d, senal=s_(*donch(d, 20)), reglas=R(sl_atr=6.0, max_velas=p["K"]), hv=4)


@hip("H32_trailing_segun_regimen", {"baja": [1.5, 2.0], "alta": [3.0, 4.0]})
def h32(p, sym="SOL"):
    d = C(sym, "4h")
    vp = vol_pct(d, 6 * 180).fillna(0.5).to_numpy()
    tr = np.where(vp < 0.5, p["baja"], p["alta"])
    return dict(d=d, senal=s_(*donch(d, 20)), reglas=R(sl_atr=2.0, max_velas=200, trail_arr=tr), hv=4)


@hip("H33_tamano_por_regimen", {"a_bajo": [20], "peso_alto": [0.0, 0.5]})
def h33(p, sym="SOL"):
    d = C(sym, "4h")
    ax = M.adx(d).to_numpy()
    peso = np.where(ax < p["a_bajo"], 1.0, np.where(ax > 25, p["peso_alto"], 0.75))
    return dict(d=d, senal=s_(*donch(d, 20)), reglas=TEND(), hv=4, peso=peso)


@hip("H34_parcial_1R_trailing_ancho", {"x": [1.0, 1.5], "tr": [3.0, 4.0]})
def h34(p, sym="SOL"):
    d = C(sym, "4h")
    return dict(d=d, senal=s_(*donch(d, 20)), reglas=R(sl_atr=2.0, trail_atr=p["tr"], max_velas=200, parcial_r=p["x"]), hv=4)


# ═══════════════ H. raras ═══════════════

@hip("H35_mechas_acumuladas", {"n": [20, 50], "u": [0.1, 0.2]}, rara=True)
def h35(p, sym="SOL"):
    d = C(sym, "4h")
    o, h, l, c = d["open"], d["high"], d["low"], d["close"]
    inf = np.minimum(o, c) - l
    sup = h - np.maximum(o, c)
    x = (inf - sup).rolling(p["n"]).sum() / (h - l).rolling(p["n"]).sum()
    return dict(d=d, senal=s_(cruce_arriba(x, pd.Series(p["u"], d.index)), cruce_arriba(-x, pd.Series(p["u"], d.index))),
                reglas=TEND(), hv=4)


@hip("H36_autocorrelacion_interruptor", {"u": [0.0, 0.05], "n": [20, 40]}, rara=True)
def h36(p, sym="SOL"):
    d = C(sym, "4h")
    h1 = C(sym, "1h")
    r = np.log(h1["close"]).diff()
    ac = r.rolling(168).corr(r.shift(1))
    ac4 = ac.resample("4h", origin="epoch").last().shift(1).reindex(d.index).ffill()   # valor al inicio de la vela 4h
    ok = ac4 > p["u"]
    l, s = donch(d, p["n"])
    return dict(d=d, senal=s_(l & ok, s & ok), reglas=TEND(), hv=4)


@hip("H37_hora_del_extremo_diario", {"K": [1, 3, 5], "q": [0.2]}, rara=True)
def h37(p, sym="SOL"):
    h1 = C(sym, "1h")
    dia = C(sym, "1d")
    g = h1.groupby(h1.index.normalize())
    h_max = g["high"].idxmax().dt.hour
    h_min = g["low"].idxmin().dt.hour
    pos = (dia["close"] - dia["low"]) / (dia["high"] - dia["low"])
    larg = (h_max.reindex(dia.index) >= 20) & (pos > 1 - p["q"])
    cort = (h_min.reindex(dia.index) >= 20) & (pos < p["q"])
    return dict(d=dia, senal=s_(larg, cort), reglas=R(sl_atr=2.0, max_velas=p["K"]), hv=24)


@hip("H38_prima_futuros_continuacion", {"z": [1.5, 2.0], "n": [20, 40]}, rara=True)
def h38(p, sym="SOL"):
    d = C(sym, "4h")
    pr = pd.read_csv(M.DATOS / "data_1h_futures_premium" / f"{sym}USDT_1h_premium.csv")
    pr.index = pd.to_datetime(pr.pop("timestamp"), unit="ms")
    pr4 = pr["premium_close"].resample("4h", origin="epoch").mean().reindex(d.index)
    zp = (pr4 - pr4.rolling(180).mean()) / pr4.rolling(180).std()
    l, s = donch(d, p["n"])
    return dict(d=d, senal=s_(l & (zp > p["z"]), s & (zp < -p["z"])), reglas=TEND(), hv=4)


@hip("H39_dimension_fractal", {"f": [1.4, 1.5], "n": [20, 40]}, rara=True)
def h39(p, sym="SOL"):
    d = C(sym, "4h")
    c = d["close"]
    N = 30
    hi, lo = c.rolling(N).max(), c.rolling(N).min()
    y = (c - lo) / (hi - lo).replace(0, np.nan)
    dl = np.sqrt(y.diff() ** 2 + (1 / (N - 1)) ** 2).rolling(N - 1).sum()
    fdi = 1 + (np.log(dl) + np.log(2)) / np.log(2 * (N - 1))
    ok = (fdi < p["f"]).shift(1).fillna(False)
    l, s = donch(d, p["n"])
    return dict(d=d, senal=s_(l & ok, s & ok), reglas=TEND(), hv=4)


@hip("H40_eeuu_contra_asia", {"K": [1, 3], "D": [20, 50]}, rara=True)
def h40(p, sym="SOL"):
    h1 = C(sym, "1h")
    dia = C(sym, "1d")
    r = np.log(h1["close"]).diff()
    hr = h1.index.hour
    us = r.where((hr >= 13) & (hr < 21)).groupby(h1.index.normalize()).sum().reindex(dia.index)
    asia = r.where(hr < 8).groupby(h1.index.normalize()).sum().reindex(dia.index)
    e = M.ema(dia["close"], p["D"])
    alc = dia["close"] > e
    larg = alc & (us > 0) & (us > asia.abs())
    cort = ~alc & (us < 0) & (-us > asia.abs())
    return dict(d=dia, senal=s_(larg, cort), reglas=R(sl_atr=2.0, max_velas=p["K"]), hv=24)
