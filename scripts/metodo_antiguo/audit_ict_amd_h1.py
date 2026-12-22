#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor de Auditoría Cuantitativa — #60: ICT Power of 3 — AMD (Acumulación/Manipulación/Distribución) (H1)
Aplica el Filtro de Riesgo Institucional v2.1 (Double Gate IS/OOS) sobre Forex, Oro y Crypto:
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
OUTPUT_DIR = ROOT / 'estrategias' / 'metodo_antiguo/ict_power_of_3_amd_h1'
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

def download_h1(pair, yf_symbol):
    cache_file = ROOT / 'scratch' / f'{pair.lower()}_h1_yfinance.csv'
    if cache_file.exists():
        df = pd.read_csv(cache_file, index_col=0)
        df.index = pd.to_datetime(df.index, utc=True)
        if len(df) > 500:
            return df

    print(f"Descargando datos históricos {pair} ({yf_symbol}) en H1...")
    try:
        ticker = yf.Ticker(yf_symbol)
        df = ticker.history(period="730d", interval="1h")
        if df is not None and not df.empty:
            df.columns = [c.lower() for c in df.columns]
            df = df[['open', 'high', 'low', 'close', 'volume']].dropna()
            df.index = pd.to_datetime(df.index, utc=True)
            df.to_csv(cache_file)
            return df
    except Exception as e:
        print(f"Error descargando {pair}: {e}")
    return None

def simulate_ict_amd(df, tp_mult=2.0, max_bars=16):
    df = df.copy()
    close = df['close']
    high = df['high']
    low = df['low']

    df['hour'] = df.index.hour
    df['date'] = df.index.date

    # Agrupar por día para identificar sesiones
    # Acumulación Asia: 00:00 - 07:00 UTC
    # Manipulación Londres: 07:00 - 10:00 UTC
    # Distribución NY: 12:00 - 20:00 UTC

    trades = []
    days = df['date'].unique()

    for d in days:
        day_df = df[df['date'] == d]
        if len(day_df) < 12:
            continue

        asia_bars = day_df[(day_df['hour'] >= 0) & (day_df['hour'] < 7)]
        if len(asia_bars) < 4:
            continue

        asia_high = asia_bars['high'].max()
        asia_low = asia_bars['low'].min()
        range_size = asia_high - asia_low

        if range_size <= 0:
            continue

        london_bars = day_df[(day_df['hour'] >= 7) & (day_df['hour'] < 11)]
        if len(london_bars) == 0:
            continue

        # Check manipulation sweep
        sweep_low = (london_bars['low'] < asia_low).any()
        sweep_high = (london_bars['high'] > asia_high).any()

        # Si barre ambos, es día de alta volatilidad/indecisión
        if sweep_low and sweep_high:
            continue

        direction = None
        entry_idx = 0
        entry_p = 0.0
        sl_p = 0.0
        tp_p = 0.0

        if sweep_low:
            # Sweep del mínimo en Londres -> Manipulación bajista -> Entrada LONG para distribución alcista
            # Entrada al recuperar asia_low o cierre de barra de manipulación
            direction = 'LONG'
            manip_low = london_bars['low'].min()
            sl_p = manip_low
            # Primera barra tras manipulación
            exec_bars = day_df[day_df['hour'] >= 9]
            if len(exec_bars) == 0:
                continue
            entry_p = exec_bars.iloc[0]['open']
            tp_p = entry_p + tp_mult * range_size
            risk_dist = entry_p - sl_p

        elif sweep_high:
            # Sweep del máximo en Londres -> Manipulación alcista -> Entrada SHORT
            direction = 'SHORT'
            manip_high = london_bars['high'].max()
            sl_p = manip_high
            exec_bars = day_df[day_df['hour'] >= 9]
            if len(exec_bars) == 0:
                continue
            entry_p = exec_bars.iloc[0]['open']
            tp_p = entry_p - tp_mult * range_size
            risk_dist = sl_p - entry_p

        if direction and risk_dist > 0 and risk_dist <= (entry_p * 0.25):
            # Simular trade dentro del día
            sub_df = day_df[day_df.index >= exec_bars.index[0]]
            hit_tp = False
            hit_sl = False
            bars_held = 0

            for _, bar in sub_df.iterrows():
                bars_held += 1
                if direction == 'LONG':
                    if bar['high'] >= tp_p:
                        hit_tp = True
                        break
                    elif bar['low'] <= sl_p:
                        hit_sl = True
                        break
                else:
                    if bar['low'] <= tp_p:
                        hit_tp = True
                        break
                    elif bar['high'] >= sl_p:
                        hit_sl = True
                        break

            if hit_tp:
                pnl_r = (tp_mult * range_size) / risk_dist
                trades.append({'pnl_r': pnl_r, 'res': 'TP', 'bars': bars_held, 'dir': direction})
            elif hit_sl:
                trades.append({'pnl_r': -1.0, 'res': 'SL', 'bars': bars_held, 'dir': direction})
            else:
                last_p = sub_df.iloc[-1]['close']
                diff = (last_p - entry_p) if direction == 'LONG' else (entry_p - last_p)
                pnl_r = diff / risk_dist
                trades.append({'pnl_r': pnl_r, 'res': 'TIMEOUT', 'bars': bars_held, 'dir': direction})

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
    print("🧪 AUDITORÍA CUANTITATIVA INSTITUCIONAL v2.1: #60 ICT Power of 3 — AMD (H1)")
    print("=" * 80)

    results = []

    for pair, yf_sym in ASSETS.items():
        df_raw = download_h1(pair, yf_sym)
        if df_raw is None or len(df_raw) < 300:
            continue

        split_date = df_raw.index.max() - timedelta(days=365)
        train_df = df_raw[df_raw.index < split_date].copy()
        test_df = df_raw[df_raw.index >= split_date].copy()

        is_trades = simulate_ict_amd(train_df)
        oos_trades = simulate_ict_amd(test_df)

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
            'Timeframe': '1H',
            'Config': 'Asia 0-7h -> London Sweep 7-10h -> NY Dist',
            'TP Multiplier': 2.0,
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
        "strategy_name": "ICT_Power_Of_3_AMD_H1",
        "timeframe": "1h",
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

    readme_content = f"""# #60: ICT Power of 3 — AMD (H1)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Smart Money Concepts / Sesiones
- **Timeframe:** H1 (1 Hora)
- **Pares Validados (Double Gate):** `{len(val_pairs)}/10` ({', '.join(val_pairs) if val_pairs else 'Ninguno'})

---

## 📊 Tabla de Resultados Detallada

{df_to_md(df_out)}
"""
    (OUTPUT_DIR / 'README.md').write_text(readme_content, encoding='utf-8')

    # Generar Pine Script v6
    pine_code = """//@version=6
strategy("ICT Power of 3 — AMD Strategy (H1)", overlay=true, calc_on_every_tick=true, process_orders_on_close=true, initial_capital=10000, default_qty_type=strategy.percent_of_equity, default_qty_value=100, commission_type=strategy.commission.percent, commission_value=0.008)

// ============================================================================
// CONFIGURACIÓN DE SESIONES ICT AMD
// ============================================================================

var float asia_h = na
var float asia_l = na
var float manip_l = na
var float manip_h = na
var bool sweep_l = false
var bool sweep_h = false

int cur_h = hour(time, "UTC")
int cur_d = dayofmonth(time, "UTC")
var int last_d = na

if cur_d != last_d
    last_d := cur_d
    asia_h := na
    asia_l := na
    manip_l := na
    manip_h := na
    sweep_l := false
    sweep_h := false

// Acumulación Asia (00:00 - 07:00 UTC)
if cur_h >= 0 and cur_h < 7
    asia_h := na(asia_h) ? high : math.max(asia_h, high)
    asia_l := na(asia_l) ? low : math.min(asia_l, low)

// Manipulación Londres (07:00 - 10:00 UTC)
if cur_h >= 7 and cur_h < 10 and not na(asia_h) and not na(asia_l)
    if low < asia_l
        sweep_l := true
        manip_l := na(manip_l) ? low : math.min(manip_l, low)
    if high > asia_h
        sweep_h := true
        manip_h := na(manip_h) ? high : math.max(manip_h, high)

// Distribución NY (Entrada a partir de las 09:00 UTC)
range_size = asia_h - asia_l
valid_range = not na(range_size) and range_size > 0

long_sig = (cur_h == 9 or cur_h == 10) and sweep_l and not sweep_h and valid_range and strategy.position_size == 0
short_sig = (cur_h == 9 or cur_h == 10) and sweep_h and not sweep_l and valid_range and strategy.position_size == 0

if long_sig
    sl_p = manip_l
    tp_p = close + 2.0 * range_size
    sl_dist = close - sl_p
    if sl_dist > 0 and sl_dist <= close * 0.25
        strategy.entry("Long", strategy.long)
        strategy.exit("Exit Long", from_entry="Long", stop=sl_p, limit=tp_p)

if short_sig
    sl_p = manip_h
    tp_p = close - 2.0 * range_size
    sl_dist = sl_p - close
    if sl_dist > 0 and sl_dist <= close * 0.25
        strategy.entry("Short", strategy.short)
        strategy.exit("Exit Short", from_entry="Short", stop=sl_p, limit=tp_p)

plot(asia_h, "Asia High", color=color.red, style=plot.style_linebr)
plot(asia_l, "Asia Low", color=color.green, style=plot.style_linebr)
"""
    (OUTPUT_DIR / 'ict_power_of_3_amd_strategy_completa_0.pine').write_text(pine_code, encoding='utf-8')
    print("\n✅ Auditoría de #60 completada.")

if __name__ == '__main__':
    main()
