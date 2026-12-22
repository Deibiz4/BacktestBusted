#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
¿Salir sin objetivo de beneficio (solo stop + cierre a las N velas) mejora a CCI, KELTNER y KERM
con las reglas REALES de cada bot? (1-oct-2026)

El backtest historico del 30-sep tomaba todas las señales; con RAMP eso dio un veredicto
equivocado porque el bot solo abre 3 a la vez. Aqui:
  - Señales con la ventana de velas de cada estrategia.
  - Cupo de 3 posiciones por bot (CCI standalone) o por familia (MULTI), una por moneda.
    Orden de entrada: CCI standalone por |CCI| (como el bot); MULTI en el orden de su config.
  - Salidas: ACTUAL (SL/TP con parcial, sin timeout) frente a SIN_TP_30 (SL + cierre a 30 velas).
  - Funding aproximado como coste (0,01% cada 8 h sobre el nocional, en los dos sentidos).
  - Control al azar con el MISMO cupo y la MISMA salida: misma vela, misma direccion, moneda al azar.
"""
from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "auditoria"))
sys.path.insert(0, str(ROOT / "scripts" / "divisas"))
import backtest_historico_estrategias as bh  # noqa: E402

FUNDING_H = 0.0001 / 8      # 0,01% cada 8 h
CUPO = 3
N_SEMILLAS = 20
VARIANTES = {"ACTUAL": dict(tp=True, parcial=True, timeout=None),
             "SIN_TP_30": dict(tp=False, parcial=False, timeout=30)}


def estrategias():
    cci_sa = json.load(open(ROOT / "estrategias/claude/config_cci_validadas_por_moneda.json", encoding="utf-8"))
    return {
        "CCI_STANDALONE": dict(ventana=654, monedas=list(cci_sa.items()), prioridad="cci"),
        "CCI_MULTI": dict(ventana=270, monedas=[(c["symbol"], c) for c in bh._validadas("estrategias/metodo_antiguo/cci_ema_momentum_4h/bot_config.json")], prioridad="orden"),
        "KELTNER": dict(ventana=270, monedas=[(c["symbol"], c) for c in bh._validadas("estrategias/keltner_channel_h4/bot_config.json")], prioridad="orden"),
        "KERM": dict(ventana=270, monedas=[(c["symbol"], c) for c in bh._validadas("estrategias/metodo_antiguo/kerm_efficiency_momentum_4h/bot_config.json")], prioridad="orden"),
    }


def senales(args):
    """(sym, [(dt, i, d, e, sl_d, tp_d, prioridad)])."""
    nombre, sym, cfg, ventana, orden = args
    import hyperliquid_multi_signals as ms
    import hyperliquid_cci_signals as cs
    df = bh.cargar(sym, "4h")
    if df is None or len(df) < ventana + 50:
        return nombre, sym, []
    fn = {"CCI_MULTI": ms.cci_signal, "KELTNER": ms.keltner_signal, "KERM": ms.kerm_signal}.get(nombre)
    out = []
    for i in range(ventana - 1, len(df)):
        w = df.iloc[i - ventana + 1:i + 1].reset_index(drop=True)
        if nombre == "CCI_STANDALONE":
            cs_ = cs.compute_candidates({sym: w}, {sym: cfg})
            c = cs_[0] if cs_ else None
            prio = c.priority_score if c else 0
        else:
            c = fn(w, cfg) if len(w) >= 210 else None
            prio = -orden  # primero las que van antes en la config
        if c is None:
            continue
        d = 1 if c.direction == "LONG" else -1
        out.append((df["dt"].iloc[i], i, d, float(c.entry_price), abs(c.entry_price - c.sl_price),
                    abs(c.tp_price - c.entry_price), prio))
    return nombre, sym, out


class Datos:
    def __init__(self, syms):
        self.df = {s: bh.cargar(s, "4h") for s in syms}
        self.df = {s: d for s, d in self.df.items() if d is not None}
        self.pos = {s: {t: k for k, t in enumerate(d["dt"])} for s, d in self.df.items()}
        self.arr = {s: (d["high"].to_numpy(), d["low"].to_numpy(), d["close"].to_numpy(), bh.atr_rma(d)) for s, d in self.df.items()}


def simular(datos, sym, i, d, e, sl_d, tp_d, var):
    h, l, c, _ = datos.arr[sym]
    r, j = bh.simular(h, l, c, i, d, e, sl_d, tp_d if var["tp"] else tp_d, var["parcial"], var["timeout"],
                      usar_tp=var["tp"])
    if r is None:
        return None, None
    horas = (j - i) * 4
    return r - horas * FUNDING_H * e / sl_d, datos.df[sym]["dt"].iloc[j]


def cartera(eventos, datos, var):
    """eventos: dt -> [(sym, i, d, e, sl_d, tp_d, prio)]. Cupo de 3, una posicion por moneda."""
    abiertas, res = {}, []
    for t in sorted(eventos):
        for s in [s for s, fin in abiertas.items() if fin <= t]:
            del abiertas[s]
        for (sym, i, d, e, sl_d, tp_d, prio) in sorted(eventos[t], key=lambda x: -x[6]):
            if sym in abiertas or len(abiertas) >= CUPO:
                continue
            r, fin = simular(datos, sym, i, d, e, sl_d, tp_d, var)
            if r is None:
                continue
            abiertas[sym] = fin
            res.append((t, r))
    return res


def eventos_azar(eventos, datos, universo, rng):
    """Misma vela y direccion, moneda al azar del universo, mismos multiplos de ATR."""
    out = defaultdict(list)
    for t, lst in eventos.items():
        disp = []
        for s in universo:
            k = datos.pos[s].get(t, -1)
            if k >= 300 and np.isfinite(datos.arr[s][3][k]) and datos.arr[s][3][k] > 0:
                disp.append((s, k))
        rng.shuffle(disp)
        for (sym, i, d, e, sl_d, tp_d, prio), (s, k) in zip(lst, disp):
            a0 = datos.arr[sym][3][i]
            if not (np.isfinite(a0) and a0 > 0):
                continue
            a, c = datos.arr[s][3][k], datos.arr[s][2][k]
            out[t].append((s, k, d, c, sl_d / a0 * a, tp_d / a0 * a, rng.random()))
    return out


def metricas(res):
    r = np.array([x for _, x in res])
    if len(r) == 0:
        return dict(n=0)
    g, p = r[r > 0].sum(), -r[r <= 0].sum()
    cum = np.cumsum(r)
    return dict(n=len(r), wr=round((r > 0).mean() * 100, 1), pf=round(g / p, 2) if p else None,
                r_op=round(r.mean(), 3), r_total=round(r.sum(), 1),
                dd=round(float((np.maximum.accumulate(cum) - cum).max()), 1))


def main():
    ests = estrategias()
    tareas = [(n, s, c, e["ventana"], k) for n, e in ests.items() for k, (s, c) in enumerate(e["monedas"])]
    por_est = defaultdict(dict)
    with ProcessPoolExecutor(8) as ex:
        for n, s, sen in ex.map(senales, tareas):
            if sen:
                por_est[n][s] = sen
    for nombre, por_moneda in por_est.items():
        datos = Datos(list(por_moneda))
        universo = list(datos.df)
        eventos = defaultdict(list)
        for s, sen in por_moneda.items():
            for (t, i, d, e, sl_d, tp_d, prio) in sen:
                eventos[t].append((s, i, d, e, sl_d, tp_d, prio))
        print(f"\n{'=' * 92}\n{nombre}: {len(universo)} monedas, {sum(len(v) for v in por_moneda.values())} señales, cupo {CUPO}")
        resumen = {}
        for vn, var in VARIANTES.items():
            real = cartera(eventos, datos, var)
            m = metricas(real)
            azar = [metricas(cartera(eventos_azar(eventos, datos, universo, random.Random(s)), datos, var))["r_op"]
                    for s in range(N_SEMILLAS)]
            resumen[vn] = (m, azar, real)
            print(f"  {vn:<10} n={m['n']:>5} WR={m['wr']:5.1f}% PF={m['pf']} R/op={m['r_op']:+.3f} R total={m['r_total']:+.1f} "
                  f"DD max={m['dd']}R | azar R/op={np.mean(azar):+.3f} -> ventaja {m['r_op'] - np.mean(azar):+.3f} "
                  f"(semillas que igualan al real: {sum(a >= m['r_op'] for a in azar)}/{N_SEMILLAS})")
        print("  por año, R/op (ACTUAL | SIN_TP_30):")
        anios = defaultdict(lambda: defaultdict(list))
        for vn in VARIANTES:
            for t, r in resumen[vn][2]:
                anios[t.year][vn].append(r)
        for y in sorted(anios):
            a, b = anios[y]["ACTUAL"], anios[y]["SIN_TP_30"]
            print(f"    {y}: {np.mean(a) if a else float('nan'):+.3f} (n={len(a)}) | {np.mean(b) if b else float('nan'):+.3f} (n={len(b)})")


if __name__ == "__main__":
    main()
