#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ronda 2 (H41–H55): mezclas de lo que funcionó en la ronda 1 y más ideas raras. Mismo formato que hipotesis.py."""
from __future__ import annotations

import numpy as np
import pandas as pd

import barras as B
import motor_sol as M
from hipotesis import C, R, TEND, V, cruce_arriba, donch, hip, s_, vol_pct
import hipotesis as H1


def area_valor(d, W):
    tp_ = ((d["high"] + d["low"] + d["close"]) / 3).to_numpy()
    v = d["volume"].to_numpy()
    vah = np.full(len(d), np.nan)
    val = np.full(len(d), np.nan)
    for i in range(W, len(d)):
        hist, bordes = np.histogram(tp_[i - W:i], bins=24, weights=v[i - W:i])
        orden = np.argsort(hist)[::-1]
        acum, sel = 0.0, []
        for b in orden:
            sel.append(b)
            acum += hist[b]
            if acum >= 0.7 * hist.sum():
                break
        vah[i], val[i] = bordes[max(sel) + 1], bordes[min(sel)]
    return pd.Series(vah, d.index), pd.Series(val, d.index)


def acepta_va(d, W):
    vah, val = area_valor(d, W)
    c = d["close"]
    arr, ab = c > vah, c < val
    return arr & ~arr.shift(1).fillna(False), ab & ~ab.shift(1).fillna(False)


def zcont(d, n=50, k=1.5):
    c = d["close"]
    z = (c - M.sma(c, n)) / c.rolling(n).std()
    return cruce_arriba(z, pd.Series(k, d.index)), cruce_arriba(-z, pd.Series(k, d.index))


def ratio_rompe(d, ref, n):
    e = C(ref, "4h")["close"].reindex(d.index).ffill()
    r = d["close"] / e
    hh, ll = r.rolling(n).max().shift(1), r.rolling(n).min().shift(1)
    return cruce_arriba(r, hh), cruce_arriba(ll, r)


def btc_rompe(d, n, lider="BTC"):
    b = C(lider, "4h").reindex(d.index).ffill()
    return donch(b, n)


def keltner_bool(d, m=2.5):
    c = d["close"]
    mid, a10, e200 = M.ema(c, 20), M.atr(d, 10), M.ema(c, 200)
    return cruce_arriba(c, mid + m * a10) & (c > e200), cruce_arriba(mid - m * a10, c) & (c < e200)


def salida_ema20(d):
    return np.sign(d["close"] - M.ema(d["close"], 20)).to_numpy()


# ── mezclas ──

@hip("H41_lider_btc_y_rotacion", {"n": [20, 40], "v": [1, 3]})
def h41(p, sym="SOL"):
    """BTC rompe (H29) Y el cociente SOL/ETH rompió en las últimas v velas (H20): flujo de entrada a cripto que va a SOL."""
    d = C(sym, "4h")
    bl, bs = btc_rompe(d, p["n"])
    rl, rs = ratio_rompe(d, "ETH", 50)
    rl = rl.astype(int).rolling(p["v"]).sum() > 0
    rs = rs.astype(int).rolling(p["v"]).sum() > 0
    return dict(d=d, senal=s_(bl & rl, bs & rs), reglas=TEND(), hv=4)


@hip("H42_area_valor_salida_ema20", {"W": [42, 84]})
def h42(p, sym="SOL"):
    d = C(sym, "4h")
    l, s = acepta_va(d, p["W"])
    return dict(d=d, senal=s_(l, s), reglas=R(sl_atr=2.0, max_velas=200, salida_senal=True), salida_lado=salida_ema20(d), hv=4)


@hip("H43_zcont_3h", {"n": [20, 50], "k": [1.5, 2.0]})
def h43(p, sym="SOL"):
    d = C(sym, "3h")
    l, s = zcont(d, p["n"], p["k"])
    return dict(d=d, senal=s_(l, s), reglas=TEND(), hv=3)


@hip("H44_lunes_con_trailing", {"b": [0.0, 0.25]}, rara=True)
def h44(p, sym="SOL"):
    spec = H1.h25(p, sym)
    spec["reglas"] = TEND()
    spec.pop("salida")
    return spec


@hip("H45_area_valor_barras_volumen", {"W": [42, 84], "h": [4.0, 8.0]}, rara=True)
def h45(p, sym="SOL"):
    d = V(B.barras_volumen(M.cargar(sym, "15m"), p["h"]))
    l, s = acepta_va(d, p["W"])
    return dict(d=d, senal=s_(l, s), reglas=TEND(), hv=B.horas_media(d))


@hip("H46_votacion_tendencia", {"min_votos": [2, 3], "v": [1, 3]})
def h46(p, sym="SOL"):
    """Entra cuando ≥ min_votos de 4 entradas distintas (Donchian 20, Keltner, z-continuación, área de valor) señalan
    el mismo lado en las últimas v velas."""
    d = C(sym, "4h")
    ent = [donch(d, 20), keltner_bool(d), zcont(d), acepta_va(d, 84)]
    vl = sum(l.astype(int).rolling(p["v"]).max() for l, _ in ent)
    vs = sum(s.astype(int).rolling(p["v"]).max() for _, s in ent)
    larg = (vl >= p["min_votos"]) & (vl.shift(1) < p["min_votos"])
    cort = (vs >= p["min_votos"]) & (vs.shift(1) < p["min_votos"])
    return dict(d=d, senal=s_(larg, cort), reglas=TEND(), hv=4)


@hip("H47_rotacion_diaria_entrada_4h", {"n": [10, 20]}, rara=True)
def h47(p, sym="SOL"):
    """Cociente SOL/ETH diario por encima de su máximo de n días (día anterior completo) + ruptura Donchian 20 en 4 h."""
    d = C(sym, "4h")
    sd, ed = C(sym, "1d")["close"], C("ETH", "1d")["close"]
    r = (sd / ed.reindex(sd.index)).dropna()
    fuerte = (r >= r.rolling(p["n"]).max()).shift(1)
    debil = (r <= r.rolling(p["n"]).min()).shift(1)
    fuerte = fuerte.reindex(d.index, method="ffill").fillna(False).astype(bool)
    debil = debil.reindex(d.index, method="ffill").fillna(False).astype(bool)
    l, s = donch(d, 20)
    return dict(d=d, senal=s_(l & fuerte, s & debil), reglas=TEND(), hv=4)


@hip("H48_btc_rompe_sol_retrocede", {"n": [20, 40], "k": [1.0, 2.0]}, rara=True)
def h48(p, sym="SOL"):
    """BTC rompió en las últimas 6 velas y SOL retrocede k ATR desde su máximo reciente: entrada a mejor precio."""
    d = C(sym, "4h")
    bl, bs = btc_rompe(d, p["n"])
    a = M.atr(d)
    rec_l = bl.astype(int).rolling(6).max() > 0
    rec_s = bs.astype(int).rolling(6).max() > 0
    larg = rec_l & (d["close"] < d["high"].rolling(6).max() - p["k"] * a)
    cort = rec_s & (d["close"] > d["low"].rolling(6).min() + p["k"] * a)
    larg = larg & ~larg.shift(1).fillna(False)
    cort = cort & ~cort.shift(1).fillna(False)
    return dict(d=d, senal=s_(larg, cort), reglas=TEND(), hv=4)


@hip("H49_extremo_diario_trailing", {"q": [0.2, 0.3]}, rara=True)
def h49(p, sym="SOL"):
    spec = H1.h37({"K": 5, "q": p["q"]}, sym)
    spec["reglas"] = R(sl_atr=2.0, trail_atr=3.0, max_velas=30)
    return spec


@hip("H50_area_valor_barras_rango", {"pct": [3.0, 5.0], "W": [42, 84]}, rara=True)
def h50(p, sym="SOL"):
    d = V(B.barras_rango(M.cargar(sym, "15m"), p["pct"]))
    l, s = acepta_va(d, p["W"])
    return dict(d=d, senal=s_(l, s), reglas=TEND(), hv=B.horas_media(d))


@hip("H51_apertura_semanal_y_ruptura", {"n": [20, 40]}, rara=True)
def h51(p, sym="SOL"):
    """Ruptura Donchian 4 h solo a favor de la apertura semanal (precio por encima de la apertura del lunes 00 UTC)."""
    d = C(sym, "4h")
    semana = (d.index - pd.to_timedelta(d.index.dayofweek, unit="D")).normalize()
    ap = d["open"].groupby(semana).transform("first")
    l, s = donch(d, p["n"])
    return dict(d=d, senal=s_(l & (d["close"] > ap), s & (d["close"] < ap)), reglas=TEND(), hv=4)


@hip("H52_vacio_de_liquidez", {"v": [0.5, 0.7], "x": [1.5, 2.0]}, rara=True)
def h52(p, sym="SOL"):
    """Vela 4 h grande (cuerpo > x ATR) con volumen BAJO (< v × media de 30 velas): el precio se movió sin oposición
    (vacío de liquidez), así que se sigue."""
    d = C(sym, "4h")
    a = M.atr(d).shift(1)
    cuerpo = d["close"] - d["open"]
    poco = d["volume"] < p["v"] * d["volume"].rolling(30).mean().shift(1)
    return dict(d=d, senal=s_(poco & (cuerpo > p["x"] * a), poco & (cuerpo < -p["x"] * a)), reglas=TEND(), hv=4)


@hip("H53_keltner3h_parcial", {"x": [1.0, 1.5], "tr": [3.0, 4.0]})
def h53(p, sym="SOL"):
    spec = H1.h06({"m": 2.0, "a": 100}, sym)
    spec["reglas"] = R(sl_atr=2.0, trail_atr=p["tr"], max_velas=200, parcial_r=p["x"])
    return spec


@hip("H54_zcont_sesion_asiatica", {"n": [20, 50], "k": [1.5, 2.0]}, rara=True)
def h54(p, sym="SOL"):
    d = C(sym, "4h")
    l, s = zcont(d, p["n"], p["k"])
    asia = pd.Series(d.index.hour.isin([0, 4]), d.index)
    return dict(d=d, senal=s_(l & asia, s & asia), reglas=TEND(), hv=4)


@hip("H55_solo_largos_tendencia", {"base": ["zcont", "va", "ratio"]})
def h55(p, sym="SOL"):
    """F7: las mejores entradas, solo largos (¿los cortos restan?)."""
    d = C(sym, "4h")
    l, _ = {"zcont": lambda: zcont(d), "va": lambda: acepta_va(d, 84), "ratio": lambda: ratio_rompe(d, "ETH", 50)}[p["base"]]()
    return dict(d=d, senal=s_(l, pd.Series(False, d.index)), reglas=TEND(), hv=4)
