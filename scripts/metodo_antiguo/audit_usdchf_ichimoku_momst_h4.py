#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor de Auditoría Cuantitativa — #58: USDCHF MomST + Ichimoku OR_NE (H4)
Aplica el Filtro de Riesgo Institucional v2.1 (Double Gate IS/OOS) sobre los principales pares Forex:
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
OUTPUT_DIR = ROOT / 'estrategias' / 'metodo_antiguo/usdchf_ichimoku_momst_h4'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

FOREX_PAIRS = {
    'USDCHF': 'CHF=X',
    'EURUSD': 'EURUSD=X',
    'GBPUSD': 'GBPUSD=X',
    'USDJPY': 'JPY=X',
    'AUDUSD': 'AUDUSD=X',
    'USDCAD': 'CAD=X',
    'NZDUSD': 'NZDUSD=X',
    'EURJPY': 'EURJPY=X',
    'GBPJPY': 'GBPJPY=X',
    'AUDJPY': 'AUDJPY=X',
}

def download_forex_h4(pair, yf_symbol):
    cache_file = ROOT / 'scratch' / f'{pair.lower()}_h4_yfinance.csv'
    if cache_file.exists():
        df = pd.read_csv(cache_file, index_col=0)
        df.index = pd.to_datetime(df.index, utc=True)
        if len(df) > 300:
            return df

    print(f"Descargando datos históricos {pair} ({yf_symbol}) en 1h para resamplear a 4h...")
    try:
        ticker = yf.Ticker(yf_symbol)
        df_1h = ticker.history(period="730d", interval="1h")
        if df_1h is not None and not df_1h.empty:
            df_1h.columns = [c.lower() for c in df_1h.columns]
            df_1h.index = pd.to_datetime(df_1h.index, utc=True)
            df_4h = df_1h.resample('4h').agg({
                'open': 'first',
                'high': 'max',
                'low': 'min',
                'close': 'last',
                'volume': 'sum'
            }).dropna()
            df_4h.to_csv(cache_file)
            return df_4h
    except Exception as e:
        print(f"Error descargando {pair}: {e}")
    return None

def calc_ichimoku(df):
    high = df['high']
    low = df['low']
    close = df['close']

    # Tenkan-sen (9)
    tenkan = (high.rolling(9).max() + low.rolling(9).min()) / 2.0
    # Kijun-sen (26)
    kijun = (high.rolling(26).max() + low.rolling(26).min()) / 2.0
    # Senkou Span A (26 adelante)
    senkou_a = (tenkan + kijun) / 2.0
    # Senkou Span B (52)
    senkou_b = (high.rolling(52).max() + low.rolling(52).min()) / 2.0

    df['tenkan'] = tenkan
    df['kijun'] = kijun
    df['senkou_a'] = senkou_a
    df['senkou_b'] = senkou_b

    # Tendencia Cloud
    df['ich_bull'] = (close > senkou_a) & (close > senkou_b) & (tenkan > kijun)
    df['ich_bear'] = (close < senkou_a) & (close < senkou_b) & (tenkan < kijun)
    return df

def calc_supertrend(df, period=10, multiplier=3.0):
    high = df['high']
    low = df['low']
    close = df['close']

    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1/period, adjust=False).mean()

    hl2 = (high + low) / 2.0
    basic_upper = hl2 + multiplier * atr
    basic_lower = hl2 - multiplier * atr

    final_upper = pd.Series(0.0, index=df.index)
    final_lower = pd.Series(0.0, index=df.index)
    supertrend = pd.Series(0.0, index=df.index)
    trend = pd.Series(1, index=df.index)

    for i in range(1, len(df)):
        if basic_upper.iloc[i] < final_upper.iloc[i-1] or close.iloc[i-1] > final_upper.iloc[i-1]:
            final_upper.iloc[i] = basic_upper.iloc[i]
        else:
            final_upper.iloc[i] = final_upper.iloc[i-1]

        if basic_lower.iloc[i] > final_lower.iloc[i-1] or close.iloc[i-1] < final_lower.iloc[i-1]:
            final_lower.iloc[i] = basic_lower.iloc[i]
        else:
            final_lower.iloc[i] = final_lower.iloc[i-1]

        if trend.iloc[i-1] == 1:
            if close.iloc[i] < final_lower.iloc[i]:
                trend.iloc[i] = -1
                supertrend.iloc[i] = final_upper.iloc[i]
            else:
                trend.iloc[i] = 1
                supertrend.iloc[i] = final_lower.iloc[i]
        else:
            if close.iloc[i] > final_upper.iloc[i]:
                trend.iloc[i] = 1
                supertrend.iloc[i] = final_lower.iloc[i]
            else:
                trend.iloc[i] = -1
                supertrend.iloc[i] = final_upper.iloc[i]

    df['atr14'] = atr
    df['st_trend'] = trend
    df['supertrend'] = supertrend
    return df

def simulate_usdchf_ichimoku_momst(df, sl_mult=1.5, tp_mult=2.5, max_bars=60):
    df = df.copy()
    close = df['close']

    df = calc_supertrend(df, 10, 3.0)
    df = calc_ichimoku(df)

    # ROC(7)
    df['roc7'] = (close - close.shift(7)) / close.shift(7) * 100.0

    df['momst_long'] = (df['roc7'] > 0) & (df['st_trend'] == 1)
    df['momst_short'] = (df['roc7'] < 0) & (df['st_trend'] == -1)

    df['dayofweek'] = df.index.dayofweek

    trades = []
    in_trade = False
    direction = None
    entry_p = 0.0
    entry_idx = 0
    sl_p = 0.0
    tp_p = 0.0
    risk_r = 0.0

    for i in range(len(df)):
        row = df.iloc[i]
        curr_p = row['close']
        high_p = row['high']
        low_p = row['low']
        atr = row['atr14']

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
            # Horario: Solo Martes (1), Miércoles (2), Jueves (3)
            if row['dayofweek'] not in (1, 2, 3):
                continue

            mom_l = row['momst_long']
            mom_s = row['momst_short']
            ich_l = row['ich_bull']
            ich_s = row['ich_bear']

            # OR_NE logic:
            long_sig = (mom_l and not ich_s) or (ich_l and not mom_s)
            short_sig = (mom_s and not ich_l) or (ich_s and not mom_l)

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
    print("🧪 AUDITORÍA CUANTITATIVA INSTITUCIONAL v2.1: #58 USDCHF MomST + Ichimoku OR_NE (H4)")
    print("=" * 80)

    results = []

    for pair, yf_sym in FOREX_PAIRS.items():
        df_raw = download_forex_h4(pair, yf_sym)
        if df_raw is None or len(df_raw) < 150:
            continue

        split_date = df_raw.index.max() - timedelta(days=365)
        train_df = df_raw[df_raw.index < split_date].copy()
        test_df = df_raw[df_raw.index >= split_date].copy()

        is_trades = simulate_usdchf_ichimoku_momst(train_df)
        oos_trades = simulate_usdchf_ichimoku_momst(test_df)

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
            'Timeframe': '4H',
            'Config': 'MomST + Ichimoku OR_NE',
            'SL Multiplier': 1.5,
            'TP Multiplier': 2.5,
            'Timeout': '60 barras H4',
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
        "strategy_name": "USDCHF_Ichimoku_MomST_H4",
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

    readme_content = f"""# #58: USDCHF — MomST + Ichimoku OR_NE (H4)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Trend Following / Confluencia
- **Timeframe:** H4 (4 Horas)
- **Pares Validados (Double Gate):** `{len(val_pairs)}/10` ({', '.join(val_pairs) if val_pairs else 'Ninguno'})

---

## 📊 Tabla de Resultados Detallada

{df_to_md(df_out)}
"""
    (OUTPUT_DIR / 'README.md').write_text(readme_content, encoding='utf-8')

    # Generar Pine Script v6
    pine_code = """//@version=6
strategy("USDCHF — MomST + Ichimoku OR_NE Strategy (H4)", overlay=true, calc_on_every_tick=true, process_orders_on_close=true, initial_capital=10000, default_qty_type=strategy.percent_of_equity, default_qty_value=100, commission_type=strategy.commission.percent, commission_value=0.008)

// ============================================================================
// CONFIGURACIÓN DE PARÁMETROS Y MONEDAS VALIDADAS (RISK FILTER V2.1)
// ============================================================================

string sym = syminfo.ticker
bool is_valid_pair = (sym == "USDCHF" or sym == "USDCHF=X" or sym == "FX:USDCHF" or (syminfo.basecurrency == "USD" and syminfo.currency == "CHF"))

var float sl_m = 1.5
var float tp_m = 2.5
var int max_bars = 60

// Supertrend
[supertrend, direction] = ta.supertrend(3.0, 10)
roc_v = ta.roc(close, 7)

mom_l = (roc_v > 0) and (direction < 0)
mom_s = (roc_v < 0) and (direction > 0)

// Ichimoku Cloud
tenkan = (ta.highest(high, 9) + ta.lowest(low, 9)) / 2.0
kijun = (ta.highest(high, 26) + ta.lowest(low, 26)) / 2.0
senkou_a = (tenkan + kijun) / 2.0
senkou_b = (ta.highest(high, 52) + ta.lowest(low, 52)) / 2.0

ich_l = (close > senkou_a) and (close > senkou_b) and (tenkan > kijun)
ich_s = (close < senkou_a) and (close < senkou_b) and (tenkan < kijun)

// OR_NE Logic
long_sig = (mom_l and not ich_s) or (ich_l and not mom_s)
short_sig = (mom_s and not ich_l) or (ich_s and not mom_l)

atr_v = ta.atr(14)
sl_dist = sl_m * atr_v
valid_sl = (sl_dist > 0) and (sl_dist <= close * 0.25)

// Filtro Horario: Solo Martes, Miércoles y Jueves
tue_wed_thu = (dayofweek == dayofweek.tuesday or dayofweek == dayofweek.wednesday or dayofweek == dayofweek.thursday)

if valid_sl and is_valid_pair and tue_wed_thu
    if long_sig
        strategy.entry("Long", strategy.long)
        strategy.exit("Exit Long", from_entry="Long", stop=close - sl_dist, limit=close + (tp_m * atr_v))
    if short_sig
        strategy.entry("Short", strategy.short)
        strategy.exit("Exit Short", from_entry="Short", stop=close + sl_dist, limit=close - (tp_m * atr_v))

// Timeout de seguridad
if strategy.opentrades > 0
    int open_bar = strategy.opentrades.entry_bar_index(0)
    if not na(open_bar) and (bar_index - open_bar) >= max_bars
        strategy.close_all(comment="Timeout 60b")

plot(direction < 0 ? supertrend : na, "Supertrend Bull", color=color.green, style=plot.style_linebr)
plot(direction > 0 ? supertrend : na, "Supertrend Bear", color=color.red, style=plot.style_linebr)
plot(senkou_a, "Senkou A", color=color.aqua)
plot(senkou_b, "Senkou B", color=color.maroon)
"""
    (OUTPUT_DIR / 'usdchf_ichimoku_momst_strategy_completa_0.pine').write_text(pine_code, encoding='utf-8')
    print("\n✅ Auditoría de #58 completada.")

if __name__ == '__main__':
    main()
