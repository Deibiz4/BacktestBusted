#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Mismas salidas de tendencia que salidas_tendencia.py (Keltner), aplicadas a CCI standalone y a
CCI MULTI con sus configs vigentes y sus reglas reales (cupo 3; prioridad por |CCI| en standalone y
por orden de config en MULTI). Stop inicial = el de cada señal (SL por moneda); el Chandelier usa
el ATR14 de la vela de entrada. M elegida SOLO con entrenamiento (< 2024-10-02). (2-oct-2026)
"""
from __future__ import annotations

import json
import pickle
import random
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "auditoria"))
sys.path.insert(0, str(ROOT / "scripts" / "divisas"))
import backtest_cupo_sin_tp as bc  # noqa: E402
import retest_multi as rm  # noqa: E402
import salidas_tendencia as st  # noqa: E402

CACHE = ROOT / "scratch" / "cci_senales_vivo_2026_10_02.pkl"
SALIDA = ROOT / "analisis" / "salidas_tendencia_cci_2026_10_02.json"
M_OPC = [2.0, 3.0, 4.0, 5.0, 6.0]


def senales():
    if CACHE.exists():
        return pickle.load(open(CACHE, "rb"))
    ests = {k: v for k, v in bc.estrategias().items() if k in ("CCI_STANDALONE", "CCI_MULTI")}
    tareas = [(n, s, c, e["ventana"], k) for n, e in ests.items() for k, (s, c) in enumerate(e["monedas"])]
    out = defaultdict(dict)
    with ProcessPoolExecutor(7) as ex:
        for n, s, sen in ex.map(bc.senales, tareas):
            if sen:
                out[n][s] = sen
    out = dict(out)
    pickle.dump(out, open(CACHE, "wb"))
    return out


def main():
    todas = senales()
    resultado = {}
    for nombre in ("CCI_STANDALONE", "CCI_MULTI"):
        por_moneda = todas[nombre]
        datos = bc.Datos(list(por_moneda))
        motor = st.Motor(datos, cupo=3, atr_propio=True)
        ev = defaultdict(list)
        for s, sen in por_moneda.items():
            for (t, i, d, e, sl_d, tp_d, prio) in sen:
                ev[t].append((s, i, d, e, sl_d, tp_d, prio))
        variantes = {"ACTUAL": ("ACTUAL",), "SIN_TP_30": ("SIN_TP_30",)}
        for m in M_OPC:
            variantes[f"CHANDELIER_{m}"] = ("CHANDELIER", m, False)
            variantes[f"CHANDELIER_{m}+TP"] = ("CHANDELIER", m, True)
        res = {k: motor.cartera(ev, v) for k, v in variantes.items()}
        print(f"\n{'=' * 96}\n{nombre}: {len(datos.df)} monedas, cupo 3")
        for k in variantes:
            x = {tr: st.resumen(res[k], tr) for tr in ("train", "val", "test")}
            print(f"  {k:<18} " + " | ".join(f"{tr} n={x[tr]['n']:>4} R={x[tr]['r']:+6.1f} R/op={x[tr]['r_op']:+.3f} WR={x[tr]['wr']}% DD={x[tr]['dd']}"
                                              for tr in ("train", "val", "test")))
        eleg = max((k for k in variantes if k.startswith("CHANDELIER")), key=lambda k: st.resumen(res[k], "train")["r"])
        print(f"  -> elegida en entrenamiento: {eleg}")
        resultado[nombre] = {"elegida": eleg, "variantes": {k: {tr: st.resumen(res[k], tr) for tr in ("train", "val", "test")} for k in variantes}}
        for k in ("ACTUAL", eleg):
            az = [motor.cartera(rm.eventos_momento_azar(ev, datos, random.Random(100 + s)), variantes[k]) for s in range(20)]
            for tr in ("val", "test"):
                x = st.resumen(res[k], tr)
                zs = [st.resumen(z, tr).get("r_op", np.nan) for z in az]
                resultado[nombre]["variantes"][k][tr]["gana_a_momento_azar"] = int(sum(x["r_op"] > z for z in zs))
                print(f"     {k:<18} {tr:<5} R/op {x['r_op']:+.3f} vs momento azar {np.nanmean(zs):+.3f} (gana {sum(x['r_op'] > z for z in zs)}/20)")
    SALIDA.write_text(json.dumps(resultado, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
