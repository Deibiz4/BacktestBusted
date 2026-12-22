#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Velas de 1 h de los mercados no cripto que cotizan en el dex xyz de Hyperliquid (HIP-3), desde Dukascopy (2016-2026).
Reutiliza el descargador reanudable scratch/descargar_dukascopy_h1.py (cache por mes en scratch/dukascopy_cache).
Salida: scratch/data_no_cripto/<NOMBRE_HL>_1h.csv
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scratch"))
import descargar_dukascopy_h1 as D  # noqa: E402

D.escala = lambda s: 1e3        # indices, materias primas y acciones: 3 decimales
D.INICIO = (2016, 1)
D.FIN = (2026, 9)
SALIDA = ROOT / "scratch" / "data_no_cripto"
# nombre en Hyperliquid (dex xyz) -> instrumento de Dukascopy
MERCADOS = {"SP500": "USA500IDXUSD", "XYZ100": "USATECHIDXUSD", "CL": "LIGHTCMDUSD", "BRENTOIL": "BRENTCMDUSD",
            "GOLD": "XAUUSD", "SILVER": "XAGUSD", "NVDA": "NVDAUSUSD", "MU": "MUUSUSD", "AMD": "AMDUSUSD",
            "INTC": "INTCUSUSD", "TSLA": "TSLAUSUSD", "META": "FBUSUSD", "GOOGL": "GOOGLUSUSD", "AAPL": "AAPLUSUSD",
            "MSFT": "MSFTUSUSD", "AMZN": "AMZNUSUSD"}

if __name__ == "__main__":
    SALIDA.mkdir(parents=True, exist_ok=True)
    for hl, duk in MERCADOS.items():
        for intento in range(3):
            try:
                D.descargar_instrumento(duk)
                break
            except Exception as e:
                print(f"{hl}: reintento ({e})", flush=True)
        df = D.consolidar(duk)
        if df is None:
            print(f"{hl}: sin datos", flush=True)
            continue
        df["dt"] = df["dt"].dt.tz_localize(None)
        df.to_csv(SALIDA / f"{hl}_1h.csv", index=False)
        print(f"{hl:9s} {len(df):7,d} velas  {df['dt'].min():%Y-%m-%d} -> {df['dt'].max():%Y-%m-%d}", flush=True)
