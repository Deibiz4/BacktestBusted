#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Keltner y CCI en otros marcos temporales: 1 hora y diario (5-oct-2026).

Las dos estrategias que pasan el liston operan en 4 h. ¿Funcionan tambien en 1 h y en diario? Serian
estrategias nuevas con la misma logica comprobada, en otros plazos (diversificacion parcial).

  - 32 monedas de la watchlist en Hyperliquid. 1 h: scratch/data_1h (hasta ~25-ago-2026). Diario:
    velas de 4 h agrupadas por dia (hasta oct-2026).
  - KELTNER: canal EMA20 +/- 2,5 x ATR10 con filtro EMA200 (logica de keltner_signal), stop SL x ATR14.
  - CCI: cruce del umbral con filtro EMA opcional (logica de cci_signal), stop SL x ATR14.
  - Salidas: SL/TP con parcial (TP 3/4/6 x ATR) o sin TP con cierre a N velas (N = 30 en 1 h y 4 h;
    en diario 10 y 20 velas).
  - Cartera: cupo 4, una posicion por moneda; comisiones 0,05 %/lado y funding 0,01 %/8 h.
  - Parametros comunes elegidos SOLO con entrenamiento (< 2024-10-02) por R total. Validacion y test
    despues, con control de momento al azar (20 semillas) y vecinos.
Liston (fijado antes): positiva en val y test, gana al momento al azar >= 16/20 en los dos y >= 70 %
de vecinos positivos en test.
"""
from __future__ import annotations

import itertools
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "auditoria"))
sys.path.insert(0, str(ROOT / "scripts" / "divisas"))
import backtest_historico_estrategias as bh  # noqa: E402
import cci_parametros_comunes as cp  # noqa: E402
import keltner_universo_ampliado as ku  # noqa: E402
import retest_multi as rm  # noqa: E402

VAL_INI, TEST_INI = ku.VAL_INI, ku.TEST_INI
CUPO = 4
FUNDING_H = 0.0001 / 8
SALIDA = ROOT / "analisis" / "tendencia_otros_marcos_2026_10_05.json"


def tramo(t):
    return "train" if t < VAL_INI else ("val" if t < TEST_INI else "test")


# ═══════════════════════ Datos por marco temporal ═══════════════════════

class DatosTF:
    """Misma interfaz que backtest_cupo_sin_tp.Datos (df, pos, arr) para cualquier marco."""
    def __init__(self, dfs, horas):
        self.df = {s: d.reset_index(drop=True) for s, d in dfs.items() if d is not None and len(d) > 400}
        self.pos = {s: {t: k for k, t in enumerate(d["dt"])} for s, d in self.df.items()}
        self.arr = {s: (d["high"].to_numpy(), d["low"].to_numpy(), d["close"].to_numpy(), bh.atr_rma(d)) for s, d in self.df.items()}
        self.horas = horas


def cargar_1h(sym):
    for nombre in (f"{sym}_1h.csv", f"{sym}USDT_1h.csv"):
        p = ROOT / "scratch" / "data_1h" / nombre
        if p.exists():
            d = pd.read_csv(p)
            c0 = d.columns[0]
            t = pd.to_datetime(d[c0], unit="ms") if np.issubdtype(d[c0].dtype, np.number) else pd.to_datetime(d[c0])
            out = pd.DataFrame({"dt": t, "open": d[d.columns[1]], "high": d[d.columns[2]], "low": d[d.columns[3]],
                                "close": d[d.columns[4]]}).dropna()
            return out.drop_duplicates("dt").sort_values("dt").reset_index(drop=True)
    return None


def cargar_1d(sym):
    d = bh.cargar(sym, "4h")
    if d is None:
        return None
    g = d.set_index("dt").resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    return g.reset_index()


# ═══════════════════════ Señales vectorizadas ═══════════════════════

def ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().to_numpy()


def eventos_keltner(datos, sl):
    ev = defaultdict(list)
    for k, (s, df) in enumerate(datos.df.items()):
        h, l, c, atr14 = datos.arr[s]
        atr10 = bh.atr_rma(df, 10)
        mid = ema(c, 20)
        e200 = ema(c, 200)
        largo = (c > mid + 2.5 * atr10) & (c > e200)
        corto = (c < mid - 2.5 * atr10) & (c < e200)
        for i in np.where(largo | corto)[0]:
            if i < 300 or not np.isfinite(atr14[i]) or atr14[i] <= 0 or sl * atr14[i] > 0.25 * c[i]:
                continue
            ev[df["dt"].iloc[i]].append((s, int(i), 1 if largo[i] else -1, float(c[i]), float(sl * atr14[i]), float(atr14[i]), -k))
    return ev


def eventos_cci(datos, n, umbral, ema_n, sl):
    ev = defaultdict(list)
    for s, df in datos.df.items():
        h, l, c, atr14 = datos.arr[s]
        x = cp.cci((h + l + c) / 3, n)
        arriba = np.r_[False, (x[:-1] < umbral) & (x[1:] >= umbral)]
        abajo = np.r_[False, (x[:-1] > -umbral) & (x[1:] <= -umbral)]
        if ema_n:
            e = ema(c, ema_n)
            arriba &= c > e
            abajo &= c < e
        for i in np.where(arriba | abajo)[0]:
            if i < 300 or not np.isfinite(atr14[i]) or atr14[i] <= 0 or sl * atr14[i] > 0.25 * c[i]:
                continue
            ev[df["dt"].iloc[i]].append((s, int(i), 1 if arriba[i] else -1, float(c[i]), float(sl * atr14[i]), float(atr14[i]), abs(float(x[i]))))
    return ev


# ═══════════════════════ Cartera ═══════════════════════

def cartera(datos, ev, salida):
    """salida: ('TP', mult) con parcial, o ('TIEMPO', N). En ev, tp_d viaja como ATR14 de entrada."""
    abiertas, res = {}, []
    for t in sorted(ev):
        for s in [s for s, fin in abiertas.items() if fin <= t]:
            del abiertas[s]
        for (sym, i, d, e, sl_d, atr0, prio) in sorted(ev[t], key=lambda x: -x[6]):
            if sym in abiertas or len(abiertas) >= CUPO:
                continue
            h, l, c, _ = datos.arr[sym]
            if salida[0] == "TP":
                r, j = bh.simular(h, l, c, i, d, e, sl_d, salida[1] * atr0, True, None)
            else:
                r, j = bh.simular(h, l, c, i, d, e, sl_d, 0.0, False, salida[1], usar_tp=False)
            if r is None:
                continue
            r -= (j - i) * datos.horas * FUNDING_H * e / sl_d
            abiertas[sym] = datos.df[sym]["dt"].iloc[j]
            res.append((t, r))
    return res


def resumen(res, tr):
    r = np.array([x for t, x in res if tramo(t) == tr])
    if len(r) == 0:
        return dict(n=0, r=0.0, r_op=0.0, dd=0.0)
    cum = np.cumsum(r)
    return dict(n=int(len(r)), r=round(float(r.sum()), 1), r_op=round(float(r.mean()), 3),
                wr=round(float((r > 0).mean()) * 100, 1), dd=round(float((np.maximum.accumulate(cum) - cum).max()), 1))


def estudiar(nombre, datos, rejilla, gen_eventos):
    """rejilla: dict clave -> (params señal, salida). gen_eventos(params) -> eventos."""
    cache_ev, res = {}, {}
    for clave, (ps, sal) in rejilla.items():
        if ps not in cache_ev:
            cache_ev[ps] = gen_eventos(ps)
        res[clave] = cartera(datos, cache_ev[ps], sal)
    orden = sorted(rejilla, key=lambda k: resumen(res[k], "train")["r"], reverse=True)
    eleg = orden[0]
    print(f"\n{'=' * 100}\n{nombre}: mejores en ENTRENAMIENTO")
    for k in orden[:5]:
        x = resumen(res[k], "train")
        print(f"   {k:<40} R={x['r']:+8.1f} R/op={x['r_op']:+.3f} n={x['n']} DD={x['dd']}")
    ps, sal = rejilla[eleg]
    ev = cache_ev[ps]
    az = [cartera(datos, rm.eventos_momento_azar(ev, datos, random.Random(100 + s)), sal) for s in range(20)]
    out = {"elegido": eleg}
    for tr in ("train", "val", "test"):
        x = resumen(res[eleg], tr)
        zs = [resumen(z, tr)["r_op"] for z in az]
        x["gana_momento_azar"] = int(sum(x["r_op"] > z for z in zs))
        x["momento_azar_r_op"] = round(float(np.mean(zs)), 3)
        out[tr] = x
        print(f"   {tr:<5} n={x['n']:>5} R={x['r']:+8.1f} R/op={x['r_op']:+.3f} WR={x.get('wr')}% DD={x['dd']}R | "
              f"momento azar {x['momento_azar_r_op']:+.3f} (gana {x['gana_momento_azar']}/20)")
    # Vecinos: las 8 claves siguientes del ranking de entrenamiento que difieren del elegido
    vec = [resumen(res[k], "test")["r"] for k in orden[1:9]]
    pos = float(np.mean([v > 0 for v in vec])) * 100
    out["vecinos_test_positivos_pct"] = pos
    aprobado = (out["val"]["r"] > 0 and out["test"]["r"] > 0 and out["val"]["gana_momento_azar"] >= 16
                and out["test"]["gana_momento_azar"] >= 16 and pos >= 70)
    out["aprobado"] = bool(aprobado)
    print(f"   vecinos (8 siguientes de entrenamiento) positivos en test: {pos:.0f} %  =>  {'APROBADO' if aprobado else 'NO APROBADO'}")
    return out


def main():
    uni = ku.universo()
    resultado = {}
    for marco, horas, cargador, n_tiempo in (("1H", 1, cargar_1h, [30]), ("1D", 24, cargar_1d, [10, 20])):
        datos = DatosTF({s: cargador(s) for s in uni}, horas)
        print(f"\n######## {marco}: {len(datos.df)} monedas ########")
        salidas = [("TP", m) for m in (3, 4, 6)] + [("TIEMPO", n) for n in n_tiempo]
        rej_k = {f"KELTNER SL{sl} {s[0]}{s[1]}": ((sl,), s) for sl in (1.5, 2.0, 2.5, 3.0) for s in salidas}
        resultado[f"KELTNER_{marco}"] = estudiar(f"KELTNER {marco}", datos, rej_k, lambda ps: eventos_keltner(datos, *ps))
        rej_c = {f"CCI {n}/{u}/EMA{e} SL{sl} {s[0]}{s[1]}": ((n, u, e, sl), s)
                 for n, u, e, sl in itertools.product((20, 40), (100, 150), (0, 100), (1.5, 2.5)) for s in salidas}
        resultado[f"CCI_{marco}"] = estudiar(f"CCI {marco}", datos, rej_c, lambda ps: eventos_cci(datos, *ps))
    SALIDA.write_text(json.dumps(resultado, indent=1, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
