#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Setup "cruce EMA 8/21 + ruptura de nivel + retest + confirmacion" (tweet de @RealJGBanks, 14-oct-2026:
"te hara millonario en cualquier condicion de mercado"). Reglas fijadas ANTES de ejecutar:

Largo (corto = espejo):
  1. Cruce: EMA8 cruza por encima de EMA21 en la vela k. Nivel clave = maximo de las N velas anteriores al cruce.
  2. Ruptura: en las 20 velas siguientes al cruce, una vela cierra por encima del nivel.
  3. Retest: despues de la ruptura (maximo 10 velas), una vela baja hasta el nivel (minimo <= nivel + 0,25 ATR)
     o hasta la EMA8.
  4. Confirmacion: primera vela alcista (cierre > apertura) que cierra por encima del nivel y de la EMA8 tras el
     retest -> entrada al cierre.
  Se cancela si EMA8 vuelve a cruzar por debajo de EMA21 o si un cierre cae mas de 0,5 ATR bajo el nivel.
  Stop: minimo desde el retest hasta la confirmacion - 0,1 ATR.
  Salidas ("deja trabajar la tendencia"): x821 = cruce contrario 8/21; c21 = cierre bajo la EMA21; tp2/tp3 = objetivo
  a 2R/3R. Tope 500 velas.
Rejilla: N 10/20, salida x821/c21/tp2/tp3, filtro EMA200 si/no. Cada marco (15M, 1H, 4H, 1D) se estudia por
separado con el motor comun y el liston completo.
Uso: python ema821_retest.py [15M 1H 4H 1D]
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor as M  # noqa: E402
import indicadores_1h as I  # noqa: E402
import estrategias_bateria3 as B3  # noqa: E402
from motor import Salida, Senales  # noqa: E402


def maquina(o, h, l, c, atr, e8, e21, e200, N, d):
    """Devuelve [(i_entrada, entrada, dist_stop)] para la direccion d (1 largo, -1 corto)."""
    if d == -1:  # espejo: invertir precios
        o, h, l, c, e8, e21, e200 = -o, -l, -h, -c, -e8, -e21, (-e200 if e200 is not None else None)
    out = []
    n = len(c)
    est, nivel, k0, kr, ret_ini, minret = 0, 0.0, 0, 0, 0, 0.0
    for i in range(max(N + 1, 210), n):
        a = atr[i]
        if not np.isfinite(a) or a <= 0:
            continue
        cruce = e8[i] > e21[i] and e8[i - 1] <= e21[i - 1]
        if est and e8[i] < e21[i]:
            est = 0
        if est == 0:
            if cruce and (e200 is None or c[i] > e200[i]):
                nivel, k0, est = np.max(h[i - N:i]), i, 1
                if c[i] > nivel:
                    est, kr = 2, i
            continue
        if est == 1:  # esperando ruptura
            if i - k0 > 20:
                est = 0
            elif c[i] > nivel:
                est, kr = 2, i
            continue
        if c[i] < nivel - 0.5 * a:
            est = 0
            continue
        if est == 2:  # esperando retest
            if i - kr > 10:
                est = 0
            elif l[i] <= nivel + 0.25 * a or l[i] <= e8[i]:
                est, minret = 3, l[i]
                if c[i] > o[i] and c[i] > nivel and c[i] > e8[i]:  # la propia vela del retest confirma
                    out.append((i, c[i], c[i] - (minret - 0.1 * a)))
                    est = 0
            continue
        if est == 3:  # esperando confirmacion
            minret = min(minret, l[i])
            if i - kr > 20:
                est = 0
            elif c[i] > o[i] and c[i] > nivel and c[i] > e8[i]:
                out.append((i, c[i], c[i] - (minret - 0.1 * a)))
                est = 0
    if d == -1:
        out = [(i, -e, sl) for i, e, sl in out]
    return out


def generar(datos, p):
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v, dt = B3.arr(datos, s)
        e8, e21 = I.ema(c, 8), I.ema(c, 21)
        e200 = I.ema(c, 200) if p["ema200"] else None
        prio = -B3.UNIVERSO.index(s) if s in B3.UNIVERSO else -99
        for d in (1, -1):
            for i, e, sl in maquina(o, h, l, c, atr, e8, e21, e200, p["N"], d):
                sen.add(df, s, i, d, e, sl, prio)
        if p["sal"] == "x821":
            sen.salidas_ind[s] = (I.cruce_abajo(e8, e21), I.cruce_arriba(e8, e21))
        elif p["sal"] == "c21":
            sen.salidas_ind[s] = (c < e21, c > e21)
    tp = {"tp2": 2.0, "tp3": 3.0}.get(p["sal"])
    return sen, Salida(objetivo_r=tp, velas=None)


def rejilla(marco):
    out = {}
    for N in (10, 20):
        for sal in ("x821", "c21", "tp2", "tp3"):
            for e2 in (0, 1):
                out[f"{marco} N={N} {sal} ema200={'si' if e2 else 'no'}"] = (marco, dict(N=N, sal=sal, ema200=e2))
    return out


if __name__ == "__main__":
    marcos = sys.argv[1:] or ["1D", "4H", "1H", "15M"]
    for m in marcos:
        out = M.estudiar(f"EMA 8/21 + ruptura + retest ({m})", rejilla(m), generar)
        M.guardar_resultado(f"ema821_retest_{m}", out)
        print("   rejilla (R train | val | test):")
        for k, x in sorted(out["rejilla"].items(), key=lambda kv: -kv[1]["train"]["r"]):
            print(f"     {k:<34} {x['train']['r']:+8.1f} | {x['val']['r']:+7.1f} | {x['test']['r']:+7.1f}  "
                  f"n={x['train']['n'] + x['val']['n'] + x['test']['n']} R/op test {x['test']['r_op']:+.3f}")
        sys.stdout.flush()
