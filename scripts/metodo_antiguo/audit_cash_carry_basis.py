#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit_cash_carry_basis.py — Auditoria standalone de Cash & Carry Arbitrage
(Basis Trade), fila #20 de analisis/RETEST_100_ESTRATEGIAS_TRACKING.md.

Estrategia delta-neutral: LONG spot + SHORT perp simultaneo, mismo nocional.
El "yield" es el funding rate (fapi/v1/fundingRate) cobrado cada 8h por
mantener el SHORT del perp cuando el funding es positivo. NO hay exposicion
direccional al precio -> no hay ATR/SL/TP de precio, no hay R-multiplo de la
forma estandar del catalogo. Ver README.md de la carpeta de la estrategia
para la justificacion completa de esta desviacion metodologica (mismo tipo
de desviacion documentada que scripts/auditoria/audit_grid_bot_h1.py).

Fuente de datos: historico REAL de funding pagado, YA cacheado en
scratch/data_funding_rate/<PAR>USDT_funding.csv por el trabajo previo/paralelo
de descarga masiva (download_funding_rate_h4.py, mismo patron de CVD/OI/Premium).
Este script NO modifica ese cache, solo lo lee. Se verifico independientemente
(ver README) que fapi/v1/fundingRate retiene historico COMPLETO desde el
lanzamiento del contrato (NO limitado a ~30 dias como Open Interest).

Universo: subconjunto de 7 monedas de mayor liquidez del watchlist maestro
(BTC, ETH, SOL, BNB, XRP, DOGE, ADA) -- ver README para justificacion de por
que no se usan las 35 (edge depende del nivel de funding historico, no de la
moneda especifica en una estrategia de rendimiento no direccional).

Metodologia:
- Serie diaria de funding total (suma de las ~3 fundings de 8h por dia).
- Señal (sin lookahead): media movil de N dias de la serie diaria, DESPLAZADA
  1 dia (solo funding YA PUBLICADO al momento de decidir), anualizada
  (x365) y comparada contra un umbral de entrada / salida (histeresis).
- Entrar (abrir LONG spot + SHORT perp) cuando el funding anualizado
  reciente supera el umbral de entrada; salir (cerrar ambas piernas) cuando
  cae por debajo del umbral de salida.
- Comisiones: 0.08% por pierna, 2 piernas al entrar + 2 piernas al salir =
  4 comisiones por ciclo completo (0.32% del nocional por ciclo).
- Seleccion de parametros SOLO con metricas IS (historico previo a los
  ultimos 365 dias). Evaluacion ciega en OOS (ultimos 365 dias moviles).
"""
import os
import json
import numpy as np
import pandas as pd

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FUNDING_DIR = os.path.join(ROOT_DIR, 'scratch', 'data_funding_rate')
OUT_DIR = os.path.join(ROOT_DIR, 'estrategias', 'cash_carry_basis_d1')
os.makedirs(OUT_DIR, exist_ok=True)

COINS = ['BTC', 'ETH', 'SOL', 'BNB', 'XRP', 'DOGE', 'ADA']

COMMISSION_PER_LEG = 0.0008  # 0.08%
ENTRY_COST = 2 * COMMISSION_PER_LEG   # abrir spot + abrir perp
EXIT_COST = 2 * COMMISSION_PER_LEG    # cerrar spot + cerrar perp
ROUND_TRIP_COST = ENTRY_COST + EXIT_COST  # 0.32%

ENTRY_THRESHOLDS = [0.05, 0.08, 0.10, 0.15, 0.20]   # funding anualizado
EXIT_THRESHOLDS = [0.00, 0.02, 0.05]                # histeresis (debe ser < entry)
WINDOWS = [7, 14, 30]                               # dias de rolling mean

OOS_DAYS = 365
MIN_IS_DAYS = 365   # al menos 1 año de historico IS para confiar en la seleccion


def load_daily_funding(symbol):
    path = os.path.join(FUNDING_DIR, f'{symbol}USDT_funding.csv')
    if not os.path.exists(path):
        return None
    df = pd.read_csv(path)
    df['dt'] = pd.to_datetime(df['fundingTime'], unit='ms', utc=True)
    df['date'] = df['dt'].dt.floor('D')
    daily = df.groupby('date')['fundingRate'].sum().astype(float)
    full_idx = pd.date_range(daily.index.min(), daily.index.max(), freq='D', tz='UTC')
    daily = daily.reindex(full_idx, fill_value=0.0)
    daily.index.name = 'date'
    return daily


def simulate(daily_funding, entry_th, exit_th, window):
    """
    Simula el ciclo entrar/mantener/salir sobre TODA la serie (sin partir en
    IS/OOS aqui -- la posicion puede cruzar la frontera temporal, se simula
    una sola vez y se filtra despues por fecha para metricas).
    Devuelve DataFrame diario con: in_position, daily_pnl_pct (funding neto
    de comisiones ese dia, en % de nocional), entry_event, exit_event.
    """
    ann_signal = (daily_funding.rolling(window).mean() * 365).shift(1)
    n = len(daily_funding)
    in_pos = np.zeros(n, dtype=bool)
    pnl = np.zeros(n)
    entry_evt = np.zeros(n, dtype=bool)
    exit_evt = np.zeros(n, dtype=bool)

    position = False
    for i in range(n):
        sig = ann_signal.iloc[i]
        if np.isnan(sig):
            in_pos[i] = position
            continue
        if not position and sig >= entry_th:
            position = True
            entry_evt[i] = True
            pnl[i] -= ENTRY_COST
        if position:
            pnl[i] += daily_funding.iloc[i]
            in_pos[i] = True
            if sig < exit_th:
                position = False
                exit_evt[i] = True
                pnl[i] -= EXIT_COST
    # cerrar posicion abierta al final del historico (marca a mercado, coste de salida)
    if position:
        pnl[-1] -= EXIT_COST
        exit_evt[-1] = True

    out = pd.DataFrame({
        'daily_pnl_pct': pnl,
        'in_position': in_pos,
        'entry_event': entry_evt,
        'exit_event': exit_evt,
        'raw_funding': daily_funding.values,
    }, index=daily_funding.index)
    return out


def period_metrics(df_period):
    """Metricas de una porcion (IS u OOS) de la simulacion, con curva de
    equity reiniciada a 0 al inicio del periodo (equity independiente por
    periodo, igual criterio que el resto del catalogo trata IS vs OOS)."""
    n_days = len(df_period)
    if n_days == 0:
        return None
    equity = df_period['daily_pnl_pct'].cumsum()
    total_return_pct = equity.iloc[-1] * 100
    years = n_days / 365.0
    annualized_return_pct = (total_return_pct / years) if years > 0 else 0.0
    running_max = equity.cummax()
    drawdown = (running_max - equity) * 100  # en puntos porcentuales de nocional
    max_dd_pct = drawdown.max()
    calmar = (annualized_return_pct / max_dd_pct) if max_dd_pct > 1e-9 else (
        float('inf') if annualized_return_pct > 0 else 0.0)
    time_in_market_pct = df_period['in_position'].mean() * 100
    n_cycles = int(df_period['exit_event'].sum())
    in_pos_days = df_period[df_period['in_position']]
    if len(in_pos_days) > 0:
        avg_funding_ann_when_in = in_pos_days['raw_funding'].mean() * 365 * 100
        pct_days_negative_in_pos = (in_pos_days['raw_funding'] < 0).mean() * 100
        # racha mas larga de dias consecutivos con funding diario negativo estando dentro
        neg = (in_pos_days['raw_funding'] < 0).astype(int).values
        longest_neg_streak = 0
        cur = 0
        for v in neg:
            cur = cur + 1 if v else 0
            longest_neg_streak = max(longest_neg_streak, cur)
    else:
        avg_funding_ann_when_in = 0.0
        pct_days_negative_in_pos = 0.0
        longest_neg_streak = 0
    worst_day_pct = df_period['daily_pnl_pct'].min() * 100
    return {
        'n_days': n_days,
        'total_return_pct': round(total_return_pct, 4),
        'annualized_return_pct': round(annualized_return_pct, 4),
        'max_drawdown_pct': round(max_dd_pct, 4),
        'calmar': round(calmar, 4) if calmar != float('inf') else 999.0,
        'time_in_market_pct': round(time_in_market_pct, 2),
        'n_cycles': n_cycles,
        'avg_funding_annualized_pct_in_pos': round(avg_funding_ann_when_in, 4),
        'pct_days_negative_funding_in_pos': round(pct_days_negative_in_pos, 2),
        'longest_negative_funding_streak_days': int(longest_neg_streak),
        'worst_single_day_pct': round(worst_day_pct, 4),
    }


def audit_coin(symbol):
    daily = load_daily_funding(symbol)
    if daily is None or len(daily) < (MIN_IS_DAYS + OOS_DAYS):
        return {
            'symbol': symbol, 'status': 'SIN_DATOS_SUFICIENTES',
            'n_days_total': 0 if daily is None else len(daily),
        }

    t_now = daily.index.max()
    oos_start = t_now - pd.Timedelta(days=OOS_DAYS)

    best = None
    for window in WINDOWS:
        for entry_th in ENTRY_THRESHOLDS:
            for exit_th in EXIT_THRESHOLDS:
                if exit_th >= entry_th:
                    continue
                sim = simulate(daily, entry_th, exit_th, window)
                is_part = sim[sim.index < oos_start]
                if len(is_part) < MIN_IS_DAYS:
                    continue
                is_m = period_metrics(is_part)
                if is_m is None or is_m['n_cycles'] < 2:
                    continue  # exige al menos 2 ciclos completos en IS para no seleccionar ruido
                # Seleccion SOLO con metricas IS: maximiza Calmar_IS, desempate por PnL_IS
                score = (is_m['calmar'], is_m['annualized_return_pct'])
                if best is None or score > best['score']:
                    best = {
                        'window': window, 'entry_th': entry_th, 'exit_th': exit_th,
                        'is_metrics': is_m, 'sim': sim, 'score': score,
                    }

    if best is None:
        return {
            'symbol': symbol, 'status': 'SIN_COMBO_IS_VIABLE',
            'n_days_total': len(daily),
        }

    sim = best['sim']
    oos_part = sim[sim.index >= oos_start]
    oos_m = period_metrics(oos_part)

    result = {
        'symbol': symbol,
        'status': 'EVALUADA',
        'n_days_total': len(daily),
        'window_dias': best['window'],
        'umbral_entrada_anualizado_pct': round(best['entry_th'] * 100, 2),
        'umbral_salida_anualizado_pct': round(best['exit_th'] * 100, 2),
    }
    for k, v in best['is_metrics'].items():
        result[f'IS_{k}'] = v
    for k, v in oos_m.items():
        result[f'OOS_{k}'] = v

    # Filtro de riesgo adaptado (carry, no R-multiplo -- ver README):
    # N_OOS_ciclos >= 2, PnL_OOS > 0, MaxDD_OOS <= 5% nocional, Calmar_OOS >= 1.5
    veredicto = 'DESCARTADA'
    if oos_m['n_cycles'] < 1:
        veredicto = 'MUESTRA_INSUFICIENTE'
    elif oos_m['total_return_pct'] <= 0:
        veredicto = 'DESCARTADA'
    elif oos_m['n_cycles'] < 2:
        veredicto = 'MUESTRA_INSUFICIENTE'
    elif oos_m['max_drawdown_pct'] > 5.0 or oos_m['calmar'] < 1.5:
        veredicto = 'DESCARTADA' if oos_m['calmar'] < 1.0 else 'BREAKEVEN_OBSERVACION'
    else:
        veredicto = 'VALIDADA'
    result['veredicto'] = veredicto
    return result


def main():
    rows = []
    for symbol in COINS:
        print(f'Auditando {symbol}...')
        r = audit_coin(symbol)
        rows.append(r)
        print(f'  -> {r.get("status")} veredicto={r.get("veredicto", "-")} '
              f'OOS_ann_ret={r.get("OOS_annualized_return_pct", "-")}')

    df = pd.DataFrame(rows)
    csv_path = os.path.join(OUT_DIR, 'monedas_validadas_y_descartadas.csv')
    df.to_csv(csv_path, index=False)
    print(f'\nGuardado {csv_path}')

    json_path = os.path.join(OUT_DIR, 'raw_audit_results.json')
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(rows, f, indent=2, default=str)
    print(f'Guardado {json_path}')

    validadas = [r for r in rows if r.get('veredicto') == 'VALIDADA']
    print(f'\nVALIDADAS: {len(validadas)}/{len(COINS)}')


if __name__ == '__main__':
    main()
