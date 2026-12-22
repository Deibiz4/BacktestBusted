#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Descarga de los datos que necesita la bateria 3 (estrategias/BATERIA_3_2026_10.md).

  - Fear & Greed real (alternative.me), diario desde 2018-02.
  - DVOL de BTC y ETH (Deribit, volatilidad implicita a 30 dias), diario desde 2021-03.
  - COT de la CFTC (Traders in Financial Futures): futuros de bitcoin del CME (codigo 133741), semanal desde 2018.
  - Velas de 15 minutos de los futuros de Binance (data.binance.vision) para las 32 monedas, desde 2020-10.

Salida en scratch/data_externos/ y scratch/data_15m/.
Uso: python scripts/auditoria/bateria/datos_externos.py [fng dvol cot 15m]
"""
from __future__ import annotations

import io
import json
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[3]
EXT = ROOT / "scratch" / "data_externos"
M15 = ROOT / "scratch" / "data_15m"
sys.path.insert(0, str(ROOT / "scripts" / "auditoria"))
import keltner_universo_ampliado as ku  # noqa: E402

# nombres antiguos en Binance (el historico anterior al cambio de ticker esta con el nombre viejo)
ANTIGUOS = {"POL": ["MATIC"], "RENDER": ["RNDR"]}


def fng():
    d = requests.get("https://api.alternative.me/fng/?limit=0&format=json", timeout=60).json()["data"]
    df = pd.DataFrame({"dt": pd.to_datetime([int(x["timestamp"]) for x in d], unit="s"), "fng": [int(x["value"]) for x in d]})
    df.sort_values("dt").to_csv(EXT / "fear_greed.csv", index=False)
    print(f"fear & greed: {len(df)} dias {df.dt.min():%Y-%m-%d} -> {df.dt.max():%Y-%m-%d}")


def dvol():
    for moneda in ("BTC", "ETH"):
        filas, fin = [], int(time.time() * 1000)
        ini = int(pd.Timestamp("2021-01-01").timestamp() * 1000)
        while True:
            r = requests.get("https://www.deribit.com/api/v2/public/get_volatility_index_data",
                             params={"currency": moneda, "start_timestamp": ini, "end_timestamp": fin, "resolution": "1D"}, timeout=60).json()["result"]
            filas += r["data"]
            if not r.get("continuation"):
                break
            fin = r["continuation"]
        df = pd.DataFrame(filas, columns=["ts", "open", "high", "low", "close"]).drop_duplicates("ts").sort_values("ts")
        df.insert(0, "dt", pd.to_datetime(df.pop("ts"), unit="ms"))
        df.to_csv(EXT / f"dvol_{moneda.lower()}.csv", index=False)
        print(f"dvol {moneda}: {len(df)} dias {df.dt.min():%Y-%m-%d} -> {df.dt.max():%Y-%m-%d}")


def cot():
    trozos = []
    for anio in range(2018, pd.Timestamp.now().year + 1):
        r = requests.get(f"https://www.cftc.gov/files/dea/history/fut_fin_txt_{anio}.zip", timeout=120)
        if r.status_code != 200:
            print(f"  cot {anio}: {r.status_code}")
            continue
        z = zipfile.ZipFile(io.BytesIO(r.content))
        d = pd.read_csv(z.open(z.namelist()[0]), low_memory=False)
        d.columns = [c.strip() for c in d.columns]
        trozos.append(d[d["CFTC_Contract_Market_Code"].astype(str).str.strip() == "133741"])
    d = pd.concat(trozos)
    col = lambda pat: [c for c in d.columns if pat in c and "Spread" not in c and "Change" not in c and "Pct" not in c and "Traders" not in c]
    out = pd.DataFrame({"dt": pd.to_datetime(d["Report_Date_as_YYYY-MM-DD"]),
                        "oi": d["Open_Interest_All"].astype(float),
                        "lev_largo": d[col("Lev_Money_Positions_Long")[0]].astype(float),
                        "lev_corto": d[col("Lev_Money_Positions_Short")[0]].astype(float),
                        "am_largo": d[col("Asset_Mgr_Positions_Long")[0]].astype(float),
                        "am_corto": d[col("Asset_Mgr_Positions_Short")[0]].astype(float),
                        "dealer_largo": d[col("Dealer_Positions_Long")[0]].astype(float),
                        "dealer_corto": d[col("Dealer_Positions_Short")[0]].astype(float)})
    out = out.drop_duplicates("dt").sort_values("dt")
    out.to_csv(EXT / "cot_btc_cme.csv", index=False)
    print(f"cot: {len(out)} semanas {out.dt.min():%Y-%m-%d} -> {out.dt.max():%Y-%m-%d}")


def _mes(sym, mes):
    url = f"https://data.binance.vision/data/futures/um/monthly/klines/{sym}USDT/15m/{sym}USDT-15m-{mes}.zip"
    for intento in range(4):
        try:
            r = requests.get(url, timeout=120)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            z = zipfile.ZipFile(io.BytesIO(r.content))
            d = pd.read_csv(z.open(z.namelist()[0]), header=None)
            if not str(d.iloc[0, 0]).isdigit():
                d = d.iloc[1:]
            d = d.iloc[:, :6].astype(float)
            d.columns = ["timestamp", "open", "high", "low", "close", "volume"]
            return d
        except Exception:
            time.sleep(2 + 3 * intento)
    print(f"  fallo {sym} {mes}")
    return None


def velas_15m(sym):
    destino = M15 / f"{sym}_15m.csv"
    if destino.exists():
        return
    meses = [p.strftime("%Y-%m") for p in pd.period_range("2020-10", pd.Timestamp.now() - pd.offsets.MonthBegin(1), freq="M")]
    trozos = []
    for nombre in ANTIGUOS.get(sym, []) + [sym]:
        for m in meses:
            d = _mes(nombre, m)
            if d is not None:
                trozos.append(d)
    if not trozos:
        print(f"  {sym}: sin datos")
        return
    d = pd.concat(trozos).drop_duplicates("timestamp").sort_values("timestamp")
    d["timestamp"] = d["timestamp"].astype("int64")
    d.to_csv(destino, index=False)
    print(f"  {sym}: {len(d)} velas de 15 m desde {pd.to_datetime(d.timestamp.iloc[0], unit='ms'):%Y-%m}", flush=True)


def main(que):
    EXT.mkdir(parents=True, exist_ok=True)
    M15.mkdir(parents=True, exist_ok=True)
    if "fng" in que:
        fng()
    if "dvol" in que:
        dvol()
    if "cot" in que:
        cot()
    if "15m" in que:
        with ThreadPoolExecutor(6) as ex:
            list(ex.map(velas_15m, ku.universo()))


if __name__ == "__main__":
    main(sys.argv[1:] or ["fng", "dvol", "cot", "15m"])
