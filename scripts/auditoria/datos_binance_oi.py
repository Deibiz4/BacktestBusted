#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Interés abierto (OI) histórico de los futuros USDT-M de Binance, desde el archivo público data.binance.vision
(31-oct-2026). Su API solo da 30 días, pero el archivo diario «metrics» llega a 2020-09 en BTC.

Baja SOLO el fichero de cada lunes de las 91 monedas de scratch/data_1d_amplio y guarda el OI al cierre del
lunes (fila de las 23:55 UTC) y la media del día, en contratos y en dólares. Es el dato que usa el ranking
semanal (reajuste el martes 00:05 UTC). Reanuda si se corta.

Salida: scratch/data_binance_oi/oi_lunes.csv (coin, simbolo, t, oi, oi_usd, oi_media_dia)
"""
from __future__ import annotations

import csv
import io
import re
import sys
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
DATOS = ROOT / "scratch" / "data_1d_amplio"
SALIDA = ROOT / "scratch" / "data_binance_oi" / "oi_lunes.csv"
S3 = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?delimiter=/&prefix=data/futures/um/daily/metrics/{s}/"
FICHERO = "https://data.binance.vision/data/futures/um/daily/metrics/{s}/{s}-metrics-{d}.zip"
ALIAS = {"POL": ["POLUSDT", "MATICUSDT"], "RENDER": ["RENDERUSDT", "RNDRUSDT"]}


def get(url, intentos=4):
    for i in range(intentos):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(2 * (i + 1))
        except Exception:
            time.sleep(2 * (i + 1))
    return None


def fechas_de(simbolo):
    """Días con fichero de metrics para un símbolo (listado S3 paginado)."""
    out, marker = set(), ""
    while True:
        xml = get(S3.format(s=simbolo) + (f"&marker={marker}" if marker else ""))
        if not xml:
            return out
        xml = xml.decode()
        out |= set(re.findall(r"metrics-(\d{4}-\d{2}-\d{2})\.zip</Key>", xml))
        m = re.search(r"<NextMarker>(.*?)</NextMarker>", xml)
        if "<IsTruncated>true</IsTruncated>" not in xml or not m:
            return out
        marker = m.group(1)


def bajar(tarea):
    coin, simbolo, dia = tarea
    raw = get(FICHERO.format(s=simbolo, d=dia))
    if not raw:
        return None
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
        filas = list(csv.DictReader(io.StringIO(z.read(z.namelist()[0]).decode())))
        oi = [float(f["sum_open_interest"]) for f in filas if f.get("sum_open_interest")]
        if not oi:
            return None
        u = filas[-1]
        return dict(coin=coin, simbolo=simbolo, t=dia, oi=float(u["sum_open_interest"]),
                    oi_usd=float(u["sum_open_interest_value"] or "nan"), oi_media_dia=sum(oi) / len(oi), filas=len(filas))
    except Exception:
        return None


def main():
    monedas = sorted(f.stem for f in DATOS.glob("*.csv"))
    lunes = [d.strftime("%Y-%m-%d") for d in pd.date_range("2020-08-31", "2026-10-02", freq="W-MON")]
    hecho = set()
    if SALIDA.exists():
        h = pd.read_csv(SALIDA)
        hecho = set(zip(h.coin, h.t))
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    tareas = []
    for c in monedas:
        cands = ALIAS.get(c, [f"{c}USDT", f"1000{c}USDT"])
        visto = set()
        for s in cands:
            dias = fechas_de(s)
            for d in lunes:
                if d in dias and d not in visto and (c, d) not in hecho:
                    tareas.append((c, s, d))
                    visto.add(d)
        print(f"{c}: {len(visto)} lunes por bajar", flush=True)
    print(f"Total: {len(tareas)} ficheros", flush=True)
    nuevo = not SALIDA.exists()
    with open(SALIDA, "a", newline="", encoding="utf-8") as f, ThreadPoolExecutor(8) as ex:
        w = csv.DictWriter(f, fieldnames=["coin", "simbolo", "t", "oi", "oi_usd", "oi_media_dia", "filas"])
        if nuevo:
            w.writeheader()
        for i, r in enumerate(ex.map(bajar, tareas), 1):
            if r:
                w.writerow(r)
            if i % 1000 == 0:
                f.flush()
                print(f"  {i}/{len(tareas)}", flush=True)
    print("Hecho", flush=True)


if __name__ == "__main__":
    sys.exit(main())
