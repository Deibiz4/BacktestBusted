#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bateria de forex (9-oct-2026, estrategias/BATERIA_FOREX_2026_10.md). Mismo motor, tramos y liston que cripto.

  A. Las estrategias aprobadas en cripto, con sus reglas tal cual, en 10 pares de forex (velas de Dukascopy desde 2007).
  B. Retest honesto de Las estrategias de estilo prop firm (prop_firm_paper.py), que se validaron en agosto
     con el metodo antiguo (pares y parametros elegidos mirando todo el historico): parametros comunes a los 10 pares
     (y a oro/plata las de metales), control al azar y tramos.

Costes: spread tipico de cuenta ECN + 5 $/lote ida y vuelta (≈ 0,5 pips), sin swaps. Uso: python ... [clave ...]
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor as M  # noqa: E402
import indicadores_1h as I  # noqa: E402
import estrategias_bateria3 as B3  # noqa: E402
import ideas_nuevas as N  # noqa: E402
import filtro_tendencia_posthoc as FT  # noqa: E402
import donchian_retest as DR  # noqa: E402
from motor import Salida, Senales  # noqa: E402

DIR = M.ROOT / "scratch" / "data_dukascopy_h1"
PARES = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "NZDUSD", "USDCAD", "EURJPY", "GBPJPY", "EURGBP"]
METALES = ["XAUUSD", "XAGUSD"]
# spread tipico en pips (ECN) y tamaño del pip
SPREAD_PIPS = {"EURUSD": 0.2, "GBPUSD": 0.4, "USDJPY": 0.3, "USDCHF": 0.5, "AUDUSD": 0.3, "NZDUSD": 0.6,
               "USDCAD": 0.5, "EURJPY": 0.6, "GBPJPY": 1.0, "EURGBP": 0.5}
COMISION_PIPS = 0.5                     # 5 $/lote ida y vuelta ≈ 0,5 pips
COSTE_METAL = {"XAUUSD": 0.30, "XAGUSD": 0.03}   # spread en $ (sin comision en metales)
import os
DESDE = pd.Timestamp(os.environ.get("FX_DESDE", "2007-01-01"))     # 9-oct: repeticion con los ultimos 10 años (FX_DESDE=2016-01-01)
SUFIJO = "" if DESDE.year <= 2007 else f"_desde{DESDE.year}"


class DatosFX:
    def __init__(self, marco, syms):
        self.marco, self.horas = marco, {"FX4H": 4, "FX1H": 1, "FX1D": 24}[marco]
        self.df, self.fee, self.funding_h = {}, {}, 0.0
        for s in syms:
            d = pd.read_csv(DIR / f"{s}_h1.csv")
            d["dt"] = pd.to_datetime(d["dt"], utc=True).dt.tz_localize(None)
            d = d[d["dt"] >= DESDE].reset_index(drop=True)
            if marco != "FX1H":
                d = d.set_index("dt").resample("4h" if marco == "FX4H" else "1D").agg(
                    {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna(subset=["close"]).reset_index()
            self.df[s] = d.reset_index(drop=True)
            px = float(d["close"].median())
            if s in COSTE_METAL:
                coste_ida_vuelta = COSTE_METAL[s] / px
            else:
                pip = 0.01 if "JPY" in s else 0.0001
                coste_ida_vuelta = (SPREAD_PIPS[s] + COMISION_PIPS) * pip / px
            self.fee[s] = coste_ida_vuelta / 2          # el motor cobra fee por lado
        self.pos = {s: {t: k for k, t in enumerate(d["dt"])} for s, d in self.df.items()}
        self.arr = {s: (d["high"].to_numpy(float), d["low"].to_numpy(float), d["close"].to_numpy(float), M.bh.atr_rma(d))
                    for s, d in self.df.items()}


def preparar(syms):
    for m in ("FX4H", "FX1H", "FX1D"):
        M.Datos._cache[m] = DatosFX(m, syms)


# ═══════════════════════ B. Estrategias de la Prop Firm (misma logica que prop_firm_paper.evaluate_signals) ═══════════════════════

def _adx_sma(h, l, c, n=14):
    """ADX como en prop_firm_paper (medias simples)."""
    h, l, c = pd.Series(h), pd.Series(l), pd.Series(c)
    tr = pd.concat([h - l, (h - c.shift(1)).abs(), (l - c.shift(1)).abs()], axis=1).max(axis=1)
    dmp = h.diff().where((h.diff() > -l.diff()) & (h.diff() > 0), 0)
    dmm = (-l.diff()).where((-l.diff() > h.diff()) & (-l.diff() > 0), 0)
    a = tr.rolling(n).mean()
    dip, dim = 100 * dmp.rolling(n).mean() / (a + 1e-10), 100 * dmm.rolling(n).mean() / (a + 1e-10)
    return (100 * (dip - dim).abs() / (dip + dim + 1e-10)).rolling(n).mean().to_numpy()


def f_mom_roc(datos, s, df, o, h, l, c, atr, v, dt, p):
    roc = c / I.previo(c, 12) - 1
    adx = _adx_sma(h, l, c)
    a7 = pd.Series(np.maximum.reduce([h - l, np.abs(h - I.previo(c)), np.abs(l - I.previo(c))])).rolling(7).mean().to_numpy()
    hl2 = (h + l) / 2
    return (roc > 0) & (I.previo(roc) <= 0) & (adx > 25) & (c > hl2 - 3 * a7), (roc < 0) & (I.previo(roc) >= 0) & (adx > 25) & (c < hl2 + 3 * a7)


def f_pullback(datos, s, df, o, h, l, c, atr, v, dt, p):
    e20, e50, e200 = I.ema(c, 20), I.ema(c, 50), I.ema(c, 200)
    alc, baj = (e50 > e200) & (c > e200), (e50 < e200) & (c < e200)
    return alc & (l <= e20) & (c > e20) & (c > I.previo(c)), baj & (h >= e20) & (c < e20) & (c < I.previo(c))


def f_adx_ruptura(datos, s, df, o, h, l, c, atr, v, dt, p):
    adx = _adx_sma(h, l, c)
    return (c > I.previo(I.rmax(h, 15))) & (adx > 25), (c < I.previo(I.rmin(l, 15))) & (adx > 25)


def f_keltner_oro(datos, s, df, o, h, l, c, atr, v, dt, p):
    e20 = I.ema(c, 20)
    a = pd.Series(np.maximum.reduce([h - l, np.abs(h - I.previo(c)), np.abs(l - I.previo(c))])).rolling(14).mean().to_numpy()
    up, dn = e20 + 2 * a, e20 - 2 * a
    return I.cruce_arriba(c, up), I.cruce_abajo(c, dn)


def f_cci_largo(datos, s, df, o, h, l, c, atr, v, dt, p):
    x = I.cci(h, l, c, 40)
    return (c > I.ema(c, 150)) & I.cruce_arriba(x, 175.0), np.zeros(len(c), bool)


def g_asian(datos, p):
    """Rango 00-07 UTC; desde las 07, primera vela de 1 h que rompe el rango a favor de la EMA200 (leida a las 06:00):
    entrada al CIERRE de esa vela (como el papel corregido), stop al otro extremo, objetivo a tp x rango, 16 velas."""
    sen = Senales()
    for s, df in datos.df.items():
        h, l, c, atr = datos.arr[s]
        e200 = I.ema(c, 200)
        hora, dia = df["dt"].dt.hour.to_numpy(), df["dt"].dt.normalize().to_numpy()
        for d0 in np.unique(dia):
            idx = np.where(dia == d0)[0]
            asia = idx[hora[idx] < 7]
            resto = idx[hora[idx] >= 7]
            if len(asia) < 3 or not len(resto) or asia[-1] < 300:
                continue
            rh, rl = h[asia].max(), l[asia].min()
            rng = rh - rl
            if rng <= 0:
                continue
            sesgo = 1 if c[asia[-1]] > e200[asia[-1]] else -1
            for i in resto:
                if sesgo == 1 and h[i] >= rh:
                    if c[i] > rl and c[i] < rh + p["tp"] * rng and c[i] - rh <= 0.25 * rng:
                        sen.add(df, s, i, 1, c[i], c[i] - rl)
                    break
                if sesgo == -1 and l[i] <= rl:
                    if c[i] < rh and c[i] > rl - p["tp"] * rng and rl - c[i] <= 0.25 * rng:
                        sen.add(df, s, i, -1, c[i], rh - c[i])
                    break
    # objetivo: tp x rango desde el borde ≈ (tp x rango) / (distancia al stop) R; se aproxima con tp R sobre el rango
    return sen, Salida(objetivo_r=p["tp"], velas=16)


S_PROP = [(1.0, 2.5), (1.5, 2.5), (1.5, 3.0), (2.0, 4.0)]


def d(titulo, reglas, gen, rejilla, grupo="pares"):
    return dict(titulo=titulo, reglas=reglas, gen=gen, rejilla=rejilla, grupo=grupo)


FAMILIAS = {
    # A. aprobadas en cripto, reglas tal cual
    "keltner_4h": d("Keltner 4H (reglas de cripto)", ["EMA20 ± 2,5 ATR10 a favor de la EMA200; stop 2,5 ATR, objetivo 6 ATR."], N.gen_keltner,
                    {f"FX4H SL{sl}/TP{tp}": ("FX4H", {"sl": sl, "tp": tp}) for sl, tp in ((2.0, 6.0), (2.5, 6.0), (3.0, 6.0), (2.5, 4.0))}),
    "ichimoku_4h": d("Ichimoku 4H (reglas de cripto)", ["Tenkan cruza Kijun con el cierre fuera de la nube; stop 2 ATR, objetivo 4 ATR, 48 velas."], N.gen_ichimoku,
                     {f"FX4H SL{sl}/TP{tp}": ("FX4H", {"sl": sl, "tp": tp}) for sl, tp in ((2.0, 4.0), (1.5, 3.0), (2.5, 5.0), (2.0, 6.0))}),
    "keltner_1h": d("Keltner 1H (reglas de cripto)", ["Como Keltner 4H en velas de 1 h."], N.gen_keltner,
                    {f"FX1H SL{sl}/TP{tp}": ("FX1H", {"sl": sl, "tp": tp}) for sl, tp in ((2.0, 6.0), (2.5, 6.0), (3.0, 6.0), (2.5, 4.0))}),
    "mom_st_ema200": d("MomST + EMA200 4H", ["ROC7, Supertrend, ADX>25 y RSI>50 a favor de la EMA200."], FT.con_ema200(B3.FAMILIAS["mom_st"]["gen"]),
                       {f"FX4H SL{sl}/TP{tp}": ("FX4H", {"sl": sl, "tp": tp, "velas": 50}) for sl, tp in ((1.0, 2.5), (1.5, 3.0), (2.0, 4.0))}),
    "donchian_ema50": d("Donchian D1 + EMA50", ["Cierre > máximo de N días a favor de la EMA50; stop y objetivo en ATR, 20 días."], B3.simple(DR.f_donchian, desde=60),
                        B3.rej("FX1D", [(1.5, 2.0), (1.5, 3.0), (2.0, 2.5)], 20, N=[10, 20], ema=[50])),
    # B. estrategias de la prop firm, parametros comunes
    "prop_mom_roc": d("Prop: Momentum ROC + ST + ADX (4H)", ["ROC(12) cruza 0 con ADX>25 y cierre del lado bueno del Supertrend simple."], B3.simple(f_mom_roc),
                      B3.rej("FX4H", S_PROP, 50)),
    "prop_pullback": d("Prop: Pullback a EMA20 en tendencia EMA50/200 (4H)", ["EMA50 > EMA200, mínimo toca la EMA20 y cierra por encima subiendo (simétrico)."], B3.simple(f_pullback),
                       B3.rej("FX4H", S_PROP, 50)),
    "prop_adx_ruptura": d("Prop: Ruptura de 15 velas con ADX>25 (4H)", ["Cierre fuera del máximo/mínimo de 15 velas con ADX>25."], B3.simple(f_adx_ruptura),
                          B3.rej("FX4H", S_PROP, 50)),
    "prop_asian": d("Prop: Asian Range Breakout (1H)", ["Rango 00-07 UTC; primera ruptura a favor de la EMA200; entrada al cierre; stop al otro extremo; 16 velas."], g_asian,
                    {f"FX1H TP{tp}": ("FX1H", {"tp": tp}) for tp in (1.5, 2.0, 3.0)}),
    "prop_keltner_metales": d("Prop: Keltner 2 ATR en oro y plata (4H)", ["Cruce del canal EMA20 ± 2 ATR(SMA14)."], B3.simple(f_keltner_oro),
                              B3.rej("FX4H", S_PROP, 50), grupo="metales"),
    "prop_cci_metales": d("Prop: CCI(40) > 175 sobre EMA150 en oro y plata, solo largos (4H)", ["CCI(40) cruza +175 con cierre sobre la EMA150."], B3.simple(f_cci_largo),
                          B3.rej("FX4H", S_PROP, 50), grupo="metales"),
}


def main(claves):
    grupo_actual = None
    resumen = []
    for k in claves:
        f = FAMILIAS[k]
        if f["grupo"] != grupo_actual:
            preparar(PARES if f["grupo"] == "pares" else METALES)
            grupo_actual = f["grupo"]
            print(f"\n######## {f['grupo']}: costes ida y vuelta (% del precio): "
                  + ", ".join(f"{s} {2 * v * 100:.4f}" for s, v in M.Datos._cache['FX4H'].fee.items()), flush=True)
        out = M.estudiar(f["titulo"], f["rejilla"], f["gen"], verbose=False)
        M.escribir_carpeta(f"forex/{k}{SUFIJO}", f["titulo"] + " — forex", f"Batería de forex ({pd.Timestamp.now():%d-%m-%Y}).", f["reglas"], out,
                           ["Velas de 1 h de Dukascopy desde 2007; costes: spread ECN + 5 $/lote ida y vuelta, sin swaps."])
        M.guardar_resultado(f"fx_{k}{SUFIJO}", out)
        t = out["tramos"]
        linea = (f"  >> {k:<22} {out['elegido']:<24} train {t['train']['r']:+7.1f} R ({t['train']['r_op']:+.3f}) | val {t['val']['r']:+7.1f} R "
                 f"({t['val']['gana_al_azar']}/20) | test {t['test']['r']:+7.1f} R ({t['test']['gana_al_azar']}/20) | rejilla+ "
                 f"{out['vecinos_test_positivos_pct']}% | años {out['anios_train_positivos']} => {'APROBADA' if out['aprobada'] else 'no'}")
        print(linea, flush=True)
        resumen.append(linea)
    print("\nRESUMEN\n" + "\n".join(resumen))


if __name__ == "__main__":
    main(sys.argv[1:] or list(FAMILIAS))
