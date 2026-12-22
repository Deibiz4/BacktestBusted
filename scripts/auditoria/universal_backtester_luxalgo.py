# -*- coding: utf-8 -*-
"""
«Universal Signal Backtester» de LuxAlgo (TradingView, CC BY-NC-SA 4.0, © LuxAlgo), replicado y probado con el motor
de la batería (6-nov-2026; a partir del código público de TradingView).

No trae señal propia: es un probador. Por defecto usa el cruce de EMA 9 y 21 (o 12/26, o el cruce dorado / de la
muerte de SMA 50/200) y gestiona cada operación así:
  - entrada al cierre de la vela del cruce: largo si la rápida cruza por encima de la lenta, corto si cruza por debajo;
  - stop a 1,5 ATR(14). Los stops 2 y 3 (2,5 y 3,5 ATR) nunca llegan a usarse: el 1 salta antes y cierra todo;
  - tres objetivos a 1, 2 y 3 ATR que cierran un tercio cada uno; el stop no se mueve;
  - lo que quede se cierra con el cruce contrario, al cierre (y se abre el contrario si toca);
  - filtro opcional, apagado por defecto: solo si el ATR(14) está por encima de su media de 50 velas.
Estrategia: la del indicador tal cual, con los costes de siempre (0,05 % por lado + funding) y cartera de cupo 4.
Como los cruces no traen orden de preferencia, cuando hay más señales que hueco se eligen con un sorteo fijo por
moneda y vela (el mismo en el control al azar).
Variantes: los 3 cruces que trae; ambos lados o solo largos; con y sin filtro de ATR. Marco principal 4H; 1D y 1H
como información.
Aparte, como información: la gestión por tercios aplicada a las señales del SuperTrend AI 4H
(memoria 20, solo largos), frente a su gestión actual (stop en la línea y salida al girar).
"""
from __future__ import annotations

import random
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "auditoria" / "bateria"))
sys.path.insert(0, str(ROOT / "scripts" / "auditoria"))
import motor as M  # noqa: E402
import supertrend_ai as ST  # noqa: E402

if sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

STOP_ATR = 1.5
OBJETIVOS_ATR = (1.0, 2.0, 3.0)


@dataclass
class SalidaTercios(M.Salida):
    """Tres objetivos (en R) que cierran un tercio cada uno; stop fijo; el resto sale por la señal contraria."""
    tps_r: tuple = tuple(x / STOP_ATR for x in OBJETIVOS_ATR)


def simular_tercios(datos, sym, i, d, e, sl_d, salida, ind=None, sin_obj_primera=False):
    h, l, c, _ = datos.arr[sym]
    fin = min(len(c) - 1, i + (salida.velas if salida.velas else M.MAX_VELAS))
    if fin <= i:
        return None, i
    stop = e - d * sl_d
    objs = [e + d * t * sl_d for t in salida.tps_r]
    hecho = [False] * len(objs)
    tercio = 1.0 / len(objs)
    queda, r_bruto, horas = 1.0, 0.0, 0.0
    j = i
    for j in range(i + 1, fin + 1):
        horas += queda * datos.horas
        if (d == 1 and l[j] <= stop) or (d == -1 and h[j] >= stop):        # 1.º el stop (como el original)
            r_bruto += queda * d * (stop - e) / sl_d
            queda = 0.0
            break
        for k, ob in enumerate(objs):                                          # 2.º los objetivos, por tercios
            if not hecho[k] and ((d == 1 and h[j] >= ob) or (d == -1 and l[j] <= ob)):
                hecho[k] = True
                r_bruto += tercio * d * (ob - e) / sl_d
                queda -= tercio
        if queda <= 1e-3:
            queda = 0.0
            break
        if ind is not None:                                                    # 3.º la señal contraria, al cierre
            sal = ind[0] if d == 1 else ind[1]
            if sal is not None and sal[j]:
                r_bruto += queda * d * (c[j] - e) / sl_d
                queda = 0.0
                break
    if queda > 0:
        r_bruto += queda * d * (c[j] - e) / sl_d
    fee = getattr(datos, "fee", {}).get(sym, M.FEE)
    fun = getattr(datos, "funding_h", M.FUNDING_H)
    return r_bruto - 2 * fee * e / sl_d - horas * fun * e / sl_d, j


_SIMULAR = M.simular


def _simular(datos, sym, i, d, e, sl_d, salida, ind=None, sin_obj_primera=False):
    if isinstance(salida, SalidaTercios):
        return simular_tercios(datos, sym, i, d, e, sl_d, salida, ind, sin_obj_primera)
    return _SIMULAR(datos, sym, i, d, e, sl_d, salida, ind, sin_obj_primera)


M.simular = _simular          # M.cartera busca «simular» en el módulo al llamarla


def cruces(c, tipo):
    if tipo == "9/21":
        f, s = M.ema(c, 9), M.ema(c, 21)
    elif tipo == "12/26":
        f, s = M.ema(c, 12), M.ema(c, 26)
    else:
        f, s = M.sma(c, 50), M.sma(c, 200)
    f1, s1 = np.r_[np.nan, f[:-1]], np.r_[np.nan, s[:-1]]
    return (f > s) & (f1 <= s1), (f < s) & (f1 >= s1)       # ta.crossover / ta.crossunder


def sorteo(sym, i):
    return random.Random(f"{sym}-{i}").random()


def generar(datos, p):
    sen = M.Senales()
    for sym, df in datos.df.items():
        h, l, c, atr = datos.arr[sym]
        arriba, abajo = cruces(c, p["cruce"])
        if p["filtro_atr"]:
            ok = atr > M.sma(atr, 50)
            arriba, abajo = arriba & ok, abajo & ok
        for i in np.flatnonzero(arriba | abajo):
            if i < 201 or i >= len(c) - 1:
                continue
            d = 1 if arriba[i] else -1
            if d == -1 and p["lados"] == "largos":
                continue
            sen.add(df, sym, i, d, c[i], STOP_ATR * atr[i], prio=sorteo(sym, i))
        sen.salidas_ind[sym] = (abajo, arriba)
    return sen, SalidaTercios()


def rejilla(marco):
    rej = {}
    for cr in ("9/21", "12/26", "50/200"):
        for lados in ("ambos", "largos"):
            for filtro in (False, True):
                rej[f"{marco} cruce {cr} {lados}{' filtro-ATR' if filtro else ''}"] = (
                    marco, dict(cruce=cr, lados=lados, filtro_atr=filtro))
    return rej


def generar_st_tercios(datos, p):
    """Señales del SuperTrend AI, pero con la gestión del probador: stop a 1,5 ATR, tercios a 1/2/3 ATR, giro."""
    sen, _ = ST.generar(datos, p)
    out = M.Senales()
    out.salidas_ind = sen.salidas_ind
    for lst in sen.eventos.values():
        for (sym, i, d, e, _sl, _lim, prio) in lst:
            out.add(datos.df[sym], sym, i, d, e, STOP_ATR * datos.arr[sym][3][i], prio)
    return out, SalidaTercios()


def main():
    outs = {}
    for marco in ("4H", "1D", "1H"):
        outs[marco] = M.estudiar(f"Universal Signal Backtester (LuxAlgo) {marco}", rejilla(marco), generar)
    st = dict(memoria=20, nota=0, lados="largos")
    outs["st_actual"] = M.estudiar("SuperTrend AI 4H (papel) con su gestión actual", {"4H ST AI actual": ("4H", st)}, ST.generar)
    outs["st_tercios"] = M.estudiar("SuperTrend AI 4H (papel) con la gestión por tercios", {"4H ST AI tercios": ("4H", st)},
                                    generar_st_tercios)
    M.guardar_resultado("universal_backtester_luxalgo", outs)


if __name__ == "__main__":
    main()
