#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Velas de 1 minuto de las 10 acciones de Dukascopy (las mismas de datos_no_cripto.py) para montar velas de 30, 45 y 60
minutos alineadas a la sesion de Nueva York (09:30-16:00), como las de TradingView en una accion del Nasdaq.

Por que: la estrategia DEMA 200 + SuperTrend (dema200_supertrend.py) se vende en velas de 45 min, y Dukascopy solo
publica velas de 1 min, de 1 h o diarias. Un fichero por dia y accion (~2.400 dias habiles desde 2017).

Descarga de lo mas nuevo a lo mas viejo, todas las acciones a la vez, para que validacion y test esten completos antes
que el entrenamiento. Reanudable: cache por dia en scratch/dukascopy_min_cache/<SYM>/<YYYY-MM-DD>.csv (vacio si no hay
mercado). Una sola sesion con keep-alive: con 8 sesiones en paralelo Dukascopy corta la conexion (27-oct-2026).

Uso:
  python scripts/auditoria/bateria/datos_acciones_1m.py            # descarga lo que falte
  python scripts/auditoria/bateria/datos_acciones_1m.py --montar   # solo agrupa la cache en 30/45/60 min
Salida: scratch/data_acciones_min/<SYM>_<30|45|60>m.csv (dt = inicio de la vela en hora de Nueva York, sin zona)
"""
from __future__ import annotations

import argparse
import lzma
import struct
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / "scratch" / "dukascopy_min_cache"
SALIDA = ROOT / "scratch" / "data_acciones_min"
# nombre en Hyperliquid (dex xyz) -> instrumento de Dukascopy, como en datos_no_cripto.py
ACCIONES = {"NVDA": "NVDAUSUSD", "MU": "MUUSUSD", "AMD": "AMDUSUSD", "INTC": "INTCUSUSD", "TSLA": "TSLAUSUSD",
            "META": "FBUSUSD", "GOOGL": "GOOGLUSUSD", "AAPL": "AAPLUSUSD", "MSFT": "MSFTUSUSD", "AMZN": "AMZNUSUSD"}
DESDE = date(2017, 2, 1)
ESCALA = 1e3
MARCOS = (30, 45, 60)


def _sesion():
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0", "Connection": "keep-alive"})
    return s


SESION = _sesion()


def bajar_dia(duk: str, d: date) -> bool:
    """Guarda el dia en la cache. False si hay que reintentar mas tarde."""
    global SESION
    p = CACHE / duk / f"{d:%Y-%m-%d}.csv"
    if p.exists():
        return True
    url = f"https://datafeed.dukascopy.com/datafeed/{duk}/{d.year}/{d.month - 1:02d}/{d.day:02d}/BID_candles_min_1.bi5"
    try:
        r = SESION.get(url, timeout=60)
    except Exception as e:  # corte del servidor: sesion nueva y esperar
        print(f"  {duk} {d}: {type(e).__name__}, espero", flush=True)
        SESION = _sesion()
        return False
    p.parent.mkdir(parents=True, exist_ok=True)
    if r.status_code == 404 or not r.content:
        p.write_text("s,open,close,low,high,vol\n")
        return True
    if r.status_code != 200:
        print(f"  {duk} {d}: HTTP {r.status_code}, espero", flush=True)
        return False
    crudo = lzma.decompress(r.content)
    filas = [struct.unpack(">5if", crudo[k:k + 24]) for k in range(0, len(crudo) - 23, 24)]
    df = pd.DataFrame(filas, columns=["s", "open", "close", "low", "high", "vol"])
    df[df["vol"] > 0].to_csv(p, index=False)
    return True


def descargar():
    dias = []
    d = date.today() - timedelta(days=1)
    while d >= DESDE:
        if d.weekday() < 5:
            dias.append(d)
        d -= timedelta(days=1)
    pendientes = [(duk, d) for d in dias for duk in ACCIONES.values() if not (CACHE / duk / f"{d:%Y-%m-%d}.csv").exists()]
    print(f"{len(pendientes)} dias por bajar ({len(ACCIONES)} acciones, {dias[-1]} -> {dias[0]})", flush=True)
    espera, t0 = 30, time.time()
    for k, (duk, d) in enumerate(pendientes):
        while not bajar_dia(duk, d):
            time.sleep(espera)
            espera = min(espera * 2, 900)
        espera = 30
        if k % 500 == 0:
            print(f"  {k}/{len(pendientes)} ({d}) {time.time() - t0:.0f} s", flush=True)
    print("descarga completa", flush=True)


def montar():
    SALIDA.mkdir(parents=True, exist_ok=True)
    for hl, duk in ACCIONES.items():
        partes = []
        for p in sorted((CACHE / duk).glob("*.csv")):
            df = pd.read_csv(p)
            if df.empty:
                continue
            df["dt"] = pd.Timestamp(p.stem) + pd.to_timedelta(df["s"], unit="s")
            partes.append(df)
        if not partes:
            print(f"{hl}: sin datos")
            continue
        m = pd.concat(partes, ignore_index=True)
        m["dt"] = m["dt"].dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.tz_localize(None)
        for c in ("open", "close", "low", "high"):
            m[c] = m[c] / ESCALA
        minuto = m["dt"].dt.hour * 60 + m["dt"].dt.minute - (9 * 60 + 30)
        m = m[(minuto >= 0) & (minuto < 390)].copy()
        minuto = minuto[m.index]
        for marco in MARCOS:
            # velas desde la apertura: 09:30, 10:15, ... la ultima del dia puede ser mas corta (15:30-16:00 en 45 min)
            m["vela"] = m["dt"].dt.normalize() + pd.to_timedelta(9 * 60 + 30 + (minuto // marco) * marco, unit="min")
            g = m.groupby("vela").agg(open=("open", "first"), high=("high", "max"), low=("low", "min"),
                                      close=("close", "last"), volume=("vol", "sum")).reset_index().rename(columns={"vela": "dt"})
            g.to_csv(SALIDA / f"{hl}_{marco}m.csv", index=False)
        print(f"{hl:6s} {len(m):9,d} minutos  {m['dt'].min():%Y-%m-%d} -> {m['dt'].max():%Y-%m-%d}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--montar", action="store_true")
    a = ap.parse_args()
    if not a.montar:
        descargar()
    montar()
    sys.exit(0)
