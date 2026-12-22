#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit_forex_all_pairs_deep.py — Auditoría Profunda Multidivisa en Forex (9 Pares)
================================================================================
Investiga por qué fallan ciertas divisas y qué familias cuantitativas generan
edge real y constante sobre:
  EURUSD, GBPUSD, USDJPY, USDCHF, AUDUSD, NZDUSD, USDCAD, EURJPY, GBPJPY

Familias testeadas:
  1. MEAN_REVERSION_BB_RSI (Bollinger Bands + RSI sobrecompra/sobreventa)
  2. ASIAN_SWEEP_FAKEOUT   (Trampa de liquidez asiática / Fade en lugar de breakout)
  3. TREND_PULLBACK_EMA    (Retroceso a la EMA en tendencia macro D1)
  4. MOMENTUM_REGIME_ADX   (Ruptura filtrada por régimen tendencial ADX>25)
"""
from pathlib import Path
import numpy as np
import pandas as pd
import warnings

warnings.filterwarnings('ignore')

ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = ROOT / "scratch" / "data_forex_h1"
OOS_CUTOFF = pd.Timestamp("2025-09-18 00:00:00", tz="UTC")

PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "USDCHF", "AUDUSD", "NZDUSD", "USDCAD", "EURJPY", "GBPJPY"]

SPREADS = {
    "EURUSD": 0.00010, "GBPUSD": 0.00014, "USDJPY": 0.012,
    "USDCHF": 0.00015, "AUDUSD": 0.00012, "NZDUSD": 0.00015,
    "USDCAD": 0.00014, "EURJPY": 0.015,   "GBPJPY": 0.020,
}

def load_data(pair):
    path = DATA_DIR / f"{pair}_h1.csv"
    if not path.exists():
        return None, None, None
    try:
        df = pd.read_csv(path, index_col=0)
        # Si la primera fila es texto no parseable (como 'Ticker'), saltar filas
        if df.index[0] in ('Ticker', 'Datetime'):
            df = pd.read_csv(path, skiprows=[1, 2], index_col=0)
        df.index = pd.to_datetime(df.index, utc=True)
    except Exception:
        df = pd.read_csv(path, skiprows=[1, 2], index_col=0)
        df.index = pd.to_datetime(df.index, utc=True)

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df[["Open", "High", "Low", "Close"]].dropna().sort_index()
    # Asegurar tipos float
    for c in ["Open", "High", "Low", "Close"]:
        df[c] = pd.to_numeric(df[c], errors='coerce')
    df = df.dropna()
    
    h4 = df.resample("4h", closed="left", label="left").agg({
        "Open": "first", "High": "max", "Low": "min", "Close": "last"
    }).dropna()
    
    d1 = df.resample("1D", closed="left", label="left").agg({
        "Open": "first", "High": "max", "Low": "min", "Close": "last"
    }).dropna()
    
    return df, h4, d1

def calc_atr(df, period=14):
    h, l, c = df["High"], df["Low"], df["Close"]
    tr = pd.concat([h - l, (h - c.shift(1)).abs(), (l - c.shift(1)).abs()], axis=1).max(axis=1)
    return tr.rolling(period).mean()

def simulate_trades(df, signals, symbol, sl_atr_mult=1.5, tp_atr_mult=2.5, max_bars=30):
    spread = SPREADS.get(symbol, 0.00012)
    trades = []
    in_trade = False
    trade = {}

    atr_series = calc_atr(df, 14)
    opens = df["Open"].values
    highs = df["High"].values
    lows = df["Low"].values
    closes = df["Close"].values
    times = df.index

    long_sigs = signals["long_sig"].values
    short_sigs = signals["short_sig"].values
    atr_vals = atr_series.values

    n = len(df)
    for i in range(1, n - 1):
        if in_trade:
            trade["bars_held"] += 1
            cur_high = highs[i]
            cur_low = lows[i]
            cur_time = times[i]

            if trade["direction"] == "LONG":
                if cur_low <= trade["sl"]:
                    trade["exit_time"] = cur_time
                    trade["pnl_r"] = -1.0
                    trades.append(trade)
                    in_trade = False
                    continue
                elif cur_high >= trade["tp"]:
                    trade["exit_time"] = cur_time
                    trade["pnl_r"] = tp_atr_mult / sl_atr_mult
                    trades.append(trade)
                    in_trade = False
                    continue
            else:
                if cur_high >= trade["sl"]:
                    trade["exit_time"] = cur_time
                    trade["pnl_r"] = -1.0
                    trades.append(trade)
                    in_trade = False
                    continue
                elif cur_low <= trade["tp"]:
                    trade["exit_time"] = cur_time
                    trade["pnl_r"] = tp_atr_mult / sl_atr_mult
                    trades.append(trade)
                    in_trade = False
                    continue

            if max_bars and trade["bars_held"] >= max_bars:
                exit_px = closes[i]
                if trade["direction"] == "LONG":
                    r_pnl = (exit_px - trade["entry_price"]) / trade["risk_dist"]
                else:
                    r_pnl = (trade["entry_price"] - exit_px) / trade["risk_dist"]
                trade["exit_time"] = cur_time
                trade["pnl_r"] = r_pnl
                trades.append(trade)
                in_trade = False
                continue

        if not in_trade:
            if long_sigs[i]:
                atr = atr_vals[i]
                if np.isnan(atr) or atr <= 0:
                    continue
                entry_px = opens[i + 1] + spread / 2
                sl_dist = atr * sl_atr_mult
                trade = {
                    "symbol": symbol,
                    "direction": "LONG",
                    "entry_time": times[i + 1],
                    "entry_price": entry_px,
                    "sl": entry_px - sl_dist,
                    "tp": entry_px + (atr * tp_atr_mult),
                    "risk_dist": sl_dist,
                    "bars_held": 0
                }
                in_trade = True
            elif short_sigs[i]:
                atr = atr_vals[i]
                if np.isnan(atr) or atr <= 0:
                    continue
                entry_px = opens[i + 1] - spread / 2
                sl_dist = atr * sl_atr_mult
                trade = {
                    "symbol": symbol,
                    "direction": "SHORT",
                    "entry_time": times[i + 1],
                    "entry_price": entry_px,
                    "sl": entry_px + sl_dist,
                    "tp": entry_px - (atr * tp_atr_mult),
                    "risk_dist": sl_dist,
                    "bars_held": 0
                }
                in_trade = True

    df_trades = pd.DataFrame(trades)
    if not df_trades.empty:
        df_trades["is_oos"] = df_trades["entry_time"] >= OOS_CUTOFF
    return df_trades

# ── ESTRATEGIAS ESPECÍFICAS DE FOREX ──────────────────────────────────────────

def sig_mean_reversion_bb_rsi(h4):
    """
    1. MEAN REVERSION (H4):
    Forex pasa la mayoría del tiempo en rango. 
    Compra cuando el precio perfora la banda inferior BB(20, 2) con RSI < 35.
    Vende cuando el precio perfora la banda superior BB(20, 2) con RSI > 65.
    """
    c, h, l = h4["Close"], h4["High"], h4["Low"]
    sma20 = c.rolling(20).mean()
    std20 = c.rolling(20).std()
    upper = sma20 + 2.0 * std20
    lower = sma20 - 2.0 * std20
    
    delta = c.diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    rsi = 100 - 100 / (1 + gain / (loss + 1e-10))
    
    long_sig = (l <= lower) & (rsi < 35) & (c > l)
    short_sig = (h >= upper) & (rsi > 65) & (c < h)
    return pd.DataFrame({"long_sig": long_sig.fillna(False), "short_sig": short_sig.fillna(False)})

def sig_asian_sweep_fakeout(h1):
    """
    2. ASIAN SWEEP / FADEOUT (H1):
    En lugar de comprar la ruptura de Tokio (que suele ser trampa en Europa),
    espera que el precio rompa el rango asiático (00-06 UTC) y falle volviendo
    a meterse dentro durante la apertura europea (07-09 UTC).
    """
    h, l, c = h1["High"], h1["Low"], h1["Close"]
    long_sig = pd.Series(False, index=h1.index)
    short_sig = pd.Series(False, index=h1.index)
    
    for i in range(7, len(h1)):
        t = h1.index[i]
        if t.hour in (7, 8, 9) and t.dayofweek < 5:
            asian_h = h.iloc[i-7:i].max()
            asian_l = l.iloc[i-7:i].min()
            # Trampa alcista: superó el máximo pero cerró por debajo
            if h.iloc[i] > asian_h and c.iloc[i] < asian_h:
                short_sig.iloc[i] = True
            # Trampa bajista: perforó el mínimo pero cerró por encima
            elif l.iloc[i] < asian_l and c.iloc[i] > asian_l:
                long_sig.iloc[i] = True
    return pd.DataFrame({"long_sig": long_sig, "short_sig": short_sig})

def sig_trend_pullback_ema(h4):
    """
    3. TREND PULLBACK (H4):
    Tendencia definida por EMA50 > EMA200.
    Entra en la dirección de la tendencia tras un retroceso (pullback) al soporte dinámico EMA20/50.
    """
    c = h4["Close"]
    ema20 = c.ewm(span=20, adjust=False).mean()
    ema50 = c.ewm(span=50, adjust=False).mean()
    ema200 = c.ewm(span=200, adjust=False).mean()
    
    bull_trend = (ema50 > ema200) & (c > ema200)
    bear_trend = (ema50 < ema200) & (c < ema200)
    
    # Rebote en EMA20/50
    long_sig = bull_trend & (h4["Low"] <= ema20) & (c > ema20) & (c > c.shift(1))
    short_sig = bear_trend & (h4["High"] >= ema20) & (c < ema20) & (c < c.shift(1))
    return pd.DataFrame({"long_sig": long_sig.fillna(False), "short_sig": short_sig.fillna(False)})

def sig_momentum_regime_adx(h4):
    """
    4. BREAKOUT CON FILTRO DE RÉGIMEN ADX (H4):
    Ruptura Donchian(15) pero SÓLO cuando el mercado está en régimen de tendencia fuerte (ADX > 25).
    """
    h, l, c = h4["High"], h4["Low"], h4["Close"]
    upper = h.shift(1).rolling(15).max()
    lower = l.shift(1).rolling(15).min()
    
    tr = pd.concat([h - l, (h - c.shift(1)).abs(), (l - c.shift(1)).abs()], axis=1).max(axis=1)
    dm_p = (h.diff()).where((h.diff() > (-l.diff())) & (h.diff() > 0), 0)
    dm_m = (-l.diff()).where((-l.diff() > h.diff()) & (-l.diff() > 0), 0)
    atr14 = tr.rolling(14).mean()
    di_p = 100 * dm_p.rolling(14).mean() / (atr14 + 1e-10)
    di_m = 100 * dm_m.rolling(14).mean() / (atr14 + 1e-10)
    adx = (100 * (di_p - di_m).abs() / (di_p + di_m + 1e-10)).rolling(14).mean()
    
    long_sig = (c > upper) & (adx > 25)
    short_sig = (c < lower) & (adx > 25)
    return pd.DataFrame({"long_sig": long_sig.fillna(False), "short_sig": short_sig.fillna(False)})

def calc_stats(trades_df):
    if trades_df.empty:
        return {"n": 0, "wr": 0.0, "pf": 0.0, "net_r": 0.0, "max_dd_r": 0.0}
    n = len(trades_df)
    pnl = trades_df["pnl_r"].values
    wins = pnl[pnl > 0]
    losses = pnl[pnl < 0]
    wr = len(wins) / n * 100 if n > 0 else 0.0
    sum_w = wins.sum() if len(wins) > 0 else 0.0
    sum_l = abs(losses.sum()) if len(losses) > 0 else 0.0
    pf = sum_w / sum_l if sum_l > 0 else (99.0 if sum_w > 0 else 0.0)
    net_r = pnl.sum()

    equity = np.cumsum(pnl)
    peak = np.maximum.accumulate(equity)
    dd = peak - equity
    max_dd_r = dd.max() if len(dd) > 0 else 0.0

    return {
        "n": n, "wr": round(wr, 1), "pf": round(pf, 2),
        "net_r": round(net_r, 2), "max_dd_r": round(max_dd_r, 2)
    }

def main():
    print("=" * 80)
    print("AUDITORÍA PROFUNDA DE LAS 9 DIVISAS FOREX (IS vs OOS CIEGO)")
    print("Investigando edge real en Majors y Cruces del Yen")
    print("=" * 80)

    results = []

    for pair in PAIRS:
        h1, h4, d1 = load_data(pair)
        if h1 is None:
            print(f"[SKIP] No hay datos para {pair}")
            continue

        strats = [
            ("MEAN_REVERSION_BB", h4, sig_mean_reversion_bb_rsi(h4), 1.5, 2.0, 15),
            ("ASIAN_SWEEP_FAKEOUT", h1, sig_asian_sweep_fakeout(h1), 1.0, 2.0, 12),
            ("TREND_PULLBACK_EMA", h4, sig_trend_pullback_ema(h4), 1.5, 2.5, 25),
            ("MOMENTUM_REGIME_ADX", h4, sig_momentum_regime_adx(h4), 1.5, 2.5, 25),
        ]

        for strat_name, df_used, sigs, sl_m, tp_m, mb in strats:
            trades = simulate_trades(df_used, sigs, pair, sl_atr_mult=sl_m, tp_atr_mult=tp_m, max_bars=mb)
            if trades.empty:
                continue

            is_t = trades[~trades["is_oos"]]
            oos_t = trades[trades["is_oos"]]

            st_is = calc_stats(is_t)
            st_oos = calc_stats(oos_t)

            aprobada = (
                st_oos["n"] >= 15 and
                st_oos["pf"] >= 1.20 and
                st_oos["net_r"] > 0
            )

            results.append({
                "pair": pair,
                "strategy": strat_name,
                "n_IS": st_is["n"],
                "pf_IS": st_is["pf"],
                "net_r_IS": st_is["net_r"],
                "n_OOS": st_oos["n"],
                "wr_OOS": st_oos["wr"],
                "pf_OOS": st_oos["pf"],
                "net_r_OOS": st_oos["net_r"],
                "dd_r_OOS": st_oos["max_dd_r"],
                "estado": "APROBADA" if aprobada else "DESCARTADA"
            })

    res_df = pd.DataFrame(results)
    out_csv = ROOT / "scratch" / "forex_all_pairs_deep_audit.csv"
    res_df.to_csv(out_csv, index=False)

    print("\n" + res_df.to_string(index=False))

    aprobadas = res_df[res_df["estado"] == "APROBADA"]
    print("\n" + "=" * 80)
    print(f"ESTRATEGIAS APROBADAS EN EL RESTO DE DIVISAS: {len(aprobadas)} de {len(res_df)}")
    print("=" * 80)
    if not aprobadas.empty:
        print(aprobadas[["pair", "strategy", "n_OOS", "wr_OOS", "pf_OOS", "net_r_OOS", "dd_r_OOS"]].to_string(index=False))

if __name__ == "__main__":
    main()
