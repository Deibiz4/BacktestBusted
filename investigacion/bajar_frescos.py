#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Descarga la RESERVA FRESCA: velas de 1 h de Binance (spot, la misma fuente que scratch/data_1h) y funding de futuros
desde el final de los ficheros actuales hasta ayer. Se guarda aparte en investigacion/datos_frescos/ y NO se usa
hasta el veredicto final de la ronda 5. API pública, sin credenciales.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd
import requests

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import motor_sol as M  # noqa: E402
import panel  # noqa: E402

OUT = AQUI / "datos_frescos"
OUT.mkdir(exist_ok=True)
S = requests.Session()
S.headers["User-Agent"] = "research-client"


def velas(sym, desde_ms, hasta_ms):
    filas = []
    t = desde_ms
    while t < hasta_ms:
        r = S.get("https://api.binance.com/api/v3/klines", params=dict(symbol=f"{sym}USDT", interval="1h", startTime=t, endTime=hasta_ms, limit=1000), timeout=20)
        if r.status_code != 200:
            print(sym, r.status_code, r.text[:80])
            return None
        x = r.json()
        if not x:
            break
        filas += [(k[0], float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5])) for k in x]
        t = x[-1][0] + 3600_000
        time.sleep(0.2)
    return pd.DataFrame(filas, columns=["timestamp", "open", "high", "low", "close", "volume"])


def funding(sym, desde_ms, hasta_ms):
    r = S.get("https://fapi.binance.com/fapi/v1/fundingRate", params=dict(symbol=f"{sym}USDT", startTime=desde_ms, endTime=hasta_ms, limit=1000), timeout=20)
    if r.status_code != 200:
        return None
    return pd.DataFrame([(int(k["fundingTime"]), float(k["fundingRate"])) for k in r.json()], columns=["fundingTime", "fundingRate"])


if __name__ == "__main__":
    hasta = int(pd.Timestamp("2026-12-14").timestamp() * 1000)
    for s in panel.monedas():
        p = M.DATOS / "data_1h" / f"{s}_1h.csv"
        ult = int(pd.read_csv(p, usecols=[0]).iloc[-1, 0])
        v = velas(s, ult + 3600_000, hasta)
        f = funding(s, ult + 1, hasta)
        if v is not None:
            v.to_csv(OUT / f"{s}_1h.csv", index=False)
        if f is not None:
            f.to_csv(OUT / f"{s}USDT_funding.csv", index=False)
        print(s, pd.Timestamp(ult, unit="ms"), "→", 0 if v is None else len(v), "velas,", 0 if f is None else len(f), "funding", flush=True)
