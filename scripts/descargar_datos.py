#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Descarga las velas de 1 h y 4 h de Binance (datos públicos, sin clave) que usan las pruebas de cripto.

Uso:
  python scripts/descargar_datos.py                 # las 32 monedas, 1h y 4h (unos 150 MB)
  python scripts/descargar_datos.py BTC ETH SOL     # solo esas monedas
  python scripts/descargar_datos.py --publicado     # solo hasta donde llegaban las pruebas publicadas
  python scripts/descargar_datos.py --hasta 2026-12-01   # hasta otra fecha

Guarda en scratch/data_1h y scratch/data_4h. Si el fichero ya existe, solo añade las velas nuevas.
POL y RENDER cambiaron de nombre: en 4 h se une la historia de MATIC y RNDR; en 1 h no, igual que en las pruebas publicadas.
"""
import argparse
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

RAIZ = Path(__file__).resolve().parents[1]
URL = "https://api.binance.com/api/v3/klines"  # si tu país lo bloquea: https://data-api.binance.vision/api/v3/klines
ANTES = {"POL": "MATIC", "RENDER": "RNDR"}
PUBLICADO = {"1h": "2026-08-26T07:00", "4h": "2026-10-01T00:00"}
INICIO = {"1h": 1_577_836_800_000, "4h": 1_483_228_800_000}  # 1h desde 2020-01-01, como en las pruebas; 4h, todo
MS = {"1h": 3_600_000, "4h": 14_400_000}

_local = threading.local()


def sesion():
    if not hasattr(_local, "s"):
        _local.s = requests.Session()
    return _local.s


def velas(par, marco, desde, hasta):
    filas = []
    while desde < hasta:
        for intento in range(6):
            r = sesion().get(URL, params=dict(symbol=par, interval=marco, startTime=desde, endTime=hasta, limit=1000), timeout=30)
            if r.status_code in (418, 429):
                time.sleep(int(r.headers.get("Retry-After", 30)))
                continue
            r.raise_for_status()
            break
        else:
            raise RuntimeError(f"Binance no responde para {par} {marco}")
        lote = r.json()
        if not lote:
            break
        filas += [x[:6] for x in lote]
        desde = lote[-1][0] + MS[marco]
    return filas


def bajar(sym, marco, hasta):
    p = RAIZ / "scratch" / f"data_{marco}" / f"{sym}_{marco}.csv"
    p.parent.mkdir(parents=True, exist_ok=True)
    viejo = pd.read_csv(p) if p.exists() else None
    desde = int(viejo["timestamp"].iloc[-1]) + MS[marco] if viejo is not None else INICIO[marco]
    filas = []
    for s in ([ANTES[sym]] if marco == "4h" and sym in ANTES and viejo is None else []) + [sym]:
        filas += velas(f"{s}USDT", marco, desde, hasta)
        if filas:
            desde = filas[-1][0] + MS[marco]
    d = pd.DataFrame(filas, columns=["timestamp", "open", "high", "low", "close", "volume"])
    d = d[d["timestamp"] + MS[marco] <= hasta]  # solo velas cerradas
    if not len(d) and viejo is None:
        return f"{sym:<7}{marco}  sin velas en Binance en esas fechas"
    d = pd.concat([x for x in (viejo, d) if x is not None and len(x)]).drop_duplicates("timestamp").sort_values("timestamp")
    d.to_csv(p, index=False)
    t = pd.to_datetime(d["timestamp"], unit="ms")
    return f"{sym:<7}{marco}  {len(d):>7} velas  {t.iloc[0]:%Y-%m-%d} -> {t.iloc[-1]:%Y-%m-%d %H:%M}"


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("monedas", nargs="*")
    a.add_argument("--hasta", help="fecha UTC, por ejemplo 2026-08-26T06:00")
    a.add_argument("--publicado", action="store_true", help="1h hasta el 26-ago-2026 y 4h hasta el 30-sep-2026")
    a = a.parse_args()
    w = [x["symbol"] for x in json.loads((RAIZ / "estrategias/watchlist_maestro.json").read_text(encoding="utf-8"))["activos"]]
    syms = [s.upper() for s in a.monedas] or [s for s in w if s not in ("MANA", "THETA", "HYPE")]
    fin = pd.Timestamp(a.hasta) if a.hasta else pd.Timestamp.now("UTC").tz_localize(None)
    fines = {m: pd.Timestamp(PUBLICADO[m]) if a.publicado else fin for m in MS}
    hasta = {m: int(f.timestamp() * 1000) for m, f in fines.items()}
    with ThreadPoolExecutor(6) as ex:
        for f in [ex.submit(bajar, s, m, hasta[m]) for s in syms for m in ("1h", "4h")]:
            print(f.result(), flush=True)


if __name__ == "__main__":
    main()
