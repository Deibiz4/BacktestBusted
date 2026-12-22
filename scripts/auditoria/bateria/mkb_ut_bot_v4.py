#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""(7-dic-2026) "MKB UT Bot MTF Pro V4 - Smart Trend Filter" en 4H: ¿es rentable?

Réplica del Pine con los valores por defecto en 4H:
  - UT Bot con el conjunto "15m" (key 3, ATR 14). Modo Standalone y filtro "Balanced", así que no hay filtro MTF.
  - Consolidación: hacen falta 2 de estos 3 avisos: ADX(14) < 20, CHOP(14) > 61,8, más de 3 giros UT en 20 velas.
    Durante la consolidación se fija el rango de 20 velas y se espera a que el cierre lo rompa con 0,15 ATR de margen
    a favor de la tendencia UT (la ruptura también vale como entrada). Mientras tanto se bloquean las entradas.
  - Reentradas RB/RS: con la tendencia UT, tras tocar la EMA 20 (± 0,25 ATR), una vela que cierra por encima del
    máximo anterior y alcista. Validez de 8 velas, enfriamiento de 5, solo sin posición.
  - Stop "Hybrid": el más lejano entre el último swing (pivote 5/5, menos de 50 velas, 0,3 ATR de margen) y la línea
    UT (o 2 ATR), y como mínimo a 0,5 ATR.
  - Trailing "Hybrid" desde +0,5 R o desde que se toca TP1. Break-even al tocar TP1; tras TP2 el stop va a TP1.
    TP1 y TP2 son solo visuales: el máximo/mínimo del día y de la semana anteriores y los swings locales.
  - Sale con la señal UT contraria sin filtrar y da la vuelta si la contraria pasa los filtros.
  - Señal al cierre y orden a la apertura siguiente. Riesgo fijo de 100 $ sobre 10.000 $, exposición máxima del 90 %.
  - El Pine viene con COMISIÓN 0 y DESLIZAMIENTO 0. Aquí se mide con y sin costes (0,05 % por lado + funding).
Luego, el listón: 32 monedas (cada una por su cuenta, como en TradingView), tramos train/val/test, control con las
mismas entradas en velas al azar (20 sorteos), rejilla de 24 variantes y Sharpe deflactado.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI))
import motor as M  # noqa: E402

FEE, FUND_H = 0.0005, 0.0001 / 8


def rma(x, n):
    return pd.Series(x).ewm(alpha=1 / n, adjust=False).mean().to_numpy()


def preparar(df, key=3, atr_n=14, adx_min=20.0, chop_max=61.8, max_flips=3, avisos=2, filtro=True):
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    n = len(c)
    c1 = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - c1), np.abs(l - c1)]), axis=0)
    atr = rma(tr, atr_n)
    ts = np.zeros(n)
    nl = key * atr
    for i in range(1, n):
        p = ts[i - 1]
        if c[i] > p and c[i - 1] > p:
            ts[i] = max(p, c[i] - nl[i])
        elif c[i] < p and c[i - 1] < p:
            ts[i] = min(p, c[i] + nl[i])
        else:
            ts[i] = c[i] - nl[i] if c[i] > p else c[i] + nl[i]
    t1 = np.r_[np.nan, ts[:-1]]
    raw_buy = (c > ts) & (c1 <= t1)
    raw_sell = (c < ts) & (c1 >= t1)
    adx = M.adx(h, l, c, 14)
    rng = pd.Series(h).rolling(14).max().to_numpy() - pd.Series(l).rolling(14).min().to_numpy()
    chop = 100 * np.log10(pd.Series(tr).rolling(14).sum().to_numpy() / rng) / np.log10(14)
    flips = pd.Series((raw_buy | raw_sell).astype(float)).rolling(20).sum().to_numpy()
    warn = (adx < adx_min).astype(int) + (chop > chop_max).astype(int) + (flips > max_flips).astype(int)
    listo = ~np.isnan(chop) & ~np.isnan(flips)
    consol = filtro & listo & (warn >= avisos)
    ema20 = pd.Series(c).ewm(span=20, adjust=False).mean().to_numpy()
    ph = pd.Series(h).rolling(20).max().shift(1).to_numpy()
    pl = pd.Series(l).rolling(20).min().shift(1).to_numpy()
    # pivotes 5/5: se conocen 5 velas después
    piv_h = np.full(n, np.nan)
    piv_l = np.full(n, np.nan)
    for i in range(10, n):
        k = i - 5
        if h[k] == h[i - 10:i + 1].max():
            piv_h[i] = h[k]
        if l[k] == l[i - 10:i + 1].min():
            piv_l[i] = l[k]
    # máximo/mínimo del día y de la semana anteriores
    dt = pd.to_datetime(df["dt"])
    dia, sem = dt.dt.floor("D"), dt.dt.to_period("W-SUN").dt.start_time
    gd = pd.DataFrame({"g": dia, "h": h, "l": l}).groupby("g").agg(h=("h", "max"), l=("l", "min")).shift(1)
    gw = pd.DataFrame({"g": sem, "h": h, "l": l}).groupby("g").agg(h=("h", "max"), l=("l", "min")).shift(1)
    pdh, pdl = gd.h.reindex(dia).to_numpy(), gd.l.reindex(dia).to_numpy()
    pwh, pwl = gw.h.reindex(sem).to_numpy(), gw.l.reindex(sem).to_numpy()
    return dict(o=o, h=h, l=l, c=c, atr=atr, ts=ts, raw_buy=raw_buy, raw_sell=raw_sell, consol=consol, listo=listo,
                filtro=filtro, ema20=ema20, ph=ph, pl=pl, piv_h=piv_h, piv_l=piv_l, pdh=pdh, pdl=pdl, pwh=pwh, pwl=pwl,
                dt=dt.to_numpy())


def objetivos(P, i, d, ref, niveles):
    """TP más cercano a favor, a >= 0,25 ATR, entre los niveles guardados (swings + día y semana anteriores)."""
    gap, buf = max(P["atr"][i] * 0.25, 1e-12), P["atr"][i] * 0.05
    extra = [P["pdh"][i], P["pdl"][i], P["pwh"][i], P["pwl"][i]]
    mejor = None
    for lv in list(niveles) + extra:
        if lv is None or not np.isfinite(lv):
            continue
        a = lv - buf if d == 1 else lv + buf
        if (d == 1 and a >= ref + gap) or (d == -1 and a <= ref - gap):
            if mejor is None or (a < mejor if d == 1 else a > mejor):
                mejor = a
    return mejor


def simular(P, reentradas=True, costes=True, horas=4, entradas_forzadas=None):
    """Devuelve una lista de operaciones (abierta_dt, d, r, pnl_usd, motivo_entrada). entradas_forzadas: {i: d} para el
    control al azar (se ignoran las señales propias de entrada, todo lo demás igual)."""
    o, h, l, c, atr, ts = P["o"], P["h"], P["l"], P["c"], P["atr"], P["ts"]
    n = len(c)
    eq = 10000.0
    pos = None
    pend = None
    ops = []
    # estado de rango, retrocesos y niveles
    r_lock = r_used = False
    r_hi = r_lo = r_atr = None
    r_ini = 0
    upc = dnc = 0
    bull_pb = bear_pb = None
    last_rb = last_rs = -10 ** 9
    swing_h = swing_l = None
    swing_h_i = swing_l_i = -10 ** 9
    loc_h, loc_l = [], []

    def cerrar(j, px):
        nonlocal pos, eq
        d = pos["d"]
        coste = (FEE * pos["q"] * (pos["e"] + px) + FUND_H * horas * (j - pos["i"]) * pos["q"] * pos["e"]) if costes else 0.0
        pnl = d * (px - pos["e"]) * pos["q"] - coste
        eq += pnl
        ops.append((P["dt"][pos["i"]], d, pnl / pos["riesgo_usd"], pnl, pos["tipo"]))
        pos = None

    for i in range(60, n):
        # 1) órdenes a la apertura
        if pend is not None:
            accion = pend
            pend = None
            if accion[0] in ("cerrar", "abrir") and pos is not None:
                cerrar(i, o[i])
            if accion[0] == "abrir":
                _, d, sl, tp1, tp2, tipo = accion
                e = o[i]
                dist = (e - sl) * d
                if dist > 0:
                    q = min(100.0 / dist, eq * 0.9 / e)
                    pos = dict(d=d, e=e, sl=sl, tsl=sl, riesgo=dist, q=q, riesgo_usd=q * dist, i=i, tp1=tp1, tp2=tp2,
                               hit1=False, hit2=False, trail=False, tipo=tipo)
        # 2) stop dentro de la vela (el colocado al cierre anterior)
        if pos is not None:
            s = pos["tsl"]
            if pos["d"] == 1 and l[i] <= s:
                cerrar(i, min(o[i], s))
            elif pos["d"] == -1 and h[i] >= s:
                cerrar(i, max(o[i], s))
        # 3) al cierre: niveles de estructura
        if np.isfinite(P["piv_h"][i]):
            swing_h, swing_h_i = P["piv_h"][i], i - 5
            loc_h = ([P["piv_h"][i]] + loc_h)[:30]
        if np.isfinite(P["piv_l"][i]):
            swing_l, swing_l_i = P["piv_l"][i], i - 5
            loc_l = ([P["piv_l"][i]] + loc_l)[:30]
        bull, bear = c[i] > ts[i], c[i] < ts[i]
        rb_raw, rs_raw = P["raw_buy"][i], P["raw_sell"][i]
        consol = P["consol"][i]
        # rango de consolidación y ruptura
        br_buy = br_sell = False
        if not consol:
            r_used = False
        if not P["filtro"]:
            r_lock, upc, dnc = False, 0, 0
        else:
            if r_lock and i - r_ini > 40:
                r_lock, upc, dnc = False, 0, 0
            if consol and not r_lock and not r_used and np.isfinite(P["ph"][i]):
                r_lock, r_hi, r_lo, r_atr, r_ini = True, P["ph"][i], P["pl"][i], atr[i], i
            if r_lock:
                upc = upc + 1 if c[i] > r_hi + r_atr * 0.15 else 0
                dnc = dnc + 1 if c[i] < r_lo - r_atr * 0.15 else 0
                br_buy, br_sell = upc >= 1 and bull, dnc >= 1 and bear
                if br_buy or br_sell:
                    r_lock, r_used, upc, dnc = False, True, 0, 0
        bloq = P["filtro"] and ((not P["listo"][i]) or consol or r_lock)
        allow_l, allow_s = (not bloq) or br_buy, (not bloq) or br_sell
        buy_sig = allow_l and (rb_raw or br_buy)
        sell_sig = allow_s and (rs_raw or br_sell)
        # retrocesos y reentradas
        if not bull or rb_raw or rs_raw or bloq:
            bull_pb = None
        if not bear or rb_raw or rs_raw or bloq:
            bear_pb = None
        if bull_pb is not None and i - bull_pb > 8:
            bull_pb = None
        if bear_pb is not None and i - bear_pb > 8:
            bear_pb = None
        if bull and l[i] <= P["ema20"][i] + atr[i] * 0.25 and allow_l and bull_pb is None and not buy_sig:
            bull_pb = i
        if bear and h[i] >= P["ema20"][i] - atr[i] * 0.25 and allow_s and bear_pb is None and not sell_sig:
            bear_pb = i
        rb = (reentradas and bull and allow_l and not buy_sig and bull_pb is not None and i > bull_pb
              and c[i] > h[i - 1] and c[i] > o[i] and i - last_rb >= 5)
        rs = (reentradas and bear and allow_s and not sell_sig and bear_pb is not None and i > bear_pb
              and c[i] < l[i - 1] and c[i] < o[i] and i - last_rs >= 5)
        if rb:
            last_rb, bull_pb = i, None
        if rs:
            last_rs, bear_pb = i, None
        # 4) gestión de la posición abierta
        dpos = pos["d"] if pos is not None else 0
        if entradas_forzadas is not None:
            d_f = entradas_forzadas.get(i, 0)
            buy_e = d_f == 1 and dpos != 1
            sell_e = d_f == -1 and dpos != -1
            tipo_e = "azar"
        else:
            buy_e = (buy_sig and dpos <= 0) or (rb and dpos == 0)
            sell_e = (sell_sig and dpos >= 0) or (rs and dpos == 0)
            tipo_e = None
        if buy_e and sell_e:
            sell_e = False
        if pos is not None and not buy_e and not sell_e:
            d = pos["d"]
            if (d == 1 and rs_raw) or (d == -1 and rb_raw):
                pend = ("cerrar",)
            else:
                if d == 1:
                    pos["hit1"] |= pos["tp1"] is not None and h[i] >= pos["tp1"]
                    pos["hit2"] |= pos["tp2"] is not None and h[i] >= pos["tp2"]
                else:
                    pos["hit1"] |= pos["tp1"] is not None and l[i] <= pos["tp1"]
                    pos["hit2"] |= pos["tp2"] is not None and l[i] <= pos["tp2"]
                cur_r = d * (c[i] - pos["e"]) / pos["riesgo"]
                if cur_r >= 0.5 or pos["hit1"]:
                    pos["trail"] = True
                if pos["trail"]:
                    ut_c = ts[i] if (ts[i] < c[i] if d == 1 else ts[i] > c[i]) else None
                    if d == 1:
                        st_c = swing_l - atr[i] * 0.3 if swing_l is not None and swing_l_i > pos["i"] else None
                    else:
                        st_c = swing_h + atr[i] * 0.3 if swing_h is not None and swing_h_i > pos["i"] else None
                    cands = [x for x in (ut_c, st_c) if x is not None]
                    if cands:
                        cand = min(cands) if d == 1 else max(cands)
                        if (d == 1 and cand < c[i]) or (d == -1 and cand > c[i]):
                            pos["tsl"] = max(pos["tsl"], cand) if d == 1 else min(pos["tsl"], cand)
                if pos["hit1"] and ((d == 1 and pos["e"] < c[i]) or (d == -1 and pos["e"] > c[i])):
                    pos["tsl"] = max(pos["tsl"], pos["e"]) if d == 1 else min(pos["tsl"], pos["e"])
                if pos["hit2"] and pos["tp1"] is not None and ((d == 1 and pos["tp1"] < c[i]) or (d == -1 and pos["tp1"] > c[i])):
                    pos["tsl"] = max(pos["tsl"], pos["tp1"]) if d == 1 else min(pos["tsl"], pos["tp1"])
        # 5) entradas (y vuelta)
        if buy_e or sell_e:
            d = 1 if buy_e else -1
            a = atr[i]
            if d == 1:
                ok_sw = swing_l is not None and swing_l < c[i] and i - swing_l_i <= 50
                ut_sl = ts[i] if ts[i] < c[i] else c[i] - 2 * a
                sl = min(swing_l - 0.3 * a, ut_sl) if ok_sw else ut_sl
                sl = min(sl, c[i] - 0.5 * a)
            else:
                ok_sw = swing_h is not None and swing_h > c[i] and i - swing_h_i <= 50
                ut_sl = ts[i] if ts[i] > c[i] else c[i] + 2 * a
                sl = max(swing_h + 0.3 * a, ut_sl) if ok_sw else ut_sl
                sl = max(sl, c[i] + 0.5 * a)
            niv = loc_h if d == 1 else loc_l
            tp1 = objetivos(P, i, d, c[i], niv)
            tp2 = objetivos(P, i, d, tp1, niv) if tp1 is not None else None
            tipo = tipo_e or ("RB" if (d == 1 and rb and not buy_sig) or (d == -1 and rs and not sell_sig) else
                              ("ruptura" if (br_buy if d == 1 else br_sell) else "UT"))
            pend = ("abrir", d, sl, tp1, tp2, tipo)
    return ops


def tramo(t):
    return M.tramo(pd.Timestamp(t))


def resumen(ops, tr=None):
    x = [op for op in ops if tr is None or tramo(op[0]) == tr]
    r = np.array([op[2] for op in x])
    usd = np.array([op[3] for op in x])
    if not len(r):
        return dict(n=0, r=0.0, r_op=0.0, pf=None, wr=0.0)
    g, p = usd[usd > 0].sum(), -usd[usd < 0].sum()
    return dict(n=len(r), r=round(r.sum(), 1), r_op=round(r.mean(), 3), pf=round(g / p, 2) if p > 0 else None,
                wr=round((r > 0).mean() * 100, 1))


def entradas_al_azar(P, ops, semilla):
    rng = np.random.default_rng(100 + semilla)
    años = pd.to_datetime(P["dt"]).year
    pos_i = {t: k for k, t in enumerate(P["dt"])}
    out = {}
    for t, d, *_ in ops:
        y = pd.Timestamp(t).year
        cand = np.where(años == y)[0]
        cand = cand[cand > 60]
        out[int(rng.choice(cand)) - 1] = d       # la señal va en la vela anterior a la entrada
    return out


def main():
    datos = M.Datos.de("4H")
    btc = datos.df["BTC"]
    print("=== BTC 4H · réplica con los valores por defecto")
    P = preparar(btc)
    for costes in (False, True):
        ops = simular(P, costes=costes)
        df = pd.DataFrame(ops, columns=["t", "d", "r", "usd", "tipo"])
        df["año"] = pd.to_datetime(df.t).dt.year
        g, p = df.usd[df.usd > 0].sum(), -df.usd[df.usd < 0].sum()
        print(f"\n{'Con' if costes else 'Sin'} costes (como el Pine: {'NO' if costes else 'sí'}): {len(df)} ops desde 2017 · "
              f"PF {g / p:.2f} · {df.r.sum():+.1f} R · {df.r.mean():+.3f} R/op · acierto {(df.r > 0).mean() * 100:.0f} %")
        for desde in (2021, 2023, 2025):
            x = df[df.año >= desde]
            gg, pp = x.usd[x.usd > 0].sum(), -x.usd[x.usd < 0].sum()
            print(f"   desde {desde}: {len(x)} ops · PF {gg / pp:.2f} · {x.r.sum():+.1f} R")
        print("   por año (R):", {int(k): round(v, 1) for k, v in df.groupby("año").r.sum().items()})
        print("   por tipo de entrada:", {k: (len(v), round(v.r.sum(), 1)) for k, v in df.groupby("tipo")})
        for tr in ("train", "val", "test"):
            print(f"   {tr}: {resumen(ops, tr)}")

    print("\n=== Listón · cada moneda por su cuenta, con costes")
    rejilla = {f"key{k} atr{a} filtro{'Sí' if f else 'No'} RB{'Sí' if rb else 'No'}": (k, a, f, rb)
               for k in (2, 3, 4) for a in (10, 14) for f in (True, False) for rb in (True, False)}
    prep = {}
    res = {}
    for etq, (k, a, f, rb) in rejilla.items():
        ops_all = []
        for sym, df in datos.df.items():
            key = (sym, k, a, f)
            if key not in prep:
                prep[key] = preparar(df, k, a, filtro=f)
            ops_all += [(sym,) + op for op in simular(prep[key], reentradas=rb)]
        res[etq] = ops_all
        sin_sym = [op[1:] for op in ops_all]
        print(f"  {etq:32s} train {resumen(sin_sym, 'train')['r_op']:+.3f}  val {resumen(sin_sym, 'val')['r_op']:+.3f}  "
              f"test {resumen(sin_sym, 'test')['r_op']:+.3f} R/op", flush=True)
    orig = "key3 atr14 filtroSí RBSí"
    eleg = max(res, key=lambda e: resumen([op[1:] for op in res[e]], "train")["r"])
    for etq in dict.fromkeys([orig, eleg]):
        k, a, f, rb = rejilla[etq]
        ops_all = res[etq]
        print(f"\n  {etq}{' (la del Pine)' if etq == orig else ''}{' (mejor en entrenamiento)' if etq == eleg else ''}")
        azar = {s: [] for s in range(M.SEMILLAS)}
        for sym in datos.df:
            P = prep[(sym, k, a, f)]
            mias = [op[1:] for op in ops_all if op[0] == sym]
            for s in range(M.SEMILLAS):
                azar[s] += simular(P, reentradas=rb, entradas_forzadas=entradas_al_azar(P, mias, s))
        sin_sym = [op[1:] for op in ops_all]
        for tr in ("train", "val", "test"):
            x = resumen(sin_sym, tr)
            zs = [resumen(azar[s], tr)["r_op"] for s in azar]
            print(f"    {tr:5s} {x['n']:5d} ops {x['r']:+8.1f} R {x['r_op']:+.3f} R/op PF {x['pf']} acierto {x['wr']} % | "
                  f"azar {np.mean(zs):+.3f}, gana {sum(x['r_op'] > z for z in zs)}/20")
        oos = [op[3] for op in ops_all if tramo(op[1]) != "train"]
        print("    Sharpe deflactado (val+test, 160 ideas):", M.sharpe_deflactado(oos, 160))
    pos = np.mean([resumen([op[1:] for op in v], "test")["r"] > 0 for v in res.values()]) * 100
    print(f"  Rejilla: {pos:.0f} % de las {len(res)} variantes positivas en test")


if __name__ == "__main__":
    main()
