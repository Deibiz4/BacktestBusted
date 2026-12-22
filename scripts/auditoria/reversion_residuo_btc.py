#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Reversion del residuo frente a BTC (5-oct-2026).

Idea: si una moneda se ha movido mucho mas (o menos) de lo que "le tocaba" segun BTC en los ultimos
dias, lo esperado es que parte de ese exceso se deshaga. Neutral al mercado: LARGO en las K monedas
con el residuo mas negativo y CORTO en las K con el mas positivo.

  - Universo sin sesgo de supervivencia (scratch/data_1d_amplio): cada dia de reajuste, las 40 con mas
    volumen de los 30 dias previos y 90+ dias de historia; si una deja de cotizar, sale al ultimo precio.
  - Residuo de la moneda en los ultimos L dias = su rentabilidad - beta x rentabilidad de BTC
    (beta de 60 dias con datos diarios, sin mirar el futuro).
  - Reajuste cada H dias (sin solapar); se mantiene H dias. Costes 0,13 % ida y vuelta por pata y
    reajuste + funding aproximado 0,03 %/dia en contra por pata.
  - L, H y K se eligen SOLO con entrenamiento (< 2024-10-02).
  - Controles: monedas al azar con los mismos signos (500 sorteos) y vecinos.
Criterio de aprobado fijado antes: positiva en val y test, percentil >= 90 en los dos, vecinos
positivos en test >= 70 %.
"""
from __future__ import annotations

import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
DATOS = ROOT / "scratch" / "data_1d_amplio"
VAL_INI, TEST_INI = pd.Timestamp("2024-10-02"), pd.Timestamp("2025-10-02")
LS, HS, KS = [1, 2, 3, 5], [1, 2, 3, 5], [3, 5, 8]
TOP = 40
SORTEOS = 500
SALIDA = ROOT / "analisis" / "reversion_residuo_btc_2026_10_05.json"


def cargar():
    px, vol = {}, {}
    for f in sorted(DATOS.glob("*.csv")):
        d = pd.read_csv(f, parse_dates=["dt"]).set_index("dt")
        px[f.stem], vol[f.stem] = d["close"], d["quote_volume"]
    return pd.DataFrame(px).sort_index(), pd.DataFrame(vol).sort_index()


def tramo(t):
    return "train" if t < VAL_INI else ("val" if t < TEST_INI else "test")


def preparar(px, vol):
    ret = px.pct_change()
    btc = ret["BTC"]
    beta = ret.rolling(60, min_periods=40).cov(btc).div(btc.rolling(60, min_periods=40).var(), axis=0)
    vivo = px.notna()
    edad = vivo.cumsum()
    vol30 = vol.rolling(30, min_periods=20).mean()
    return dict(px=px, px_salida=px.ffill(limit=7), btc_px=px["BTC"], beta=beta, vivo=vivo, edad=edad, vol30=vol30)


def operaciones(D, L, H):
    """Lista de (fecha, residuos de las monedas candidatas, rentab. de los H dias siguientes)."""
    px, btc = D["px"], D["btc_px"]
    r_L = px / px.shift(L) - 1
    b_L = btc / btc.shift(L) - 1
    resid = r_L.sub(D["beta"].shift(1).mul(b_L, axis=0))      # beta de AYER: sin mirar el futuro
    fut = D["px_salida"].shift(-H) / px - 1
    fechas = px.index[200::H]
    out = []
    for t in fechas:
        ok = D["vivo"].loc[t] & (D["edad"].loc[t] >= 90) & resid.loc[t].notna() & fut.loc[t].notna()
        cand = D["vol30"].loc[t][ok].dropna().sort_values(ascending=False).index[:TOP]
        cand = [c for c in cand if c != "BTC"]
        if len(cand) < 15:
            continue
        out.append((t, resid.loc[t, cand], fut.loc[t, cand]))
    return out


def coste(H):
    return 2 * (0.00045 + 0.0002) + 0.0003 * H


def evaluar(ops, K, H, tr, sorteos=0):
    sub = [o for o in ops if tramo(o[0]) == tr]
    if not sub:
        return dict(n=0)
    def res(s, f, rng=None):
        orden = s.sort_values()
        if rng is not None:
            orden = orden.sample(frac=1.0, random_state=int(rng.integers(1e9)))
        return float((f[orden.index[:K]].mean() - f[orden.index[-K:]].mean()) / 2) - coste(H)
    x = np.array([res(s, f) for _, s, f in sub])
    por_anio = 365 / H
    out = dict(n=len(x), media_pct=round(x.mean() * 100, 3), anual_pct=round(x.mean() * por_anio * 100, 1),
               mediana_pct=round(float(np.median(x)) * 100, 3), ganadoras=round(float((x > 0).mean()) * 100, 1),
               peor_pct=round(x.min() * 100, 2))
    if sorteos:
        rng = np.random.default_rng(5)
        medias = [np.mean([res(s, f, rng) for _, s, f in sub]) for _ in range(sorteos)]
        out["azar_media_pct"] = round(float(np.mean(medias)) * 100, 3)
        out["percentil"] = round(float((np.array(medias) < x.mean()).mean()) * 100, 1)
    return out


def main():
    px, vol = cargar()
    D = preparar(px, vol)
    cache = {(L, H): operaciones(D, L, H) for L, H in itertools.product(LS, HS)}
    print("ENTRENAMIENTO: rentabilidad anualizada neta % (por L = dias del residuo, H = dias de tenencia, K)")
    rej = {}
    for L, H in itertools.product(LS, HS):
        fila = []
        for K in KS:
            rej[(L, H, K)] = evaluar(cache[(L, H)], K, H, "train")
            fila.append(f"K{K} {rej[(L, H, K)]['anual_pct']:+6.1f}")
        print(f"  L{L} H{H}: " + "  ".join(fila))
    L, H, K = max(rej, key=lambda k: rej[k]["anual_pct"])
    print(f"\nElegido en entrenamiento: L={L}, H={H}, K={K}")
    res = {}
    for tr in ("train", "val", "test"):
        res[tr] = m = evaluar(cache[(L, H)], K, H, tr, sorteos=SORTEOS)
        print(f"  {tr:<5} n={m['n']:>4} media {m['media_pct']:+.3f}%/reajuste ({m['anual_pct']:+.1f}%/año) mediana {m['mediana_pct']:+.3f}% "
              f"ganadoras {m['ganadoras']}% peor {m['peor_pct']}% | azar {m['azar_media_pct']:+.3f}% -> percentil {m['percentil']}")
    vec = {}
    for dl, dh, dk in itertools.product((-1, 0, 1), repeat=3):
        if (dl, dh, dk) == (0, 0, 0):
            continue
        i, j, k = LS.index(L) + dl, HS.index(H) + dh, KS.index(K) + dk
        if not (0 <= i < len(LS) and 0 <= j < len(HS) and 0 <= k < len(KS)) or sum(map(abs, (dl, dh, dk))) != 1:
            continue
        v = evaluar(cache[(LS[i], HS[j])], KS[k], HS[j], "val")["anual_pct"]
        te = evaluar(cache[(LS[i], HS[j])], KS[k], HS[j], "test")["anual_pct"]
        vec[f"L{LS[i]}_H{HS[j]}_K{KS[k]}"] = (v, te)
    print("\nVecinos (anual % en val | test): " + " | ".join(f"{k}: {v:+.0f}/{t:+.0f}" for k, (v, t) in vec.items()))
    pos_test = np.mean([t > 0 for _, t in vec.values()]) * 100 if vec else 0
    aprobado = (res["val"]["media_pct"] > 0 and res["test"]["media_pct"] > 0 and res["val"]["percentil"] >= 90
                and res["test"]["percentil"] >= 90 and pos_test >= 70)
    print(f"Vecinos positivos en test: {pos_test:.0f} %  =>  {'APROBADO' if aprobado else 'NO APROBADO'}")
    SALIDA.write_text(json.dumps(dict(elegido=dict(L=L, H=H, K=K), resultado=res, vecinos=vec, aprobado=bool(aprobado),
                                      rejilla={f"L{k[0]}_H{k[1]}_K{k[2]}": v["anual_pct"] for k, v in rej.items()}),
                                 indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
