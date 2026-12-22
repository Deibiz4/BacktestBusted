#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
¿Las monedas recien listadas en Hyperliquid caen en las semanas siguientes? (2-oct-2026)

Datos: scratch/hl_listados (descargar_hl_listados.py). Fecha de listado = primer pago de funding.

Operacion: CORTO al cierre del dia D tras el listado, cierre al cierre del dia D+H, stop opcional
(si el maximo diario toca +SL %, se sale a ese precio). Costes: 0,045 % de comision por lado,
0,10 % de deslizamiento por lado y el FUNDING REAL hora a hora (el corto cobra si es positivo y paga
si es negativo; en monedas nuevas suele ser muy negativo).

Tramos por fecha de listado: entrenamiento < 2024-10-02 <= validacion < 2025-10-02 <= test.
D, H y SL se eligen SOLO con entrenamiento; validacion y test se miran despues.

Controles:
  - MERCADO: lo que hizo en esas mismas fechas la media de las monedas de HL con mas de 180 dias de
    listado (corto equivalente). Ventaja = corto en la nueva - corto en el mercado.
  - EDAD: la misma moneda, mismo D/H/SL, pero empezando en un dia al azar con 180+ dias de listado
    (solo precio; mide si la caida es propia de "ser nueva" o de la moneda).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
DATOS = ROOT / "scratch" / "hl_listados"
INICIO_NUEVAS = pd.Timestamp("2023-07-15")   # las de antes son la cohorte del lanzamiento de HL
VAL_INI, TEST_INI = pd.Timestamp("2024-10-02"), pd.Timestamp("2025-10-02")
COSTE_LADO = 0.00045 + 0.0010
D_OPC, H_OPC, SL_OPC = [1, 2, 3, 5], [7, 14, 30, 60], [None, 0.3, 0.5, 1.0]
SALIDA = ROOT / "analisis" / "listados_hl_2026_10_02.json"


def cargar():
    monedas = {}
    for f in sorted(DATOS.glob("*_1d.csv")):
        c = f.name[:-7]
        fu = DATOS / f"{c}_funding.csv"
        if not fu.exists():
            continue
        v = pd.read_csv(f)
        v["dt"] = pd.to_datetime(v["t"], unit="ms")
        fn = pd.read_csv(fu)
        fn["dt"] = pd.to_datetime(fn["t"], unit="ms")
        listado = fn["dt"].iloc[0]
        v = v[v["dt"] >= listado.floor("D")].reset_index(drop=True)
        if len(v) < 10:
            continue
        monedas[c] = dict(v=v, f=fn, listado=listado)
    return monedas


def mercado(monedas):
    """Retorno diario medio de las monedas con 180+ dias de listado (indice por fecha)."""
    rets = {}
    for c, m in monedas.items():
        v = m["v"].set_index("dt")["close"]
        r = v.pct_change()
        edad = (v.index - m["listado"]).days
        rets[c] = r[edad >= 180]
    df = pd.DataFrame(rets)
    return df.mean(axis=1, skipna=True).fillna(0.0)


def corto(v, i0, h, sl, fn=None):
    """Retorno neto del corto entrando al cierre de la fila i0 y saliendo h dias despues."""
    if i0 + h >= len(v):
        return None
    e = v["close"].iloc[i0]
    salida = v["close"].iloc[i0 + h]
    dias = h
    if sl:
        for k in range(i0 + 1, i0 + h + 1):
            if v["high"].iloc[k] >= e * (1 + sl):
                salida, dias = e * (1 + sl), k - i0
                break
    r = (e - salida) / e - 2 * COSTE_LADO
    if fn is not None:
        t0 = v["dt"].iloc[i0] + pd.Timedelta(days=1)          # cierre de la vela diaria de entrada
        t1 = t0 + pd.Timedelta(days=dias)
        tramo = fn[(fn["dt"] >= t0) & (fn["dt"] < t1)]
        if len(tramo) < 0.8 * 24 * dias:                       # sin funding suficiente: no se cuenta
            return None
        r += tramo["funding"].sum()                            # corto cobra el funding positivo
    return r, t0 if fn is not None else v["dt"].iloc[i0], dias


def tramo(t):
    return "train" if t < VAL_INI else ("val" if t < TEST_INI else "test")


def operaciones(monedas, mkt, D, H, SL):
    out = []
    for c, m in monedas.items():
        if m["listado"] < INICIO_NUEVAS:
            continue
        v = m["v"]
        res = corto(v, D, H, SL, m["f"])
        if res is None:
            continue
        r, t0, dias = res
        fechas = pd.date_range(v["dt"].iloc[D] + pd.Timedelta(days=1), periods=dias, freq="D")
        r_mkt = float(np.prod(1 + mkt.reindex(fechas).fillna(0).to_numpy()) - 1)
        out.append(dict(coin=c, listado=m["listado"], r=r, r_mkt_corto=-r_mkt, ventaja=r + r_mkt))
    return out


def control_edad(monedas, D, H, SL, rng, n=5):
    out = []
    for c, m in monedas.items():
        if m["listado"] < INICIO_NUEVAS:
            continue
        v = m["v"]
        idx = [i for i in range(180, len(v) - H - 1)]
        for i in rng.choice(idx, size=min(n, len(idx)), replace=False) if idx else []:
            res = corto(v, int(i), H, SL)
            if res is not None:
                out.append(dict(coin=c, listado=m["listado"], r=res[0]))
    return out


def stats(ops, tr, campo="r"):
    x = np.array([o[campo] for o in ops if tramo(o["listado"]) == tr])
    if len(x) == 0:
        return dict(n=0)
    return dict(n=int(len(x)), media=round(float(x.mean()) * 100, 2), mediana=round(float(np.median(x)) * 100, 2),
                ganadoras=round(float((x > 0).mean()) * 100, 1), peor=round(float(x.min()) * 100, 1),
                t=round(float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))), 2) if len(x) > 2 else None)


def main():
    monedas = cargar()
    mkt = mercado(monedas)
    nuevas = [c for c, m in monedas.items() if m["listado"] >= INICIO_NUEVAS]
    por_tramo = pd.Series([tramo(monedas[c]["listado"]) for c in nuevas]).value_counts().to_dict()
    print(f"{len(monedas)} monedas con datos; {len(nuevas)} listadas desde {INICIO_NUEVAS.date()}: {por_tramo}\n")

    print("ENTRENAMIENTO (listadas antes de 2024-10-02): media % del corto neto (funding incluido) | ventaja vs mercado | n")
    rej = {}
    for D in D_OPC:
        for H in H_OPC:
            for SL in SL_OPC:
                ops = operaciones(monedas, mkt, D, H, SL)
                s, v = stats(ops, "train"), stats(ops, "train", "ventaja")
                rej[(D, H, SL)] = (s, v)
            fila = " | ".join(f"SL {('-' if SL is None else int(SL * 100))}: {rej[(D, H, SL)][0].get('media', float('nan')):+6.1f}% "
                              f"(v {rej[(D, H, SL)][1].get('media', float('nan')):+5.1f})" for SL in SL_OPC)
            print(f"  D{D} H{H:>2} n={rej[(D, H, None)][0].get('n')}: {fila}")

    # Eleccion por la VENTAJA sobre el mercado (no por el retorno bruto, que depende del regimen)
    def puntuar(k):
        s, v = rej[k]
        return v.get("t") or -9 if s.get("n", 0) >= 20 else -9
    D, H, SL = max(rej, key=puntuar)
    print(f"\nElegido en entrenamiento (mejor t de la ventaja): D={D}, H={H}, SL={SL}")
    ops = operaciones(monedas, mkt, D, H, SL)
    ctrl = control_edad(monedas, D, H, SL, np.random.default_rng(3))
    res = {}
    for tr in ("train", "val", "test"):
        s, v, cm, ce = stats(ops, tr), stats(ops, tr, "ventaja"), stats(ops, tr, "r_mkt_corto"), stats(ctrl, tr)
        res[tr] = dict(corto=s, ventaja=v, mercado=cm, edad=ce)
        print(f"  {tr:<5} n={s.get('n')} corto: media {s.get('media')}% mediana {s.get('mediana')}% ganadoras {s.get('ganadoras')}% "
              f"peor {s.get('peor')}% | mercado {cm.get('media')}% | ventaja {v.get('media')}% (t={v.get('t')}) | "
              f"misma moneda ya vieja: {ce.get('media')}% (n={ce.get('n')})")
    print("\nVecinos (misma regla, otros D/H/SL): ventaja media % en val | test")
    vec = {}
    for k in rej:
        if abs(D_OPC.index(k[0]) - D_OPC.index(D)) <= 1 and abs(H_OPC.index(k[1]) - H_OPC.index(H)) <= 1 and k[2] == SL:
            o = operaciones(monedas, mkt, *k)
            vec[str(k)] = (stats(o, "val", "ventaja").get("media"), stats(o, "test", "ventaja").get("media"))
            print(f"  D{k[0]} H{k[1]}: {vec[str(k)][0]}% | {vec[str(k)][1]}%")
    det = sorted(ops, key=lambda o: o["listado"])
    SALIDA.write_text(json.dumps(dict(elegido=dict(D=D, H=H, SL=SL), resultado=res, vecinos=vec,
                                      operaciones=[dict(coin=o["coin"], listado=str(o["listado"].date()),
                                                        r=round(o["r"], 4), ventaja=round(o["ventaja"], 4)) for o in det]),
                                 indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
