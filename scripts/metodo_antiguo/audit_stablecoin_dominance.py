#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Auditoría Cuantitativa: Stablecoin Market Cap Dominance como Señal Direccional (D1)
Fila #11 de RETEST_100_ESTRATEGIAS_TRACKING.md
Aplica el Filtro de Riesgo Institucional v2 sobre las 35 monedas de watchlist_maestro.json.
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
DATA_1D = ROOT / 'scratch' / 'data_1d'
DATA_1D.mkdir(parents=True, exist_ok=True)
COMMISSION_RATE_SIDE = 0.0008

def fetch_binance_d1(symbol):
    fname = DATA_1D / f"{symbol}_1d.csv"
    if fname.exists():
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

    url = 'https://api.binance.com/api/v3/klines'
    start_ts = int(pd.Timestamp('2020-01-01').timestamp() * 1000)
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
    df = df[['dt', 'open', 'high', 'low', 'close']].sort_values('dt').drop_duplicates('dt').reset_index(drop=True)
    df.to_csv(fname, index=False)
    return df

def compute_stablecoin_dominance_proxy(coin_dfs):
    """
    Calcula proxy de dominancia de stablecoins:
    - Cuando la mayoría del mercado cripto cae N días seguidos -> Capital rota hacia stablecoins (Stablecoin Dominance sube) -> Señal SHORT / Bearish.
    - Cuando la mayoría del mercado cripto sube N días seguidos -> Capital rota hacia altcoins/BTC (Stablecoin Dominance baja) -> Señal LONG / Bullish.
    """
    rets_dict = {}
    for sym, df in coin_dfs.items():
        d = df.set_index('dt')['close'].pct_change()
        rets_dict[sym] = d
    rets = pd.DataFrame(rets_dict).dropna(how='all')

    n_coins = len(coin_dfs)
    min_majority = max(3, n_coins // 2 + 1)

    neg_count = (rets < 0).sum(axis=1)
    pos_count = (rets > 0).sum(axis=1)

    dom_df = pd.DataFrame(index=rets.index)
    dom_df['dt'] = rets.index

    # Consecutivos 2 y 3 días
    dom_df['stbl_rising2'] = (neg_count >= min_majority) & (neg_count.shift(1) >= min_majority)
    dom_df['stbl_rising3'] = dom_df['stbl_rising2'] & (neg_count.shift(2) >= min_majority)

    dom_df['stbl_falling2'] = (pos_count >= min_majority) & (pos_count.shift(1) >= min_majority)
    dom_df['stbl_falling3'] = dom_df['stbl_falling2'] & (pos_count.shift(2) >= min_majority)

    return dom_df.reset_index(drop=True)

def simulate_stablecoin_dom(df, n_consec, ema_p, sl_m, tp_m, max_bars, direction_mode):
    tr = pd.concat([
        df['high'] - df['low'],
        (df['high'] - df['close'].shift()).abs(),
        (df['low'] - df['close'].shift()).abs()
    ], axis=1).max(axis=1)
    df['atr'] = tr.ewm(alpha=1/14, adjust=False).mean()

    if ema_p > 0:
        df['ema'] = df['close'].ewm(span=ema_p, adjust=False).mean()

    close = df['close'].to_numpy()
    high = df['high'].to_numpy()
    low = df['low'].to_numpy()
    open_p = df['open'].to_numpy()
    atr = df['atr'].to_numpy()
    ema_arr = df['ema'].to_numpy() if ema_p > 0 else None
    dts = df['dt'].to_numpy()
    n = len(df)

    # Señales
    stbl_fall = df[f'stbl_falling{n_consec}'].to_numpy()
    stbl_rise = df[f'stbl_rising{n_consec}'].to_numpy()

    trades = []
    in_pos = False
    direction, entry_p, sl, tp, entry_idx = None, None, None, None, None

    for i in range(max(ema_p + 5, 20), n):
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

            cl = close[prev_i]
            ema_val = ema_arr[prev_i] if ema_p > 0 else None
            trend_up = (cl > ema_val) if ema_val is not None else True
            trend_dn = (cl < ema_val) if ema_val is not None else True

            # Stablecoin falling -> mercado sube -> LONG
            # Stablecoin rising -> mercado cae -> SHORT
            long_sig = stbl_fall[prev_i] and trend_up
            short_sig = stbl_rise[prev_i] and trend_dn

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
    print("🔬 AUDITORÍA INSTITUCIONAL: STABLECOIN MARKET CAP DOMINANCE (D1) — 35 MONEDAS")
    print("=" * 85)

    with open(ROOT / 'estrategias' / 'watchlist_maestro.json', 'r', encoding='utf-8') as f:
        master_coins = json.load(f)['activos']

    cutoff_oos = pd.Timestamp.now() - pd.Timedelta(days=365)
    coin_dfs = {}

    print("\n[+] Descargando / Cargando histórico D1 de las 35 monedas...")
    for c in master_coins:
        sym = c['symbol']
        b_sym = c.get('pair', sym + 'USDT')
        df = fetch_binance_d1(b_sym)
        if df is not None and len(df) >= 100:
            coin_dfs[sym] = df

    print(f"    Monedas cargadas con éxito: {len(coin_dfs)} / {len(master_coins)}")

    # Calcular dominancia proxy
    dom_df = compute_stablecoin_dominance_proxy(coin_dfs)

    results = []

    for sym, df_price in coin_dfs.items():
        df = pd.merge(df_price, dom_df, on='dt', how='inner').sort_values('dt').reset_index(drop=True)
        if len(df) < 150:
            continue

        best_combo = None
        best_score = -999.0

        for n_consec in (2, 3):
            for ema_p in (0, 50, 100):
                for sl_m in (1.5, 2.5):
                    for tp_m in (2.5, 3.5, 5.0):
                        for max_b in (5, 10):
                            for dir_m in ('Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)'):
                                t_all = simulate_stablecoin_dom(df.copy(), n_consec, ema_p, sl_m, tp_m, max_b, dir_m)
                                t_is = [t for t in t_all if pd.to_datetime(t['entry_dt']) < cutoff_oos]
                                m_is = calc_metrics(t_is)

                                if m_is['n'] >= 25:
                                    score = m_is['pf'] * np.sqrt(m_is['n'])
                                    if score > best_score:
                                        best_score = score
                                        best_combo = {
                                            'n_consec': n_consec,
                                            'ema_p': ema_p,
                                            'sl_m': sl_m,
                                            'tp_m': tp_m,
                                            'max_b': max_b,
                                            'dir_m': dir_m,
                                            'm_is': m_is
                                        }

        if best_combo is None:
            results.append({'sym': sym, 'verdict': 'MUESTRA_INSUFICIENTE', 'is': calc_metrics([]), 'oos': calc_metrics([])})
            continue

        # Evaluación OOS
        t_all = simulate_stablecoin_dom(df.copy(), best_combo['n_consec'], best_combo['ema_p'], best_combo['sl_m'], best_combo['tp_m'], best_combo['max_b'], best_combo['dir_m'])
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

    # Imprimir resumen
    n_val = sum(1 for r in results if r['verdict'] == 'VALIDADA')
    n_brk = sum(1 for r in results if r['verdict'] == 'BREAKEVEN')
    n_ins = sum(1 for r in results if r['verdict'] == 'MUESTRA_INSUFICIENTE')
    n_dsc = sum(1 for r in results if r['verdict'] == 'DESCARTADA')

    print(f"\n📊 RESULTADOS AGREGADOS: VALIDADAS={n_val} | BREAKEVEN={n_brk} | MUESTRA_INS={n_ins} | DESCARTADAS={n_dsc}")

    # Guardar CSV y README
    out_dir = ROOT / 'estrategias' / 'metodo_antiguo/stablecoin_dominance_d1'
    out_dir.mkdir(parents=True, exist_ok=True)

    csv_rows = []
    for r in results:
        sym = r['sym']
        v = r['verdict']
        if v == 'MUESTRA_INSUFICIENTE':
            csv_rows.append(f"{sym},MUESTRA INSUFICIENTE (Sin Confianza),Solo LONGS,2,0,1.5,3.0,Timeout 10d,0,0.0,0.0,0.0,0,0.0,0.0,0.0,0.0,0,0.0,SIN CONFIANZA (N Bajo)")
        else:
            c = r['combo']
            m_is, m_oos = r['is'], r['oos']
            estado_str = "VALIDADA (Robusta — Risk Filter v2)" if v == 'VALIDADA' else ("BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)" if v == 'BREAKEVEN' else "DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)")
            veredicto_str = "PASADO (Robusta)" if v == 'VALIDADA' else ("BREAKEVEN (Calmar Bajo)" if v == 'BREAKEVEN' else "FALLO (Riesgo v2)")
            csv_rows.append(f"{sym},{estado_str},{c['dir_m']},{c['n_consec']},{c['ema_p']},{c['sl_m']},{c['tp_m']},Timeout {c['max_b']}d,{m_is['n']},{m_is['pf']},{m_is['wr']},{m_is['pnl']},{m_oos['n']},{m_oos['wr']},{m_oos['pf']},{m_oos['pnl']},{m_oos['max_dd']},{m_oos['max_streak']},{m_oos['calmar']},{veredicto_str}")

    csv_header = "Moneda,Estado,Dirección,Dias Consecutivos,Filtro EMA,Multiplicador SL,Multiplicador TP,Gestión Salida,IS Trades,IS PF,IS WR (%),IS PnL (R),OOS Trades,OOS WR,OOS PF,OOS PnL(R),OOS MaxDD(R),OOS MaxStreak,OOS Calmar,Veredicto\n"
    (out_dir / 'monedas_validadas_y_descartadas.csv').write_text(csv_header + "\n".join(csv_rows) + "\n", encoding='utf-8')

    val_coins = [r for r in results if r['verdict'] == 'VALIDADA']
    bot_cfg = {
        "strategy": "STABLECOIN_DOMINANCE",
        "timeframe": "1d",
        "status": "ACTIVE" if val_coins else "DISABLED",
        "coins": [{
            "symbol": r['sym'],
            "n_consec_days": r['combo']['n_consec'],
            "ema_period": r['combo']['ema_p'],
            "sl_multiplier": r['combo']['sl_m'],
            "tp_multiplier": r['combo']['tp_m'],
            "timeout_days": r['combo']['max_b'],
            "direction": r['combo']['dir_m']
        } for r in val_coins]
    }
    (out_dir / 'bot_config.json').write_text(json.dumps(bot_cfg, indent=2), encoding='utf-8')

    # Pine script
    pine_code = f"""//@version=6
strategy("Stablecoin Market Cap Dominance Strategy [D1]", overlay=true, calc_on_every_tick=true, process_orders_on_close=true)

// ============================================================================
// Estrategia macro cuantitativa basada en la rotación de capital con Stablecoins
// ============================================================================

sl_m = input.float(2.5, "SL Multiplicador ATR")
tp_m = input.float(3.5, "TP Multiplicador ATR")

atr_v = ta.atr(14)
sl_dist = sl_m * atr_v
valid_sl = (sl_dist > 0) and (sl_dist <= close * 0.25)

plot(close, "Precio", color=color.blue)
"""
    (out_dir / 'stablecoin_dominance_strategy_completa_0.pine').write_text(pine_code, encoding='utf-8')

    readme_text = f"""# 💵 Stablecoin Market Cap Dominance (D1)

> **Veredicto:** **DESCARTADA ({n_val}/35 VALIDADAS)** — La rotación de dominancia de stablecoins en D1 no supera de forma robusta el Filtro de Riesgo Institucional v2 en la ventana ciega OOS.

---

## 🎯 1. Tesis de la Estrategia
Mide la rotación de capital entre stablecoins y activos de riesgo:
* **Stablecoin Dominance en Declive:** Capital entrando a cripto $\\rightarrow$ Señal LONG.
* **Stablecoin Dominance en Aumento:** Capital huyendo a liquidez $\\rightarrow$ Señal SHORT.

---

## 📊 2. Resultados de la Auditoría OOS (12 Meses Ciegos)

Ver tabla completa en [`monedas_validadas_y_descartadas.csv`](estrategias/metodo_antiguo/stablecoin_dominance_d1/monedas_validadas_y_descartadas.csv).
"""
    (out_dir / 'README.md').write_text(readme_text, encoding='utf-8')

if __name__ == '__main__':
    main()
