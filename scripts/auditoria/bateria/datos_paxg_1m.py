#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""(7-dic-2026) Velas de 1 min de PAXGUSDT (oro tokenizado, sigue al XAUUSD) de data.binance.vision, para probar
estrategias intradía de oro (Dukascopy devolvía 503). Salida: scratch/data_paxg_1m.pkl (dt en UTC, sin zona)."""
import io
import zipfile
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[3]
SALIDA = ROOT / "scratch" / "data_paxg_1m.pkl"
partes = []
for mes in pd.date_range("2020-01-01", "2026-10-01", freq="MS"):
    url = f"https://data.binance.vision/data/spot/monthly/klines/PAXGUSDT/1m/PAXGUSDT-1m-{mes:%Y-%m}.zip"
    r = requests.get(url, timeout=60)
    if r.status_code != 200:
        print(mes.date(), r.status_code)
        continue
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        x = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=range(6))
    x.columns = ["t", "open", "high", "low", "close", "volume"]
    x["t"] = x["t"].where(x["t"] < 1e14, x["t"] // 1000)     # desde 2025 Binance da microsegundos
    partes.append(x)
d = pd.concat(partes)
d.insert(0, "dt", pd.to_datetime(d.pop("t"), unit="ms"))
d = d.drop_duplicates("dt").sort_values("dt").reset_index(drop=True)
d.to_pickle(SALIDA)
print(len(d), d.dt.iloc[0], d.dt.iloc[-1], d.close.iloc[-1])
