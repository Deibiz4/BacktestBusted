# -*- coding: utf-8 -*-
"""
Williams %R + EMA + VWAP móvil en diario (QuantifiedStrategies, «A Surprisingly Strong QQQ Trading Strategy»,
PF 4,12 en QQQ desde 1999 con 0,10 % ida y vuelta). Pedido el 7-nov-2026.
Las reglas exactas son de pago; del texto libre (y del artículo hermano RSI+EMA+VWAP): solo largos, una posición,
señal al cierre, entrada a la apertura siguiente, %R en sobreventa + EMA larga subiendo + cierre por debajo del VWAP
móvil de 10 sesiones, salida cuando se recupera el impulso, sin stop.
Reconstrucción con rejilla de valores típicos (fijada antes de ver resultados):
  %R(n) n 2/5/10, umbral -90/-80 · EMA 50/200 subiendo (EMA hoy > EMA hace 5) · cierre < VWAP10 × (1 - desc), desc 0/1/2 %
  Salida al cierre: %R > -50, %R > -20 o cierre > máximo de ayer (tope 20 sesiones). Coste 0,10 % ida y vuelta.
Panel: QQQ + 21 ETFs de índices, sectores y países (mismas reglas). Tramos: train <= 2012, val 2013-2019, test 2020-2026.
Elección de la variante: la de mejor rendimiento medio por operación en train sumando todo el panel.
Azar: 20 tandas, mismas operaciones (misma duración) en días al azar del mismo año y ETF.
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

if sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")
CACHE = Path(__file__).resolve().parents[3] / "scratch" / "data_diario_yf_vol"
PANEL = ["QQQ", "SPY", "DIA", "IWM", "MDY", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY",
         "EFA", "EEM", "EWJ", "EWG", "EWU", "EWC", "EWA", "EWH"]
COSTE = 0.001
REJ = list(itertools.product((2, 5, 10), (-90, -80), (50, 200), (0.0, 0.01, 0.02), ("wr50", "wr20", "maxayer")))
TRAMOS = {"train": ("1990", "2012"), "val": ("2013", "2019"), "test": ("2020", "2026")}


def datos(t):
    p = CACHE / f"{t}.csv"
    if not p.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        d = yf.download(t, period="max", interval="1d", auto_adjust=True, progress=False)
        if isinstance(d.columns, pd.MultiIndex):
            d.columns = d.columns.get_level_values(0)
        d.reset_index().rename(columns=str.lower).rename(columns={"date": "dt"})[["dt", "open", "high", "low", "close", "volume"]].to_csv(p, index=False)
    d = pd.read_csv(p, parse_dates=["dt"]).dropna()
    return d[(d.close > 0) & (d.volume > 0)].reset_index(drop=True)


def senales(d, n, umb, ema_n, desc, salida):
    h, l, c, o, v = d.high, d.low, d.close, d.open, d.volume
    wr = -100 * (h.rolling(n).max() - c) / (h.rolling(n).max() - l.rolling(n).min()).replace(0, np.nan)
    ema = c.ewm(span=ema_n, adjust=False).mean()
    tp = (h + l + c) / 3
    vwap = (tp * v).rolling(10).sum() / v.rolling(10).sum()
    ent = (wr < umb) & (ema > ema.shift(5)) & (c < vwap * (1 - desc))
    ent &= np.arange(len(d)) > max(ema_n, 20)
    sal = {"wr50": wr > -50, "wr20": wr > -20, "maxayer": c > h.shift(1)}[salida]
    return ent.to_numpy(), sal.to_numpy()


def operar(d, ent, sal):
    o, c, dt = d.open.to_numpy(), d.close.to_numpy(), d.dt.to_numpy()
    ops, i, n = [], 0, len(d)
    while i < n - 1:
        if ent[i]:
            a = i + 1
            j = a
            while j < n - 1 and not sal[j] and j - a < 20:
                j += 1
            ops.append((pd.Timestamp(dt[i]), a, j, c[j] / o[a] - 1 - COSTE))
            i = j + 1
        else:
            i += 1
    return ops


def tramo(t):
    return next(k for k, (a, b) in TRAMOS.items() if a <= str(t.year) <= b)


def resumen(rs):
    rs = np.array(rs)
    if not len(rs):
        return dict(n=0, media=np.nan, wr=np.nan, pf=np.nan, total=0.0)
    g, p = rs[rs > 0].sum(), -rs[rs <= 0].sum()
    return dict(n=len(rs), media=rs.mean(), wr=(rs > 0).mean(), pf=g / p if p > 0 else np.inf, total=np.prod(1 + rs) - 1)


def azar(d, ops, rng):
    """Misma duración en días al azar del mismo año."""
    o, c, anio = d.open.to_numpy(), d.close.to_numpy(), d.dt.dt.year.to_numpy()
    out = []
    for t, a, j, _ in ops:
        k = j - a
        cand = np.where((anio == t.year) & (np.arange(len(d)) + k < len(d) - 1))[0]
        x = rng.choice(cand) + 1
        x = min(x, len(d) - 1 - k)
        out.append((t, c[x + k] / o[x] - 1 - COSTE))
    return out


def main():
    D = {t: datos(t) for t in PANEL}
    print("datos:", ", ".join(f"{t} {D[t].dt.iloc[0]:%Y}" for t in PANEL))
    filas, todas = [], {}
    for p in REJ:
        ops = {t: operar(D[t], *senales(D[t], *p)) for t in PANEL}
        todas[p] = ops
        f = dict(zip(("n", "umb", "ema", "desc", "salida"), p))
        for tr in TRAMOS:
            panel = [x[3] for t in PANEL for x in ops[t] if tramo(x[0]) == tr]
            q = [x[3] for x in ops["QQQ"] if tramo(x[0]) == tr]
            f[f"{tr}_panel_media"] = np.mean(panel) if panel else np.nan
            f[f"{tr}_panel_n"] = len(panel)
            f[f"{tr}_qqq_media"] = np.mean(q) if q else np.nan
            f[f"{tr}_qqq_n"] = len(q)
        q_all = resumen([x[3] for x in ops["QQQ"] if x[0].year >= 1999])
        f["qqq_1999_pf"], f["qqq_1999_n"] = q_all["pf"], q_all["n"]
        filas.append(f)
    t = pd.DataFrame(filas)
    t.to_csv(CACHE.parent / "wr_ema_vwap_rejilla.csv", index=False)
    pd.set_option("display.width", 250)
    print("\nLas que más se parecen a lo publicado (QQQ 1999-2026, PF más alto):")
    print(t.sort_values("qqq_1999_pf", ascending=False).head(8)[["n", "umb", "ema", "desc", "salida", "qqq_1999_n", "qqq_1999_pf",
                                                                  "train_qqq_media", "val_qqq_media", "test_qqq_media"]].round(4).to_string(index=False))
    for tr in ("val", "test"):
        print(f"rejilla con media por operación > 0 en {tr}: panel {(t[f'{tr}_panel_media'] > 0).mean():.0%}, QQQ {(t[f'{tr}_qqq_media'] > 0).mean():.0%}")

    eleg = tuple(t.sort_values("train_panel_media", ascending=False).iloc[0][["n", "umb", "ema", "desc", "salida"]])
    eleg = (int(eleg[0]), int(eleg[1]), int(eleg[2]), float(eleg[3]), eleg[4])
    print(f"\nElegida en train (panel): %R({eleg[0]}) < {eleg[1]}, EMA {eleg[2]} subiendo, cierre < VWAP10 -{eleg[3]:.0%}, salida {eleg[4]}")
    ops = todas[eleg]
    for nombre, ts in (("QQQ", ["QQQ"]), ("panel 22 ETFs", PANEL)):
        print(f"  {nombre}:")
        for tr in TRAMOS:
            reales = [x for tk in ts for x in ops[tk] if tramo(x[0]) == tr]
            r = resumen([x[3] for x in reales])
            medias = []
            for s in range(20):
                rng = np.random.default_rng(s)
                z = [y[1] for tk in ts for y in azar(D[tk], [x for x in ops[tk] if tramo(x[0]) == tr], rng)]
                medias.append(np.mean(z) if z else np.nan)
            gana = sum(r["media"] > m for m in medias) if r["n"] else 0
            print(f"    {tr:<5} ops {r['n']:>5} | media {100 * r['media']:+.2f} %/op | acierto {100 * r['wr']:.0f} % | PF {r['pf']:.2f} | "
                  f"azar {100 * np.nanmean(medias):+.2f} %/op | gana al azar {gana}/20")


if __name__ == "__main__":
    main()
