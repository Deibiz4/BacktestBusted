#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor de la investigación original (dic-2026). Un activo cada vez (primero Solana), una posición a la vez.

Reglas fijas (ver DECISIONES.md):
  - Datos de Binance: 1 h desde ago-2020 y 15 m desde oct-2020. Otros marcos se construyen a partir de esos.
  - Tramos por fecha: 60 % entrenamiento | 20 % validación | 20 % test final (no se mira hasta el final).
    En Solana: train < 2024-03-27 <= val < 2025-06-11 <= test.
  - Entrada a la APERTURA de la vela siguiente a la señal (no al cierre de la vela de señal).
  - Costes: 0,05 % de comisión + 0,02 % de deslizamiento por lado; funding 0,01 % cada 8 h en contra.
  - Stop y objetivo dentro de la vela; si una vela toca los dos, cuenta el stop (lo peor).
  - 1 R = distancia al stop en la entrada. Las estrategias sin stop usan 1 R = 1 ATR de la entrada (solo para medir).
  - El drawdown en % supone un 1 % de la cuenta arriesgado por operación (DD % = DD en R).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

DATOS = Path(__file__).resolve().parents[1] / "scratch"
TRAIN_FIN, VAL_FIN = pd.Timestamp("2024-03-27"), pd.Timestamp("2025-06-11")
FEE, SLIP = 0.0005, 0.0002
COSTE_LADO = FEE + SLIP
FUNDING_H = 0.0001 / 8


# ═══════════════════════════════ datos ═══════════════════════════════

_cache = {}


def cargar(sym="SOL", marco="1h") -> pd.DataFrame:
    """Velas OHLCV indexadas por fecha (apertura de la vela). marco: '15m', '1h' o cualquier múltiplo ('2h','3h','45min','1d'...)."""
    clave = (sym, marco)
    if clave in _cache:
        return _cache[clave]
    if marco == "15m" or marco.endswith("min"):
        base = _leer(DATOS / "data_15m" / f"{sym}_15m.csv")
    else:
        base = _leer(DATOS / "data_1h" / f"{sym}_1h.csv")
    if marco not in ("15m", "1h"):
        base = base.resample(marco, origin="epoch").agg(
            {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    _cache[clave] = base
    return base


def _leer(p: Path) -> pd.DataFrame:
    d = pd.read_csv(p)
    d.index = pd.to_datetime(d.pop("timestamp"), unit="ms")
    d = d[~d.index.duplicated()].sort_index()
    return d[["open", "high", "low", "close", "volume"]].astype(float)


def tramo_de(t) -> str:
    return "train" if t < TRAIN_FIN else ("val" if t < VAL_FIN else "test")


# ═══════════════════════════════ indicadores básicos ═══════════════════════════════

def atr(d: pd.DataFrame, n=14) -> pd.Series:
    c1 = d["close"].shift(1)
    tr = pd.concat([d["high"] - d["low"], (d["high"] - c1).abs(), (d["low"] - c1).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def ema(x, n):
    return x.ewm(span=n, adjust=False).mean()


def sma(x, n):
    return x.rolling(n).mean()


def rsi(c, n=14):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def adx(d, n=14):
    h, l, c = d["high"], d["low"], d["close"]
    up, dn = h.diff(), -l.diff()
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    a = atr(d, n)
    pdi = 100 * pd.Series(pdm, d.index).ewm(alpha=1 / n, adjust=False).mean() / a
    mdi = 100 * pd.Series(mdm, d.index).ewm(alpha=1 / n, adjust=False).mean() / a
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return dx.ewm(alpha=1 / n, adjust=False).mean()


def eficiencia(c, n=20):
    """Ratio de eficiencia de Kaufman: |cambio neto| / suma de |cambios|."""
    return (c - c.shift(n)).abs() / c.diff().abs().rolling(n).sum()


# ═══════════════════════════════ simulación ═══════════════════════════════

@dataclass
class Reglas:
    sl_atr: Optional[float] = 2.0        # stop en ATR (None = sin stop)
    tp_atr: Optional[float] = None       # objetivo en ATR
    max_velas: Optional[int] = None      # salida por tiempo (al cierre de la vela i+K)
    trail_atr: Optional[float] = None    # trailing stop en ATR desde el extremo favorable (al cierre de cada vela)
    salida_senal: bool = False           # sale al cierre si la señal de salida (array `salida`) lo indica o si la señal cambia de lado
    atr_n: int = 14
    parcial_r: Optional[float] = None    # cierra la mitad en +X R (intravela); el resto sigue
    trail_arr: Optional[np.ndarray] = None  # trailing en ATR distinto por vela de señal (sustituye a trail_atr)


def simular(d: pd.DataFrame, senal: np.ndarray, reglas: Reglas, salida: Optional[np.ndarray] = None,
            horas_vela: float = 1.0, salida_lado: Optional[np.ndarray] = None, coste_lado: float = COSTE_LADO,
            incluir_abiertas: bool = False) -> pd.DataFrame:
    """senal[i] = +1/-1 al cierre de la vela i (0 = nada). Entra a la apertura de i+1. Una posición a la vez.
    salida[i] = True para cerrar al cierre de la vela i (si reglas.salida_senal).
    Devuelve una fila por operación con R neto, R bruto, MFE/MAE en R, motivo y fechas."""
    o, h, l, c = (d[k].to_numpy() for k in ("open", "high", "low", "close"))
    a = atr(d, reglas.atr_n).to_numpy()
    idx = d.index
    n = len(d)
    out = []
    i = 0
    senal = np.asarray(senal)
    while i < n - 2:
        s = senal[i]
        if s == 0 or not np.isfinite(a[i]) or a[i] <= 0:
            i += 1
            continue
        e_i = i + 1
        e = o[e_i]
        riesgo = (reglas.sl_atr or 1.0) * a[i]
        sl = e - s * reglas.sl_atr * a[i] if reglas.sl_atr else None
        tp = e + s * reglas.tp_atr * a[i] if reglas.tp_atr else None
        mejor, peor = e, e
        motivo, px, j = "fin", c[n - 1], n - 1
        trail = reglas.trail_arr[i] if reglas.trail_arr is not None else reglas.trail_atr
        parcial_px = None
        obj_parcial = e + s * reglas.parcial_r * riesgo if reglas.parcial_r else None
        for j in range(e_i, n):
            hi, lo = h[j], l[j]
            if sl is not None and ((s > 0 and lo <= sl) or (s < 0 and hi >= sl)):
                px = min(o[j], sl) if s > 0 else max(o[j], sl)      # hueco: sale a la apertura si es peor
                motivo = "stop"
                mejor = max(mejor, hi) if s > 0 else min(mejor, lo)
                peor = min(peor, lo) if s > 0 else max(peor, hi)
                break
            if obj_parcial is not None and parcial_px is None and ((s > 0 and hi >= obj_parcial) or (s < 0 and lo <= obj_parcial)):
                parcial_px = max(o[j], obj_parcial) if s > 0 else min(o[j], obj_parcial)
                if sl is not None and ((s > 0 and sl < e) or (s < 0 and sl > e)):
                    sl = e                                   # el resto, a break-even
            if tp is not None and ((s > 0 and hi >= tp) or (s < 0 and lo <= tp)):
                px = max(o[j], tp) if s > 0 else min(o[j], tp)
                motivo = "objetivo"
                mejor = max(mejor, hi) if s > 0 else min(mejor, lo)
                peor = min(peor, lo) if s > 0 else max(peor, hi)
                break
            mejor = max(mejor, hi) if s > 0 else min(mejor, lo)
            peor = min(peor, lo) if s > 0 else max(peor, hi)
            if trail and np.isfinite(a[j]):
                nuevo = mejor - s * trail * a[j]
                if sl is None or (s > 0 and nuevo > sl) or (s < 0 and nuevo < sl):
                    sl = nuevo
            if reglas.salida_senal and ((salida is not None and salida[j]) or senal[j] == -s
                                        or (salida_lado is not None and salida_lado[j] == -s)):
                px, motivo = c[j], "senal"
                break
            if reglas.max_velas and j - e_i + 1 >= reglas.max_velas:
                px, motivo = c[j], "tiempo"
                break
        if motivo == "fin" and not incluir_abiertas:
            break                                     # sigue abierta al acabar los datos: no cuenta (fallo hallado el 14-dic)
        velas = j - e_i + 1
        if parcial_px is not None:
            px = 0.5 * px + 0.5 * parcial_px
        bruto = s * (px - e) / riesgo
        coste = (coste_lado * (e + px) + FUNDING_H * horas_vela * velas * e) / riesgo
        out.append((idx[i], idx[j], s, e, px, bruto, bruto - coste, s * (mejor - e) / riesgo,
                    s * (peor - e) / riesgo, motivo, velas, riesgo / e))
        i = j + 1 if j > i else i + 1
    return pd.DataFrame(out, columns=["t", "t_fin", "lado", "entrada", "salida", "r_bruto", "r", "mfe", "mae",
                                      "motivo", "velas", "riesgo_pct"])


# ═══════════════════════════════ métricas ═══════════════════════════════

def metricas(ops: pd.DataFrame) -> dict:
    if ops is None or len(ops) == 0:
        return dict(n=0, r_op=0.0, r=0.0, pf=0.0, wr=0.0, dd=0.0, bruto_op=0.0)
    r = ops["r"].to_numpy()
    g, p = r[r > 0].sum(), -r[r < 0].sum()
    eq = np.cumsum(r)
    dd = float((np.maximum.accumulate(np.concatenate([[0], eq]))[1:] - eq).max())
    return dict(n=len(r), r_op=round(float(r.mean()), 4), r=round(float(r.sum()), 1), pf=round(g / p, 2) if p > 0 else 99.0,
                wr=round(float((r > 0).mean() * 100), 1), dd=round(dd, 1), bruto_op=round(float(ops["r_bruto"].mean()), 4))


def por_tramo(ops: pd.DataFrame, incluir_test=False) -> dict:
    tr = ops["t"].map(tramo_de) if len(ops) else pd.Series(dtype=str)
    out = {k: metricas(ops[tr == k]) for k in ("train", "val")}
    if incluir_test:
        out["test"] = metricas(ops[tr == "test"])
    return out


def azar(d: pd.DataFrame, senal: np.ndarray, reglas: Reglas, semillas=20, salida=None, horas_vela=1.0, tramo="val",
         salida_lado=None, coste_lado=COSTE_LADO) -> list:
    """Control: las mismas señales (número y lados) movidas a velas al azar DEL MISMO TRAMO. Devuelve R/op de cada semilla."""
    tr = np.array([tramo_de(t) for t in d.index])
    pos = np.where((senal != 0) & (tr == tramo))[0]
    candidatas = np.where(tr == tramo)[0][:-2]
    res = []
    for k in range(semillas):
        rng = np.random.default_rng(1000 + k)
        s2 = np.zeros(len(d))
        elegidas = rng.choice(candidatas, size=len(pos), replace=False) if len(pos) <= len(candidatas) else candidatas
        s2[np.sort(elegidas)] = rng.permutation(senal[pos])
        ops = simular(d, s2, reglas, salida=salida, horas_vela=horas_vela, salida_lado=salida_lado, coste_lado=coste_lado)
        ops = ops[ops["t"].map(tramo_de) == tramo]
        res.append(float(ops["r"].mean()) if len(ops) else 0.0)
    return res
