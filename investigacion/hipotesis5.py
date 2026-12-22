#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ronda 5 (H97–H118): ideas nuevas para el panel, con la reserva fresca (27-ago → 13-dic-2026) sin tocar."""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

import datos_extra as X
import motor_sol as M
import hipotesis as HP
from hipotesis import C, R, hip, s_
from hipotesis3 import DIA, diario, flanco


def h1(sym):
    return C(sym, "1h")


@hip("H97_eeuu_gana_peso_en_volumen", {"x": [1.2, 1.4], "K": [3, 7]}, rara=True)
def h97(p, sym="SOL"):
    """La parte del volumen diario hecha en horario de EE. UU. (13-21 UTC) en 5 días supera x veces su media de 60 días
    → entra dinero institucional; se sigue la dirección de esos 5 días."""
    d = diario(sym)
    h = h1(sym)
    us = h["volume"].where((h.index.hour >= 13) & (h.index.hour < 21), 0)
    s5 = us.rolling(120).sum() / h["volume"].rolling(120).sum()
    s60 = us.rolling(1440).sum() / h["volume"].rolling(1440).sum()
    x = X.alinear_vela(s5 / s60, d.index, "1D", "1h")
    r5 = d["close"] / d["close"].shift(5) - 1
    return dict(d=d, senal=s_(flanco((x > p["x"]) & (r5 > 0)), flanco((x > p["x"]) & (r5 < 0))), reglas=DIA(p["K"]), hv=24)


@lru_cache(None)
def mercado_atr_pct(corte):
    """Mediana entre monedas del percentil (365 días) del ATR % diario."""
    import panel
    cols = {}
    for s in panel.monedas():
        d = C(s, "1d")
        ap = M.atr(d) / d["close"]
        cols[s] = ap.rolling(365, min_periods=120).rank(pct=True)
    return pd.DataFrame(cols).median(axis=1)


@hip("H99_mercado_dormido_y_lider", {"q": [0.2, 0.3], "n": [10, 20]}, rara=True)
def h99(p, sym="SOL"):
    """Cuando TODO el mercado está comprimido (mediana del percentil de volatilidad < q), la moneda que rompe su máximo
    de n días y además va mejor que BTC en 30 días → largo; espejo. La compresión colectiva precede a la expansión."""
    d = diario(sym)
    m = mercado_atr_pct(str(HP.CORTE)).reindex(d.index)
    b = C("BTC", "1d")["close"].reindex(d.index).ffill()
    rel = np.log(d["close"] / d["close"].shift(30)) - np.log(b / b.shift(30))
    hh, ll = d["high"].rolling(p["n"]).max().shift(1), d["low"].rolling(p["n"]).min().shift(1)
    comp = m < p["q"]
    return dict(d=d, senal=s_(comp & (d["close"] > hh) & (rel > 0), comp & (d["close"] < ll) & (rel < 0)), reglas=DIA(10), hv=24)


def redondos(c):
    k = np.floor(np.log10(c))
    base = 10 ** k
    niveles = np.stack([base, 2 * base, 5 * base, 10 * base], axis=1)
    return niveles


@hip("H103_cruce_de_numero_redondo", {"K": [3, 5, 10]}, rara=True)
def h103(p, sym="SOL"):
    """El cierre diario cruza un número redondo (1, 2, 5 × 10^k) que el día anterior no había cruzado → seguir.
    Los redondos acumulan órdenes; cruzarlos dispara stops y atención."""
    d = diario(sym)
    c = d["close"].to_numpy()
    sen = np.zeros(len(d))
    for i in range(1, len(c)):
        for lv in redondos(np.array([min(c[i], c[i - 1])]))[0]:
            if c[i - 1] < lv <= c[i]:
                sen[i] = 1
            elif c[i - 1] >= lv > c[i]:
                sen[i] = -1
    return dict(d=d, senal=sen.astype(int), reglas=DIA(p["K"]), hv=24)


@hip("H106_fin_de_semana_con_volumen", {"x": [1.3, 1.6]}, rara=True)
def h106(p, sym="SOL"):
    """Volumen del fin de semana > x veces el de los 4 fines de semana anteriores → seguir la dirección del fin de
    semana de lunes a viernes (interés minorista nuevo)."""
    d = diario(sym)
    idx = d.index
    sen = np.zeros(len(d))
    v, c, o = d["volume"].to_numpy(), d["close"].to_numpy(), d["open"].to_numpy()
    for i in np.where(idx.dayofweek == 6)[0]:                 # domingo (su cierre = lunes 00 UTC)
        if i < 35:
            continue
        vf = v[i - 1] + v[i]
        prev = np.mean([v[i - 1 - 7 * k] + v[i - 7 * k] for k in range(1, 5)])
        if vf > p["x"] * prev:
            sen[i] = np.sign(c[i] - o[i - 1])
    return dict(d=d, senal=sen.astype(int), reglas=DIA(5), hv=24)


@hip("H107_despertar", {"q": [0.1, 0.2], "k": [2.5, 3.5]}, rara=True)
def h107(p, sym="SOL"):
    """Moneda dormida (vol de 30 días en el percentil < q del año) que hace un día > k desviaciones → seguir 10 días."""
    d = diario(sym)
    r = np.log(d["close"]).diff()
    sd = r.rolling(30).std().shift(1)
    dorm = (sd.rolling(365, min_periods=120).rank(pct=True) < p["q"])
    return dict(d=d, senal=s_(dorm & (r > p["k"] * sd), dorm & (r < -p["k"] * sd)), reglas=DIA(10), hv=24)


@hip("H108_rechazos_absorbidos", {"m": [2, 3]}, rara=True)
def h108(p, sym="SOL"):
    """≥ m de los últimos 10 días con mecha superior > 50 % del rango cerca (1 ATR) del máximo de 10 días, y hoy cierra
    por encima de ese máximo → la oferta que rechazaba se ha agotado: largo. Espejo con mechas inferiores."""
    d = diario(sym)
    o, h, l, c = d["open"], d["high"], d["low"], d["close"]
    a = M.atr(d)
    rg = (h - l).replace(0, np.nan)
    hh = h.rolling(10).max().shift(1)
    ll = l.rolling(10).min().shift(1)
    rech_arr = (((h - np.maximum(o, c)) / rg > 0.5) & (h > hh.shift(0) - a)).astype(int).shift(1).rolling(10).sum()
    rech_ab = (((np.minimum(o, c) - l) / rg > 0.5) & (l < ll + a)).astype(int).shift(1).rolling(10).sum()
    return dict(d=d, senal=s_((rech_arr >= p["m"]) & (c > hh), (rech_ab >= p["m"]) & (c < ll)), reglas=DIA(7), hv=24)


@hip("H109_movimiento_barato", {"v": [0.7, 0.9], "k": [1.5, 2.0]}, rara=True)
def h109(p, sym="SOL"):
    """Día con |rendimiento| > k desviaciones y volumen < v × media de 30 días: el precio se movió sin resistencia
    (libro vacío) → seguir 5 días."""
    d = diario(sym)
    r = np.log(d["close"]).diff()
    sd = r.rolling(30).std().shift(1)
    poco = d["volume"] < p["v"] * d["volume"].rolling(30).mean().shift(1)
    return dict(d=d, senal=s_(poco & (r > p["k"] * sd), poco & (r < -p["k"] * sd)), reglas=DIA(5), hv=24)


@hip("H112_bolsa_asiatica_a_cripto", {"x": [0.01, 0.015], "lado": [1, -1]}, rara=True)
def h112(p, sym="SOL"):
    """El Nikkei cierra (06:00 UTC) moviéndose > x → cripto de 08:00 a 24:00 en esa dirección (lado=1) o en contra."""
    d = C(sym, "4h")
    n = pd.read_csv(M.DATOS / "data_diario_yf" / "_N225.csv")
    rn = pd.Series(n["close"].astype(float).to_numpy(), pd.to_datetime(n["dt"]))
    rn = rn / rn.shift(1) - 1
    # rendimiento del Nikkei de ESE día (cierra 06:00 UTC); si ese día no hubo sesión, no hay señal
    x = pd.Series(d.index.normalize().map(rn.to_dict()), d.index).astype(float)
    ok = pd.Series(d.index.hour == 4, d.index) & x.notna()   # vela 04-08 UTC: decide a las 08:00, ya con el cierre
    return dict(d=d, senal=s_(ok & (x * p["lado"] > p["x"]), ok & (x * p["lado"] < -p["x"])), reglas=R(sl_atr=2.0, max_velas=4), hv=4)


@hip("H115_rezagado_tras_golpe_btc", {"k": [2.0, 2.5]}, rara=True)
def h115(p, sym="SOL"):
    """BTC se mueve > k desviaciones en el día y la moneda se queda atrás (residuo < −1 desviación de su residuo)
    → alcanza a BTC en 3 días (largo si BTC subió, corto si cayó)."""
    if sym == "BTC":
        raise ValueError("no aplica a BTC")
    d = diario(sym)
    b = C("BTC", "1d")["close"].reindex(d.index).ffill()
    ra, rb = np.log(d["close"]).diff(), np.log(b).diff()
    beta = (ra.rolling(60).cov(rb) / rb.rolling(60).var()).shift(1)
    res = ra - beta * rb
    sres = res.rolling(60).std().shift(1)
    sb = rb.rolling(60).std().shift(1)
    larg = (rb > p["k"] * sb) & (res < -sres)
    cort = (rb < -p["k"] * sb) & (res > sres)
    return dict(d=d, senal=s_(larg, cort), reglas=DIA(3), hv=24)


@lru_cache(None)
def mechas_mercado(corte):
    import panel
    cols = {}
    for s in panel.monedas():
        d = C(s, "1d")
        rg = (d["high"] - d["low"]).replace(0, np.nan)
        cols[s] = ((np.minimum(d["open"], d["close"]) - d["low"]) - (d["high"] - np.maximum(d["open"], d["close"]))) / rg
    return pd.DataFrame(cols).median(axis=1).rolling(5).mean()


@hip("H117_absorcion_de_todo_el_mercado", {"u": [0.1, 0.15]}, rara=True)
def h117(p, sym="SOL"):
    """La mediana de todas las monedas de (mecha inferior − superior)/rango en 5 días > u: el mercado entero absorbe
    ventas → largo 5 días; < −u → corto."""
    d = diario(sym)
    m = mechas_mercado(str(HP.CORTE)).reindex(d.index)
    return dict(d=d, senal=s_(flanco(m > p["u"]), flanco(m < -p["u"])), reglas=DIA(5), hv=24)


@hip("H118_escalera", {"n": [48, 96], "f": [0.6, 0.65]}, rara=True)
def h118(p, sym="SOL"):
    """Más de f de las últimas n horas en verde y sin ninguna hora > 3 desviaciones (subida en escalera, sin saltos)
    → la sigue 5 días; espejo."""
    d = diario(sym)
    h = h1(sym)
    r = np.log(h["close"]).diff()
    sd = r.rolling(24 * 30).std()
    fr = (r > 0).astype(float).rolling(p["n"]).mean()
    sin_salto = (r.abs() > 3 * sd).astype(int).rolling(p["n"]).sum() == 0
    up = X.alinear_vela(((fr > p["f"]) & sin_salto).astype(float), d.index, "1D", "1h") == 1
    dn = X.alinear_vela(((fr < 1 - p["f"]) & sin_salto).astype(float), d.index, "1D", "1h") == 1
    return dict(d=d, senal=s_(flanco(up), flanco(dn)), reglas=DIA(5), hv=24)


@lru_cache(None)
def memoria_rupturas(corte, n=20, horiz=10, ventana=180):
    """Para cada día: media, en todas las monedas, del recorrido (en ATR) a `horiz` días de las rupturas de n días que
    ocurrieron en los `ventana` días anteriores Y cuyo resultado ya se conocía (ruptura ≤ hoy − horiz)."""
    import panel
    ev = []
    for s in panel.monedas():
        d = C(s, "1d")
        c, a = d["close"], M.atr(d)
        r = (c > d["high"].rolling(n).max().shift(1)).astype(int) - (c < d["low"].rolling(n).min().shift(1)).astype(int)
        r = r.where(r != r.shift(1), 0)
        f = r * (c.shift(-horiz) - c) / a
        ev.append(pd.DataFrame({"t": d.index[r != 0], "res": f[r != 0].to_numpy()}))
    e = pd.concat(ev).dropna()
    serie = e.groupby("t")["res"].sum()
    cnt = e.groupby("t")["res"].count()
    idx = pd.date_range(serie.index.min(), serie.index.max(), freq="1D")
    serie, cnt = serie.reindex(idx, fill_value=0), cnt.reindex(idx, fill_value=0)
    m = serie.rolling(ventana).sum() / cnt.rolling(ventana).sum()
    m = m.shift(horiz + 1)          # solo rupturas con el resultado ya conocido al cierre de hoy
    return m


@hip("H119_rupturas_segun_memoria_del_mercado", {"u": [0.0, 0.2], "ventana": [90, 180]}, rara=True)
def h119(p, sym="SOL"):
    """Ruptura de 20 días. Si en el mercado entero las rupturas recientes (ya resueltas) siguieron (> u ATR), se sigue
    la ruptura; si se dieron la vuelta (< −u), se opera en contra; en medio, nada. Aprende el régimen sin mirar al
    futuro."""
    d = diario(sym)
    mem = memoria_rupturas(str(HP.CORTE), ventana=p["ventana"]).reindex(d.index)
    c = d["close"]
    up = c > d["high"].rolling(20).max().shift(1)
    dn = c < d["low"].rolling(20).min().shift(1)
    up, dn = flanco(up), flanco(dn)
    sigue, vuelve = mem > p["u"], mem < -p["u"]
    larg = (up & sigue) | (dn & vuelve)
    cort = (dn & sigue) | (up & vuelve)
    return dict(d=d, senal=s_(larg, cort), reglas=DIA(10), hv=24)
