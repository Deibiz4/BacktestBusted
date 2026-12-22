#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CCI con PARAMETROS COMUNES a todas las monedas (2-oct-2026), como se hizo con Keltner.

Hoy CCI MULTI (18 monedas) y CCI standalone (34) usan parametros elegidos moneda a moneda. Aqui:
  - Señal: CCI cruza el umbral (+/-) con filtro de EMA opcional, stop = SL x ATR14 (misma logica que
    cci_signal y compute_candidates). Indicadores vectorizados sobre todo el historial; la EMA se
    calcula con la misma ventana que el bot MULTI (270 velas) para no cambiar su comportamiento.
  - Salida vigente: sin TP, stop o cierre a las 30 velas. Cupo 5, prioridad por |CCI|.
  - Rejilla: periodo CCI 20/30/40/50 x umbral 100-200 x EMA 0/50/100/200 x SL 1,5-3 (320 combinaciones),
    elegida SOLO con entrenamiento (< 2024-10-02) por R total de la cartera.
  - Monedas: las 32 de la watchlist en Hyperliquid; despues, las que ganan en entrenamiento con esos
    parametros (n >= 30).
  - Comparacion en validacion y test con la config actual de CCI MULTI (mismo cupo y salida), control
    de momento al azar y vecinos.
"""
from __future__ import annotations

import itertools
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "auditoria"))
sys.path.insert(0, str(ROOT / "scripts" / "divisas"))
import backtest_cupo_sin_tp as bc  # noqa: E402
import keltner_universo_ampliado as ku  # noqa: E402
import retest_multi as rm  # noqa: E402
import salidas_tendencia as st  # noqa: E402
import salidas_tendencia_cci as stc  # noqa: E402

LONGS = [20, 30, 40, 50]
UMBRALES = [100, 125, 150, 175, 200]
EMAS = [0, 50, 100, 200]
SLS = [1.5, 2.0, 2.5, 3.0]
CUPO = 5
VENTANA_EMA = 270
SALIDA = ROOT / "analisis" / "cci_parametros_comunes_2026_10_02.json"


def cci(tp, n):
    v = sliding_window_view(tp, n)
    media = v.mean(axis=1)
    mad = np.abs(v - media[:, None]).mean(axis=1)
    out = np.full(len(tp), np.nan)
    out[n - 1:] = (tp[n - 1:] - media) / (0.015 * mad + 1e-10)
    return out


def ema_ventana(x, n, ventana=VENTANA_EMA):
    """EMA (adjust=False) que empieza en la primera vela de una ventana de `ventana` velas que acaba en i,
    como la del bot (que recalcula sobre las ultimas 270 velas)."""
    a = 2 / (n + 1)
    k = np.arange(ventana - 1)
    pesos = a * (1 - a) ** k                        # x_i, x_{i-1}, ... x_{i-268}
    conv = np.convolve(x, pesos)[:len(x)]           # suma ponderada de las ultimas 269 velas
    out = np.full(len(x), np.nan)
    i = np.arange(ventana - 1, len(x))
    out[i] = conv[i] + (1 - a) ** (ventana - 1) * x[i - (ventana - 1)]
    return out


def preparar(datos):
    pre = {}
    for s, df in datos.df.items():
        h, l, c = df["high"].to_numpy(), df["low"].to_numpy(), df["close"].to_numpy()
        tp = (h + l + c) / 3
        pre[s] = dict(c=c, atr=datos.arr[s][3], dt=df["dt"].to_numpy(),
                      cci={n: cci(tp, n) for n in LONGS}, ema={n: ema_ventana(c, n) for n in EMAS if n})
    return pre


def eventos(pre, n, umbral, ema_n, sl, monedas):
    ev = defaultdict(list)
    for s in monedas:
        p = pre[s]
        x = p["cci"][n]
        prev, ahora = x[:-1], x[1:]
        arriba = np.r_[False, (prev < umbral) & (ahora >= umbral)]
        abajo = np.r_[False, (prev > -umbral) & (ahora <= -umbral)]
        if ema_n:
            e = p["ema"][ema_n]
            arriba &= p["c"] > e
            abajo &= p["c"] < e
        for i in np.where(arriba | abajo)[0]:
            if i < VENTANA_EMA or not np.isfinite(p["atr"][i]) or p["atr"][i] <= 0:
                continue
            d = 1 if arriba[i] else -1
            sl_d = sl * p["atr"][i]
            if sl_d > 0.25 * p["c"][i]:
                continue
            ev[pd.Timestamp(p["dt"][i])].append((s, int(i), d, float(p["c"][i]), float(sl_d), float(6 * p["atr"][i]), abs(float(x[i]))))
    return ev


def main():
    uni = ku.universo()
    datos = bc.Datos(uni)
    uni = list(datos.df)
    pre = preparar(datos)
    motor = st.Motor(datos, cupo=CUPO, atr_propio=True)
    var = ("SIN_TP_30",)
    rej = {}
    for n, u, e, sl in itertools.product(LONGS, UMBRALES, EMAS, SLS):
        res = motor.cartera(eventos(pre, n, u, e, sl, uni), var)
        rej[(n, u, e, sl)] = st.resumen(res, "train")
    top = sorted(rej, key=lambda k: rej[k]["r"], reverse=True)
    print("Mejores 8 en ENTRENAMIENTO (todas las monedas, cupo 5):")
    for k in top[:8]:
        print(f"   CCI {k[0]} umbral {k[1]} EMA {k[2]} SL {k[3]}: R={rej[k]['r']:+.1f} R/op={rej[k]['r_op']:+.3f} n={rej[k]['n']} DD={rej[k]['dd']}")
    n, u, e, sl = top[0]
    # Monedas que ganan en entrenamiento con esos parametros (una posicion a la vez por moneda)
    incl = []
    for s in uni:
        ev_s = eventos(pre, n, u, e, sl, [s])
        r = [x for t, x in st.Motor(datos, cupo=1, atr_propio=True).cartera(ev_s, var) if ku.tramo(t) == "train"]
        if len(r) >= 30 and np.mean(r) > 0:
            incl.append(s)
    print(f"\nElegido: CCI {n}, umbral {u}, EMA {e}, SL {sl}. Monedas que ganan en entrenamiento: {len(incl)} -> {incl}")

    # Config actual de CCI MULTI con la misma salida y cupo
    todas = stc.senales()
    ev_act = defaultdict(list)
    for s, ss in todas["CCI_MULTI"].items():
        for (t, i, d, ee, sl_d, tp_d, prio) in ss:
            ev_act[t].append((s, i, d, ee, sl_d, tp_d, prio))
    datos_act = bc.Datos(list(todas["CCI_MULTI"]))
    motor_act = st.Motor(datos_act, cupo=CUPO, atr_propio=True)
    carteras = {"ACTUAL (18 monedas, parametros por moneda)": (motor_act, dict(ev_act), datos_act),
                f"COMUN en {len(incl)} monedas": (motor, eventos(pre, n, u, e, sl, incl), datos),
                f"COMUN en las {len(uni)}": (motor, eventos(pre, n, u, e, sl, uni), datos)}
    salida = {"elegido": dict(cci=n, umbral=u, ema=e, sl=sl), "monedas": incl, "carteras": {}}
    for nombre, (mot, ev, dat) in carteras.items():
        res = mot.cartera(ev, var)
        az = [mot.cartera(rm.eventos_momento_azar(ev, dat, random.Random(100 + s)), var) for s in range(20)]
        fila = {}
        for tr in ("train", "val", "test"):
            x = st.resumen(res, tr)
            zs = [st.resumen(z, tr).get("r_op", np.nan) for z in az]
            x["gana_a_momento_azar"] = int(sum(x["r_op"] > z for z in zs))
            fila[tr] = x
        salida["carteras"][nombre] = fila
        print(f"\n{nombre}")
        for tr in ("train", "val", "test"):
            x = fila[tr]
            print(f"   {tr:<5} n={x['n']:>4} R={x['r']:+7.1f} R/op={x['r_op']:+.3f} WR={x['wr']}% DD={x['dd']}R | gana al momento azar {x['gana_a_momento_azar']}/20")
    print("\nVecinos del elegido (todas las monedas): R en val | test")
    vec = {}
    for dn, du, de, ds in itertools.product([-1, 0, 1], repeat=4):
        try:
            k = (LONGS[LONGS.index(n) + dn], UMBRALES[UMBRALES.index(u) + du], EMAS[EMAS.index(e) + de], SLS[SLS.index(sl) + ds])
        except IndexError:
            continue
        if min(LONGS.index(n) + dn, UMBRALES.index(u) + du, EMAS.index(e) + de, SLS.index(sl) + ds) < 0 or sum(map(abs, (dn, du, de, ds))) != 1:
            continue
        res = motor.cartera(eventos(pre, *k, uni), var)
        vec[str(k)] = (st.resumen(res, "val")["r"], st.resumen(res, "test")["r"])
        print(f"   CCI {k[0]} umbral {k[1]} EMA {k[2]} SL {k[3]}: val {vec[str(k)][0]:+.1f} | test {vec[str(k)][1]:+.1f}")
    salida["vecinos"] = vec
    salida["top_train"] = [dict(params=k, **rej[k]) for k in top[:20]]
    SALIDA.write_text(json.dumps(salida, indent=1, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
