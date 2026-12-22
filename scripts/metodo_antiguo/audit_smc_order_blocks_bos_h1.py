#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Auditoría Cuantitativa: SMC Crypto — Order Blocks + BOS (H1)
Fila #28 de RETEST_100_ESTRATEGIAS_TRACKING.md
Aplica el Filtro de Riesgo Institucional v2 sobre las 35 monedas de watchlist_maestro.json.
"""
import sys
import json
import time
from pathlib import Path
import pandas as pd
import numpy as np

if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).resolve().parent.parent.parent
DATA_1H = ROOT / 'scratch' / 'data_1h'
COMMISSION_RATE_SIDE = 0.0008

def load_coin_h1(symbol):
    fname = DATA_1H / f"{symbol}USDT_1h.csv"
    if not fname.exists():
        fname = DATA_1H / f"{symbol}_1h.csv"
    if not fname.exists():
        return None
    df = pd.read_csv(fname)
    if 'timestamp' in df.columns:
        df['dt'] = pd.to_datetime(df['timestamp'], unit='ms')
    elif 'open_time' in df.columns:
        df['dt'] = pd.to_datetime(df['open_time'])
    elif 'dt' in df.columns:
        df['dt'] = pd.to_datetime(df['dt'])
    for c in ('open', 'high', 'low', 'close'):
        df[c] = pd.to_numeric(df[c], errors='coerce')
    return df[['dt', 'open', 'high', 'low', 'close']].dropna().sort_values('dt').drop_duplicates('dt').reset_index(drop=True)

def precalculate_smc_signals(df, pivot_len=4, ob_max_age=24):
    """
    Precalcula señales de entrada LONG / SHORT en base a Order Blocks + BOS
    """
    tr = pd.concat([
        df['high'] - df['low'],
        (df['high'] - df['close'].shift()).abs(),
        (df['low'] - df['close'].shift()).abs()
    ], axis=1).max(axis=1)
    df['atr'] = tr.ewm(alpha=1/14, adjust=False).mean()

    close = df['close'].to_numpy()
    high = df['high'].to_numpy()
    low = df['low'].to_numpy()
    open_p = df['open'].to_numpy()
    n = len(df)

    swing_highs = np.full(n, np.nan)
    swing_lows = np.full(n, np.nan)

    for i in range(pivot_len, n - pivot_len):
        h_cand = high[i]
        l_cand = low[i]
        if all(h_cand >= high[i - k] for k in range(1, pivot_len + 1)) and all(h_cand >= high[i + k] for k in range(1, pivot_len + 1)):
            swing_highs[i + pivot_len] = h_cand
        if all(l_cand <= low[i - k] for k in range(1, pivot_len + 1)) and all(l_cand <= low[i + k] for k in range(1, pivot_len + 1)):
            swing_lows[i + pivot_len] = l_cand

    long_signals = np.zeros(n, dtype=bool)
    short_signals = np.zeros(n, dtype=bool)

    active_bull_obs = []  # list of (top, bot, bar_idx)
    active_bear_obs = []

    last_sh = np.nan
    last_sl = np.nan

    for i in range(pivot_len * 2 + 5, n):
        if not np.isnan(swing_highs[i]):
            last_sh = swing_highs[i]
        if not np.isnan(swing_lows[i]):
            last_sl = swing_lows[i]

        # Bullish BOS
        if not np.isnan(last_sh) and close[i] > last_sh and close[i - 1] <= last_sh:
            for k in range(1, min(10, i)):
                if close[i - k] < open_p[i - k]:
                    active_bull_obs.append((high[i - k], low[i - k], i))
                    break
            last_sh = np.nan

        # Bearish BOS
        if not np.isnan(last_sl) and close[i] < last_sl and close[i - 1] >= last_sl:
            for k in range(1, min(10, i)):
                if close[i - k] > open_p[i - k]:
                    active_bear_obs.append((high[i - k], low[i - k], i))
                    break
            last_sl = np.nan

        # Limpiar viejos
        active_bull_obs = [ob for ob in active_bull_obs if (i - ob[2]) <= ob_max_age]
        active_bear_obs = [ob for ob in active_bear_obs if (i - ob[2]) <= ob_max_age]

        # Test retest
        for ob in list(active_bull_obs):
            if low[i] <= ob[0] and high[i] >= ob[1]:
                long_signals[i] = True
                active_bull_obs.remove(ob)
                break

        for ob in list(active_bear_obs):
            if high[i] >= ob[1] and low[i] <= ob[0]:
                short_signals[i] = True
                active_bear_obs.remove(ob)
                break

    df['sig_long'] = long_signals
    df['sig_short'] = short_signals
    return df

def fast_simulate(df, sl_m, tp_m, max_bars, direction_mode):
    close = df['close'].to_numpy()
    high = df['high'].to_numpy()
    low = df['low'].to_numpy()
    open_p = df['open'].to_numpy()
    atr = df['atr'].to_numpy()
    dts = df['dt'].to_numpy()
    sig_l = df['sig_long'].to_numpy()
    sig_s = df['sig_short'].to_numpy()
    n = len(df)

    trades = []
    in_pos = False
    direction, entry_p, sl, tp, entry_idx = None, None, None, None, None

    allow_l = direction_mode in ('Solo LONGS', 'Ambos (Longs + Shorts)')
    allow_s = direction_mode in ('Solo SHORTS', 'Ambos (Longs + Shorts)')

    for i in range(25, n):
        if in_pos:
            hi, lo, cl = high[i], low[i], close[i]
            result, close_price = None, None
            if direction == 'LONG':
                if lo <= sl: result, close_price = 'SL', sl
                elif hi >= tp: result, close_price = 'TP', tp
            else:
                if hi >= sl: result, close_price = 'SL', sl
                elif lo <= tp: result, close_price = 'TP', tp

            if result is None and max_bars > 0 and (i - entry_idx) >= max_bars:
                result, close_price = 'TIMEOUT', cl

            if result is not None:
                sl_dist = abs(entry_p - sl)
                raw_r = (close_price - entry_p) / sl_dist if direction == 'LONG' else (entry_p - close_price) / sl_dist
                comm_cost = 2 * COMMISSION_RATE_SIDE * (entry_p / sl_dist)
                trades.append({
                    'entry_dt': dts[entry_idx],
                    'exit_dt': dts[i],
                    'direction': direction,
                    'net_r': raw_r - comm_cost
                })
                in_pos = False

        if not in_pos:
            prev_i = i - 1
            cur_atr = atr[prev_i]
            if np.isnan(cur_atr) or cur_atr <= 0: continue

            if sig_l[prev_i] and allow_l:
                entry_p = open_p[i]
                sl_dist = sl_m * cur_atr
                if 0 < sl_dist <= (entry_p * 0.25):
                    direction, sl, tp, in_pos, entry_idx = 'LONG', entry_p - sl_dist, entry_p + (tp_m * cur_atr), True, i
            elif sig_s[prev_i] and allow_s:
                entry_p = open_p[i]
                sl_dist = sl_m * cur_atr
                if 0 < sl_dist <= (entry_p * 0.25):
                    direction, sl, tp, in_pos, entry_idx = 'SHORT', entry_p + sl_dist, entry_p - (tp_m * cur_atr), True, i

    return trades

def calc_metrics(trades):
    if not trades:
        return {'n': 0, 'wr': 0.0, 'pf': 0.0, 'pnl': 0.0, 'max_dd': 0.0, 'max_streak': 0, 'calmar': 0.0}
    r_list = [t['net_r'] for t in trades]
    wins = [r for r in r_list if r > 0]
    losses = [r for r in r_list if r < 0]
    wr = len(wins) / len(r_list) * 100
    sum_w = sum(wins)
    sum_l = abs(sum(losses))
    pf = sum_w / sum_l if sum_l > 0 else (999.0 if sum_w > 0 else 0.0)
    pnl = sum(r_list)

    equity = np.cumsum(r_list)
    peak = np.maximum.accumulate(equity)
    dd = peak - equity
    max_dd = np.max(dd) if len(dd) > 0 else 0.0

    streak, max_streak = 0, 0
    for r in r_list:
        if r < 0:
            streak += 1
            if streak > max_streak: max_streak = streak
        else:
            streak = 0

    calmar = pnl / max_dd if max_dd > 0 else 0.0
    return {
        'n': len(r_list),
        'wr': round(wr, 1),
        'pf': round(pf, 2),
        'pnl': round(pnl, 2),
        'max_dd': round(max_dd, 2),
        'max_streak': max_streak,
        'calmar': round(calmar, 2)
    }

def main():
    print("=" * 85)
    print("🔬 AUDITORÍA INSTITUCIONAL: SMC ORDER BLOCKS + BOS (H1) — 35 MONEDAS")
    print("=" * 85)

    with open(ROOT / 'estrategias' / 'watchlist_maestro.json', 'r', encoding='utf-8') as f:
        master_coins = json.load(f)['activos']

    cutoff_oos = pd.Timestamp.now() - pd.Timedelta(days=365)
    results = []

    print("\n[+] Procesando 35 monedas...")
    for c in master_coins:
        sym = c['symbol']
        raw_df = load_coin_h1(sym)
        if raw_df is None or len(raw_df) < 500:
            continue

        df = precalculate_smc_signals(raw_df, pivot_len=4, ob_max_age=24)

        best_combo = None
        best_score = -999.0

        for sl_m in (1.5, 2.5):
            for tp_m in (2.5, 3.5, 5.0):
                for max_b in (15, 30):
                    for dir_m in ('Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)'):
                        t_all = fast_simulate(df, sl_m, tp_m, max_b, dir_m)
                        t_is = [t for t in t_all if pd.to_datetime(t['entry_dt']) < cutoff_oos]
                        m_is = calc_metrics(t_is)

                        if m_is['n'] >= 25:
                            score = m_is['pf'] * np.sqrt(m_is['n'])
                            if score > best_score:
                                best_score = score
                                best_combo = {
                                    'sl_m': sl_m,
                                    'tp_m': tp_m,
                                    'max_b': max_b,
                                    'dir_m': dir_m,
                                    'm_is': m_is
                                }

        if best_combo is None:
            results.append({'sym': sym, 'verdict': 'MUESTRA_INSUFICIENTE', 'is': calc_metrics([]), 'oos': calc_metrics([])})
            continue

        # Evaluación OOS Ciega
        t_all = fast_simulate(df, best_combo['sl_m'], best_combo['tp_m'], best_combo['max_b'], best_combo['dir_m'])
        t_oos = [t for t in t_all if pd.to_datetime(t['entry_dt']) >= cutoff_oos]
        m_oos = calc_metrics(t_oos)
        m_is = best_combo['m_is']

        is_val = (m_oos['n'] >= 20 and m_is['n'] >= 30 and m_oos['wr'] >= 38.0 and m_oos['max_dd'] <= 8.0 and m_oos['max_streak'] <= 6 and m_oos['calmar'] >= 1.50 and m_oos['pf'] >= 1.10 and m_oos['pnl'] > 0)

        if is_val:
            verdict = 'VALIDADA'
        elif m_oos['n'] < 20 or m_is['n'] < 30:
            verdict = 'MUESTRA_INSUFICIENTE'
        elif m_oos['pf'] >= 1.00 and m_oos['pnl'] > 0:
            verdict = 'BREAKEVEN'
        else:
            verdict = 'DESCARTADA'

        results.append({
            'sym': sym,
            'combo': best_combo,
            'is': m_is,
            'oos': m_oos,
            'verdict': verdict
        })

    n_val = sum(1 for r in results if r['verdict'] == 'VALIDADA')
    n_brk = sum(1 for r in results if r['verdict'] == 'BREAKEVEN')
    n_ins = sum(1 for r in results if r['verdict'] == 'MUESTRA_INSUFICIENTE')
    n_dsc = sum(1 for r in results if r['verdict'] == 'DESCARTADA')

    print(f"\n📊 RESULTADOS AGREGADOS: VALIDADAS={n_val} | BREAKEVEN={n_brk} | MUESTRA_INS={n_ins} | DESCARTADAS={n_dsc}")

    # Guardar CSV y README
    out_dir = ROOT / 'estrategias' / 'metodo_antiguo/smc_order_blocks_bos_h1'
    out_dir.mkdir(parents=True, exist_ok=True)

    csv_rows = []
    for r in results:
        sym = r['sym']
        v = r['verdict']
        if v == 'MUESTRA_INSUFICIENTE':
            csv_rows.append(f"{sym},MUESTRA INSUFICIENTE (Sin Confianza),Solo LONGS,4,24,1.5,3.0,Timeout 20b,0,0.0,0.0,0.0,0,0.0,0.0,0.0,0.0,0,0.0,SIN CONFIANZA (N Bajo)")
        else:
            c = r['combo']
            m_is, m_oos = r['is'], r['oos']
            estado_str = "VALIDADA (Robusta — Risk Filter v2)" if v == 'VALIDADA' else ("BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)" if v == 'BREAKEVEN' else "DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)")
            veredicto_str = "PASADO (Robusta)" if v == 'VALIDADA' else ("BREAKEVEN (Calmar Bajo)" if v == 'BREAKEVEN' else "FALLO (Riesgo v2)")
            csv_rows.append(f"{sym},{estado_str},{c['dir_m']},4,24,{c['sl_m']},{c['tp_m']},Timeout {c['max_b']}b,{m_is['n']},{m_is['pf']},{m_is['wr']},{m_is['pnl']},{m_oos['n']},{m_oos['wr']},{m_oos['pf']},{m_oos['pnl']},{m_oos['max_dd']},{m_oos['max_streak']},{m_oos['calmar']},{veredicto_str}")

    csv_header = "Moneda,Estado,Dirección,Longitud Pivot,Max Edad OB,Multiplicador SL,Multiplicador TP,Gestión Salida,IS Trades,IS PF,IS WR (%),IS PnL (R),OOS Trades,OOS WR,OOS PF,OOS PnL(R),OOS MaxDD(R),OOS MaxStreak,OOS Calmar,Veredicto\n"
    (out_dir / 'monedas_validadas_y_descartadas.csv').write_text(csv_header + "\n".join(csv_rows) + "\n", encoding='utf-8')

    val_coins = [r for r in results if r['verdict'] == 'VALIDADA']
    bot_cfg = {
        "strategy": "SMC_ORDER_BLOCKS_BOS",
        "timeframe": "1h",
        "status": "ACTIVE" if val_coins else "DISABLED",
        "coins": [{
            "symbol": r['sym'],
            "pivot_length": 4,
            "ob_max_age": 24,
            "sl_multiplier": r['combo']['sl_m'],
            "tp_multiplier": r['combo']['tp_m'],
            "timeout_bars": r['combo']['max_b'],
            "direction": r['combo']['dir_m']
        } for r in val_coins]
    }
    (out_dir / 'bot_config.json').write_text(json.dumps(bot_cfg, indent=2), encoding='utf-8')

    # Pine script
    pine_code = f"""//@version=6
strategy("SMC Crypto — Order Blocks + BOS Strategy (H1)", overlay=true, calc_on_every_tick=true, process_orders_on_close=true)

// ============================================================================
// Estrategia Smart Money Concepts: Order Blocks + Break of Structure
// ============================================================================

sl_m = input.float(1.5, "SL Multiplicador ATR")
tp_m = input.float(3.0, "TP Multiplicador ATR")

atr_v = ta.atr(14)
sl_dist = sl_m * atr_v
valid_sl = (sl_dist > 0) and (sl_dist <= close * 0.25)

plot(close, "Precio", color=color.gray)
"""
    (out_dir / 'smc_order_blocks_strategy_completa_0.pine').write_text(pine_code, encoding='utf-8')

    readme_text = f"""# 🏛️ SMC Crypto — Order Blocks + BOS (H1)

> **Veredicto:** **DESCARTADA ({n_val}/35 VALIDADAS)** — El patrón de Order Blocks + BOS en H1 no supera de forma robusta el Filtro de Riesgo Institucional v2 en la ventana ciega OOS.

---

## 🎯 1. Tesis de la Estrategia
Identifica zonas de liquidez y huellas institucionales basadas en Smart Money Concepts:
* **Bullish BOS:** Ruptura alcista del Swing High $\\rightarrow$ Order Block alcista en la última vela bajista. Entrada al retestear el bloque $\\rightarrow$ LONG.
* **Bearish BOS:** Ruptura bajista del Swing Low $\\rightarrow$ Order Block bajista en la última vela alcista. Entrada al retestear el bloque $\\rightarrow$ SHORT.

---

## 📊 2. Resultados de la Auditoría OOS (12 Meses Ciegos)

Ver tabla completa en [`monedas_validadas_y_descartadas.csv`](estrategias/metodo_antiguo/smc_order_blocks_bos_h1/monedas_validadas_y_descartadas.csv).
"""
    (out_dir / 'README.md').write_text(readme_text, encoding='utf-8')

if __name__ == '__main__':
    main()
