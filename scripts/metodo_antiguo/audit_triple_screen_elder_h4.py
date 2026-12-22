#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor de Auditoría Cuantitativa — #64: Triple Screen (Alexander Elder) (H4)
Aplica el Filtro de Riesgo Institucional v2.1 (Double Gate IS/OOS) sobre Cripto (Watchlist Maestro) y Forex:
  - IS PF >= 1.05, IS Trades >= 30, IS PnL > 0
  - OOS Calmar >= 1.50, OOS PF >= 1.10, OOS WR >= 38%, OOS MaxDD <= 8.0R, OOS MaxStreak <= 6
"""
import os
import sys
import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
import pandas as pd
import numpy as np

if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).resolve().parent.parent.parent
OUTPUT_DIR = ROOT / 'estrategias' / 'metodo_antiguo/elder_triple_screen_h4'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

WATCHLIST_PATH = ROOT / 'estrategias' / 'watchlist_maestro.json'
with open(WATCHLIST_PATH, 'r', encoding='utf-8') as f:
    WATCHLIST = json.load(f)

# Añadir monedas principales
COINS = list(WATCHLIST.get('monedas', {}).keys())
if not COINS:
    COINS = ['BTC', 'ETH', 'SOL', 'BNB', 'XRP', 'ADA', 'DOGE', 'AVAX', 'LINK', 'SUI']

def load_data_d1_h4(symbol):
    cache_dirs = [
        ROOT / 'scratch' / 'data_1h',
        ROOT / 'scratch' / 'data_1h_futures_cvd',
        ROOT / 'scratch'
    ]
    
    file_path = None
    for c_dir in cache_dirs:
        if not c_dir.exists():
            continue
        p = c_dir / f"{symbol.upper()}USDT_1h.csv"
        if p.exists():
            file_path = p
            break
        p = c_dir / f"{symbol.upper()}USDT_1h_cvd.csv"
        if p.exists():
            file_path = p
            break
        p = c_dir / f"{symbol.lower()}_1h.csv"
        if p.exists():
            file_path = p
            break

    if not file_path:
        return None, None

    df = pd.read_csv(file_path)
    if 'timestamp' in df.columns:
        df['dt'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
    elif 'open_time' in df.columns:
        df['dt'] = pd.to_datetime(df['open_time'], utc=True)
    elif 'time' in df.columns:
        df['dt'] = pd.to_datetime(df['time'], utc=True)
    elif 'dt' in df.columns:
        df['dt'] = pd.to_datetime(df['dt'], utc=True)
    else:
        df['dt'] = pd.to_datetime(df.iloc[:, 0], utc=True)

    for c in ('open', 'high', 'low', 'close', 'volume'):
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce')

    df = df.dropna(subset=['open', 'high', 'low', 'close']).set_index('dt').sort_index()
    if len(df) < 500:
        return None, None

    df_4h = df.resample('4h').agg({'open':'first','high':'max','low':'min','close':'last','volume':'sum'}).dropna()
    df_d1 = df.resample('1D').agg({'open':'first','high':'max','low':'min','close':'last','volume':'sum'}).dropna()
    return df_d1, df_4h

def calc_d1_trend(df_d1):
    close = df_d1['close']
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    macd_line = ema12 - ema26
    signal_line = macd_line.ewm(span=9, adjust=False).mean()
    hist = macd_line - signal_line
    # Tendencia D1 por pendiente del histograma
    hist_slope = hist - hist.shift(1)
    df_d1['d1_trend'] = np.where(hist_slope > 0, 1, np.where(hist_slope < 0, -1, 0))
    return df_d1

def calc_h4_stoch_atr(df_4h, length=14, k_period=3, d_period=3):
    high = df_4h['high']
    low = df_4h['low']
    close = df_4h['close']

    lowest_low = low.rolling(length).min()
    highest_high = high.rolling(length).max()
    raw_k = 100.0 * (close - lowest_low) / (highest_high - lowest_low + 1e-9)
    stoch_k = raw_k.rolling(k_period).mean()
    stoch_d = stoch_k.rolling(d_period).mean()

    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()

    df_4h['stoch_k'] = stoch_k
    df_4h['stoch_d'] = stoch_d
    df_4h['atr14'] = atr
    return df_4h

def simulate_triple_screen(df_d1, df_4h, sl_mult=1.5, tp_mult=3.5, max_bars=20):
    df_d1 = calc_d1_trend(df_d1.copy())
    df_4h = calc_h4_stoch_atr(df_4h.copy())

    # Forward-fill de tendencia D1 a H4
    d1_trend_daily = df_d1['d1_trend'].shift(1)  # Evitar lookahead bias (usar día previo cerrado)
    df_4h['date'] = df_4h.index.date
    df_4h['d1_trend'] = df_4h['date'].map(d1_trend_daily.groupby(d1_trend_daily.index.date).last())
    df_4h['d1_trend'] = df_4h['d1_trend'].ffill().fillna(0)

    trades = []
    in_trade = False
    direction = None
    entry_p = 0.0
    entry_idx = 0
    sl_p = 0.0
    tp_p = 0.0
    risk_r = 0.0

    for i in range(len(df_4h)):
        row = df_4h.iloc[i]
        curr_p = row['close']
        high_p = row['high']
        low_p = row['low']
        atr = row['atr14']
        d1_t = row['d1_trend']
        k = row['stoch_k']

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
                pnl_r = tp_mult / sl_mult
                trades.append({'pnl_r': pnl_r, 'res': 'TP', 'bars': bars_held, 'dir': direction})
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
            if pd.isna(atr) or pd.isna(k):
                continue

            long_sig = (d1_t == 1) and (k < 30.0)
            short_sig = (d1_t == -1) and (k > 70.0)

            if long_sig or short_sig:
                direction = 'LONG' if long_sig else 'SHORT'
                entry_p = curr_p
                entry_idx = i
                risk_r = sl_mult * atr
                if risk_r <= 0 or risk_r > (curr_p * 0.25):
                    continue
                sl_p = entry_p - risk_r if direction == 'LONG' else entry_p + risk_r
                tp_p = entry_p + (tp_mult * atr) if direction == 'LONG' else entry_p - (tp_mult * atr)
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
    print("🧪 AUDITORÍA CUANTITATIVA INSTITUCIONAL v2.1: #64 Triple Screen (Alexander Elder) (H4)")
    print("=" * 80)

    results = []

    for sym in COINS:
        df_d1, df_4h = load_data_d1_h4(sym)
        if df_d1 is None or df_4h is None or len(df_4h) < 200:
            continue

        split_date = df_4h.index.max() - timedelta(days=365)
        train_d1 = df_d1[df_d1.index < split_date].copy()
        train_4h = df_4h[df_4h.index < split_date].copy()

        test_d1 = df_d1[df_d1.index >= (split_date - timedelta(days=60))].copy()
        test_4h = df_4h[df_4h.index >= split_date].copy()

        is_trades = simulate_triple_screen(train_d1, train_4h)
        oos_trades = simulate_triple_screen(test_d1, test_4h)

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
            'Timeframe': '4H (D1 Trend)',
            'Config': 'D1 MACD Hist Slope + H4 Stoch(14,3,3)',
            'SL Multiplier': 1.5,
            'TP Multiplier': 3.5,
            'Timeout': '20 barras H4 (80h)',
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
        "strategy_name": "Elder_Triple_Screen_H4",
        "timeframe": "4h",
        "status": "ACTIVE" if len(val_pairs) > 0 else "DISABLED",
        "audit_version": "v2_1_double_gate",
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

    readme_content = f"""# #64: Triple Screen (Alexander Elder) (H4)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Multi-Timeframe / Tendencia Institucional
- **Timeframe:** H4 (Tendencia D1)
- **Pares Validados (Double Gate):** `{len(val_pairs)}/{len(COINS)}` ({', '.join(val_pairs) if val_pairs else 'Ninguno'})

---

## 📊 Tabla de Resultados Detallada

{df_to_md(df_out)}
"""
    (OUTPUT_DIR / 'README.md').write_text(readme_content, encoding='utf-8')

    # Generar Pine Script v6
    pine_code = """//@version=6
strategy("Alexander Elder — Triple Screen Strategy (H4)", overlay=true, calc_on_every_tick=true, process_orders_on_close=true, initial_capital=10000, default_qty_type=strategy.percent_of_equity, default_qty_value=100, commission_type=strategy.commission.percent, commission_value=0.008)

// ============================================================================
// CONFIGURACIÓN MULTI-TIMEFRAME (D1 -> H4)
// ============================================================================

var float sl_m = 1.5
var float tp_m = 3.5
var int max_bars = 20

// 1. Pantalla Mayor (D1): MACD Histogram Slope
[macd_d1, sig_d1, hist_d1] = request.security(syminfo.tickerid, "D", ta.macd(close, 12, 26, 9))
d1_bull = (hist_d1 > hist_d1[1])
d1_bear = (hist_d1 < hist_d1[1])

// 2. Pantalla Media (H4): Stochastic Oscillator (14, 3, 3)
stoch_k = ta.sma(ta.stoch(close, high, low, 14), 3)

atr_v = ta.atr(14)
sl_dist = sl_m * atr_v
valid_sl = (sl_dist > 0) and (sl_dist <= close * 0.25)

long_sig = d1_bull and (stoch_k < 30.0)
short_sig = d1_bear and (stoch_k > 70.0)

if valid_sl
    if long_sig
        strategy.entry("Long", strategy.long)
        strategy.exit("Exit Long", from_entry="Long", stop=close - sl_dist, limit=close + (tp_m * atr_v))
    if short_sig
        strategy.entry("Short", strategy.short)
        strategy.exit("Exit Short", from_entry="Short", stop=close + sl_dist, limit=close - (tp_m * atr_v))

if strategy.opentrades > 0
    int open_bar = strategy.opentrades.entry_bar_index(0)
    if not na(open_bar) and (bar_index - open_bar) >= max_bars
        strategy.close_all(comment="Timeout 20b")

plot(ta.ema(close, 50), "EMA 50 H4", color=color.blue)
"""
    (OUTPUT_DIR / 'elder_triple_screen_strategy_completa_0.pine').write_text(pine_code, encoding='utf-8')
    print("\n✅ Auditoría de #64 completada.")

if __name__ == '__main__':
    main()
