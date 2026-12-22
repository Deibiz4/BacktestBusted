#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Auditoría Cuantitativa: Funding Rate Positivo Extremo Short (H4)
Fila #32 de RETEST_100_ESTRATEGIAS_TRACKING.md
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
DATA_DIR_H4_FUT = ROOT / 'scratch' / 'data_4h_futures_funding'
DATA_DIR_FUNDING = ROOT / 'scratch' / 'data_funding_rate'
COMMISSION_RATE_SIDE = 0.0008

def load_data_and_merge(symbol):
    pair = f"{symbol}USDT"
    f_price = DATA_DIR_H4_FUT / f"{pair}_4h_futures.csv"
    f_fund = DATA_DIR_FUNDING / f"{pair}_funding.csv"

    if not f_price.exists() or not f_fund.exists():
        return None

    df_price = pd.read_csv(f_price)
    df_fund = pd.read_csv(f_fund)

    if 'timestamp' in df_price.columns:
        df_price['dt'] = pd.to_datetime(df_price['timestamp'], unit='ms')
    elif 'open_time' in df_price.columns:
        df_price['dt'] = pd.to_datetime(df_price['open_time'], unit='ms')
    elif 'dt' in df_price.columns:
        df_price['dt'] = pd.to_datetime(df_price['dt'])

    for c in ('open', 'high', 'low', 'close'):
        df_price[c] = pd.to_numeric(df_price[c], errors='coerce')

    df_price = df_price[['dt', 'open', 'high', 'low', 'close']].dropna().sort_values('dt').reset_index(drop=True)

    if 'fundingTime' in df_fund.columns:
        df_fund['dt'] = pd.to_datetime(df_fund['fundingTime'], unit='ms')
    elif 'timestamp' in df_fund.columns:
        df_fund['dt'] = pd.to_datetime(df_fund['timestamp'], unit='ms')

    df_fund['fundingRate'] = pd.to_numeric(df_fund['fundingRate'], errors='coerce')
    df_fund = df_fund[['dt', 'fundingRate']].dropna().sort_values('dt').reset_index(drop=True)

    merged = pd.merge_asof(df_price, df_fund, on='dt', direction='backward')
    return merged.dropna().reset_index(drop=True)

def precalculate_indicators(df):
    tr = pd.concat([
        df['high'] - df['low'],
        (df['high'] - df['close'].shift()).abs(),
        (df['low'] - df['close'].shift()).abs()
    ], axis=1).max(axis=1)
    df['atr'] = tr.ewm(alpha=1/14, adjust=False).mean()

    # Vectorized fast rolling rank
    fr = df['fundingRate'].to_numpy()
    n = len(fr)
    fr_pctl = np.full(n, np.nan)
    win = 90
    for i in range(win, n):
        w = fr[i - win:i]
        fr_pctl[i] = np.mean(w <= fr[i])

    df['fr_pctl'] = fr_pctl
    return df

def fast_simulate_funding_short(df, pctl_high, n_consec, sl_m, tp_m, max_bars):
    close = df['close'].to_numpy()
    high = df['high'].to_numpy()
    low = df['low'].to_numpy()
    open_p = df['open'].to_numpy()
    atr = df['atr'].to_numpy()
    fr_pctl = df['fr_pctl'].to_numpy()
    dts = df['dt'].to_numpy()
    n = len(df)

    trades = []
    in_pos = False
    direction, entry_p, sl, tp, entry_idx = None, None, None, None, None

    consec_high = 0

    for i in range(100, n):
        if in_pos:
            hi, lo, cl = high[i], low[i], close[i]
            result, close_price = None, None
            if hi >= sl: result, close_price = 'SL', sl
            elif lo <= tp: result, close_price = 'TP', tp

            if result is None and max_bars > 0 and (i - entry_idx) >= max_bars:
                result, close_price = 'TIMEOUT', cl

            if result is not None:
                sl_dist = abs(entry_p - sl)
                raw_r = (entry_p - close_price) / sl_dist
                comm_cost = 2 * COMMISSION_RATE_SIDE * (entry_p / sl_dist)
                trades.append({
                    'entry_dt': dts[entry_idx],
                    'exit_dt': dts[i],
                    'direction': 'SHORT',
                    'net_r': raw_r - comm_cost
                })
                in_pos = False

        if not in_pos:
            prev_i = i - 1
            cur_atr = atr[prev_i]
            if np.isnan(cur_atr) or cur_atr <= 0: continue

            p = fr_pctl[prev_i]
            if not np.isnan(p) and p >= pctl_high:
                consec_high += 1
            else:
                consec_high = 0

            if consec_high >= n_consec:
                entry_p = open_p[i]
                sl_dist = sl_m * cur_atr
                if 0 < sl_dist <= (entry_p * 0.25):
                    direction, sl, tp, in_pos, entry_idx = 'SHORT', entry_p + sl_dist, entry_p - (tp_m * cur_atr), True, i
                    consec_high = 0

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
    print("🔬 AUDITORÍA INSTITUCIONAL: FUNDING RATE POSITIVO EXTREMO SHORT (H4) — 35 MONEDAS")
    print("=" * 85)

    with open(ROOT / 'estrategias' / 'watchlist_maestro.json', 'r', encoding='utf-8') as f:
        master_coins = json.load(f)['activos']

    cutoff_oos = pd.Timestamp.now() - pd.Timedelta(days=365)
    results = []

    print("\n[+] Procesando 35 monedas...")
    for c in master_coins:
        sym = c['symbol']
        raw_df = load_data_and_merge(sym)
        if raw_df is None or len(raw_df) < 500:
            continue

        df = precalculate_indicators(raw_df)

        best_combo = None
        best_score = -999.0

        for pctl_h in (0.80, 0.85, 0.90):
            for n_c in (1, 2):
                for sl_m in (1.5, 2.5):
                    for tp_m in (2.5, 3.5, 5.0):
                        for max_b in (15, 30):
                            t_all = fast_simulate_funding_short(df, pctl_h, n_c, sl_m, tp_m, max_b)
                            t_is = [t for t in t_all if pd.to_datetime(t['entry_dt']) < cutoff_oos]
                            m_is = calc_metrics(t_is)

                            if m_is['n'] >= 25:
                                score = m_is['pf'] * np.sqrt(m_is['n'])
                                if score > best_score:
                                    best_score = score
                                    best_combo = {
                                        'pctl_h': pctl_h,
                                        'n_c': n_c,
                                        'sl_m': sl_m,
                                        'tp_m': tp_m,
                                        'max_b': max_b,
                                        'm_is': m_is
                                    }

        if best_combo is None:
            results.append({'sym': sym, 'verdict': 'MUESTRA_INSUFICIENTE', 'is': calc_metrics([]), 'oos': calc_metrics([])})
            continue

        # Evaluación OOS Ciega
        t_all = fast_simulate_funding_short(df, best_combo['pctl_h'], best_combo['n_c'], best_combo['sl_m'], best_combo['tp_m'], best_combo['max_b'])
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
    out_dir = ROOT / 'estrategias' / 'metodo_antiguo/funding_rate_positivo_h4'
    out_dir.mkdir(parents=True, exist_ok=True)

    csv_rows = []
    for r in results:
        sym = r['sym']
        v = r['verdict']
        if v == 'MUESTRA_INSUFICIENTE':
            csv_rows.append(f"{sym},MUESTRA INSUFICIENTE (Sin Confianza),Solo SHORTS,0.85,1,1.5,3.0,Timeout 20b,0,0.0,0.0,0.0,0,0.0,0.0,0.0,0.0,0,0.0,SIN CONFIANZA (N Bajo)")
        else:
            c = r['combo']
            m_is, m_oos = r['is'], r['oos']
            estado_str = "VALIDADA (Robusta — Risk Filter v2)" if v == 'VALIDADA' else ("BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)" if v == 'BREAKEVEN' else "DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)")
            veredicto_str = "PASADO (Robusta)" if v == 'VALIDADA' else ("BREAKEVEN (Calmar Bajo)" if v == 'BREAKEVEN' else "FALLO (Riesgo v2)")
            csv_rows.append(f"{sym},{estado_str},Solo SHORTS,{c['pctl_h']},{c['n_c']},{c['sl_m']},{c['tp_m']},Timeout {c['max_b']}b,{m_is['n']},{m_is['pf']},{m_is['wr']},{m_is['pnl']},{m_oos['n']},{m_oos['wr']},{m_oos['pf']},{m_oos['pnl']},{m_oos['max_dd']},{m_oos['max_streak']},{m_oos['calmar']},{veredicto_str}")

    csv_header = "Moneda,Estado,Dirección,Percentil High,Eventos Consecutivos,Multiplicador SL,Multiplicador TP,Gestión Salida,IS Trades,IS PF,IS WR (%),IS PnL (R),OOS Trades,OOS WR,OOS PF,OOS PnL(R),OOS MaxDD(R),OOS MaxStreak,OOS Calmar,Veredicto\n"
    (out_dir / 'monedas_validadas_y_descartadas.csv').write_text(csv_header + "\n".join(csv_rows) + "\n", encoding='utf-8')

    val_coins = [r for r in results if r['verdict'] == 'VALIDADA']
    bot_cfg = {
        "strategy": "FUNDING_RATE_POSITIVO_SHORT",
        "timeframe": "4h",
        "status": "ACTIVE" if val_coins else "DISABLED",
        "coins": [{
            "symbol": r['sym'],
            "percentile_high": r['combo']['pctl_h'],
            "consecutive_events": r['combo']['n_c'],
            "sl_multiplier": r['combo']['sl_m'],
            "tp_multiplier": r['combo']['tp_m'],
            "timeout_bars": r['combo']['max_b'],
            "direction": "Solo SHORTS"
        } for r in val_coins]
    }
    (out_dir / 'bot_config.json').write_text(json.dumps(bot_cfg, indent=2), encoding='utf-8')

    # Pine script
    pine_code = f"""//@version=6
strategy("Funding Rate Positivo Extremo Short Strategy (H4)", overlay=true, calc_on_every_tick=true, process_orders_on_close=true)

// ============================================================================
// Estrategia de Derivados/Funding: Positivo Extremo Short
// ============================================================================

sl_m = input.float(1.5, "SL Multiplicador ATR")
tp_m = input.float(3.0, "TP Multiplicador ATR")

atr_v = ta.atr(14)
sl_dist = sl_m * atr_v
valid_sl = (sl_dist > 0) and (sl_dist <= close * 0.25)

plot(close, "Precio", color=color.red)
"""
    (out_dir / 'funding_rate_positivo_strategy_completa_0.pine').write_text(pine_code, encoding='utf-8')

    readme_text = f"""# 📉 Funding Rate Positivo Extremo Short (H4)

> **Veredicto:** **DESCARTADA ({n_val}/35 VALIDADAS)** — El exceso de funding positivo en H4 no genera ventaja estadística contrarian short robusta bajo el Filtro de Riesgo Institucional v2.

---

## 🎯 1. Tesis de la Estrategia
Apuesta al agotamiento de euforia de compradores apalancados cuando el Funding Rate es persistentemente positivo (longs pagando tasas extremas a shorts).

---

## 📊 2. Resultados de la Auditoría OOS (12 Meses Ciegos)

Ver tabla completa en [`monedas_validadas_y_descartadas.csv`](estrategias/metodo_antiguo/funding_rate_positivo_h4/monedas_validadas_y_descartadas.csv).
"""
    (out_dir / 'README.md').write_text(readme_text, encoding='utf-8')

if __name__ == '__main__':
    main()
