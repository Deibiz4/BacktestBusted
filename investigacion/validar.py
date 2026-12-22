#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Validación dura de las candidatas, SIN tocar el test final:
  1. Walk-forward en SOL: ventanas de 2 años de entrenamiento y 6 meses fuera de muestra, desde 2020-08 hasta VAL_FIN.
     En cada ventana se elige la configuración de la rejilla con más R en esos 2 años y se apuntan sus operaciones de los
     6 meses siguientes. Las operaciones fuera de muestra se concatenan.
  2. Otros activos: ETH, BTC, AVAX, LINK, DOGE, ADA, XRP y BNB con los parámetros elegidos en SOL (train + val, sin test).
Escribe validacion.json y añade la sección a RESULTADOS.md (VALIDACION.md aparte).
Uso: python validar.py [H01 H06 ...]   (sin argumentos: todas las CANDIDATAS de resultados.jsonl)
"""
from __future__ import annotations

import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import bucle  # noqa: E402  (importa hipotesis, hipotesis2 e hipotesis_extra)
import hipotesis as HP  # noqa: E402
import motor_sol as M  # noqa: E402

OTROS = ["ETH", "BTC", "AVAX", "LINK", "DOGE", "ADA", "XRP", "BNB"]
SALIDA = AQUI / "validacion.json"


def walk_forward(nombre, sym="SOL"):
    f, rej = HP.H[nombre], HP.REJILLA[nombre]
    claves = list(rej)
    todas = []
    for vals in itertools.product(*rej.values()):
        p = dict(zip(claves, vals))
        ops, _ = bucle.correr(f(p, sym))
        todas.append((p, ops))
    ini = max(min(o["t"].min() for _, o in todas if len(o)), pd.Timestamp("2020-08-01"))
    oos = []
    ventanas = []
    t0 = ini
    while True:
        fin_tr = t0 + pd.DateOffset(years=2)
        fin_oos = fin_tr + pd.DateOffset(months=6)
        if fin_tr >= M.VAL_FIN:
            break
        fin_oos = min(fin_oos, M.VAL_FIN)
        mejor = max(todas, key=lambda x: x[1].loc[(x[1]["t"] >= t0) & (x[1]["t"] < fin_tr), "r"].sum() if len(x[1]) else -1e9)
        o = mejor[1]
        trozo = o[(o["t"] >= fin_tr) & (o["t"] < fin_oos)] if len(o) else o
        oos.append(trozo)
        ventanas.append(dict(desde=str(fin_tr.date()), hasta=str(fin_oos.date()), params=mejor[0], n=len(trozo),
                             r=round(float(trozo["r"].sum()), 2) if len(trozo) else 0.0))
        t0 = t0 + pd.DateOffset(months=6)
    todo = pd.concat([x for x in oos if len(x)]) if any(len(x) for x in oos) else pd.DataFrame(columns=["r", "r_bruto"])
    m = M.metricas(todo)
    m["ventanas_pos"] = f"{sum(v['r'] > 0 for v in ventanas)}/{len(ventanas)}"
    return m, ventanas


def otros_activos(nombre, params):
    f = HP.H[nombre]
    out = {}
    for s in OTROS:
        try:
            ops, _ = bucle.correr(f(params, s))
        except Exception as e:  # falta de datos (p. ej. 15 m) u otra cosa
            out[s] = {"error": str(e)[:60]}
            continue
        m = M.metricas(ops)
        out[s] = {"n": m["n"], "r_op": m["r_op"], "pf": m["pf"]}
    pos = sum(1 for v in out.values() if v.get("n", 0) >= 20 and v["r_op"] > 0)
    validos = sum(1 for v in out.values() if v.get("n", 0) >= 20)
    return out, pos, validos


if __name__ == "__main__":
    if sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    res_prev = {r["h"]: r for r in bucle.leer() if r["sym"] == "SOL"}
    pedidas = [h for h in res_prev if any(h.startswith(a) for a in sys.argv[1:])] if len(sys.argv) > 1 else \
        [h for h, r in res_prev.items() if r["veredicto"] == "CANDIDATA"]
    previo = json.loads(SALIDA.read_text(encoding="utf-8")) if SALIDA.exists() else {}
    for h in pedidas:
        t = time.time()
        wf, ven = walk_forward(h)
        oa, pos, val = otros_activos(h, res_prev[h]["params"])
        previo[h] = dict(wf=wf, ventanas=ven, otros=oa, otros_pos=f"{pos}/{val}")
        SALIDA.write_text(json.dumps(previo, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        print(f"{h:<38} WF n {wf['n']:>4} R/op {wf['r_op']:+.3f} PF {wf['pf']:.2f} DD {wf['dd']:>5} vent {wf['ventanas_pos']:>5} "
              f"| otros {pos}/{val}  " + " ".join(f"{k}:{v.get('r_op', 'x'):+.2f}" if 'r_op' in v else f"{k}:x" for k, v in oa.items())
              + f" ({time.time() - t:.0f}s)", flush=True)
