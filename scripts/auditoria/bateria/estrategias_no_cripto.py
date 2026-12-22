#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Las estrategias aprobadas en cripto, SIN TOCAR sus reglas, en los mercados no cripto del dex xyz de Hyperliquid
(indices, petroleo, metales y acciones). Velas de Dukascopy desde 2016 (datos_no_cripto.py). Mismo motor, tramos y
liston; la rejilla son solo vecinos de la configuracion de cripto (elegidos con entrenamiento).

Uso: python scripts/auditoria/bateria/estrategias_no_cripto.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor as M  # noqa: E402
import ideas_nuevas as N  # noqa: E402
import filtro_tendencia_posthoc as FT  # noqa: E402
import estrategias_bateria3 as B3  # noqa: E402

DIR = M.ROOT / "scratch" / "data_no_cripto"
GRUPOS = {"indices": ["SP500", "XYZ100"], "materias": ["CL", "BRENTOIL", "GOLD", "SILVER"],
          "acciones": ["NVDA", "MU", "AMD", "INTC", "TSLA", "META", "GOOGL", "AAPL", "MSFT", "AMZN"]}


class DatosNC:
    def __init__(self, marco, syms):
        self.marco, self.horas = marco, {"NC4H": 4, "NC1H": 1}[marco]
        self.df = {}
        for s in syms:
            p = DIR / f"{s}_1h.csv"
            if not p.exists():
                continue
            d = pd.read_csv(p, parse_dates=["dt"])
            if self.marco == "NC4H":
                d = d.set_index("dt").resample("4h").agg({"open": "first", "high": "max", "low": "min", "close": "last",
                                                         "volume": "sum"}).dropna(subset=["close"]).reset_index()
            if len(d) > 400:
                self.df[s] = d.reset_index(drop=True)
        self.pos = {s: {t: k for k, t in enumerate(d["dt"])} for s, d in self.df.items()}
        self.arr = {s: (d["high"].to_numpy(float), d["low"].to_numpy(float), d["close"].to_numpy(float), M.bh.atr_rma(d))
                    for s, d in self.df.items()}


def rejillas(m4, m1):
    return {
        "keltner_4h": ("Keltner 4H (reglas de cripto)", N.gen_keltner,
                       {f"{m4} SL{sl}/TP{tp}": (m4, {"sl": sl, "tp": tp}) for sl, tp in ((2.0, 6.0), (2.5, 6.0), (3.0, 6.0), (2.5, 4.0))}),
        "ichimoku_4h": ("Ichimoku 4H (reglas de cripto)", N.gen_ichimoku,
                        {f"{m4} SL{sl}/TP{tp}": (m4, {"sl": sl, "tp": tp}) for sl, tp in ((2.0, 4.0), (1.5, 3.0), (2.5, 5.0), (2.0, 6.0))}),
        "keltner_1h": ("Keltner 1H (reglas de cripto)", N.gen_keltner,
                       {f"{m1} SL{sl}/TP{tp}": (m1, {"sl": sl, "tp": tp}) for sl, tp in ((2.0, 6.0), (2.5, 6.0), (3.0, 6.0), (2.5, 4.0))}),
        "mom_st_ema200": ("MomST + EMA200 4H", FT.con_ema200(B3.FAMILIAS["mom_st"]["gen"]),
                          {f"{m4} SL{sl}/TP{tp}": (m4, {"sl": sl, "tp": tp, "velas": 50}) for sl, tp in ((1.0, 2.5), (1.5, 3.0), (2.0, 4.0))}),
    }


def main():
    resumen = []
    for grupo, syms in [("todos", sum(GRUPOS.values(), []))] + list(GRUPOS.items()):
        m4, m1 = f"NC4H", f"NC1H"
        M.Datos._cache[m4] = DatosNC("NC4H", syms)
        M.Datos._cache[m1] = DatosNC("NC1H", syms)
        if len(M.Datos._cache[m4].df) < 2:
            print(f"######## {grupo}: sin datos suficientes todavia, se salta", flush=True)
            continue
        print(f"\n######## {grupo}: {sorted(M.Datos._cache[m4].df)}", flush=True)
        for k, (titulo, gen, rej) in rejillas(m4, m1).items():
            out = M.estudiar(f"{titulo} — {grupo}", rej, gen, verbose=False)
            t = out["tramos"]
            linea = (f"  >> {grupo:<9} {k:<14} {out['elegido']:<18} train {t['train']['r']:+7.1f} R | val {t['val']['r']:+7.1f} R "
                     f"({t['val']['gana_al_azar']}/20) | test {t['test']['r']:+7.1f} R ({t['test']['gana_al_azar']}/20) | "
                     f"rejilla+ {out['vecinos_test_positivos_pct']}% | años {out['anios_train_positivos']} => {'PASA' if out['aprobada'] else 'no'}")
            print(linea, flush=True)
            resumen.append(linea)
            if grupo == "todos" or out["aprobada"]:
                M.escribir_carpeta(f"no_cripto/{grupo}_{k}", f"{titulo} — {grupo} (dex xyz de Hyperliquid)",
                                   f"Reglas aprobadas en cripto aplicadas sin cambios a {grupo} ({', '.join(sorted(M.Datos._cache[m4].df))}).",
                                   ["Mismas reglas que en cripto; la rejilla son vecinos de su configuración."], out,
                                   ["Datos: velas de 1 h de Dukascopy desde 2016 (CFD), agrupadas a 4 h cuando toca."])
                M.guardar_resultado(f"nc_{grupo}_{k}", out)
        M.Datos._cache.pop(m4, None)
        M.Datos._cache.pop(m1, None)
    print("\nRESUMEN\n" + "\n".join(resumen))


if __name__ == "__main__":
    main()
