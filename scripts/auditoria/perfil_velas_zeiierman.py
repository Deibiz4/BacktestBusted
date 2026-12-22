# -*- coding: utf-8 -*-
"""
«Rolling Candle Profile with Buy/Sell Signals» de Zeiierman (TradingView, CC BY-NC-SA 4.0, © Zeiierman), replicado y
probado con el motor de la batería (6-nov-2026; a partir del código público de TradingView).

Cómo funciona el indicador, con sus ajustes por defecto (ancla EMA 21, «Price Pressure», sin velas de marco menor):
  1. Cada vela se reparte en presión compradora y vendedora según cómo cierra: avance desde el cierre anterior (55 %),
     cuerpo (25 %) y sitio del cierre dentro del rango (20 %); pesa 1,45 veces si va en la misma dirección que la vela
     anterior y 0,55 si va en contra. La mecha inferior suma «rechazo comprador» y la superior «rechazo vendedor».
     Cada presión se coloca en un precio: la compra cerca del cierre y el máximo, la venta cerca del cierre y el
     mínimo, el rechazo en el centro de su mecha.
  2. Pasillo: de la EMA 21 al borde del cuerpo de la vela actual (solo si el cuerpo entero queda a un lado de la
     EMA), partido en 12 bandas.
  3. Cada banda suma la presión de las últimas 60 velas que cae cerca de ella (núcleo suave del ancho de una banda)
     con un peso que se reduce a la mitad cada 3 velas. La banda se «colorea» si tiene actividad (>= 8 % de la media
     de 55 velas, escalada) y un desequilibrio claro hacia compra o venta.
  4. BUY: >= 7 de 12 bandas coloreadas, presión compradora del perfil >= 25 % por encima de la vendedora
     (62,5 / 37,5), más bandas compradoras que vendedoras, cierre por encima de la EMA y EMA subiendo; solo la primera
     vela en que se cumple y con 6 velas o más desde el BUY anterior. SELL al revés.
Estrategia (fijada antes de probar): entrar al cierre de la vela de la etiqueta; stop donde el indicador dibuja la
etiqueta (0,12 ATR más allá del mínimo o máximo de las últimas 10 velas, como mucho 1 ATR desde la vela); salida por
la etiqueta contraria o por un cierre al otro lado de la EMA. Variantes: umbrales por defecto (25 %, 7 bandas),
suaves (15 %, 5) y estrictos (40 %, 9); ambos lados o solo largos. Marco principal 4H; 1D y 1H como información.
Control: la misma alineación con la EMA (cuerpo entero por encima de una EMA que sube) sin el perfil de presión.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "auditoria" / "bateria"))
import motor as M  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts" / "utils"))
from supertrend_ai_core import atr_ta, ema_ta  # noqa: E402

if sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

BANDAS = 12
VENTANA = 60
DECAE = 0.5 ** (1.0 / 3)
UMBRALES = {"defecto": (0.25, 7), "suave": (0.15, 5), "estricta": (0.40, 9)}
HUECO = 6


def _tick(c):
    """syminfo.mintick aproximado: 5 cifras significativas, como los precios de Hyperliquid."""
    c = np.where(np.isfinite(c) & (c > 0), c, 1.0)
    return 10.0 ** (np.floor(np.log10(c)) - 4)


def _nucleo(aqui, centro, inv):
    q = 1.0 - np.abs(aqui - centro) * inv
    return np.where(q <= 0.0, 0.0, q * q * (3.0 - 2.0 * q))


def _atras(x, k):
    """x[k] de Pine: el valor de hace k velas (nan si no hay)."""
    if k == 0:
        return x
    out = np.full(len(x), np.nan)
    out[k:] = x[:-k]
    return out


def perfil(o, h, l, c, v=None, n_ancla=21, modo="precio", ancho=0.01, mecha=0.85, brillo=3.0):
    o, h, l, c = (np.asarray(x, dtype=float) for x in (o, h, l, c))
    n = len(c)
    tick = _tick(c)
    es_precio, es_hibrido = modo == "precio", modo == "hibrido"
    vol = np.ones(n) if v is None else np.asarray(v, dtype=float)
    ancla = ema_ta(c, n_ancla)
    # ── presión de cada vela (rama «sin velas de marco menor») ──
    r = np.maximum(h - l, tick)
    c1 = np.r_[np.nan, c[:-1]]
    c2 = np.r_[np.nan, np.nan, c[:-2]]
    direc = np.clip((c - o) / r, -1, 1)
    impulso = np.abs(direc)
    viaje = np.clip((c - np.where(np.isnan(c1), o, c1)) / r, -1.5, 1.5)
    sitio = np.clip((2 * c - h - l) / r, -1, 1)
    resp = np.clip(0.55 * viaje + 0.25 * direc + 0.20 * sitio, -1.5, 1.5)
    fuerza = np.abs(resp)
    previo = np.nan_to_num(c1 - c2)
    seguir = np.where(previo * resp > 0, 1.45, np.where(previo * resp < 0, 0.55, 1.0))
    vv = np.where(np.nan_to_num(vol) > 0, vol, 1.0)
    if es_hibrido:
        vv = vv * (0.65 + fuerza * 0.70)
    flujo = np.clip(0.45 * direc + 0.55 * resp, -1, 1) if es_hibrido else direc
    if es_precio:
        compra = np.maximum(resp, 0) * (1 + fuerza * 1.25) * seguir * 2
        venta = np.maximum(-resp, 0) * (1 + fuerza * 1.25) * seguir * 2
    else:
        compra, venta = vv * (1 + flujo) * 0.5, vv * (1 - flujo) * 0.5
    c_lo, c_hi = np.minimum(o, c), np.maximum(o, c)
    m_lo, m_hi = np.maximum(0, c_lo - l) / r, np.maximum(0, h - c_hi) / r
    rech_c = m_lo * (0.35 + 1.20 * np.maximum(resp, 0)) if es_precio else vv * m_lo
    rech_v = m_hi * (0.35 + 1.20 * np.maximum(-resp, 0)) if es_precio else vv * m_hi
    parado = (1 - np.clip(fuerza, 0, 1)) * 0.20 if es_precio else vv * (1 - impulso)
    hlc3 = (h + l + c) / 3
    if es_precio:
        p_c, p_v = c * 0.70 + h * 0.30, c * 0.70 + l * 0.30
    elif es_hibrido:
        p_c, p_v = hlc3 * 0.75 + h * 0.25, hlc3 * 0.75 + l * 0.25
    else:
        p_c = p_v = hlc3
    total = (compra + venta + rech_c + rech_v + parado) if es_precio else vv
    ctr_c = np.where(compra > 0, p_c, hlc3)
    ctr_v = np.where(venta > 0, p_v, hlc3)
    ctr_rc = np.where(rech_c > 0, (l + c_lo) * 0.5, l)
    ctr_rv = np.where(rech_v > 0, (h + c_hi) * 0.5, h)
    base = ema_ta(total, 55)
    base_nz = np.where(np.isnan(base), total, base)
    escala = np.where(total > 0, np.minimum(1.0, np.maximum(base_nz, 1e-6) * 20.0 / np.where(total > 0, total, 1.0)), 1.0)
    compra, venta, rech_c, rech_v = compra * escala, venta * escala, rech_c * escala, rech_v * escala
    # ── pasillo de la EMA al cuerpo de la vela ──
    borde = np.where(ancla < c_lo, c_lo, np.where(ancla > c_hi, c_hi, np.nan))
    atr = atr_ta(h, l, c, 14)
    listo = ((np.arange(n) >= max(n_ancla + 2, 62)) & np.isfinite(borde) & np.isfinite(atr)
             & (np.abs(np.nan_to_num(borde) - ancla) > 2 * tick))
    dist = np.where(listo, (np.nan_to_num(borde) - ancla) / BANDAS, 0.0)
    vol_base = np.maximum(1e-6, base_nz)
    ancho_b = np.maximum(np.where(np.isnan(h - l), tick, h - l), tick) * ancho
    ancho_m = ancho_b * 0.6
    min_w = np.abs(dist) * (1.15 if es_precio else 1.8)
    min_wm = np.abs(dist) * (1.00 if es_precio else 1.3)
    aqui = ancla[:, None] + dist[:, None] * (np.arange(BANDAS) + 0.5)[None, :]
    f_c, f_v = np.zeros((n, BANDAS)), np.zeros((n, BANDAS))
    edad = 1.0
    with np.errstate(invalid="ignore", divide="ignore"):
        for k in range(VENTANA):
            inv = (1.0 / np.maximum(np.maximum(_atras(ancho_b, k), min_w), tick))[:, None]
            inv_m = (1.0 / np.maximum(np.maximum(_atras(ancho_m, k), min_wm), tick))[:, None]
            f_c += np.nan_to_num(_atras(compra, k))[:, None] * _nucleo(aqui, _atras(ctr_c, k)[:, None], inv) * edad
            f_v += np.nan_to_num(_atras(venta, k))[:, None] * _nucleo(aqui, _atras(ctr_v, k)[:, None], inv) * edad
            f_c += mecha * np.nan_to_num(_atras(rech_c, k))[:, None] * _nucleo(aqui, _atras(ctr_rc, k)[:, None], inv_m) * edad
            f_v += mecha * np.nan_to_num(_atras(rech_v, k))[:, None] * _nucleo(aqui, _atras(ctr_rv, k)[:, None], inv_m) * edad
            edad *= DECAE
        tot = f_c + f_v
        desq = np.where(tot > 0, np.clip((f_c - f_v) / np.where(tot > 0, tot, 1.0) * 3.0, -1, 1), 0.0)
        act = np.clip(tot / (vol_base[:, None] * (0.80 if es_precio else 2.0)), 0, 1)
    if es_precio:
        vis = (act >= 0.08) & (np.abs(desq) >= 0.14)
    else:
        alfa = np.where(act < 0.08, 76, np.round(np.clip(60 - brillo * 21 - 22 * act - 12 * np.abs(desq), 4, 76)))
        vis = alfa < 8
    vis &= listo[:, None] & np.isfinite(tot)
    prof_c = np.where(vis, f_c, 0.0).sum(1)
    prof_v = np.where(vis, f_v, 0.0).sum(1)
    prof_t = prof_c + prof_v
    sesgo = np.where(prof_t > 0, (prof_c - prof_v) / np.where(prof_t > 0, prof_t, 1.0), 0.0)
    return dict(ancla=ancla, sesgo=sesgo, n_vis=vis.sum(1), n_c=(vis & (desq > 0.03)).sum(1),
                n_v=(vis & (desq < -0.03)).sum(1), prof_t=prof_t, listo=listo, atr=atr, tick=tick)


def _primeras(alin, hueco):
    """Primera vela de cada tramo alineado, con hueco mínimo entre señales del mismo lado."""
    out = np.zeros(len(alin), dtype=bool)
    ult = None
    for i in np.flatnonzero(alin & ~np.r_[False, alin[:-1]]):
        if ult is None or i - ult >= hueco:
            out[i] = True
            ult = i
    return out


def senales(pf, c, dom=0.25, bandas=7, hueco=HUECO, sin_perfil=False):
    ancla = pf["ancla"]
    a1 = np.r_[np.nan, ancla[:-1]]
    sube, baja = np.isfinite(a1) & (ancla > a1), np.isfinite(a1) & (ancla < a1)
    if sin_perfil:          # control: solo la alineación con la EMA (vela entera a un lado de una EMA con pendiente)
        alin_c = pf["listo"] & (c > ancla) & sube
        alin_v = pf["listo"] & (c < ancla) & baja
    else:
        hay = (pf["n_vis"] >= bandas) & (pf["prof_t"] > 0)
        s = pf["sesgo"]
        alin_c = hay & (c > ancla) & sube & (s >= dom) & (pf["n_c"] > pf["n_v"])
        alin_v = hay & (c < ancla) & baja & (s <= -dom) & (pf["n_v"] > pf["n_c"])
    return _primeras(alin_c, hueco), _primeras(alin_v, hueco)


def etiquetas(pf, h, l):
    """Altura a la que el indicador dibuja BUY (debajo) y SELL (encima): se usa como stop."""
    atr, tick = pf["atr"], pf["tick"]
    seguro = np.maximum(np.where(np.isnan(atr), h - l, atr), tick)
    pad = np.maximum(seguro * 0.12, tick * 2)
    tope = np.maximum(seguro * 1.0, pad)
    lo10 = pd.Series(l).rolling(10).min().to_numpy()
    hi10 = pd.Series(h).rolling(10).max().to_numpy()
    return np.maximum(lo10 - pad, l - tope), np.minimum(hi10 + pad, h + tope)


_CACHE = {}


def calcular(datos, sym, n_ancla=21, modo="precio"):
    clave = (datos.marco, sym, n_ancla, modo)
    if clave not in _CACHE:
        df = datos.df[sym]
        _CACHE[clave] = perfil(df["open"], df["high"], df["low"], df["close"], df["volume"], n_ancla, modo)
    return _CACHE[clave]


def generar(datos, p):
    sen = M.Senales()
    for sym, df in datos.df.items():
        pf = calcular(datos, sym, p.get("ancla", 21), p.get("modo", "precio"))
        h, l, c, _ = datos.arr[sym]
        compra, venta = senales(pf, c, p.get("dom", 0.25), p.get("bandas", 7), sin_perfil=p.get("sin_perfil", False))
        y_c, y_v = etiquetas(pf, h, l)
        for i in np.flatnonzero(compra | venta):
            if i < 201 or i >= len(c) - 1:
                continue
            d = 1 if compra[i] else -1
            if d == -1 and p["lados"] == "largos":
                continue
            sl_d = c[i] - y_c[i] if d == 1 else y_v[i] - c[i]
            sen.add(df, sym, i, d, c[i], sl_d, prio=abs(float(pf["sesgo"][i])))
        if p["salida"] == "contraria":
            sen.salidas_ind[sym] = (venta, compra)
        else:
            sen.salidas_ind[sym] = (c < pf["ancla"], c > pf["ancla"])
    return sen, M.Salida()


def rejilla(marco):
    rej = {}
    for nombre, (dom, bandas) in UMBRALES.items():
        for salida in ("contraria", "ancla"):
            for lados in ("ambos", "largos"):
                rej[f"{marco} {nombre} salida-{salida} {lados}"] = (marco, dict(dom=dom, bandas=bandas, salida=salida, lados=lados))
    return rej


def main():
    outs = {}
    for marco in ("4H", "1D", "1H"):
        outs[marco] = M.estudiar(f"Rolling Candle Profile (Zeiierman) {marco}", rejilla(marco), generar)
    # control: misma alineación con la EMA, sin perfil de presión (¿añade algo el perfil?)
    rej = {f"4H SIN PERFIL salida-{s} {lados}": ("4H", dict(sin_perfil=True, salida=s, lados=lados))
           for s in ("contraria", "ancla") for lados in ("ambos", "largos")}
    outs["control"] = M.estudiar("Control: alineación con la EMA 21 sin perfil (4H)", rej, generar)
    M.guardar_resultado("perfil_velas_zeiierman", outs)


if __name__ == "__main__":
    main()
