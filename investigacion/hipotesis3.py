#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Ronda 3 (H64–H90): fuera de la familia «tendencia en 4 h». Datos nunca usados en SOL:
  - funding liquidado
  - posicionamiento diario de Binance (cuentas grandes frente a la media; OI)
  - flujo agresor por hora
  - volatilidad implícita (DVOL)
  - bolsa
  - curva del VIX
Más estructura estadística (asimetría, saltos), pares cubiertos SOL–BTC y un modelo lineal reentrenado en el tiempo.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import datos_extra as X
import motor_sol as M
from hipotesis import C, R, cruce_arriba, hip, s_


def diario(sym="SOL"):
    return C(sym, "1d")


def DIA(K):
    return R(sl_atr=2.0, max_velas=K)


def zrol(x, n):
    return (x - x.rolling(n, min_periods=n // 2).mean()) / x.rolling(n, min_periods=n // 2).std()


def flanco(b):
    return b & ~b.shift(1).fillna(False).astype(bool)


# ═══════════════ funding ═══════════════

@hip("H64_funding_alto_sin_avance", {"q": [1.5, 2.0], "K": [3, 7]}, rara=True)
def h64(p, sym="SOL"):
    """Los largos pagan mucho (z del funding de 3 días > q) y el precio no avanza (< +2 % en 3 días) → corto.
    Al revés: los cortos pagan y el precio no cae → largo. Hacinamiento que no se ve recompensado."""
    d = diario(sym)
    f = X.funding(sym).rolling(9).sum()                      # 9 liquidaciones = 3 días
    zf = zrol(X.alinear(f, d.index, "1D"), 180)
    r3 = d["close"] / d["close"].shift(3) - 1
    return dict(d=d, senal=s_(flanco((zf < -p["q"]) & (r3 > -0.02)), flanco((zf > p["q"]) & (r3 < 0.02))),
                reglas=DIA(p["K"]), hv=24)


@hip("H65_funding_gira_tras_racha", {"n": [5, 10], "K": [3, 7]}, rara=True)
def h65(p, sym="SOL"):
    """El funding pasa a positivo tras n días seguidos negativo (los cortos capitulan) → largo; espejo → corto."""
    d = diario(sym)
    fd = X.funding(sym).resample("1D").sum()
    fd.index = fd.index + pd.Timedelta("1D")                  # el día se conoce entero al acabar
    f = X.alinear(fd, d.index, "1D")
    neg = (f < 0).astype(int).shift(1).rolling(p["n"]).sum() == p["n"]
    pos = (f > 0).astype(int).shift(1).rolling(p["n"]).sum() == p["n"]
    return dict(d=d, senal=s_(neg & (f > 0), pos & (f < 0)), reglas=DIA(p["K"]), hv=24)


@hip("H66_subida_pagada_por_cortos", {"n": [7, 14], "K": [5, 10]}, rara=True)
def h66(p, sym="SOL"):
    """El precio sube en n días y el funding medio es NEGATIVO: la subida tiene combustible de cortos atrapados → largo.
    Espejo: cae con funding positivo → corto."""
    d = diario(sym)
    fm = X.funding(sym).rolling(3 * p["n"]).mean()
    f = X.alinear(fm, d.index, "1D")
    r = d["close"] / d["close"].shift(p["n"]) - 1
    return dict(d=d, senal=s_(flanco((r > 0.05) & (f < 0)), flanco((r < -0.05) & (f > 0.0001))), reglas=DIA(p["K"]), hv=24)


@hip("H67_hora_previa_a_liquidacion", {"q": [0.0003, 0.0005]}, rara=True)
def h67(p, sym="SOL"):
    """Funding muy alto (≥ q por 8 h): los largos cierran justo antes de pagar → corto 2 h antes de la liquidación y
    cierre 1 h después. Espejo con funding muy negativo."""
    d = C(sym, "1h")
    f = X.alinear(X.funding(sym), d.index, "1h")              # último funding liquidado (proxy del siguiente)
    h = pd.Series(d.index.hour, d.index)
    previa = h.isin([5, 13, 21])                              # vela que cierra a las 06/14/22 → entra 2 h antes
    return dict(d=d, senal=s_(previa & (f <= -p["q"]), previa & (f >= p["q"])), reglas=R(sl_atr=3.0, max_velas=3), hv=1)


# ═══════════════ posicionamiento (Binance, diario desde 2022) ═══════════════

@hip("H68_grandes_contra_masa", {"z": [1.0, 1.5], "K": [3, 7]}, rara=True)
def h68(p, sym="SOL"):
    """Las cuentas grandes se cargan de largos (z de top_po sube) mientras la masa se pone corta (z de glob baja) →
    seguir a las grandes. Espejo."""
    d = diario(sym)
    m = X.metricas(sym)
    top = X.alinear(zrol(m["top_po_media"], 60), d.index, "1D")
    masa = X.alinear(zrol(m["glob_media"], 60), d.index, "1D")
    dif = top - masa
    return dict(d=d, senal=s_(flanco(dif > 2 * p["z"]), flanco(dif < -2 * p["z"])), reglas=DIA(p["K"]), hv=24)


@hip("H69_masa_extrema", {"z": [1.5, 2.0], "K": [3, 7]}, rara=True)
def h69(p, sym="SOL"):
    """Cociente largo/corto de TODAS las cuentas extremo → apostar contra la masa (posicionamiento, no precio)."""
    d = diario(sym)
    z = X.alinear(zrol(X.metricas(sym)["glob_media"], 60), d.index, "1D")
    return dict(d=d, senal=s_(flanco(z < -p["z"]), flanco(z > p["z"])), reglas=DIA(p["K"]), hv=24)


@hip("H70_cuadrante_oi_precio", {"u": [0.03, 0.06], "K": [3, 5]}, rara=True)
def h70(p, sym="SOL"):
    """Sube el precio Y el OI (> u) = dinero nuevo → seguir. Sube el precio y cae el OI = cierre de cortos → apostar en
    contra. Espejo en caídas."""
    d = diario(sym)
    oi = X.alinear(X.metricas(sym)["oi_usd_cierre"], d.index, "1D")
    doi = oi / oi.shift(1) - 1
    r = d["close"] / d["open"] - 1
    larg = ((r > 0.02) & (doi > p["u"])) | ((r < -0.02) & (doi < -p["u"]))
    cort = ((r < -0.02) & (doi > p["u"])) | ((r > 0.02) & (doi < -p["u"]))
    return dict(d=d, senal=s_(larg, cort), reglas=DIA(p["K"]), hv=24)


@hip("H71_agresor_persistente", {"n": [3, 5], "K": [3, 7]}, rara=True)
def h71(p, sym="SOL"):
    """El cociente compra/venta agresora diario lleva n días seguidos > 1 (o < 1) → continuación."""
    d = diario(sym)
    t = X.alinear(X.metricas(sym)["taker_media"], d.index, "1D")
    arr = (t > 1).astype(int).rolling(p["n"]).sum() == p["n"]
    ab = (t < 1).astype(int).rolling(p["n"]).sum() == p["n"]
    return dict(d=d, senal=s_(flanco(arr), flanco(ab)), reglas=DIA(p["K"]), hv=24)


# ═══════════════ flujo agresor por hora ═══════════════

def taker_marco(sym, marco):
    t = X.taker(sym)
    g = t.resample(marco, origin="epoch").agg({"delta": "sum", "volume": "sum", "close": "last"})
    return g


@hip("H72_divergencia_flujo_12h", {"n": [5, 10]}, rara=True)
def h72(p, sym="SOL"):
    """En 12 h: el precio marca mínimo de n velas pero el delta agresor acumulado de n velas es positivo (compran a
    mercado mientras cae: absorción) → largo. Espejo."""
    d = C(sym, "12h")
    t = taker_marco(sym, "12h").reindex(d.index)
    cd = t["delta"].rolling(p["n"]).sum()
    larg = (d["low"] <= d["low"].rolling(p["n"]).min()) & (cd > 0)
    cort = (d["high"] >= d["high"].rolling(p["n"]).max()) & (cd < 0)
    return dict(d=d, senal=s_(flanco(larg), flanco(cort)), reglas=R(sl_atr=2.0, max_velas=6), hv=12)


@hip("H73_estallido_agresor_1h", {"share": [0.62, 0.68], "v": [3.0]}, rara=True)
def h73(p, sym="SOL"):
    """Hora con volumen > v × media de 24 h y ≥ share de compra agresora → seguir 24 h. Espejo en venta."""
    d = C(sym, "1h")
    t = X.taker(sym).reindex(d.index)
    sh = t["taker_buy_base"] / t["volume"]
    gran = t["volume"] > p["v"] * t["volume"].rolling(24).mean().shift(1)
    return dict(d=d, senal=s_(gran & (sh >= p["share"]), gran & (sh <= 1 - p["share"])), reglas=R(sl_atr=3.0, max_velas=24), hv=1)


# ═══════════════ volatilidad implícita ═══════════════

def vol_realizada(sym, d, n=7):
    h = C(sym, "1h")
    rv = np.log(h["close"]).diff().rolling(24 * n).std() * np.sqrt(24 * 365) * 100
    return X.alinear_vela(rv, d.index, "1D", "1h")


@hip("H74_prima_de_varianza", {"u": [0.0, 10.0], "K": [5, 10]}, rara=True)
def h74(p, sym="SOL"):
    """DVOL de BTC menos la vol realizada de BTC (7 días). Prima alta (> u): el miedo está caro → largo SOL (cobrar la
    prima de riesgo). Prima negativa: el mercado se mueve más de lo que se pagó → corto."""
    d = diario(sym)
    iv = X.alinear(X.diario_externo("dvol_btc"), d.index, "1D")
    vrp = iv - vol_realizada("BTC", d)
    return dict(d=d, senal=s_(flanco(vrp > p["u"] + 15), flanco(vrp < -p["u"])), reglas=DIA(p["K"]), hv=24)


@hip("H75_salto_de_dvol", {"x": [0.10, 0.20], "lado": [1, -1]}, rara=True)
def h75(p, sym="SOL"):
    """DVOL de BTC sube > x en un día (pánico en opciones) → largo SOL 3 días (lado=1) o corto (lado=-1)."""
    d = diario(sym)
    iv = X.alinear(X.diario_externo("dvol_btc"), d.index, "1D")
    sal = iv / iv.shift(1) - 1 > p["x"]
    return dict(d=d, senal=(sal.fillna(False).astype(int) * p["lado"]).to_numpy(), reglas=DIA(3), hv=24)


@hip("H76_tras_vencimiento_mensual", {"m": [0.5, 1.0]}, rara=True)
def h76(p, sym="SOL"):
    """El último viernes del mes vencen las opciones (08:00 UTC, Deribit). Rango jueves 08:00 → viernes 08:00
    (fijado por el pin). Ruptura de ese rango ± m ATR hasta el domingo → seguir hasta el cierre del lunes."""
    d = C(sym, "4h")
    idx = d.index
    ult_vie = (idx.dayofweek == 4) & ((idx + pd.Timedelta("7D")).month != idx.month)
    a = M.atr(d)
    sen = np.zeros(len(d))
    sal = np.zeros(len(d), bool)
    for i in np.where(ult_vie & (idx.hour == 8))[0]:
        ini = i - 6
        if ini < 0:
            continue
        hi, lo = d["high"].iloc[ini:i].max(), d["low"].iloc[ini:i].min()
        for j in range(i, min(i + 15, len(d))):              # hasta el domingo
            c = d["close"].iloc[j]
            if c > hi + p["m"] * a.iloc[j]:
                sen[j] = 1
                break
            if c < lo - p["m"] * a.iloc[j]:
                sen[j] = -1
                break
        fin = min(i + 18, len(d) - 1)                         # cierre del lunes
        sal[fin] = True
    return dict(d=d, senal=sen.astype(int), reglas=R(sl_atr=2.0, max_velas=18, salida_senal=True), salida=sal, hv=4)


# ═══════════════ bolsa y macro ═══════════════

@hip("H77_dia_de_panico_en_bolsa", {"x": [0.015, 0.025], "lado": [1, -1]}, rara=True)
def h77(p, sym="SOL"):
    """SPY cae > x en el día → SOL al día siguiente: largo (lado=1, rebote de liquidez) o corto (contagio)."""
    d = diario(sym)
    spy = X.bolsa("SPY")
    r = (spy / spy.shift(1) - 1)
    r.index = r.index.normalize()                           # cierre de EE. UU. del mismo día UTC: antes del cierre diario de SOL
    caida = r.reindex(d.index) < -p["x"]
    return dict(d=d, senal=(caida.fillna(False).astype(int) * p["lado"]).to_numpy(), reglas=DIA(3), hv=24)


@hip("H78_curva_vix", {"u": [1.0, 1.05], "K": [5, 10]}, rara=True)
def h78(p, sym="SOL"):
    """Futuros del VIX en backwardation (front/segundo > u) → corto SOL (huida del riesgo). Contango fuerte
    (< 0,9) → largo."""
    d = diario(sym)
    v = X.alinear(X.vix_curva(), d.index, "1D")
    return dict(d=d, senal=s_(flanco(v < 0.9), flanco(v > p["u"])), reglas=DIA(p["K"]), hv=24)


@hip("H79_rotacion_tecnologia_defensivos", {"n": [20, 50], "K": [5, 10]}, rara=True)
def h79(p, sym="SOL"):
    """El cociente XLK/XLU rompe su máximo de n días (apetito por riesgo en bolsa) → largo SOL; mínimo → corto."""
    d = diario(sym)
    r = X.bolsa("XLK") / X.bolsa("XLU")
    hh, ll = r.rolling(p["n"]).max().shift(1), r.rolling(p["n"]).min().shift(1)
    rl = X.alinear((r > hh).astype(float), d.index, "1D") == 1
    rs = X.alinear((r < ll).astype(float), d.index, "1D") == 1
    return dict(d=d, senal=s_(flanco(rl), flanco(rs)), reglas=DIA(p["K"]), hv=24)


@hip("H80_fin_de_semana_sin_bolsa", {"x": [1.0, 1.5]}, rara=True)
def h80(p, sym="SOL"):
    """Movimiento de viernes 20:00 a domingo 20:00 > x ATR (sin bolsa abierta, solo cripto) → seguirlo hasta el martes
    al cierre."""
    d = C(sym, "4h")
    idx = d.index
    a = M.atr(d)
    sen = np.zeros(len(d))
    sal = np.zeros(len(d), bool)
    for i in np.where((idx.dayofweek == 6) & (idx.hour == 16))[0]:   # vela que cierra el domingo 20:00
        j0 = i - 12                                                    # vela que cerró el viernes 20:00
        if j0 < 0:
            continue
        mov = d["close"].iloc[i] - d["close"].iloc[j0]
        if abs(mov) > p["x"] * a.iloc[j0]:
            sen[i] = np.sign(mov)
            sal[min(i + 13, len(d) - 1)] = True
    return dict(d=d, senal=sen.astype(int), reglas=R(sl_atr=2.0, max_velas=13, salida_senal=True), salida=sal, hv=4)


# ═══════════════ estadística de la distribución ═══════════════

@hip("H81_asimetria_realizada", {"q": [0.5, 1.0], "K": [3, 7]}, rara=True)
def h81(p, sym="SOL"):
    """Asimetría de los rendimientos de 1 h en 7 días muy negativa (caídas bruscas) → largo (prima por asimetría);
    muy positiva (subidas de lotería) → corto."""
    d = diario(sym)
    h = C(sym, "1h")
    sk = np.log(h["close"]).diff().rolling(168).skew()
    s = X.alinear_vela(sk, d.index, "1D", "1h")
    return dict(d=d, senal=s_(flanco(s < -p["q"]), flanco(s > p["q"])), reglas=DIA(p["K"]), hv=24)


@hip("H82_salto_bipotencia", {"k": [4.0, 6.0], "K": [12, 24]}, rara=True)
def h82(p, sym="SOL"):
    """Rendimiento de 1 h > k × la volatilidad de bipotencia (robusta a saltos) de 3 días = salto genuino → seguirlo."""
    d = C(sym, "1h")
    r = np.log(d["close"]).diff()
    bv = (np.pi / 2 * (r.abs() * r.abs().shift(1)).rolling(72).mean().shift(1)) ** 0.5
    salto = r.abs() > p["k"] * bv
    return dict(d=d, senal=s_(salto & (r > 0), salto & (r < 0)), reglas=R(sl_atr=3.0, max_velas=p["K"]), hv=1)


@hip("H83_volumen_arriba_contra_abajo", {"n": [36, 72], "u": [0.6, 0.65]}, rara=True)
def h83(p, sym="SOL"):
    """Parte del volumen de n horas que ocurre en velas verdes > u → continuación al alza 3 días; < 1 − u → baja."""
    d = diario(sym)
    h = C(sym, "1h")
    va = (h["volume"] * (h["close"] > h["open"])).rolling(p["n"]).sum() / h["volume"].rolling(p["n"]).sum()
    x = X.alinear_vela(va, d.index, "1D", "1h")
    return dict(d=d, senal=s_(flanco(x > p["u"]), flanco(x < 1 - p["u"])), reglas=DIA(3), hv=24)


@hip("H84_volumen_raro_para_la_hora", {"z": [3.0, 4.0], "K": [12]}, rara=True)
def h84(p, sym="SOL"):
    """Volumen de una hora z > z frente a ESA MISMA hora de los 30 días anteriores (flujo informado fuera de su
    horario) → seguir la dirección de la vela 12 h."""
    d = C(sym, "1h")
    lv = np.log(d["volume"].replace(0, np.nan))
    g = lv.groupby(d.index.hour)
    mu = g.transform(lambda x: x.rolling(30, min_periods=10).mean().shift(1))
    sd = g.transform(lambda x: x.rolling(30, min_periods=10).std().shift(1))
    z = (lv - mu) / sd
    cu = d["close"] - d["open"]
    return dict(d=d, senal=s_((z > p["z"]) & (cu > 0), (z > p["z"]) & (cu < 0)), reglas=R(sl_atr=3.0, max_velas=p["K"]), hv=1)


# ═══════════════ par cubierto SOL–BTC ═══════════════

def spread_sol_btc(sym="SOL", ref="BTC", n_beta=30):
    if sym == ref:
        raise ValueError("la referencia no puede ser la propia moneda")
    a = C(sym, "1d")["close"]
    b = C(ref, "1d")["close"].reindex(a.index).ffill()
    ra, rb = np.log(a).diff(), np.log(b).diff()
    beta = (ra.rolling(n_beta).cov(rb) / rb.rolling(n_beta).var()).shift(1).clip(0.3, 3)
    res = (ra - beta * rb).fillna(0)
    precio = 100 * np.exp(res.cumsum())
    # Solo hay cierres diarios: open = high = low = close. Así el stop se ejecuta AL CIERRE (no al nivel del stop) y la
    # entrada es al cierre del día siguiente a la señal (corrección conservadora del 14-dic tras el test).
    d = pd.DataFrame({"open": precio, "high": precio, "low": precio, "close": precio, "volume": 1.0}).dropna()
    return d, beta.reindex(d.index)


@hip("H85_residuo_sol_btc_vuelve", {"n": [5, 10], "z": [1.5, 2.0]}, rara=True)
def h85(p, sym="SOL"):
    """Rendimiento propio de SOL (quitada la beta con BTC) se aleja z desviaciones en n días → posición cubierta
    (SOL contra beta·BTC) apostando a que el residuo vuelve. Costes de dos patas."""
    d, beta = spread_sol_btc(sym)
    mov = np.log(d["close"]).diff(p["n"])
    z = mov / np.log(d["close"]).diff().rolling(90).std() / np.sqrt(p["n"])
    return dict(d=d, senal=s_(flanco(z < -p["z"]), flanco(z > p["z"])), reglas=R(sl_atr=2.0, max_velas=p["n"]), hv=24,
                coste_mult=float(1 + beta.median()))


@hip("H86_residuo_sol_btc_sigue", {"n": [10, 20], "z": [1.0, 1.5]}, rara=True)
def h86(p, sym="SOL"):
    """Lo contrario de H85: momento del residuo (SOL gana por méritos propios) → seguirlo con la cobertura."""
    d, beta = spread_sol_btc(sym)
    mov = np.log(d["close"]).diff(p["n"])
    z = mov / np.log(d["close"]).diff().rolling(90).std() / np.sqrt(p["n"])
    return dict(d=d, senal=s_(flanco(z > p["z"]), flanco(z < -p["z"])), reglas=R(sl_atr=2.0, max_velas=p["n"]), hv=24,
                coste_mult=float(1 + beta.median()))


# ═══════════════ modelo lineal reentrenado (sin parámetros afinados) ═══════════════

def rasgos_4h(sym="SOL"):
    d = C(sym, "4h")
    c = d["close"]
    lr = np.log(c).diff()
    a = M.atr(d) / c
    t = X.taker(sym).resample("4h", origin="epoch").agg({"delta": "sum", "volume": "sum"}).reindex(d.index)
    f = X.alinear(X.funding(sym), d.index, "4h")
    b = C("BTC", "4h")["close"].reindex(d.index).ffill()
    df = pd.DataFrame({
        "r1": lr, "r6": lr.rolling(6).sum(), "r42": lr.rolling(42).sum(), "r180": lr.rolling(180).sum(),
        "atr": a, "atr_rel": a / a.rolling(180).mean(), "flujo": t["delta"] / t["volume"], "flujo6": (t["delta"].rolling(6).sum() / t["volume"].rolling(6).sum()),
        "funding": f * 1000, "btc6": np.log(b).diff(6), "sol_btc42": np.log(c / b).diff(42),
        "pos_rango": (c - d["low"].rolling(42).min()) / (d["high"].rolling(42).max() - d["low"].rolling(42).min()),
        "hora_sin": np.sin(2 * np.pi * d.index.hour / 24), "hora_cos": np.cos(2 * np.pi * d.index.hour / 24),
        "finde": (d.index.dayofweek >= 5).astype(float)}, index=d.index)
    obj = np.log(c.shift(-6) / c)                            # rendimiento de las 6 velas siguientes (solo para entrenar)
    return d, df, obj


@hip("H87_modelo_lineal_reentrenado", {"umbral": [0.55, 0.6]}, rara=True)
def h87(p, sym="SOL"):
    """Regresión logística sobre 15 rasgos (rendimientos, volatilidad, flujo agresor, funding, BTC, hora…) que predice
    si las 6 velas de 4 h siguientes suben. Se reentrena cada 6 meses SOLO con muestras cuyo resultado ya se conoce.
    Hiperparámetros fijos (C=0,1); solo se elige el umbral de probabilidad."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    d, Xf, y = rasgos_4h(sym)
    prob = pd.Series(np.nan, d.index)
    fechas = pd.date_range("2021-06-01", d.index[-1] + pd.Timedelta("1D"), freq="6MS")
    for k in range(len(fechas) - 1):
        t0, t1 = fechas[k], fechas[k + 1]
        ent = (Xf.index < t0 - pd.Timedelta("24h")) & Xf.notna().all(axis=1) & y.notna()
        pre = (Xf.index >= t0) & (Xf.index < t1) & Xf.notna().all(axis=1)
        if ent.sum() < 500 or pre.sum() == 0:
            continue
        sc = StandardScaler().fit(Xf[ent])
        mdl = LogisticRegression(C=0.1, max_iter=500).fit(sc.transform(Xf[ent]), (y[ent] > 0).astype(int))
        prob[pre] = mdl.predict_proba(sc.transform(Xf[pre]))[:, 1]
    return dict(d=d, senal=s_(cruce_arriba(prob, pd.Series(p["umbral"], d.index)), cruce_arriba(1 - prob, pd.Series(p["umbral"], d.index))),
                reglas=R(sl_atr=2.0, max_velas=6), hv=4)


@hip("H88_arboles_reentrenados", {"umbral": [0.55, 0.6]}, rara=True)
def h88(p, sym="SOL"):
    """Igual que H87 pero con árboles potenciados (HistGradientBoosting, profundidad 3, 200 iteraciones, fijos)."""
    from sklearn.ensemble import HistGradientBoostingClassifier
    d, Xf, y = rasgos_4h(sym)
    prob = pd.Series(np.nan, d.index)
    fechas = pd.date_range("2021-06-01", d.index[-1] + pd.Timedelta("1D"), freq="6MS")
    for k in range(len(fechas) - 1):
        t0, t1 = fechas[k], fechas[k + 1]
        ent = (Xf.index < t0 - pd.Timedelta("24h")) & y.notna()
        pre = (Xf.index >= t0) & (Xf.index < t1)
        if ent.sum() < 500 or pre.sum() == 0:
            continue
        mdl = HistGradientBoostingClassifier(max_depth=3, max_iter=200, learning_rate=0.05, random_state=0)
        mdl.fit(Xf[ent], (y[ent] > 0).astype(int))
        prob[pre] = mdl.predict_proba(Xf[pre])[:, 1]
    return dict(d=d, senal=s_(cruce_arriba(prob, pd.Series(p["umbral"], d.index)), cruce_arriba(1 - prob, pd.Series(p["umbral"], d.index))),
                reglas=R(sl_atr=2.0, max_velas=6), hv=4)


# ═══════════════ calendario ═══════════════

@hip("H89_bloque_horario_aprendido", {"ventana": [180, 365]}, rara=True)
def h89(p, sym="SOL"):
    """Cada día, el bloque de 8 h (00-08, 08-16, 16-24 UTC) con mejor rendimiento medio en los `ventana` días
    ANTERIORES; se va largo en ese bloque si su media es positiva y corto en el peor si es negativa."""
    d = C(sym, "8h")
    r = np.log(d["close"] / d["open"])
    bloque = d.index.hour // 8
    sen = np.zeros(len(d))
    for b in range(3):
        m = r.where(bloque == b).rolling(3 * p["ventana"], min_periods=90).mean().shift(1).ffill()
        otros = [r.where(bloque == o).rolling(3 * p["ventana"], min_periods=90).mean().shift(1).ffill() for o in range(3) if o != b]
        mejor = (m > otros[0]) & (m > otros[1]) & (m > 0)
        peor = (m < otros[0]) & (m < otros[1]) & (m < 0)
        # la señal se da al cierre de la vela ANTERIOR al bloque b, para entrar a su apertura
        sig = ((mejor.astype(int) - peor.astype(int)).shift(-1)).where(pd.Series((bloque + 1) % 3 == b, d.index), 0)
        sen += sig.fillna(0).to_numpy()
    return dict(d=d, senal=sen.astype(int), reglas=R(sl_atr=2.0, max_velas=1), hv=8)


@hip("H90_cambio_de_mes", {"pre": [1, 2], "post": [3, 5]}, rara=True)
def h90(p, sym="SOL"):
    """Largo desde `pre` días antes del fin de mes hasta `post` días del mes siguiente (flujos de reequilibrio)."""
    d = diario(sym)
    idx = d.index
    fin_mes = (idx + pd.Timedelta(days=p["pre"])).month != idx.month
    entra = fin_mes & ~pd.Series(fin_mes, idx).shift(1).fillna(False).to_numpy()
    sen = np.where(entra, 1, 0)
    return dict(d=d, senal=sen, reglas=DIA(p["pre"] + p["post"]), hv=24)


# ═══════════════ ronda 4: inversas y mezclas de lo que salió en el panel ═══════════════

def asimetria(sym, d, n=168):
    h = C(sym, "1h")
    return X.alinear_vela(np.log(h["close"]).diff().rolling(n).skew(), d.index, "1D", "1h")


@hip("H91_inversa_asimetria_loteria", {"q": [0.5, 1.0], "K": [3, 7]}, rara=True)
def h91(p, sym="SOL"):
    """Inversa de H81 (que perdió en 32 de 34 monedas): asimetría positiva (subidas a saltos) → largo; negativa → corto.
    Lógica: en cripto la 'lotería' atrae flujo minorista que sigue empujando; las caídas a saltos son liquidaciones en
    cadena que siguen."""
    d = diario(sym)
    s = asimetria(sym, d)
    return dict(d=d, senal=s_(flanco(s > p["q"]), flanco(s < -p["q"])), reglas=DIA(p["K"]), hv=24)


@hip("H92_asimetria_y_volumen_verde", {"q": [0.5, 1.0], "u": [0.55, 0.6]}, rara=True)
def h92(p, sym="SOL"):
    """H91 + H83: asimetría positiva Y la mayoría del volumen de 3 días en velas verdes → largo 3 días; espejo."""
    d = diario(sym)
    s = asimetria(sym, d)
    h = C(sym, "1h")
    va = X.alinear_vela((h["volume"] * (h["close"] > h["open"])).rolling(72).sum() / h["volume"].rolling(72).sum(), d.index, "1D", "1h")
    return dict(d=d, senal=s_(flanco((s > p["q"]) & (va > p["u"])), flanco((s < -p["q"]) & (va < 1 - p["u"]))), reglas=DIA(3), hv=24)


@hip("H93_asimetria_4h_30dias", {"q": [0.5, 1.0], "K": [3, 7]}, rara=True)
def h93(p, sym="SOL"):
    """Como H91 pero con rendimientos de 4 h en 30 días (asimetría lenta)."""
    d = diario(sym)
    q = C(sym, "4h")
    s = X.alinear_vela(np.log(q["close"]).diff().rolling(180).skew(), d.index, "1D", "4h")
    return dict(d=d, senal=s_(flanco(s > p["q"]), flanco(s < -p["q"])), reglas=DIA(p["K"]), hv=24)


@hip("H94_volumen_verde_4h", {"n": [18, 36], "u": [0.6, 0.65]}, rara=True)
def h94(p, sym="SOL"):
    """H83 ejecutada en 4 h (más operaciones, misma idea): parte del volumen de n velas de 1 h en velas verdes."""
    d = C(sym, "4h")
    h = C(sym, "1h")
    va = (h["volume"] * (h["close"] > h["open"])).rolling(p["n"]).sum() / h["volume"].rolling(p["n"]).sum()
    x = X.alinear_vela(va, d.index, "4h", "1h")
    return dict(d=d, senal=s_(flanco(x > p["u"]), flanco(x < 1 - p["u"])), reglas=R(sl_atr=2.0, max_velas=18), hv=4)


@hip("H95_masa_extrema_con_asimetria", {"z": [1.0, 1.5]}, rara=True)
def h95(p, sym="SOL"):
    """H69 (contra la masa) solo cuando la asimetría la acompaña: masa muy corta Y asimetría positiva → largo."""
    d = diario(sym)
    z = X.alinear(zrol(X.metricas(sym)["glob_media"], 60), d.index, "1D")
    s = asimetria(sym, d)
    return dict(d=d, senal=s_(flanco((z < -p["z"]) & (s > 0)), flanco((z > p["z"]) & (s < 0))), reglas=DIA(7), hv=24)


def spread_1h(sym="SOL", ref="BTC", n_beta=30):
    """Par cubierto con cierres de 1 h (open=high=low=close: stop al cierre de la hora, entrada 1 h después de la
    señal). La beta se estima con rendimientos diarios de los n_beta días anteriores."""
    if sym == ref:
        raise ValueError("la referencia no puede ser la propia moneda")
    a = C(sym, "1h")["close"]
    b = C(ref, "1h")["close"].reindex(a.index).ffill()
    ad, bd = a.resample("1D").last(), b.resample("1D").last()
    rad, rbd = np.log(ad).diff(), np.log(bd).diff()
    beta_d = (rad.rolling(n_beta).cov(rbd) / rbd.rolling(n_beta).var()).clip(0.3, 3)
    beta_d.index = beta_d.index + pd.Timedelta("1D")        # se conoce al acabar el día
    beta = X.alinear(beta_d, a.index, "0h").ffill()
    res = (np.log(a).diff() - beta * np.log(b).diff()).fillna(0)
    precio = 100 * np.exp(res.cumsum())
    d = pd.DataFrame({"open": precio, "high": precio, "low": precio, "close": precio, "volume": 1.0})
    return d.dropna(), beta


@hip("H96_residuo_vuelve_par_1h", {"n": [5, 10], "z": [1.5, 2.0]}, rara=True)
def h96(p, sym="SOL"):
    """H85 con vigilancia horaria: señal una vez al día (cierre de las 00 UTC) por el residuo de n días frente a BTC;
    stop de unos 2 ATR diarios (≈ 10 ATR de 1 h), salida a los n días."""
    d, beta = spread_1h(sym)
    lc = np.log(d["close"])
    mov = lc - lc.shift(24 * p["n"])
    vol_d = lc.diff(24).rolling(24 * 90).std()
    z = mov / vol_d / np.sqrt(p["n"])
    diaria = pd.Series(d.index.hour == 23, d.index)          # la vela de las 23 cierra a las 00 UTC
    return dict(d=d, senal=s_(diaria & (z < -p["z"]), diaria & (z > p["z"])), reglas=R(sl_atr=10.0, max_velas=24 * p["n"]),
                hv=1, coste_mult=float(1 + beta.median()))
