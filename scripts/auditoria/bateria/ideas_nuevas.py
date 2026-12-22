#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Ideas nuevas sobre lo que ya funciona (7-oct-2026, analisis/IDEAS_NUEVAS_2026_10_07.md).

  cartera   Cartera combinada: 4 estrategias de tendencia + Keltner 1H
            e Ichimoku 4H. Correlaciones y reparto de riesgo elegido SOLO con entrenamiento.
  meta      Meta-etiquetado: un modelo entrenado con las señales de entrenamiento decide que señales de tendencia
            (Keltner 4H, Keltner 1H, Ichimoku 4H) se descartan. Control: descartar la misma fraccion al azar.
  piramide  Anadir una segunda unidad cuando la operacion va +a R (stop de todo a break-even o sin mover).

Uso: python scripts/auditoria/bateria/ideas_nuevas.py [cartera meta piramide]
"""
from __future__ import annotations

import itertools
import json
import pickle
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor as M  # noqa: E402
import indicadores_1h as I  # noqa: E402
import estrategias_1h as E1  # noqa: E402
from motor import Salida, Senales  # noqa: E402

sys.path.insert(0, str(M.ROOT / "scripts" / "auditoria"))
import backtest_historico_estrategias as bh  # noqa: E402
import tendencia_otros_marcos as tom  # noqa: E402

ROOT = M.ROOT
SALIDA = ROOT / "analisis" / "ideas_nuevas_2026_10_07.json"
CACHE_OPS = ROOT / "scratch" / "ideas_nuevas_ops.pkl"
tramo = M.tramo


# ═══════════════════════ Operaciones de cada estrategia ═══════════════════════

def gen_keltner(datos, p):
    sen = Senales()
    for k, (s, df) in enumerate(datos.df.items()):
        h, l, c, atr = datos.arr[s]
        a10 = bh.atr_rma(df, 10)
        mid, e200 = I.ema(c, 20), I.ema(c, 200)
        largo = (c > mid + 2.5 * a10) & (c > e200)
        corto = (c < mid - 2.5 * a10) & (c < e200)
        for i in np.where(largo | corto)[0]:
            if i >= 300 and np.isfinite(atr[i]) and atr[i] > 0:
                sen.add(df, s, i, 1 if largo[i] else -1, c[i], p["sl"] * atr[i], -k)
    return sen, Salida(objetivo_r=p["tp"] / p["sl"], velas=M.MAX_VELAS)


def gen_ichimoku(datos, p):
    return E1.simple(E1.f_ichimoku)(datos, dict(p, velas=48))


ESTRATEGIAS_MOTOR = {
    # mismas reglas que los bots, sin el cierre parcial de Keltner (para comparar todo con el mismo motor)
    "KELTNER_4H": ("4H", gen_keltner, {"sl": 2.5, "tp": 6.0}),
    "KELTNER_1H": ("1H", gen_keltner, {"sl": 2.5, "tp": 6.0}),
    "ICHIMOKU_4H": ("4H", gen_ichimoku, {"sl": 2.0, "tp": 4.0}),
}


def cartera_full(datos, sen, sal, eventos=None, cupo=M.CUPO, piramide=None):
    """Como motor.cartera pero devuelve (t, t_fin, sym, d, r, sl_pct). piramide=(a, mover_stop, tam) o None."""
    ev = eventos if eventos is not None else sen.eventos
    abiertas, res = {}, []
    for t in sorted(ev):
        for s in [s for s, f in abiertas.items() if f <= t]:
            del abiertas[s]
        for (sym, i, d, e, sl_d, lim, prio) in sorted(ev[t], key=lambda x: -x[6]):
            if sym in abiertas or len(abiertas) >= cupo:
                continue
            if piramide:
                r, j = simular_piramide(datos, sym, i, d, e, sl_d, sal, *piramide)
            else:
                r, j = M.simular(datos, sym, i, d, e, sl_d, sal, sen.salidas_ind.get(sym))
            if r is None:
                continue
            fin = datos.df[sym]["dt"].iloc[j]
            abiertas[sym] = fin
            res.append((t, fin, sym, d, r, sl_d / e))
    return res


def ops_keltner_1h_real():
    """Keltner 1H como en el bot en papel (con cierre parcial), via tendencia_otros_marcos."""
    datos = tom.DatosTF({s: tom.cargar_1h(s) for s in M.ku.universo()}, 1)
    ev = tom.eventos_keltner(datos, 2.5)
    abiertas, res = {}, []
    for t in sorted(ev):
        for s in [s for s, f in abiertas.items() if f <= t]:
            del abiertas[s]
        for (sym, i, d, e, sl_d, atr0, prio) in sorted(ev[t], key=lambda x: -x[6]):
            if sym in abiertas or len(abiertas) >= tom.CUPO:
                continue
            h, l, c, _ = datos.arr[sym]
            r, j = bh.simular(h, l, c, i, d, e, sl_d, 6.0 * atr0, True, None)
            if r is None:
                continue
            r -= (j - i) * tom.FUNDING_H * e / sl_d
            fin = datos.df[sym]["dt"].iloc[j]
            abiertas[sym] = fin
            res.append((pd.Timestamp(t), pd.Timestamp(fin), float(r), sl_d / e, sym))
    return res


def operaciones_cartera():
    if CACHE_OPS.exists():
        return pickle.load(open(CACHE_OPS, "rb"))
    reales = pickle.load(open(ROOT / "scratch" / "reparto_dolares_operaciones.pkl", "rb"))
    ops = {"RAMP": reales["RAMP"][1], "CCI_SA": reales["CCI_SA"][2], "CCI_MULTI": reales["CCI_MULTI"][5],
           "KELTNER_4H": reales["KELTNER"][4], "KELTNER_1H": ops_keltner_1h_real()}
    marco, gen, p = ESTRATEGIAS_MOTOR["ICHIMOKU_4H"]
    datos = M.Datos.de(marco)
    sen, sal = gen(datos, p)
    ops["ICHIMOKU_4H"] = [(pd.Timestamp(t), pd.Timestamp(f), float(r), float(sp), s) for (t, f, s, d, r, sp) in cartera_full(datos, sen, sal)]
    pickle.dump(ops, open(CACHE_OPS, "wb"))
    return ops


# ═══════════════════════ 1. Cartera combinada ═══════════════════════

def simular_cuenta(ops, pesos):
    """Cuenta en % de capital sin compuesto: cada operacion aporta peso% x R. Una posicion por moneda en toda
    la cuenta (si otra estrategia ya la tiene, se salta). Devuelve lista (t, %)."""
    todas = sorted(((t, f, r, s, k) for k, lst in ops.items() if pesos.get(k, 0) > 0 for (t, f, r, sp, s) in lst),
                   key=lambda x: (x[0], list(ops).index(x[4])))
    ocup, res = {}, []
    for t, f, r, s, k in todas:
        if s in ocup and ocup[s] > t:
            continue
        ocup[s] = f
        res.append((f, pesos[k] * r))
    return res


def metricas_cuenta(res, tr):
    sub = sorted((t, x) for t, x in res if tramo(t) == tr)
    if not sub:
        return dict(ret=0.0, dd=0.0, ratio=0.0, n=0)
    x = np.array([v for _, v in sub])
    cum = np.cumsum(x)
    dd = float((np.maximum.accumulate(np.r_[0, cum]) - np.r_[0, cum]).max())
    anios = (sub[-1][0] - sub[0][0]).days / 365.25 or 1
    return dict(ret=round(float(x.sum()), 1), ret_anual=round(float(x.sum()) / anios, 1), dd=round(dd, 1),
                ratio=round(float(x.sum()) / anios / dd, 2) if dd > 0 else None, n=int(len(x)))


def estudio_cartera():
    ops = operaciones_cartera()
    nombres = list(ops)
    print("\n" + "=" * 100 + "\nCARTERA COMBINADA")
    # correlacion semanal de R (cada estrategia sola)
    sem = pd.DataFrame({k: pd.Series([r for (t, f, r, sp, s) in v], index=[f for (t, f, r, sp, s) in v]).groupby(level=0).sum()
                        .resample("W").sum() for k, v in ops.items()}).fillna(0)
    tr_sem = sem[sem.index < M.VAL_INI]
    corr = tr_sem.corr().round(2)
    print("Correlacion semanal de R (entrenamiento):\n", corr.to_string())
    for k in nombres:
        lst = ops[k]
        print(f"  {k:<12} " + " | ".join(f"{tr} R={sum(r for t, f, r, sp, s in lst if tramo(t) == tr):+7.1f} n={sum(1 for x in lst if tramo(x[0]) == tr)}"
                                       for tr in ("train", "val", "test")))
    pesos_rejilla = [0.0, 0.3, 0.6, 0.9]
    filas = []
    for combo in itertools.product(pesos_rejilla, repeat=len(nombres)):
        if sum(combo) == 0:
            continue
        pesos = dict(zip(nombres, combo))
        res = simular_cuenta(ops, pesos)
        m = {tr: metricas_cuenta(res, tr) for tr in ("train", "val", "test")}
        filas.append((pesos, m))
    # escala: el ratio rentabilidad/caida no depende del nivel de riesgo total, asi que se ordena por el ratio
    # y se exige que la caida de entrenamiento no pase de la de la cartera actual
    actual = {k: (0.6 if k in ("RAMP", "CCI_SA", "CCI_MULTI", "KELTNER_4H") else 0.0) for k in nombres}
    todas6 = {k: 0.6 for k in nombres}
    m_act = {tr: metricas_cuenta(simular_cuenta(ops, actual), tr) for tr in ("train", "val", "test")}
    m_6 = {tr: metricas_cuenta(simular_cuenta(ops, todas6), tr) for tr in ("train", "val", "test")}
    validas = [f for f in filas if f[1]["train"]["dd"] <= m_act["train"]["dd"] * 1.25 and f[1]["train"]["ratio"]]
    validas.sort(key=lambda f: f[1]["train"]["ratio"], reverse=True)
    eleg = validas[0]

    def fila(nombre, pesos, m):
        print(f"  {nombre:<26} " + " ".join(f"{k.split('_')[0][:4]}{'1H' if '1H' in k else ''}={v}" for k, v in pesos.items()))
        for tr in ("train", "val", "test"):
            x = m[tr]
            print(f"      {tr:<5} {x['ret']:+7.1f} % ({x.get('ret_anual', 0):+6.1f} %/año)  caída {x['dd']:5.1f} %  ratio {x['ratio']}")
    fila("ACTUAL (4 reales a 0,6)", actual, m_act)
    fila("LAS 6 a 0,6", todas6, m_6)
    fila("ELEGIDA en entrenamiento", eleg[0], eleg[1])
    top = validas[:20]
    print("  Las 20 mejores de entrenamiento, en test: ratio medio "
          f"{np.mean([f[1]['test']['ratio'] or 0 for f in top]):.2f} vs actual {m_act['test']['ratio']}")
    return {"correlacion_train": corr.to_dict(), "actual": {"pesos": actual, **m_act}, "las_6": {"pesos": todas6, **m_6},
            "elegida": {"pesos": eleg[0], **eleg[1]},
            "top20_test_ratio_medio": round(float(np.mean([f[1]["test"]["ratio"] or 0 for f in top])), 2)}


# ═══════════════════════ 2. Meta-etiquetado ═══════════════════════

def rasgos(datos, s, btc):
    """Rasgos por vela conocidos al cierre (sin mirar al futuro)."""
    df = datos.df[s]
    h, l, c, atr = datos.arr[s]
    v = df["volume"].to_numpy(float)
    _, _, adx = I.dmi(h, l, c, 14)
    atr_pct = atr / c
    f = pd.DataFrame({
        "adx": adx,
        "atr_pct": atr_pct,
        "atr_rango": pd.Series(atr_pct).rolling(500, min_periods=100).rank(pct=True).to_numpy(),
        "dist_e200": (c - I.ema(c, 200)) / atr,
        "roc5": c / I.previo(c, 5) - 1,
        "roc20": c / I.previo(c, 20) - 1,
        "roc100": c / I.previo(c, 100) - 1,
        "rsi": I.rsi(c, 14),
        "vol_rel": v / I.sma(v, 20),
        "rango_vela": (h - l) / atr,
        "dia": df["dt"].dt.dayofweek.to_numpy(),
    })
    b = btc.reindex(df["dt"]).to_numpy()
    f["btc_roc20"], f["btc_sobre_e200"] = b[:, 0], b[:, 1]
    return f


def btc_rasgos(datos):
    df = datos.df["BTC"]
    c = datos.arr["BTC"][2]
    return pd.DataFrame({"r": c / I.previo(c, 20) - 1, "s": (c > I.ema(c, 200)).astype(float)}, index=df["dt"])


def matriz_eventos(datos, sen, sal, nombre):
    """Una fila por evento: rasgos (orientados con la direccion) y resultado si se operase sola."""
    btc = btc_rasgos(datos)
    tabla = {s: rasgos(datos, s, btc).to_numpy() for s in datos.df}
    X, meta = [], []
    for t, lst in sen.eventos.items():
        for ev in lst:
            sym, i, d = ev[0], ev[1], ev[2]
            x = tabla[sym][i].copy()
            # orientar con la direccion: lo que es "a favor" tiene el mismo signo en largos y cortos
            for k in (3, 4, 5, 6, 11):          # dist_e200, roc5, roc20, roc100, btc_roc20
                x[k] *= d
            x[7] = x[7] if d == 1 else 100 - x[7]   # rsi
            x[12] = x[12] if d == 1 else 1 - x[12]  # btc sobre la EMA200 a favor
            X.append(np.r_[x, d])
            meta.append((t, ev))
    return np.array(X, float), meta


def estudio_meta():
    from sklearn.ensemble import HistGradientBoostingClassifier
    print("\n" + "=" * 100 + "\nMETA-ETIQUETADO")
    out = {}
    for nombre, (marco, gen, p) in ESTRATEGIAS_MOTOR.items():
        datos = M.Datos.de(marco)
        sen, sal = gen(datos, p)
        X, meta = matriz_eventos(datos, sen, sal, nombre)
        # resultado de cada evento si se operase solo (etiqueta); solo hace falta en entrenamiento
        es_train = np.array([tramo(t) == "train" for t, _ in meta])
        y = np.full(len(meta), np.nan)
        for k in np.where(es_train)[0]:
            t, (sym, i, d, e, sl_d, lim, prio) = meta[k]
            r, _ = M.simular(datos, sym, i, d, e, sl_d, sal, sen.salidas_ind.get(sym))
            y[k] = np.nan if r is None else r
        ok = es_train & np.isfinite(y)
        Xtr = np.nan_to_num(X[ok], nan=0.0)
        ytr = (y[ok] > 0).astype(int)
        modelo = HistGradientBoostingClassifier(max_depth=3, max_iter=200, learning_rate=0.05, min_samples_leaf=200,
                                                l2_regularization=1.0, random_state=0)
        modelo.fit(Xtr, ytr)
        prob = modelo.predict_proba(np.nan_to_num(X, nan=0.0))[:, 1]
        base = cartera_full(datos, sen, sal)
        res_n = {}
        for quedarse in (0.5, 0.7):
            umbral = np.quantile(prob[ok], 1 - quedarse)
            ev_f = defaultdict(list)
            for k, (t, ev) in enumerate(meta):
                if prob[k] >= umbral:
                    ev_f[t].append(ev)
            filt = cartera_full(datos, sen, sal, eventos=ev_f)
            # control: quedarse con la misma fraccion de eventos al azar
            azar = []
            for sd in range(M.SEMILLAS):
                rng = random.Random(500 + sd)
                ev_a = defaultdict(list)
                for t, ev in meta:
                    if rng.random() < quedarse:
                        ev_a[t].append(ev)
                azar.append(cartera_full(datos, sen, sal, eventos=ev_a))
            fila = {}
            for tr in ("train", "val", "test"):
                rb = [x[4] for x in base if tramo(x[0]) == tr]
                rf = [x[4] for x in filt if tramo(x[0]) == tr]
                za = [np.mean([x[4] for x in a if tramo(x[0]) == tr] or [0]) for a in azar]
                fila[tr] = dict(base_r=round(sum(rb), 1), base_rop=round(float(np.mean(rb or [0])), 3), base_n=len(rb),
                                filt_r=round(sum(rf), 1), filt_rop=round(float(np.mean(rf or [0])), 3), filt_n=len(rf),
                                azar_rop=round(float(np.mean(za)), 3), gana_azar=int(sum(np.mean(rf or [0]) > z for z in za)))
            res_n[f"queda_{int(quedarse * 100)}"] = fila
            print(f"  {nombre:<12} se queda el {quedarse:.0%} de las señales")
            for tr in ("train", "val", "test"):
                x = fila[tr]
                print(f"      {tr:<5} base {x['base_r']:+7.1f} R ({x['base_rop']:+.3f}/op, n={x['base_n']}) -> filtrada {x['filt_r']:+7.1f} R "
                      f"({x['filt_rop']:+.3f}/op, n={x['filt_n']}) | al azar {x['azar_rop']:+.3f}/op (gana {x['gana_azar']}/20)")
        out[nombre] = res_n
    return out


# ═══════════════════════ 3. Piramidar ═══════════════════════

def simular_piramide(datos, sym, i, d, e, sl_d, salida, a, mover_stop, tam):
    """Unidad 1 como siempre. Si el precio llega a e + a·R, entra una 2.a unidad de tamaño tam (orden stop) y,
    si mover_stop, el stop de todo pasa al precio de entrada de la 1.a. Objetivo comun. R en unidades del riesgo
    inicial de la 1.a. En la vela de la ampliacion, si toca el stop nuevo cuenta como stop (peor caso)."""
    h, l, c, _ = datos.arr[sym]
    n = len(c)
    fin = min(n - 1, i + (salida.velas or M.MAX_VELAS))
    if fin <= i:
        return None, i
    stop = e - d * sl_d
    obj = e + d * salida.objetivo_r * sl_d if salida.objetivo_r else None
    nivel = e + d * a * sl_d
    e2, j2 = None, None
    px, j = None, i
    for j in range(i + 1, fin + 1):
        if (d == 1 and l[j] <= stop) or (d == -1 and h[j] >= stop):
            px = stop
            break
        if obj is not None and ((d == 1 and h[j] >= obj) or (d == -1 and l[j] <= obj)):
            px = obj
            break
        if e2 is None and ((d == 1 and h[j] >= nivel) or (d == -1 and l[j] <= nivel)):
            e2, j2 = nivel, j
            if mover_stop:
                stop = e
            if (d == 1 and l[j] <= stop) or (d == -1 and h[j] >= stop):
                px = stop
                break
    if px is None:
        px = c[j]
    horas = datos.horas
    r = d * (px - e) / sl_d - 2 * M.FEE * e / sl_d - (j - i) * horas * M.FUNDING_H * e / sl_d
    if e2 is not None:
        r += tam * (d * (px - e2) / sl_d - 2 * M.FEE * e2 / sl_d - (j - j2) * horas * M.FUNDING_H * e2 / sl_d)
    return r, j


def estudio_piramide():
    print("\n" + "=" * 100 + "\nPIRAMIDAR")
    variantes = {"base": None}
    for a, mov, tam in itertools.product((1.0, 1.5), (True, False), (0.5, 1.0)):
        variantes[f"a={a} {'BE' if mov else 'stop fijo'} tam={tam}"] = (a, mov, tam)
    out = {}
    for nombre, (marco, gen, p) in ESTRATEGIAS_MOTOR.items():
        datos = M.Datos.de(marco)
        sen, sal = gen(datos, p)
        res = {k: cartera_full(datos, sen, sal, piramide=v) for k, v in variantes.items()}

        def met(lst, tr):
            r = np.array([x[4] for x in lst if tramo(x[0]) == tr])
            cum = np.cumsum(r) if len(r) else np.array([0.0])
            dd = float((np.maximum.accumulate(np.r_[0, cum]) - np.r_[0, cum]).max())
            return dict(r=round(float(r.sum()), 1), n=int(len(r)), dd=round(dd, 1), ratio=round(float(r.sum()) / dd, 2) if dd > 0 else None)
        tabla = {k: {tr: met(v, tr) for tr in ("train", "val", "test")} for k, v in res.items()}
        orden = sorted([k for k in tabla if k != "base"], key=lambda k: tabla[k]["train"]["ratio"] or -9, reverse=True)
        eleg = orden[0]
        print(f"  {nombre}: elegida en entrenamiento (R/caída) -> {eleg}")
        for k in ("base", eleg):
            print(f"      {k:<26} " + " | ".join(f"{tr} {tabla[k][tr]['r']:+7.1f} R caída {tabla[k][tr]['dd']:5.1f} ratio {tabla[k][tr]['ratio']}"
                                                for tr in ("train", "val", "test")))
        mejores_test = sum((tabla[k]["test"]["ratio"] or -9) > (tabla["base"]["test"]["ratio"] or -9) for k in orden)
        print(f"      variantes con mejor ratio que la base en test: {mejores_test}/{len(orden)}")
        out[nombre] = {"elegida": eleg, "tabla": tabla, "variantes_mejor_que_base_test": f"{mejores_test}/{len(orden)}"}
    return out


def main(que):
    previo = json.loads(SALIDA.read_text(encoding="utf-8")) if SALIDA.exists() else {}
    for k, fn in (("cartera", estudio_cartera), ("meta", estudio_meta), ("piramide", estudio_piramide)):
        if k in que:
            previo[k] = fn()
            SALIDA.write_text(json.dumps(previo, indent=1, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:] or ["cartera", "meta", "piramide"])
