# -*- coding: utf-8 -*-
"""
SuperTrend AI (Clustering) de LuxAlgo, replicado y probado con el motor de la batería (5-nov-2026):
ATR 10, factores 1 a 5 de 0,5 en 0,5, «Performance Memory» 10, cluster «Best»).

Cómo funciona el indicador (script público de LuxAlgo en TradingView):
  1. 9 SuperTrends a la vez (factor 1; 1,5; ...; 5 con ATR 10).
  2. Rendimiento de cada uno: media exponencial (alfa = 2/(memoria+1)) de (cierre − cierre anterior) × signo(cierre
     anterior − línea anterior de ese SuperTrend), es decir, lo que habría ganado estando de su lado.
  3. K-means con 3 grupos sobre esos 9 rendimientos (centros iniciales: percentiles 25, 50 y 75; hasta 1.000
     iteraciones). Factor final = media de los factores del grupo elegido («Best» = el de más rendimiento).
  4. SuperTrend final con ese factor (se recalcula cada vela). Señal alcista cuando gira a alcista; bajista al revés.
  5. Nota de la señal = int(10 × max(rendimiento medio del grupo, 0) / EMA(|cierre − cierre anterior|, memoria)).
Estrategia: largo al girar al alza y corto al girar a la baja, al cierre de la vela; stop en la línea del SuperTrend
de esa vela; salida cuando vuelve a girar (al cierre). Variantes: nota mínima 0, 3 o 5; memoria 10 o 20; ambos
lados o solo largos. Marco principal 4H (el de la captura); 1D y 1H como información.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "auditoria" / "bateria"))
import motor as M  # noqa: E402

if sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, str(ROOT / "scripts" / "utils"))
from supertrend_ai_core import ATR_N, FACTORES, atr_ta, ema_ta, kmeans3, supertrend_ai  # noqa: E402,F401


_CACHE = {}


def calcular(datos, sym, memoria):
    clave = (datos.marco, sym, memoria)
    if clave not in _CACHE:
        h, l, c, _ = datos.arr[sym]
        _CACHE[clave] = supertrend_ai(h, l, c, memoria)
    return _CACHE[clave]


def generar(datos, p):
    sen = M.Senales()
    for sym, df in datos.df.items():
        os_, ts, nota, _ = calcular(datos, sym, p["memoria"])
        c = datos.arr[sym][2]
        for i in range(201, len(c) - 1):
            giro = os_[i] - os_[i - 1]
            if giro == 0 or np.isnan(ts[i]) or np.isnan(nota[i]) or nota[i] < p["nota"]:
                continue
            d = 1 if giro > 0 else -1
            if d == -1 and p["lados"] == "largos":
                continue
            sl_d = abs(c[i] - ts[i])
            sen.add(df, sym, i, d, c[i], sl_d, prio=float(nota[i]))
        sen.salidas_ind[sym] = (os_ == 0, os_ == 1)
    return sen, M.Salida()


def main():
    for marco in ("4H", "1D", "1H"):
        rej = {}
        for memoria in (10, 20):
            for nota in (0, 3, 5):
                for lados in ("ambos", "largos"):
                    rej[f"{marco} memoria{memoria} nota>={nota} {lados}"] = (marco, dict(memoria=memoria, nota=nota, lados=lados))
        M.estudiar(f"SuperTrend AI (LuxAlgo) {marco}", rej, generar)


if __name__ == "__main__":
    main()
