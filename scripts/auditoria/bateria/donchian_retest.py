#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Retest de DONCHIAN D1 con las reglas exactas de la version anterior y el liston
completo (7-oct-2026).
Cierre > maximo de N dias anteriores (corto: < minimo), filtro EMA opcional, stop SL x ATR14, objetivo TP x ATR14,
salida a 20 velas diarias. Parametros comunes a 32 monedas elegidos con entrenamiento; rejilla = los valores que
usaban las monedas validadas (N 10-12, EMA 0/50, SL/TP 1,5/2 · 2/2,5 · 2,5/3) y vecinos.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor as M  # noqa: E402
import indicadores_1h as I  # noqa: E402
import estrategias_bateria3 as B3  # noqa: E402


def f_donchian(datos, s, df, o, h, l, c, atr, v, dt, p):
    dc_h, dc_l = I.previo(I.rmax(h, p["N"])), I.previo(I.rmin(l, p["N"]))
    if p["ema"]:
        e = I.ema(c, p["ema"])
        return (c > dc_h) & (c > e), (c < dc_l) & (c < e)
    return c > dc_h, c < dc_l


REJILLA = B3.rej("1D", [(1.5, 2.0), (2.0, 2.5), (2.5, 3.0), (1.5, 3.0)], 20, N=[10, 20], ema=[0, 50])

if __name__ == "__main__":
    out = M.estudiar("Donchian D1 (reglas del bot)", REJILLA, B3.simple(f_donchian, desde=60))
    M.escribir_carpeta("donchian_retest_2026_10_07", "Donchian D1 — retest con las reglas del bot",
                       "Ruptura del canal de Donchian diario con las reglas exactas de un bot propio.",
                       ["Largo: cierre > máximo de N días anteriores (corto: < mínimo), con filtro EMA opcional.",
                        "Stop SL × ATR14, objetivo TP × ATR14, salida a 20 días."], out, [])
    M.guardar_resultado("donchian_retest_2026_10_07", out)
    print("\nRejilla completa (test):")
    for k, x in sorted(out["rejilla"].items(), key=lambda kv: -kv[1]["train"]["r"]):
        print(f"   {k:<34} train {x['train']['r']:+7.1f} | val {x['val']['r']:+7.1f} | test {x['test']['r']:+7.1f}  (R/op test {x['test']['r_op']:+.3f})")
