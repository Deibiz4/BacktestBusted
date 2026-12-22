#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test final (20 % último: 2025-06-11 → fin de datos). Se ejecuta UNA vez sobre la selección congelada en
seleccion_congelada.json (escrita ANTES de mirar el test). Parámetros = los elegidos con entrenamiento; no se reoptimiza.
Además: control al azar en el test, las mismas reglas en otros activos en el test (información, no selección) y
un walk-forward que continúa dentro del test (reoptimizando con los 2 años anteriores, como haría un bot en vivo).
Escribe final.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import bucle  # noqa: E402
import hipotesis as HP  # noqa: E402
import motor_sol as M  # noqa: E402
import validar  # noqa: E402

SEL = AQUI / "seleccion_congelada.json"


def main():
    sel = json.loads(SEL.read_text(encoding="utf-8"))
    HP.CORTE = pd.Timestamp("2100-01-01")          # a partir de aquí se ven los datos completos
    out = {}
    for h, info in sel["elegidas"].items():
        p = info["params"]
        spec = HP.H[h](p, "SOL")
        ops, sl = bucle.correr(spec)
        t = M.por_tramo(ops, incluir_test=True)
        az = M.azar(spec["d"], np.asarray(spec["senal"]), spec["reglas"], salida=spec.get("salida"), horas_vela=spec["hv"],
                    tramo="test", salida_lado=sl)
        te = t["test"]
        otros = {}
        for s in validar.OTROS:
            try:
                o2, _ = bucle.correr(HP.H[h](p, s))
                otros[s] = M.metricas(o2[o2["t"] >= M.VAL_FIN])
            except Exception as e:
                otros[s] = {"error": str(e)[:60]}
        # walk-forward que sigue dentro del test
        M_VAL = M.VAL_FIN
        M.VAL_FIN = pd.Timestamp("2100-01-01")
        try:
            wf, ven = validar.walk_forward(h)
        finally:
            M.VAL_FIN = M_VAL
        ven_test = [v for v in ven if pd.Timestamp(v["hasta"]) > M_VAL]
        cumple = te["pf"] > 1.3 and te["dd"] < 20 and te["n"] >= 30
        out[h] = dict(params=p, train=t["train"], val=t["val"], test=te, azar_test_media=round(float(np.mean(az)), 4),
                      gana_azar_test=int(sum(te["r_op"] > a for a in az)), otros_test=otros,
                      otros_test_pos=f"{sum(1 for v in otros.values() if v.get('n', 0) >= 10 and v['r_op'] > 0)}/"
                                     f"{sum(1 for v in otros.values() if v.get('n', 0) >= 10)}",
                      wf_ventanas_test=ven_test, cumple_terminado=cumple)
        print(f"{h:<36} TEST n {te['n']:>3} R/op {te['r_op']:+.3f} PF {te['pf']:.2f} DD {te['dd']:>5} WR {te['wr']}% "
              f"| azar {out[h]['gana_azar_test']}/20 | otros {out[h]['otros_test_pos']} | cumple {cumple}", flush=True)
        ops.to_csv(AQUI / f"ops_{h}.csv", index=False)
    (AQUI / "final.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    if sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    main()
