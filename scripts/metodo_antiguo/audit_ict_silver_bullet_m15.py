#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor de Auditoría Cuantitativa — #70: ICT Silver Bullet (M15)
Aplica el Filtro de Riesgo Institucional v2.1 (Double Gate IS/OOS) sobre Forex, Oro y Cripto:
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
import yfinance as yf

if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).resolve().parent.parent.parent
OUTPUT_DIR = ROOT / 'estrategias' / 'metodo_antiguo/ict_silver_bullet_m15'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

ASSETS = {
    'EURUSD': 'EURUSD=X',
    'GBPUSD': 'GBPUSD=X',
    'USDJPY': 'JPY=X',
    'USDCHF': 'CHF=X',
    'AUDUSD': 'AUDUSD=X',
    'USDCAD': 'CAD=X',
    'XAUUSD': 'GC=F',
    'BTCUSDT': 'BTC-USD',
    'ETHUSDT': 'ETH-USD',
    'SOLUSDT': 'SOL-USD',
}

def download_m15(pair, yf_symbol):
    cache_file = ROOT / 'scratch' / f'{pair.lower()}_m15_yfinance.csv'
    if cache_file.exists():
        df = pd.read_csv(cache_file, index_col=0)
        df.index = pd.to_datetime(df.index, utc=True)
        if len(df) > 500:
            return df

    print(f"Descargando datos históricos {pair} ({yf_symbol}) en M15 (60d)...")
    try:
        ticker = yf.Ticker(yf_symbol)
        df = ticker.history(period="60d", interval="15m")
        if df is not None and not df.empty:
            df.columns = [c.lower() for c in df.columns]
            df = df[['open', 'high', 'low', 'close', 'volume']].dropna()
            df.index = pd.to_datetime(df.index, utc=True)
            df.to_csv(cache_file)
            return df
    except Exception as e:
        print(f"Error descargando {pair}: {e}")
    return None

def simulate_silver_bullet(df, tp_mult=2.0, max_bars=16):
    df = df.copy()
    close = df['close']
    high = df['high']
    low = df['low']

    df['hour'] = df.index.hour
    df['minute'] = df.index.minute

    # Ventanas Silver Bullet (UTC):
    # 1. London Open: 07:00 - 08:00 UTC
    # 2. NY AM: 14:00 - 15:00 UTC
    # 3. NY PM: 18:00 - 19:00 UTC
    df['in_window'] = df['hour'].isin([7, 14, 18])

    # FVG 3-bar pattern
    # Bullish FVG: Low > High[2]
    # Bearish FVG: High < Low[2]
    bull_fvg = (low > high.shift(2)) & df['in_window']
    bear_fvg = (high < low.shift(2)) & df['in_window']

    df['bull_fvg'] = bull_fvg
    df['bear_fvg'] = bear_fvg

    trades = []
    in_trade = False
    direction = None
    entry_p = 0.0
    entry_idx = 0
    sl_p = 0.0
    tp_p = 0.0
    risk_r = 0.0

    for i in range(2, len(df)):
        row = df.iloc[i]
        curr_p = row['close']
        high_p = row['high']
        low_p = row['low']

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
                pnl_r = tp_mult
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
            if row['bull_fvg']:
                direction = 'LONG'
                entry_p = curr_p
                entry_idx = i
                sl_p = df.iloc[i-2]['low']
                risk_r = entry_p - sl_p
                if risk_r <= 0 or risk_r > (curr_p * 0.10):
                    continue
                tp_p = entry_p + tp_mult * risk_r
                in_trade = True

            elif row['bear_fvg']:
                direction = 'SHORT'
                entry_p = curr_p
                entry_idx = i
                sl_p = df.iloc[i-2]['high']
                risk_r = sl_p - entry_p
                if risk_r <= 0 or risk_r > (curr_p * 0.10):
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
    print("🧪 AUDITORÍA CUANTITATIVA INSTITUCIONAL v2.1: #70 ICT Silver Bullet (M15)")
    print("=" * 80)

    results = []

    for pair, yf_sym in ASSETS.items():
        df_raw = download_m15(pair, yf_sym)
        if df_raw is None or len(df_raw) < 200:
            continue

        split_date = df_raw.index.max() - timedelta(days=20)
        train_df = df_raw[df_raw.index < split_date].copy()
        test_df = df_raw[df_raw.index >= split_date].copy()

        is_trades = simulate_silver_bullet(train_df)
        oos_trades = simulate_silver_bullet(test_df)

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

        print(f"  • {pair:<7} | IS PF={m_is['pf']:<4} (N={m_is['n']}) | OOS PF={m_oos['pf']:<4} WR={m_oos['wr']}% Calmar={m_oos['calmar']} MaxDD={m_oos['maxdd']}R | {veredicto}")

        results.append({
            'Moneda': pair,
            'Estado': estado,
            'Direccion': 'Ambos (Longs + Shorts)',
            'Timeframe': 'M15',
            'Config': 'Silver Bullet Windows 7h,14h,18h UTC + FVG',
            'TP Multiplier': 2.0,
            'Timeout': '16 barras M15 (4h)',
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
        "strategy_name": "ICT_Silver_Bullet_M15",
        "timeframe": "15m",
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

    readme_content = f"""# #70: ICT Silver Bullet (M15)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Smart Money Concepts / Ventanas Horarias
- **Timeframe:** M15 (15 Minutos)
- **Pares Validados (Double Gate):** `{len(val_pairs)}/10` ({', '.join(val_pairs) if val_pairs else 'Ninguno'})

---

## 📊 Tabla de Resultados Detallada

{df_to_md(df_out)}
"""
    (OUTPUT_DIR / 'README.md').write_text(readme_content, encoding='utf-8')

    # Generar Pine Script v6
    pine_code = """//@version=6
strategy("ICT Silver Bullet Strategy (M15)", overlay=true, calc_on_every_tick=true, process_orders_on_close=true, initial_capital=10000, default_qty_type=strategy.percent_of_equity, default_qty_value=100, commission_type=strategy.commission.percent, commission_value=0.008)

// ============================================================================
// CONFIGURACIÓN DE VENTANAS SILVER BULLET Y FVG
// ============================================================================

int cur_h = hour(time, "UTC")
bool in_window = (cur_h == 7 or cur_h == 14 or cur_h == 18)

bull_fvg = (low > high[2]) and in_window
bear_fvg = (high < low[2]) and in_window

if bull_fvg
    sl_p = low[2]
    sl_dist = close - sl_p
    if sl_dist > 0 and sl_dist <= close * 0.10
        strategy.entry("Long", strategy.long)
        strategy.exit("Exit Long", from_entry="Long", stop=sl_p, limit=close + 2.0 * sl_dist)

if bear_fvg
    sl_p = high[2]
    sl_dist = sl_p - close
    if sl_dist > 0 and sl_dist <= close * 0.10
        strategy.entry("Short", strategy.short)
        strategy.exit("Exit Short", from_entry="Short", stop=sl_p, limit=close - 2.0 * sl_dist)

if strategy.opentrades > 0
    int open_bar = strategy.opentrades.entry_bar_index(0)
    if not na(open_bar) and (bar_index - open_bar) >= 16
        strategy.close_all(comment="Timeout 16b")

plot(ta.ema(close, 20), "EMA 20", color=color.yellow)
"""
    (OUTPUT_DIR / 'ict_silver_bullet_strategy_completa_0.pine').write_text(pine_code, encoding='utf-8')
    print("\n✅ Auditoría de #70 completada.")

if __name__ == '__main__':
    main()
