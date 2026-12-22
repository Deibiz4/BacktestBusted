#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""(7-dic-2026) UT Bot de TradeIQ en BTC 4H SOLO EN LARGOS frente a ambos lados y frente a comprar y mantener."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI))
import motor as M  # noqa: E402
import ut_bot as U  # noqa: E402

datos = M.Datos.de("4H")
btc = datos.df["BTC"]
print("=== Réplica del Pine en BTC 4H (1 % de riesgo, guardas, comisión)")
for desde in ("2018-01-01", "2021-01-01"):
    for nombre, lados in (("ambos", (1, -1)), ("solo largos", (1,)), ("solo cortos", (-1,))):
        ops, eq = U.replica_btc(btc, desde, lados=lados)
        ops["año"] = pd.to_datetime(ops.cerrada).dt.year
        caida = (lambda x: float((np.maximum.accumulate(x) - x).max()))(np.cumsum(ops.r.to_numpy()))
        print(f"desde {desde[:4]} · {nombre:11s}: {len(ops):3d} ops · PF {U.pf(ops.pnl):.2f} · 10.000 → {eq:,.0f} $ · "
              f"{ops.r.sum():+.1f} R · caída máx {caida:.1f} R · 2025-26: {ops[ops.año >= 2025].r.sum():+.1f} R")
        if desde == "2021-01-01":
            print("     por año (R):", {int(k): round(v, 1) for k, v in ops.groupby("año").r.sum().items()})
for desde in ("2018-01-01", "2021-01-01", "2025-01-01"):
    x = btc[btc.dt >= desde]
    print(f"Comprar y mantener BTC desde {desde[:4]}: {x.close.iloc[-1] / x.open.iloc[0] * 100 - 100:+.0f} %")

print("\n=== Listón (motor de la batería, cupo 4, comisión y funding) · solo largos")
p = dict(key=3.0, atr=10, vol=1.2, sl=2.0)
rejilla = {f"key{k} atr{a} vol{v} sl{s}": dict(key=k, atr=a, vol=v, sl=s)
           for k in (2.0, 3.0, 4.0) for a in (10, 14) for v in (0, 1.2) for s in (1.5, 2.0, 3.0)}
sal = M.Salida()
for nombre, solo in (("Solo BTC", {"BTC"}), ("32 monedas", None)):
    print(f"\n  {nombre}")
    sen = U.generar(datos, p, solo, lados=(1,))
    r = M.cartera(datos, sen, sal)
    for tr in ("train", "val", "test"):
        x = M.resumen(r, tr)
        zs = [M.resumen(M.cartera(datos, sen, sal, eventos=U.azar(sen, datos, s)), tr)["r_op"] for s in range(M.SEMILLAS)]
        print(f"    {tr:5s} {x['n']:5d} ops {x['r']:+8.1f} R {x['r_op']:+.3f} R/op PF {x['pf']} acierto {x['wr']} % "
              f"caída {x['dd']} R | azar {np.mean(zs):+.3f}, gana {sum(x['r_op'] > z for z in zs)}/20")
    print("    Sharpe deflactado (val+test, 161 ideas):",
          M.sharpe_deflactado([rr for t, _, _, rr in r if M.tramo(t) != "train"], 161))
    res = {k: M.cartera(datos, U.generar(datos, q, solo, lados=(1,)), sal) for k, q in rejilla.items()}
    for tr in ("val", "test"):
        print(f"    rejilla de {len(res)}: {np.mean([M.resumen(v, tr)['r'] > 0 for v in res.values()]) * 100:.0f} % positivas en {tr}")
