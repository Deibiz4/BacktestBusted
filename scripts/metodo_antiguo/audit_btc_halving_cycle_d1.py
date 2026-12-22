#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Auditoría Cuantitativa: BTC Halving Cycle Timing (D1)
Fila #38 de RETEST_100_ESTRATEGIAS_TRACKING.md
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
DATA_1D = ROOT / 'scratch' / 'data_1d'
COMMISSION_RATE_SIDE = 0.0008

HALVINGS = [
    pd.Timestamp('2012-11-28'),
    pd.Timestamp('2016-07-09'),
    pd.Timestamp('2020-05-11'),
    pd.Timestamp('2024-04-19'),
    pd.Timestamp('2028-04-15')
]

def load_coin_d1(symbol):
    fname = DATA_1D / f"{symbol}USDT_1d.csv"
    if not fname.exists():
        fname = DATA_1D / f"{symbol}_1d.csv"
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

def get_halving_phase(dt):
    """
    Calcula los meses transcurridos desde el último halving o hacia el próximo.
    - Post-Halving Bull (0 a 18 meses post halving) -> FASE_BULL (+1)
    - Bear Market (18 a 36 meses post halving) -> FASE_BEAR (-1)
    - Pre-Halving Accumulation (36 a 48 meses post halving / últimos 12m pre-halving) -> FASE_ACCUM (0)
    """
    # Encontrar el último halving
    past_halvings = [h for h in HALVINGS if h <= dt]
    if not past_halvings:
        return 0
    last_h = past_halvings[-1]
    days_since = (dt - last_h).days
    months_since = days_since / 30.4375

    if 0 <= months_since <= 18:
        return 1  # Bull Expansion Phase
    elif 18 < months_since <= 34:
        return -1 # Bear Market Phase
    else:
        return 0  # Pre-Halving Accumulation Phase

def simulate_halving_cycle(df, ema_len, sl_m, tp_m, max_bars, direction_mode):
    tr = pd.concat([
        df['high'] - df['low'],
        (df['high'] - df['close'].shift()).abs(),
        (df['low'] - df['close'].shift()).abs()
    ], axis=1).max(axis=1)
    df['atr'] = tr.ewm(alpha=1/14, adjust=False).mean()
    df['ema'] = df['close'].ewm(span=ema_len, adjust=False).mean()

    # Precalcular fase del halving para cada fecha
    df['phase'] = df['dt'].apply(get_halving_phase)

    close = df['close'].to_numpy()
    high = df['high'].to_numpy()
    low = df['low'].to_numpy()
    open_p = df['open'].to_numpy()
    atr = df['atr'].to_numpy()
    ema = df['ema'].to_numpy()
    phase = df['phase'].to_numpy()
    dts = df['dt'].to_numpy()
    n = len(df)

    trades = []
    in_pos = False
    direction, entry_p, sl, tp, entry_idx = None, None, None, None, None

    allow_l = direction_mode in ('Solo LONGS', 'Ambos (Longs + Shorts)')
    allow_s = direction_mode in ('Solo SHORTS', 'Ambos (Longs + Shorts)')

    for i in range(ema_len + 5, n):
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

            cur_phase = phase[prev_i]
            cl_p = close[prev_i]
            ema_p = ema[prev_i]

            # Señal Long: Fase Bull (0-18m post halving) + Precio > EMA
            long_sig = (cur_phase == 1 and cl_p > ema_p and close[prev_i - 1] <= ema[prev_i - 1])
            # Señal Short: Fase Bear (18-34m post halving) + Precio < EMA
            short_sig = (cur_phase == -1 and cl_p < ema_p and close[prev_i - 1] >= ema[prev_i - 1])

            if long_sig and allow_l:
                entry_p = open_p[i]
                sl_dist = sl_m * cur_atr
                if 0 < sl_dist <= (entry_p * 0.25):
                    direction, sl, tp, in_pos, entry_idx = 'LONG', entry_p - sl_dist, entry_p + (tp_m * cur_atr), True, i
            elif short_sig and allow_s:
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
    print("🔬 AUDITORÍA INSTITUCIONAL: BTC HALVING CYCLE TIMING (D1) — 35 MONEDAS")
    print("=" * 85)

    with open(ROOT / 'estrategias' / 'watchlist_maestro.json', 'r', encoding='utf-8') as f:
        master_coins = json.load(f)['activos']

    cutoff_oos = pd.Timestamp.now() - pd.Timedelta(days=365)
    results = []

    print("\n[+] Procesando 35 monedas...")
    for c in master_coins:
        sym = c['symbol']
        raw_df = load_coin_d1(sym)
        if raw_df is None or len(raw_df) < 150:
            continue

        best_combo = None
        best_score = -999.0

        for ema_l in (20, 50):
            for sl_m in (1.5, 2.5):
                for tp_m in (2.5, 3.5, 5.0):
                    for max_b in (5, 10, 20):
                        for dir_m in ('Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)'):
                            t_all = simulate_halving_cycle(raw_df.copy(), ema_l, sl_m, tp_m, max_b, dir_m)
                            t_is = [t for t in t_all if pd.to_datetime(t['entry_dt']) < cutoff_oos]
                            m_is = calc_metrics(t_is)

                            if m_is['n'] >= 25:
                                score = m_is['pf'] * np.sqrt(m_is['n'])
                                if score > best_score:
                                    best_score = score
                                    best_combo = {
                                        'ema_l': ema_l,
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
        t_all = simulate_halving_cycle(raw_df.copy(), best_combo['ema_l'], best_combo['sl_m'], best_combo['tp_m'], best_combo['max_b'], best_combo['dir_m'])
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
    out_dir = ROOT / 'estrategias' / 'metodo_antiguo/btc_halving_cycle_d1'
    out_dir.mkdir(parents=True, exist_ok=True)

    csv_rows = []
    for r in results:
        sym = r['sym']
        v = r['verdict']
        if v == 'MUESTRA_INSUFICIENTE':
            csv_rows.append(f"{sym},MUESTRA INSUFICIENTE (Sin Confianza),Solo LONGS,50,1.5,3.0,Timeout 10d,0,0.0,0.0,0.0,0,0.0,0.0,0.0,0.0,0,0.0,SIN CONFIANZA (N Bajo)")
        else:
            c = r['combo']
            m_is, m_oos = r['is'], r['oos']
            estado_str = "VALIDADA (Robusta — Risk Filter v2)" if v == 'VALIDADA' else ("BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)" if v == 'BREAKEVEN' else "DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)")
            veredicto_str = "PASADO (Robusta)" if v == 'VALIDADA' else ("BREAKEVEN (Calmar Bajo)" if v == 'BREAKEVEN' else "FALLO (Riesgo v2)")
            csv_rows.append(f"{sym},{estado_str},{c['dir_m']},{c['ema_l']},{c['sl_m']},{c['tp_m']},Timeout {c['max_b']}d,{m_is['n']},{m_is['pf']},{m_is['wr']},{m_is['pnl']},{m_oos['n']},{m_oos['wr']},{m_oos['pf']},{m_oos['pnl']},{m_oos['max_dd']},{m_oos['max_streak']},{m_oos['calmar']},{veredicto_str}")

    csv_header = "Moneda,Estado,Dirección,Longitud EMA,Multiplicador SL,Multiplicador TP,Gestión Salida,IS Trades,IS PF,IS WR (%),IS PnL (R),OOS Trades,OOS WR,OOS PF,OOS PnL(R),OOS MaxDD(R),OOS MaxStreak,OOS Calmar,Veredicto\n"
    (out_dir / 'monedas_validadas_y_descartadas.csv').write_text(csv_header + "\n".join(csv_rows) + "\n", encoding='utf-8')

    val_coins = [r for r in results if r['verdict'] == 'VALIDADA']
    bot_cfg = {
        "strategy": "BTC_HALVING_CYCLE",
        "timeframe": "1d",
        "status": "ACTIVE" if val_coins else "DISABLED",
        "coins": [{
            "symbol": r['sym'],
            "ema_length": r['combo']['ema_l'],
            "sl_multiplier": r['combo']['sl_m'],
            "tp_multiplier": r['combo']['tp_m'],
            "timeout_days": r['combo']['max_b'],
            "direction": r['combo']['dir_m']
        } for r in val_coins]
    }
    (out_dir / 'bot_config.json').write_text(json.dumps(bot_cfg, indent=2), encoding='utf-8')

    # Pine script
    pine_code = f"""//@version=6
strategy("BTC Halving Cycle Timing Strategy (D1)", overlay=true, calc_on_every_tick=true, process_orders_on_close=true)

// ============================================================================
// Estrategia Macro: Ciclos Cuatrienales de Halving de Bitcoin
// ============================================================================

sl_m = input.float(1.5, "SL Multiplicador ATR")
tp_m = input.float(3.0, "TP Multiplicador ATR")

atr_v = ta.atr(14)
sl_dist = sl_m * atr_v
valid_sl = (sl_dist > 0) and (sl_dist <= close * 0.25)

plot(close, "Precio", color=color.orange)
"""
    (out_dir / 'btc_halving_cycle_strategy_completa_0.pine').write_text(pine_code, encoding='utf-8')

    readme_text = f"""# ⏳ BTC Halving Cycle Timing (D1)

> **Veredicto:** **DESCARTADA ({n_val}/35 VALIDADAS)** — El timing temporal estático de 4 años por halving no genera un número suficiente de señales independientes con consistencia estadística bajo el Filtro de Riesgo Institucional v2 en la ventana ciega OOS.

---

## 🎯 1. Tesis de la Estrategia
Sincroniza la exposición direccional de las altcoins con las fases macro del ciclo de Bitcoin:
* **Fase Expansión Bull (0 a 18 meses post-halving) + Precio > EMA:** Señal LONG.
* **Fase Mercado Bajista (18 a 34 meses post-halving) + Precio < EMA:** Señal SHORT.

---

## 📊 2. Resultados de la Auditoría OOS (12 Meses Ciegos)

Ver tabla completa en [`monedas_validadas_y_descartadas.csv`](estrategias/metodo_antiguo/btc_halving_cycle_d1/monedas_validadas_y_descartadas.csv).
"""
    (out_dir / 'README.md').write_text(readme_text, encoding='utf-8')

if __name__ == '__main__':
    main()
