#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Ranking semanal de divisas (8-dic-2026). El estudio de forex de octubre dejó fuera los rankings entre monedas; en
cripto el ranking semanal largo-corto fue lo mejor (ML Ranking). Aquí, lo mismo con las 8 divisas del G8.

Reglas fijadas ANTES de ejecutar:
  - Datos: Dukascopy 1 h desde 2007 (EURUSD, GBPUSD, AUDUSD, NZDUSD, USDJPY, USDCHF, USDCAD). Valor de cada divisa en
    dólares (USD = 1). Cierre semanal = último cierre del viernes (UTC).
  - Cada viernes: ordenar las 8 divisas por la señal; largo en las K mejores y corto en las K peores, a partes
    iguales, una semana. Es neutral: el resultado es la media de las K largas menos la media de las K cortas.
  - Señales: momentum de L semanas (L = 1, 4, 12, 26, 52), reversión (el mismo con el signo cambiado), carry (tipo a
    3 meses de FRED, el del mes anterior) y carry + momentum 12 (media de los dos rangos). K = 1, 2, 3.
  - Swap: se cobra/paga el diferencial de tipos (largo − corto) / 52 por semana, menos 0,5 %/año de margen del broker
    por pata. Costes: 0,012 % por unidad que cambia de peso, en cada lado (spread ECN + comisión).
  - Elección: la variante con mayor rendimiento medio semanal en ENTRENAMIENTO (< 2024-10-02). Tramos: validación hasta
    2025-10-02 y test hasta ago-2026.
  - Control: 20 carteras al azar (K largas y K cortas sorteadas cada semana, mismos costes y swap).
  - Listón: val y test > 0; gana al azar >= 16/20 en los dos; la segunda mejor variante de entrenamiento positiva en
    test; >= la mitad de los años de entrenamiento positivos.
Uso: python scripts/auditoria/bateria/fx_ranking.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
DUKA = ROOT / "scratch" / "data_dukascopy_h1"
TIPOS = ROOT / "scratch" / "fx_tipos"
SALIDA = ROOT / "analisis" / "fx_ranking.json"
VAL, TEST = pd.Timestamp("2024-10-02"), pd.Timestamp("2025-10-02")
COSTE, MARGEN_SWAP = 0.00012, 0.005
PARES = {"EUR": ("EURUSD", 1), "GBP": ("GBPUSD", 1), "AUD": ("AUDUSD", 1), "NZD": ("NZDUSD", 1),
         "JPY": ("USDJPY", -1), "CHF": ("USDCHF", -1), "CAD": ("USDCAD", -1)}
PAIS = {"USD": "US", "EUR": "EZ", "GBP": "GB", "JPY": "JP", "CHF": "CH", "AUD": "AU", "NZD": "NZ", "CAD": "CA"}
DIVISAS = list(PAIS)


def precios():
    out = {}
    for cur, (par, sgn) in PARES.items():
        d = pd.read_csv(DUKA / f"{par}_h1.csv", usecols=["dt", "close"])
        d["dt"] = pd.to_datetime(d["dt"], utc=True).dt.tz_localize(None)
        s = d.set_index("dt")["close"].resample("W-FRI").last()
        out[cur] = s if sgn == 1 else 1 / s
    p = pd.DataFrame(out).dropna()
    p["USD"] = 1.0
    return p[DIVISAS]


def tipos(idx):
    t = {}
    for cur, c in PAIS.items():
        d = pd.read_csv(TIPOS / f"{c}.csv")
        s = pd.Series(d.iloc[:, 1].astype(float).values, index=pd.to_datetime(d.iloc[:, 0]))
        s.index = s.index + pd.offsets.MonthEnd(1) + pd.Timedelta(days=1)   # el dato de un mes se conoce al empezar el siguiente
        t[cur] = s.reindex(s.index.union(idx)).ffill().reindex(idx)
    return pd.DataFrame(t)[DIVISAS] / 100


def señal(nombre, p, rt):
    lr = np.log(p)
    if nombre.startswith("mom"):
        return lr - lr.shift(int(nombre[3:]))
    if nombre.startswith("rev"):
        return -(lr - lr.shift(int(nombre[3:])))
    if nombre == "carry":
        return rt
    if nombre == "carry+mom12":
        return rt.rank(axis=1) + (lr - lr.shift(12)).rank(axis=1)
    raise ValueError(nombre)


def simular(s, ret, carry, K, rng=None):
    """s: señal en t (conocida al cierre del viernes t). Devuelve rendimiento neto de la semana t -> t+1."""
    out, w_prev = [], pd.Series(0.0, index=DIVISAS)
    for t in range(len(s) - 1):
        fila = s.iloc[t]
        if fila.isna().any():
            out.append(np.nan)
            continue
        if rng is None:
            orden = fila.sort_values().index
        else:
            orden = pd.Index(rng.permutation(DIVISAS))
        w = pd.Series(0.0, index=DIVISAS)
        w[orden[-K:]] = 1.0 / K
        w[orden[:K]] = -1.0 / K
        bruto = float((w * ret.iloc[t + 1]).sum())
        sw = float((w * carry.iloc[t]).sum()) / 52 - MARGEN_SWAP / 52       # 0,25 %/año por unidad de exposición (1 larga + 1 corta)
        coste = float((w - w_prev).abs().sum()) * COSTE
        out.append(bruto + sw - coste)
        w_prev = w
    return pd.Series(out + [np.nan], index=s.index)


def tramo(t):
    return "train" if t < VAL else ("val" if t < TEST else "test")


def resumen(r):
    r = r.dropna()
    if len(r) == 0:
        return dict(n=0)
    return dict(n=len(r), media_pct=round(r.mean() * 100, 4), anual_pct=round(r.mean() * 52 * 100, 2),
                sharpe=round(r.mean() / r.std() * np.sqrt(52), 2) if r.std() > 0 else 0.0,
                acierto=round((r > 0).mean() * 100, 1))


def main():
    p = precios()
    ret = p.pct_change()                                   # semana que termina en t
    rt = tipos(p.index)
    carry = rt                                             # los pesos suman 0: el tipo del dólar se cancela
    tr = pd.Series([tramo(t) for t in p.index], index=p.index)
    print(f"{len(p)} semanas, {p.index[0].date()} → {p.index[-1].date()}")
    variantes = {}
    for nombre in ["mom1", "mom4", "mom12", "mom26", "mom52", "rev1", "rev4", "rev12", "rev26", "rev52", "carry", "carry+mom12"]:
        s = señal(nombre, p, rt)
        for K in (1, 2, 3):
            variantes[f"{nombre} K={K}"] = (simular(s, ret.shift(0), carry, K), s, K)
    tabla = {k: {x: resumen(v[0][tr == x]) for x in ("train", "val", "test")} for k, v in variantes.items()}
    orden = sorted(tabla, key=lambda k: tabla[k]["train"].get("media_pct", -9), reverse=True)
    print(f"\n{'variante':<18} {'train %/sem':>11} {'Sharpe':>6} | {'val':>7} {'Sh':>5} | {'test':>7} {'Sh':>5}")
    for k in orden:
        t = tabla[k]
        print(f"{k:<18} {t['train']['media_pct']:>+11.3f} {t['train']['sharpe']:>6.2f} | {t['val']['media_pct']:>+7.3f} "
              f"{t['val']['sharpe']:>5.2f} | {t['test']['media_pct']:>+7.3f} {t['test']['sharpe']:>5.2f}")
    eleg, seg = orden[0], orden[1]
    r, s, K = variantes[eleg]
    azar = [simular(s, ret, carry, K, rng=np.random.default_rng(100 + i)) for i in range(20)]
    out = {"elegida": eleg, "segunda": seg, "tabla": tabla, "tramos": {}}
    for x in ("val", "test", "train"):
        m = r[tr == x].mean()
        za = [a[tr == x].mean() for a in azar]
        out["tramos"][x] = dict(tabla[eleg][x], azar_media_pct=round(float(np.mean(za)) * 100, 4), gana_al_azar=int(sum(m > z for z in za)))
    anual = r[tr == "train"].groupby(r[tr == "train"].index.year).sum()
    out["anios_train_positivos"] = f"{int((anual > 0).sum())}/{len(anual)}"
    out["por_anio_pct"] = {int(k): round(v * 100, 2) for k, v in r.groupby(r.index.year).sum().items()}
    v, t = out["tramos"]["val"], out["tramos"]["test"]
    out["aprobada"] = bool(v["media_pct"] > 0 and t["media_pct"] > 0 and v["gana_al_azar"] >= 16 and t["gana_al_azar"] >= 16
                           and tabla[seg]["test"]["media_pct"] > 0 and (anual > 0).mean() >= 0.5)
    print(f"\nElegida con entrenamiento: {eleg} (segunda: {seg}, test {tabla[seg]['test']['media_pct']:+.3f} %/sem)")
    for x in ("train", "val", "test"):
        o = out["tramos"][x]
        print(f"  {x:<5} {o['n']:>4} sem · {o['media_pct']:+.3f} %/sem ({o['anual_pct']:+.1f} %/año, Sharpe {o['sharpe']}) · "
              f"azar {o['azar_media_pct']:+.3f} · gana al azar {o['gana_al_azar']}/20")
    print("  años de entrenamiento positivos:", out["anios_train_positivos"])
    print("  por año (%):", out["por_anio_pct"])
    print("  =>", "APROBADA" if out["aprobada"] else "no pasa")
    SALIDA.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    if sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    main()
