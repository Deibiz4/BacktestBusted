"""
Auditoría institucional: Cointegración Estadística Cripto (pares fijos, H4).

DESVIACIÓN DOCUMENTADA DEL PATRÓN DE audit_strategy_engine.py:
Esta estrategia NO opera sobre el universo de 35 monedas independientes (SKILL.md sección
"Regla Fundamental de Cartera"). Es una estrategia de PAR FIJO: el "activo" tradeable es el
spread sintético entre dos monedas (ln(B) - beta*ln(A)), no una moneda individual. Aplicar
35 monedas de forma literal no tiene sentido (no hay 35 spreads independientes contra sí
mismas). En su lugar, se generaliza el concepto a un conjunto de PARES razonablemente
cointegrables extraídos del universo maestro (incluye el par original BTC/ETH del backtest
de origen, scripts/divisas/backtest_macro_onchain.py función D), agrupados por similitud de
sector/beta para dar más de una "muestra" al árbol de decisión institucional:

  1. BTC / ETH   (par original, Notion #39)
  2. SOL / AVAX  (L1 smart-contract de capitalización similar)
  3. LTC / BCH   (ambos forks de Bitcoin, candidato clásico de pairs-trading)
  4. ARB / OP    (ambos L2 de Ethereum, mismo caso de uso, lanzamiento similar)
  5. SAND / MANA (ambos metaverso/gaming, candidato clásico de pairs-trading)

Convención: para cada par (A, B) se opera el activo B usando el spread
z = ln(close_B) - beta*ln(close_A), con beta de OLS rolling. La elección de qué símbolo es
"B" (el operado) sigue el orden del backtest original (segunda moneda listada).

Selección de parámetros SOLO con métricas IS (nunca mirar OOS al elegir) — mismo estándar que
el resto de auditorías del 2026-08-27 (fix del bug de sobreajuste, ver GRID_HONESTO_CCI_ASIAN).
ATR con RMA/Wilder (tr.ewm(alpha=1/14, adjust=False).mean()), nunca media simple.
"""
import os
import json
import numpy as np
import pandas as pd
import requests
import time
from datetime import datetime, timezone

DATA_DIR_H4 = os.path.join('scratch', 'data_4h')
os.makedirs(DATA_DIR_H4, exist_ok=True)

PAIRS = [
    ('BTC', 'ETH'),
    ('SOL', 'AVAX'),
    ('LTC', 'BCH'),
    ('ARB', 'OP'),
    ('SAND', 'MANA'),
]

OOS_DAYS = 365

# ── Descarga / caché H4 ────────────────────────────────────────────────────

def fetch_binance_h4(symbol):
    pair = f"{symbol}USDT"
    cache_file = os.path.join(DATA_DIR_H4, f"{pair}_4h.csv")
    if os.path.exists(cache_file):
        try:
            df = pd.read_csv(cache_file)
            df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
            if len(df) > 300:
                return symbol, df
        except Exception:
            pass

    url = "https://api.binance.com/api/v3/klines"
    all_bars = []
    end_time = int(datetime.now(timezone.utc).timestamp() * 1000)
    start_time = int(datetime(2017, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
    cur_start = start_time
    while True:
        params = {"symbol": pair, "interval": "4h", "startTime": cur_start, "endTime": end_time, "limit": 1000}
        try:
            r = requests.get(url, params=params, timeout=10)
            if r.status_code != 200:
                break
            data = r.json()
            if not data:
                break
            for b in data:
                all_bars.append({
                    'timestamp': int(b[0]), 'open': float(b[1]), 'high': float(b[2]),
                    'low': float(b[3]), 'close': float(b[4]), 'volume': float(b[5])
                })
            if len(data) < 1000:
                break
            cur_start = int(data[-1][0]) + (4 * 3600 * 1000)
            time.sleep(0.04)
        except Exception:
            break

    if all_bars:
        df = pd.DataFrame(all_bars).drop_duplicates(subset=['timestamp']).sort_values('timestamp').reset_index(drop=True)
        df.to_csv(cache_file, index=False)
        df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
        return symbol, df
    return symbol, None


def add_atr_rma(df, p=14):
    """ATR con RMA/Wilder (estándar obligatorio del repo), NO media simple."""
    tr = pd.concat([
        df['high'] - df['low'],
        (df['high'] - df['close'].shift()).abs(),
        (df['low'] - df['close'].shift()).abs(),
    ], axis=1).max(axis=1)
    df['atr'] = tr.ewm(alpha=1 / p, adjust=False).mean()
    return df


def stats(trades):
    n = len(trades)
    if n == 0:
        return {'n': 0, 'wr': 0.0, 'pf': 0.0, 'pnl': 0.0, 'maxdd': 0.0, 'streak': 0, 'calmar': 0.0}
    wins = [t for t in trades if t > 0]
    losses = [t for t in trades if t <= 0]
    wr = 100.0 * len(wins) / n
    gp = sum(wins)
    gl = abs(sum(losses))
    pf = (gp / gl) if gl > 0 else (99.0 if gp > 0 else 0.0)
    pnl = sum(trades)
    eq = np.cumsum(trades)
    peak = np.maximum.accumulate(eq)
    dd = peak - eq
    maxdd = float(dd.max()) if len(dd) else 0.0
    streak = 0
    cur = 0
    for t in trades:
        if t <= 0:
            cur += 1
            streak = max(streak, cur)
        else:
            cur = 0
    calmar = (pnl / maxdd) if maxdd > 0 else (99.0 if pnl > 0 else 0.0)
    return {'n': n, 'wr': round(wr, 1), 'pf': round(pf, 2), 'pnl': round(pnl, 2),
            'maxdd': round(maxdd, 2), 'streak': streak, 'calmar': round(calmar, 2)}


def precompute_zscore(df, roll_w):
    """Rolling OLS beta + z-score del spread, vectorizado con rolling cov/var."""
    x = df['ln_a']
    y = df['ln_b']
    mean_x = x.rolling(roll_w).mean()
    mean_y = y.rolling(roll_w).mean()
    cov_xy = (x * y).rolling(roll_w).mean() - mean_x * mean_y
    var_x = (x * x).rolling(roll_w).mean() - mean_x * mean_x
    beta = cov_xy / var_x.replace(0, np.nan)
    spread = y - beta * x
    spread_mean = spread.rolling(roll_w).mean()
    spread_std = spread.rolling(roll_w).std()
    z = (spread - spread_mean) / (spread_std + 1e-10)
    return z


def simulate_arrays(ts_ns, b_open, b_high, b_low, b_close, atr_b, z_arr, sl_m, tp_m, max_b, z_entry,
                     is_end_ns, fee=0.0008):
    """Versión vectorizada con arrays numpy (evita df.iloc row-access, ~100x más rápido)."""
    is_t, oos_t = [], []
    pos = None
    pending = None
    n = len(ts_ns)
    for i in range(n):
        ts = ts_ns[i]
        if pending is not None and pos is None:
            price = b_open[i]
            d = pending[0]
            a = atr_b[i]
            if np.isnan(a) or a <= 0:
                a = b_close[i] * 0.01
            sl = price - d * sl_m * a
            tp = price + d * tp_m * a
            pos = [d, price, sl, tp, 0, pending[1]]
            pending = None

        if pos is not None:
            d, entry, sl, tp, bars, pos_ts = pos
            risk = abs(entry - sl) or 1
            closed = False
            pnl_r = 0.0
            if d == 1:
                if b_low[i] <= sl:
                    pnl_r = -1.0 - fee * 2 * entry / risk
                    closed = True
                elif b_high[i] >= tp:
                    pnl_r = tp_m / sl_m - fee * 2 * entry / risk
                    closed = True
            else:
                if b_high[i] >= sl:
                    pnl_r = -1.0 - fee * 2 * entry / risk
                    closed = True
                elif b_low[i] <= tp:
                    pnl_r = tp_m / sl_m - fee * 2 * entry / risk
                    closed = True
            if not closed:
                bars += 1
                if bars >= max_b:
                    pnl_r = (b_close[i] - entry) * d / risk - fee * 2 * entry / risk
                    closed = True
                else:
                    pos[4] = bars
            if closed:
                (is_t if pos_ts <= is_end_ns else oos_t).append(pnl_r)
                pos = None

        if pos is None and pending is None:
            zval = z_arr[i]
            if np.isnan(zval):
                continue
            if zval >= z_entry:
                pending = (-1, ts)
            elif zval <= -z_entry:
                pending = (1, ts)
    return stats(is_t), stats(oos_t)


def audit_pair(sym_a, sym_b):
    _, df_a = fetch_binance_h4(sym_a)
    _, df_b = fetch_binance_h4(sym_b)
    if df_a is None or df_b is None:
        return None

    df_a = df_a.set_index('datetime')
    df_b = add_atr_rma(df_b.set_index('datetime').copy())

    df = pd.DataFrame({
        'a_close': df_a['close'], 'b_close': df_b['close'], 'b_open': df_b['open'],
        'b_high': df_b['high'], 'b_low': df_b['low'], 'atr_b': df_b['atr'],
    }).dropna()
    df['ln_a'] = np.log(df['a_close'])
    df['ln_b'] = np.log(df['b_close'])

    last_ts = df.index.max()
    is_end_ts = last_ts - pd.Timedelta(days=OOS_DAYS)
    is_end_ns = is_end_ts.value

    # OJO: DatetimeIndex.values puede ser datetime64[us] (no [ns]) según versión de pandas/numpy —
    # forzar unidad explícita a ns para que sea comparable con Timestamp.value (siempre ns).
    ts_ns = df.index.values.astype('datetime64[ns]').astype('int64')
    b_open = df['b_open'].values.astype('float64')
    b_high = df['b_high'].values.astype('float64')
    b_low = df['b_low'].values.astype('float64')
    b_close = df['b_close'].values.astype('float64')
    atr_b = df['atr_b'].values.astype('float64')

    ROLL_Ws = [60, 90, 120]
    Z_ENTRYs = [1.5, 2.0, 2.5]
    SL_Ms = [1.0, 1.5, 2.0]
    TP_Ms = [2.0, 3.0, 4.0]
    MAX_Bs = [8, 12, 16]

    best = None
    fallback = None  # mayor N_IS, por si ninguna combo llega a 30 (patrón corregido 2026-08-27)

    for roll_w in ROLL_Ws:
        z = precompute_zscore(df, roll_w)
        z_arr = z.values.astype('float64')
        for z_entry in Z_ENTRYs:
            for sl_m in SL_Ms:
                for tp_m in TP_Ms:
                    for max_b in MAX_Bs:
                        is_s, oos_s = simulate_arrays(ts_ns, b_open, b_high, b_low, b_close, atr_b,
                                                       z_arr, sl_m, tp_m, max_b, z_entry, is_end_ns)
                        cand = {'roll_w': roll_w, 'z_entry': z_entry, 'sl_m': sl_m, 'tp_m': tp_m,
                                'max_b': max_b, 'is': is_s, 'oos': oos_s}
                        # Selección SOLO con métricas IS (nunca mirar OOS al elegir)
                        if is_s['n'] >= 30:
                            if best is None or is_s['pf'] > best['is']['pf']:
                                best = cand
                        if fallback is None or is_s['n'] > fallback['is']['n']:
                            fallback = cand

    chosen = best if best is not None else fallback
    return chosen


def classify(oos, is_n):
    """Árbol de decisión de 4 estados, SKILL.md sección 4."""
    n_oos, wr, maxdd, streak, pf, pnl, calmar = (
        oos['n'], oos['wr'], oos['maxdd'], oos['streak'], oos['pf'], oos['pnl'], oos['calmar']
    )
    if pnl <= 0 or pf < 1.00 or wr < 38.0 or maxdd > 8.0 or streak > 6:
        return 'DESCARTADA'
    if n_oos < 20 or is_n < 30:
        return 'MUESTRA INSUFICIENTE'
    if 1.00 <= pf < 1.10:
        return 'BREAKEVEN'
    if wr >= 38.0 and maxdd <= 8.0 and streak <= 6 and calmar >= 1.50 and pf >= 1.10 and pnl > 0:
        return 'VALIDADA'
    return 'BREAKEVEN'


if __name__ == '__main__':
    results = []
    for sym_a, sym_b in PAIRS:
        print(f'\n[Auditando par {sym_a}/{sym_b} — spread ln({sym_b}) - beta*ln({sym_a})]')
        chosen = audit_pair(sym_a, sym_b)
        if chosen is None:
            print('  ERROR: sin datos suficientes, se omite.')
            continue
        is_s, oos_s = chosen['is'], chosen['oos']
        estado = classify(oos_s, is_s['n'])
        print(f"  Params IS-only: roll_w={chosen['roll_w']} z_entry={chosen['z_entry']} "
              f"sl={chosen['sl_m']} tp={chosen['tp_m']} max_b={chosen['max_b']}")
        print(f"  IS  N={is_s['n']:3d} WR={is_s['wr']:5.1f}% PF={is_s['pf']:.2f} PnL={is_s['pnl']:+.1f}R")
        print(f"  OOS N={oos_s['n']:3d} WR={oos_s['wr']:5.1f}% PF={oos_s['pf']:.2f} PnL={oos_s['pnl']:+.1f}R "
              f"MaxDD={oos_s['maxdd']:.1f}R Streak={oos_s['streak']} Calmar={oos_s['calmar']:.2f}  [{estado}]")
        results.append({'par': f'{sym_a}/{sym_b}', 'activo_operado': sym_b, 'estado': estado,
                         'params': chosen, 'is': is_s, 'oos': oos_s})

    out_path = os.path.join('scratch', 'cointegracion_pares_resultados.json')
    with open(out_path, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    print(f'\nResultados guardados en {out_path}')
