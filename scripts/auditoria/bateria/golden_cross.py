#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Golden Cross 50/200 en diario (7-nov-2026). Prueba nueva con el método
de la batería (motor.py). Reglas fijadas ANTES de ejecutar:

  - Velas diarias (4 h de Binance agrupadas a 1D en UTC), las 32 monedas de la watchlist de Hyperliquid.
  - Señal: la SMA50 cruza por encima de la SMA200 al cierre (golden cross) -> largo. La SMA50 cruza por debajo
    (death cross) -> corto, solo en las variantes «ambos». Entrada al cierre de la vela del cruce.
  - Stop SL x ATR14 (Wilder) desde la entrada. Salidas, según la variante:
      a) clásica: cierre en el cruce contrario (al cierre de esa vela), sin objetivo;
      b) objetivo TP x ATR14.
    Tope de 500 velas en todas.
  - Rejilla (8 variantes): dirección (solo largos / ambos) x salida (cruce contrario con SL 2 o 3 ATR; SL2/TP4; SL3/TP6).
  - Cartera, costes, tramos, elección (solo entrenamiento < 2024-10-02), control al azar (20 sorteos) y listón: los de
    siempre (motor.py): positiva en val y test, >= 16/20 frente al azar en los dos y >= 70 % de vecinas positivas en test.
  - Aviso: en diario el cruce 50/200 es raro (pocas operaciones por año); n de val/test será pequeño.

    python scripts/auditoria/bateria/golden_cross.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor as M  # noqa: E402
import indicadores_1h as I  # noqa: E402
import estrategias_bateria3 as B3  # noqa: E402


def f_golden(datos, s, df, o, h, l, c, atr, v, dt, p):
    s50, s200 = I.sma(c, 50), I.sma(c, 200)
    arriba = I.cruce_arriba(s50, s200)
    abajo = I.cruce_abajo(s50, s200)
    corto = abajo if p["dir"] == "ambos" else np.zeros(len(c), bool)
    if p.get("tp"):
        return arriba, corto
    return arriba, corto, abajo, arriba     # salida clásica: cruce contrario


def rejilla():
    out = {}
    for d in ("largos", "ambos"):
        for sl, tp in ((2.0, None), (3.0, None), (2.0, 4.0), (3.0, 6.0)):
            et = f"1D {d} SL{sl}/" + (f"TP{tp}" if tp else "cruce")
            out[et] = ("1D", dict(dir=d, sl=sl, tp=tp, velas=500))
    return out


REJILLA = rejilla()
GEN = B3.simple(f_golden, desde=200)
FAMILIAS = {"golden_cross": dict(titulo="Golden Cross 50/200 (diario)", gen=GEN, rejilla=REJILLA,
                                 reglas=["Largo cuando la SMA50 cruza por encima de la SMA200 al cierre diario; corto en el cruce contrario (variantes «ambos»).",
                                         "Stop SL × ATR14; salida en el cruce contrario o con objetivo TP × ATR14; tope de 500 velas."])}

if __name__ == "__main__":
    out = M.estudiar("Golden Cross 50/200 (diario)", REJILLA, GEN)
    M.escribir_carpeta("golden_cross_50_200_d1", "Golden Cross 50/200 (diario)",
                       "Cruce de la SMA50 y la SMA200 en velas diarias, probado con el método de la batería (7-nov-2026).",
                       FAMILIAS["golden_cross"]["reglas"], out,
                       ["Prueba nueva probada el 7-nov-2026; reglas fijadas antes de ejecutar (ver el script)."])
    M.guardar_resultado("golden_cross_50_200_d1", out)
    print("\nRejilla (R por tramo):")
    for k, x in sorted(out["rejilla"].items(), key=lambda kv: -kv[1]["train"]["r"]):
        print(f"   {k:<26} train {x['train']['r']:+7.1f} ({x['train']['n']}) | val {x['val']['r']:+6.1f} ({x['val']['n']}) | "
              f"test {x['test']['r']:+6.1f} ({x['test']['n']})")
