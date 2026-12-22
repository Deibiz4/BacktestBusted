#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
¿Salidas que dejan correr la tendencia mejoran a KELTNER? (2-oct-2026)

Pistas: en la rejilla de Keltner el mejor TP estaba en el borde (cuanto mas lejos, mejor) y en CCI
salir sin TP duplicaba la ventaja. Se comparan, con las señales de las 25 monedas de la
config vigente y las reglas reales (cupo 6, una posicion por moneda, comisiones, funding):

  - ACTUAL     : SL 2,5 x ATR, TP 6 x ATR con cierre parcial (la configuración de partida).
  - CHANDELIER : SL inicial 2,5 x ATR; el stop sube con el maximo (minimo en cortos) desde la
                 entrada menos M x ATR de entrada; sin objetivo.
  - EMA20      : SL inicial 2,5 x ATR; salida al cierre si el precio cruza la media del canal
                 (EMA20) en contra.
  - CHANDELIER+TP: el stop que persigue mas el TP 6 de la config actual.

M se elige SOLO con entrenamiento (< 2024-10-02); validacion y test se miran despues, con el
control de momento al azar (mismas señales en otras velas del mismo año y moneda, 20 semillas).
"""
from __future__ import annotations

import json
import pickle
import random
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "auditoria"))
sys.path.insert(0, str(ROOT / "scripts" / "divisas"))
import backtest_cupo_sin_tp as bc  # noqa: E402
import backtest_historico_estrategias as bh  # noqa: E402
import keltner_universo_ampliado as ku  # noqa: E402
import retest_multi as rm  # noqa: E402

CUPO = 6
SL_INI = 2.5
TP_ACTUAL = 6.0
M_OPC = [2.0, 2.5, 3.0, 3.5, 4.0, 5.0]
SALIDA = ROOT / "analisis" / "salidas_tendencia_2026_10_02.json"


def simular(h, l, c, ema, i, d, e, a0, modo, m=None, con_tp=False, sld=None, tp_dist=None):
    """Devuelve (R neto, indice de salida). a0 = ATR14 de la vela de entrada; sld = distancia del stop
    inicial (por defecto SL_INI x a0); tp_dist = distancia del TP (por defecto TP_ACTUAL x a0)."""
    n = len(c)
    fin = min(n - 1, i + bh.MAX_SIN_TIMEOUT)
    sld = sld if sld is not None else SL_INI * a0
    stop = e - d * sld
    tp = e + d * (tp_dist if tp_dist is not None else TP_ACTUAL * a0)
    extremo = e
    j = i
    salida = None
    for j in range(i + 1, fin + 1):
        if (d == 1 and l[j] <= stop) or (d == -1 and h[j] >= stop):
            salida = stop
            break
        if con_tp and ((d == 1 and h[j] >= tp) or (d == -1 and l[j] <= tp)):
            salida = tp
            break
        if modo == "EMA20" and ((d == 1 and c[j] < ema[j]) or (d == -1 and c[j] > ema[j])):
            salida = c[j]
            break
        if modo == "CHANDELIER":
            extremo = max(extremo, h[j]) if d == 1 else min(extremo, l[j])
            nuevo = extremo - d * m * a0
            stop = max(stop, nuevo) if d == 1 else min(stop, nuevo)
    if salida is None:
        salida = c[j]
    r = d * (salida - e) / sld - 2 * bh.FEE * e / sld - (j - i) * 4 * bc.FUNDING_H * e / sld
    return r, j


class Motor:
    def __init__(self, datos, cupo=None, atr_propio=False):
        """atr_propio: usar el stop de cada señal y el ATR14 de la vela de entrada (estrategias con
        SL distinto por moneda, como CCI). Si es False, a0 = sl_d / SL_INI (Keltner)."""
        self.datos = datos
        self.cupo = cupo or CUPO
        self.atr_propio = atr_propio
        self.ema = {s: d["close"].ewm(span=20, adjust=False).mean().to_numpy() for s, d in datos.df.items()}

    def cartera(self, eventos, var):
        """var: ('ACTUAL',) | ('CHANDELIER', m, con_tp) | ('EMA20',)."""
        abiertas, res = {}, []
        for t in sorted(eventos):
            for s in [s for s, fin in abiertas.items() if fin <= t]:
                del abiertas[s]
            for (sym, i, d, e, sl_d, tp_d, prio) in sorted(eventos[t], key=lambda x: -x[6]):
                if sym in abiertas or len(abiertas) >= self.cupo:
                    continue
                a0 = self.datos.arr[sym][3][i] if self.atr_propio else sl_d / SL_INI
                if var[0] in bc.VARIANTES:          # ACTUAL o SIN_TP_30 (motor de backtest_cupo_sin_tp)
                    r, fin = bc.simular(self.datos, sym, i, d, e, sl_d, tp_d, bc.VARIANTES[var[0]])
                    if r is None:
                        continue
                else:
                    h, l, c, _ = self.datos.arr[sym]
                    r, j = simular(h, l, c, self.ema[sym], i, d, e, a0, var[0],
                                   m=var[1] if len(var) > 1 else None, con_tp=var[2] if len(var) > 2 else False,
                                   sld=sl_d if self.atr_propio else None, tp_dist=tp_d if self.atr_propio else None)
                    fin = self.datos.df[sym]["dt"].iloc[j]
                abiertas[sym] = fin
                res.append((t, r))
        return res


def resumen(res, tr):
    r = np.array([x for t, x in res if ku.tramo(t) == tr])
    if len(r) == 0:
        return dict(n=0)
    cum = np.cumsum(r)
    st = mx = 0
    for x in r:
        st = st + 1 if x <= 0 else 0
        mx = max(mx, st)
    return dict(n=int(len(r)), r_op=round(float(r.mean()), 3), r=round(float(r.sum()), 1),
                wr=round(float((r > 0).mean()) * 100, 1), dd=round(float((np.maximum.accumulate(cum) - cum).max()), 1), racha=mx)


def main():
    cfg = json.load(open(ROOT / "estrategias/keltner_channel_h4/bot_config.json", encoding="utf-8"))
    monedas = [c["symbol"] for c in cfg["coins"] if c["estado_oos"].startswith("VALIDADA")]
    sen = pickle.load(open(ku.CACHE, "rb"))
    datos = bc.Datos([s for s in monedas if s in sen])
    motor = Motor(datos)
    ev = ku.eventos_de(sen, {s: (SL_INI, TP_ACTUAL) for s in monedas}, monedas)
    print(f"KELTNER, {len(datos.df)} monedas, cupo {CUPO}. Tramos: train < {ku.VAL_INI.date()} <= val < {ku.TEST_INI.date()} <= test\n")

    print("ENTRENAMIENTO: R total y R/op por variante")
    variantes = {"ACTUAL": ("ACTUAL",), "EMA20": ("EMA20",)}
    for m in M_OPC:
        variantes[f"CHANDELIER_{m}"] = ("CHANDELIER", m, False)
        variantes[f"CHANDELIER_{m}+TP6"] = ("CHANDELIER", m, True)
    res = {k: motor.cartera(ev, v) for k, v in variantes.items()}
    for k in variantes:
        x = resumen(res[k], "train")
        print(f"  {k:<22} n={x['n']:>5} R={x['r']:+7.1f} R/op={x['r_op']:+.3f} WR={x['wr']}% DD={x['dd']}R racha={x['racha']}")

    # Eleccion en entrenamiento: la mejor M de cada familia por R total (la vara de medir del cupo)
    elegidas = ["ACTUAL", "EMA20",
                max((k for k in variantes if k.startswith("CHANDELIER_") and not k.endswith("TP6")), key=lambda k: resumen(res[k], "train")["r"]),
                max((k for k in variantes if k.endswith("+TP6")), key=lambda k: resumen(res[k], "train")["r"])]
    print(f"\nElegidas en entrenamiento: {elegidas[2]} y {elegidas[3]}\n")
    salida = {}
    for k in elegidas:
        az = [motor.cartera(rm.eventos_momento_azar(ev, datos, random.Random(100 + s)), variantes[k]) for s in range(20)]
        salida[k] = {}
        print(k)
        for tr in ("train", "val", "test"):
            x = resumen(res[k], tr)
            zs = [resumen(z, tr).get("r_op", np.nan) for z in az]
            x["momento_azar_r_op"] = round(float(np.nanmean(zs)), 3)
            x["gana_a_momento_azar"] = int(sum(x["r_op"] > z for z in zs))
            salida[k][tr] = x
            print(f"   {tr:<5} n={x['n']:>4} R={x['r']:+6.1f} R/op={x['r_op']:+.3f} WR={x['wr']}% DD={x['dd']}R racha={x['racha']} | "
                  f"momento azar {x['momento_azar_r_op']:+.3f} (gana {x['gana_a_momento_azar']}/20)")
    print("\nVecinos de la CHANDELIER elegida (R total en val | test):")
    for m in M_OPC:
        for sufijo in ("", "+TP6"):
            k = f"CHANDELIER_{m}{sufijo}"
            print(f"   {k:<22} val {resumen(res[k], 'val')['r']:+6.1f} | test {resumen(res[k], 'test')['r']:+6.1f}")
    SALIDA.write_text(json.dumps(dict(elegidas=elegidas, resultados=salida,
                                      rejilla={k: {tr: resumen(res[k], tr) for tr in ("train", "val", "test")} for k in variantes}),
                                 indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
