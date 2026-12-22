"""
Auditoría institucional: ETH/BTC Ratio Mean Reversion (par fijo, H4).

Fila #36 de analisis/RETEST_100_ESTRATEGIAS_TRACKING.md, categoría Estadístico/Quant.
Veredicto Notion histórico: DESCARTADA, sin script recuperado.

DESVIACIÓN DOCUMENTADA (misma que estrategias/metodo_antiguo/cointegracion_btc_eth_h4/, SKILL.md
sección "Regla Fundamental de Cartera"): es una estrategia de PAR FIJO, no de 35
monedas independientes. La idea original de Notion ya especifica el par exacto
(ETH/BTC), a diferencia de estrategias direccionales de un solo activo. Se amplía a
2 pares adicionales razonables del watchlist maestro (SOL/BTC, BNB/BTC) para dar más
de una muestra al árbol de decisión, sin forzar las 35 monedas sobre un concepto que
no las admite.

DIFERENCIA respecto a scripts/auditoria/audit_cointegracion_pares.py (estrategia
hermana, más compleja): esta NO usa un beta de regresión OLS rolling ni z-score de un
spread logarítmico residual. Es una versión más simple y directa:

  ratio = close_B / close_A            (B = moneda operada en el numerador, A = BTC)
  mid   = SMA(ratio, N)
  std   = STD(ratio, N)
  upper = mid + k*std
  lower = mid - k*std

Señal LONG B / SHORT A (ratio bajo, reversión al alza esperada): el ratio TOCA/CRUZA
por debajo de la banda inferior en la barra i-1 y CIERRA de vuelta por encima de esa
banda en la barra i (confirmación de reversión al cierre, no solo toque intrabar).
Señal SHORT B / LONG A: simétrico en la banda superior.

Sin lookahead: señal evaluada con cierres hasta la barra i (rolling window causal),
entrada al open de la barra i+1.

Aproximación de OHLC del ratio (documentada, análoga a la aproximación de ATR sobre
un solo leg que usa el script de cointegración): no existen high/low nativos de un
ratio de dos activos independientes. Se aproxima:
  ratio_open  = open_B  / open_A
  ratio_high  = high_B  / low_A   (cota superior intrabar razonable)
  ratio_low   = low_B   / high_A  (cota inferior intrabar razonable)
  ratio_close = close_B / close_A
Esta aproximación puede sobreestimar ligeramente el rango intrabar del ratio (nunca
lo subestima), lo cual es conservador para el disparo de SL (favorece cerrar antes)
y neutral para TP.

Gestión de la posición (decisión de diseño, documentada en README):
  - SL: invalidación cuando el ratio diverge MÁS ALLÁ de un múltiplo adicional de
    desviación estándar desde el punto de entrada (`sl_extra_std * std` en la
    dirección adversa), congelado en el momento de la señal (sin recalcular con
    barras futuras).
  - TP: retorno del ratio a la banda central (mid) vigente en el momento de la señal,
    también congelado en la entrada (no se persigue un mid móvil indefinidamente).
  - Timeout: si no resuelve en max_bars barras H4, se cierra a mercado al ratio_close.
  - Comisión: 0.08% por lado, por CADA pierna del par (ETH y BTC son dos posiciones
    reales simultáneas, a diferencia del leg único operado en cointegración) =
    0.08% * 2 lados * 2 piernas = 0.32% por trade completo, modelada en R directamente
    sobre el ratio (aproximación estándar de retorno de un book dólar-neutral: para
    movimientos pequeños, el retorno combinado de las dos piernas con notional
    equilibrado ~ retorno del ratio). Esto difiere deliberadamente de la convención de
    cointegracion_btc_eth_h4 (que sólo cobra fee*2 sobre el leg operado, 0.16%) porque
    ese script trata la pierna A como cobertura sin costo explícito; aquí, al ser dos
    posiciones reales explícitas (no un spread sintético con una sola pierna
    "operada"), se cobra el par completo — ver README para la discusión.

Selección de parámetros SOLO con métricas IS (nunca mirar OOS al elegir), mismo
estándar que el resto de auditorías del catálogo. 1 fold OOS = últimos 365 días
móviles.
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

# (A, B): A = denominador (moneda base del ratio, BTC en todos los casos), B = numerador (moneda operada)
PAIRS = [
    ('BTC', 'ETH'),
    ('BTC', 'SOL'),
    ('BTC', 'BNB'),
]

OOS_DAYS = 365
COMMISSION_SIDE = 0.0008          # 0.08% por lado
COMMISSION_ROUNDTRIP_PAIR = COMMISSION_SIDE * 2 * 2  # 2 lados x 2 piernas = 0.32%

# ── Descarga / caché H4 (idéntico patrón a audit_cointegracion_pares.py) ──────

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


def build_ratio_frame(df_a, df_b):
    """Construye el frame con ratio B/A y aproximación de OHLC del ratio."""
    df_a = df_a.set_index('datetime')
    df_b = df_b.set_index('datetime')
    df = pd.DataFrame({
        'a_open': df_a['open'], 'a_high': df_a['high'], 'a_low': df_a['low'], 'a_close': df_a['close'],
        'b_open': df_b['open'], 'b_high': df_b['high'], 'b_low': df_b['low'], 'b_close': df_b['close'],
    }).dropna()
    df['r_close'] = df['b_close'] / df['a_close']
    df['r_open'] = df['b_open'] / df['a_open']
    df['r_high'] = df['b_high'] / df['a_low']   # cota superior intrabar aproximada
    df['r_low'] = df['b_low'] / df['a_high']    # cota inferior intrabar aproximada
    return df


def simulate_arrays(ts_ns, r_open, r_high, r_low, r_close, mid, std, n_win, k, sl_extra, max_b,
                     is_end_ns, fee=COMMISSION_ROUNDTRIP_PAIR):
    """Motor de simulación vectorizado sobre el ratio B/A. Devuelve (stats_IS, stats_OOS)."""
    is_t, oos_t = [], []
    pos = None       # [dir, entry, sl, tp, bars, pos_ts]
    pending = None    # (dir, ts)
    n = len(ts_ns)
    upper = mid + k * std
    lower = mid - k * std

    for i in range(n):
        ts = ts_ns[i]

        # Entrada pendiente -> abre al open de la barra actual
        if pending is not None and pos is None:
            direction = pending[0]
            price = r_open[i]
            if direction == 1:
                sl = price - sl_extra * pending[2]
                tp = pending[3]  # mid congelado en la señal
            else:
                sl = price + sl_extra * pending[2]
                tp = pending[3]
            pos = [direction, price, sl, tp, 0, pending[1]]
            pending = None

        if pos is not None:
            d, entry, sl, tp, bars, pos_ts = pos
            risk = abs(entry - sl) or 1e-9
            closed = False
            pnl_r = 0.0
            if d == 1:
                if r_low[i] <= sl:
                    pnl_r = -1.0
                    closed = True
                elif r_high[i] >= tp:
                    pnl_r = (tp - entry) / risk
                    closed = True
            else:
                if r_high[i] >= sl:
                    pnl_r = -1.0
                    closed = True
                elif r_low[i] <= tp:
                    pnl_r = (entry - tp) / risk
                    closed = True
            if not closed:
                bars += 1
                if bars >= max_b:
                    pnl_r = (r_close[i] - entry) * d / risk
                    closed = True
                else:
                    pos[4] = bars
            if closed:
                pnl_r -= fee * entry / risk  # comisión round-trip del par completo, en R
                (is_t if pos_ts <= is_end_ns else oos_t).append(pnl_r)
                pos = None

        if pos is None and pending is None and i >= n_win:
            if np.isnan(mid[i]) or np.isnan(std[i]) or std[i] <= 0:
                continue
            # Confirmación de reversión al cierre: fuera de banda en i-1, dentro (cruzada) en i
            if r_close[i - 1] < lower[i - 1] and r_close[i] > lower[i]:
                pending = (1, ts, std[i], mid[i])
            elif r_close[i - 1] > upper[i - 1] and r_close[i] < upper[i]:
                pending = (-1, ts, std[i], mid[i])
    return stats(is_t), stats(oos_t)


def audit_pair(sym_a, sym_b):
    _, df_a = fetch_binance_h4(sym_a)
    _, df_b = fetch_binance_h4(sym_b)
    if df_a is None or df_b is None:
        return None

    df = build_ratio_frame(df_a, df_b)

    last_ts = df.index.max()
    is_end_ts = last_ts - pd.Timedelta(days=OOS_DAYS)
    is_end_ns = is_end_ts.value

    ts_ns = df.index.values.astype('datetime64[ns]').astype('int64')
    r_open = df['r_open'].values.astype('float64')
    r_high = df['r_high'].values.astype('float64')
    r_low = df['r_low'].values.astype('float64')
    r_close = df['r_close'].values.astype('float64')
    r_close_series = df['r_close']

    N_WINDOWS = [20, 40, 60]
    K_BANDS = [1.5, 2.0, 2.5]
    SL_EXTRAS = [0.5, 1.0, 1.5]
    MAX_Bs = [8, 12, 16]

    best = None
    fallback = None  # mayor N_IS, por si ninguna combo llega a 30

    for n_win in N_WINDOWS:
        mid_s = r_close_series.rolling(n_win).mean()
        std_s = r_close_series.rolling(n_win).std()
        mid = mid_s.values.astype('float64')
        std = std_s.values.astype('float64')
        for k in K_BANDS:
            for sl_extra in SL_EXTRAS:
                for max_b in MAX_Bs:
                    is_s, oos_s = simulate_arrays(ts_ns, r_open, r_high, r_low, r_close, mid, std,
                                                   n_win, k, sl_extra, max_b, is_end_ns)
                    cand = {'n_win': n_win, 'k': k, 'sl_extra': sl_extra, 'max_b': max_b,
                            'is': is_s, 'oos': oos_s}
                    # Selección SOLO con métricas IS (nunca mirar OOS al elegir)
                    if is_s['n'] >= 30:
                        if best is None or is_s['pf'] > best['is']['pf']:
                            best = cand
                    if fallback is None or is_s['n'] > fallback['is']['n']:
                        fallback = cand

    chosen = best if best is not None else fallback
    return chosen


def classify(oos, is_n):
    """Árbol de decisión de 4 estados, SKILL.md sección 4 / Risk Filter v2."""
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
        print(f'\n[Auditando ratio {sym_b}/{sym_a}]')
        chosen = audit_pair(sym_a, sym_b)
        if chosen is None:
            print('  ERROR: sin datos suficientes, se omite.')
            continue
        is_s, oos_s = chosen['is'], chosen['oos']
        estado = classify(oos_s, is_s['n'])
        print(f"  Params IS-only: n_win={chosen['n_win']} k={chosen['k']} "
              f"sl_extra={chosen['sl_extra']} max_b={chosen['max_b']}")
        print(f"  IS  N={is_s['n']:3d} WR={is_s['wr']:5.1f}% PF={is_s['pf']:.2f} PnL={is_s['pnl']:+.1f}R")
        print(f"  OOS N={oos_s['n']:3d} WR={oos_s['wr']:5.1f}% PF={oos_s['pf']:.2f} PnL={oos_s['pnl']:+.1f}R "
              f"MaxDD={oos_s['maxdd']:.1f}R Streak={oos_s['streak']} Calmar={oos_s['calmar']:.2f}  [{estado}]")
        results.append({'ratio': f'{sym_b}/{sym_a}', 'activo_operado': sym_b, 'activo_base': sym_a,
                         'estado': estado, 'params': chosen, 'is': is_s, 'oos': oos_s})

    out_path = os.path.join('scratch', 'eth_btc_ratio_resultados.json')
    with open(out_path, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    print(f'\nResultados guardados en {out_path}')
