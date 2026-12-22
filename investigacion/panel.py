#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Evaluación en PANEL: la misma hipótesis en ~30 monedas a la vez (cada moneda, su propia simulación de una posición).
Sirve para ideas de eventos raros que en una sola moneda dan muy pocas operaciones. Mismas puertas que bucle.py, con
operaciones agregadas. Mismos tramos por fecha (el test final sigue sin verse).
Ojo: en las de datos macro (VIX, bolsa, DVOL) el evento es el MISMO día para todas las monedas → no son independientes;
por eso también se cuenta cuántas FECHAS distintas de entrada hay.
Uso: python panel.py H64 H66 ...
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
import bucle  # noqa: E402
import hipotesis as HP  # noqa: E402
import motor_sol as M  # noqa: E402

JSONL = AQUI / "resultados_panel.jsonl"


def monedas():
    fr = {p.name.replace("USDT_funding.csv", "") for p in (M.DATOS / "data_funding_rate").glob("*USDT_funding.csv")}
    h1 = {p.name.replace("_1h.csv", "") for p in (M.DATOS / "data_1h").glob("*_1h.csv")}
    return sorted(fr & h1)


def correr_panel(nombre, p, syms):
    trozos = []
    for s in syms:
        try:
            ops, _ = bucle.correr(HP.H[nombre](p, s))
        except Exception:
            continue
        if len(ops):
            trozos.append(ops.assign(sym=s))
    return pd.concat(trozos, ignore_index=True) if trozos else pd.DataFrame(columns=["t", "r", "r_bruto", "sym"])


def azar_panel(nombre, p, syms, semillas=20, tramo="val"):
    medias = np.zeros(semillas)
    pesos = np.zeros(semillas)
    for s in syms:
        try:
            spec = HP.H[nombre](p, s)
        except Exception:
            continue
        sen = np.asarray(spec["senal"])
        d = spec["d"]
        tr = np.array([M.tramo_de(t) for t in d.index])
        pos = np.where((sen != 0) & (tr == tramo))[0]
        if len(pos) == 0:
            continue
        cand = np.where(tr == tramo)[0][:-2]
        for k in range(semillas):
            rng = np.random.default_rng(1000 + k)
            s2 = np.zeros(len(d))
            el = rng.choice(cand, size=min(len(pos), len(cand)), replace=False)
            s2[np.sort(el)] = rng.permutation(sen[pos])[:len(el)]
            o = M.simular(d, s2, spec["reglas"], salida=spec.get("salida"), horas_vela=spec["hv"],
                          coste_lado=M.COSTE_LADO * spec.get("coste_mult", 1.0))
            o = o[o["t"].map(M.tramo_de) == tramo]
            medias[k] += o["r"].sum()
            pesos[k] += len(o)
    return list(medias / np.maximum(pesos, 1))


def evaluar_panel(nombre, syms):
    rej = HP.REJILLA[nombre]
    filas = []
    for vals in itertools.product(*rej.values()):
        p = dict(zip(rej, vals))
        ops = correr_panel(nombre, p, syms)
        filas.append((p, M.por_tramo(ops), ops))
    elegida = max(filas, key=lambda x: x[1]["train"]["r"])
    p, t, ops = elegida
    rob = float(np.mean([x[1]["val"]["r_op"] > 0 for x in filas]))
    rob_tr = float(np.mean([x[1]["train"]["r_op"] > 0 for x in filas]))
    tv = ops[ops["t"].map(M.tramo_de) == "val"] if len(ops) else ops
    res = dict(h=nombre, params=p, train=t["train"], val=t["val"], robustez_val=round(rob, 2), robustez_train=round(rob_tr, 2),
               monedas=int(ops["sym"].nunique()) if len(ops) else 0, fechas_val=int(tv["t"].dt.normalize().nunique()) if len(tv) else 0,
               val_monedas_pos=f"{int((tv.groupby('sym')['r'].mean() > 0).sum())}/{int(tv['sym'].nunique())}" if len(tv) else "0/0")
    gana = None
    if t["val"]["n"] >= 30 and t["val"]["r_op"] > 0:
        az = azar_panel(nombre, p, syms)
        gana = int(sum(t["val"]["r_op"] > a for a in az))
        res["azar_val_media"] = round(float(np.mean(az)), 4)
    res["gana_azar"] = gana
    f = []
    tr, va = t["train"], t["val"]
    if tr["n"] < 100: f.append("<100 ops train")
    if tr["r_op"] <= 0: f.append("train ≤ 0")
    elif tr["pf"] < 1.1: f.append(f"train débil (PF {tr['pf']})")
    if va["r_op"] <= 0: f.append("val ≤ 0")
    if va["n"] < 30: f.append("<30 ops val")
    if va["pf"] < 1.15: f.append(f"PF val {va['pf']}")
    if gana is not None and gana < 16: f.append(f"azar {gana}/20")
    if rob < 0.5: f.append(f"rejilla val {rob:.0%}")
    if rob_tr < 0.5: f.append(f"rejilla train {rob_tr:.0%}")
    res["fallos"] = f
    res["veredicto"] = "CANDIDATA" if not f else ("prometedora" if va["r_op"] > 0 and tr["r_op"] > 0 else "descartada")
    return res


if __name__ == "__main__":
    if sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    syms = monedas()
    print(f"{len(syms)} monedas: {' '.join(syms)}")
    for nombre in [h for h in HP.H if any(h.startswith(a) for a in sys.argv[1:])]:
        t0 = time.time()
        r = evaluar_panel(nombre, syms)
        with open(JSONL, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
        tr, va = r["train"], r["val"]
        print(f"{nombre:<36} {r['veredicto']:<11} tr {tr['n']:>5} {tr['r_op']:+.3f} PF {tr['pf']:.2f} | va {va['n']:>4} {va['r_op']:+.3f} "
              f"PF {va['pf']:.2f} fechas {r['fechas_val']} mon+ {r['val_monedas_pos']} | azar {r['gana_azar']} rej {r['robustez_val']:.0%}/{r['robustez_train']:.0%} "
              f"{r['params']} ({time.time() - t0:.0f}s)", flush=True)
