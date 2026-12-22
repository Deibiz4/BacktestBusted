#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor de Auditoría Cuantitativa — #95: RSI Extremos + Divergencia (H4)
Mean reversion pura (sin filtro de tendencia, a diferencia de #27 RSI Divergencia en Cripto que exige
continuación de momentum): RSI(14) en zona extrema (<35 o >65) + divergencia precio/RSI sobre ventana móvil
-> reversión a la media con TP corto.
Aplica el Filtro de Riesgo Institucional v2.1 (Double Gate IS/OOS):
  - IS PF >= 1.05, IS Trades >= 30, IS PnL > 0
  - OOS Calmar >= 1.50, OOS PF >= 1.10, OOS WR >= 38%, OOS MaxDD <= 8.0R, OOS MaxStreak <= 6, OOS Trades >= 20
"""
import sys
import json
from pathlib import Path
from datetime import timedelta
import pandas as pd
import numpy as np

if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).resolve().parent.parent.parent
OUTPUT_DIR = ROOT / 'estrategias' / 'metodo_antiguo/rsi_extremos_divergencia_h4'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

WATCHLIST_PATH = ROOT / 'estrategias' / 'watchlist_maestro.json'
with open(WATCHLIST_PATH, 'r', encoding='utf-8') as f:
    WATCHLIST = json.load(f)

COINS = [a['symbol'] for a in WATCHLIST.get('activos', [])]
if not COINS:
    COINS = ['BTC', 'ETH', 'SOL', 'BNB', 'XRP', 'ADA', 'DOGE', 'AVAX', 'LINK', 'SUI']

DIV_LOOKBACK = 10
RSI_OVERSOLD = 35.0
RSI_OVERBOUGHT = 65.0
SL_MULT = 1.5
TP_MULT = 2.0
MAX_BARS = 12


def load_data_h4(symbol):
    cache_dirs = [ROOT / 'scratch' / 'data_1h', ROOT / 'scratch' / 'data_1h_futures_cvd', ROOT / 'scratch']
    file_path = None
    for c_dir in cache_dirs:
        if not c_dir.exists():
            continue
        for name in (f"{symbol.upper()}USDT_1h.csv", f"{symbol.upper()}USDT_1h_cvd.csv", f"{symbol.lower()}_1h.csv"):
            p = c_dir / name
            if p.exists():
                file_path = p
                break
        if file_path:
            break
    if not file_path:
        return None

    df = pd.read_csv(file_path)
    if 'timestamp' in df.columns:
        df['dt'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
    elif 'open_time' in df.columns:
        df['dt'] = pd.to_datetime(df['open_time'], utc=True)
    elif 'time' in df.columns:
        df['dt'] = pd.to_datetime(df['time'], utc=True)
    else:
        df['dt'] = pd.to_datetime(df.iloc[:, 0], utc=True)

    for c in ('open', 'high', 'low', 'close'):
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce')

    df = df.dropna(subset=['open', 'high', 'low', 'close']).set_index('dt').sort_index()
    if len(df) < 500:
        return None

    df_4h = df.resample('4h').agg({'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last'}).dropna()
    return df_4h


def calc_indicators(df):
    df = df.copy()
    delta = df['close'].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / 14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / 14, adjust=False).mean()
    rs = avg_gain / (avg_loss + 1e-9)
    df['rsi'] = 100 - (100 / (1 + rs))

    df['close_min_prev'] = df['close'].shift(1).rolling(DIV_LOOKBACK).min()
    df['close_max_prev'] = df['close'].shift(1).rolling(DIV_LOOKBACK).max()
    df['rsi_min_prev'] = df['rsi'].shift(1).rolling(DIV_LOOKBACK).min()
    df['rsi_max_prev'] = df['rsi'].shift(1).rolling(DIV_LOOKBACK).max()

    c1 = df['close'].shift(1)
    tr = pd.concat([df['high'] - df['low'], (df['high'] - c1).abs(), (df['low'] - c1).abs()], axis=1).max(axis=1)
    df['atr14'] = tr.rolling(14).mean()
    return df


def simulate(df):
    df = calc_indicators(df)
    trades = []
    in_trade = False
    direction = None
    entry_p = entry_idx = sl_p = tp_p = 0.0

    for i in range(len(df)):
        row = df.iloc[i]
        high_p, low_p, atr = row['high'], row['low'], row['atr14']

        if in_trade:
            bars_held = i - entry_idx
            hit_tp = hit_sl = False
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
                trades.append({'pnl_r': TP_MULT / SL_MULT, 'res': 'TP'})
                in_trade = False
            elif hit_sl:
                trades.append({'pnl_r': -1.0, 'res': 'SL'})
                in_trade = False
            elif bars_held >= MAX_BARS:
                curr_p = row['close']
                diff = (curr_p - entry_p) if direction == 'LONG' else (entry_p - curr_p)
                risk_amt = SL_MULT * atr if not pd.isna(atr) else np.nan
                pnl_r = diff / (risk_amt + 1e-9) if not pd.isna(risk_amt) else 0.0
                trades.append({'pnl_r': pnl_r, 'res': 'TIMEOUT'})
                in_trade = False

        if not in_trade:
            if pd.isna(atr) or pd.isna(row['rsi']) or pd.isna(row['close_min_prev']) or pd.isna(row['rsi_min_prev']):
                continue

            bull_div = (row['close'] <= row['close_min_prev']) and (row['rsi'] > row['rsi_min_prev']) and (row['rsi'] < RSI_OVERSOLD)
            bear_div = (row['close'] >= row['close_max_prev']) and (row['rsi'] < row['rsi_max_prev']) and (row['rsi'] > RSI_OVERBOUGHT)

            if bull_div or bear_div:
                direction = 'LONG' if bull_div else 'SHORT'
                entry_p = row['close']
                entry_idx = i
                risk_amt = SL_MULT * atr
                if risk_amt <= 0 or risk_amt > (entry_p * 0.25):
                    continue
                sl_p = entry_p - risk_amt if direction == 'LONG' else entry_p + risk_amt
                tp_p = entry_p + (TP_MULT * atr) if direction == 'LONG' else entry_p - (TP_MULT * atr)
                in_trade = True

    return pd.DataFrame(trades)


def compute_metrics(trades_df):
    if trades_df.empty:
        return {'n': 0, 'wr': 0.0, 'pf': 0.0, 'pnl': 0.0, 'maxdd': 0.0, 'streak': 0, 'calmar': 0.0}
    n = len(trades_df)
    pnl_series = trades_df['pnl_r']
    wins = pnl_series[pnl_series > 0]
    losses = pnl_series[pnl_series < 0].abs()
    wr = (len(wins) / n) * 100.0
    gross_win = wins.sum()
    gross_loss = losses.sum()
    pf = (gross_win / (gross_loss + 1e-9)) if gross_loss > 0 else (99.0 if gross_win > 0 else 0.0)
    pnl = pnl_series.sum()
    cum = pnl_series.cumsum()
    peak = cum.cummax()
    dd = peak - cum
    maxdd = dd.max() if not dd.empty else 0.0
    streak = max_streak = 0
    for p in pnl_series:
        if p <= 0:
            streak += 1
            max_streak = max(max_streak, streak)
        else:
            streak = 0
    calmar = (pnl / maxdd) if maxdd > 0 else (pnl if pnl > 0 else 0.0)
    return {'n': n, 'wr': round(wr, 2), 'pf': round(pf, 2), 'pnl': round(pnl, 2),
            'maxdd': round(maxdd, 2), 'streak': max_streak, 'calmar': round(calmar, 2)}


def main():
    print("=" * 80)
    print("AUDITORIA CUANTITATIVA INSTITUCIONAL v2.1: #95 RSI Extremos + Divergencia (H4)")
    print("=" * 80)

    results = []
    for sym in COINS:
        df_4h = load_data_h4(sym)
        if df_4h is None or len(df_4h) < 200:
            continue

        split_date = df_4h.index.max() - timedelta(days=365)
        train = df_4h[df_4h.index < split_date].copy()
        test = df_4h[df_4h.index >= (split_date - timedelta(hours=DIV_LOOKBACK * 4))].copy()

        is_trades = simulate(train)
        oos_trades = simulate(test)
        m_is = compute_metrics(is_trades)
        m_oos = compute_metrics(oos_trades)

        pass_is = (m_is['n'] >= 30 and m_is['pf'] >= 1.05 and m_is['pnl'] > 0)
        pass_oos = (m_oos['n'] >= 20 and m_oos['wr'] >= 38.0 and m_oos['maxdd'] <= 8.0 and m_oos['streak'] <= 6
                    and m_oos['calmar'] >= 1.50 and m_oos['pf'] >= 1.10 and m_oos['pnl'] > 0)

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

        print(f"  • {sym:<7} | IS PF={m_is['pf']:<5} (N={m_is['n']}) | OOS PF={m_oos['pf']:<5} WR={m_oos['wr']}% Calmar={m_oos['calmar']} MaxDD={m_oos['maxdd']}R | {veredicto}")

        results.append({
            'Moneda': sym, 'Estado': estado, 'Direccion': 'Ambos (Longs + Shorts)', 'Timeframe': '4H',
            'Config': f'RSI14 extremo ({RSI_OVERSOLD}/{RSI_OVERBOUGHT}) + divergencia {DIV_LOOKBACK}b',
            'SL Multiplier': SL_MULT, 'TP Multiplier': TP_MULT, 'Timeout': f'{MAX_BARS} barras H4',
            'IS Trades': m_is['n'], 'IS WR (%)': m_is['wr'], 'IS PF': m_is['pf'], 'IS PnL (R)': m_is['pnl'],
            'IS MaxDD (R)': m_is['maxdd'], 'IS MaxStreak': m_is['streak'], 'IS Calmar': m_is['calmar'],
            'OOS Trades': m_oos['n'], 'OOS WR (%)': m_oos['wr'], 'OOS PF': m_oos['pf'], 'OOS PnL(R)': m_oos['pnl'],
            'OOS MaxDD(R)': m_oos['maxdd'], 'OOS MaxStreak': m_oos['streak'], 'OOS Calmar': m_oos['calmar'],
            'Veredicto': veredicto
        })

    df_out = pd.DataFrame(results)
    csv_out = OUTPUT_DIR / 'monedas_validadas_y_descartadas.csv'
    df_out.to_csv(csv_out, index=False, encoding='utf-8')

    val_pairs = df_out[df_out['Veredicto'] == 'PASADO (Robusta)']['Moneda'].tolist() if not df_out.empty else []

    cfg = {
        "strategy_name": "RSI_Extremos_Divergencia_H4",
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

    total = len(df_out)
    readme_content = f"""# #95: RSI Extremos + Divergencia (H4)

## Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Mean Reversion
- **Timeframe:** H4
- **Lógica:** Reversión a la media pura (sin filtro de tendencia, a diferencia de #27 RSI Divergencia en Cripto que exige continuación). RSI(14) en zona extrema (<{RSI_OVERSOLD} o >{RSI_OVERBOUGHT}) + divergencia precio/RSI sobre ventana móvil de {DIV_LOOKBACK} barras. TP corto (2.0x ATR) buscando el retroceso hacia la media.
- **Pares Validados (Double Gate):** `{len(val_pairs)}/{total}` ({', '.join(val_pairs) if val_pairs else 'Ninguno'})

---

## Tabla de Resultados Detallada

{df_to_md(df_out)}
"""
    (OUTPUT_DIR / 'README.md').write_text(readme_content, encoding='utf-8')

    pine_code = """//@version=6
strategy("RSI Extremos + Divergencia (H4)", overlay=false, calc_on_every_tick=true, process_orders_on_close=true, initial_capital=10000, default_qty_type=strategy.percent_of_equity, default_qty_value=100, commission_type=strategy.commission.percent, commission_value=0.008)

var int div_lookback = 10
var float rsi_os = 35.0
var float rsi_ob = 65.0
var float sl_m = 1.5
var float tp_m = 2.0
var int max_bars = 12

rsi_v = ta.rsi(close, 14)
close_min_prev = ta.lowest(close[1], div_lookback)
close_max_prev = ta.highest(close[1], div_lookback)
rsi_min_prev = ta.lowest(rsi_v[1], div_lookback)
rsi_max_prev = ta.highest(rsi_v[1], div_lookback)

bull_div = (close <= close_min_prev) and (rsi_v > rsi_min_prev) and (rsi_v < rsi_os)
bear_div = (close >= close_max_prev) and (rsi_v < rsi_max_prev) and (rsi_v > rsi_ob)

atr_v = ta.atr(14)
sl_dist = sl_m * atr_v
valid_sl = (sl_dist > 0) and (sl_dist <= close * 0.25)

if valid_sl
    if bull_div
        strategy.entry("Long", strategy.long)
        strategy.exit("Exit Long", from_entry="Long", stop=close - sl_dist, limit=close + (tp_m * atr_v))
    if bear_div
        strategy.entry("Short", strategy.short)
        strategy.exit("Exit Short", from_entry="Short", stop=close + sl_dist, limit=close - (tp_m * atr_v))

if strategy.opentrades > 0
    int open_bar = strategy.opentrades.entry_bar_index(0)
    if not na(open_bar) and (bar_index - open_bar) >= max_bars
        strategy.close_all(comment="Timeout 12b")

plot(rsi_v, "RSI 14", color=color.purple)
hline(rsi_os, "Oversold", color=color.green)
hline(rsi_ob, "Overbought", color=color.red)
"""
    (OUTPUT_DIR / 'rsi_extremos_divergencia_strategy_completa_0.pine').write_text(pine_code, encoding='utf-8')
    print("\nAuditoría de #95 completada.")


if __name__ == '__main__':
    main()
