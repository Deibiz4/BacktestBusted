#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Walk-forward en panel (2 años / 6 meses, reoptimizando en la rejilla, hasta VAL_FIN) + estabilidad por año y
la parte de SOL sola. Escribe validacion_panel.json. Uso: python validar_panel.py H85 H93 ..."""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import hipotesis as HP  # noqa: E402
import motor_sol as M  # noqa: E402
import panel  # noqa: E402

SAL = AQUI / "validacion_panel.json"


def wf_panel(nombre, syms, fin=None):
    fin = fin or M.VAL_FIN
    rej = HP.REJILLA[nombre]
    todas = []
    for vals in itertools.product(*rej.values()):
        p = dict(zip(rej, vals))
        todas.append((p, panel.correr_panel(nombre, p, syms)))
    t0 = pd.Timestamp("2020-09-01")
    oos, ven = [], []
    while t0 + pd.DateOffset(years=2) < fin:
        a, b = t0 + pd.DateOffset(years=2), min(t0 + pd.DateOffset(years=2, months=6), fin)
        mejor = max(todas, key=lambda x: x[1].loc[(x[1]["t"] >= t0) & (x[1]["t"] < a), "r"].sum())
        tr = mejor[1][(mejor[1]["t"] >= a) & (mejor[1]["t"] < b)]
        oos.append(tr)
        ven.append(dict(desde=str(a.date()), params=mejor[0], n=len(tr), r_op=round(float(tr["r"].mean()), 3) if len(tr) else 0))
        t0 += pd.DateOffset(months=6)
    o = pd.concat(oos)
    m = M.metricas(o)
    m["ventanas_pos"] = f"{sum(v['r_op'] > 0 for v in ven)}/{len(ven)}"
    return m, ven


if __name__ == "__main__":
    if sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    syms = panel.monedas()
    previo = json.loads(SAL.read_text(encoding="utf-8")) if SAL.exists() else {}
    ult = {}
    for ln in panel.JSONL.read_text(encoding="utf-8").splitlines():
        r = json.loads(ln)
        ult[r["h"]] = r
    for h in [h for h in HP.H if any(h.startswith(a) for a in sys.argv[1:])]:
        wf, ven = wf_panel(h, syms)
        p = ult[h]["params"]
        ops = panel.correr_panel(h, p, syms)
        anual = ops.groupby(ops["t"].dt.year)["r"].agg(["count", "mean"]).round(3)
        sol = ops[ops["sym"] == "SOL"]
        ms = M.por_tramo(sol)
        previo[h] = dict(wf=wf, ventanas=ven, anual=anual.to_dict("index"), sol=ms)
        SAL.write_text(json.dumps(previo, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        print(f"{h:<34} WF n {wf['n']:>5} R/op {wf['r_op']:+.3f} PF {wf['pf']:.2f} vent {wf['ventanas_pos']} | por año "
              + " ".join(f"{y}:{v['mean']:+.2f}" for y, v in anual.to_dict('index').items())
              + f" | SOL tr {ms['train']['n']} {ms['train']['r_op']:+.3f} va {ms['val']['n']} {ms['val']['r_op']:+.3f}", flush=True)
