#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""(7-dic-2026) "1minute Close Cross Prev 15m Close + SL & Targets" puesto en BTC 4H (TradingView: +40 %).

Qué hace el Pine en un gráfico de 4H de Binance (hora UTC):
  - prev15Close = request.security("15", close[1], lookahead_on) desde 4H: devuelve el close[1] de la ÚLTIMA vela de
    15 m de la vela de 4H, es decir, el cierre de la vela de 15 m que termina 15 min antes del cierre de la de 4H.
  - Compra si el cierre de 4H cruza hacia arriba esa referencia (y en la vela anterior estaba por debajo o igual).
  - Sesión 09:15-15:15 (pensada para la bolsa india): en UTC solo la vela de 4H que abre a las 12:00 abre dentro.
    El cierre forzado (15:15-15:30) nunca coincide con la apertura de una vela de 4H, así que no actúa.
  - Entrada al cierre (process_orders_on_close), stop en el mínimo de la vela anterior, objetivo a 2 R, solo largos,
    100 % del capital y comisión 0 (la de TradingView por defecto).
Se mide en BTC y en las 32 monedas, con y sin costes, por tramos y frente a entradas al azar.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI))
import motor as M  # noqa: E402

ROOT = AQUI.parents[2]


def ref_15m(sym, dt4):
    p = ROOT / "scratch" / "data_15m" / f"{sym}_15m.csv"
    if not p.exists():
        return None
    d = pd.read_csv(p, usecols=["timestamp", "close"])
    d["dt"] = pd.to_datetime(d.pop("timestamp"), unit="ms")
    s = d.set_index("dt")["close"]
    # vela de 15 m que abre a las +3h30 de la de 4H (la penúltima): su cierre es el close[1] de la última
    return s.reindex(pd.to_datetime(dt4) + pd.Timedelta(minutes=210)).to_numpy()


def operaciones(df, ref, horas=(12,), fee=0.0005, azar_rng=None):
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    dt = pd.to_datetime(df["dt"])
    hora = dt.dt.hour.to_numpy()
    r1 = np.r_[np.nan, ref[:-1]]
    c1 = np.r_[np.nan, c[:-1]]
    cruce = (c > ref) & (c1 <= r1)
    l1 = np.r_[np.nan, l[:-1]]
    señal = cruce & np.isin(hora, horas) & (l1 < c)
    if azar_rng is not None:     # mismas cantidades por año, en velas al azar de esa misma hora
        nueva = np.zeros(len(c), bool)
        idx = np.where(señal)[0]
        for y in np.unique(dt.dt.year.to_numpy()[idx]):
            n = int((dt.dt.year.to_numpy()[idx] == y).sum())
            cand = np.where((dt.dt.year.to_numpy() == y) & np.isin(hora, horas) & (l1 < c))[0]
            nueva[azar_rng.choice(cand, size=min(n, len(cand)), replace=False)] = True
        señal = nueva
    ops = []
    i, n = 1, len(c)
    while i < n:
        if not señal[i]:
            i += 1
            continue
        e, sl = c[i], l1[i]
        dist = e - sl
        tp = e + 2 * dist
        px, j = None, i
        for j in range(i + 1, n):
            if l[j] <= sl:
                px = min(o[j], sl)
                break
            if h[j] >= tp:
                px = max(o[j], tp)
                break
        if px is None:
            break
        ops.append(dict(t=dt.iloc[i], r_bruto=(px - e) / dist, pct_bruto=(px / e - 1),
                        r=(px - e) / dist - 2 * fee * e / dist, pct=(px / e - 1) - 2 * fee, velas=j - i,
                        dist_pct=dist / e * 100))
        i = j if j > i else i + 1     # entra de nuevo en la vela de salida si hay señal (como process_on_close)
    return pd.DataFrame(ops)


def main():
    datos = M.Datos.de("4H")
    btc = datos.df["BTC"]
    ref = ref_15m("BTC", btc["dt"])
    print(f"Velas de 4H de BTC con referencia de 15 m: {np.isfinite(ref).sum()} de {len(ref)} "
          f"(desde {btc['dt'][np.isfinite(ref)].iloc[0]})")
    ops = operaciones(btc, ref)
    ops["año"] = ops.t.dt.year
    print("\n=== BTC 4H · réplica (vela de las 12:00 UTC, 100 % del capital)")
    print(f"{len(ops)} ops · acierto {(ops.r > 0).mean() * 100:.0f} % · stop medio {ops.dist_pct.mean():.2f} % · "
          f"duración media {ops.velas.mean():.1f} velas")
    for nombre, col in (("sin comisión (como TradingView)", "pct_bruto"), ("con 0,05 % por lado", "pct")):
        eq = (1 + ops[col]).cumprod()
        pf = ops[col][ops[col] > 0].sum() / -ops[col][ops[col] < 0].sum()
        print(f"  {nombre}: capital ×{eq.iloc[-1]:.2f} ({(eq.iloc[-1] - 1) * 100:+.0f} %) · PF {pf:.2f} · "
              f"caída máx {(1 - eq / eq.cummax()).max() * 100:.0f} %")
        print("     por año (%):", {int(k): round(((1 + v).prod() - 1) * 100, 1) for k, v in ops.groupby("año")[col]})
    for h in ((0,), (4,), (8,), (12,), (16,), (20,), (0, 4, 8, 12, 16, 20)):
        x = operaciones(btc, ref, horas=h)
        print(f"  vela de las {h}: {len(x)} ops · {x.r.mean():+.3f} R/op con costes · {x.r_bruto.mean():+.3f} sin costes")

    print("\n=== Listón · 32 monedas, vela de las 12:00, con costes (R por operación)")
    todas, azar = [], {s: [] for s in range(M.SEMILLAS)}
    for sym, df in datos.df.items():
        rf = ref_15m(sym, df["dt"])
        if rf is None:
            continue
        x = operaciones(df, rf)
        if len(x):
            todas.append(x)
        for s in range(M.SEMILLAS):
            z = operaciones(df, rf, azar_rng=np.random.default_rng(1000 * s + len(sym)))
            if len(z):
                azar[s].append(z)
    t = pd.concat(todas)
    t["tramo"] = t.t.map(M.tramo)
    az = {s: pd.concat(v).assign(tramo=lambda d: d.t.map(M.tramo)) for s, v in azar.items()}
    for tr in ("train", "val", "test"):
        x = t[t.tramo == tr]
        zs = [az[s][az[s].tramo == tr].r.mean() for s in az]
        print(f"  {tr:5s} {len(x):5d} ops {x.r.sum():+8.1f} R {x.r.mean():+.3f} R/op (sin costes {x.r_bruto.mean():+.3f}) "
              f"acierto {(x.r > 0).mean() * 100:.0f} % | azar {np.mean(zs):+.3f}, gana {sum(x.r.mean() > z for z in zs)}/20")
    print("  Sharpe deflactado (val+test, 162 ideas):", M.sharpe_deflactado(t[t.tramo != "train"].r, 162))


if __name__ == "__main__":
    main()
