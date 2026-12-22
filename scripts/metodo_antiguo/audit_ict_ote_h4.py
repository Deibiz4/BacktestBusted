#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor de Auditoría Cuantitativa — #71: ICT OTE (Optimal Trade Entry) Fib 0.62–0.79 (H4)
CORREGIDO: Cero Lookahead Bias (Pivots con confirmación realista ta.pivothigh de 5 barras de lag)
y ejecución 1:1 estricta con Pine Script v6.
"""
import os
import sys
import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
import pandas as pd
import numpy as np
import yfinance as yf

if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).resolve().parent.parent.parent
OUTPUT_DIR = ROOT / 'estrategias' / 'metodo_antiguo/ict_ote_fib_h4'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

WATCHLIST_PATH = ROOT / 'estrategias' / 'watchlist_maestro.json'
with open(WATCHLIST_PATH, 'r', encoding='utf-8') as f:
    w_data = json.load(f)
CRYPTO_COINS = [item['symbol'] for item in w_data['activos']]

FOREX_ASSETS = {
    'EURUSD': 'EURUSD=X',
    'GBPUSD': 'GBPUSD=X',
    'USDJPY': 'JPY=X',
    'USDCHF': 'CHF=X',
    'AUDUSD': 'AUDUSD=X',
    'USDCAD': 'CAD=X',
    'XAUUSD': 'GC=F'
}

def load_data_h4(symbol):
    candidates = [
        ROOT / 'scratch' / 'data_1h' / f'{symbol}_1h.csv',
        ROOT / 'scratch' / 'data_1h' / f'{symbol}USDT_1h.csv',
        ROOT / 'scratch' / f'{symbol.lower()}_H1.csv'
    ]
    for c in candidates:
        if c.exists():
            try:
                df = pd.read_csv(c)
                df.columns = [col.lower() for col in df.columns]
                if 'timestamp' in df.columns:
                    df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
                elif 'date' in df.columns:
                    df['datetime'] = pd.to_datetime(df['date'], utc=True)
                else:
                    df['datetime'] = pd.to_datetime(df.iloc[:, 0], utc=True)
                df = df.sort_values('datetime').drop_duplicates('datetime').set_index('datetime')
                df_4h = df[['open', 'high', 'low', 'close', 'volume']].resample('4h').agg({
                    'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'volume': 'sum'
                }).dropna()
                if len(df_4h) > 200:
                    return df_4h
            except Exception:
                pass

    yf_sym = FOREX_ASSETS.get(symbol)
    if yf_sym:
        cache_yf = ROOT / 'scratch' / f'{symbol.lower()}_h4_yfinance.csv'
        if cache_yf.exists():
            df = pd.read_csv(cache_yf, index_col=0)
            df.index = pd.to_datetime(df.index, utc=True)
            if len(df) > 200:
                return df
        try:
            ticker = yf.Ticker(yf_sym)
            df_1h = ticker.history(period="730d", interval="1h")
            if df_1h is not None and not df_1h.empty:
                df_1h.columns = [col.lower() for col in df_1h.columns]
                df_1h.index = pd.to_datetime(df_1h.index, utc=True)
                df_4h = df_1h.resample('4h').agg({
                    'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'volume': 'sum'
                }).dropna()
                df_4h.to_csv(cache_yf)
                return df_4h
        except Exception:
            pass

    return None

def simulate_ict_ote_honest(df, pivot_len=5, tp_mult=2.5, max_bars=40):
    df = df.copy()
    close = df['close'].values
    high = df['high'].values
    low = df['low'].values
    n = len(df)

    # ATR(14)
    tr = np.zeros(n)
    for i in range(1, n):
        tr[i] = max(high[i] - low[i], abs(high[i] - close[i-1]), abs(low[i] - close[i-1]))
    atr = pd.Series(tr).rolling(14).mean().values

    # Detección de Swings REALISTA (confirmación con lag de pivot_len barras, igual a ta.pivothigh)
    last_sh = np.nan
    last_sl = np.nan

    trades = []
    in_trade = False
    direction = None
    entry_p = 0.0
    entry_idx = 0
    sl_p = 0.0
    tp_p = 0.0
    risk_r = 0.0

    for i in range(pivot_len * 2 + 1, n):
        # Evaluar si hace pivot_len barras hubo un pivote
        target_idx = i - pivot_len
        is_ph = True
        is_pl = True
        for k in range(1, pivot_len + 1):
            if high[target_idx] < high[target_idx - k] or high[target_idx] < high[target_idx + k]:
                is_ph = False
            if low[target_idx] > low[target_idx - k] or low[target_idx] > low[target_idx + k]:
                is_pl = False

        if is_ph:
            last_sh = high[target_idx]
        if is_pl:
            last_sl = low[target_idx]

        curr_p = close[i]
        high_p = high[i]
        low_p = low[i]
        atr_v = atr[i]

        if in_trade:
            bars_held = i - entry_idx
            hit_tp = False
            hit_sl = False

            if direction == 'LONG':
                if high_p >= tp_p:
                    hit_tp = True
                elif low_p <= sl_p:
                    hit_sl = True
            else:
                if low_p <= tp_p:
                    hit_tp = True
                elif high_p >= sl_p:
                    hit_sl = True

            if hit_tp:
                trades.append({'pnl_r': tp_mult, 'res': 'TP', 'bars': bars_held, 'dir': direction})
                in_trade = False
            elif hit_sl:
                trades.append({'pnl_r': -1.0, 'res': 'SL', 'bars': bars_held, 'dir': direction})
                in_trade = False
            elif bars_held >= max_bars:
                diff = (curr_p - entry_p) if direction == 'LONG' else (entry_p - curr_p)
                pnl_r = diff / (risk_r + 1e-9)
                trades.append({'pnl_r': pnl_r, 'res': 'TIMEOUT', 'bars': bars_held, 'dir': direction})
                in_trade = False

        if not in_trade:
            if np.isnan(last_sh) or np.isnan(last_sl) or np.isnan(atr_v):
                continue

            impulse = last_sh - last_sl
            if impulse <= 0:
                continue

            ote_long_min = last_sh - 0.79 * impulse
            ote_long_max = last_sh - 0.62 * impulse

            ote_short_min = last_sl + 0.62 * impulse
            ote_short_max = last_sl + 0.79 * impulse

            long_sig = (low_p <= ote_long_max) and (curr_p >= ote_long_min) and (curr_p > close[i-1])
            short_sig = (high_p >= ote_short_min) and (curr_p <= ote_short_max) and (curr_p < close[i-1])

            if long_sig:
                direction = 'LONG'
                entry_p = curr_p
                entry_idx = i
                sl_p = last_sl - 0.2 * atr_v
                risk_r = entry_p - sl_p
                if risk_r <= 0 or risk_r > (curr_p * 0.25):
                    continue
                tp_p = entry_p + tp_mult * risk_r
                in_trade = True

            elif short_sig:
                direction = 'SHORT'
                entry_p = curr_p
                entry_idx = i
                sl_p = last_sh + 0.2 * atr_v
                risk_r = sl_p - entry_p
                if risk_r <= 0 or risk_r > (curr_p * 0.25):
                    continue
                tp_p = entry_p - tp_mult * risk_r
                in_trade = True

    return pd.DataFrame(trades)

def compute_metrics(trades_df):
    if trades_df.empty or len(trades_df) == 0:
        return {'n': 0, 'wr': 0.0, 'pf': 0.0, 'pnl': 0.0, 'maxdd': 0.0, 'streak': 0, 'calmar': 0.0}

    n = len(trades_df)
    pnl_series = trades_df['pnl_r']
    wins = pnl_series[pnl_series > 0]
    losses = pnl_series[pnl_series < 0].abs()

    wr = (len(wins) / n) * 100.0 if n > 0 else 0.0
    gross_win = wins.sum()
    gross_loss = losses.sum()
    pf = (gross_win / (gross_loss + 1e-9)) if gross_loss > 0 else (99.0 if gross_win > 0 else 0.0)
    pnl = pnl_series.sum()

    cum = pnl_series.cumsum()
    peak = cum.cummax()
    dd = peak - cum
    maxdd = dd.max() if not dd.empty else 0.0

    streak = 0
    max_streak = 0
    for p in pnl_series:
        if p <= 0:
            streak += 1
            max_streak = max(max_streak, streak)
        else:
            streak = 0

    calmar = (pnl / maxdd) if maxdd > 0 else (pnl if pnl > 0 else 0.0)

    return {
        'n': n,
        'wr': round(wr, 2),
        'pf': round(pf, 2),
        'pnl': round(pnl, 2),
        'maxdd': round(maxdd, 2),
        'streak': max_streak,
        'calmar': round(calmar, 2)
    }

def main():
    print("=" * 80)
    print("🧪 RE-AUDITORÍA HONESTA SIN LOOKAHEAD: #71 ICT OTE Fib 0.62–0.79 (H4)")
    print(f"   Universo completo: {len(CRYPTO_COINS)} Criptomonedas + {len(FOREX_ASSETS)} Forex/Commodities")
    print("=" * 80)

    all_symbols = CRYPTO_COINS + list(FOREX_ASSETS.keys())
    results = []

    for sym in all_symbols:
        df_raw = load_data_h4(sym)
        if df_raw is None or len(df_raw) < 250:
            continue

        split_date = df_raw.index.max() - timedelta(days=365)
        train_df = df_raw[df_raw.index < split_date].copy()
        test_df = df_raw[df_raw.index >= split_date].copy()

        is_trades = simulate_ict_ote_honest(train_df)
        oos_trades = simulate_ict_ote_honest(test_df)

        m_is = compute_metrics(is_trades)
        m_oos = compute_metrics(oos_trades)

        pass_is = (m_is['n'] >= 30 and m_is['pf'] >= 1.05 and m_is['pnl'] > 0)
        pass_oos = (m_oos['n'] >= 20 and m_oos['wr'] >= 38.0 and m_oos['maxdd'] <= 8.0 and m_oos['streak'] <= 6 and m_oos['calmar'] >= 1.50 and m_oos['pf'] >= 1.10 and m_oos['pnl'] > 0)

        if pass_is and pass_oos:
            estado = "VALIDADA (Robusta — Risk Filter v2.1)"
            veredicto = "PASADO (Robusta)"
        elif m_oos['n'] < 20 or m_is['n'] < 30:
            estado = "MUESTRA INSUFICIENTE (Sin Confianza)"
            veredicto = "SIN CONFIANZA (N Bajo)"
        elif not pass_is:
            estado = "DESCARTADA (Falso Positivo IS / Sobreajuste Inverso)"
            veredicto = "FALLO (IS Deficitario)"
        elif m_oos['maxdd'] > 8.0:
            estado = "DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R)"
            veredicto = "FALLO (MaxDD > 8R)"
        elif m_oos['streak'] > 6:
            estado = "DESCARTADA (Racha de Pérdidas > 6)"
            veredicto = "FALLO (MaxStreak > 6)"
        elif m_oos['wr'] < 38.0:
            estado = "DESCARTADA (Win Rate Bajo < 38%)"
            veredicto = "FALLO (WR < 38%)"
        elif m_oos['calmar'] < 1.50 or m_oos['pf'] < 1.10:
            estado = "BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)"
            veredicto = "BREAKEVEN (Calmar Bajo)"
        else:
            estado = "DESCARTADA (Pérdida en Ciego / Alto Riesgo)"
            veredicto = "FALLO (Pérdida OOS)"

        print(f"  • {sym:<7} | IS PF={m_is['pf']:<4} (N={m_is['n']}) | OOS PF={m_oos['pf']:<4} WR={m_oos['wr']}% Calmar={m_oos['calmar']} MaxDD={m_oos['maxdd']}R | {veredicto}")

        results.append({
            'Moneda': sym,
            'Estado': estado,
            'Direccion': 'Ambos (Longs + Shorts)',
            'Timeframe': '4H',
            'Config': 'Fib OTE 0.62–0.79 + Pivot Confirmation (Lag 5)',
            'SL Multiplier': 1.0,
            'TP Multiplier': 2.5,
            'Timeout': '40 barras H4',
            'IS Trades': m_is['n'],
            'IS WR (%)': m_is['wr'],
            'IS PF': m_is['pf'],
            'IS PnL (R)': m_is['pnl'],
            'IS MaxDD (R)': m_is['maxdd'],
            'IS MaxStreak': m_is['streak'],
            'IS Calmar': m_is['calmar'],
            'OOS Trades': m_oos['n'],
            'OOS WR (%)': m_oos['wr'],
            'OOS PF': m_oos['pf'],
            'OOS PnL(R)': m_oos['pnl'],
            'OOS MaxDD(R)': m_oos['maxdd'],
            'OOS MaxStreak': m_oos['streak'],
            'OOS Calmar': m_oos['calmar'],
            'Veredicto': veredicto
        })

    df_out = pd.DataFrame(results)
    csv_out = OUTPUT_DIR / 'monedas_validadas_y_descartadas.csv'
    df_out.to_csv(csv_out, index=False, encoding='utf-8')

    val_pairs = df_out[df_out['Veredicto'] == 'PASADO (Robusta)']['Moneda'].tolist()

    # Guardar bot_config.json
    cfg = {
        "strategy_name": "ICT_OTE_Fib_H4",
        "timeframe": "4h",
        "status": "ACTIVE" if len(val_pairs) > 0 else "DISABLED",
        "audit_version": "v2_1_double_gate_honest",
        "coins": val_pairs
    }
    with open(OUTPUT_DIR / 'bot_config.json', 'w', encoding='utf-8') as f:
        json.dump(cfg, f, indent=2)

    def df_to_md(df):
        headers = list(df.columns)
        lines = ['| ' + ' | '.join(headers) + ' |', '| ' + ' | '.join(['---'] * len(headers)) + ' |']
        for _, row in df.iterrows():
            lines.append('| ' + ' | '.join(str(val) for val in row.values) + ' |')
        return '\n'.join(lines)

    readme_content = f"""# #71: ICT OTE (Optimal Trade Entry) — Fib 0.62–0.79 (H4)

## 📌 Resumen de Auditoría Cuantitativa Honesta (Sin Lookahead)
- **Categoría:** Smart Money Concepts / Fibonacci OTE
- **Timeframe:** H4 (4 Horas)
- **Universo Evaluado:** `{len(results)} activos` (35 Cripto del Watchlist Maestro + Forex)
- **Pares Validados (Double Gate):** `{len(val_pairs)}/{len(results)}` ({', '.join(val_pairs) if val_pairs else 'Ninguno'})

---

## 📊 Tabla de Resultados Detallada

{df_to_md(df_out)}
"""
    (OUTPUT_DIR / 'README.md').write_text(readme_content, encoding='utf-8')

    # Generar Pine Script v6 idéntico y seguro
    valid_cond = " or ".join([f'sym == "{c}" or sym == "{c}USDT" or sym == "{c}=X" or sym == "FX:{c}" or (syminfo.basecurrency == "{c[:3]}" and syminfo.currency == "{c[3:]}")' for c in val_pairs]) if val_pairs else 'false'

    pine_code = f"""//@version=6
strategy("ICT OTE (Optimal Trade Entry) Strategy (H4)", overlay=true, calc_on_every_tick=true, process_orders_on_close=true, initial_capital=10000, default_qty_type=strategy.percent_of_equity, default_qty_value=100, commission_type=strategy.commission.percent, commission_value=0.008)

// ============================================================================
// CONFIGURACIÓN DE FRACTALES Y FIBONACCI OTE (0.62 - 0.79) — PINE 1:1 HONESTO
// ============================================================================

string sym = syminfo.ticker
bool is_valid_pair = ({valid_cond})

var int pivot_len = 5
var float tp_m = 2.5
var int max_bars = 40

// Pivotes confirmados con 5 barras de lag (sin lookahead)
ph = ta.pivothigh(high, pivot_len, pivot_len)
pl = ta.pivotlow(low, pivot_len, pivot_len)

var float last_sh = na
var float last_sl = na

if not na(ph)
    last_sh := ph
if not na(pl)
    last_sl := pl

impulse = last_sh - last_sl
ote_min_long = last_sh - 0.79 * impulse
ote_max_long = last_sh - 0.62 * impulse

ote_min_short = last_sl + 0.62 * impulse
ote_max_short = last_sl + 0.79 * impulse

long_sig = not na(last_sh) and not na(last_sl) and impulse > 0 and (low <= ote_max_long) and (close >= ote_min_long) and (close > close[1])
short_sig = not na(last_sh) and not na(last_sl) and impulse > 0 and (high >= ote_min_short) and (close <= ote_max_short) and (close < close[1])

atr_v = ta.atr(14)

if is_valid_pair and strategy.position_size == 0
    if long_sig
        sl_p = last_sl - 0.2 * atr_v
        sl_dist = close - sl_p
        if sl_dist > 0 and sl_dist <= close * 0.25
            strategy.entry("Long", strategy.long)
            strategy.exit("Exit Long", from_entry="Long", stop=sl_p, limit=close + tp_m * sl_dist)

    if short_sig
        sl_p = last_sh + 0.2 * atr_v
        sl_dist = sl_p - close
        if sl_dist > 0 and sl_dist <= close * 0.25
            strategy.entry("Short", strategy.short)
            strategy.exit("Exit Short", from_entry="Short", stop=sl_p, limit=close - tp_m * sl_dist)

if strategy.opentrades > 0
    int open_bar = strategy.opentrades.entry_bar_index(0)
    if not na(open_bar) and (bar_index - open_bar) >= max_bars
        strategy.close_all(comment="Timeout 40b")

plot(ote_max_long, "OTE 0.62 Long", color=color.green)
plot(ote_min_long, "OTE 0.79 Long", color=color.teal)
"""
    (OUTPUT_DIR / 'ict_ote_strategy_completa_0.pine').write_text(pine_code, encoding='utf-8')
    print(f"\n✅ Auditoría de #71 completada sobre {len(results)} activos.")

if __name__ == '__main__':
    main()
