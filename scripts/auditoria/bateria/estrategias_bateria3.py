#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bateria 3 (estrategias/BATERIA_3_2026_10.md): las 15 estrategias del catalogo que quedaban sin probar.
Reglas fijadas el 6-oct-2026 antes de ejecutar. Todo pasa por motor.py (mismo metodo y liston).

Datos: scripts/auditoria/bateria/datos_externos.py (Fear & Greed, DVOL, COT, velas de 15 m) y los de flujo de
futuros de Binance ya descargados (scratch/data_1h_futures_cvd, scratch/data_1h_futures_premium).

Uso: python scripts/auditoria/bateria/estrategias_bateria3.py [clave ...]   (sin claves: todas)
"""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor as M  # noqa: E402
import indicadores_1h as I  # noqa: E402
from motor import Salida, Senales  # noqa: E402

ROOT = M.ROOT
EXT = ROOT / "scratch" / "data_externos"
UNIVERSO = M.ku.universo()


# ═══════════════════════ Utilidades ═══════════════════════

def arr(datos, s):
    df = datos.df[s]
    h, l, c, atr = datos.arr[s]
    return df, df["open"].to_numpy(float), h, l, c, atr, df["volume"].to_numpy(float), df["dt"]


def simple(fn, desde=300):
    """fn(datos, s, df, o, h, l, c, atr, v, dt, p) -> (largo, corto[, salida_largo, salida_corto]).
    Entrada al cierre de la vela de señal; stop SL x ATR; objetivo TP x ATR; salida a p['velas']."""
    def gen(datos, p):
        sen = Senales()
        for s in datos.df:
            df, o, h, l, c, atr, v, dt = arr(datos, s)
            r = fn(datos, s, df, o, h, l, c, atr, v, dt, p)
            if r is None:
                continue
            largo, corto = np.nan_to_num(r[0]).astype(bool), np.nan_to_num(r[1]).astype(bool)
            if len(r) > 2:
                sen.salidas_ind[s] = (np.nan_to_num(r[2]).astype(bool), np.nan_to_num(r[3]).astype(bool))
            prio = -UNIVERSO.index(s) if s in UNIVERSO else -99
            for d, cond in ((1, largo), (-1, corto)):
                for i in np.where(cond)[0]:
                    if i >= desde and np.isfinite(atr[i]) and atr[i] > 0:
                        sen.add(df, s, i, d, c[i], p["sl"] * atr[i], prio)
        tp = p.get("tp")
        return sen, Salida(objetivo_r=(tp / p["sl"]) if tp else None, velas=p["velas"])
    return gen


def rej(marco, sltp, velas, **ejes):
    claves = list(ejes)
    out = {}
    for combo in itertools.product(*[ejes[k] for k in claves]):
        for sl, tp in sltp:
            p = dict(zip(claves, combo), sl=sl, tp=tp, velas=velas)
            et = " ".join(f"{k}={x}" for k, x in zip(claves, combo))
            out[f"{marco} {et} SL{sl}/TP{tp if tp else '-'}".replace("  ", " ")] = (marco, p)
    return out


def atr_n(h, l, c, n):
    c1 = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - c1), np.abs(l - c1)]), axis=0)
    return pd.Series(tr).ewm(alpha=1 / n, adjust=False).mean().to_numpy(), tr


def st_pine(h, l, c):
    """Supertrend(10, 3) como ta.supertrend (ATR de 10). 1 = alcista."""
    a, _ = atr_n(h, l, c, 10)
    return I.supertrend(h, l, c, a, 3.0)


def roc(c, n):
    return (c / I.previo(c, n) - 1) * 100


def dema(x, n):
    e = I.ema(x, n)
    return 2 * e - I.ema(e, n)


def heikin_ashi(o, h, l, c):
    hc = (o + h + l + c) / 4
    ho = np.empty_like(hc)
    ho[0] = (o[0] + c[0]) / 2
    for i in range(1, len(c)):
        ho[i] = (ho[i - 1] + hc[i - 1]) / 2
    return ho, hc


def a_vela(dt_vela, serie_dt, serie_val, horas_vela):
    """Valor de una serie externa conocido al CIERRE de cada vela (merge_asof hacia atras).
    serie_dt: momento en que el dato ya es conocido."""
    izq = pd.DataFrame({"t": pd.to_datetime(dt_vela) + pd.Timedelta(hours=horas_vela)})
    der = pd.DataFrame({"t": pd.to_datetime(serie_dt), "v": np.asarray(serie_val, float)}).sort_values("t")
    return pd.merge_asof(izq, der, on="t", direction="backward")["v"].to_numpy()


# ═══════════════════════ A. Indicadores clasicos (4H) ═══════════════════════

def f_mom_st(datos, s, df, o, h, l, c, atr, v, dt, p):
    r, t, rs = roc(c, 7), st_pine(h, l, c), I.rsi(c, 14)
    _, _, x = I.dmi(h, l, c, 14)
    return (r > 0) & (t == 1) & (x > 25) & (rs > 50), (r < 0) & (t == -1) & (x > 25) & (rs < 50)


def f_rsi_ha(datos, s, df, o, h, l, c, atr, v, dt, p):
    ho, hc = heikin_ashi(o, h, l, c)
    al, ba = hc > ho, hc < ho
    al3 = al & _previo_bool(al, 1) & _previo_bool(al, 2)
    ba3 = ba & _previo_bool(ba, 1) & _previo_bool(ba, 2)
    rs = I.rsi(c, 14)
    zona = (rs >= 35) & (rs <= 65)
    return al3 & zona, ba3 & zona


def _previo_bool(x, k):
    out = np.zeros(len(x), bool)
    out[k:] = x[:-k]
    return out


def f_cci_obv(datos, s, df, o, h, l, c, atr, v, dt, p):
    cc = I.cci(c, c, c, 30)            # ta.cci(close, 30)
    obv = np.cumsum(np.sign(np.diff(c, prepend=c[0])) * np.nan_to_num(v))
    e8, e26 = I.ema(obv, 8), I.ema(obv, 26)
    return (cc > 125) & (e8 >= e26), (cc < -125) & (e8 <= e26), cc <= 0, cc >= 0


def f_dema_st(datos, s, df, o, h, l, c, atr, v, dt, p):
    a, b, t = dema(c, 5), dema(c, 15), st_pine(h, l, c)
    return I.cruce_arriba(a, b) & (t == 1), I.cruce_abajo(a, b) & (t == -1), t == -1, t == 1


def f_ichimoku_momst(datos, s, df, o, h, l, c, atr, v, dt, p):
    t, r = st_pine(h, l, c), roc(c, 7)
    mom_l, mom_s = (r > 0) & (t == 1), (r < 0) & (t == -1)
    ten = (I.rmax(h, 9) + I.rmin(l, 9)) / 2
    kij = (I.rmax(h, 26) + I.rmin(l, 26)) / 2
    sa, sb = (ten + kij) / 2, (I.rmax(h, 52) + I.rmin(l, 52)) / 2     # sin desplazar, como el Pine original
    ich_l = (c > sa) & (c > sb) & (ten > kij)
    ich_s = (c < sa) & (c < sb) & (ten < kij)
    return (mom_l & ~ich_s) | (ich_l & ~mom_s), (mom_s & ~ich_l) | (ich_s & ~mom_l)


def f_kaufman(datos, s, df, o, h, l, c, atr, v, dt, p):
    mov = np.abs(c - I.previo(c, 20))
    ruido = pd.Series(np.abs(np.diff(c, prepend=np.nan))).rolling(20).sum().to_numpy()
    er = mov / ruido
    e9, e21 = I.ema(c, 9), I.ema(c, 21)
    return (er >= p["u"]) & I.cruce_arriba(e9, e21), (er >= p["u"]) & I.cruce_abajo(e9, e21)


def g_dhvd(datos, p):
    """DHVD: el stop y el objetivo son multiplos de la media simple del rango verdadero (14), como en el original."""
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v, dt = arr(datos, s)
        _, tr = atr_n(h, l, c, 14)
        a = I.sma(tr, 14)
        park = np.sqrt(np.log(h / l) ** 2 / (4 * np.log(2)))
        rank = pd.Series(park).rolling(100).rank(pct=True).to_numpy()
        comp = _previo_nan(rank) <= p["q"]
        cuerpo = (c - o) / np.maximum(a, 1e-12)
        vr = v / np.maximum(I.sma(v, 24), 1e-12)
        prio = -UNIVERSO.index(s) if s in UNIVERSO else -99
        for d, cond in ((1, comp & (cuerpo >= 1.3) & (vr >= 1.19)), (-1, comp & (cuerpo <= -1.3) & (vr >= 1.19))):
            for i in np.where(np.nan_to_num(cond).astype(bool))[0]:
                if i >= 300 and np.isfinite(a[i]) and a[i] > 0:
                    sen.add(df, s, i, d, c[i], p["sl"] * a[i], prio)
    return sen, Salida(objetivo_r=p["tp"] / p["sl"], velas=12)


def _previo_nan(x, k=1):
    out = np.full(len(x), np.nan)
    out[k:] = x[:-k]
    return out


def f_elder3(datos, s, df, o, h, l, c, atr, v, dt, p):
    """Velas de 1 h. Solo se usan el dia y la vela de 4 h ya CERRADOS al cierre de la vela de 1 h."""
    serie = pd.DataFrame({"h": h, "l": l, "c": c}, index=pd.DatetimeIndex(dt))
    dia = serie["c"].resample("1D").last().dropna()
    m = I.ema(dia.to_numpy(), 12) - I.ema(dia.to_numpy(), 26)
    hist = m - I.ema(m, 9)
    pend = hist - I.previo(hist)
    pend_d = a_vela(dt, dia.index + pd.Timedelta(days=1), pend, 1)
    h4 = serie.resample("4h").agg({"h": "max", "l": "min", "c": "last"}).dropna()
    k4 = I.estocastico(h4["h"].to_numpy(), h4["l"].to_numpy(), h4["c"].to_numpy(), 14, 3)
    k4_d = a_vela(dt, h4.index + pd.Timedelta(hours=4), k4, 1)
    e20 = I.ema(c, 20)
    return (pend_d > 0) & (k4_d < p["os"]) & (c > e20), (pend_d < 0) & (k4_d > 100 - p["os"]) & (c < e20)


# ═══════════════════════ B. Flujo real (1H) ═══════════════════════

_FLUJO = {}


def flujo(datos, s, tipo):
    """Serie de flujo de futuros de Binance alineada con las velas de 1 h de la moneda (NaN donde falta)."""
    clave = (s, tipo)
    if clave not in _FLUJO:
        carpeta = {"cvd": "data_1h_futures_cvd", "premium": "data_1h_futures_premium"}[tipo]
        f = ROOT / "scratch" / carpeta / f"{s}USDT_1h_{tipo}.csv"
        if not f.exists():
            _FLUJO[clave] = None
        else:
            d = pd.read_csv(f)
            d["dt"] = pd.to_datetime(d.pop("timestamp"), unit="ms")
            _FLUJO[clave] = datos.df[s][["dt"]].merge(d.drop_duplicates("dt"), on="dt", how="left")
    return _FLUJO[clave]


def f_prima(datos, s, df, o, h, l, c, atr, v, dt, p):
    f = flujo(datos, s, "premium")
    if f is None:
        return None
    pr = f["premium_close"].to_numpy(float)
    med = I.sma(pr, 20)
    sd = pd.Series(pr).rolling(20).std(ddof=0).to_numpy()
    lo, up = med - 2 * sd, med + 2 * sd
    largo = (I.previo(pr) <= I.previo(lo)) & (pr > lo)
    corto = (I.previo(pr) >= I.previo(up)) & (pr < up)
    if p["tendencia"]:
        e200 = I.ema(c, 200)
        largo, corto = largo & (c >= e200), corto & (c <= e200)
    return largo, corto


def f_agresor(datos, s, df, o, h, l, c, atr, v, dt, p):
    f = flujo(datos, s, "cvd")
    if f is None:
        return None
    ratio = (f["taker_buy_base"] / f["volume"].replace(0, np.nan)).to_numpy(float)
    def racha(cond):
        out, n = np.zeros(len(cond), int), 0
        for i, x in enumerate(cond):
            n = n + 1 if x else 0
            out[i] = n
        return out
    rb, rv = racha(np.nan_to_num(ratio) > p["th"]), racha(np.nan_to_num(ratio, nan=0.5) < 1 - p["th"])
    e200 = I.ema(c, 200)
    return (rb >= p["nc"]) & (c >= e200), (rv >= p["nc"]) & (c <= e200)


def f_cvd(datos, s, df, o, h, l, c, atr, v, dt, p):
    f = flujo(datos, s, "cvd")
    if f is None:
        return None
    delta = (2 * f["taker_buy_base"] - f["volume"]).fillna(0).to_numpy(float)
    cvd = np.cumsum(delta)
    dp = c / I.previo(c, 10) - 1
    dc = cvd - I.previo(cvd, 10)
    e200 = I.ema(c, 200)
    hay = np.isfinite(f["volume"].to_numpy(float)) & np.isfinite(I.previo(f["volume"].to_numpy(float), 10))
    return hay & (dp < -p["mm"]) & (dc > 0) & (c <= e200), hay & (dp > p["mm"]) & (dc < 0) & (c >= e200)


# ═══════════════════════ C. Datos externos reales (1D) ═══════════════════════

def _ext(nombre):
    return pd.read_csv(EXT / nombre, parse_dates=["dt"])


def f_fng(datos, s, df, o, h, l, c, atr, v, dt, p):
    g = _ext("fear_greed.csv")
    # el valor fechado el dia D se publica a las 00:00 UTC de D: al cierre de la vela diaria D se usa el de D
    # (no el de D+1, que sale justo en ese instante)
    x = a_vela(dt, g["dt"], g["fng"], 23)
    largo = x <= p["u"]
    corto = (x >= 100 - p["u"]) if p["sentido"] == "ambos" else np.zeros(len(c), bool)
    return largo, corto


def f_dvol(datos, s, df, o, h, l, c, atr, v, dt, p):
    g = _ext("dvol_btc.csv")
    z = (g["close"] - g["close"].rolling(60).mean()) / g["close"].rolling(60).std()
    # la vela diaria de Deribit fechada D cierra a las 00:00 de D+1
    x = a_vela(dt, g["dt"] + pd.Timedelta(days=1), z, 24)
    largo = x >= p["z0"]
    corto = (x <= -p["z0"]) if p["sentido"] == "ambos" else np.zeros(len(c), bool)
    return largo, corto


def f_cot(datos, s, df, o, h, l, c, atr, v, dt, p):
    g = _ext("cot_btc_cme.csv")
    grupo = {"lev": ("lev_largo", "lev_corto"), "am": ("am_largo", "am_corto")}[p["quien"]]
    neto = (g[grupo[0]] - g[grupo[1]]) / g["oi"]
    mn, mx = neto.rolling(52, min_periods=26).min(), neto.rolling(52, min_periods=26).max()
    idx = (neto - mn) / (mx - mn + 1e-12) * 100
    # informe con datos del martes, publicado el viernes por la tarde: se usa desde la vela del sabado
    x = a_vela(dt, g["dt"] + pd.Timedelta(days=4), idx, 0)
    bajo = I.cruce_abajo(x, p["u"] + 1e-9)
    alto = I.cruce_arriba(x, 100 - p["u"] - 1e-9)
    return (bajo, alto) if p["quien"] == "lev" else (alto, bajo)


# ═══════════════════════ D. 15 minutos ═══════════════════════

def g_silver_bullet(datos, p):
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v, dt = arr(datos, s)
        hora = dt.dt.hour.to_numpy()
        ventana = np.isin(hora, (7, 14, 18))
        h2, l2 = _previo_nan(h, 2), _previo_nan(l, 2)
        prio = -UNIVERSO.index(s) if s in UNIVERSO else -99
        for i in np.where(ventana & (l > h2))[0]:
            if i >= 300 and 0 < c[i] - l2[i] <= 0.10 * c[i]:
                sen.add(df, s, i, 1, c[i], c[i] - l2[i], prio)
        for i in np.where(ventana & (h < l2))[0]:
            if i >= 300 and 0 < h2[i] - c[i] <= 0.10 * c[i]:
                sen.add(df, s, i, -1, c[i], h2[i] - c[i], prio)
    return sen, Salida(objetivo_r=p["r"], velas=16)


# ═══════════════════════ Catalogo ═══════════════════════

S_A = [(1.0, 2.5), (1.5, 3.0), (2.0, 4.0)]
S_SAL = [(1.5, 2.5), (2.0, 4.0), (1.5, None)]


def d(titulo, origen, reglas, gen, rejilla, notas=()):
    return dict(titulo=titulo, origen=origen, reglas=reglas, gen=gen, rejilla=rejilla, notas=list(notas))


FAMILIAS = {
    "mom_st": d("MomST — ROC + Supertrend + ADX + RSI (4H)", "eurusd_mom_st_h4",
                ["Largo: ROC(7) > 0, Supertrend(10, 3) alcista, ADX(14) > 25 y RSI(14) > 50 (corto simétrico).",
                 "Stop SL × ATR, objetivo TP × ATR, salida a 50 velas."],
                simple(f_mom_st), rej("4H", S_A, 50),
                ["Se quita el filtro 'no los lunes' del original (sesiones de forex)."]),
    "rsi_ha": d("RSI + Heikin-Ashi (4H)", "eurusd_rsi_ha_h4",
                ["Largo: 3 velas Heikin-Ashi alcistas seguidas y RSI(14) entre 35 y 65 (corto simétrico).",
                 "Stop SL × ATR, objetivo TP × ATR, salida a 50 velas."],
                simple(f_rsi_ha), rej("4H", S_A, 50), ["Se quita el filtro 'no los lunes' del original."]),
    "cci_obv": d("CCI + OBV (4H)", "gbpusd_cci_obv_h4",
                 ["Largo: CCI(30) > 125 y EMA8 del OBV ≥ EMA26 del OBV (corto simétrico).",
                  "Sale cuando el CCI cruza 0; stop SL × ATR; objetivo TP × ATR (o sin objetivo); salida a 50 velas."],
                 simple(f_cci_obv), rej("4H", S_SAL, 50), ["Se quita el filtro 'no los lunes' del original."]),
    "dema_st": d("DEMA 5/15 + Supertrend (4H)", "usdjpy_dema_supertrend_h4",
                 ["Largo: DEMA(5) cruza al alza DEMA(15) con Supertrend(10, 3) alcista (corto simétrico).",
                  "Sale cuando gira el Supertrend; stop SL × ATR; objetivo TP × ATR (o sin objetivo); sin salida por tiempo."],
                 simple(f_dema_st), rej("4H", S_SAL, M.MAX_VELAS), ["Se quita el filtro 'no los viernes' del original."]),
    "ichimoku_momst": d("Ichimoku + MomST (4H)", "usdchf_ichimoku_momst_h4",
                        ["Largo: (ROC(7) > 0 con Supertrend alcista y sin Ichimoku bajista) o (cierre sobre las dos líneas del kumo "
                         "con Tenkan > Kijun y sin momentum bajista). Corto simétrico.",
                         "Stop SL × ATR, objetivo TP × ATR, salida a 60 velas."],
                        simple(f_ichimoku_momst), rej("4H", [(1.5, 2.5), (1.5, 3.0), (2.0, 4.0)], 60),
                        ["Se quita el filtro 'solo martes a jueves' del original."]),
    "eficiencia_kaufman": d("Régimen por eficiencia de Kaufman (4H)", "market_regime_detection_h4",
                            ["Eficiencia de Kaufman(20) ≥ u (mercado en tendencia) y EMA9 cruza EMA21.",
                             "Stop SL × ATR, objetivo TP × ATR, salida a 18 velas."],
                            simple(f_kaufman), rej("4H", [(1.5, 3.0), (2.0, 4.0)], 18, u=[0.30, 0.35])),
    "dhvd": d("DHVD — compresión de Parkinson + impulso (4H, 32 monedas)", "dhvd_volatility_dispersion_btc_4h",
              ["Volatilidad de Parkinson de la vela anterior en el percentil ≤ q de 100 velas, cuerpo ≥ 1,3 ATR y volumen ≥ 1,19 × media de 24.",
               "Entrada en la dirección del cuerpo; stop SL × ATR, objetivo TP × ATR, salida a 12 velas."],
              g_dhvd, {f"4H q={q} SL{sl}/TP{tp}": ("4H", {"q": q, "sl": sl, "tp": tp}) for q in (0.26, 0.40) for sl, tp in ((1.18, 1.06), (1.5, 3.0))},
              ["El original se probó solo en BTC (sep-2026). Aquí, mismas reglas en 32 monedas."]),
    "elder_3marcos": d("Triple pantalla de Elder con 3 marcos reales (1D + 4H + 1H)", "elder_triple_screen",
                       ["Largo: pendiente del histograma MACD diario > 0 (último día cerrado), estocástico(14, 3) de 4 h < os "
                        "(última vela de 4 h cerrada) y cierre de 1 h > EMA20. Corto simétrico.",
                        "Stop SL × ATR de 1 h, objetivo TP × ATR, salida a 48 velas."],
                       simple(f_elder3), rej("1H", [(1.5, 3.0), (2.0, 4.0)], 48, os=[25, 30]),
                       ["La versión de la batería de 1 h usaba una EMA65 como 'marco mayor'; esta usa los tres marcos de verdad."]),
    "prima_perp_spot": d("Prima perpetuo / spot (1H)", "perp_spot_premium_h1",
                         ["Índice de prima de Binance (perpetuo frente a índice spot), bandas = media de 20 ± 2σ.",
                          "Largo cuando la prima vuelve a entrar por la banda inferior; corto por la superior; opcional a favor de la EMA200.",
                          "Stop SL × ATR, objetivo TP × ATR, salida a 48 velas."],
                         simple(f_prima), rej("1H", [(2.0, 3.0), (2.0, 4.0)], 48, tendencia=[False, True]),
                         ["Datos: índice de prima de los futuros de Binance desde oct-2020."]),
    "agresor_real": d("Compras agresoras reales (1H)", "aggressor_ratio_h1",
                      ["Proporción real de compras agresoras (taker buy / volumen de los futuros de Binance) > th durante nc velas seguidas "
                       "→ largo a favor de la EMA200 (corto simétrico con < 1 − th).",
                       "Stop SL × ATR, objetivo TP × ATR, salida a 48 velas."],
                      simple(f_agresor), rej("1H", [(2.0, 3.0)], 48, th=[0.55, 0.58], nc=[2, 3]),
                      ["La versión antigua usaba la posición del cierre en la vela como aproximación; esta usa el dato real."]),
    "cvd_real": d("Divergencia de CVD real (1H)", "cvd_divergence_h1",
                  ["CVD real = suma de (compras agresoras − ventas agresoras).",
                   "Precio +mm en 10 velas con el CVD bajando → corto (precio sobre la EMA200); simétrico en largo.",
                   "Stop SL × ATR, objetivo TP × ATR, salida a 48 velas."],
                  simple(f_cvd), rej("1H", [(2.0, 3.0), (2.0, 4.0)], 48, mm=[0.01, 0.02]),
                  ["La versión antigua usaba el signo de la vela × volumen; esta usa las compras agresoras reales."]),
    "fear_greed_real": d("Fear & Greed real, contrario (1D)", "fear_and_greed_contrarian_d1",
                         ["Índice Fear & Greed de alternative.me (desde feb-2018).",
                          "Largo los días con F&G ≤ u; con 'ambos', corto los días con F&G ≥ 100 − u.",
                          "Stop 1,5 ATR, objetivo 2,5 ATR, salida a K días."],
                         simple(f_fng, desde=60),
                         {f"1D u={u} K={k} {sen}": ("1D", {"u": u, "velas": k, "sentido": sen, "sl": 1.5, "tp": 2.5})
                          for u in (20, 25) for k in (5, 10) for sen in ("ambos", "largos")},
                         ["La versión antigua usaba el RSI de BTC como aproximación; esta usa el índice real.",
                          "Señal de mercado: la misma para las 32 monedas; el cupo de 4 deja entrar primero a las de más capitalización."]),
    "dvol_panico": d("Pánico en opciones — DVOL (1D)", "options_iv_skew_d1",
                     ["DVOL de BTC en Deribit (volatilidad implícita a 30 días, desde mar-2021), z-score de 60 días.",
                      "z ≥ z0 (pánico) → largo; con 'ambos', z ≤ −z0 (complacencia) → corto.",
                      "Stop 2 ATR, objetivo 3,5 ATR, salida a K días."],
                     simple(f_dvol, desde=60),
                     {f"1D z0={z} K={k} {sen}": ("1D", {"z0": z, "velas": k, "sentido": sen, "sl": 2.0, "tp": 3.5})
                      for z in (1.5, 2.0) for k in (5, 10) for sen in ("largos", "ambos")},
                     ["Señal de mercado para las 32 monedas. Entrenamiento más corto: desde mar-2021."]),
    "cot_real": d("COT real del CME — futuros de bitcoin (1D)", "cot_report_d1",
                  ["Informe COT de la CFTC (Traders in Financial Futures), futuros de bitcoin del CME desde abr-2018.",
                   "Posición neta / interés abierto → índice 0-100 de 52 semanas; se usa desde el sábado siguiente al informe.",
                   "'lev': contra los fondos apalancados (índice cruza ≤ u → largo, ≥ 100 − u → corto). 'am': a favor de los gestores de activos.",
                   "Stop 2 ATR, objetivo 3 ATR, salida a K días."],
                  simple(f_cot, desde=60),
                  {f"1D {q} u={u} K={k}": ("1D", {"quien": q, "u": u, "velas": k, "sl": 2.0, "tp": 3.0})
                   for q in ("lev", "am") for u in (10, 20) for k in (10, 20)},
                  ["La versión antigua llamaba 'COT' a un índice de la rentabilidad de 5 días; esta usa el informe real.",
                   "Señal de mercado para las 32 monedas."]),
    "silver_bullet": d("ICT Silver Bullet (15M)", "ict_silver_bullet_m15",
                       ["Velas de 15 m. En las horas 07, 14 y 18 UTC, hueco alcista de 3 velas (mínimo > máximo de hace 2) → largo al cierre.",
                        "Stop en el mínimo de hace 2 velas; objetivo a R × riesgo; salida a 16 velas (4 h). Corto simétrico."],
                       g_silver_bullet, {f"15M R={r}": ("15M", {"r": r}) for r in (1.5, 2.0, 3.0)},
                       ["Velas de 15 m de los futuros de Binance (data.binance.vision) desde oct-2020."]),
}


def main(claves):
    resumen = {}
    for k in claves:
        f = FAMILIAS[k]
        out = M.estudiar(f["titulo"], f["rejilla"], f["gen"])
        notas = [f"Origen: `estrategias/metodo_antiguo/{f['origen']}/` (método antiguo).", "Reglas fijadas antes de probar en `estrategias/BATERIA_3_2026_10.md`."] + f["notas"]
        M.escribir_carpeta(f"bateria_3/{k}", f["titulo"], f"Versión canónica (batería 3, {pd.Timestamp.now():%d-%m-%Y}).", f["reglas"], out, notas)
        M.guardar_resultado(f"b3_{k}", out)
        resumen[k] = out
        t = out["tramos"]
        print(f"  >> {k:<20} val {t['val']['r']:+8.1f} R ({t['val']['gana_al_azar']}/20) | test {t['test']['r']:+8.1f} R "
              f"({t['test']['gana_al_azar']}/20) | rejilla+ {out['vecinos_test_positivos_pct']}% | años {out['anios_train_positivos']} "
              f"=> {'APROBADA' if out['aprobada'] else 'no'}", flush=True)
    print("\nRESUMEN")
    for k, o in resumen.items():
        t = o["tramos"]
        print(f"  {k:<20} {o['elegido']:<34} val {t['val']['r']:+8.1f} R ({t['val']['gana_al_azar']}/20) | test {t['test']['r']:+8.1f} R "
              f"({t['test']['gana_al_azar']}/20) | rejilla+ {o['vecinos_test_positivos_pct']}% | años {o['anios_train_positivos']} "
              f"=> {'APROBADA' if o['aprobada'] else 'no'}")


if __name__ == "__main__":
    main(sys.argv[1:] or list(FAMILIAS))
