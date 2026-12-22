#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bateria de estrategias inventadas (estrategias/BATERIA_INVENTADAS_2026_10.md). Reglas fijadas el 7-oct-2026 antes
de ejecutar. Todo pasa por motor.py (mismo metodo y liston).

Uso: python scripts/auditoria/bateria/estrategias_inventadas.py [clave ...]   (sin claves: todas)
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
from motor import Salida, Senales  # noqa: E402

simple, a_vela, flujo, atr_n, previo_nan = B3.simple, B3.a_vela, B3.flujo, B3.atr_n, B3._previo_nan
UNIVERSO = M.ku.universo()
S2 = [(1.5, 3.0), (2.0, 4.0)]


def rej2(sltp=S2, velas=48, **ejes):
    """Rejilla en 4H y 1H (el marco tambien se elige con entrenamiento)."""
    return {**B3.rej("4H", sltp, velas, **ejes), **B3.rej("1H", sltp, velas, **ejes)}


def suma(x, n):
    return pd.Series(x).rolling(n).sum().to_numpy()


def rango_pct(x, n, minp=100):
    return pd.Series(x).rolling(n, min_periods=minp).rank(pct=True).to_numpy()


# ═══════════════════════ Indicadores poco usados ═══════════════════════

def vortex(h, l, c, n=14):
    _, tr = atr_n(h, l, c, n)
    vp = np.abs(h - previo_nan(l))
    vm = np.abs(l - previo_nan(h))
    return suma(vp, n) / suma(tr, n), suma(vm, n) / suma(tr, n)


def laguerre_rsi(c, g=0.5):
    n = len(c)
    out = np.full(n, np.nan)
    L0 = L1 = L2 = L3 = c[0]
    for i in range(n):
        p0, p1, p2 = L0, L1, L2
        L0 = (1 - g) * c[i] + g * L0
        L1 = -g * L0 + p0 + g * L1
        L2 = -g * L1 + p1 + g * L2
        L3 = -g * L2 + p2 + g * L3
        cu = max(L0 - L1, 0) + max(L1 - L2, 0) + max(L2 - L3, 0)
        cd = max(L1 - L0, 0) + max(L2 - L1, 0) + max(L3 - L2, 0)
        out[i] = cu / (cu + cd) if cu + cd > 0 else np.nan
    return out


def aroon_osc(h, l, n=25):
    from numpy.lib.stride_tricks import sliding_window_view
    hh, ll = np.full(len(h), np.nan), np.full(len(l), np.nan)
    if len(h) > n:
        # posicion del extremo dentro de la ventana de n+1 velas: n = vela actual -> aroon 100
        hh[n:] = np.argmax(sliding_window_view(h, n + 1), axis=1)
        ll[n:] = np.argmin(sliding_window_view(l, n + 1), axis=1)
    return 100 * hh / n - 100 * ll / n          # aroon up - aroon down


def cmf(h, l, c, v, n=20):
    mfm = np.where(h > l, ((c - l) - (h - c)) / np.where(h > l, h - l, 1), 0.0)
    return suma(mfm * v, n) / suma(v, n)


def mass_index(h, l, n=25):
    e1 = I.ema(h - l, 9)
    return suma(e1 / I.ema(e1, 9), n)


def kst(c):
    roc = lambda k: (c / I.previo(c, k) - 1) * 100
    k = I.sma(roc(10), 10) + 2 * I.sma(roc(15), 10) + 3 * I.sma(roc(20), 10) + 4 * I.sma(roc(30), 15)
    return k, I.sma(k, 9)


def trix(c, n=15):
    e = I.ema(I.ema(I.ema(np.log(c), n), n), n)
    return 10000 * np.diff(e, prepend=np.nan)


def ulcer(c, n=14):
    mx = I.rmax(c, n)
    return np.sqrt(pd.Series(((c - mx) / mx * 100) ** 2).rolling(n).mean().to_numpy())


def efi(c, v, n=13):
    return I.ema(np.diff(c, prepend=c[0]) * np.nan_to_num(v), n)


def stc(c, ciclo=10, f=23, s=50):
    m = I.ema(c, f) - I.ema(c, s)
    n = len(c)
    out = np.full(n, np.nan)
    f1 = pf = f2 = st = 50.0
    lo1, hi1 = pd.Series(m).rolling(ciclo).min().to_numpy(), pd.Series(m).rolling(ciclo).max().to_numpy()
    pfs = np.full(n, np.nan)
    for i in range(n):
        if np.isfinite(lo1[i]) and hi1[i] - lo1[i] > 0:
            f1 = (m[i] - lo1[i]) / (hi1[i] - lo1[i]) * 100
        pf = pf + 0.5 * (f1 - pf)
        pfs[i] = pf
        if i >= ciclo:
            w = pfs[i - ciclo + 1:i + 1]
            lo, hi = w.min(), w.max()
            if hi - lo > 0:
                f2 = (pf - lo) / (hi - lo) * 100
            st = st + 0.5 * (f2 - st)
            out[i] = st
    return out


def connors_rsi(c):
    racha = np.zeros(len(c))
    for i in range(1, len(c)):
        if c[i] > c[i - 1]:
            racha[i] = racha[i - 1] + 1 if racha[i - 1] > 0 else 1
        elif c[i] < c[i - 1]:
            racha[i] = racha[i - 1] - 1 if racha[i - 1] < 0 else -1
    r1 = c / I.previo(c) - 1
    pr = rango_pct(r1, 100, 100) * 100
    return (I.rsi(c, 3) + I.rsi(racha, 2) + pr) / 3


def klinger(h, l, c, v):
    hlc = (h + l + c) / 3
    dm = h - l
    n = len(c)
    vf = np.zeros(n)
    tend_p, cm, dm_p = 0, 0.0, dm[0]
    for i in range(1, n):
        tend = 1 if hlc[i] > hlc[i - 1] else -1
        cm = cm + dm[i] if tend == tend_p else dm_p + dm[i]
        vf[i] = (v[i] if np.isfinite(v[i]) else 0) * abs(2 * (dm[i] / cm) - 1) * tend * 100 if cm > 0 else 0
        tend_p, dm_p = tend, dm[i]
    ko = I.ema(vf, 34) - I.ema(vf, 55)
    return ko, I.ema(ko, 13)


def entropia_perm(c, n=48):
    a, b, d = previo_nan(c, 2), previo_nan(c, 1), c
    # 6 ordenes posibles de (a, b, d)
    pats = np.stack([(a <= b) & (b <= d), (a <= d) & (d < b), (d < a) & (a <= b),
                     (b < a) & (a <= d), (b <= d) & (d < a), (d < b) & (b < a)], axis=1).astype(float)
    cnt = pd.DataFrame(pats).rolling(n).sum().to_numpy()
    p = cnt / n
    with np.errstate(divide="ignore", invalid="ignore"):
        hent = -np.nansum(np.where(p > 0, p * np.log(p), 0.0), axis=1) / np.log(6)
    hent[: n + 2] = np.nan
    return hent


# ═══════════════════════ A. Mezclas ═══════════════════════

def f_vortex_laguerre(datos, s, df, o, h, l, c, atr, v, dt, p):
    vp, vm = vortex(h, l, c)
    lr = laguerre_rsi(c)
    return I.cruce_arriba(vp, vm) & (lr > 0.5), I.cruce_abajo(vp, vm) & (lr < 0.5)


def f_aroon_cmf(datos, s, df, o, h, l, c, atr, v, dt, p):
    ao, cf = aroon_osc(h, l), cmf(h, l, c, v)
    return I.cruce_arriba(ao, 50.0) & (cf > 0.05), I.cruce_abajo(ao, -50.0) & (cf < -0.05)


def f_mass_kst(datos, s, df, o, h, l, c, atr, v, dt, p):
    mi = mass_index(h, l)
    estuvo = pd.Series(mi > 27).rolling(25).max().fillna(0).to_numpy().astype(bool)
    bulto = I.cruce_abajo(mi, 26.5) & estuvo
    previa = c / I.previo(c, 25) - 1
    k, ks = kst(c)
    return bulto & (previa < 0) & (k > ks), bulto & (previa > 0) & (k < ks)


def f_trix_ulcer(datos, s, df, o, h, l, c, atr, v, dt, p):
    t, u = trix(c), ulcer(c)
    calma = u < pd.Series(u).rolling(200).median().to_numpy()
    return I.cruce_arriba(t, 0.0) & calma, I.cruce_abajo(t, 0.0) & calma


def f_efi_stc(datos, s, df, o, h, l, c, atr, v, dt, p):
    st, ef = stc(c), efi(c, v)
    return I.cruce_arriba(st, 25.0) & (ef > 0), I.cruce_abajo(st, 75.0) & (ef < 0)


def f_connors_klinger(datos, s, df, o, h, l, c, atr, v, dt, p):
    cr = connors_rsi(c)
    ko, ks = klinger(h, l, c, v)
    return (cr < 10) & (ko > ks), (cr > 90) & (ko < ks), cr > 70, cr < 30


# ═══════════════════════ B. Ideas propias ═══════════════════════

def f_entropia(datos, s, df, o, h, l, c, atr, v, dt, p):
    hp = entropia_perm(c)
    ordenado = rango_pct(hp, 500, 200) <= 0.10
    return ordenado & (c > I.previo(I.rmax(h, 20))), ordenado & (c < I.previo(I.rmin(l, 20)))


def _atr_pct_marco(serie, regla, n_rango):
    g = serie.resample(regla).agg({"h": "max", "l": "min", "c": "last"}).dropna()
    hh, ll, cc = g["h"].to_numpy(), g["l"].to_numpy(), g["c"].to_numpy()
    a, _ = atr_n(hh, ll, cc, 14)
    return g.index, rango_pct(a / cc, n_rango, 100)


def f_triple_compresion(datos, s, df, o, h, l, c, atr, v, dt, p):
    serie = pd.DataFrame({"h": h, "l": l, "c": c}, index=pd.DatetimeIndex(dt))
    r1 = rango_pct(atr / c, 500, 100)
    i4, r4 = _atr_pct_marco(serie, "4h", 500)
    i1d, rd = _atr_pct_marco(serie, "1D", 250)
    r4v = a_vela(dt, i4 + pd.Timedelta(hours=4), r4, 1)
    rdv = a_vela(dt, i1d + pd.Timedelta(days=1), rd, 1)
    q = p["q"]
    comp = (I.previo(r1) <= q) & (r4v <= q) & (rdv <= q)
    return comp & (c > I.previo(I.rmax(h, 24))), comp & (c < I.previo(I.rmin(l, 24)))


_BTC = {}


def btc_1h(datos):
    if "x" not in _BTC:
        f = flujo(datos, "BTC", "cvd")
        b = datos.df["BTC"]
        c = b["close"].to_numpy(float)
        _BTC["x"] = pd.DataFrame({"ratio": (f["taker_buy_base"] / f["volume"].replace(0, np.nan)).to_numpy(float),
                                  "ret": c / I.previo(c) - 1, "logret": np.log(c / I.previo(c))}, index=b["dt"])
    return _BTC["x"]


def f_contagio(datos, s, df, o, h, l, c, atr, v, dt, p):
    if s == "BTC":
        return None
    b = btc_1h(datos).reindex(dt)
    br, bratio = b["ret"].to_numpy(), b["ratio"].to_numpy()
    ar = c / I.previo(c) - 1
    largo = (bratio > p["th"]) & (br > 0) & (ar < 0.3 * br)
    corto = (bratio < 1 - p["th"]) & (br < 0) & (ar > 0.3 * br)
    return largo, corto


def f_desacople(datos, s, df, o, h, l, c, atr, v, dt, p):
    if s == "BTC":
        return None
    b = pd.Series(btc_1h(datos).reindex(dt)["logret"].to_numpy())
    a = pd.Series(np.log(c / I.previo(c)))
    corr = a.rolling(72).corr(b)
    beta = a.rolling(72).cov(b) / b.rolling(72).var()
    resid = a - beta.shift(1) * b                   # beta conocida antes de la vela
    z = resid.rolling(24).sum() / (resid.rolling(72).std() * np.sqrt(24))
    cond_l = ((corr < 0.3) & (z > 2)).to_numpy()
    cond_s = ((corr < 0.3) & (z < -2)).to_numpy()
    return I.primera(cond_l), I.primera(cond_s)


def f_absorcion(datos, s, df, o, h, l, c, atr, v, dt, p):
    lw = np.minimum(o, c) - l
    uw = h - np.maximum(o, c)
    w = suma((lw - uw) / atr, 20)
    lateral = (I.rmax(h, 20) - I.rmin(l, 20)) < 4 * atr
    lat_p, w_p = I.previo(lateral.astype(float)) > 0.5, I.previo(w)
    return lat_p & (w_p > p["w0"]) & (c > I.previo(I.rmax(h, 20))), lat_p & (w_p < -p["w0"]) & (c < I.previo(I.rmin(l, 20)))


# ═══════════════════════ C. Rankings semanales ═══════════════════════

def _por_dia_1h(fn):
    """Calcula con velas de 1 h una serie diaria por moneda (valor conocido al cierre del dia)."""
    d1 = M.Datos.de("1H")
    out = {}
    for s, df in d1.df.items():
        out[s] = fn(df)
    return out


_CACHE_DIA = {}


def score_asimetria(p):
    if "asim" not in _CACHE_DIA:
        def fn(df):
            r = np.log(df["close"] / df["close"].shift(1))
            sk = r.rolling(24 * 7, min_periods=24 * 5).skew()
            return pd.Series(sk.to_numpy(), index=df["dt"]).resample("1D").last()
        _CACHE_DIA["asim"] = _por_dia_1h(fn)
    return _CACHE_DIA["asim"]


def score_asiatico(p):
    if "asia" not in _CACHE_DIA:
        def fn(df):
            x = df.set_index("dt")
            r = np.log(x["close"] / x["close"].shift(1))
            asia = r[(r.index.hour >= 0) & (r.index.hour < 8)].resample("1D").sum()
            return asia.rolling(20, min_periods=15).sum()
        _CACHE_DIA["asia"] = _por_dia_1h(fn)
    return _CACHE_DIA["asia"]


def ranking(score_fn, sentido_fijo=None):
    """score_fn(datos_1d, s, p) -> array alineado con las velas diarias de s (o dict sym->Serie diaria por fecha)."""
    def gen(datos, p):
        sentido = p.get("sentido", sentido_fijo)
        panel = {}
        for s, df in datos.df.items():
            sc = score_fn(datos, s, p)
            if sc is None:
                continue
            panel[s] = pd.Series(sc, index=df["dt"])
        tabla = pd.DataFrame(panel)
        sen = Senales()
        lunes = tabla.index[tabla.index.dayofweek == 0]
        for t in lunes:
            fila = tabla.loc[t].dropna()
            if len(fila) < 10:
                continue
            orden = fila.sort_values(ascending=(sentido < 0)).index.tolist()   # primero las que se compran
            for rango, (s, d) in enumerate([(x, 1) for x in orden[:2]] + [(x, -1) for x in orden[-2:]]):
                df = datos.df[s]
                i = datos.pos[s].get(t)
                if i is None or i < 60:
                    continue
                atr = datos.arr[s][3]
                if np.isfinite(atr[i]) and atr[i] > 0:
                    sen.add(df, s, i, d, datos.arr[s][2][i], p["sl"] * atr[i], 10 - rango)
        return sen, Salida(objetivo_r=None, velas=7)
    return gen


def sc_loteria(datos, s, p):
    c = datos.arr[s][2]
    r = c / I.previo(c) - 1
    return pd.Series(r).rolling(p["L"], min_periods=p["L"]).max().to_numpy()


def sc_amihud(datos, s, p):
    df = datos.df[s]
    c = datos.arr[s][2]
    il = np.abs(c / I.previo(c) - 1) / (c * df["volume"].to_numpy(float)).clip(min=1)
    il = pd.Series(il)
    return (il.rolling(7).mean() / il.rolling(60).mean()).to_numpy()


def _desde_dia(cache):
    def fn(datos, s, p):
        if s not in cache(p):
            return None
        ser = cache(p)[s]
        # el valor del dia D se conoce al cierre de D: se usa en la vela diaria D (entrada al cierre)
        return ser.reindex(datos.df[s]["dt"]).to_numpy()
    return fn


# ═══════════════════════ Catalogo ═══════════════════════

def d(titulo, reglas, gen, rejilla, notas=()):
    return dict(titulo=titulo, reglas=reglas, gen=gen, rejilla=rejilla, notas=list(notas))


SL_RANK = [2.5, 4.0]

FAMILIAS = {
    "vortex_laguerre": d("Vortex + RSI de Laguerre", ["VI+ cruza VI− (Vortex 14) con RSI de Laguerre (γ 0,5) > 0,5 → largo; simétrico.",
                                                       "Stop SL × ATR, objetivo TP × ATR, salida a 48 velas."], simple(f_vortex_laguerre), rej2()),
    "aroon_cmf": d("Aroon + Chaikin Money Flow", ["Oscilador Aroon(25) cruza +50 con CMF(20) > 0,05 → largo; simétrico.",
                                                  "Stop SL × ATR, objetivo TP × ATR, salida a 48 velas."], simple(f_aroon_cmf), rej2()),
    "mass_kst": d("Bulto del Mass Index + KST", ["Mass Index(25) supera 27 y vuelve bajo 26,5 (en 25 velas): giro contra la tendencia de 25 velas con KST a favor.",
                                                 "Stop SL × ATR, objetivo TP × ATR, salida a 24 velas."], simple(f_mass_kst), rej2(velas=24)),
    "trix_ulcer": d("TRIX + Ulcer Index", ["TRIX(15) cruza 0 con el Ulcer Index(14) bajo su mediana de 200 velas.",
                                           "Stop SL × ATR, objetivo TP × ATR, salida a 48 velas."], simple(f_trix_ulcer), rej2()),
    "efi_stc": d("Schaff Trend Cycle + Elder Force Index", ["STC(10, 23, 50) cruza al alza 25 con EFI(13) > 0 → largo; cruza a la baja 75 con EFI < 0 → corto.",
                                                            "Stop SL × ATR, objetivo TP × ATR, salida a 48 velas."], simple(f_efi_stc), rej2()),
    "connors_klinger": d("Connors RSI + Klinger", ["Connors RSI < 10 con Klinger sobre su señal → largo; > 90 con Klinger debajo → corto.",
                                                   "Sale cuando el Connors RSI cruza 70 (30); stop SL × ATR; salida a 24 velas."],
                         simple(f_connors_klinger), rej2(sltp=[(1.5, None), (2.5, None)], velas=24)),
    "entropia_permutacion": d("Entropía de permutación + ruptura", ["Entropía de permutación (orden 3, 48 velas) en su percentil ≤ 10 % de 500 velas y ruptura de 20 velas → a favor.",
                                                                    "Stop SL × ATR, objetivo TP × ATR, salida a 48 velas."], simple(f_entropia), rej2()),
    "triple_compresion": d("Triple compresión 1H + 4H + diario", ["ATR % en percentil ≤ q a la vez en 1 h, 4 h y diario (marcos cerrados) y ruptura de 24 h → a favor.",
                                                                  "Stop SL × ATR, objetivo TP × ATR, salida a 48 velas."],
                           simple(f_triple_compresion), B3.rej("1H", S2, 48, q=[0.2, 0.3])),
    "contagio_flujo_btc": d("Contagio del flujo comprador de BTC", ["Compras agresoras de BTC > th en la última hora con BTC al alza y la alt subiendo < 30 % de BTC → largo en la alt; simétrico.",
                                                                    "Stop 1,5 ATR, sin objetivo, salida a K velas."],
                            simple(f_contagio), {f"1H th={th} K={k}": ("1H", {"th": th, "velas": k, "sl": 1.5, "tp": None}) for th in (0.55, 0.58) for k in (4, 12)}),
    "desacople_btc": d("Desacople de BTC (momentum del residuo)", ["Correlación de 72 h con BTC < 0,3 y z del residuo de 24 h > 2 → a favor del residuo (primera vela).",
                                                                   "Stop 2 ATR, objetivo opcional 4 ATR, salida a K velas."],
                       simple(f_desacople), {f"1H K={k} TP{tp or '-'}": ("1H", {"velas": k, "sl": 2.0, "tp": tp}) for k in (24, 48) for tp in (None, 4.0)}),
    "absorcion_mechas": d("Absorción por mechas en lateral", ["Rango de 20 velas < 4 ATR y suma de (mecha inferior − superior)/ATR > w0 → largo al romper el máximo de 20; simétrico.",
                                                              "Stop SL × ATR, objetivo TP × ATR, salida a 48 velas."], simple(f_absorcion), B3.rej("4H", S2, 48, w0=[3, 5])),
    "loteria_max": d("Efecto lotería (MAX) — ranking semanal", ["Cada lunes: largo en las 2 con menor subida diaria máxima de L días, corto en las 2 con mayor.",
                                                                "Stop SL × ATR diario, salida a 7 días."],
                     ranking(sc_loteria, sentido_fijo=-1), {f"1D L={L} SL{sl}": ("1D", {"L": L, "sl": sl}) for L in (30, 60) for sl in SL_RANK}),
    "asimetria": d("Asimetría de retornos — ranking semanal", ["Cada lunes: largo en las 2 con asimetría de 1 h (7 días) más negativa, corto en las 2 más positiva.",
                                                               "Stop SL × ATR diario, salida a 7 días."],
                   ranking(_desde_dia(score_asimetria), sentido_fijo=-1), {f"1D SL{sl}": ("1D", {"sl": sl}) for sl in SL_RANK}),
    "iliquidez_amihud": d("Choque de iliquidez de Amihud — ranking semanal", ["Cada lunes: Amihud 7 días / 60 días; sentido +1 compra las que más se secan, −1 al revés.",
                                                                              "Stop SL × ATR diario, salida a 7 días."],
                          ranking(sc_amihud), {f"1D sentido={sd} SL{sl}": ("1D", {"sentido": sd, "sl": sl}) for sd in (1, -1) for sl in SL_RANK}),
    "momento_asiatico": d("Momentum de la sesión asiática — ranking semanal", ["Cada lunes: largo en las 2 con mejor suma de retornos 00-08 UTC de 20 días, corto en las 2 peores.",
                                                                               "Stop SL × ATR diario, salida a 7 días."],
                          ranking(_desde_dia(score_asiatico), sentido_fijo=1), {f"1D SL{sl}": ("1D", {"sl": sl}) for sl in SL_RANK}),
}


def main(claves):
    resumen = {}
    for k in claves:
        f = FAMILIAS[k]
        out = M.estudiar(f["titulo"], f["rejilla"], f["gen"])
        notas = ["Estrategia inventada (no existe en el catálogo). Reglas fijadas antes de probar en `estrategias/BATERIA_INVENTADAS_2026_10.md`."] + f["notas"]
        M.escribir_carpeta(f"inventadas/{k}", f["titulo"], f"Estrategia inventada (batería del {pd.Timestamp.now():%d-%m-%Y}).", f["reglas"], out, notas)
        M.guardar_resultado(f"inv_{k}", out)
        resumen[k] = out
        t = out["tramos"]
        print(f"  >> {k:<22} {out['elegido']:<28} val {t['val']['r']:+8.1f} R ({t['val']['gana_al_azar']}/20) | test {t['test']['r']:+8.1f} R "
              f"({t['test']['gana_al_azar']}/20) | rejilla+ {out['vecinos_test_positivos_pct']}% | años {out['anios_train_positivos']} "
              f"=> {'APROBADA' if out['aprobada'] else 'no'}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or list(FAMILIAS))
