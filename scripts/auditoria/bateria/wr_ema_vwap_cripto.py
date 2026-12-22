# -*- coding: utf-8 -*-
"""
Williams %R + EMA + VWAP (QQQ, QuantifiedStrategies) llevado a cripto en diario (7-nov-2026).
Misma rejilla y reglas que wr_ema_vwap.py. Velas diarias UTC agregadas desde:
  A) las 32 monedas de la watchlist (velas de 1 h de Binance, 2020+)
  B) el universo histórico de 195 monedas con las muertas (velas de 4 h) para controlar la supervivencia.
Costes: 0,05 % por lado + funding 0,01 %/8 h en contra (0,03 %/día). Tramos cripto: train < 2024-10-02 <= val < 2025-10-02 <= test.
Elección: mejor rendimiento medio por operación en train (32 monedas). Azar: 20 tandas, misma duración, mismo año y moneda.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wr_ema_vwap as W  # noqa: E402

BASE = Path(__file__).resolve().parents[3]
MON = "BTC ETH SOL BNB XRP DOGE ADA AVAX LINK SUI DOT NEAR APT LTC UNI TAO RENDER FIL ATOM HBAR ARB OP INJ AAVE SAND DYDX SNX ALGO STX BCH POL RUNE".split()
VAL, TEST = pd.Timestamp("2024-10-02"), pd.Timestamp("2025-10-02")
FUN_DIA = 0.0003
W.COSTE = 0.001


def diario(d):
    g = d.set_index("dt").resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
    g = g.dropna(subset=["close"])
    return g[g.volume > 0].reset_index()


def cargar32():
    out = {}
    for s in MON:
        d = pd.read_csv(BASE / "scratch/data_1h" / f"{s}_1h.csv")
        d["dt"] = pd.to_datetime(d.pop("timestamp"), unit="ms")  # scripts/descargar_datos.py
        out[s] = diario(d)
    return out


def cargar_hist():
    out = {}
    for f in (BASE / "estrategias/claude/datos/universo_historico_h4").glob("*_4h.csv"):
        d = pd.read_csv(f)
        d["dt"] = pd.to_datetime(d["dt"], utc=True).dt.tz_localize(None)
        g = diario(d)
        if len(g) > 300:
            out[f.stem.replace("_4h", "")] = g
    return out


def tramo(t):
    return "train" if t < VAL else ("val" if t < TEST else "test")


def operar(d, ent, sal):
    ops = W.operar(d, ent, sal)
    return [(t, a, j, r - FUN_DIA * (j - a + 1)) for t, a, j, r in ops]


def azar(d, ops, rng):
    return [(t, r - FUN_DIA * (j - a + 1)) for (t, r), (_, a, j, _) in zip(W.azar(d, ops, rng), ops)]


def evaluar(D, p, n_azar=20):
    ops = {s: operar(D[s], *W.senales(D[s], *p)) for s in D}
    res = {}
    for tr in ("train", "val", "test"):
        r = [x[3] for s in D for x in ops[s] if tramo(x[0]) == tr]
        med = []
        for k in range(n_azar):
            rng = np.random.default_rng(k)
            z = [y[1] for s in D for y in azar(D[s], [x for x in ops[s] if tramo(x[0]) == tr], rng)]
            med.append(np.mean(z) if z else np.nan)
        res[tr] = dict(n=len(r), media=np.mean(r) if r else np.nan, acierto=np.mean(np.array(r) > 0) if r else np.nan,
                       azar=np.nanmean(med), gana=int(sum(np.mean(r) > m for m in med)) if r else 0)
    return res


def main():
    for nombre, D in (("32 monedas", cargar32()), ("universo histórico", cargar_hist())):
        print(f"\n===== {nombre}: {len(D)} monedas =====")
        filas = []
        for p in W.REJ:
            r = evaluar(D, p, n_azar=5)
            filas.append(dict(p=p, **{f"{tr}_{k}": v for tr, x in r.items() for k, v in x.items()}))
        t = pd.DataFrame(filas)
        for tr in ("train", "val", "test"):
            print(f"  rejilla {tr}: media {100 * t[f'{tr}_media'].mean():+.2f} %/op frente a azar {100 * t[f'{tr}_azar'].mean():+.2f} | "
                  f"variantes positivas {(t[f'{tr}_media'] > 0).mean():.0%} | ganan al azar (>=4/5) {(t[f'{tr}_gana'] >= 4).mean():.0%}")
        eleg = t.sort_values("train_media", ascending=False).iloc[0]["p"]
        print(f"  elegida en train: %R({eleg[0]}) < {eleg[1]}, EMA {eleg[2]} subiendo, VWAP -{eleg[3]:.0%}, salida {eleg[4]}")
        for tr, x in evaluar(D, eleg).items():
            print(f"    {tr:<5} ops {x['n']:>5} | media {100 * x['media']:+.2f} %/op | acierto {100 * x['acierto']:.0f} % | "
                  f"azar {100 * x['azar']:+.2f} %/op | gana al azar {x['gana']}/20")


if __name__ == "__main__":
    main()
