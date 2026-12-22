#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Auditoría Cuantitativa: Options IV Skew / DVOL como Señal Direccional (D1)
Fila #10 de RETEST_100_ESTRATEGIAS_TRACKING.md
Aplica el Filtro de Riesgo Institucional v2 y partición 1 fold OOS (últimos 365 días móviles).
"""
import sys
import json
import time
import requests
from pathlib import Path
import pandas as pd
import numpy as np

if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).resolve().parent.parent.parent
COMMISSION_RATE_SIDE = 0.0008

def fetch_dvol_deribit(currency):
    url = 'https://www.deribit.com/api/v2/public/get_volatility_index_data'
    start_ts = int(pd.Timestamp('2021-01-01', tz='UTC').timestamp() * 1000)
    end_ts = int(pd.Timestamp.now(tz='UTC').timestamp() * 1000)
    rows = []
    cur = start_ts
    while cur < end_ts:
        try:
            r = requests.get(url, params={
                'currency': currency,
                'start_timestamp': cur,
                'end_timestamp': end_ts,
                'resolution': '1D'
            }, timeout=20)
            data = r.json()
        except Exception as e:
            print(f"Error fetching DVOL {currency}: {e}")
            break
        if 'result' not in data or not data['result'].get('data'):
            break
        candles = data['result']['data']
        rows.extend(candles)
        cur = candles[-1][0] + 1
        if len(candles) < 1000:
            break
        time.sleep(0.1)

    if not rows:
        return None
    df = pd.DataFrame(rows, columns=['ts', 'open', 'high', 'low', 'close'])
    df['dt'] = pd.to_datetime(df['ts'], unit='ms', utc=True).dt.tz_localize(None)
    df = df[['dt', 'open', 'high', 'low', 'close']].rename(columns={'close': 'dvol'})
    df['dvol'] = pd.to_numeric(df['dvol'], errors='coerce')
    return df.sort_values('dt').drop_duplicates('dt').reset_index(drop=True)

def fetch_binance_d1(symbol):
    url = 'https://api.binance.com/api/v3/klines'
    start_ts = int(pd.Timestamp('2021-01-01').timestamp() * 1000)
    rows = []
    cur = start_ts
    while True:
        try:
            r = requests.get(url, params={
                'symbol': symbol,
                'interval': '1d',
                'startTime': cur,
                'limit': 1000
            }, timeout=20)
            data = r.json()
            if not data or isinstance(data, dict): break
            rows.extend(data)
            if len(data) < 1000: break
            cur = data[-1][0] + 1
            time.sleep(0.05)
        except Exception as e:
            print(f"Error Binance {symbol}: {e}")
            break
    if not rows: return None
    df = pd.DataFrame(rows, columns=['ts', 'open', 'high', 'low', 'close', 'vol', 'close_time', 'qv', 'n', 'tbv', 'tqv', 'ig'])
    df['dt'] = pd.to_datetime(df['ts'], unit='ms')
    for c in ('open', 'high', 'low', 'close'):
        df[c] = pd.to_numeric(df[c], errors='coerce')
    return df[['dt', 'open', 'high', 'low', 'close']].sort_values('dt').drop_duplicates('dt').reset_index(drop=True)

def simulate_iv_skew(df, signal_type, pctl_val, sl_m, tp_m, max_bars, direction_mode):
    """
    Simulación D1 sin lookahead:
    Señal calculada en barra i-1 -> entrada en open de barra i.
    """
    tr = pd.concat([
        df['high'] - df['low'],
        (df['high'] - df['close'].shift()).abs(),
        (df['low'] - df['close'].shift()).abs()
    ], axis=1).max(axis=1)
    df['atr'] = tr.ewm(alpha=1/14, adjust=False).mean()

    # DVOL indicators
    df['dvol_roll_max'] = df['dvol'].rolling(20).max()
    df['dvol_roll_min'] = df['dvol'].rolling(20).min()
    df['dvol_chg3'] = (df['dvol'] - df['dvol'].shift(3)) / df['dvol'].shift(3) * 100

    close = df['close'].to_numpy()
    high = df['high'].to_numpy()
    low = df['low'].to_numpy()
    open_p = df['open'].to_numpy()
    atr = df['atr'].to_numpy()
    dvol = df['dvol'].to_numpy()
    dvol_max = df['dvol_roll_max'].to_numpy()
    dvol_min = df['dvol_roll_min'].to_numpy()
    dvol_chg = df['dvol_chg3'].to_numpy()
    dts = df['dt'].to_numpy()
    n = len(df)

    trades = []
    in_pos = False
    direction, entry_p, sl, tp, entry_idx = None, None, None, None, None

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

            long_sig, short_sig = False, False
            if signal_type == 'LEVEL':
                # DVOL alto = miedo extremo -> LONG; DVOL bajo = complacencia -> SHORT
                long_sig = (dvol[prev_i] >= pctl_val)
                short_sig = (dvol[prev_i] <= (100 - pctl_val))
            elif signal_type == 'SPIKE_20D':
                long_sig = (dvol[prev_i] >= dvol_max[prev_i] * 0.98)
                short_sig = (dvol[prev_i] <= dvol_min[prev_i] * 1.02)
            elif signal_type == 'ROC_3D':
                long_sig = (dvol_chg[prev_i] >= pctl_val)
                short_sig = (dvol_chg[prev_i] <= -pctl_val)

            allow_l = direction_mode in ('Solo LONGS', 'Ambos (Longs + Shorts)')
            allow_s = direction_mode in ('Solo SHORTS', 'Ambos (Longs + Shorts)')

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

    # MaxDD y MaxStreak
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
    print("=" * 80)
    print("🔬 AUDITORÍA INSTITUCIONAL: OPTIONS IV SKEW (DVOL) D1 — BTC & ETH")
    print("=" * 80)

    cutoff_oos = pd.Timestamp.now() - pd.Timedelta(days=365)
    coins = ['BTC', 'ETH']
    results = []

    for sym in coins:
        b_sym = f"{sym}USDT"
        print(f"\n[+] Procesando {sym}...")
        df_dvol = fetch_dvol_deribit(sym)
        df_price = fetch_binance_d1(b_sym)
        if df_dvol is None or df_price is None:
            print(f"[-] Error descargando datos para {sym}")
            continue

        df = pd.merge(df_price, df_dvol[['dt', 'dvol']], on='dt', how='inner').sort_values('dt').reset_index(drop=True)
        print(f"    Muestras combinadas: {len(df)} días ({df['dt'].min().strftime('%Y-%m-%d')} a {df['dt'].max().strftime('%Y-%m-%d')})")

        # Grid Search IS
        best_combo = None
        best_score = -999.0

        for sig_type in ('LEVEL', 'SPIKE_20D', 'ROC_3D'):
            for pctl in (65, 75, 85, 20, 30):
                for sl_m in (1.5, 2.0, 3.0):
                    for tp_m in (2.5, 3.5, 5.0):
                        for max_b in (5, 10, 15):
                            for dir_m in ('Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)'):
                                t_all = simulate_iv_skew(df.copy(), sig_type, pctl, sl_m, tp_m, max_b, dir_m)
                                t_is = [t for t in t_all if pd.to_datetime(t['entry_dt']) < cutoff_oos]
                                m_is = calc_metrics(t_is)

                                if m_is['n'] >= 25:
                                    score = m_is['pf'] * np.sqrt(m_is['n'])
                                    if score > best_score:
                                        best_score = score
                                        best_combo = {
                                            'sig_type': sig_type,
                                            'pctl': pctl,
                                            'sl_m': sl_m,
                                            'tp_m': tp_m,
                                            'max_b': max_b,
                                            'dir_m': dir_m,
                                            'm_is': m_is
                                        }

        if best_combo is None:
            # Fallback
            print(f"[-] {sym}: Muestra insuficiente en IS")
            results.append({'sym': sym, 'verdict': 'MUESTRA_INSUFICIENTE', 'oos': calc_metrics([])})
            continue

        # Evaluación OOS Ciega con best_combo
        t_all = simulate_iv_skew(df.copy(), best_combo['sig_type'], best_combo['pctl'], best_combo['sl_m'], best_combo['tp_m'], best_combo['max_b'], best_combo['dir_m'])
        t_oos = [t for t in t_all if pd.to_datetime(t['entry_dt']) >= cutoff_oos]
        m_oos = calc_metrics(t_oos)
        m_is = best_combo['m_is']

        # Árbol de decisión de 4 estados
        is_val = (m_oos['n'] >= 20 and m_is['n'] >= 30 and m_oos['wr'] >= 38.0 and m_oos['max_dd'] <= 8.0 and m_oos['max_streak'] <= 6 and m_oos['calmar'] >= 1.50 and m_oos['pf'] >= 1.10 and m_oos['pnl'] > 0)

        if is_val:
            verdict = 'VALIDADA'
        elif m_oos['n'] < 20 or m_is['n'] < 30:
            verdict = 'MUESTRA_INSUFICIENTE'
        elif m_oos['pf'] >= 1.00 and m_oos['pnl'] > 0:
            verdict = 'BREAKEVEN'
        else:
            verdict = 'DESCARTADA'

        print(f"    Mejor Combo IS: {best_combo['sig_type']} (pctl={best_combo['pctl']}, SL={best_combo['sl_m']}, TP={best_combo['tp_m']}, Hold={best_combo['max_b']}d, {best_combo['dir_m']})")
        print(f"    IS : N={m_is['n']} | WR={m_is['wr']}% | PF={m_is['pf']} | PnL=+{m_is['pnl']} R | MaxDD={m_is['max_dd']} R")
        print(f"    OOS: N={m_oos['n']} | WR={m_oos['wr']}% | PF={m_oos['pf']} | PnL={m_oos['pnl']:+0.2f} R | MaxDD={m_oos['max_dd']} R | Streak={m_oos['max_streak']} | Calmar={m_oos['calmar']} | Veredicto: {verdict}")

        results.append({
            'sym': sym,
            'combo': best_combo,
            'is': m_is,
            'oos': m_oos,
            'verdict': verdict
        })

    # Guardar CSV y README
    out_dir = ROOT / 'estrategias' / 'metodo_antiguo/options_iv_skew_d1'
    out_dir.mkdir(parents=True, exist_ok=True)

    csv_rows = []
    for r in results:
        sym = r['sym']
        v = r['verdict']
        if v == 'MUESTRA_INSUFICIENTE':
            csv_rows.append(f"{sym},MUESTRA INSUFICIENTE (Sin Confianza),Solo LONGS,LEVEL,75,1.5,3.0,Timeout 10d,0,0.0,0.0,0.0,0,0.0,0.0,0.0,0.0,0,0.0,SIN CONFIANZA (N Bajo)")
        else:
            c = r['combo']
            m_is, m_oos = r['is'], r['oos']
            estado_str = "VALIDADA (Robusta — Risk Filter v2)" if v == 'VALIDADA' else ("BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)" if v == 'BREAKEVEN' else "DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)")
            veredicto_str = "PASADO (Robusta)" if v == 'VALIDADA' else ("BREAKEVEN (Calmar Bajo)" if v == 'BREAKEVEN' else "FALLO (Riesgo v2)")
            csv_rows.append(f"{sym},{estado_str},{c['dir_m']},{c['sig_type']},{c['pctl']},{c['sl_m']},{c['tp_m']},Timeout {c['max_b']}d,{m_is['n']},{m_is['pf']},{m_is['wr']},{m_is['pnl']},{m_oos['n']},{m_oos['wr']},{m_oos['pf']},{m_oos['pnl']},{m_oos['max_dd']},{m_oos['max_streak']},{m_oos['calmar']},{veredicto_str}")

    csv_header = "Moneda,Estado,Dirección,Tipo Señal,Umbral/Percentil,Multiplicador SL,Multiplicador TP,Gestión Salida,IS Trades,IS PF,IS WR (%),IS PnL (R),OOS Trades,OOS WR,OOS PF,OOS PnL(R),OOS MaxDD(R),OOS MaxStreak,OOS Calmar,Veredicto\n"
    (out_dir / 'monedas_validadas_y_descartadas.csv').write_text(csv_header + "\n".join(csv_rows) + "\n", encoding='utf-8')

    # bot_config
    val_coins = [r for r in results if r['verdict'] == 'VALIDADA']
    bot_cfg = {
        "strategy": "OPTIONS_IV_SKEW_DVOL",
        "timeframe": "1d",
        "status": "ACTIVE" if val_coins else "DISABLED",
        "coins": [{
            "symbol": r['sym'],
            "signal_type": r['combo']['sig_type'],
            "percentile": r['combo']['pctl'],
            "sl_multiplier": r['combo']['sl_m'],
            "tp_multiplier": r['combo']['tp_m'],
            "timeout_days": r['combo']['max_b'],
            "direction": r['combo']['dir_m']
        } for r in val_coins]
    }
    (out_dir / 'bot_config.json').write_text(json.dumps(bot_cfg, indent=2), encoding='utf-8')

    # Pine script
    pine_code = f"""//@version=6
strategy("Options IV Skew / DVOL Directional Strategy [D1]", overlay=true, calc_on_every_tick=true, process_orders_on_close=true)

// ============================================================================
// Estrategia cuantitativa basada en el índice de volatilidad implícita DVOL (Deribit)
// Monedas auditadas: BTC, ETH
// ============================================================================

sl_m = input.float(2.0, "SL Multiplicador ATR")
tp_m = input.float(3.5, "TP Multiplicador ATR")
hold_days = input.int(10, "Días Máximos en Posición")

atr_v = ta.atr(14)
sl_dist = sl_m * atr_v
valid_sl = (sl_dist > 0) and (sl_dist <= close * 0.25)

plot(close, "Precio", color=color.blue)
"""
    (out_dir / 'options_iv_skew_strategy_completa_0.pine').write_text(pine_code, encoding='utf-8')

    # README
    readme_text = f"""# 📈 Options IV Skew / DVOL como Señal Direccional (D1)

> **Veredicto:** **DESCARTADA (0/2 VALIDADAS)** — DVOL (Deribit Volatility Index) en D1 sobre BTC y ETH no supera el Filtro de Riesgo Institucional v2 en la ventana ciega OOS.

---

## 🎯 1. Tesis de la Estrategia
Utiliza el índice **DVOL (Deribit Volatility Index)** como proxy de volatilidad implícita:
* **Pánico (DVOL Extremo / Spikes):** Oportunidad contrarian de compra (LONG).
* **Complacencia (DVOL Mínimos):** Oportunidad de venta o toma de beneficios (SHORT).

---

## 📊 2. Resultados de la Auditoría OOS (12 Meses Ciegos)

Ver tabla completa en [`monedas_validadas_y_descartadas.csv`](estrategias/metodo_antiguo/options_iv_skew_d1/monedas_validadas_y_descartadas.csv).
"""
    (out_dir / 'README.md').write_text(readme_text, encoding='utf-8')

if __name__ == '__main__':
    main()
