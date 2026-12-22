#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LRL Map [Herman] (TradingView, código cerrado), reconstruido desde la descripción del autor y probado con el método de la
batería (7-nov-2026: «en BTC 4H saca buenos resultados»).

Descripción del autor (resumen): busca una línea de liquidez (LRL): >= 3 mínimos (o máximos) de swing confirmados en
una misma recta, sin que el precio la cruce. Esa línea es el imán y el sesgo (LRL por debajo -> cortos; por encima ->
largos; si hay dos, la de más toques). Después vigila el FVG invertido (iFVG) del marco superior más alto en la
dirección del sesgo y entra en el primer retest de su punto medio (CE). Stop: más allá del extremo del tramo entre el
gap y su inversión. Objetivo: 1 R. Filtros: stop mínimo, stop máximo en ATR y «LRL más allá del objetivo». Cada zona se
usa una vez. En la vela de entrada solo cuenta el stop; si una vela toca stop y objetivo, pérdida.

Adaptación a cripto, fijada ANTES de ejecutar (lo que el autor no publica o no aplica):
  - Gráfico 4H; marcos superiores 8H, 12H y 1D, construidos con las propias velas de 4 h (como hace el indicador).
  - Pivotes de L=R velas; se guardan los últimos 12 swings por lado; toques >= 3 con separación >= 5 velas; línea
    retirada si una mecha la cruza más de la tolerancia o tras 300 velas sin toque.
  - Inversión de un FVG: cierre del marco superior más allá del gap. Zona viva hasta usarla, hasta que un cierre del
    marco superior la atraviese de nuevo o 300 velas.
  - Stop mínimo 0,3 ATR (en vez de «15 puntos», que es de futuros de índices) y máximo 3 ATR. Sin ventana de sesión.
  - Rejilla (8): pivotes 3 o 5 · tolerancia 0,1 o 0,25 ATR · objetivo 1 R o 2 R. Tope de 120 velas.
  - Cartera, costes (0,05 %/lado + funding), tramos, azar (20) y listón: los de motor.py. Se estudia con las 32 monedas
    y, aparte, solo con BTC.

    python scripts/auditoria/bateria/lrl_map.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor as M  # noqa: E402
from motor import Salida, Senales  # noqa: E402

N_SWINGS, MIN_TOQUES, SEP, CADUCA = 12, 3, 5, 300
MARCOS = [("8h", 2), ("12h", 3), ("1D", 6)]       # (regla de pandas, rango: mayor = más alto)
STOP_MIN, STOP_MAX, TOPE = 0.3, 3.0, 120


def pivotes(x, L, alto):
    n = len(x)
    out = np.zeros(n, bool)
    for i in range(L, n - L):
        v = x[i - L:i + L + 1]
        out[i] = (x[i] == v.max()) if alto else (x[i] == v.min())
    return out


def mejor_linea(sw, h, l, atr, j, tol, soporte):
    """sw: lista de (indice, precio) de los últimos swings de un lado. Devuelve (pendiente, i0, p0, toques, ultimo_toque)
    de la recta con más toques válida en la vela j, o None."""
    mejor = None
    for a in range(len(sw)):
        for b in range(a + 1, len(sw)):
            (i1, p1), (i2, p2) = sw[a], sw[b]
            if i2 - i1 < SEP:
                continue
            m = (p2 - p1) / (i2 - i1)
            res = [(i, p - (p1 + m * (i - i1))) for i, p in sw]
            toques = [(i, r) for i, r in res if abs(r) <= tol * atr[i]]
            # separación mínima entre toques
            idx = sorted(i for i, _ in toques)
            sel = [idx[0]] if idx else []
            for i in idx[1:]:
                if i - sel[-1] >= SEP:
                    sel.append(i)
            if len(sel) < MIN_TOQUES:
                continue
            # desplazar al toque más extremo
            rt = [r for i, r in toques if i in sel]
            off = min(rt) if soporte else max(rt)
            p1s = p1 + off
            # ningún swing del mismo lado rompe la línea tras el primer toque
            if any((r - off < -tol * atr[i]) if soporte else (r - off > tol * atr[i]) for i, r in res if i > sel[0]):
                continue
            # ninguna vela la cruza más de la tolerancia desde el primer toque hasta j
            k = np.arange(sel[0], j + 1)
            linea = p1s + m * (k - i1)
            if soporte and np.any(l[k] < linea - tol * atr[k]):
                continue
            if not soporte and np.any(h[k] > linea + tol * atr[k]):
                continue
            cand = (len(sel), sel[-1], m, i1, p1s)
            if mejor is None or cand[:2] > mejor[:2]:
                mejor = cand
    if mejor is None:
        return None
    n, ult, m, i1, p1s = mejor
    return dict(m=m, i1=i1, p1=p1s, toques=n, ultimo=ult)


def valor(lin, x):
    return lin["p1"] + lin["m"] * (x - lin["i1"])


def zonas_htf(df, h, l, marcos=None):
    """iFVG de cada marco superior: lista de (indice_4h_de_inversion, dir_nueva, lo, hi, extremo, rango)."""
    out = []
    t = df["dt"]
    for regla, rango in (marcos or MARCOS):
        grupo = t.dt.floor(regla)
        g = df.assign(gr=grupo).groupby("gr")
        o4 = g.agg(high=("high", "max"), low=("low", "min"), close=("close", "last"))
        fin = g.apply(lambda x: x.index[-1], include_groups=False).to_numpy()        # última vela de 4 h de cada vela mayor
        ini = g.apply(lambda x: x.index[0], include_groups=False).to_numpy()
        H, Lw, Cc = o4["high"].to_numpy(), o4["low"].to_numpy(), o4["close"].to_numpy()
        for k in range(2, len(o4) - 1):
            if Lw[k] > H[k - 2]:            # FVG alcista: se invierte (bajista) si un cierre mayor queda por debajo del gap
                lo, hi, alcista = H[k - 2], Lw[k], True
            elif H[k] < Lw[k - 2]:          # FVG bajista: se invierte (alcista) con un cierre por encima
                lo, hi, alcista = H[k], Lw[k - 2], False
            else:
                continue
            for q in range(k + 1, min(len(o4), k + 1 + 200)):
                if alcista and Cc[q] < lo:
                    a, b = ini[k - 2], fin[q]
                    out.append((int(fin[q]), -1, lo, hi, float(h[a:b + 1].max()), rango))
                    break
                if not alcista and Cc[q] > hi:
                    a, b = ini[k - 2], fin[q]
                    out.append((int(fin[q]), 1, lo, hi, float(l[a:b + 1].min()), rango))
                    break
    return sorted(out)


def señales_moneda(df, h, l, c, atr, p):
    L, tol, tp = p["piv"], p["tol"], p["tp"]
    n = len(c)
    ph, pl = pivotes(h, L, True), pivotes(l, L, False)
    zonas = zonas_htf(df, h, l, p.get("htf"))
    zi = 0
    sw_hi, sw_lo = [], []
    lin_sop = lin_res = None
    vivas = []                                   # [dir, lo, hi, extremo, rango, desde]
    eventos = []
    for j in range(L + 1, n):
        # 1) velas cerradas hasta j-1: actualizar estado (sin mirar la vela j)
        q = j - 1
        if q - L >= 0 and pl[q - L]:
            sw_lo = (sw_lo + [(q - L, l[q - L])])[-N_SWINGS:]
            lin_sop = mejor_linea(sw_lo, h, l, atr, q, tol, True) or lin_sop
        if q - L >= 0 and ph[q - L]:
            sw_hi = (sw_hi + [(q - L, h[q - L])])[-N_SWINGS:]
            lin_res = mejor_linea(sw_hi, h, l, atr, q, tol, False) or lin_res
        if lin_sop and (l[q] < valor(lin_sop, q) - tol * atr[q] or q - lin_sop["ultimo"] > CADUCA):
            lin_sop = None
        if lin_res and (h[q] > valor(lin_res, q) + tol * atr[q] or q - lin_res["ultimo"] > CADUCA):
            lin_res = None
        while zi < len(zonas) and zonas[zi][0] <= q:
            ii, d, lo, hi, ext, rg = zonas[zi]
            vivas.append([d, lo, hi, ext, rg, ii])
            zi += 1
        vivas = [z for z in vivas if q - z[5] <= CADUCA and not (z[0] == -1 and c[q] > z[2]) and not (z[0] == 1 and c[q] < z[1])]
        # 2) sesgo: LRL por debajo -> cortos; por encima -> largos; si hay dos, la de más toques
        cands = []
        if lin_sop and valor(lin_sop, q) < c[q]:
            cands.append((lin_sop["toques"], lin_sop["ultimo"], -1, lin_sop))
        if lin_res and valor(lin_res, q) > c[q]:
            cands.append((lin_res["toques"], lin_res["ultimo"], 1, lin_res))
        if not cands or not np.isfinite(atr[q]) or atr[q] <= 0:
            continue
        _, _, sesgo, lin = max(cands, key=lambda x: (x[0], x[1]))
        mias = [z for z in vivas if z[0] == sesgo]
        if not mias:
            continue
        z = max(mias, key=lambda z: (z[4], z[5]))      # la del marco más alto (y más reciente)
        d, lo, hi, ext, rg, ii = z
        ce = (lo + hi) / 2
        # 3) retest del CE en la vela j (orden límite)
        toca = (h[j] >= ce) if d == -1 else (l[j] <= ce)
        if not toca:
            continue
        vivas.remove(z)                                # cada zona se usa una vez (operada o descartada)
        stop = ext
        sl_d = (stop - ce) if d == -1 else (ce - stop)
        if not (STOP_MIN * atr[q] <= sl_d <= STOP_MAX * atr[q]):
            continue
        obj = ce + d * tp * sl_d
        if (d == -1 and not valor(lin, j) < obj) or (d == 1 and not valor(lin, j) > obj):
            continue                                   # «LRL más allá del objetivo»
        eventos.append((q, d, ce, sl_d))
    return eventos


def generar(datos, p):
    sen = Senales()
    for s, df in datos.df.items():
        if p.get("solo") and s not in p["solo"]:
            continue
        h, l, c, atr = datos.arr[s]
        for q, d, e, sl_d in señales_moneda(df, h, l, c, atr, p):
            sen.add(df, s, q, d, e, sl_d, 0.0, limite=True)
    return sen, Salida(objetivo_r=p["tp"], velas=TOPE)


def rejilla(solo=None):
    out = {}
    for piv in (3, 5):
        for tol in (0.1, 0.25):
            for tp in (1.0, 2.0):
                out[f"4H piv={piv} tol={tol} TP{tp:g}R"] = ("4H", dict(piv=piv, tol=tol, tp=tp, **({"solo": solo} if solo else {})))
    return out


REGLAS = ["Línea de liquidez (LRL): >= 3 swings en una recta sin que el precio la cruce; marca el sesgo (debajo: cortos; encima: largos).",
          "Zona: FVG invertido del marco superior más alto (8H/12H/1D) en la dirección del sesgo; entrada en el primer retest de su punto medio.",
          "Stop más allá del extremo entre el gap y su inversión (0,3–3 ATR); objetivo 1 o 2 R; la LRL debe quedar más allá del objetivo.",
          "Cada zona se usa una vez; en la vela de entrada solo cuenta el stop; tope de 120 velas."]
FAMILIAS = {"lrl_map": dict(titulo="LRL Map [Herman] (4H, 32 monedas)", reglas=REGLAS, gen=generar, rejilla=rejilla()),
            "lrl_map_btc": dict(titulo="LRL Map [Herman] (4H, solo BTC)", reglas=REGLAS, gen=generar, rejilla=rejilla(["BTC"]))}

if __name__ == "__main__":
    for k, f in FAMILIAS.items():
        out = M.estudiar(f["titulo"], f["rejilla"], f["gen"])
        M.escribir_carpeta(f"lrl_map/{k}", f["titulo"], "Reconstrucción del indicador LRL Map [Herman] (código cerrado) desde la descripción del autor.",
                           f["reglas"], out, ["Prueba nueva probada el 7-nov-2026; adaptación a cripto fijada antes de ejecutar (ver el script)."])
        M.guardar_resultado(k, out)
        print("\nRejilla:")
        for et, x in sorted(out["rejilla"].items(), key=lambda kv: -kv[1]["train"]["r"]):
            print(f"   {et:<28} train {x['train']['r']:+8.1f} ({x['train']['n']}) | val {x['val']['r']:+7.1f} ({x['val']['n']}) | "
                  f"test {x['test']['r']:+7.1f} ({x['test']['n']})")
