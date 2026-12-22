#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Autopsia 2: ¿qué cambió a mitad de 2025? Para 35 monedas y cada semestre (hasta 26-ago-2026, SIN la reserva fresca):
  - VR: cociente de varianzas (> 1 = el mercado «sigue», < 1 = «vuelve») de rendimientos de 4 h a 6 velas y diarios a 5 días.
  - AC1: autocorrelación de rendimientos de 1 h, 4 h y diarios.
  - Tras un extremo (z de 50 velas de 4 h > 2): rendimiento siguiente a 6 y 24 velas en la dirección del extremo, en ATR.
  - Ruptura de 20 días: rendimiento a 10 días en la dirección de la ruptura, en ATR diario.
  - Volatilidad media (ATR %) y correlación media con BTC.
Escribe autopsia_regimen.json y la tabla por pantalla.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import motor_sol as M  # noqa: E402
import panel  # noqa: E402


def vr(r, q):
    r = r.dropna()
    if len(r) < 10 * q:
        return np.nan
    v1 = r.var()
    rq = r.rolling(q).sum()[q - 1::q]
    return rq.var() / (q * v1)


def semestre(t):
    return f"{t.year}{'a' if t.month <= 6 else 'b'}"


def main():
    filas = []
    btc_d = np.log(M.cargar("BTC", "1d")["close"]).diff()
    for s in panel.monedas():
        h = M.cargar(s, "1h")
        q = M.cargar(s, "4h")
        dd = M.cargar(s, "1d")
        r1, r4, rd = (np.log(x["close"]).diff() for x in (h, q, dd))
        a4 = M.atr(q)
        ad = M.atr(dd)
        c4 = q["close"]
        z = (c4 - c4.rolling(50).mean()) / c4.rolling(50).std()
        ext = np.sign(z).where(z.abs() > 2, 0)
        ext = ext.where(ext != ext.shift(1), 0)
        f6 = (c4.shift(-6) - c4) / a4
        f24 = (c4.shift(-24) - c4) / a4
        cd = dd["close"]
        rup = (cd > dd["high"].rolling(20).max().shift(1)).astype(int) - (cd < dd["low"].rolling(20).min().shift(1)).astype(int)
        rup = rup.where(rup != rup.shift(1), 0)
        f10 = (cd.shift(-10) - cd) / ad
        for sem in sorted(set(semestre(t) for t in dd.index)):
            m1 = r1.index.map(semestre) == sem
            m4 = r4.index.map(semestre) == sem
            md = rd.index.map(semestre) == sem
            if md.sum() < 100:
                continue
            e = ext[m4]
            ru = rup[md]
            filas.append(dict(sym=s, sem=sem,
                              vr4_6=vr(r4[m4], 6), vrd_5=vr(rd[md], 5),
                              ac1h=r1[m1].autocorr(), ac4h=r4[m4].autocorr(), acd=rd[md].autocorr(),
                              ext_6=float((e[e != 0] * f6[m4][e != 0]).mean()), ext_24=float((e[e != 0] * f24[m4][e != 0]).mean()),
                              rup_10=float((ru[ru != 0] * f10[md][ru != 0]).mean()),
                              atr_pct=float((ad / cd)[md].mean() * 100),
                              corr_btc=float(rd[md].corr(btc_d.reindex(rd[md].index)))))
    t = pd.DataFrame(filas)
    g = t.groupby("sem").median(numeric_only=True).round(3)
    g["monedas"] = t.groupby("sem").size()
    return t, g


if __name__ == "__main__":
    if sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    t, g = main()
    print(g.to_string())
    (AQUI / "autopsia_regimen.json").write_text(g.to_json(orient="index", indent=1), encoding="utf-8")
