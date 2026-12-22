#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Momentum cruzado semanal (2-oct-2026).

Pregunta: ¿comprar cada semana las monedas que mas han subido (y/o vender las que mas han bajado)
rinde mas que elegir monedas al azar? Es la idea de RAMP llevada a un horizonte mas largo.

  - Universo SIN sesgo de supervivencia: ~90 monedas de Binance (scratch/data_1d_amplio, ver
    descargar_diario_amplio.py), incluidas las retiradas o hundidas (LUNA, FTT, SRM, WAVES...).
    Cada lunes solo cuentan las TOP_VOLUMEN monedas con mas volumen en USDT de los 30 dias
    previos y con al menos 90 dias de historia. Si una moneda deja de cotizar durante la semana,
    se sale al ultimo precio.
  - Cada lunes (cierre diario): se ordenan por su rentabilidad de los ultimos L dias, se toman las
    K mejores (LONG) y/o las K peores (SHORT) y se mantienen 7 dias. Comision 0,05% por lado y
    funding aproximado 0,01%/8h en contra.
  - Variantes: solo largos, solo cortos, largo-corto; con y sin filtro de mercado (BTC > EMA de
    100 dias para los largos, < para los cortos).
  - L y la variante se eligen SOLO con entrenamiento (antes de VAL_INI); validacion y test se
    miran despues, una vez.
  - Control: mismas semanas, mismo numero de patas, monedas al azar del mismo universo de esa
    semana (500 sorteos) -> percentil del resultado real.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
DATOS = ROOT / "scratch" / "data_1d_amplio"
VAL_INI = pd.Timestamp("2024-10-02")
TEST_INI = pd.Timestamp("2025-10-02")
LOOKBACKS = [7, 14, 28, 56, 84]
K = 3
TOP_VOLUMEN = 40
COSTE = 2 * 0.0005 + 7 * 3 * 0.0001   # ida y vuelta + funding de una semana
MIN_MONEDAS = 15
SORTEOS = 500
SALIDA = ROOT / "analisis" / "momentum_semanal_cruzado_2026_10_02.json"


def cargar():
    px, vol = {}, {}
    for f in sorted(DATOS.glob("*.csv")):
        d = pd.read_csv(f, parse_dates=["dt"]).set_index("dt")
        px[f.stem], vol[f.stem] = d["close"], d["quote_volume"]
    return pd.DataFrame(px).sort_index(), pd.DataFrame(vol).sort_index()


def tramo(t):
    return "train" if t < VAL_INI else ("val" if t < TEST_INI else "test")


def semanas(px, vol, top=TOP_VOLUMEN):
    vivo = px.notna()
    px_salida = px.ffill(limit=7)                 # si deja de cotizar, sale al ultimo precio
    ret_sig = px_salida.shift(-7) / px - 1
    edad = vivo.cumsum()
    vol30 = vol.rolling(30, min_periods=20).mean()
    pasado = {L: px / px.shift(L) - 1 for L in LOOKBACKS}
    btc = px["BTC"]; ema = btc.ewm(span=100, adjust=False).mean()
    ultimo = px.index[-1] - pd.Timedelta(days=7)
    filas = []
    for t in px.index:
        if t.weekday() != 0 or t > ultimo:
            continue
        ok = vivo.loc[t] & (edad.loc[t] >= 90) & ret_sig.loc[t].notna() & pasado[84].loc[t].notna()
        cand = vol30.loc[t][ok].dropna().sort_values(ascending=False).index[:top]
        if len(cand) < MIN_MONEDAS:
            continue
        filas.append(dict(t=t, fut=ret_sig.loc[t][cand], pas={L: pasado[L].loc[t][cand] for L in LOOKBACKS},
                          alcista=bool(btc.loc[t] > ema.loc[t])))
    return filas


def patas(fila, L, modo, filtro, k=K):
    """[(moneda, signo)] de la semana."""
    pas = fila["pas"][L].sort_values()
    out = []
    if modo in ("long", "ls") and (not filtro or fila["alcista"]):
        out += [(s, 1) for s in pas.index[-k:]]
    if modo in ("short", "ls") and (not filtro or not fila["alcista"]):
        out += [(s, -1) for s in pas.index[:k]]
    return out


def evaluar(filas, L, modo, filtro, tr, rng=None, k=K, detalle=False):
    r, cont = [], []
    for f in filas:
        if tr != "todo" and tramo(f["t"]) != tr:
            continue
        p = patas(f, L, modo, filtro, k)
        if not p:
            continue
        r.append(float(np.mean([sg * f["fut"][s] for s, sg in p])) - COSTE)
        cont.append((f, [sg for _, sg in p]))
    if not r:
        return dict(semanas=0, media_pct=None)
    a = np.array(r)
    out = dict(semanas=len(r), media_pct=round(a.mean() * 100, 3), mediana_pct=round(float(np.median(a)) * 100, 3),
               total_pct=round(a.sum() * 100, 1), aciertos=round(float((a > 0).mean()) * 100, 1),
               sin_5_mejores_pct=round(float(np.sort(a)[:-5].mean()) * 100, 3) if len(a) > 10 else None)
    if rng is not None:
        medias = []
        for _ in range(SORTEOS):
            sem = []
            for f, signos in cont:
                fut = f["fut"].to_numpy()
                idx = rng.choice(len(fut), size=len(signos), replace=False)
                sem.append(np.mean([sg * fut[i] for sg, i in zip(signos, idx)]) - COSTE)
            medias.append(np.mean(sem))
        out["azar_media_pct"] = round(float(np.mean(medias)) * 100, 3)
        out["percentil"] = round(float(np.mean(np.array(medias) < a.mean())) * 100, 1)
    if detalle:
        out["serie"] = [(str(f["t"].date()), round(x, 4)) for (f, _), x in zip(cont, r)]
    return out


def main():
    px, vol = cargar()
    filas = semanas(px, vol)
    print(f"{px.shape[1]} monedas en total, top {TOP_VOLUMEN} por volumen cada semana, {len(filas)} semanas "
          f"({filas[0]['t'].date()} -> {filas[-1]['t'].date()}), K={K}, coste por semana y pata {COSTE * 100:.2f}%\n")
    print("ENTRENAMIENTO (media semanal neta % | % semanas ganadoras | n semanas):")
    rej = {}
    for modo in ("long", "short", "ls"):
        for filtro in (False, True):
            linea = []
            for L in LOOKBACKS:
                m = evaluar(filas, L, modo, filtro, "train")
                rej[(L, modo, filtro)] = m
                linea.append(f"L{L}: {m['media_pct']:+.2f}% ({m['aciertos']}%, n={m['semanas']})")
            print(f"  {modo:<5} filtro={'si' if filtro else 'no'}  " + " | ".join(linea))

    def zona(modo, filtro):
        return np.mean([rej[(L, modo, filtro)]["media_pct"] for L in LOOKBACKS])
    modo_b, filtro_b = max({(m, f) for (_, m, f) in rej}, key=lambda kk: zona(*kk))
    L_b = max(LOOKBACKS, key=lambda L: rej[(L, modo_b, filtro_b)]["media_pct"])
    print(f"\nElegido en entrenamiento: modo={modo_b}, filtro={'si' if filtro_b else 'no'}, L={L_b} dias")

    rng = np.random.default_rng(7)
    res = {}
    for tr in ("train", "val", "test"):
        res[tr] = m = evaluar(filas, L_b, modo_b, filtro_b, tr, rng)
        print(f"  {tr:<5} semanas={m['semanas']:>3} media={m['media_pct']:+.3f}% mediana={m['mediana_pct']:+.3f}% "
              f"sin las 5 mejores={m['sin_5_mejores_pct']}% total={m['total_pct']:+.1f}% ganadoras={m['aciertos']}% | "
              f"azar {m['azar_media_pct']:+.3f}% -> percentil {m['percentil']}")

    print("\nRobustez (misma variante), media % y percentil vs azar en val | test:")
    rob = {}
    for etiqueta, kw in [(f"L{L}", dict(L=L, k=K)) for L in LOOKBACKS] + [(f"K{k}", dict(L=L_b, k=k)) for k in (2, 4, 5)]:
        v = evaluar(filas, kw["L"], modo_b, filtro_b, "val", np.random.default_rng(1), kw["k"])
        te = evaluar(filas, kw["L"], modo_b, filtro_b, "test", np.random.default_rng(2), kw["k"])
        rob[etiqueta] = dict(val=v, test=te)
        print(f"  {etiqueta:<4} val {v['media_pct']:+.3f}% (p{v['percentil']}) | test {te['media_pct']:+.3f}% (p{te['percentil']}, n={te['semanas']})")
    for top in (20, 60):
        fl = semanas(px, vol, top)
        v = evaluar(fl, L_b, modo_b, filtro_b, "val", np.random.default_rng(1))
        te = evaluar(fl, L_b, modo_b, filtro_b, "test", np.random.default_rng(2))
        tr_ = evaluar(fl, L_b, modo_b, filtro_b, "train", np.random.default_rng(3))
        rob[f"TOP{top}"] = dict(train=tr_, val=v, test=te)
        print(f"  TOP{top} train {tr_['media_pct']:+.3f}% (p{tr_['percentil']}) | val {v['media_pct']:+.3f}% (p{v['percentil']}) | "
              f"test {te['media_pct']:+.3f}% (p{te['percentil']})")

    print("\nPor año (variante elegida): media % | percentil vs azar | semanas")
    todo = evaluar(filas, L_b, modo_b, filtro_b, "todo", detalle=True)
    por_anio = {}
    for t, x in todo["serie"]:
        por_anio.setdefault(t[:4], []).append(x)
    for y, xs in sorted(por_anio.items()):
        print(f"  {y}: {np.mean(xs) * 100:+.2f}%  n={len(xs)}")
    SALIDA.write_text(json.dumps(dict(elegido=dict(L=L_b, modo=modo_b, filtro=filtro_b, K=K, top=TOP_VOLUMEN),
                                      resultado=res, robustez=rob,
                                      rejilla_train={f"{kk[1]}_{'f' if kk[2] else 'nf'}_L{kk[0]}": v["media_pct"]
                                                     for kk, v in rej.items()}, serie=todo["serie"]),
                                 indent=1, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
