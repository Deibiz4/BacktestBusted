#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor de Auditoría Cuantitativa — #94: Multi-TF Bias (HTF) + SMC Entry (LTF) (Multi-TF: D1 bias -> H4 entry)
Sesgo direccional en Higher Timeframe (D1: EMA50 vs EMA200) filtra únicamente entradas de estructura de mercado
(ruptura de swing / BOS) a favor de esa tendencia en Lower Timeframe (H4).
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
OUTPUT_DIR = ROOT / 'estrategias' / 'metodo_antiguo/multitf_bias_smc_h4'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

WATCHLIST_PATH = ROOT / 'estrategias' / 'watchlist_maestro.json'
with open(WATCHLIST_PATH, 'r', encoding='utf-8') as f:
    WATCHLIST = json.load(f)

COINS = [a['symbol'] for a in WATCHLIST.get('activos', [])]
if not COINS:
    COINS = ['BTC', 'ETH', 'SOL', 'BNB', 'XRP', 'ADA', 'DOGE', 'AVAX', 'LINK', 'SUI']

PIVOT_LEN = 3
SL_MULT = 1.5
TP_MULT = 3.0
MAX_BARS = 20


def load_data_d1_h4(symbol):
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
        return None, None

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
        return None, None

    df_4h = df.resample('4h').agg({'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last'}).dropna()
    df_d1 = df.resample('1D').agg({'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last'}).dropna()
    return df_d1, df_4h


def calc_d1_bias(df_d1):
    df_d1 = df_d1.copy()
    ema50 = df_d1['close'].ewm(span=50, adjust=False).mean()
    ema200 = df_d1['close'].ewm(span=200, adjust=False).mean()
    df_d1['bias'] = np.where(ema50 > ema200, 1, np.where(ema50 < ema200, -1, 0))
    return df_d1


def calc_h4_swings_atr(df_4h):
    df = df_4h.copy()
    high = df['high'].to_numpy()
    low = df['low'].to_numpy()
    n = len(df)
    swing_highs = np.full(n, np.nan)
    swing_lows = np.full(n, np.nan)
    for i in range(PIVOT_LEN, n - PIVOT_LEN):
        h_cand, l_cand = high[i], low[i]
        if all(h_cand >= high[i - k] for k in range(1, PIVOT_LEN + 1)) and all(h_cand >= high[i + k] for k in range(1, PIVOT_LEN + 1)):
            swing_highs[i + PIVOT_LEN] = h_cand
        if all(l_cand <= low[i - k] for k in range(1, PIVOT_LEN + 1)) and all(l_cand <= low[i + k] for k in range(1, PIVOT_LEN + 1)):
            swing_lows[i + PIVOT_LEN] = l_cand
    df['swing_high'] = swing_highs
    df['swing_low'] = swing_lows

    c1 = df['close'].shift(1)
    tr = pd.concat([df['high'] - df['low'], (df['high'] - c1).abs(), (df['low'] - c1).abs()], axis=1).max(axis=1)
    df['atr14'] = tr.rolling(14).mean()
    return df


def simulate(df_d1, df_4h):
    df_d1 = calc_d1_bias(df_d1)
    df_4h = calc_h4_swings_atr(df_4h)

    bias_daily = df_d1['bias'].shift(1)
    df_4h = df_4h.copy()
    df_4h['date'] = df_4h.index.date
    df_4h['bias'] = df_4h['date'].map(bias_daily.groupby(bias_daily.index.date).last())
    df_4h['bias'] = df_4h['bias'].ffill().fillna(0)

    close = df_4h['close'].to_numpy()
    high = df_4h['high'].to_numpy()
    low = df_4h['low'].to_numpy()
    atr = df_4h['atr14'].to_numpy()
    bias = df_4h['bias'].to_numpy()
    n = len(df_4h)

    last_sh = last_sl = np.nan
    trades = []
    in_trade = False
    direction = entry_p = entry_idx = sl_p = tp_p = None

    for i in range(len(df_4h)):
        sh = df_4h['swing_high'].iloc[i]
        sl = df_4h['swing_low'].iloc[i]
        if not pd.isna(sh):
            last_sh = sh
        if not pd.isna(sl):
            last_sl = sl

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

            long_sig = (bias[i] == 1) and (not np.isnan(last_sh)) and (close[i] > last_sh) and (i > 0 and close[i - 1] <= last_sh)
            short_sig = (bias[i] == -1) and (not np.isnan(last_sl)) and (close[i] < last_sl) and (i > 0 and close[i - 1] >= last_sl)

            if long_sig or short_sig:
                direction = 'LONG' if long_sig else 'SHORT'
                entry_p = close[i]
                entry_idx = i
                risk_amt = SL_MULT * cur_atr
                if risk_amt <= 0 or risk_amt > (entry_p * 0.25):
                    continue
                sl_p = entry_p - risk_amt if direction == 'LONG' else entry_p + risk_amt
                tp_p = entry_p + (TP_MULT * cur_atr) if direction == 'LONG' else entry_p - (TP_MULT * cur_atr)
                in_trade = True
                if direction == 'LONG':
                    last_sh = np.nan
                else:
                    last_sl = np.nan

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
    print("AUDITORIA CUANTITATIVA INSTITUCIONAL v2.1: #94 Multi-TF Bias (D1) + SMC Entry (H4)")
    print("=" * 80)

    results = []
    for sym in COINS:
        df_d1, df_4h = load_data_d1_h4(sym)
        if df_d1 is None or df_4h is None or len(df_4h) < 300:
            continue

        split_date = df_4h.index.max() - timedelta(days=365)
        train_d1 = df_d1[df_d1.index < split_date].copy()
        train_4h = df_4h[df_4h.index < split_date].copy()
        test_d1 = df_d1[df_d1.index >= (split_date - timedelta(days=60))].copy()
        test_4h = df_4h[df_4h.index >= split_date].copy()

        is_trades = simulate(train_d1, train_4h)
        oos_trades = simulate(test_d1, test_4h)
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
            'Moneda': sym, 'Estado': estado, 'Direccion': 'Ambos (Longs + Shorts)', 'Timeframe': 'D1 bias -> H4 entry',
            'Config': f'D1 EMA50/EMA200 bias + H4 BOS swing pivot={PIVOT_LEN}',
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
        "strategy_name": "MultiTF_Bias_SMC_H4",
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
    readme_content = f"""# #94: Multi-TF Bias (HTF) + SMC Entry (LTF) (D1 -> H4)

## Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Multi-Timeframe
- **Timeframe:** Sesgo D1, entrada H4
- **Lógica:** Sesgo direccional en D1 (EMA50 vs EMA200, día previo cerrado para evitar lookahead) filtra únicamente entradas de estructura de mercado (BOS del último swing pivot={PIVOT_LEN}) a favor de esa tendencia en H4.
- **Pares Validados (Double Gate):** `{len(val_pairs)}/{total}` ({', '.join(val_pairs) if val_pairs else 'Ninguno'})

---

## Tabla de Resultados Detallada

{df_to_md(df_out)}
"""
    (OUTPUT_DIR / 'README.md').write_text(readme_content, encoding='utf-8')

    pine_code = """//@version=6
strategy("Multi-TF Bias (D1) + SMC Entry (H4)", overlay=true, calc_on_every_tick=true, process_orders_on_close=true, initial_capital=10000, default_qty_type=strategy.percent_of_equity, default_qty_value=100, commission_type=strategy.commission.percent, commission_value=0.008)

var int pivot_len = 3
var float sl_m = 1.5
var float tp_m = 3.0
var int max_bars = 20

[ema50_d1, ema200_d1] = request.security(syminfo.tickerid, "D", [ta.ema(close, 50), ta.ema(close, 200)])
bias = ema50_d1 > ema200_d1 ? 1 : (ema50_d1 < ema200_d1 ? -1 : 0)

swing_high = ta.pivothigh(high, pivot_len, pivot_len)
swing_low = ta.pivotlow(low, pivot_len, pivot_len)
var float last_sh = na
var float last_sl = na
if not na(swing_high)
    last_sh := swing_high
if not na(swing_low)
    last_sl := swing_low

long_sig = (bias == 1) and not na(last_sh) and (close > last_sh) and (close[1] <= last_sh)
short_sig = (bias == -1) and not na(last_sl) and (close < last_sl) and (close[1] >= last_sl)

atr_v = ta.atr(14)
sl_dist = sl_m * atr_v
valid_sl = (sl_dist > 0) and (sl_dist <= close * 0.25)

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
"""
    (OUTPUT_DIR / 'multitf_bias_smc_strategy_completa_0.pine').write_text(pine_code, encoding='utf-8')
    print("\nAuditoría de #94 completada.")


if __name__ == '__main__':
    main()
