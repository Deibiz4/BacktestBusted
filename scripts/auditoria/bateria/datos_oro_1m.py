#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""(7-dic-2026) Velas de 1 min del oro (XAUUSD) de Dukascopy, de lo más nuevo a lo más viejo, con la caché por día de
datos_acciones_1m.py (scratch/dukascopy_min_cache/XAUUSD/). Montado: scratch/data_oro_1m.pkl (dt en UTC, sin zona).
Uso: python datos_oro_1m.py [--desde 2022-01-01] | --montar"""
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datos_acciones_1m as D  # noqa: E402

DUK = "XAUUSD"
SALIDA = D.ROOT / "scratch" / "data_oro_1m.pkl"


def descargar(desde):
    d = date(2026, 10, 31)
    n = 0
    while d >= desde:
        if d.weekday() != 5:        # sábado sin mercado
            while not D.bajar_dia(DUK, d):
                time.sleep(20)
            n += 1
            if n % 50 == 0:
                print(f"  {d}", flush=True)
        d -= timedelta(days=1)


def montar():
    partes = []
    for p in sorted((D.CACHE / DUK).glob("*.csv")):
        x = pd.read_csv(p)
        if len(x):
            x["dt"] = pd.Timestamp(p.stem) + pd.to_timedelta(x.pop("s"), unit="s")
            partes.append(x)
    d = pd.concat(partes).sort_values("dt").reset_index(drop=True)
    for k in ("open", "close", "low", "high"):
        d[k] = d[k] / D.ESCALA
    d = d.rename(columns={"vol": "volume"})[["dt", "open", "high", "low", "close", "volume"]]
    d.to_pickle(SALIDA)
    print(len(d), d.dt.iloc[0], d.dt.iloc[-1], d.close.iloc[-1])


if __name__ == "__main__":
    if "--montar" not in sys.argv:
        desde = date.fromisoformat(sys.argv[sys.argv.index("--desde") + 1]) if "--desde" in sys.argv else date(2022, 1, 1)
        descargar(desde)
    montar()
