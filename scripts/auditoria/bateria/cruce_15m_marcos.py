#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""(7-dic-2026) "1minute Close Cross Prev 15m Close + SL & Targets" en BTC y oro, en 1m, 5m, 15m, 1h y 4h.

El autor la ve positiva en TradingView en oro 15m y BTC 4H. Réplica desde velas de 1 min (BTC de Binance; oro con
PAXGUSDT de Binance, que sigue al XAUUSD, porque Dukascopy daba 503):
  - Referencia = request.security("15", close[1], lookahead_on): en marcos < 15 m es el cierre de la última vela de 15 m
    terminada; en marcos >= 15 m, el cierre de la penúltima vela de 15 m dentro de la vela del gráfico. En los dos casos:
    el cierre de 15 m que termina en floor15(fin de la vela − 1 min).
  - Largo si el cierre cruza la referencia al alza; stop en el mínimo de la vela anterior (por debajo del cierre);
    objetivo a 2 R; entrada al cierre; 100 % del capital; solo sin posición.
  - Sesión 09:15-15:15 de la bolsa del símbolo y cierre forzado en las velas que abren entre 15:15 y 15:30. Se prueban
    tres horarios: UTC (Binance), Nueva York (algunos CFD de oro) y sin sesión.
  - Costes: BTC 0,05 % por lado; oro 0,01 % por lado (diferencial típico de un CFD de XAUUSD). También sin costes.
Control: el mismo número de entradas por año en velas al azar de la misma sesión, con las mismas salidas (10 sorteos).
Tramos: entrenamiento < 2024-10-02 <= validación < 2025-10-02 <= test (hasta oct-2026).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
VAL, TEST = pd.Timestamp("2024-10-02"), pd.Timestamp("2025-10-02")
MARCOS = {"1m": 1, "5m": 5, "15m": 15, "1h": 60, "4h": 240}
SESIONES = ("UTC", "NY", "sin sesión")
COSTE = {"BTC": 0.0005, "ORO": 0.0001}
SORTEOS = 10


def cargar(activo):
    if activo == "BTC":
        d = pd.read_pickle(ROOT / "scratch" / "data_trullas" / "btc_1m.pkl")[["dt", "open", "high", "low", "close"]]
        # ese fichero está en hora de Nueva York sin zona (proyecto Trullàs): pasarlo a UTC
        d["dt"] = d["dt"].dt.tz_localize("America/New_York", ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC").dt.tz_localize(None)
        d = d.dropna(subset=["dt"])
    else:
        d = pd.read_pickle(ROOT / "scratch" / "data_paxg_1m.pkl")[["dt", "open", "high", "low", "close"]]
    return d.drop_duplicates("dt").set_index("dt").sort_index()


def velas(m1, minutos):
    if minutos == 1:
        v = m1.copy()
    else:
        v = m1.resample(f"{minutos}min", label="left", closed="left").agg(
            {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    fin = v.index + pd.Timedelta(minutes=minutos)
    clave = (fin - pd.Timedelta(minutes=1)).floor("15min") - pd.Timedelta(minutes=1)   # vela de 1 min que cierra ahí
    v["ref"] = m1["close"].reindex(clave).to_numpy()
    return v


def preparar(v, sesion):
    o, h, l, c, ref = (v[k].to_numpy(float) for k in ("open", "high", "low", "close", "ref"))
    t = v.index
    if sesion == "sin sesión":
        en_ses = np.ones(len(c), bool)
        eod = np.zeros(len(c), bool)
    else:
        loc = t if sesion == "UTC" else t.tz_localize("UTC").tz_convert("America/New_York")
        mins = loc.hour * 60 + loc.minute
        en_ses = (mins >= 9 * 60 + 15) & (mins < 15 * 60 + 15)
        eod = (mins >= 15 * 60 + 15) & (mins < 15 * 60 + 30)
        en_ses = np.asarray(en_ses)
        eod = np.asarray(eod)
    c1, r1, l1 = np.r_[np.nan, c[:-1]], np.r_[np.nan, ref[:-1]], np.r_[np.nan, l[:-1]]
    cruce = (c > ref) & (c1 <= r1)
    valida = en_ses & ~eod & (l1 < c)
    return dict(o=o, h=h, l=l, c=c, l1=l1, señal=cruce & valida, elegible=valida, eod=eod, t=t)


def simular(P, señal, coste):
    o, h, l, c, l1, eod = P["o"], P["h"], P["l"], P["c"], P["l1"], P["eod"]
    n = len(c)
    idx = np.flatnonzero(señal)
    libre, k = 0, 0
    filas = []
    while k < len(idx):
        i = idx[k]
        if i < libre:
            k = np.searchsorted(idx, libre)
            continue
        e, sl = c[i], l1[i]
        tp = e + 2 * (e - sl)
        j, px = None, None
        ini = i + 1
        while ini < n:
            fin = min(n, ini + 2000)
            golpe = (l[ini:fin] <= sl) | (h[ini:fin] >= tp) | eod[ini:fin]
            if golpe.any():
                j = ini + int(np.argmax(golpe))
                if l[j] <= sl:
                    px = min(o[j], sl)
                elif h[j] >= tp:
                    px = max(o[j], tp)
                else:
                    px = c[j]
                break
            ini = fin
        if j is None:
            break
        filas.append((P["t"][i], px / e - 1, (px / e - 1) - 2 * coste, (px - e) / (e - sl)))
        libre = j        # puede volver a entrar al cierre de la vela de salida
        k += 1
    return pd.DataFrame(filas, columns=["t", "bruto", "neto", "r_bruto"])


def azar(P, ops, rng):
    señal = np.zeros(len(P["c"]), bool)
    if not len(ops):
        return señal
    años_v = P["t"].year
    for y, n in pd.Series(pd.DatetimeIndex(ops.t).year).value_counts().items():
        cand = np.flatnonzero(P["elegible"] & (años_v == y))
        señal[rng.choice(cand, size=min(n * 3, len(cand)), replace=False)] = True   # de sobra: se pisan entre ellas
    return señal


def tramo(t):
    return np.where(t < VAL, "train", np.where(t < TEST, "val", "test"))


def resumen(ops, col="neto"):
    if not len(ops):
        return dict(n=0, ret=0.0, pf=np.nan, media=0.0)
    x = ops[col]
    g, p = x[x > 0].sum(), -x[x < 0].sum()
    return dict(n=len(x), ret=((1 + x).prod() - 1) * 100, pf=g / p if p > 0 else np.nan, media=x.mean() * 100)


def main():
    filas = []
    for activo in ("BTC", "ORO"):
        m1 = cargar(activo)
        print(f"\n######## {activo}: {len(m1):,} velas de 1 min, {m1.index[0]:%Y-%m-%d} → {m1.index[-1]:%Y-%m-%d}", flush=True)
        for marco, mins in MARCOS.items():
            v = velas(m1, mins)
            for ses in SESIONES:
                if mins >= 60 and ses != "sin sesión":
                    pass
                P = preparar(v, ses)
                ops = simular(P, P["señal"], COSTE[activo])
                if not len(ops):
                    print(f"  {marco:3s} {ses:10s}: sin operaciones")
                    continue
                ops["tramo"] = tramo(ops.t)
                zs = []
                for s in range(SORTEOS):
                    z = simular(P, azar(P, ops, np.random.default_rng(s)), COSTE[activo])
                    z["tramo"] = tramo(z.t)
                    zs.append(z)
                tot_b, tot_n = resumen(ops, "bruto"), resumen(ops)
                lin = f"  {marco:3s} {ses:10s}: {tot_n['n']:6d} ops | sin costes {tot_b['ret']:+8.0f} % PF {tot_b['pf']:.2f} | " \
                      f"con costes {tot_n['ret']:+8.0f} % PF {tot_n['pf']:.2f} |"
                for tr in ("train", "val", "test"):
                    x = ops[ops.tramo == tr]
                    m = x.neto.mean() * 100 if len(x) else np.nan
                    az = [z[z.tramo == tr].neto.mean() * 100 for z in zs if (z.tramo == tr).any()]
                    gana = sum(m > a for a in az)
                    lin += f" {tr} {m:+.3f}%/op ({gana}/{len(az)})"
                    filas.append(dict(activo=activo, marco=marco, sesion=ses, tramo=tr, n=len(x), media_pct=m,
                                      media_bruta=x.bruto.mean() * 100 if len(x) else np.nan,
                                      azar_pct=np.mean(az) if az else np.nan, gana_azar=gana, sorteos=len(az)))
                print(lin, flush=True)
                if (activo, marco) in (("ORO", "15m"), ("BTC", "4h")):
                    a = ops.assign(año=pd.DatetimeIndex(ops.t).year).groupby("año")
                    print("       por año, con costes (%):", {int(k): round(((1 + g.neto).prod() - 1) * 100, 1) for k, g in a})
                    print("       por año, sin costes (%):", {int(k): round(((1 + g.bruto).prod() - 1) * 100, 1) for k, g in a})
    out = ROOT / "analisis" / "bateria_2026_10" / "cruce_15m_marcos.csv"
    pd.DataFrame(filas).to_csv(out, index=False)
    print("\nTabla:", out)


if __name__ == "__main__":
    main()
