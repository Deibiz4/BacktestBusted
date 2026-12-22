#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Datos no usados hasta ahora, alineados SIN mirar al futuro: cada serie se devuelve indexada por el momento en que
el dato ya se conoce (no por el periodo al que se refiere).
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

import motor_sol as M

D = M.DATOS


@lru_cache(None)
def funding(sym="SOL") -> pd.Series:
    """Tipo de funding liquidado, indexado por la hora de liquidación (00/08/16 UTC): se conoce en ese momento."""
    f = pd.read_csv(D / "data_funding_rate" / f"{sym}USDT_funding.csv")
    t = pd.to_datetime(f["fundingTime"], unit="ms").dt.floor("h")
    return pd.Series(f["fundingRate"].to_numpy(), t).groupby(level=0).last().sort_index()


@lru_cache(None)
def metricas(sym="SOL") -> pd.DataFrame:
    """Métricas diarias de Binance (posicionamiento, taker, OI). Resumen del día 'dia' → se conoce al acabar el día:
    se indexan en dia + 1 día (00:00 UTC del día siguiente)."""
    m = pd.read_csv(D / "data_binance_metrics" / f"{sym}.csv")
    m.index = pd.to_datetime(m["dia"]) + pd.Timedelta("1D")
    return m.drop(columns=["coin", "simbolo", "dia"]).astype(float).sort_index()


@lru_cache(None)
def taker(sym="SOL") -> pd.DataFrame:
    """Velas de 1 h de futuros con volumen comprador agresor. Índice = apertura de la vela (se conoce al cierre)."""
    c = pd.read_csv(D / "data_1h_futures_cvd" / f"{sym}USDT_1h_cvd.csv")
    c.index = pd.to_datetime(c.pop("timestamp"), unit="ms")
    c = c[~c.index.duplicated()].sort_index()
    c["delta"] = 2 * c["taker_buy_base"] - c["volume"]
    return c


@lru_cache(None)
def diario_externo(nombre) -> pd.Series:
    """Cierre diario de data_externos (dvol_btc, dvol_eth) o fear_greed. Se conoce al final de ese día UTC → +1 día."""
    p = D / "data_externos" / f"{nombre}.csv"
    x = pd.read_csv(p)
    col = "close" if "close" in x.columns else x.columns[-1]
    return pd.Series(x[col].astype(float).to_numpy(), pd.to_datetime(x["dt"]) + pd.Timedelta("1D")).sort_index()


@lru_cache(None)
def bolsa(tic) -> pd.Series:
    """Cierre diario de Yahoo (SPY, XLK...). El cierre de EE. UU. es ~20-21 UTC; se indexa a las 22:00 UTC de ese día."""
    x = pd.read_csv(D / "data_diario_yf" / f"{tic}.csv")
    return pd.Series(x["close"].astype(float).to_numpy(), pd.to_datetime(x["dt"]) + pd.Timedelta("22h")).sort_index()


@lru_cache(None)
def vix_curva() -> pd.Series:
    """Cociente front/segundo mes de los futuros del VIX (settle). > 1 = backwardation (miedo). Indexado a las 22:00 UTC."""
    filas = []
    for p in sorted((D / "data_vx").glob("VX_*.csv")):
        vto = pd.Timestamp(p.stem[3:])
        try:
            x = pd.read_csv(p, usecols=["Trade Date", "Settle"])
        except Exception:
            continue
        x["dt"] = pd.to_datetime(x["Trade Date"], format="mixed", errors="coerce")
        x = x[(x["Settle"] > 0) & x["dt"].notna()]
        filas.append(pd.DataFrame({"dt": x["dt"], "vto": vto, "settle": x["Settle"].astype(float)}))
    t = pd.concat(filas)
    t = t[t["vto"] > t["dt"]].sort_values(["dt", "vto"]).drop_duplicates(["dt", "vto"]).reset_index(drop=True)
    t["k"] = t.groupby("dt").cumcount()
    f = t[t["k"] == 0].set_index("dt")["settle"]
    s = t[t["k"] == 1].set_index("dt")["settle"]
    r = (f / s.reindex(f.index)).dropna()
    r.index = r.index + pd.Timedelta("22h")
    return r.sort_index()


def alinear(serie: pd.Series, idx: pd.DatetimeIndex, retraso="0h") -> pd.Series:
    """Último valor conocido en cada vela del índice, tomando el momento de DECISIÓN = cierre de la vela.
    idx son aperturas; la decisión de la vela i se toma en idx[i] + duración. Se pasa la duración como retraso."""
    t_dec = idx + pd.Timedelta(retraso)
    s = serie.sort_index()
    pos = s.index.searchsorted(t_dec, side="right") - 1
    v = np.where(pos >= 0, s.to_numpy()[np.clip(pos, 0, None)], np.nan)
    return pd.Series(v, idx)


def alinear_vela(serie: pd.Series, idx: pd.DatetimeIndex, retraso: str, dur_serie: str) -> pd.Series:
    """Como alinear, pero para series calculadas sobre velas indexadas por su APERTURA (se conocen al cierre):
    se desplaza su índice la duración de su vela antes de alinear. (Fallo hallado el 14-dic: sin esto se colaba la
    vela que empieza justo en el momento de decidir.)"""
    s = serie.copy()
    s.index = s.index + pd.Timedelta(dur_serie)
    return alinear(s, idx, retraso)
