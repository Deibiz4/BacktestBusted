#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Que cambio en el mercado desde oct-2025 (analisis/CAMBIO_REGIMEN_2025.md).

Muchas estrategias ganan en entrenamiento (< 2024-10) y validacion (hasta 2025-10) y se hunden en el test.
Keltner 4H, Ichimoku 4H y CCI aguantan. Aqui se mide, por semestre, en las 32 monedas:
  - volatilidad (ATR % en 4 h)
  - seguimiento de las rupturas de 20 velas de 4 h (retorno a 12 velas, en ATR, a favor)
  - reversion tras sacudidas de > 2 ATR en una vela de 4 h (retorno a 6 velas, en ATR, en contra de la sacudida)
  - autocorrelacion de retornos diarios y ratio de varianza de 5 dias
  - correlacion media con BTC (diaria, ventana del semestre) y dispersion entre monedas (desv. de retornos de 30 dias)
  - ruido de la vela de 4 h: rango / |cuerpo|
y el R por semestre de las estrategias que aguantan frente a las que caen (motor comun, configuracion elegida).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "auditoria" / "bateria"))
import motor as M  # noqa: E402
import indicadores_1h as I  # noqa: E402
import estrategias_bateria3 as B3  # noqa: E402
import estrategias_inventadas as INV  # noqa: E402
import ideas_nuevas as N  # noqa: E402

SALIDA = ROOT / "analisis" / "cambio_regimen_2025.json"


def semestre(t):
    t = pd.Timestamp(t)
    return f"{t.year}-{'S1' if t.month <= 6 else 'S2'}"


def medidas_mercado():
    d4, d1 = M.Datos.de("4H"), M.Datos.de("1D")
    filas = []
    for s, df in d4.df.items():
        h, l, c, atr = d4.arr[s]
        o = df["open"].to_numpy(float)
        sem = df["dt"].map(semestre).to_numpy()
        atrp = atr / c
        hh, ll = I.previo(I.rmax(h, 20)), I.previo(I.rmin(l, 20))
        fwd12 = (np.r_[c[12:], [np.nan] * 12] - c) / atr
        fwd6 = (np.r_[c[6:], [np.nan] * 6] - c) / atr
        rup_l = I.primera(c > hh)
        rup_c = I.primera(c < ll)
        mov = (c - I.previo(c)) / I.previo(atr)
        ruido = (h - l) / np.maximum(np.abs(c - o), 1e-12 * c)
        for k in range(300, len(c)):
            filas.append((sem[k], s, atrp[k],
                          fwd12[k] if rup_l[k] else (-fwd12[k] if rup_c[k] else np.nan),
                          -np.sign(mov[k]) * fwd6[k] if abs(mov[k]) > 2 else np.nan,
                          min(ruido[k], 50)))
    x = pd.DataFrame(filas, columns=["sem", "sym", "atrp", "ruptura_12", "reversion_6", "ruido"])
    tabla = x.groupby("sem").agg(atr_pct=("atrp", "median"), ruptura_12_atr=("ruptura_12", "mean"),
                                 n_rupturas=("ruptura_12", "count"), reversion_6_atr=("reversion_6", "mean"),
                                 ruido_vela=("ruido", "median"))
    # diario: autocorrelacion, ratio de varianza, correlacion con BTC, dispersion
    ret = pd.DataFrame({s: pd.Series(np.log(df["close"].to_numpy(float)), index=df["dt"]).diff() for s, df in d1.df.items()})
    ret = ret[ret.index >= "2018-01-01"]
    out = []
    for sem_, g in ret.groupby(ret.index.map(semestre)):
        ac = g.apply(lambda r: r.autocorr(1)).median()
        r5 = g.rolling(5).sum()
        vr = (r5.var() / (5 * g.var())).median()
        cb = g.corr()["BTC"].drop("BTC").median()
        disp = g.rolling(30).sum().std(axis=1).median()
        out.append((sem_, ac, vr, cb, disp))
    dia = pd.DataFrame(out, columns=["sem", "autocorr_diaria", "ratio_varianza_5d", "corr_btc", "dispersion_30d"]).set_index("sem")
    return tabla.join(dia)


def r_por_semestre():
    estr = {
        "KELTNER_4H (aguanta)": ("4H", N.gen_keltner, {"sl": 2.5, "tp": 6.0}),
        "ICHIMOKU_4H (aguanta)": ("4H", N.gen_ichimoku, {"sl": 2.0, "tp": 4.0}),
        "TRIX+ULCER (cae)": ("4H", INV.FAMILIAS["trix_ulcer"]["gen"], {"sl": 2.0, "tp": 4.0, "velas": 48}),
        "STC+EFI (cae)": ("4H", INV.FAMILIAS["efi_stc"]["gen"], {"sl": 1.5, "tp": 3.0, "velas": 48}),
        "DHVD (cae)": ("4H", B3.FAMILIAS["dhvd"]["gen"], {"q": 0.4, "sl": 1.5, "tp": 3.0}),
        "MOM_ST (cae)": ("4H", B3.FAMILIAS["mom_st"]["gen"], {"sl": 1.5, "tp": 3.0, "velas": 50}),
        "ENTROPIA (cae)": ("4H", INV.FAMILIAS["entropia_permutacion"]["gen"], {"sl": 2.0, "tp": 4.0, "velas": 48}),
    }
    filas = {}
    for nombre, (marco, gen, p) in estr.items():
        datos = M.Datos.de(marco)
        sen, sal = gen(datos, p)
        res = M.cartera(datos, sen, sal)
        s = pd.Series([x[3] for x in res], index=[semestre(x[0]) for x in res])
        filas[nombre] = s.groupby(level=0).sum()
        # lado largo / corto en el test
        lt = [x[3] for x in res if M.tramo(x[0]) == "test" and x[2] == 1]
        ct = [x[3] for x in res if M.tramo(x[0]) == "test" and x[2] == -1]
        print(f"  {nombre:<24} test: largos {sum(lt):+6.1f} R (n={len(lt)}) | cortos {sum(ct):+6.1f} R (n={len(ct)})", flush=True)
    return pd.DataFrame(filas).fillna(0).round(1)


def main():
    pd.set_option("display.width", 220)
    m = medidas_mercado()
    print("\nMEDIDAS DEL MERCADO POR SEMESTRE (32 monedas)\n", m.round(3).to_string())
    print("\nR POR SEMESTRE")
    r = r_por_semestre()
    print(r.to_string())
    SALIDA.write_text(json.dumps({"mercado": m.round(4).reset_index().to_dict("records"),
                                  "r_semestre": r.reset_index().rename(columns={"index": "sem"}).to_dict("records")},
                                 indent=1, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
