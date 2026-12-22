"""
Backtest: Grid Trading Bot (Volatilidad Neutral)

Logica: se colocan ordenes de compra y venta en niveles equidistantes
alrededor del precio. Cada vez que el precio oscila entre dos niveles
consecutivos, se completa un "round trip" (compra + venta) con ganancia
igual al spacing. Funciona bien en rangos, pierde en tendencias fuertes.

Simulacion H1 con ventanas mensuales (grid se resetea cada 30 dias).
Cada round trip = 1 trade con PnL = spacing_pct - 2*comision.
Trades incompletos al vencimiento de la ventana se cierran al precio actual.

Parametros de grid:
  spacing_pct: separacion entre niveles (% del precio)
  n_levels: numero de niveles por cada lado (total = 2*n_levels)
  window_days: duracion de cada ventana antes de resetear

IS: 2023-2024 | OOS: 2025-hoy
Activos: BTC, ETH, SOL (Binance Futures perp H1)
Comision: 0.04% por lado (taker Binance)
"""

import requests
import pandas as pd
import numpy as np
import time
import sys
from datetime import timedelta

COINS = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT']
START   = pd.Timestamp('2023-01-01', tz='UTC')
IS_END  = pd.Timestamp('2025-01-01', tz='UTC')
OOS_END = pd.Timestamp('2026-04-23', tz='UTC')

COMMISSION = 0.0004   # 0.04% por lado = 0.08% round trip

OUT_CSV = 'scripts/divisas/results/backtest_grid_bot.csv'

# grid de parametros
SPACINGS     = [0.005, 0.010, 0.015, 0.020]   # 0.5%, 1%, 1.5%, 2%
N_LEVELS     = [5, 10]                          # niveles por lado
WINDOW_DAYS  = [15, 30]                         # duracion ventana en dias


# ── datos ─────────────────────────────────────────────────────────────────────
def to_ms(ts):
    return int(ts.timestamp() * 1000)


def fetch_futures_h1(symbol):
    """Descarga H1 de Binance Futures (solo OHLCV, sin taker_buy)."""
    url  = 'https://fapi.binance.com/fapi/v1/klines'
    cols = ['open_time','open','high','low','close','volume',
            'close_time','qv','n','tbv','tqv','ignore']
    rows = []
    cur  = to_ms(START)
    end  = to_ms(OOS_END)

    while cur < end:
        try:
            r = requests.get(url, params={
                'symbol': symbol, 'interval': '1h',
                'startTime': cur, 'endTime': end, 'limit': 1500
            }, timeout=30)
            data = r.json()
        except Exception as e:
            print(f'  ERROR {symbol}: {e}')
            break

        if not data or isinstance(data, dict):
            break
        rows.extend(data)
        cur = data[-1][0] + 1
        if len(data) < 1500:
            break
        time.sleep(0.05)

    if not rows:
        return None

    df = pd.DataFrame(rows, columns=cols)
    df['ts'] = pd.to_datetime(df['open_time'], unit='ms', utc=True)
    df = df.set_index('ts')
    for c in ['open', 'high', 'low', 'close']:
        df[c] = df[c].astype(float)
    return df[['open', 'high', 'low', 'close']]


# ── simulacion del grid ───────────────────────────────────────────────────────
def simulate_grid_window(df_window, spacing, n_levels):
    """
    Simula un grid en una ventana de datos H1.
    Retorna lista de PnLs de cada round trip completado (en R multiples
    donde R = 1 unidad de spacing).

    Logica simplificada:
      - Precio de entrada = primer close de la ventana
      - Niveles: entry * (1 + k*spacing) para k en [-n_levels..+n_levels]
      - Se cuenta cuantas veces el precio cruza cada par de niveles consecutivos
      - Cada cruce completo (A->B->A o B->A->B) = 1 round trip ganador
      - Al final de la ventana: posiciones abiertas se cierran con PnL actual
    """
    if df_window.empty or len(df_window) < 2:
        return []

    entry_price = df_window['open'].iloc[0]
    closes      = df_window['close'].values
    highs       = df_window['high'].values
    lows        = df_window['low'].values

    # calcular niveles del grid
    levels = [entry_price * (1.0 + k * spacing)
              for k in range(-n_levels, n_levels + 1)]

    # Para cada par de niveles consecutivos, contar round trips.
    # Un round trip = precio va de nivel[i] a nivel[i+1] y vuelve (o viceversa).
    # Simplificacion: contar cuantas veces el precio cruza el midpoint entre
    # dos niveles consecutivos en ambas direcciones.

    round_trips = 0
    open_longs  = 0   # posiciones long abiertas
    unrealized_sum = 0.0

    # Usamos enfoque por barras: para cada bar H1, revisamos cuantos niveles
    # fueron cruzados (high > nivel > previous_close o low < nivel < previous_close)
    prev_close = entry_price

    # Estado: en cada nivel, tenemos una "orden" en espera
    # Si precio sube por encima de nivel_i (que teniamos como sell): venta completada
    # Si precio baja por debajo de nivel_i (que teniamos como buy): compra completada

    # Simplificacion practica: contar oscilaciones entre niveles consecutivos
    # Para cada par (level_i, level_{i+1}):
    #   Si precio cruzó level_i subiendo: potencial compra (si venia de abajo) o venta
    #   Tracking del estado actual del precio en terminos de nivel

    # Enfoque mas simple y robusto: contar transiciones entre zonas de niveles
    # Determinar el "bucket" actual del precio (entre que dos niveles esta)
    # Cada vez que cambia de bucket = una media transaccion
    # Dos cambios de bucket = un round trip

    def get_bucket(price):
        for i in range(len(levels) - 1):
            if levels[i] <= price < levels[i + 1]:
                return i
        if price >= levels[-1]:
            return len(levels) - 1
        return -1   # por debajo del grid

    prev_bucket = get_bucket(prev_close)
    transitions = 0   # cada transicion de bucket = medio trade

    # Tambien rastrear posiciones abiertas para PnL al cierre
    # Cada vez que precio cae por nivel i: compramos a ese nivel
    # Cada vez que precio sube por nivel i+1: vendemos a nivel i+1
    # => PnL = spacing - 2*commission

    # Forma directa: contar cuantos pares (nivel_bajo, nivel_alto) completan round trips
    # usando high/low de cada barra

    # Metodo: para cada barra, ver cuantos niveles cruzó en cada direccion
    buys_filled  = {}   # nivel -> precio de compra
    sells_filled = {}   # nivel -> precio de venta

    pnl_list = []

    for i in range(len(closes)):
        hi = highs[i]
        lo = lows[i]
        cl = closes[i]

        for j, lv in enumerate(levels):
            # si hay una orden de compra en este nivel y el low baja hasta ahi
            if j < len(levels) - 1:
                if lo <= lv and lv > prev_close:
                    # precio bajo hasta este nivel -> compra a lv
                    if lv not in buys_filled:
                        buys_filled[lv] = lv

                # si hay compra abierta en nivel j y el high llega al nivel j+1 -> venta
                if lv in buys_filled and hi >= levels[j + 1]:
                    sell_price = levels[j + 1]
                    buy_price  = buys_filled.pop(lv)
                    pnl = (sell_price - buy_price) / buy_price - 2 * COMMISSION
                    pnl_list.append(pnl)

            # si hay una orden de venta en nivel j+1 y el high supera ese nivel
            if j > 0:
                if hi >= lv and lv < prev_close:
                    # precio sube hasta este nivel -> short a lv
                    if lv not in sells_filled:
                        sells_filled[lv] = lv

                # si hay short abierto en nivel j y el low baja al nivel j-1 -> cubre
                if lv in sells_filled and lo <= levels[j - 1]:
                    cover_price = levels[j - 1]
                    sell_price  = sells_filled.pop(lv)
                    pnl = (sell_price - cover_price) / sell_price - 2 * COMMISSION
                    pnl_list.append(pnl)

        prev_close = cl

    # posiciones abiertas al final de la ventana
    final_price = closes[-1]
    for buy_lv, buy_price in buys_filled.items():
        pnl = (final_price - buy_price) / buy_price - 2 * COMMISSION
        pnl_list.append(pnl)
    for sell_lv, sell_price in sells_filled.items():
        pnl = (sell_price - final_price) / sell_price - 2 * COMMISSION
        pnl_list.append(pnl)

    return pnl_list


def run_grid_backtest(df, spacing, n_levels, window_days):
    """
    Ejecuta el grid en ventanas de window_days dias.
    En cada ventana resetea el grid centrado en el precio actual.
    """
    all_trades = []
    start_idx  = df.index[0]
    end_idx    = df.index[-1]
    cur        = start_idx

    while cur <= end_idx:
        next_cur = cur + pd.Timedelta(days=window_days)
        window   = df[(df.index >= cur) & (df.index < next_cur)]
        if len(window) > 1:
            trades = simulate_grid_window(window, spacing, n_levels)
            all_trades.extend(trades)
        cur = next_cur

    return all_trades


# ── estadisticas ──────────────────────────────────────────────────────────────
def stats(trades):
    if not trades:
        return dict(n=0, wr=0.0, pf=0.0, pnl_pct=0.0)
    wins   = [r for r in trades if r > 0]
    losses = [r for r in trades if r <= 0]
    wr     = len(wins) / len(trades)
    pf     = sum(wins) / abs(sum(losses)) if losses and sum(losses) != 0 else 99.0
    pnl    = sum(trades) * 100   # en %
    return dict(n=len(trades), wr=round(wr * 100, 1), pf=round(pf, 2), pnl_pct=round(pnl, 1))


def flag(is_s, oos_s):
    ok_oos = oos_s['pf'] >= 1.4 and oos_s['wr'] >= 55 and oos_s['n'] >= 20
    ok_is  = is_s['pf'] >= 1.2
    if ok_is and ok_oos:
        return 'IS+OOS'
    if ok_oos:
        return 'OOS_only'
    return '--'


# ── main ──────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    results = []

    for coin in COINS:
        print(f'\n{"=" * 55}')
        print(f'{coin} — descargando H1 Binance Futures...')
        df = fetch_futures_h1(coin)
        if df is None:
            print(f'  ERROR: sin datos para {coin}')
            continue
        print(f'  {len(df)} barras H1')
        sys.stdout.flush()

        df_is  = df[df.index <  IS_END]
        df_oos = df[df.index >= IS_END]

        for spacing in SPACINGS:
            for n_lv in N_LEVELS:
                for wd in WINDOW_DAYS:
                    t_is  = run_grid_backtest(df_is,  spacing, n_lv, wd)
                    t_oos = run_grid_backtest(df_oos, spacing, n_lv, wd)
                    s_is  = stats(t_is)
                    s_oos = stats(t_oos)
                    f     = flag(s_is, s_oos)

                    results.append(dict(
                        coin=coin,
                        spacing_pct=round(spacing * 100, 1),
                        n_levels=n_lv,
                        window_days=wd,
                        IS_n=s_is['n'],    IS_wr=s_is['wr'],   IS_pf=s_is['pf'],
                        IS_pnl=s_is['pnl_pct'],
                        OOS_n=s_oos['n'],  OOS_wr=s_oos['wr'], OOS_pf=s_oos['pf'],
                        OOS_pnl=s_oos['pnl_pct'],
                        flag=f
                    ))

                    status = f if f != '--' else ''
                    print(f'  [{coin}] sp={spacing*100:.1f}% lv={n_lv} wd={wd}d '
                          f'| IS PF={s_is["pf"]:.2f} pnl={s_is["pnl_pct"]:.1f}% '
                          f'| OOS PF={s_oos["pf"]:.2f} pnl={s_oos["pnl_pct"]:.1f}% '
                          f'WR={s_oos["wr"]}% N={s_oos["n"]}  {status}')
                    sys.stdout.flush()

    df_out = pd.DataFrame(results).sort_values('OOS_pnl', ascending=False)
    df_out.to_csv(OUT_CSV, index=False)
    print(f'\nCSV guardado: {OUT_CSV}')

    print('\n' + '=' * 55)
    print('RESUMEN FINAL')
    print('=' * 55)

    viables = df_out[df_out['flag'] != '--']
    if viables.empty:
        print('NINGUNA configuracion supera los criterios.')
        print('\nTop 10 por OOS PnL:')
        cols = ['coin','spacing_pct','n_levels','window_days',
                'IS_pf','OOS_pf','OOS_wr','OOS_pnl','OOS_n','flag']
        print(df_out.head(10)[cols].to_string(index=False))
    else:
        print(f'{len(viables)} configuraciones viables:')
        cols = ['coin','spacing_pct','n_levels','window_days',
                'IS_pf','OOS_pf','OOS_wr','OOS_pnl','OOS_n','flag']
        print(viables[cols].to_string(index=False))
