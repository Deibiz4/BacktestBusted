#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Re-test de las tres familias del grupo MULTI (CCI, KELTNER, KERM) sin la puerta de confluencia
(1-oct-2026).

Reglas: señales con ventana de 45 dias, cupo de 3 por familia,
una posicion por moneda, SL/TP con parcial, comisiones y funding aproximado (backtest_cupo_sin_tp).
Dos controles al azar, cada uno con el mismo cupo y la misma salida, 20 semillas:
  - MONEDA: misma vela y direccion, otra moneda del universo al azar.
  - MOMENTO: misma moneda y direccion, otra vela al azar del mismo año (mide si la señal acierta
    cuando entrar; es la prueba mas dura).
Criterio para activar: ventaja > 0 frente a los dos controles, en >= 16 de 20 semillas, y
resultado positivo en 2024-2026.
"""
from __future__ import annotations

import random
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "auditoria"))
import backtest_cupo_sin_tp as bc  # noqa: E402

VAR = bc.VARIANTES["ACTUAL"]
RECIENTE = 2024


def eventos_momento_azar(eventos, datos, rng):
    """Cada señal se mueve a una vela al azar del mismo año, misma moneda y direccion."""
    por_anio = {}
    for s, d in datos.df.items():
        a = datos.arr[s][3]
        anios = d["dt"].dt.year.to_numpy()
        idx = defaultdict(list)
        for k in range(300, len(d) - 2):
            if np.isfinite(a[k]) and a[k] > 0:
                idx[int(anios[k])].append(k)
        por_anio[s] = idx
    out = defaultdict(list)
    for t, lst in eventos.items():
        for (sym, i, d, e, sl_d, tp_d, prio) in lst:
            pool = por_anio[sym].get(t.year)
            a0 = datos.arr[sym][3][i]
            if not pool or not (np.isfinite(a0) and a0 > 0):
                continue
            k = rng.choice(pool)
            a, c = datos.arr[sym][3][k], datos.arr[sym][2][k]
            out[datos.df[sym]["dt"].iloc[k]].append((sym, k, d, c, sl_d / a0 * a, tp_d / a0 * a, prio))
    return out


def r_op(res, desde=None):
    r = [x for t, x in res if desde is None or t.year >= desde]
    return float(np.mean(r)) if r else float("nan")


def main():
    ests = {k: v for k, v in bc.estrategias().items() if k in ("CCI_MULTI", "KELTNER", "KERM")}
    tareas = [(n, s, c, e["ventana"], k) for n, e in ests.items() for k, (s, c) in enumerate(e["monedas"])]
    por_est = defaultdict(dict)
    with ProcessPoolExecutor(8) as ex:
        for n, s, sen in ex.map(bc.senales, tareas):
            if sen:
                por_est[n][s] = sen
    print("Criterio: ventaja > 0 frente a los dos controles en >= 16/20 semillas y positiva en 2024-2026\n")
    for nombre in ("CCI_MULTI", "KELTNER", "KERM"):
        por_moneda = por_est[nombre]
        datos = bc.Datos(list(por_moneda))
        universo = list(datos.df)
        eventos = defaultdict(list)
        for s, sen in por_moneda.items():
            for (t, i, d, e, sl_d, tp_d, prio) in sen:
                eventos[t].append((s, i, d, e, sl_d, tp_d, prio))
        real = bc.cartera(eventos, datos, VAR)
        m = bc.metricas(real)
        az_moneda = [bc.cartera(bc.eventos_azar(eventos, datos, universo, random.Random(s)), datos, VAR) for s in range(20)]
        az_momento = [bc.cartera(eventos_momento_azar(eventos, datos, random.Random(100 + s)), datos, VAR) for s in range(20)]
        rr, rr_rec = r_op(real), r_op(real, RECIENTE)
        gana_moneda = sum(rr > r_op(z) for z in az_moneda)
        gana_momento = sum(rr > r_op(z) for z in az_momento)
        gana_moneda_rec = sum(rr_rec > r_op(z, RECIENTE) for z in az_moneda)
        gana_momento_rec = sum(rr_rec > r_op(z, RECIENTE) for z in az_momento)
        n_rec = sum(1 for t, _ in real if t.year >= RECIENTE)
        activar = (gana_moneda >= 16 and gana_momento >= 16 and rr_rec > 0)
        print(f"{'=' * 92}\n{nombre}: {len(universo)} monedas, cupo {bc.CUPO}")
        print(f"  Todo el historial: n={m['n']} WR={m['wr']}% PF={m['pf']} R/op={rr:+.3f} DD max={m['dd']}R")
        print(f"    vs moneda al azar : {np.mean([r_op(z) for z in az_moneda]):+.3f}  (gana en {gana_moneda}/20)")
        print(f"    vs momento al azar: {np.mean([r_op(z) for z in az_momento]):+.3f}  (gana en {gana_momento}/20)")
        print(f"  2024-2026: n={n_rec} R/op={rr_rec:+.3f} | moneda al azar {np.mean([r_op(z, RECIENTE) for z in az_moneda]):+.3f} "
              f"(gana {gana_moneda_rec}/20) | momento al azar {np.mean([r_op(z, RECIENTE) for z in az_momento]):+.3f} (gana {gana_momento_rec}/20)")
        print(f"  VEREDICTO: {'ACTIVAR' if activar else 'NO ACTIVAR'}")


if __name__ == "__main__":
    main()
