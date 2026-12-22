#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""(7-dic-2026) UT Bot Strategy with Risk Management [TradeIQ]: ¿es rentable? TradingView le da PF 1,5 en BTC 4H.

Señal (UT Bot de QuantNomad): línea de stop ATR que sigue al precio (key 3 × ATR 10). Compra cuando el cierre la cruza
hacia arriba y vende cuando la cruza hacia abajo. Filtro: volumen de la vela >= 1,2 × la media de 20 velas anteriores.
Salidas: stop fijo de 2 × ATR14 desde el cierre de la señal, o la señal UT contraria, que cierra y da la vuelta si pasa
el filtro.

Parte A, réplica del Pine en BTC 4H: entrada a la apertura siguiente, comisión 0,05 %, riesgo del 1 % y los guardas
(3 entradas al día, límite diario del 3 %, pausa tras 4 pérdidas seguidas, corte al 25 % de caída). PF en dinero, como
TradingView, por periodos.
Parte B, el listón: motor de la batería con 32 monedas, cupo 4, comisión, funding, tramos train/val/test, 20 sorteos
al azar, rejilla de vecinos y Sharpe deflactado.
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


def atr_rma(h, l, c, n):
    c1 = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - c1), np.abs(l - c1)]), axis=0)
    return pd.Series(tr).ewm(alpha=1 / n, adjust=False).mean().to_numpy()


def ut_bot(df, key=3.0, atr_n=10, vol_mult=1.2, vol_len=20, fuente="close"):
    h, l, c, v = (df[k].to_numpy(float) for k in ("high", "low", "close", "volume"))
    src = c if fuente == "close" else (df["open"].to_numpy(float) + h + l + c) / 4
    nloss = key * atr_rma(h, l, c, atr_n)
    ts = np.zeros(len(c))
    for i in range(1, len(c)):
        p = ts[i - 1]
        if np.isnan(nloss[i]):
            ts[i] = 0.0
        elif src[i] > p and src[i - 1] > p:
            ts[i] = max(p, src[i] - nloss[i])
        elif src[i] < p and src[i - 1] < p:
            ts[i] = min(p, src[i] + nloss[i])
        else:
            ts[i] = src[i] - nloss[i] if src[i] > p else src[i] + nloss[i]
    s1, t1 = np.r_[np.nan, src[:-1]], np.r_[np.nan, ts[:-1]]
    compra = (src > ts) & (s1 <= t1)
    venta = (src < ts) & (s1 >= t1)
    vol_ok = np.ones(len(c), bool) if not vol_mult else v >= pd.Series(v).rolling(vol_len).mean().shift(1).to_numpy() * vol_mult
    return compra, venta, vol_ok


# ───────────────────────────── Parte A: réplica del Pine en BTC 4H ─────────────────────────────
def replica_btc(df, desde="2021-01-01", key=3.0, atr_n=10, vol_mult=1.2, sl_atr=2.0, riesgo=0.01, fee=0.0005, guardas=True, lados=(1, -1)):
    compra, venta, vol_ok = ut_bot(df, key, atr_n, vol_mult)
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    atr14 = atr_rma(h, l, c, 14)
    dt = df["dt"].to_numpy()
    eq = pico = 10000.0
    pos = None          # dict(d, q, e, stop, t)
    ops = []
    racha = pausa_hasta = 0
    dia, eq_dia, n_dia, muerto = None, eq, 0, False
    i0 = int(np.searchsorted(dt, np.datetime64(desde)))
    pendiente = None    # orden a ejecutar en la apertura de la vela siguiente: ('cerrar',) o ('abrir', d, stop, q)

    def cerrar(j, px, motivo):
        nonlocal eq, pos, racha, pausa_hasta
        pnl = pos["d"] * (px - pos["e"]) * pos["q"] - fee * pos["q"] * (pos["e"] + px)
        eq += pnl
        ops.append(dict(abierta=pos["t"], cerrada=dt[j], d=pos["d"], pnl=pnl, r=pnl / pos["riesgo"], motivo=motivo))
        racha = racha + 1 if pnl < 0 else 0
        if guardas and racha >= 4:
            pausa_hasta, racha = j + 24, 0
        pos = None

    for i in range(max(i0, 30), len(c)):
        # 1) órdenes de la vela anterior, a la apertura
        if pendiente:
            if pos and pendiente[0] in ("cerrar", "abrir"):
                cerrar(i, o[i], "UT contraria")
            if pendiente[0] == "abrir":
                _, d, stop, q, riesgo_usd = pendiente
                pos = dict(d=d, q=q, e=o[i], stop=stop, t=dt[i], riesgo=riesgo_usd)
            pendiente = None
        # 2) stop dentro de la vela
        if pos and ((pos["d"] == 1 and l[i] <= pos["stop"]) or (pos["d"] == -1 and h[i] >= pos["stop"])):
            px = min(o[i], pos["stop"]) if pos["d"] == 1 else max(o[i], pos["stop"])
            cerrar(i, px, "stop")
        # 3) guardas del día
        d_hoy = pd.Timestamp(dt[i]).date()
        if d_hoy != dia:
            dia, eq_dia, n_dia = d_hoy, eq, 0
        pico = max(pico, eq)
        if guardas and (pico - eq) / pico >= 0.25:
            muerto = True
        dia_bloq = guardas and (eq - eq_dia) / eq_dia <= -0.03
        puede = not guardas or (not muerto and not dia_bloq and n_dia < 3 and i >= pausa_hasta)
        # 4) señales al cierre
        sl, ss = compra[i] and vol_ok[i] and 1 in lados, venta[i] and vol_ok[i] and -1 in lados
        d_pos = pos["d"] if pos else 0
        go = 1 if (puede and sl and d_pos != 1) else (-1 if (puede and ss and d_pos != -1) else 0)
        if go:
            stop = c[i] - go * sl_atr * atr14[i]
            dist = abs(c[i] - stop)
            q = min(eq * riesgo / dist, eq / c[i])
            pendiente = ("abrir", go, stop, q, q * dist)
            n_dia += 1
        elif pos and ((pos["d"] == 1 and venta[i]) or (pos["d"] == -1 and compra[i])):
            pendiente = ("cerrar",)
        if guardas and (muerto or dia_bloq) and pos:
            pendiente = ("cerrar",)
    return pd.DataFrame(ops), eq


def pf(x):
    g, p = x[x > 0].sum(), -x[x < 0].sum()
    return g / p if p > 0 else np.nan


def parte_a():
    df = M.Datos.de("4H").df["BTC"]
    print("=== Parte A · réplica del Pine en BTC 4H (Binance), entrada a la apertura siguiente, 1 % de riesgo")
    for desde, guard in (("2021-01-01", True), ("2021-01-01", False), ("2018-01-01", True)):
        ops, eq = replica_btc(df, desde, guardas=guard)
        ops["año"] = pd.to_datetime(ops.cerrada).dt.year
        print(f"\nDesde {desde} · guardas {'sí' if guard else 'no'}: {len(ops)} ops · PF {pf(ops.pnl):.2f} · "
              f"capital 10.000 → {eq:,.0f} $ · acierto {(ops.pnl > 0).mean() * 100:.0f} % · {ops.r.mean():+.3f} R/op")
        for nombre, m in (("hasta 2024 (donde eligieron)", ops.año <= 2024), ("2025-2026 (su comprobación)", ops.año >= 2025)):
            x = ops[m]
            if len(x):
                print(f"   {nombre}: {len(x)} ops · PF {pf(x.pnl):.2f} · {x.r.sum():+.1f} R")
        print("   por año (R):", {int(k): round(v, 1) for k, v in ops.groupby("año").r.sum().items()})


# ───────────────────────────── Parte B: el listón ─────────────────────────────
def generar(datos, p, solo=None, lados=(1, -1)):
    sen = M.Senales()
    for sym, df in datos.df.items():
        if solo and sym not in solo:
            continue
        compra, venta, vol_ok = ut_bot(df, p["key"], p["atr"], p["vol"])
        c = df["close"].to_numpy(float)
        atr14 = datos.arr[sym][3]
        sen.salidas_ind[sym] = (venta, compra)          # el largo sale con la venta UT y el corto con la compra
        for i in np.where((compra | venta) & vol_ok)[0]:
            if i < 50:
                continue
            d = 1 if compra[i] else -1
            if d not in lados:
                continue
            sen.add(df, sym, i, d, c[i], p["sl"] * atr14[i])
    return sen


def parte_b():
    datos = M.Datos.de("4H")
    rejilla = {f"key{k} atr{a} vol{v} sl{s}": dict(key=k, atr=a, vol=v, sl=s)
               for k in (2.0, 3.0, 4.0) for a in (10, 14) for v in (0, 1.2) for s in (1.5, 2.0, 3.0)}
    sal = M.Salida()
    for nombre, solo in (("Solo BTC", {"BTC"}), ("32 monedas", None)):
        print(f"\n=== Parte B · {nombre} · 4H · cupo 4, comisión 0,05 % por lado y funding")
        res = {k: M.cartera(datos, generar(datos, p, solo), sal) for k, p in rejilla.items()}
        orig = "key3.0 atr10 vol1.2 sl2.0"
        eleg = max(res, key=lambda k: M.resumen(res[k], "train")["r"])
        for etq in dict.fromkeys([orig, eleg]):
            r = res[etq]
            sen = generar(datos, rejilla[etq], solo)
            print(f"\n  {etq}{' (la del Pine)' if etq == orig else ''}{' (mejor en entrenamiento)' if etq == eleg else ''}")
            for tr in ("train", "val", "test"):
                x = M.resumen(r, tr)
                zs = [M.resumen(M.cartera(datos, sen, sal, eventos=azar(sen, datos, s)), tr)["r_op"] for s in range(M.SEMILLAS)]
                print(f"    {tr:5s} {x['n']:5d} ops  {x['r']:+8.1f} R  {x['r_op']:+.3f} R/op  PF {x['pf']}  acierto {x['wr']} %  "
                      f"caída {x['dd']} R | azar {np.mean(zs):+.3f}, gana {sum(x['r_op'] > z for z in zs)}/20")
            oos = [rr for t, _, _, rr in r if M.tramo(t) != "train"]
            print("    Sharpe deflactado (val+test, 159 ideas):", M.sharpe_deflactado(oos, 159))
        pos = np.mean([M.resumen(v, "test")["r"] > 0 for v in res.values()]) * 100
        print(f"  Rejilla de {len(res)} variantes: {pos:.0f} % positivas en test; "
              f"{np.mean([M.resumen(v, 'val')['r'] > 0 for v in res.values()]) * 100:.0f} % en validación")


def azar(sen, datos, semilla):
    """Mismas señales (moneda, lado, stop) en una vela al azar del mismo año y moneda."""
    rng = np.random.default_rng(100 + semilla)
    out = {}
    for t, lista in sen.eventos.items():
        for (sym, i, d, e, sl_d, lim, prio) in lista:
            df = datos.df[sym]
            años = df["dt"].dt.year.to_numpy()
            cand = np.where(años == pd.Timestamp(t).year)[0]
            cand = cand[cand > 50]
            k = int(rng.choice(cand))
            c = df["close"].iloc[k]
            out.setdefault(df["dt"].iloc[k], []).append((sym, k, d, float(c), sl_d / e * c, lim, prio))
    return out


if __name__ == "__main__":
    parte_a()
    parte_b()
