#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dos ideas nunca probadas en el proyecto, con velas de 1 h (2-oct-2026):

A) ESTACIONALIDAD: ¿hay un tramo del dia (UTC) o dias de la semana en que una cesta de monedas
   sube de forma sistematica? Se elige en ENTRENAMIENTO la mejor ventana [inicio, inicio+L) para
   estar comprado (y la peor para estar corto), y se mide en validacion y test con costes. Control:
   todas las demas ventanas de la misma longitud (percentil).

B) BTC ADELANTA A LAS ALTCOINS: tras una hora en que BTC se mueve mas de K desviaciones, ¿las
   altcoins que se movieron menos de lo que les tocaba (beta x BTC) recuperan en las H horas
   siguientes? Se compara con la misma operacion en horas al azar.

Tramos: entrenamiento < 2024-10-02 <= validacion < 2025-10-02 <= test (datos hasta 25-ago-2026).
Costes por operacion (ida y vuelta): 2 x (0,045 % comision + 0,02 % deslizamiento) = 0,13 %.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
D1H = ROOT / "scratch" / "data_1h"
VAL_INI, TEST_INI = pd.Timestamp("2024-10-02"), pd.Timestamp("2025-10-02")
COSTE = 2 * (0.00045 + 0.0002)
SALIDA = ROOT / "analisis" / "efectos_horarios_2026_10_02.json"


def universo():
    w = [a["symbol"] for a in json.load(open(ROOT / "estrategias/watchlist_maestro.json", encoding="utf-8"))["activos"]]
    return [s for s in w if s not in ("MANA", "THETA", "HYPE")]


def cargar():
    cols = {}
    for s in universo():
        for nombre in (f"{s}_1h.csv", f"{s}USDT_1h.csv"):
            p = D1H / nombre
            if p.exists():
                d = pd.read_csv(p)
                c0 = d.columns[0]
                t = pd.to_datetime(d[c0], unit="ms") if np.issubdtype(d[c0].dtype, np.number) else pd.to_datetime(d[c0])
                cols[s] = pd.Series(d[d.columns[4]].to_numpy(dtype=float), index=t).sort_index()
                cols[s] = cols[s][~cols[s].index.duplicated()]
                break
    px = pd.DataFrame(cols).sort_index()
    px = px[px.index >= "2019-01-01"]
    return px


def tramo_idx(idx):
    return np.where(idx < VAL_INI, "train", np.where(idx < TEST_INI, "val", "test"))


# ═══════════════════════════════ A) Estacionalidad ═══════════════════════════════

def ventanas_diarias(ret_cesta, L):
    """Para cada inicio h (0-23) y cada dia: retorno de la cesta entre h y h+L. DataFrame dia x inicio."""
    lr = np.log1p(ret_cesta)
    acum = lr.cumsum()
    out = {}
    for h in range(24):
        ini = acum[acum.index.hour == h]
        fin = acum.shift(-L).reindex(ini.index)
        out[h] = np.expm1(fin - ini)
    return pd.DataFrame(out).dropna(how="all")


def estacionalidad(px):
    ret = px.pct_change()
    cesta = ret.mean(axis=1, skipna=True).dropna()
    res = {}
    print("A) ESTACIONALIDAD HORARIA (cesta equiponderada)")
    print("   media por hora UTC (%/h, x100): train | val | test")
    tr = tramo_idx(cesta.index)
    por_hora = {t: cesta[tr == t].groupby(cesta[tr == t].index.hour).mean() * 100 for t in ("train", "val", "test")}
    corr_tv = np.corrcoef(por_hora["train"], por_hora["val"])[0, 1]
    corr_tt = np.corrcoef(por_hora["train"], por_hora["test"])[0, 1]
    print("   " + " ".join(f"{h:02d}:{por_hora['train'][h]:+.3f}" for h in range(24)))
    print(f"   correlacion del perfil horario train->val {corr_tv:+.2f}, train->test {corr_tt:+.2f}")
    res["correlacion_perfil"] = dict(train_val=round(corr_tv, 3), train_test=round(corr_tt, 3))

    mejores = []
    for L in (1, 2, 3, 4, 6, 8, 12):
        V = ventanas_diarias(cesta, L)
        tv = tramo_idx(V.index)
        m_train = V[tv == "train"].mean()
        mejores.append((m_train.max() - COSTE, L, int(m_train.idxmax()), "long"))
        mejores.append((-m_train.min() - COSTE, L, int(m_train.idxmin()), "short"))
    mejores.sort(reverse=True)
    print("\n   Mejores ventanas en ENTRENAMIENTO (neto de costes por dia operado):")
    for v, L, h, lado in mejores[:5]:
        print(f"     {lado:<5} {h:02d}:00 + {L}h  -> {v * 100:+.3f}%/dia")
    _, L, h, lado = mejores[0]
    V = ventanas_diarias(cesta, L)
    tv = tramo_idx(V.index)
    signo = 1 if lado == "long" else -1
    res["elegida"] = dict(lado=lado, inicio_utc=h, horas=L)
    for t in ("train", "val", "test"):
        sub = V[tv == t] * signo - COSTE
        real = sub[h].mean()
        pct = float((sub.drop(columns=[h]).mean() < real).mean()) * 100
        res[t] = dict(dias=int(sub[h].notna().sum()), media_pct=round(real * 100, 4),
                      total_pct=round(float(sub[h].sum()) * 100, 1), percentil_vs_otras_horas=round(pct, 1),
                      ganadores=round(float((sub[h] > 0).mean()) * 100, 1))
        print(f"   {t:<5} {lado} {h:02d}:00+{L}h: {real * 100:+.3f}%/dia neto, total {sub[h].sum() * 100:+.1f}%, "
              f"percentil vs otras ventanas {pct:.0f}")

    # Dia de la semana: retorno de la cesta por dia (UTC)
    diario = (1 + cesta).groupby(cesta.index.floor("D")).prod() - 1
    td = tramo_idx(diario.index)
    print("\n   Dia de la semana (media %/dia): " + " | ".join(
        f"{t}: " + " ".join(f"{['L', 'M', 'X', 'J', 'V', 'S', 'D'][k]}{diario[td == t][diario[td == t].index.dayofweek == k].mean() * 100:+.2f}"
                            for k in range(7)) for t in ("train", "val", "test")))
    return res


# ═══════════════════════════════ B) BTC adelanta a las altcoins ═══════════════════════════════

def adelanto_btc(px, K=2.0, H_OPC=(1, 2, 4), rng=None):
    ret = px.pct_change()
    btc = ret["BTC"]
    alts = ret.drop(columns=["BTC"])
    sd = btc.rolling(24 * 30, min_periods=24 * 10).std()
    beta = alts.rolling(24 * 30, min_periods=24 * 10).cov(btc).div(sd ** 2, axis=0)
    hueco = alts - beta.mul(btc, axis=0)                      # lo que la alt se quedo corta respecto a beta x BTC
    eventos = btc.index[(btc.abs() > K * sd).to_numpy()]
    print(f"\nB) BTC ADELANTA A LAS ALTCOINS: {len(eventos)} horas con |BTC| > {K} desviaciones")
    acum = np.log1p(alts.fillna(0)).cumsum()
    res = {}
    for H in H_OPC:
        filas = []
        for t in eventos:
            if t not in hueco.index:
                continue
            i = hueco.index.get_loc(t)
            if i + H >= len(acum):
                continue
            d = np.sign(btc.iloc[i])
            h = hueco.iloc[i].dropna()
            if len(h) < 8:
                continue
            rezagadas = (h * d).nsmallest(3).index              # las que menos siguieron a BTC
            fut = np.expm1(acum.iloc[i + H][rezagadas] - acum.iloc[i][rezagadas])
            filas.append((t, float(d * fut.mean()) - COSTE))
        s = pd.Series(dict(filas))
        rnd = []
        horas = acum.index[24 * 40:-H - 1]
        for t in rng.choice(horas, size=min(len(s) * 3, len(horas)), replace=False):
            i = acum.index.get_loc(t)
            h = hueco.iloc[i].dropna()
            if len(h) < 8:
                continue
            d = rng.choice([-1, 1])
            rez = (h * d).nsmallest(3).index
            rnd.append((t, float(d * np.expm1(acum.iloc[i + H][rez] - acum.iloc[i][rez]).mean()) - COSTE))
        r = pd.Series(dict(rnd))
        res[H] = {}
        linea = []
        for t in ("train", "val", "test"):
            a, b = s[tramo_idx(s.index) == t], r[tramo_idx(r.index) == t]
            res[H][t] = dict(n=int(len(a)), media_pct=round(float(a.mean()) * 100, 3), azar_pct=round(float(b.mean()) * 100, 3),
                             ganadoras=round(float((a > 0).mean()) * 100, 1))
            linea.append(f"{t} n={len(a)} {a.mean() * 100:+.3f}% (azar {b.mean() * 100:+.3f}%)")
        print(f"   H={H}h: " + " | ".join(linea))
    return res


def main():
    px = cargar()
    print(f"{px.shape[1]} monedas, {px.index[0]} -> {px.index[-1]}; coste por operacion {COSTE * 100:.2f}%\n")
    res = dict(estacionalidad=estacionalidad(px), adelanto_btc=adelanto_btc(px, rng=np.random.default_rng(5)))
    SALIDA.write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
