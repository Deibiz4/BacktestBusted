#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Test final (11-jun-2025 → fin) UNA vez sobre la selección de panel congelada (seleccion_panel_congelada.json).
Parámetros elegidos en entrenamiento del panel; sin reoptimizar. DD de cartera: operaciones ordenadas por cierre,
cada una pesada 1/concurrencia media (como repartir el riesgo entre las posiciones abiertas a la vez)."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import hipotesis as HP, motor_sol as M, panel  # noqa
if sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")
sel = json.loads((AQUI / "seleccion_panel_congelada.json").read_text(encoding="utf-8"))
HP.CORTE = pd.Timestamp("2100-01-01")
syms = panel.monedas()
out = {}
for h, info in sel["elegidas"].items():
    p = info["params"]
    ops = panel.correr_panel(h, p, syms)
    t = M.por_tramo(ops, incluir_test=True)
    te_ops = ops[ops["t"] >= M.VAL_FIN].sort_values("t_fin")
    # concurrencia media en el test
    dias = pd.date_range(M.VAL_FIN, te_ops["t_fin"].max(), freq="1D")
    conc = np.mean([((te_ops["t"] <= d) & (te_ops["t_fin"] > d)).sum() for d in dias]) or 1
    eq = np.cumsum(te_ops["r"].to_numpy() / max(conc, 1))
    dd = float((np.maximum.accumulate(np.concatenate([[0], eq]))[1:] - eq).max())
    az = panel.azar_panel(h, p, syms, tramo="test")
    te = t["test"]
    pos = te_ops.groupby("sym")["r"].mean()
    sol = M.metricas(te_ops[te_ops["sym"] == "SOL"])
    out[h] = dict(params=p, train=t["train"], val=t["val"], test=te, dd_cartera_R=round(dd, 1), concurrencia=round(float(conc), 1),
                  r_cartera_total=round(float(eq[-1]), 1), gana_azar=int(sum(te["r_op"] > a for a in az)), azar_media=round(float(np.mean(az)), 4),
                  monedas_pos=f"{int((pos > 0).sum())}/{len(pos)}", sol_test=sol,
                  cumple=bool(te["pf"] > 1.3 and dd < 20 and te["n"] >= 30))
    print(f"{h:<34} TEST n {te['n']:>5} R/op {te['r_op']:+.3f} PF {te['pf']:.2f} | cartera R {eq[-1]:+.1f} DD {dd:.1f} (conc {conc:.1f}) "
          f"| azar {out[h]['gana_azar']}/20 | monedas+ {out[h]['monedas_pos']} | SOL {sol['n']} {sol['r_op']:+.3f} PF {sol['pf']} | cumple {out[h]['cumple']}", flush=True)
    ops.to_csv(AQUI / f"ops_panel_{h}.csv", index=False)
(AQUI / "final_panel.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
