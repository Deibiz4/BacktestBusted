#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Fase 3 – bucle de pruebas. Para cada hipótesis:
  1. Recorre su rejilla (≤ 3 parámetros) SOLO con datos anteriores al test final.
  2. Elige la configuración por R total en ENTRENAMIENTO (mínimo 100 operaciones ahí).
  3. Mide esa configuración en VALIDACIÓN, más la robustez (% de la rejilla positiva en validación) y el control al azar
     (mismas señales en velas al azar de validación, 20 sorteos).
  4. Veredicto: CANDIDATA si es positiva en train y val, PF val ≥ 1,15, ≥ 30 ops en val, gana al azar ≥ 16/20 y ≥ 50 %
     de la rejilla positiva en val. «prometedora» si es positiva en val pero falla algo de lo anterior.
Guarda cada resultado en resultados.jsonl y rehace RESULTADOS.md.
Uso: python bucle.py [H01 H05 ...]   (sin argumentos: todas las que falten)
"""
from __future__ import annotations

import itertools
import json
import sys
import time
import traceback
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import hipotesis as HP  # noqa: E402
for _m in ("hipotesis2", "hipotesis_extra", "hipotesis3", "hipotesis5"):
    try:
        __import__(_m)
    except ModuleNotFoundError:
        pass
import motor_sol as M  # noqa: E402

JSONL = AQUI / "resultados.jsonl"


def correr(spec):
    sl = spec.get("salida_lado")
    if sl is not None and spec.get("salida_racha"):
        x = pd.Series(sl)
        sl = np.where(x == x.shift(1), x, 0)
    ops = M.simular(spec["d"], np.asarray(spec["senal"]), spec["reglas"], salida=spec.get("salida"),
                    horas_vela=spec["hv"], salida_lado=sl, coste_lado=M.COSTE_LADO * spec.get("coste_mult", 1.0))
    if spec.get("peso") is not None and len(ops):
        pos = {t: i for i, t in enumerate(spec["d"].index)}
        w = np.array([spec["peso"][pos[t]] for t in ops["t"]])
        ops = ops.assign(r=ops["r"] * w, r_bruto=ops["r_bruto"] * w)
        ops = ops[w > 0]
    return ops, sl


def evaluar(nombre, sym="SOL", azar=True):
    f = HP.H[nombre]
    rej = HP.REJILLA[nombre]
    claves = list(rej)
    filas = []
    for vals in itertools.product(*rej.values()):
        p = dict(zip(claves, vals))
        spec = f(p, sym)
        ops, _ = correr(spec)
        t = M.por_tramo(ops)
        filas.append((p, t))
    validas = [x for x in filas if x[1]["train"]["n"] >= 100]
    pocas = not validas
    elegida = max(validas or filas, key=lambda x: x[1]["train"]["r"])
    p, t = elegida
    rob = float(np.mean([x[1]["val"]["r_op"] > 0 for x in filas]))
    res = dict(h=nombre, sym=sym, rara=getattr(f, "rara", False), params=p, train=t["train"], val=t["val"],
               robustez_val=round(rob, 2), rejilla=len(filas), pocas_ops=pocas)
    gana = None
    if azar and t["val"]["n"] >= 30 and t["val"]["r_op"] > 0:
        spec = f(p, sym)
        _, sl = correr(spec)
        az = M.azar(spec["d"], np.asarray(spec["senal"]), spec["reglas"], salida=spec.get("salida"),
                    horas_vela=spec["hv"], salida_lado=sl, coste_lado=M.COSTE_LADO * spec.get("coste_mult", 1.0))
        gana = int(sum(t["val"]["r_op"] > a for a in az))
        res["azar_val_media"] = round(float(np.mean(az)), 4)
    res["gana_azar"] = gana
    tr, va = t["train"], t["val"]
    fallos = []
    if pocas:
        fallos.append("<100 ops train")
    if tr["r_op"] <= 0:
        fallos.append("train ≤ 0")
    elif tr["pf"] < 1.1:
        fallos.append(f"train débil (PF {tr['pf']})")             # puerta añadida el 14-dic (caso H57)
    rob_tr = float(np.mean([x[1]["train"]["r_op"] > 0 for x in filas]))
    if rob_tr < 0.5:
        fallos.append(f"rejilla train {rob_tr:.0%}")
    if va["r_op"] <= 0:
        fallos.append("val ≤ 0")
    if va["n"] < 30:
        fallos.append("<30 ops val")
    if va["pf"] < 1.15:
        fallos.append(f"PF val {va['pf']}")
    if gana is not None and gana < 16:
        fallos.append(f"azar {gana}/20")
    if rob < 0.5:
        fallos.append(f"rejilla {rob:.0%}")
    res["fallos"] = fallos
    res["veredicto"] = "CANDIDATA" if not fallos else ("prometedora" if va["r_op"] > 0 and tr["r_op"] > 0 else "descartada")
    return res


def guardar(res):
    with open(JSONL, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(res, ensure_ascii=False, default=str) + "\n")


def leer():
    if not JSONL.exists():
        return []
    out = {}
    for ln in JSONL.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            r = json.loads(ln)
            out[(r["h"], r["sym"])] = r                        # la última versión de cada una manda
    return list(out.values())


def tabla_md():
    rs = leer()
    orden = {"CANDIDATA": 0, "prometedora": 1, "descartada": 2}
    rs.sort(key=lambda r: (orden[r["veredicto"]], -r["val"]["r_op"]))
    L = ["# RESULTADOS (fase 3)", "",
         "**Cómo leer la tabla**",
         "- Todo con costes (0,07 % por lado más funding).",
         "- La configuración se elige SOLO con entrenamiento (2020-08 → 2024-03). Validación: 2024-03 → 2025-06.",
         "- **El test final (2025-06 → 2026-08) no se ha mirado.**",
         "- R/op = beneficio medio por operación en unidades de riesgo. DD = caída máxima en R.",
         "- «Azar» = cuántos de 20 sorteos con las mismas señales en velas al azar quedan por debajo.",
         "- «Rejilla» = % de configuraciones positivas en validación.", "",
         f"Probadas: **{len(rs)}** · candidatas: **{sum(r['veredicto'] == 'CANDIDATA' for r in rs)}** · "
         f"prometedoras: **{sum(r['veredicto'] == 'prometedora' for r in rs)}** · raras: {sum(r['rara'] for r in rs)}", "",
         "| Hipótesis | Activo | Config. | Train n · R/op · PF | Val n · R/op · PF · DD | Azar | Rejilla | Veredicto | Por qué |",
         "|---|---|---|---|---|---|---|---|---|"]
    for r in rs:
        tr, va = r["train"], r["val"]
        az = "—" if r.get("gana_azar") is None else f"{r['gana_azar']}/20"
        por = r.get("nota") or ("; ".join(r["fallos"]) if r["fallos"] else "pasa todas las puertas")
        L.append(f"| {r['h']}{' ★' if r['rara'] else ''} | {r['sym']} | {json.dumps(r['params'], ensure_ascii=False)} | "
                 f"{tr['n']} · {tr['r_op']:+.3f} · {tr['pf']} | {va['n']} · {va['r_op']:+.3f} · {va['pf']} · {va['dd']} | "
                 f"{az} | {r['robustez_val']:.0%} | {r['veredicto']} | {por} |")
    (AQUI / "RESULTADOS.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    hechas = {r["h"] for r in leer() if r["sym"] == "SOL"}
    pedidas = [h for h in HP.H if any(h.startswith(a) for a in sys.argv[1:])] if len(sys.argv) > 1 else [h for h in HP.H if h not in hechas]
    for nombre in pedidas:
        t0 = time.time()
        try:
            res = evaluar(nombre)
        except Exception:
            print(f"{nombre}: ERROR\n{traceback.format_exc()}")
            continue
        guardar(res)
        tr, va = res["train"], res["val"]
        print(f"{nombre:<38} {res['veredicto']:<11} tr {tr['n']:>4} {tr['r_op']:+.3f} | va {va['n']:>4} {va['r_op']:+.3f} PF {va['pf']:.2f} "
              f"| azar {res['gana_azar']} rej {res['robustez_val']:.0%} {res['params']} ({time.time() - t0:.0f}s)", flush=True)
        tabla_md()
