#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor de Auditoría Cuantitativa — #81: London Session Breakout (H1)
Rango de apertura de Londres (07:00-08:00 UTC) + ruptura del rango durante el resto de la sesión europea
(08:00-16:00 UTC). Distinta de #1 (London Session Breakout H1 Crypto, ya descartada) por usar ruptura de
rango horario puro en vez del filtro Keltner de `backtest_london_orb_keltner.py`.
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
OUTPUT_DIR = ROOT / 'estrategias' / 'metodo_antiguo/london_session_breakout_h1'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

WATCHLIST_PATH = ROOT / 'estrategias' / 'watchlist_maestro.json'
with open(WATCHLIST_PATH, 'r', encoding='utf-8') as f:
    WATCHLIST = json.load(f)

COINS = [a['symbol'] for a in WATCHLIST.get('activos', [])]
if not COINS:
    COINS = ['BTC', 'ETH', 'SOL', 'BNB', 'XRP', 'ADA', 'DOGE', 'AVAX', 'LINK', 'SUI']

RANGE_START_H = 7
RANGE_END_H = 8
SESSION_END_H = 16
SL_MULT = 1.0
TP_MULT = 2.0
MAX_BARS = 8


def load_data_h1(symbol):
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
    return df.reset_index()


def precalc_signals(df):
    df = df.copy()
    df['hour'] = df['dt'].dt.hour
    df['date'] = df['dt'].dt.date

    c1 = df['close'].shift(1)
    tr = pd.concat([df['high'] - df['low'], (df['high'] - c1).abs(), (df['low'] - c1).abs()], axis=1).max(axis=1)
    df['atr14'] = tr.ewm(alpha=1 / 14, adjust=False).mean()

    n = len(df)
    sig_long = np.zeros(n, dtype=bool)
    sig_short = np.zeros(n, dtype=bool)

    range_high = range_low = np.nan
    already_traded = False
    hour = df['hour'].to_numpy()
    date = df['date'].to_numpy()
    high = df['high'].to_numpy()
    low = df['low'].to_numpy()
    close = df['close'].to_numpy()

    for i in range(n):
        if hour[i] == RANGE_START_H:
            range_high, range_low = high[i], low[i]
            already_traded = False
        elif RANGE_START_H < hour[i] <= SESSION_END_H and not already_traded and not np.isnan(range_high):
            if close[i] > range_high:
                sig_long[i] = True
                already_traded = True
            elif close[i] < range_low:
                sig_short[i] = True
                already_traded = True

    df['sig_long'] = sig_long
    df['sig_short'] = sig_short
    return df


def simulate(df):
    df = precalc_signals(df)
    close = df['close'].to_numpy()
    high = df['high'].to_numpy()
    low = df['low'].to_numpy()
    open_p = df['open'].to_numpy()
    atr = df['atr14'].to_numpy()
    sig_l = df['sig_long'].to_numpy()
    sig_s = df['sig_short'].to_numpy()
    n = len(df)

    trades = []
    in_trade = False
    direction = entry_p = entry_idx = sl_p = tp_p = None

    for i in range(20, n):
        if in_trade:
            bars_held = i - entry_idx
            hit_tp = hit_sl = False
            if direction == 'LONG':
                if high[i] >= tp_p:
                    hit_tp = True
                elif low[i] <= sl_p:
                    hit_sl = True
            else:
                if low[i] <= tp_p:
                    hit_tp = True
                elif high[i] >= sl_p:
                    hit_sl = True

            if hit_tp:
                trades.append({'pnl_r': TP_MULT / SL_MULT})
                in_trade = False
            elif hit_sl:
                trades.append({'pnl_r': -1.0})
                in_trade = False
            elif bars_held >= MAX_BARS:
                cur_atr = atr[entry_idx]
                diff = (close[i] - entry_p) if direction == 'LONG' else (entry_p - close[i])
                pnl_r = diff / (SL_MULT * cur_atr + 1e-9) if not pd.isna(cur_atr) else 0.0
                trades.append({'pnl_r': pnl_r})
                in_trade = False

        if not in_trade:
            cur_atr = atr[i]
            if pd.isna(cur_atr) or cur_atr <= 0:
                continue
            if sig_l[i]:
                entry_p = close[i]
                risk_amt = SL_MULT * cur_atr
                if 0 < risk_amt <= (entry_p * 0.25):
                    direction, sl_p, tp_p, in_trade, entry_idx = 'LONG', entry_p - risk_amt, entry_p + (TP_MULT * cur_atr), True, i
            elif sig_s[i]:
                entry_p = close[i]
                risk_amt = SL_MULT * cur_atr
                if 0 < risk_amt <= (entry_p * 0.25):
                    direction, sl_p, tp_p, in_trade, entry_idx = 'SHORT', entry_p + risk_amt, entry_p - (TP_MULT * cur_atr), True, i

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
    print("AUDITORIA CUANTITATIVA INSTITUCIONAL v2.1: #81 London Session Breakout (H1)")
    print("=" * 80)

    results = []
    for sym in COINS:
        df_h1 = load_data_h1(sym)
        if df_h1 is None or len(df_h1) < 500:
            continue

        cutoff = df_h1['dt'].max() - timedelta(days=365)
        train = df_h1[df_h1['dt'] < cutoff].reset_index(drop=True)
        test = df_h1[df_h1['dt'] >= (cutoff - timedelta(days=2))].reset_index(drop=True)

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
            'Moneda': sym, 'Estado': estado, 'Direccion': 'Ambos (Longs + Shorts)', 'Timeframe': '1H',
            'Config': f'Rango {RANGE_START_H}-{RANGE_END_H}h UTC, ruptura hasta {SESSION_END_H}h UTC',
            'SL Multiplier': SL_MULT, 'TP Multiplier': TP_MULT, 'Timeout': f'{MAX_BARS} barras H1',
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
        "strategy_name": "London_Session_Breakout_H1",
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

    total = len(df_out)
    readme_content = f"""# #81: London Session Breakout (H1)

## Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Sesión / Horario
- **Timeframe:** H1
- **Lógica:** Rango de apertura de Londres ({RANGE_START_H}:00-{RANGE_END_H}:00 UTC) + ruptura del rango durante el resto de la sesión europea (hasta las {SESSION_END_H}:00 UTC), una única señal por día. Distinta de #1 (London Session Breakout H1 Crypto, ya descartada) por usar ruptura de rango horario puro en vez del filtro Keltner.
- **Pares Validados (Double Gate):** `{len(val_pairs)}/{total}` ({', '.join(val_pairs) if val_pairs else 'Ninguno'})

---

## Tabla de Resultados Detallada

{df_to_md(df_out)}
"""
    (OUTPUT_DIR / 'README.md').write_text(readme_content, encoding='utf-8')

    pine_code = """//@version=6
strategy("London Session Breakout (H1)", overlay=true, calc_on_every_tick=true, process_orders_on_close=true, initial_capital=10000, default_qty_type=strategy.percent_of_equity, default_qty_value=100, commission_type=strategy.commission.percent, commission_value=0.008)

var int range_start_h = 7
var int range_end_h = 8
var int session_end_h = 16
var float sl_m = 1.0
var float tp_m = 2.0
var int max_bars = 8

var float range_high = na
var float range_low = na
var bool already_traded = false

h = hour(time, "UTC")

if h == range_start_h
    range_high := high
    range_low := low
    already_traded := false

long_sig = (h > range_start_h) and (h <= session_end_h) and not already_traded and not na(range_high) and (close > range_high)
short_sig = (h > range_start_h) and (h <= session_end_h) and not already_traded and not na(range_high) and (close < range_low)

atr_v = ta.atr(14)
sl_dist = sl_m * atr_v
valid_sl = (sl_dist > 0) and (sl_dist <= close * 0.25)

if valid_sl
    if long_sig
        strategy.entry("Long", strategy.long)
        strategy.exit("Exit Long", from_entry="Long", stop=close - sl_dist, limit=close + (tp_m * atr_v))
        already_traded := true
    if short_sig
        strategy.entry("Short", strategy.short)
        strategy.exit("Exit Short", from_entry="Short", stop=close + sl_dist, limit=close - (tp_m * atr_v))
        already_traded := true

if strategy.opentrades > 0
    int open_bar = strategy.opentrades.entry_bar_index(0)
    if not na(open_bar) and (bar_index - open_bar) >= max_bars
        strategy.close_all(comment="Timeout 8b")
"""
    (OUTPUT_DIR / 'london_session_breakout_strategy_completa_0.pine').write_text(pine_code, encoding='utf-8')
    print("\nAuditoría de #81 completada.")


if __name__ == '__main__':
    main()
