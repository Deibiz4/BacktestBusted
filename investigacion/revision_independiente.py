#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Revisión independiente de H26 (Keltner EMA20 ± m·ATR10 + filtro EMA200, salida al cruzar EMA20).
No importa motor_sol: lee el CSV de 1 h, hace las velas de 4 h y simula por su cuenta."""
import numpy as np
import pandas as pd

CSV = "scratch/data_1h/SOL_1h.csv"  # ejecutar desde la raiz
TEST = pd.Timestamp("2025-06-11")
FUND_8H = 0.0001


def velas_4h(solo_completas=False):
    d = pd.read_csv(CSV)
    d.index = pd.to_datetime(d.pop("timestamp"), unit="ms")
    d = d[~d.index.duplicated()].sort_index()
    g = d.groupby(d.index.floor("4h"))          # etiqueta = apertura de la vela de 4 h (UTC 0,4,8...)
    v = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
                      "close": g["close"].last(), "nh": g["close"].size()})
    return v[v.nh == 4] if solo_completas else v


def wilder_atr(v, n):
    pc = v.close.shift()
    tr = np.maximum(v.high - v.low, np.maximum((v.high - pc).abs(), (v.low - pc).abs()))
    tr.iloc[0] = v.high.iloc[0] - v.low.iloc[0]
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def simular(v, m=2.0, coste=0.0007, retraso=1, max_v=200):
    o, h, l, c = (v[k].to_numpy() for k in ("open", "high", "low", "close"))
    mid = v.close.ewm(span=20, adjust=False).mean()
    e200 = v.close.ewm(span=200, adjust=False).mean().to_numpy()
    a10, a14 = wilder_atr(v, 10), wilder_atr(v, 14).to_numpy()
    up, dn = mid + m * a10, mid - m * a10
    cc = v.close
    larg = ((cc > up) & (cc.shift() <= up.shift())).to_numpy() & (c > e200)
    cort = ((cc < dn) & (cc.shift() >= dn.shift())).to_numpy() & (c < e200)
    lado_mid = np.sign(cc - mid).to_numpy()
    n, ops, i = len(v), [], 0
    while i < n - 1 - retraso:
        s = 1 if larg[i] else (-1 if cort[i] else 0)
        if s == 0:
            i += 1
            continue
        k = i + retraso
        e = o[k]
        R = 2.0 * a14[i]
        sl = e - s * R
        motivo = "fin"
        for j in range(k, n):
            if (s > 0 and l[j] <= sl) or (s < 0 and h[j] >= sl):
                px = min(o[j], sl) if s > 0 else max(o[j], sl)
                motivo = "stop"
                break
            # salida: cierre al otro lado de la EMA20 (o señal contraria, que lo implica)
            if lado_mid[j] == -s:
                px, motivo = c[j], "ema20"
                break
            if j - k + 1 >= max_v:
                px, motivo = c[j], "tiempo"
                break
        else:
            px = c[n - 1]
        velas = j - k + 1
        bruto = s * (px - e) / R
        neto = bruto - (coste * (e + px) + FUND_8H * velas * 4 / 8 * e) / R
        ops.append((v.index[i], v.index[j], s, bruto, neto, motivo))
        i = j + 1
    return pd.DataFrame(ops, columns=["t", "t_fin", "lado", "bruto", "r", "motivo"])


def met(r):
    r = np.asarray(r)
    if len(r) == 0:
        return "n 0"
    g, p = r[r > 0].sum(), -r[r < 0].sum()
    eq = np.cumsum(r)
    dd = (np.maximum.accumulate(np.r_[0, eq])[1:] - eq).max()
    return f"n {len(r):>3}  R/op {r.mean():+.3f}  R {r.sum():+6.1f}  PF {g / p if p else 99:5.2f}  DD {dd:4.1f}"


def test(o):
    return o[o.t >= TEST]


if __name__ == "__main__":
    v = velas_4h()
    print("última vela 4h:", v.index[-1], "horas dentro:", v.nh.iloc[-1], "| velas 4h incompletas en total:", (v.nh < 4).sum())
    base = test(simular(v))
    print("BASE              ", met(base.r), "| bruto/op %+.3f" % base.bruto.mean())
    print(base.motivo.value_counts().to_dict())
    print(base.sort_values("r").tail(3).to_string())
    for m in (1.5, 2.0, 2.5, 3.0):
        print(f"mult {m}          ", met(test(simular(v, m=m)).r))
    print("coste 0,14 %/lado ", met(test(simular(v, coste=0.0014)).r))
    print("entrada +1 vela   ", met(test(simular(v, retraso=2)).r))
    r = base.r.sort_values().to_numpy()
    print("sin la mejor      ", met(base.sort_values("t").r[base.r < r[-1]]))
    print("sin las 3 mejores ", met(base.r[base.r < r[-3]]))
    print("sin la abierta    ", met(base[base.motivo != "fin"].r))
    print("largos            ", met(base[base.lado > 0].r))
    print("cortos            ", met(base[base.lado < 0].r))
    vc = velas_4h(solo_completas=True)
    print("solo velas 4h completas", met(test(simular(vc)).r))
    todo = simular(v)
    for a, b, nom in ((None, "2024-03-27", "train"), ("2024-03-27", "2025-06-11", "val")):
        x = todo[(todo.t < b) & ((todo.t >= a) if a else True)]
        print(f"{nom:<18}", met(x.r))
