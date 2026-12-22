#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Carry de funding cruzado (5-oct-2026).

Idea (factor "carry" de los mercados de futuros): cada semana, LARGO en las K monedas con el funding
mas bajo (cobran funding si es negativo, o pagan poco) y CORTO en las K con el funding mas alto (el
corto cobra el funding positivo). Neutral al mercado: mismo capital en cada lado.

  - Universo: monedas de la watchlist con funding de Binance (scratch/data_funding_rate, cada 8 h) y
    cierres diarios (scratch/data_1d_amplio).
  - Señal (lunes, cierre diario): funding medio de los ultimos L dias (3/7/14/28).
  - Resultado semanal por pata = rentabilidad del precio + funding cobrado/pagado esa semana (real,
    de Binance) - costes (0,13 % ida y vuelta por pata y semana, conservador: no descuenta las
    monedas que repiten).
  - L, K y la variante (largo-corto / solo cortos) se eligen SOLO con entrenamiento (< 2024-10-02).
  - Controles: (a) mismas semanas, monedas al azar con los mismos signos (500 sorteos) -> percentil;
    (b) vecinos (L y K adyacentes).

Criterio de aprobado fijado antes de mirar: positiva en validacion y test, percentil >= 90 frente al
azar en los dos, y vecinos positivos en test >= 70 %.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
FUNDING = ROOT / "scratch" / "data_funding_rate"
DIARIO = ROOT / "scratch" / "data_1d_amplio"
VAL_INI, TEST_INI = pd.Timestamp("2024-10-02"), pd.Timestamp("2025-10-02")
LOOKBACKS = [3, 7, 14, 28]
KS = [3, 5, 7]
COSTE = 2 * (0.00045 + 0.0002)
SORTEOS = 500
SALIDA = ROOT / "analisis" / "carry_funding_cruzado_2026_10_05.json"


def cargar():
    fun, px = {}, {}
    for f in sorted(FUNDING.glob("*USDT_funding.csv")):
        s = f.name.replace("USDT_funding.csv", "")
        d = pd.read_csv(f)
        serie = pd.Series(d["fundingRate"].to_numpy(float), index=pd.to_datetime(d["fundingTime"], unit="ms").dt.floor("h"))
        serie = serie[~serie.index.duplicated()].sort_index()
        dia = serie.resample("1D").sum(min_count=1)          # funding cobrado/pagado por dia (suma de 3 pagos)
        nombre = {"MATIC": "POL", "RNDR": "RENDER"}.get(s, s)
        p = DIARIO / f"{nombre}.csv"
        if not p.exists():
            continue
        c = pd.read_csv(p, parse_dates=["dt"]).set_index("dt")["close"]
        fun[nombre], px[nombre] = dia, c
    F, P = pd.DataFrame(fun).sort_index(), pd.DataFrame(px).sort_index()
    idx = F.index.intersection(P.index)
    return F.loc[idx], P.loc[idx]


def tramo(t):
    return "train" if t < VAL_INI else ("val" if t < TEST_INI else "test")


def semanas(F, P, L):
    """Lista de (lunes, señal por moneda, rentab. semanal del precio, funding de la semana por moneda)."""
    senal = F.rolling(L, min_periods=max(2, L - 1)).mean()
    ret = P.shift(-7) / P - 1
    fun_sem = F[::-1].rolling(7, min_periods=6).sum()[::-1].shift(-1)   # funding de los 7 dias siguientes
    out = []
    for t in P.index:
        if t.weekday() != 0:
            continue
        ok = senal.loc[t].notna() & ret.loc[t].notna() & fun_sem.loc[t].notna()
        if ok.sum() < 12:
            continue
        out.append((t, senal.loc[t][ok], ret.loc[t][ok], fun_sem.loc[t][ok]))
    return out


def resultado_semana(s, r, f, K, modo, rng=None):
    orden = s.sort_values()
    if rng is not None:                        # control: mismas posiciones, monedas al azar
        orden = orden.sample(frac=1.0, random_state=int(rng.integers(1e9)))
    largos, cortos = orden.index[:K], orden.index[-K:]
    patas = []
    if modo == "ls":
        patas += [r[c] - f[c] for c in largos]          # el largo paga funding positivo (cobra el negativo)
    patas += [-r[c] + f[c] for c in cortos]             # el corto cobra funding positivo
    return float(np.mean(patas)) - COSTE


def evaluar(W, K, modo, tr, sorteos=0):
    sub = [w for w in W if tramo(w[0]) == tr]
    if not sub:
        return dict(semanas=0)
    x = np.array([resultado_semana(s, r, f, K, modo) for _, s, r, f in sub])
    out = dict(semanas=len(x), media_pct=round(x.mean() * 100, 3), mediana_pct=round(float(np.median(x)) * 100, 3),
               ganadoras=round(float((x > 0).mean()) * 100, 1), total_pct=round(x.sum() * 100, 1),
               peor_pct=round(x.min() * 100, 2),
               funding_medio_pct=round(float(np.mean([np.mean([f[c] for c in s.sort_values().index[-K:]]) for _, s, r, f in sub])) * 100, 3))
    if sorteos:
        rng = np.random.default_rng(3)
        medias = [np.mean([resultado_semana(s, r, f, K, modo, rng) for _, s, r, f in sub]) for _ in range(sorteos)]
        out["azar_media_pct"] = round(float(np.mean(medias)) * 100, 3)
        out["percentil"] = round(float((np.array(medias) < x.mean()).mean()) * 100, 1)
    return out


def main():
    F, P = cargar()
    print(f"{F.shape[1]} monedas con funding y precio, {F.index[0].date()} -> {F.index[-1].date()}\n")
    Ws = {L: semanas(F, P, L) for L in LOOKBACKS}
    print("ENTRENAMIENTO: media semanal neta % (largo-corto | solo cortos de funding alto)")
    rej = {}
    for L in LOOKBACKS:
        fila = []
        for K in KS:
            for modo in ("ls", "corto"):
                rej[(L, K, modo)] = evaluar(Ws[L], K, modo, "train")
            fila.append(f"K{K}: {rej[(L, K, 'ls')]['media_pct']:+.2f} | {rej[(L, K, 'corto')]['media_pct']:+.2f}")
        print(f"  L{L:>2} ({rej[(L, KS[0], 'ls')]['semanas']} sem): " + "   ".join(fila))
    L, K, modo = max(rej, key=lambda k: rej[k]["media_pct"])
    print(f"\nElegido en entrenamiento: L={L} dias, K={K}, modo={'largo-corto' if modo == 'ls' else 'solo cortos'}")
    res = {}
    for tr in ("train", "val", "test"):
        res[tr] = m = evaluar(Ws[L], K, modo, tr, sorteos=SORTEOS)
        print(f"  {tr:<5} sem={m['semanas']:>3} media={m['media_pct']:+.3f}% mediana={m['mediana_pct']:+.3f}% ganadoras={m['ganadoras']}% "
              f"total={m['total_pct']:+.1f}% peor={m['peor_pct']}% | funding medio de los cortos {m['funding_medio_pct']:+.3f}%/sem | "
              f"azar {m['azar_media_pct']:+.3f}% -> percentil {m['percentil']}")
    print("\nVecinos (mismo modo), media semanal % en val | test:")
    vec = {}
    for dl in (-1, 0, 1):
        for dk in (-1, 0, 1):
            i, j = LOOKBACKS.index(L) + dl, KS.index(K) + dk
            if (dl, dk) == (0, 0) or not (0 <= i < len(LOOKBACKS) and 0 <= j < len(KS)):
                continue
            v, te = evaluar(Ws[LOOKBACKS[i]], KS[j], modo, "val"), evaluar(Ws[LOOKBACKS[i]], KS[j], modo, "test")
            vec[f"L{LOOKBACKS[i]}_K{KS[j]}"] = (v["media_pct"], te["media_pct"])
            print(f"  L{LOOKBACKS[i]} K{KS[j]}: {v['media_pct']:+.3f}% | {te['media_pct']:+.3f}%")
    pos_test = np.mean([te > 0 for _, te in vec.values()]) * 100 if vec else 0
    aprobado = (res["val"]["media_pct"] > 0 and res["test"]["media_pct"] > 0 and res["val"]["percentil"] >= 90
                and res["test"]["percentil"] >= 90 and pos_test >= 70)
    print(f"\nVecinos positivos en test: {pos_test:.0f} %  =>  {'APROBADO' if aprobado else 'NO APROBADO'}")
    SALIDA.write_text(json.dumps(dict(elegido=dict(L=L, K=K, modo=modo), resultado=res, vecinos=vec,
                                      vecinos_positivos_test_pct=pos_test, aprobado=bool(aprobado),
                                      rejilla={f"L{k[0]}_K{k[1]}_{k[2]}": v["media_pct"] for k, v in rej.items()}),
                                 indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
