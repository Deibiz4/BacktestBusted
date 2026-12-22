"""
Auditoria institucional: Grid Trading Bot (Volatilidad Neutral) H1 -- 35 monedas.

Fila #14 de analisis/RETEST_100_ESTRATEGIAS_TRACKING.md. Nota de Notion: "Grid de
ordenes buy/sell equidistantes alrededor del precio. Gana con oscilacion, pierde en
trending fuerte." Backtest previo (2026-04-23) solo probo BTC/ETH/SOL y encontro
PF maximo = 0.51 (ninguna config rentable) -- DESCARTADA. Esta auditoria extiende
el mismo motor (scripts/divisas/backtest_grid_bot.py, reutilizado sin modificar su
logica de simulacion) al universo completo de 35 monedas del watchlist maestro, con
particion temporal dinamica estandar del protocolo (IS = todo el historico previo,
OOS = ultimos 365 dias moviles) en vez del corte fijo 2023/2025 del script original.

ADAPTACION METODOLOGICA (documentada explicitamente, ver README de la estrategia):
Un grid de ordenes persistentes NO es una estrategia de entrada unica con SL/TP como
Donchian/CCI/CVD -- no encaja de forma natural en el framework simulate_<x> estandar
de audit_strategy_engine.py (una entrada, un R-multiplo, una salida). En vez de forzar
esa conversion, este script:
  1. Reutiliza la simulacion nativa del grid tal cual (round trips con PnL en % de
     capital desplegado, PnL de un round trip completo = +spacing_pct - 2*comision).
  2. Selecciona el mejor combo (spacing x n_levels x window_days) por moneda SOLO con
     metricas IS (nunca mirando OOS), igual disciplina anti-sobreajuste que el resto
     del catalogo.
  3. Para poder aplicar el Filtro de Riesgo Institucional v2 (que esta expresado en
     unidades "R"), se define R := spacing_pct del combo elegido (la ganancia bruta de
     UN round trip exitoso es aproximadamente 1 spacing -- es la unidad de riesgo/
     recompensa nativa del grid, igual que 1R es la unidad nativa de un trade con SL).
     pnl_R de cada round trip = pnl_pct / spacing_pct. MaxDD_R y Calmar se calculan
     sobre la curva de equity acumulada en esas unidades R.
  4. WR, PF, N_trades se mantienen nativos (no requieren conversion).
Esta adaptacion se documenta explicitamente en el README de la estrategia -- no se
fuerza el patron simulate_<x> estandar sobre una logica de inventario/grid que no lo
admite de forma honesta.
"""

import json
import os
import sys
import numpy as np
import pandas as pd
from datetime import datetime, timezone, timedelta

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.join(ROOT_DIR, 'scripts', 'divisas'))
from backtest_grid_bot import simulate_grid_window, run_grid_backtest  # noqa: E402

DATA_DIR_1H = os.path.join(ROOT_DIR, 'scratch', 'data_1h')
WATCHLIST_FILE = os.path.join(ROOT_DIR, 'estrategias', 'watchlist_maestro.json')
OUT_DIR = os.path.join(ROOT_DIR, 'estrategias', 'grid_bot_h1')
os.makedirs(OUT_DIR, exist_ok=True)

SPACINGS = [0.005, 0.010, 0.015, 0.020]
N_LEVELS = [5, 10]
WINDOW_DAYS = [15, 30]
COMBOS = [(sp, nl, wd) for sp in SPACINGS for nl in N_LEVELS for wd in WINDOW_DAYS]

MIN_N_IS = 30
MIN_N_OOS = 20
MIN_WR_OOS = 38.0
MAX_DD_OOS_R = 8.0
MAX_STREAK_OOS = 6
MIN_CALMAR_OOS = 1.50
MIN_PF_OOS = 1.10


def load_watchlist():
    with open(WATCHLIST_FILE, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return [a['symbol'] for a in data['activos']]


def load_h1(symbol):
    path = os.path.join(DATA_DIR_1H, f"{symbol}_1h.csv")
    if not os.path.exists(path):
        return None
    df = pd.read_csv(path)
    if 'timestamp' not in df.columns or len(df) < 200:
        return None
    df['dt'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
    df = df.sort_values('timestamp').drop_duplicates('timestamp').set_index('dt')
    return df[['open', 'high', 'low', 'close']]


def trade_stats_native(trades):
    if not trades:
        return dict(n=0, wr=0.0, pf=0.0, pnl_pct=0.0)
    wins = [r for r in trades if r > 0]
    losses = [r for r in trades if r <= 0]
    wr = len(wins) / len(trades) * 100.0
    pf = (sum(wins) / abs(sum(losses))) if losses and sum(losses) != 0 else 99.0
    pnl_pct = sum(trades) * 100.0
    return dict(n=len(trades), wr=round(wr, 1), pf=round(pf, 2), pnl_pct=round(pnl_pct, 2))


def risk_stats_R(trades, spacing):
    """Convierte trades (PnL fraccional) a unidades R := spacing y calcula
    MaxDD_R, MaxStreak y Calmar sobre la curva de equity acumulada."""
    if not trades:
        return dict(maxdd_r=0.0, streak=0, calmar=0.0, pnl_r=0.0)
    pnl_r = np.array(trades) / spacing
    equity = np.cumsum(pnl_r)
    peak = np.maximum.accumulate(np.concatenate(([0.0], equity)))[1:]
    dd = peak - equity
    maxdd_r = float(dd.max()) if len(dd) else 0.0

    streak = 0
    max_streak = 0
    for r in trades:
        if r <= 0:
            streak += 1
            max_streak = max(max_streak, streak)
        else:
            streak = 0

    total_pnl_r = float(pnl_r.sum())
    calmar = (total_pnl_r / maxdd_r) if maxdd_r > 0 else (99.0 if total_pnl_r > 0 else 0.0)
    return dict(maxdd_r=round(maxdd_r, 2), streak=max_streak, calmar=round(calmar, 2), pnl_r=round(total_pnl_r, 2))


def classify(n_is, n_oos, wr_oos, pf_oos, pnl_oos_pct, maxdd_r_oos, streak_oos, calmar_oos):
    """Arbol de decision de 4 estados (SKILL.md seccion 4), adaptado: PnL_OOS en
    % nativo (>0 <=> pnl_r>0, son proporcionales), resto de metricas en R nativas."""
    descartada = (
        pnl_oos_pct <= 0 or pf_oos < 1.00 or wr_oos < MIN_WR_OOS
        or maxdd_r_oos > MAX_DD_OOS_R or streak_oos > MAX_STREAK_OOS
    )
    if descartada:
        return 'DESCARTADA'
    if n_oos < MIN_N_OOS or n_is < MIN_N_IS:
        return 'MUESTRA INSUFICIENTE'
    if 1.00 <= pf_oos < MIN_PF_OOS:
        return 'BREAKEVEN / EN OBSERVACION'
    if (pf_oos >= MIN_PF_OOS and wr_oos >= MIN_WR_OOS and maxdd_r_oos <= MAX_DD_OOS_R
            and streak_oos <= MAX_STREAK_OOS and calmar_oos >= MIN_CALMAR_OOS and pnl_oos_pct > 0):
        return 'VALIDADA'
    return 'BREAKEVEN / EN OBSERVACION'


def audit_coin(symbol, cutoff_ts):
    df = load_h1(symbol)
    if df is None:
        return dict(symbol=symbol, error='sin datos H1 cacheados')

    df_is = df[df.index < cutoff_ts]
    df_oos = df[df.index >= cutoff_ts]

    years_is = (df_is.index[-1] - df_is.index[0]).days / 365.25 if len(df_is) > 1 else 0.0
    days_oos = (df_oos.index[-1] - df_oos.index[0]).days if len(df_oos) > 1 else 0.0

    if len(df_is) < 200:
        return dict(symbol=symbol, error=f'historico IS insuficiente ({len(df_is)} barras, {years_is:.2f}a)')

    # --- seleccion de combo SOLO con metricas IS ---
    best = None
    for spacing, n_lv, wd in COMBOS:
        trades_is = run_grid_backtest(df_is, spacing, n_lv, wd)
        s_is = trade_stats_native(trades_is)
        if s_is['n'] == 0:
            continue
        # criterio de seleccion IS: maximizar PF, desempate por PnL% IS
        key = (s_is['pf'], s_is['pnl_pct'])
        if best is None or key > best['key']:
            best = dict(spacing=spacing, n_lv=n_lv, wd=wd, is_stats=s_is, key=key)

    if best is None:
        return dict(symbol=symbol, error='ninguna combinacion genero trades IS')

    spacing, n_lv, wd = best['spacing'], best['n_lv'], best['wd']
    s_is = best['is_stats']

    trades_oos = run_grid_backtest(df_oos, spacing, n_lv, wd)
    s_oos = trade_stats_native(trades_oos)
    r_oos = risk_stats_R(trades_oos, spacing)

    verdict = classify(
        n_is=s_is['n'], n_oos=s_oos['n'], wr_oos=s_oos['wr'], pf_oos=s_oos['pf'],
        pnl_oos_pct=s_oos['pnl_pct'], maxdd_r_oos=r_oos['maxdd_r'],
        streak_oos=r_oos['streak'], calmar_oos=r_oos['calmar']
    )

    return dict(
        symbol=symbol, error=None,
        spacing_pct=round(spacing * 100, 1), n_levels=n_lv, window_days=wd,
        years_is=round(years_is, 2), days_oos=round(days_oos, 1),
        n_is=s_is['n'], wr_is=s_is['wr'], pf_is=s_is['pf'], pnl_is_pct=s_is['pnl_pct'],
        n_oos=s_oos['n'], wr_oos=s_oos['wr'], pf_oos=s_oos['pf'], pnl_oos_pct=s_oos['pnl_pct'],
        maxdd_oos_r=r_oos['maxdd_r'], streak_oos=r_oos['streak'], calmar_oos=r_oos['calmar'],
        pnl_oos_r=r_oos['pnl_r'],
        veredicto=verdict,
    )


def main():
    symbols = load_watchlist()
    cutoff_ts = pd.Timestamp(datetime.now(timezone.utc) - timedelta(days=365))
    print(f'Corte IS/OOS: {cutoff_ts} (365 dias moviles)')
    print(f'Universo: {len(symbols)} monedas | Combos por moneda: {len(COMBOS)}')

    rows = []
    for sym in symbols:
        r = audit_coin(sym, cutoff_ts)
        rows.append(r)
        if r.get('error'):
            print(f'  {sym:8s} -> ERROR: {r["error"]}')
        else:
            print(f'  {sym:8s} -> sp={r["spacing_pct"]}% lv={r["n_levels"]} wd={r["window_days"]}d | '
                  f'IS PF={r["pf_is"]} N={r["n_is"]} | OOS PF={r["pf_oos"]} WR={r["wr_oos"]}% '
                  f'N={r["n_oos"]} PnL={r["pnl_oos_pct"]}% MaxDD={r["maxdd_oos_r"]}R -> {r["veredicto"]}')

    out_path = os.path.join(OUT_DIR, 'raw_audit_results.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(rows, f, indent=2, default=str)
    print(f'\nResultados crudos guardados en {out_path}')

    validas = [r for r in rows if r.get('veredicto') == 'VALIDADA']
    print(f'\nVALIDADA: {len(validas)} / {len(symbols)}')


if __name__ == '__main__':
    main()
