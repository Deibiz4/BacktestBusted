#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Descarga velas H1 de forex y metales desde el datafeed publico de Dukascopy.

Por que: yfinance tapa el intradia de forex a 730 dias. Todo lo que testeemos con eso cae en
la trampa de la ventana corta que ya nos ha enganado cuatro veces (RAMP, Donchian, Asian Range,
TradingView). Dukascopy publica velas horarias agregadas en ficheros mensuales desde 2003, asi
que con ~236 peticiones por instrumento tenemos 19 anos de historico real.

Formato del fichero (BID_candles_hour_1.bi5): LZMA, registros de 24 bytes big-endian:
    int32 segundos desde el inicio del mes, int32 open, close, low, high, float32 volumen.
Los enteros son el precio en "puntos"; el divisor depende del instrumento (ver ESCALA).
Las horas sin mercado (fin de semana, festivos) vienen con volumen 0 y se descartan.

Reanudable: cachea cada mes en scratch/dukascopy_cache/<SYM>/<YYYY-MM>.csv y salta los ya hechos.
"""
import lzma
import struct
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "scratch" / "dukascopy_cache"
SALIDA = ROOT / "scratch" / "data_dukascopy_h1"

INSTRUMENTOS = [
    "EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "NZDUSD", "USDCAD",
    "EURJPY", "GBPJPY", "EURGBP", "AUDJPY", "EURAUD",
    "XAUUSD", "XAGUSD",
]

INICIO = (2007, 1)
FIN = (2026, 9)

REINTENTOS = 5

# Una unica sesion con keep-alive para todo el script. Abrir un socket nuevo por peticion hace
# que el host corte la conexion (WinError 10054) cada pocas descargas; reutilizandola, 0 errores.
def _nueva_sesion():
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0", "Connection": "keep-alive"})
    return s


SESION = _nueva_sesion()
ULTIMO_ERROR = ""


def escala(sym: str) -> float:
    """Divisor de precio. Dukascopy usa 3 decimales en pares JPY y metales, 5 en el resto."""
    if "JPY" in sym or sym.startswith(("XAU", "XAG", "XPT", "XPD")):
        return 1e3
    return 1e5


def meses(desde, hasta):
    y, m = desde
    while (y, m) <= hasta:
        yield y, m
        m += 1
        if m > 12:
            y, m = y + 1, 1


def descargar_mes(sym: str, year: int, month: int):
    """Devuelve DataFrame del mes, o None si el instrumento aun no cotizaba."""
    url = (f"https://datafeed.dukascopy.com/datafeed/{sym}/{year}/{month - 1:02d}/"
           f"BID_candles_hour_1.bi5")
    global SESION, ULTIMO_ERROR
    crudo = None
    for intento in range(REINTENTOS):
        try:
            r = SESION.get(url, timeout=45)
            if r.status_code == 404:
                return None                      # mes anterior al alta del instrumento
            if r.status_code == 200:
                crudo = r.content
                break
            ULTIMO_ERROR = f"HTTP {r.status_code}"
        except Exception as e:
            ULTIMO_ERROR = f"{type(e).__name__}: {str(e)[:80]}"
        # Una conexion keep-alive envenenada no se recupera sola: se tira el pool entero.
        SESION.close()
        SESION = _nueva_sesion()
        time.sleep(min(2 ** intento, 20))
    if crudo is None:
        raise RuntimeError(f"{sym} {year}-{month:02d}: sin respuesta tras {REINTENTOS} "
                           f"intentos ({ULTIMO_ERROR})")
    if not crudo:
        return None

    datos = lzma.decompress(crudo)
    div = escala(sym)
    base = datetime(year, month, 1, tzinfo=timezone.utc)
    filas = []
    for i in range(len(datos) // 24):
        seg, o, c, lo, hi, vol = struct.unpack(">5if", datos[i * 24:i * 24 + 24])
        if vol <= 0:
            continue                              # hora sin mercado: Dukascopy rellena plano
        filas.append((base + timedelta(seconds=seg), o / div, hi / div, lo / div, c / div, vol))
    if not filas:
        return None
    return pd.DataFrame(filas, columns=["dt", "open", "high", "low", "close", "volume"])


def descargar_instrumento(sym: str) -> int:
    dcache = CACHE / sym
    dcache.mkdir(parents=True, exist_ok=True)
    nuevos = 0
    for year, month in meses(INICIO, FIN):
        f = dcache / f"{year}-{month:02d}.csv"
        if f.exists():
            continue
        df = descargar_mes(sym, year, month)
        # Un mes vacio tambien se cachea (fichero vacio) para no volver a pedirlo nunca mas.
        (df if df is not None else pd.DataFrame(columns=["dt", "open", "high", "low",
                                                        "close", "volume"])).to_csv(f, index=False)
        nuevos += 1
    return nuevos


def consolidar(sym: str):
    dcache = CACHE / sym
    partes = [pd.read_csv(f) for f in sorted(dcache.glob("*.csv")) if f.stat().st_size > 60]
    partes = [p for p in partes if len(p)]
    if not partes:
        return None
    df = pd.concat(partes, ignore_index=True)
    df["dt"] = pd.to_datetime(df["dt"], utc=True)
    df = df.drop_duplicates("dt").sort_values("dt").reset_index(drop=True)
    SALIDA.mkdir(parents=True, exist_ok=True)
    df.to_csv(SALIDA / f"{sym}_h1.csv", index=False)
    return df


if __name__ == "__main__":
    objetivo = sys.argv[1:] or INSTRUMENTOS
    for sym in objetivo:
        t0 = time.time()
        try:
            nuevos = descargar_instrumento(sym)
        except Exception as e:
            print(f"{sym}: INTERRUMPIDO -- {e}  (relanza el script, es reanudable)")
            continue
        df = consolidar(sym)
        if df is None:
            print(f"{sym}: sin datos")
            continue
        print(f"{sym:7s} {len(df):7,d} velas H1  {df['dt'].min():%Y-%m-%d} -> "
              f"{df['dt'].max():%Y-%m-%d}  (+{nuevos} meses, {time.time()-t0:.0f}s)")
