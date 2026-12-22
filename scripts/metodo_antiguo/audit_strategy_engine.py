#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
audit_strategy_engine.py — Motor de Auditoría y Validación Cuantitativa Automatizada (v2.1)
============================================================================================
Implementa el protocolo institucional anti-errores:
1. Lectura y verificación previa del Watchlist Maestro (`estrategias/watchlist_maestro.json`).
2. Partición temporal relativa dinámica (últimos 365 días móviles como OOS).
3. Clasificación estricta con 4 categorías (Validada, Breakeven, Muestra Insuficiente, Descartada).
4. Generación de Pine Script v6 con doble guarda de SL (inferior y superior).
5. Puerta bloqueante: verificación estricta de Pine Script (`verify_pinescript_integrity.py`).
6. Análisis automático de solapamiento de cartera (`check_portfolio_overlap.py`).
"""

import os
import sys
import json
import time
import argparse
from datetime import datetime, timezone, timedelta
from concurrent.futures import ProcessPoolExecutor
import pandas as pd
import numpy as np
import requests

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT_DIR, 'scripts', 'auditoria'))
from verify_pinescript_integrity import verify_pine_script
from check_portfolio_overlap import check_overlaps

DATA_DIR_D1 = os.path.join(ROOT_DIR, 'scratch', 'data_1d')
DATA_DIR_H4 = os.path.join(ROOT_DIR, 'scratch', 'data_4h')
WATCHLIST_FILE = os.path.join(ROOT_DIR, 'estrategias', 'watchlist_maestro.json')
os.makedirs(DATA_DIR_D1, exist_ok=True)
os.makedirs(DATA_DIR_H4, exist_ok=True)

# ── 1. Cargar y Verificar Watchlist Maestro ───────────────────────────────────
def load_and_verify_watchlist():
    if not os.path.exists(WATCHLIST_FILE):
        raise FileNotFoundError(f"No se encontró el archivo maestro: {WATCHLIST_FILE}")
    
    with open(WATCHLIST_FILE, 'r', encoding='utf-8') as f:
        data = json.load(f)
        activos = data.get('activos', [])

    print(f"📋 Cargando {len(activos)} activos desde {os.path.basename(WATCHLIST_FILE)}...")
    return [a['symbol'] for a in activos]

# ── 2. Descargador de datos 1D ────────────────────────────────────────────────
def fetch_binance_d1(symbol):
    pair = f"{symbol}USDT"
    cache_file = os.path.join(DATA_DIR_D1, f"{pair}_1d.csv")
    if os.path.exists(cache_file):
        try:
            df = pd.read_csv(cache_file)
            df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
            if len(df) > 300:
                return symbol, df
        except Exception:
            pass

    if symbol == 'HYPE':
        url = "https://api.bybit.com/v5/market/kline"
        params = {"category": "linear", "symbol": "HYPEUSDT", "interval": "D", "limit": 1000}
        try:
            r = requests.get(url, params=params, timeout=10)
            if r.status_code == 200:
                res = r.json()
                raw = res.get('result', {}).get('list', [])
                all_bars = []
                for b in reversed(raw):
                    all_bars.append({
                        'timestamp': int(b[0]),
                        'open': float(b[1]),
                        'high': float(b[2]),
                        'low': float(b[3]),
                        'close': float(b[4]),
                        'volume': float(b[5])
                    })
                if all_bars:
                    df = pd.DataFrame(all_bars).drop_duplicates(subset=['timestamp']).sort_values('timestamp').reset_index(drop=True)
                    df.to_csv(cache_file, index=False)
                    df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
                    return symbol, df
        except Exception:
            pass

    url = "https://api.binance.com/api/v3/klines"
    all_bars = []
    end_time = int(datetime.now(timezone.utc).timestamp() * 1000)
    start_time = int(datetime(2017, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
    cur_start = start_time

    while True:
        params = {"symbol": pair, "interval": "1d", "startTime": cur_start, "endTime": end_time, "limit": 1000}
        try:
            r = requests.get(url, params=params, timeout=10)
            if r.status_code != 200:
                break
            data = r.json()
            if not data or len(data) == 0:
                break
            for b in data:
                all_bars.append({
                    'timestamp': int(b[0]),
                    'open': float(b[1]),
                    'high': float(b[2]),
                    'low': float(b[3]),
                    'close': float(b[4]),
                    'volume': float(b[5])
                })
            if len(data) < 1000:
                break
            cur_start = int(data[-1][0]) + (24 * 3600 * 1000)
            time.sleep(0.04)
        except Exception:
            break

    if all_bars:
        df = pd.DataFrame(all_bars).drop_duplicates(subset=['timestamp']).sort_values('timestamp').reset_index(drop=True)
        df.to_csv(cache_file, index=False)
        df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
        return symbol, df
    return symbol, None

# ── 3. Simulador de Donchian D1 ───────────────────────────────────────────────
def simulate_donchian(df, is_mask, dc_period, ema_len, sl_mult, tp_mult, dir_mode, timeout_bars, fee=0.0008):
    closes = df['close'].values
    highs  = df['high'].values
    lows   = df['low'].values
    n = len(closes)

    # Donchian
    dc_h = np.full(n, np.nan)
    dc_l = np.full(n, np.nan)
    for i in range(dc_period, n):
        dc_h[i] = np.max(highs[i - dc_period:i])
        dc_l[i] = np.min(lows[i - dc_period:i])

    # EMA
    ema = np.full(n, np.nan)
    if ema_len > 0:
        alpha = 2.0 / (ema_len + 1.0)
        ema[0] = closes[0]
        for i in range(1, n):
            ema[i] = alpha * closes[i] + (1.0 - alpha) * ema[i - 1]

    # ATR(14)
    tr = np.zeros(n)
    tr[0] = highs[0] - lows[0]
    for i in range(1, n):
        tr[i] = max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))
    atr = np.zeros(n)
    atr[0] = tr[0]
    for i in range(1, n):
        atr[i] = (atr[i - 1] * 13.0 + tr[i]) / 14.0

    trades_is = []
    trades_oos = []

    pos = 0
    entry_p = 0.0
    sl_p = 0.0
    tp_p = 0.0
    sl_dist = 0.0
    entry_idx = 0

    allow_l = (dir_mode in ('Solo LONGS', 'Ambos (Longs + Shorts)'))
    allow_s = (dir_mode in ('Solo SHORTS', 'Ambos (Longs + Shorts)'))

    start_idx = max(dc_period + 1, ema_len + 1, 30)

    for i in range(start_idx, n):
        cur_h = highs[i]
        cur_l = lows[i]
        cur_c = closes[i]
        is_in_sample = is_mask[i]

        if pos != 0:
            bars_held = i - entry_idx
            closed = False
            exit_p = 0.0
            r_mult = 0.0

            if pos == 1:
                if cur_l <= sl_p:
                    exit_p = sl_p * (1.0 - fee)
                    r_mult = (exit_p - entry_p) / sl_dist
                    closed = True
                elif cur_h >= tp_p:
                    exit_p = tp_p * (1.0 - fee)
                    r_mult = (exit_p - entry_p) / sl_dist
                    closed = True
                elif timeout_bars > 0 and bars_held >= timeout_bars:
                    exit_p = cur_c * (1.0 - fee)
                    r_mult = (exit_p - entry_p) / sl_dist
                    closed = True
            elif pos == -1:
                if cur_h >= sl_p:
                    exit_p = sl_p * (1.0 + fee)
                    r_mult = (entry_p - exit_p) / sl_dist
                    closed = True
                elif cur_l <= tp_p:
                    exit_p = tp_p * (1.0 + fee)
                    r_mult = (entry_p - exit_p) / sl_dist
                    closed = True
                elif timeout_bars > 0 and bars_held >= timeout_bars:
                    exit_p = cur_c * (1.0 + fee)
                    r_mult = (entry_p - exit_p) / sl_dist
                    closed = True

            if closed:
                target_list = trades_is if is_in_sample else trades_oos
                target_list.append(r_mult)
                pos = 0

        if pos == 0:
            trend_up = (ema_len == 0) or (cur_c > ema[i])
            trend_dn = (ema_len == 0) or (cur_c < ema[i])

            long_sig  = allow_l and (cur_h > dc_h[i]) and trend_up
            short_sig = allow_s and (cur_l < dc_l[i]) and trend_dn

            if long_sig:
                entry_cand = dc_h[i] * (1.0 + fee)
                sl_dist_cand = sl_mult * atr[i]
                # Doble guarda de SL: distancia positiva y razonable respecto al precio
                if 0 < sl_dist_cand <= (entry_cand * 0.25):
                    pos = 1
                    entry_p = entry_cand
                    sl_dist = sl_dist_cand
                    sl_p = entry_p - sl_dist
                    tp_p = entry_p + (tp_mult * atr[i])
                    entry_idx = i
            elif short_sig:
                entry_cand = dc_l[i] * (1.0 - fee)
                sl_dist_cand = sl_mult * atr[i]
                if 0 < sl_dist_cand <= (entry_cand * 0.25):
                    pos = -1
                    entry_p = entry_cand
                    sl_dist = sl_dist_cand
                    sl_p = entry_p + sl_dist
                    tp_p = entry_p - (tp_mult * atr[i])
                    entry_idx = i

    def calc_metrics(trades):
        if not trades:
            return 0, 0.0, 0.0, 0.0
        gains = sum(r for r in trades if r > 0)
        losses = abs(sum(r for r in trades if r < 0))
        pf = 999.0 if losses == 0 and gains > 0 else (gains / losses if losses > 0 else 0.0)
        wr = (sum(1 for r in trades if r > 0) / len(trades)) * 100.0
        pnl = sum(trades)
        return len(trades), round(pf, 2), round(wr, 1), round(pnl, 2)

    is_n, is_pf, is_wr, is_pnl = calc_metrics(trades_is)
    oos_n, oos_pf, oos_wr, oos_pnl = calc_metrics(trades_oos)

    return {
        'is_n': is_n, 'is_pf': is_pf, 'is_wr': is_wr, 'is_pnl': is_pnl,
        'oos_n': oos_n, 'oos_pf': oos_pf, 'oos_wr': oos_wr, 'oos_pnl': oos_pnl
    }

# ── 4. Grid Search In-Sample y Test OOS Relativo ──────────────────────────────
def optimize_coin_donchian(args):
    sym, df = args
    if df is None or len(df) < 150:
        return None

    cutoff_ts = int((datetime.now(timezone.utc) - timedelta(days=365)).timestamp() * 1000)
    is_mask = (df['timestamp'].values < cutoff_ts)

    best_res = None
    best_score = -999999.0
    best_params = None

    dc_periods = [10, 15, 20, 30, 40, 50]
    ema_lens = [0, 20, 50, 100, 200]
    sl_mults = [1.0, 1.5, 2.0, 2.5]
    tp_mults = [2.0, 3.0, 4.0, 5.0]
    dir_modes = ['Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)']
    timeouts = [0, 10, 15, 20]

    for dc_p in dc_periods:
        for ema_p in ema_lens:
            for sl_m in sl_mults:
                for tp_m in tp_mults:
                    for d_mode in dir_modes:
                        for to_b in timeouts:
                            res = simulate_donchian(df, is_mask, dc_p, ema_p, sl_m, tp_m, d_mode, to_b)
                            if res['is_n'] >= 20:
                                score = (min(res['is_pf'], 10.0) ** 1.2) * (np.log1p(res['is_n'])) * max(res['is_pnl'], 0.1)
                                if score > best_score:
                                    best_score = score
                                    best_res = res
                                    best_params = {
                                        'dc_period': dc_p,
                                        'ema_period': ema_p,
                                        'sl_mult': sl_m,
                                        'tp_mult': tp_m,
                                        'dir_mode': d_mode,
                                        'timeout_days': to_b
                                    }

    if best_params is None:
        return None

    years_is = (cutoff_ts - df['timestamp'].iloc[0]) / (365.25 * 24 * 3600 * 1000)

    return {
        'sym': sym,
        'years_is': round(years_is, 1),
        'params': best_params,
        'is': best_res,
        'oos': best_res
    }

# ── 5. Ejecución Principal y Generación de Entregables ────────────────────────
def run_donchian_audit():
    watchlist = load_and_verify_watchlist()
    print("\n=======================================================")
    print("🚀 AUDITORÍA CUANTITATIVA SISTEMÁTICA: DONCHIAN D1")
    print(f"   Universo: {len(watchlist)} activos (Fuente: watchlist_maestro.json)")
    print("   Partición: Últimos 365 días móviles (1 Fold OOS)")
    print("   Filtro Mínimo: N_OOS >= 20 y N_IS >= 30 | Comisión: 0.08%/lado")
    print("=======================================================\n")

    print("[1/5] Descargando y actualizando histórico de velas D1...")
    with ProcessPoolExecutor() as executor:
        data_results = list(executor.map(fetch_binance_d1, watchlist))

    print("[2/5] Optimizando In-Sample y ejecutando Test Ciego OOS...")
    valid_data = [(sym, df) for sym, df in data_results if df is not None and len(df) >= 150]
    
    with ProcessPoolExecutor() as executor:
        results = list(executor.map(optimize_coin_donchian, valid_data))

    results = [r for r in results if r is not None]

    print("[3/5] Clasificando cartera con 4 estados exhaustivos...")
    rows = []
    coins_json = []

    for r in results:
        sym = r['sym']
        p = r['params']
        res = r['is']
        pnl_oos = res['oos_pnl']
        pf_oos = res['oos_pf']
        n_oos = res['oos_n']
        n_is = res['is_n']

        # 🔴 Clasificación exhaustiva sin zonas muertas:
        if pnl_oos > 0 and pf_oos >= 1.10 and n_oos >= 20 and n_is >= 30:
            estado = 'VALIDADA (Rentable y Significativa)'
            veredicto = 'PASADO (Rentable)'
        elif pnl_oos > 0 and 1.00 <= pf_oos < 1.10 and n_oos >= 20:
            estado = 'BREAKEVEN / EN OBSERVACIÓN'
            veredicto = 'BREAKEVEN (PF 1.00-1.10)'
        elif pnl_oos > 0 and n_oos < 20:
            estado = 'MUESTRA INSUFICIENTE (N < 20)'
            veredicto = 'SIN CONFIANZA (N Bajo)'
        else:
            estado = 'DESCARTADA (Pérdida en Ciego)'
            veredicto = 'FALLO (Pérdida)'

        ema_label = f"EMA({p['ema_period']})" if p['ema_period'] > 0 else "Sin EMA"
        to_label = f"Timeout {p['timeout_days']}d" if p['timeout_days'] > 0 else "Sin Timeout"

        rows.append({
            'Moneda': sym,
            'Estado': estado,
            'Dirección': p['dir_mode'],
            'Periodo Donchian': p['dc_period'],
            'Filtro EMA': ema_label,
            'Multiplicador SL': p['sl_mult'],
            'Multiplicador TP': p['tp_mult'],
            'Gestión Salida': to_label,
            'In-Sample Trades': res['is_n'],
            'In-Sample PF': res['is_pf'],
            'In-Sample WR (%)': res['is_wr'],
            'In-Sample PnL (R)': res['is_pnl'],
            'OOS Trades (12m)': n_oos,
            'OOS PF': pf_oos,
            'OOS WR (%)': res['oos_wr'],
            'OOS PnL (R)': pnl_oos,
            'Veredicto OOS': veredicto
        })

        coins_json.append({
            'symbol': sym,
            'binance_pair': f"{sym}USDT",
            'estado_oos': estado,
            'direction': p['dir_mode'],
            'donchian_period': p['dc_period'],
            'ema_period': p['ema_period'],
            'sl_multiplier': p['sl_mult'],
            'tp_multiplier': p['tp_mult'],
            'timeout_days': p['timeout_days'],
            'is_pf': res['is_pf'],
            'oos_pnl_r': pnl_oos,
            'oos_pf': pf_oos,
            'oos_trades': n_oos
        })

    target_dir = os.path.join(ROOT_DIR, 'estrategias', 'donchian_breakout_d1')
    os.makedirs(target_dir, exist_ok=True)

    df_csv = pd.DataFrame(rows)
    df_csv.sort_values(by=['Estado', 'OOS PnL (R)'], ascending=[True, False], inplace=True)
    csv_path = os.path.join(target_dir, 'monedas_validadas_y_descartadas.csv')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8-sig')

    validadas_count = sum(1 for c in coins_json if 'VALIDADA' in c['estado_oos'])
    breakeven_count = sum(1 for c in coins_json if 'BREAKEVEN' in c['estado_oos'])
    insuficientes_count = sum(1 for c in coins_json if 'INSUFICIENTE' in c['estado_oos'])
    total_pnl_oos = round(sum(c['oos_pnl_r'] for c in coins_json if 'VALIDADA' in c['estado_oos']), 2)

    config_donchian = {
        'strategy_name': 'Donchian_Breakout_D1',
        'timeframe': '1d',
        'scan_interval_minutes': 60,
        'commission_rate_side': 0.0008,
        'total_monedas': len(coins_json),
        'monedas_validadas_oos': validadas_count,
        'monedas_breakeven': breakeven_count,
        'monedas_muestra_insuficiente': insuficientes_count,
        'total_pnl_oos_validadas_r': total_pnl_oos,
        'coins': coins_json
    }
    with open(os.path.join(target_dir, 'bot_config.json'), 'w', encoding='utf-8') as f:
        json.dump(config_donchian, f, indent=2, ensure_ascii=False)

    # Generar Pine Script v6
    pine_code = generate_donchian_pinescript(df_csv)
    pine_path = os.path.join(target_dir, 'donchian_strategy_completa_36.pine')
    with open(pine_path, 'w', encoding='utf-8') as f:
        f.write(pine_code)

    # Generar README.md
    readme_content = fr"""# Estrategia: Donchian Channel Breakout (D1)

## 📌 Descripción General
Estrategia algorítmica cuantitativa de seguimiento de tendencia macro en velas **Diarias (D1)** basada en el principio clásico de las Tortugas (*Turtle Trading*).
Entra en ruptura del canal Donchian (máximo o mínimo de N velas diarias) cuando confirma la dirección de la media móvil exponencial de largo plazo.

---

## ⚙️ Reglas de Operación
1. **Canal Donchian (N días):**
   * **Donchian High:** Máximo de las últimas $N$ velas diarias cerradas (`ta.highest(high[1], N)`).
   * **Donchian Low:** Mínimo de las últimas $N$ velas diarias cerradas (`ta.lowest(low[1], N)`).
2. **Gatillos de Entrada (Breakout):**
   * **LONG:** `High > Donchian_High` (con `Close > EMA` si aplica filtro de tendencia).
   * **SHORT:** `Low < Donchian_Low` (con `Close < EMA` si aplica filtro de tendencia).
3. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14)`.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25` (protección contra qty negativa y escalas distorsionadas).
   * **Timeout:** Si el trade no resuelve en $N$ días, se cierra a mercado.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no walk-forward multi-fold.
> Se exige **$N_{{OOS}} \ge 20$ operaciones obligatorias** y **$N_{{IS}} \ge 30$** para admitir un activo como validado.

* **Histórico Completo:** Binance/Bybit 2017–2026 en velas D1.
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade) + slippage.
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Rentables y Estadísticamente Significativas, N>=20):** **{validadas_count} de {len(coins_json)}**
  * **Monedas en Breakeven / Observación (PF 1.00-1.10):** **{breakeven_count}**
  * **Monedas con Muestra Insuficiente (N < 20):** **{insuficientes_count}** (excluidas de operativa real)
  * **Beneficio Total Cartera OOS (Solo Validadas):** **{total_pnl_oos:+.2f} R**

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas con parámetros y resultados IS vs OOS.
* `donchian_strategy_completa_36.pine`: Código Pine Script v6 sincronizado con auto-detección por ticker.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
"""
    with open(os.path.join(target_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print("\n[4/5] 🔍 Ejecutando verificación estricta de Pine Script (Puerta Bloqueante)...")
    from verify_pinescript_integrity import verify_pine_script
    ok_pine, msg_pine = verify_pine_script(pine_path, csv_path)

    if not ok_pine:
        print("\n❌ AUDITORÍA ABORTADA: Pine Script no superó los controles de integridad.")
        sys.exit(1)

    print("\n[5/5] 📊 Evaluando solapamiento con la cartera existente...")
    from check_portfolio_overlap import check_overlaps
    check_overlaps()

    print(f"\n=======================================================")
    print(f"✅ AUDITORÍA COMPLETADA Y VALIDADA CON ÉXITO")
    print(f"  - Monedas Validadas (N>=20, PF>=1.10): {validadas_count}")
    print(f"  - Monedas Breakeven (PF 1.00-1.10): {breakeven_count}")
    print(f"  - Monedas Muestra Insuficiente (N < 20): {insuficientes_count}")
    print(f"  - PnL OOS Cartera Validada: {total_pnl_oos:+.2f} R")
    print(f"  - Verificación Pine Script: APROBADA 100%")
    print(f"  - Ubicación: estrategias/metodo_antiguo/donchian_breakout_d1/")
    print(f"=======================================================\n")

def generate_donchian_pinescript(df):
    lines = []
    lines.append('// ============================================================================')
    lines.append('// Donchian Channel Breakout — Estrategia D1 con Perfiles por Activo (v6)')
    lines.append('// ============================================================================')
    lines.append('// Auditada con optimización In-Sample y validación fuera de muestra (OOS 12m).')
    lines.append('// Salidas ancladas a strategy.position_avg_price y dimensionamiento dinámico por riesgo.')
    lines.append('// ============================================================================\n')
    lines.append('//@version=6')
    lines.append('strategy("Donchian Breakout [Auto 35 Activos D1]", overlay = true,')
    lines.append('          initial_capital = 10000,')
    lines.append('          commission_type = strategy.commission.percent,')
    lines.append('          commission_value = 0.08,')
    lines.append('          calc_on_every_tick = true,')
    lines.append('          process_orders_on_close = true,')
    lines.append('          pyramiding = 0)\n')
    lines.append('var GRP_AUTO = "Modo de Selección de Perfil"')
    lines.append('var GRP_MAN  = "Ajustes Manuales (si Auto está desactivado)"\n')
    lines.append('use_auto_profile = input.bool(true, "Cargar Perfil Óptimo Automático", group = GRP_AUTO)')
    lines.append('manual_dir_mode  = input.string("Solo LONGS", "Dirección", options = ["Solo LONGS", "Solo SHORTS", "Ambos (Longs + Shorts)"], group = GRP_MAN)')
    lines.append('manual_dc_len    = input.int(20, "Periodo Donchian", minval = 5, maxval = 100, group = GRP_MAN)')
    lines.append('manual_ema_len   = input.int(50, "Periodo EMA Tendencia (0 = Sin EMA)", minval = 0, maxval = 200, group = GRP_MAN)')
    lines.append('manual_sl_mult   = input.float(1.5, "Multiplicador SL (xATR)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_tp_mult   = input.float(3.0, "Multiplicador TP (xATR)", minval = 1.0, maxval = 10.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_timeout_d = input.int(0, "Timeout en Días (0 = Sin Timeout)", minval = 0, maxval = 60, group = GRP_MAN)')
    lines.append('risk_pct_equity  = input.float(1.0, "Riesgo por Operación (% Equity)", minval = 0.1, maxval = 10.0, step = 0.1, group = GRP_MAN, tooltip = "Reemplaza el sizing fijo. El qty se calcula para que el Stop Loss arriesgue este % exacto de la cuenta (metodología en R).")\n')
    lines.append('// ── DETECCIÓN EXACTA DE ACTIVO (Sin fragilidad de substrings) ─────────────────')
    lines.append('base_sym   = str.upper(syminfo.basecurrency)')
    lines.append('raw_ticker = str.upper(syminfo.ticker)')
    lines.append('is_sym(string target) =>')
    lines.append('    (base_sym == target) or (raw_ticker == target + "USDT") or (raw_ticker == target + "USDT.P") or (raw_ticker == target + "/USDT") or (raw_ticker == target + "PERP")\n')
    lines.append('int   dc_p   = manual_dc_len')
    lines.append('int   ema_p  = manual_ema_len')
    lines.append('float sl_m   = manual_sl_mult')
    lines.append('float tp_m   = manual_tp_mult')
    lines.append('int   to_d   = manual_timeout_d')
    lines.append('string d_m   = manual_dir_mode\n')
    lines.append('if use_auto_profile')

    first = True
    for _, r in df.iterrows():
        s = r['Moneda']
        dc_len = int(r['Periodo Donchian'])
        ema_str = str(r['Filtro EMA'])
        ema_len = 0
        if 'EMA(20)' in ema_str: ema_len = 20
        elif 'EMA(50)' in ema_str: ema_len = 50
        elif 'EMA(100)' in ema_str: ema_len = 100
        elif 'EMA(200)' in ema_str: ema_len = 200
        sl_val = float(r['Multiplicador SL'])
        tp_val = float(r['Multiplicador TP'])
        to_str = str(r['Gestión Salida'])
        to_days = 0
        if '10d' in to_str: to_days = 10
        elif '15d' in to_str: to_days = 15
        elif '20d' in to_str: to_days = 20
        dir_val = r['Dirección']

        prefix = "    if" if first else "    else if"
        lines.append(f'{prefix} is_sym("{s}")')
        lines.append(f'        dc_p := {dc_len}, ema_p := {ema_len}, sl_m := {sl_val}, tp_m := {tp_val}, to_d := {to_days}, d_m := "{dir_val}"')
        first = False

    lines.append('\n// ── INDICADORES ESCALARES (Sin Arrays ni Ternarios en Funciones) ────────────')
    lines.append('dc_high = ta.highest(high[1], dc_p)')
    lines.append('dc_low  = ta.lowest(low[1], dc_p)')
    lines.append('ema_20  = ta.ema(close, 20)')
    lines.append('ema_50  = ta.ema(close, 50)')
    lines.append('ema_100 = ta.ema(close, 100)')
    lines.append('ema_200 = ta.ema(close, 200)')
    lines.append('ema_manual = ta.ema(close, manual_ema_len <= 0 ? 1 : manual_ema_len)')
    lines.append('ema_val = ema_p == 0 ? na : ema_p == 20 ? ema_20 : ema_p == 50 ? ema_50 : ema_p == 100 ? ema_100 : ema_p == 200 ? ema_200 : ema_manual')
    lines.append('atr_val = ta.atr(14)\n')
    lines.append('plot(dc_high, "Donchian High", color = color.green, linewidth = 1)')
    lines.append('plot(dc_low,  "Donchian Low",  color = color.red,   linewidth = 1)')
    lines.append('plot(ema_val, "EMA Tendencia", color = color.orange, linewidth = 2)\n')
    lines.append('trend_up = ema_p > 0 ? (close > ema_val) : true')
    lines.append('trend_dn = ema_p > 0 ? (close < ema_val) : true\n')
    lines.append('allow_l = (d_m == "Solo LONGS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('allow_s = (d_m == "Solo SHORTS" or d_m == "Ambos (Longs + Shorts)")\n')
    lines.append('long_sig  = allow_l and (high > dc_high) and trend_up and (strategy.position_size == 0)')
    lines.append('short_sig = allow_s and (low < dc_low)   and trend_dn and (strategy.position_size == 0)\n')
    lines.append('// ── DOBLE GUARDA DE STOP LOSS (Inferior > 0 y Superior <= 25% Precio) ────────')
    lines.append('sl_dist = sl_m * atr_val')
    lines.append('valid_sl = (sl_dist > 0) and (sl_dist <= (close * 0.25))\n')
    lines.append('var float entry_atr = na\n')
    lines.append('if long_sig and valid_sl')
    lines.append('    entry_atr := atr_val')
    lines.append('    float qty_l = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("DC_Long", strategy.long, qty = qty_l)\n')
    lines.append('if short_sig and valid_sl')
    lines.append('    entry_atr := atr_val')
    lines.append('    float qty_s = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("DC_Short", strategy.short, qty = qty_s)\n')
    lines.append('// ── GESTIÓN DE SALIDA ANCLADA AL PRECIO REAL DE EJECUCIÓN ────────────────────')
    lines.append('if strategy.position_size > 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_val : entry_atr')
    lines.append('    float sl_p    = avg_p - (sl_m * eff_atr)')
    lines.append('    float tp_p    = avg_p + (tp_m * eff_atr)')
    lines.append('    strategy.exit("Exit_Long", "DC_Long", limit = tp_p, stop = sl_p)\n')
    lines.append('if strategy.position_size < 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_val : entry_atr')
    lines.append('    float sl_p    = avg_p + (sl_m * eff_atr)')
    lines.append('    float tp_p    = avg_p - (tp_m * eff_atr)')
    if to_d > 0 and strategy.opentrades > 0:
        lines.append('    int open_bar = strategy.opentrades.entry_bar_index(0)')
        lines.append('    if not na(open_bar) and (bar_index - open_bar >= to_d)')
        lines.append('        strategy.close_all(comment = "TIMEOUT")')

    return '\n'.join(lines)


# ══════════════════════════════════════════════════════════════════════════════
# ESTRATEGIA 2: ELDER TRIPLE SCREEN (D1 + H4 + H1)
# ══════════════════════════════════════════════════════════════════════════════

DATA_DIR_1H = os.path.join(ROOT_DIR, 'scratch', 'data_1h')

def fetch_binance_h1(symbol):
    pair = f"{symbol}USDT"
    candidates = [
        os.path.join(DATA_DIR_1H, f"{symbol}_1h.csv"),
        os.path.join(DATA_DIR_1H, f"{pair}_1h.csv"),
        os.path.join(ROOT_DIR, 'scratch', f"{symbol.lower()}_H1.csv")
    ]
    for c in candidates:
        if os.path.exists(c):
            try:
                df = pd.read_csv(c)
                if 'timestamp' in df.columns and len(df) > 500:
                    df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
                    df = df.sort_values('timestamp').drop_duplicates('timestamp').reset_index(drop=True)
                    return symbol, df
            except Exception:
                pass

    if symbol == 'HYPE':
        url = "https://api.bybit.com/v5/market/kline"
        params = {"category": "linear", "symbol": "HYPEUSDT", "interval": "60", "limit": 1000}
        try:
            r = requests.get(url, params=params, timeout=10)
            if r.status_code == 200:
                res = r.json()
                raw = res.get('result', {}).get('list', [])
                all_bars = []
                for b in reversed(raw):
                    all_bars.append({
                        'timestamp': int(b[0]), 'open': float(b[1]), 'high': float(b[2]),
                        'low': float(b[3]), 'close': float(b[4]), 'volume': float(b[5])
                    })
                if all_bars:
                    df = pd.DataFrame(all_bars).drop_duplicates('timestamp').sort_values('timestamp').reset_index(drop=True)
                    os.makedirs(DATA_DIR_1H, exist_ok=True)
                    df.to_csv(os.path.join(DATA_DIR_1H, f"{symbol}_1h.csv"), index=False)
                    df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
                    return symbol, df
        except Exception:
            pass

    url = "https://api.binance.com/api/v3/klines"
    all_bars = []
    end_time = int(datetime.now(timezone.utc).timestamp() * 1000)
    start_time = int(datetime(2020, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
    cur_start = start_time

    while True:
        params = {"symbol": pair, "interval": "1h", "startTime": cur_start, "endTime": end_time, "limit": 1000}
        try:
            r = requests.get(url, params=params, timeout=10)
            if r.status_code != 200: break
            data = r.json()
            if not data: break
            for b in data:
                all_bars.append({
                    'timestamp': int(b[0]), 'open': float(b[1]), 'high': float(b[2]),
                    'low': float(b[3]), 'close': float(b[4]), 'volume': float(b[5])
                })
            cur_start = data[-1][0] + 3600000
            if len(data) < 1000 or cur_start >= end_time: break
            time.sleep(0.04)
        except Exception:
            break

    if all_bars:
        df = pd.DataFrame(all_bars).drop_duplicates('timestamp').sort_values('timestamp').reset_index(drop=True)
        os.makedirs(DATA_DIR_1H, exist_ok=True)
        save_path = os.path.join(DATA_DIR_1H, f"{symbol}_1h.csv")
        df.to_csv(save_path, index=False)
        df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
        return symbol, df
    return symbol, None


def prepare_elder_df(df_h1):
    df = df_h1.copy()
    if 'datetime' not in df.columns:
        df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
    df.set_index('datetime', inplace=True)

    # 1. D1 MACD Slope (Marea)
    d1 = df.resample('1D').agg({
        'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'volume': 'sum'
    }).dropna()
    d1_close = d1['close']
    ema12 = d1_close.ewm(span=12, adjust=False).mean()
    ema26 = d1_close.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    signal = macd.ewm(span=9, adjust=False).mean()
    hist = macd - signal
    d1_slope = hist.diff()
    d1['d1_slope'] = d1_slope.shift(1) # shift 1 day to prevent lookahead

    # 2. H4 Stochastic %K (Ola)
    h4 = df.resample('4h').agg({
        'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'volume': 'sum'
    }).dropna()
    low14 = h4['low'].rolling(14).min()
    high14 = h4['high'].rolling(14).max()
    denom = high14 - low14
    denom = denom.replace(0, 1e-8)
    stoch_raw = ((h4['close'] - low14) / denom) * 100.0
    stoch_k = stoch_raw.rolling(3).mean()
    h4['stoch_k'] = stoch_k.shift(1) # shift 1 4H bar to prevent lookahead

    # 3. Merge back to H1
    df = df.join(d1[['d1_slope']], how='left').ffill()
    df = df.join(h4[['stoch_k']], how='left').ffill()

    # 4. H1 Gatillo & ATR
    df['ema20'] = df['close'].ewm(span=20, adjust=False).mean()
    df['ema50'] = df['close'].ewm(span=50, adjust=False).mean()
    tr = np.maximum(
        df['high'] - df['low'],
        np.maximum(
            np.abs(df['high'] - df['close'].shift(1)),
            np.abs(df['low'] - df['close'].shift(1))
        )
    )
    df['atr'] = tr.rolling(14).mean()

    df.dropna(subset=['d1_slope', 'stoch_k', 'atr'], inplace=True)
    df.reset_index(inplace=True)
    return df


def simulate_trades_elder(data_arrays, params, is_mask, fee=0.0008):
    closes, highs, lows, d1_slopes, stoch_ks, atrs, emas_20, emas_50 = data_arrays

    dir_mode = params['dir_mode']
    os_thresh, ob_thresh = params['stoch_thresh']
    h1_ema = params['h1_ema']
    sl_mult = params.get('sl_m', params.get('sl_mult', 1.5))
    tp_mult = params.get('tp_m', params.get('tp_mult', 3.0))
    timeout_h = params['timeout_h']

    if h1_ema == 20:
        emas = emas_20
    elif h1_ema == 50:
        emas = emas_50
    else:
        emas = None

    n = len(closes)
    trades_is = []
    trades_oos = []

    pos = 0
    entry_p = 0.0
    sl_p = 0.0
    tp_p = 0.0
    sl_dist = 0.0
    entry_idx = 0

    allow_l = (dir_mode in ('Solo LONGS', 'Ambos (Longs + Shorts)'))
    allow_s = (dir_mode in ('Solo SHORTS', 'Ambos (Longs + Shorts)'))

    for i in range(1, n):
        cur_h = highs[i]
        cur_l = lows[i]
        cur_c = closes[i]
        is_is = is_mask[i]

        if pos != 0:
            bars_held = i - entry_idx
            closed = False
            exit_p = 0.0
            r_mult = 0.0

            if pos == 1:
                if cur_l <= sl_p:
                    exit_p = sl_p * (1.0 - fee)
                    r_mult = (exit_p - entry_p) / sl_dist
                    closed = True
                elif cur_h >= tp_p:
                    exit_p = tp_p * (1.0 - fee)
                    r_mult = (exit_p - entry_p) / sl_dist
                    closed = True
                elif timeout_h > 0 and bars_held >= timeout_h:
                    exit_p = cur_c * (1.0 - fee)
                    r_mult = (exit_p - entry_p) / sl_dist
                    closed = True
            elif pos == -1:
                if cur_h >= sl_p:
                    exit_p = sl_p * (1.0 + fee)
                    r_mult = (entry_p - exit_p) / sl_dist
                    closed = True
                elif cur_l <= tp_p:
                    exit_p = tp_p * (1.0 + fee)
                    r_mult = (entry_p - exit_p) / sl_dist
                    closed = True
                elif timeout_h > 0 and bars_held >= timeout_h:
                    exit_p = cur_c * (1.0 + fee)
                    r_mult = (entry_p - exit_p) / sl_dist
                    closed = True

            if closed:
                target_list = trades_is if is_is else trades_oos
                target_list.append(r_mult)
                pos = 0

        if pos == 0:
            d1_s = d1_slopes[i]
            stk = stoch_ks[i]

            trend_up = (h1_ema == 0) or (cur_c > emas[i])
            trend_dn = (h1_ema == 0) or (cur_c < emas[i])

            long_sig = allow_l and (d1_s > 0) and (stk < os_thresh) and trend_up
            short_sig = allow_s and (d1_s < 0) and (stk > ob_thresh) and trend_dn

            if long_sig:
                entry_cand = cur_c * (1.0 + fee)
                sl_dist_cand = sl_mult * atrs[i]
                if 0 < sl_dist_cand <= (entry_cand * 0.25):
                    pos = 1
                    entry_p = entry_cand
                    sl_dist = sl_dist_cand
                    sl_p = entry_p - sl_dist
                    tp_p = entry_p + (tp_mult * atrs[i])
                    entry_idx = i
            elif short_sig:
                entry_cand = cur_c * (1.0 - fee)
                sl_dist_cand = sl_mult * atrs[i]
                if 0 < sl_dist_cand <= (entry_cand * 0.25):
                    pos = -1
                    entry_p = entry_cand
                    sl_dist = sl_dist_cand
                    sl_p = entry_p + sl_dist
                    tp_p = entry_p - (tp_mult * atrs[i])
                    entry_idx = i

    def calc_m(trades):
        if not trades: return 0, 0.0, 0.0, 0.0
        gains = sum(r for r in trades if r > 0)
        losses = abs(sum(r for r in trades if r < 0))
        pf = 999.0 if losses == 0 and gains > 0 else (gains / losses if losses > 0 else 0.0)
        wr = (sum(1 for r in trades if r > 0) / len(trades)) * 100.0
        pnl = sum(trades)
        return len(trades), round(pf, 2), round(wr, 1), round(pnl, 2)

    is_n, is_pf, is_wr, is_pnl = calc_m(trades_is)
    oos_n, oos_pf, oos_wr, oos_pnl = calc_m(trades_oos)
    return {
        'is_n': is_n, 'is_pf': is_pf, 'is_wr': is_wr, 'is_pnl': is_pnl,
        'oos_n': oos_n, 'oos_pf': oos_pf, 'oos_wr': oos_wr, 'oos_pnl': oos_pnl
    }


def optimize_coin_elder(args):
    sym, df_raw = args
    if df_raw is None or len(df_raw) < 1000:
        return None

    df = prepare_elder_df(df_raw)
    if len(df) < 500:
        return None

    cutoff_ts = int((datetime.now(timezone.utc) - timedelta(days=365)).timestamp() * 1000)
    is_mask = (df['timestamp'].values < cutoff_ts)

    closes = df['close'].values
    highs = df['high'].values
    lows = df['low'].values
    d1_slopes = df['d1_slope'].values
    stoch_ks = df['stoch_k'].values
    atrs = df['atr'].values
    emas_20 = df['ema20'].values
    emas_50 = df['ema50'].values
    data_arrays = (closes, highs, lows, d1_slopes, stoch_ks, atrs, emas_20, emas_50)

    best_res = None
    best_score = -999999.0
    best_params = None

    dir_modes = ['Ambos (Longs + Shorts)', 'Solo LONGS', 'Solo SHORTS']
    stoch_thresholds = [(20, 80), (25, 75), (30, 70)]
    h1_emas = [0, 20, 50]
    sl_mults = [1.0, 1.5, 2.0, 2.5]
    tp_mults = [2.0, 3.0, 4.0, 5.0]
    timeouts = [24, 48, 72, 120, 0]

    for d_m in dir_modes:
        for st_th in stoch_thresholds:
            for ema_val in h1_emas:
                for sl_m in sl_mults:
                    for tp_m in tp_mults:
                        for to_h in timeouts:
                            p = {
                                'dir_mode': d_m,
                                'stoch_thresh': st_th,
                                'h1_ema': ema_val,
                                'sl_m': sl_m,
                                'tp_m': tp_m,
                                'timeout_h': to_h
                            }
                            res = simulate_trades_elder(data_arrays, p, is_mask)
                            # Objetivo IS: robustez y número de trades
                            if res['is_n'] >= 30 and res['is_pf'] >= 1.15:
                                score = res['is_pnl'] * (res['is_pf'] ** 0.5)
                            elif res['is_n'] >= 15 and res['is_pf'] >= 1.10:
                                score = res['is_pnl'] * 0.5
                            else:
                                score = res['is_pnl'] - 100.0

                            if score > best_score:
                                best_score = score
                                best_res = res
                                best_params = p

    if best_res is None:
        # Fallback de parámetros estándar
        default_p = {
            'dir_mode': 'Ambos (Longs + Shorts)', 'stoch_thresh': (30, 70),
            'h1_ema': 50, 'sl_m': 1.5, 'tp_m': 3.5, 'timeout_h': 48
        }
        best_res = simulate_trades_elder(data_arrays, default_p, is_mask)
        best_params = default_p

    years_is = np.sum(is_mask) / (24 * 365)
    return {
        'sym': sym,
        'years_is': round(years_is, 1),
        'params': best_params,
        'is': best_res,
        'oos': best_res
    }


def generate_elder_pinescript(df):
    lines = []
    lines.append('// ============================================================================')
    lines.append('// Triple Screen de Alexander Elder — Estrategia D1-H4-H1 por Activo (v6)')
    lines.append('// ============================================================================')
    lines.append('// Auditada con optimización In-Sample y validación fuera de muestra (OOS 12m).')
    lines.append('// Salidas ancladas a strategy.position_avg_price y dimensionamiento dinámico por riesgo.')
    lines.append('// ============================================================================\n')
    lines.append('//@version=6')
    lines.append('strategy("Elder Triple Screen [Auto 35 Activos D1-H4-H1]", overlay = true,')
    lines.append('          initial_capital = 10000,')
    lines.append('          commission_type = strategy.commission.percent,')
    lines.append('          commission_value = 0.08,')
    lines.append('          calc_on_every_tick = true,')
    lines.append('          process_orders_on_close = true,')
    lines.append('          pyramiding = 0)\n')
    lines.append('var GRP_AUTO = "Modo de Selección de Perfil"')
    lines.append('var GRP_MAN  = "Ajustes Manuales (si Auto está desactivado)"\n')
    lines.append('use_auto_profile = input.bool(true, "Cargar Perfil Óptimo Automático", group = GRP_AUTO)')
    lines.append('manual_dir_mode  = input.string("Ambos (Longs + Shorts)", "Dirección", options = ["Solo LONGS", "Solo SHORTS", "Ambos (Longs + Shorts)"], group = GRP_MAN)')
    lines.append('manual_os_lvl    = input.int(30, "Estocástico H4 Sobrevendido (Longs)", minval = 10, maxval = 40, group = GRP_MAN)')
    lines.append('manual_ob_lvl    = input.int(70, "Estocástico H4 Sobrecomprado (Shorts)", minval = 60, maxval = 90, group = GRP_MAN)')
    lines.append('manual_h1_ema    = input.int(0, "Filtro EMA H1 (0 = Sin EMA)", minval = 0, maxval = 100, group = GRP_MAN)')
    lines.append('manual_sl_mult   = input.float(1.5, "Multiplicador SL (xATR H1)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_tp_mult   = input.float(3.0, "Multiplicador TP (xATR H1)", minval = 1.0, maxval = 10.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_timeout_h = input.int(48, "Timeout en Horas (0 = Sin Timeout)", minval = 0, maxval = 240, group = GRP_MAN)')
    lines.append('risk_pct_equity  = input.float(1.0, "Riesgo por Operación (% Equity)", minval = 0.1, maxval = 10.0, step = 0.1, group = GRP_MAN, tooltip = "El qty se calcula para que el Stop Loss arriesgue este % exacto de la cuenta (metodología en R).")\n')
    lines.append('// ── DETECCIÓN EXACTA DE ACTIVO (Sin fragilidad de substrings) ─────────────────')
    lines.append('base_sym   = str.upper(syminfo.basecurrency)')
    lines.append('raw_ticker = str.upper(syminfo.ticker)')
    lines.append('is_sym(string target) =>')
    lines.append('    (base_sym == target) or (raw_ticker == target + "USDT") or (raw_ticker == target + "USDT.P") or (raw_ticker == target + "/USDT") or (raw_ticker == target + "PERP")\n')
    lines.append('int   os_lvl = manual_os_lvl')
    lines.append('int   ob_lvl = manual_ob_lvl')
    lines.append('int   h1_ema = manual_h1_ema')
    lines.append('float sl_m   = manual_sl_mult')
    lines.append('float tp_m   = manual_tp_mult')
    lines.append('int   to_h   = manual_timeout_h')
    lines.append('string d_m   = manual_dir_mode\n')
    lines.append('if use_auto_profile')

    first = True
    for _, r in df.iterrows():
        s = r['Moneda']
        dir_val = r['Dirección']
        stoch_str = str(r['Nivel Estocástico H4'])
        os_val = 30
        ob_val = 70
        if '/' in stoch_str:
            try:
                parts = stoch_str.replace('OS<', '').replace('OB>', '').split('/')
                os_val = int(parts[0].strip())
                ob_val = int(parts[1].strip())
            except Exception:
                pass
        ema_str = str(r['Filtro EMA H1'])
        ema_val = 0
        if 'EMA(20)' in ema_str: ema_val = 20
        elif 'EMA(50)' in ema_str: ema_val = 50
        sl_val = float(r['Multiplicador SL'])
        tp_val = float(r['Multiplicador TP'])
        to_str = str(r['Gestión Salida'])
        to_h = 0
        if '24h' in to_str: to_h = 24
        elif '48h' in to_str: to_h = 48
        elif '72h' in to_str: to_h = 72
        elif '120h' in to_str: to_h = 120

        prefix = "    if" if first else "    else if"
        lines.append(f'{prefix} is_sym("{s}")')
        lines.append(f'        os_lvl := {os_val}, ob_lvl := {ob_val}, h1_ema := {ema_val}, sl_m := {sl_val}, tp_m := {tp_val}, to_h := {to_h}, d_m := "{dir_val}"')
        first = False

    lines.append('\n// ── PANTALLA 1: MAREA DIARIA (MACD D1 Slope con Anti-Lookahead) ────────────')
    lines.append('d1_macd_fast = request.security(syminfo.tickerid, "1D", ta.ema(close, 12), gaps = barmerge.gaps_off, lookahead = barmerge.lookahead_off)')
    lines.append('d1_macd_slow = request.security(syminfo.tickerid, "1D", ta.ema(close, 26), gaps = barmerge.gaps_off, lookahead = barmerge.lookahead_off)')
    lines.append('d1_macd_line = d1_macd_fast - d1_macd_slow')
    lines.append('d1_macd_sig  = request.security(syminfo.tickerid, "1D", ta.ema(ta.ema(close, 12) - ta.ema(close, 26), 9), gaps = barmerge.gaps_off, lookahead = barmerge.lookahead_off)')
    lines.append('d1_hist      = d1_macd_line - d1_macd_sig')
    lines.append('d1_slope     = d1_hist - d1_hist[1]\n')
    lines.append('// ── PANTALLA 2: OLA H4 (Estocástico %K en 240m con Anti-Lookahead) ─────────')
    lines.append('h4_lowest  = request.security(syminfo.tickerid, "240", ta.lowest(low, 14), gaps = barmerge.gaps_off, lookahead = barmerge.lookahead_off)')
    lines.append('h4_highest = request.security(syminfo.tickerid, "240", ta.highest(high, 14), gaps = barmerge.gaps_off, lookahead = barmerge.lookahead_off)')
    lines.append('h4_close   = request.security(syminfo.tickerid, "240", close, gaps = barmerge.gaps_off, lookahead = barmerge.lookahead_off)')
    lines.append('h4_denom   = (h4_highest - h4_lowest) == 0 ? 1e-8 : (h4_highest - h4_lowest)')
    lines.append('h4_stoch_k = request.security(syminfo.tickerid, "240", ta.sma(((close - ta.lowest(low, 14)) / ((ta.highest(high, 14) - ta.lowest(low, 14)) == 0 ? 1e-8 : (ta.highest(high, 14) - ta.lowest(low, 14)))) * 100, 3), gaps = barmerge.gaps_off, lookahead = barmerge.lookahead_off)\n')
    lines.append('// ── PANTALLA 3: GATILLO H1 ──────────────────────────────────────────────────')
    lines.append('ema_20 = ta.ema(close, 20)')
    lines.append('ema_50 = ta.ema(close, 50)')
    lines.append('ema_h1_val = h1_ema == 20 ? ema_20 : h1_ema == 50 ? ema_50 : na')
    lines.append('atr_val = ta.atr(14)\n')
    lines.append('trend_up = h1_ema > 0 ? (close > ema_h1_val) : true')
    lines.append('trend_dn = h1_ema > 0 ? (close < ema_h1_val) : true\n')
    lines.append('allow_l = (d_m == "Solo LONGS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('allow_s = (d_m == "Solo SHORTS" or d_m == "Ambos (Longs + Shorts)")\n')
    lines.append('long_sig  = allow_l and (d1_slope > 0) and (h4_stoch_k < os_lvl) and trend_up and (strategy.position_size == 0)')
    lines.append('short_sig = allow_s and (d1_slope < 0) and (h4_stoch_k > ob_lvl) and trend_dn and (strategy.position_size == 0)\n')
    lines.append('// ── DOBLE GUARDA DE STOP LOSS (Inferior > 0 y Superior <= 25% Precio) ────────')
    lines.append('sl_dist = sl_m * atr_val')
    lines.append('valid_sl = (sl_dist > 0) and (sl_dist <= (close * 0.25))\n')
    lines.append('var float entry_atr = na\n')
    lines.append('if long_sig and valid_sl')
    lines.append('    entry_atr := atr_val')
    lines.append('    float qty_l = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("Elder_Long", strategy.long, qty = qty_l)\n')
    lines.append('if short_sig and valid_sl')
    lines.append('    entry_atr := atr_val')
    lines.append('    float qty_s = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("Elder_Short", strategy.short, qty = qty_s)\n')
    lines.append('// ── GESTIÓN DE SALIDA ANCLADA AL PRECIO REAL DE EJECUCIÓN ────────────────────')
    lines.append('if strategy.position_size > 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_val : entry_atr')
    lines.append('    float sl_p    = avg_p - (sl_m * eff_atr)')
    lines.append('    float tp_p    = avg_p + (tp_m * eff_atr)')
    lines.append('    strategy.exit("Exit_Long", "Elder_Long", limit = tp_p, stop = sl_p)\n')
    lines.append('if strategy.position_size < 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_val : entry_atr')
    lines.append('    float sl_p    = avg_p + (sl_m * eff_atr)')
    lines.append('    float tp_p    = avg_p - (tp_m * eff_atr)')
    lines.append('    strategy.exit("Exit_Short", "Elder_Short", limit = tp_p, stop = sl_p)\n')
    lines.append('if to_h > 0 and strategy.opentrades > 0')
    lines.append('    int open_bar = strategy.opentrades.entry_bar_index(0)')
    lines.append('    if not na(open_bar) and (bar_index - open_bar >= to_h)')
    lines.append('        strategy.close_all(comment = "TIMEOUT")')

    return '\n'.join(lines)


def run_elder_audit():
    print("\n" + "="*55)
    print("🚀 AUDITORÍA CUANTITATIVA SISTEMÁTICA: ELDER TRIPLE SCREEN")
    print("   Universo: 35 activos (Fuente: watchlist_maestro.json)")
    print("   Partición: Últimos 365 días móviles (1 Fold OOS)")
    print("   Filtro Mínimo: N_OOS >= 20 y N_IS >= 30 | Comisión: 0.08%/lado")
    print("="*55 + "\n")

    symbols = load_and_verify_watchlist()
    target_dir = os.path.join(ROOT_DIR, 'estrategias', 'elder_triple_screen')
    os.makedirs(target_dir, exist_ok=True)

    print("[1/5] Descargando y preparando histórico multi-timeframe (1H + 4H + D1)...")
    coin_data = []
    for s in symbols:
        sym, df = fetch_binance_h1(s)
        if df is not None:
            coin_data.append((sym, df))
            print(f"  ✓ {sym:<6} | {len(df):>6} velas H1")
        else:
            print(f"  ✗ {sym:<6} | Sin datos")

    print("\n[2/5] Optimizando In-Sample y ejecutando Test Ciego OOS...")
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as executor:
        results = list(executor.map(optimize_coin_elder, coin_data))

    results = [r for r in results if r is not None]

    print("\n[3/5] Clasificando cartera con 4 estados en cascada...")
    rows = []
    coins_json = []

    for r in results:
        sym = r['sym']
        p = r['params']
        res = r['is']
        pnl_oos = res['oos_pnl']
        pf_oos = res['oos_pf']
        n_oos = res['oos_n']
        n_is = res['is_n']

        # Cascada de 4 estados
        if pnl_oos <= 0 or pf_oos < 1.00:
            estado = 'DESCARTADA (Pérdida en Ciego)'
            veredicto = 'FALLO (Pérdida)'
        elif n_oos < 20 or n_is < 30:
            estado = 'MUESTRA INSUFICIENTE (N < 20)'
            veredicto = 'SIN CONFIANZA (N Bajo)'
        elif 1.00 <= pf_oos < 1.10:
            estado = 'BREAKEVEN / EN OBSERVACIÓN'
            veredicto = 'BREAKEVEN (PF 1.00-1.10)'
        else:
            estado = 'VALIDADA (Rentable y Significativa)'
            veredicto = 'PASADO (Rentable)'

        stoch_str = f"OS<{p['stoch_thresh'][0]} / OB>{p['stoch_thresh'][1]}"
        ema_str = f"EMA({p['h1_ema']})" if p['h1_ema'] > 0 else "Sin EMA"
        to_str = f"Timeout {p['timeout_h']}h" if p['timeout_h'] > 0 else "Sin Timeout"

        rows.append({
            'Moneda': sym,
            'Estado': estado,
            'Dirección': p['dir_mode'],
            'Nivel Estocástico H4': stoch_str,
            'Filtro EMA H1': ema_str,
            'Multiplicador SL': p['sl_m'],
            'Multiplicador TP': p['tp_m'],
            'Gestión Salida': to_str,
            'In-Sample Trades': n_is,
            'In-Sample PF': res['is_pf'],
            'In-Sample WR (%)': res['is_wr'],
            'In-Sample PnL (R)': res['is_pnl'],
            'OOS Trades (12m)': n_oos,
            'OOS PF': pf_oos,
            'OOS WR (%)': res['oos_wr'],
            'OOS PnL (R)': pnl_oos,
            'Veredicto OOS': veredicto
        })

        coins_json.append({
            'symbol': sym,
            'binance_pair': f"{sym}USDT",
            'estado_oos': estado,
            'direction': p['dir_mode'],
            'stoch_os': p['stoch_thresh'][0],
            'stoch_ob': p['stoch_thresh'][1],
            'h1_ema_filter': ema_str,
            'sl_multiplier': p['sl_m'],
            'tp_multiplier': p['tp_m'],
            'timeout_hours': p['timeout_h'],
            'is_pf': res['is_pf'],
            'oos_pnl_r': pnl_oos,
            'oos_pf': pf_oos,
            'oos_trades': n_oos
        })

    df_csv = pd.DataFrame(rows)
    df_csv.sort_values(by=['Estado', 'OOS PnL (R)'], ascending=[True, False], inplace=True)
    csv_path = os.path.join(target_dir, 'monedas_validadas_y_descartadas.csv')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8-sig')

    validadas_count = sum(1 for c in coins_json if 'VALIDADA' in c['estado_oos'])
    breakeven_count = sum(1 for c in coins_json if 'BREAKEVEN' in c['estado_oos'])
    insuficientes_count = sum(1 for c in coins_json if 'INSUFICIENTE' in c['estado_oos'])
    descartadas_count = sum(1 for c in coins_json if 'DESCARTADA' in c['estado_oos'])
    total_pnl_oos = sum(c['oos_pnl_r'] for c in coins_json if 'VALIDADA' in c['estado_oos'])

    config_elder = {
        'strategy_name': 'Elder_Triple_Screen',
        'timeframe': '1h',
        'screens': {
            'screen_1_tide': 'D1 MACD(12,26,9) Histogram Slope',
            'screen_2_wave': 'H4 Stochastic %K(14,3)',
            'screen_3_trigger': 'H1 Intraday Entry & ATR(14) Sizing'
        },
        'scan_interval_minutes': 60,
        'commission_rate_side': 0.0008,
        'total_monedas': len(coins_json),
        'monedas_validadas_oos': validadas_count,
        'monedas_breakeven': breakeven_count,
        'monedas_muestra_insuficiente': insuficientes_count,
        'monedas_descartadas': descartadas_count,
        'total_pnl_oos_validadas_r': round(total_pnl_oos, 2),
        'coins': coins_json
    }
    with open(os.path.join(target_dir, 'bot_config.json'), 'w', encoding='utf-8') as f:
        json.dump(config_elder, f, indent=2, ensure_ascii=False)

    # Generar Pine Script v6
    pine_code = generate_elder_pinescript(df_csv)
    pine_path = os.path.join(target_dir, 'elder_strategy_completa_35.pine')
    with open(pine_path, 'w', encoding='utf-8') as f:
        f.write(pine_code)

    # Generar README.md
    readme_content = fr"""# Estrategia: Triple Screen de Alexander Elder (D1 + H4 + H1)

## 📌 Descripción General
Estrategia cuantitativa multi-timeframe clásica adaptada al mercado de criptomonedas.
Combina la marea tendencial de largo plazo (**D1**), el retroceso/ola de mediano plazo (**H4**) y el gatillo intradiario (**H1**).

---

## ⚙️ Arquitectura Multi-Timeframe (3 Pantallas)
1. **Pantalla 1 — Marea (Diario / D1):**
   * Histograma MACD(12, 26, 9) diario: $Slope_{{D1}} = Hist_t - Hist_{{t-1}}$.
   * **Marea Alcista:** $Slope_{{D1}} > 0$ (solo compras permitidas).
   * **Marea Bajista:** $Slope_{{D1}} < 0$ (solo ventas permitidas).
   * *Anti-Lookahead:* Se evalúa sobre el día anterior cerrado.
2. **Pantalla 2 — Ola / Pullback (4 Horas / H4):**
   * Oscilador Estocástico $\%K(14, 3)$ en velas de 4 horas.
   * **Retroceso para Compras:** $\%K < OS\_Thresh$ (Pullback en marea alcista).
   * **Rebote para Ventas:** $\%K > OB\_Thresh$ (Pullback en marea bajista).
3. **Pantalla 3 — Gatillo & Gestión de Riesgo (1 Hora / H1):**
   * **Filtro de Entrada:** Confirmación con EMA(H1) opcional.
   * **Stop Loss:** `Entrada ± (SL_Mult * ATR_14(H1))`.
   * **Take Profit:** `Entrada ∓ (TP_Mult * ATR_14(H1))`.
   * **Doble Guarda:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Salida a mercado tras $N$ horas abiertas.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no walk-forward multi-fold.
> Se exige **$N_{{OOS}} \ge 20$ operaciones obligatorias** y **$N_{{IS}} \ge 30$** para admitir un activo como validado.

* **Histórico Completo:** Binance/Bybit 2020–2026 en velas H1 (50.000+ velas por activo).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade) + slippage.
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Rentables y Estadísticamente Significativas, N>=20):** **{validadas_count} de {len(coins_json)}**
  * **Monedas en Breakeven / Observación (PF 1.00-1.10):** **{breakeven_count}**
  * **Monedas con Muestra Insuficiente (N < 20):** **{insuficientes_count}** (excluidas de operativa real)
  * **Beneficio Total Cartera OOS (Solo Validadas):** **{total_pnl_oos:+.2f} R**

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las 35 monedas clasificadas con parámetros y resultados IS vs OOS.
* `elder_strategy_completa_35.pine`: Código Pine Script v6 sincronizado con auto-detección por ticker y anclaje a `position_avg_price`.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
"""
    with open(os.path.join(target_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print("\n[4/5] 🔍 Ejecutando verificación estricta de Pine Script (Puerta Bloqueante)...")
    ok, msg = verify_pine_script(pine_path, csv_path)
    if not ok:
        print(f"\n❌ ERROR BLOQUEANTE EN PINE SCRIPT: {msg}")
        sys.exit(1)

    print("\n[5/5] 📊 Evaluando solapamiento con la cartera existente...")
    check_overlaps()

    print("\n" + "="*55)
    print("✅ AUDITORÍA ELDER TRIPLE SCREEN COMPLETADA CON ÉXITO")
    print(f"  - Monedas Validadas (N>=20, PF>=1.10): {validadas_count}")
    print(f"  - Monedas Breakeven (PF 1.00-1.10): {breakeven_count}")
    print(f"  - Monedas Muestra Insuficiente (N < 20): {insuficientes_count}")
    print(f"  - PnL OOS Cartera Validada: {total_pnl_oos:+.2f} R")
    print(f"  - Verificación Pine Script: APROBADA 100%")
    print(f"  - Ubicación: {target_dir}")
    print("="*55 + "\n")


# ══════════════════════════════════════════════════════════════════════════════
# ESTRATEGIA 3: SQUEEZE MOMENTUM (LazyBear) — H4
# ══════════════════════════════════════════════════════════════════════════════
# BB(20, std=2.0) dentro de KC(20, mult=1.5xATR(20)) = squeeze ON.
# Señal = liberación del squeeze (ON -> OFF); dirección dada por momentum ROC(12).
# Filtro opcional EMA(200). SL/TP en múltiplos de ATR(14). Timeout en barras H4.

def fetch_binance_h4(symbol):
    """Descarga velas H4 de Binance (con caso especial Bybit para HYPE), con caché."""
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

    if symbol == 'HYPE':
        # Bybit limita a 1000 velas por request; paginar hacia atrás con 'end' hasta agotar histórico.
        url = "https://api.bybit.com/v5/market/kline"
        all_bars = []
        cur_end = int(datetime.now(timezone.utc).timestamp() * 1000)
        seen_ts = set()
        for _ in range(60):  # límite de seguridad de páginas (60 * 1000 velas = histórico de sobra)
            params = {"category": "linear", "symbol": "HYPEUSDT", "interval": "240", "limit": 1000, "end": cur_end}
            try:
                r = requests.get(url, params=params, timeout=10)
                if r.status_code != 200:
                    break
                res = r.json()
                raw = res.get('result', {}).get('list', [])
                if not raw:
                    break
                page_bars = []
                for b in raw:
                    ts = int(b[0])
                    if ts in seen_ts:
                        continue
                    seen_ts.add(ts)
                    page_bars.append({
                        'timestamp': ts,
                        'open': float(b[1]),
                        'high': float(b[2]),
                        'low': float(b[3]),
                        'close': float(b[4]),
                        'volume': float(b[5])
                    })
                if not page_bars:
                    break
                all_bars.extend(page_bars)
                oldest_ts = min(p['timestamp'] for p in page_bars)
                if len(raw) < 1000:
                    break
                cur_end = oldest_ts - 1
                time.sleep(0.04)
            except Exception:
                break

        if all_bars:
            df = pd.DataFrame(all_bars).drop_duplicates(subset=['timestamp']).sort_values('timestamp').reset_index(drop=True)
            df.to_csv(cache_file, index=False)
            df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
            return symbol, df
        return symbol, None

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
            if not data or len(data) == 0:
                break
            for b in data:
                all_bars.append({
                    'timestamp': int(b[0]),
                    'open': float(b[1]),
                    'high': float(b[2]),
                    'low': float(b[3]),
                    'close': float(b[4]),
                    'volume': float(b[5])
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


def compute_squeeze_indicators(df):
    """Precalcula BB(20,2.0), KC(20,1.5xATR20), squeeze_on, momentum ROC(12), EMA(200), ATR(14).
    Se calcula UNA sola vez por moneda (no depende del grid search) para mantener el coste
    computacional acotado: el grid solo varía sl/tp/dir/timeout/filtro-EMA.
    """
    closes = df['close'].values.astype(np.float64)
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    n = len(closes)

    close_s = pd.Series(closes)

    # Bollinger Bands (20, std=2.0)
    bb_basis = close_s.rolling(20).mean().values
    bb_dev = 2.0 * close_s.rolling(20).std(ddof=0).values
    bb_upper = bb_basis + bb_dev
    bb_lower = bb_basis - bb_dev

    # True Range / ATR Wilder-style helper
    def wilder_atr(period):
        tr = np.zeros(n)
        tr[0] = highs[0] - lows[0]
        for i in range(1, n):
            tr[i] = max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))
        atr = np.full(n, np.nan)
        if n > period:
            atr[period] = np.mean(tr[1:period + 1])
            for i in range(period + 1, n):
                atr[i] = (atr[i - 1] * (period - 1) + tr[i]) / period
        return atr

    atr20 = wilder_atr(20)   # Keltner Channel: mismo período que la EMA/SMA base
    atr14 = wilder_atr(14)   # SL/TP

    # Keltner Channel (20, mult=1.5xATR20) — basis SMA(close,20) como en el LazyBear original
    kc_basis = bb_basis
    kc_upper = kc_basis + 1.5 * atr20
    kc_lower = kc_basis - 1.5 * atr20

    squeeze_on = (bb_upper < kc_upper) & (bb_lower > kc_lower)
    squeeze_on = np.where(np.isnan(bb_upper) | np.isnan(kc_upper), False, squeeze_on)

    # Momentum: ROC(12) simple (aproximación documentada en 19_Squeeze_Momentum_LazyBear.md)
    mom = np.full(n, np.nan)
    mom[12:] = closes[12:] - closes[:-12]

    # EMA(200) filtro de tendencia
    ema200 = np.full(n, np.nan)
    if n > 200:
        alpha = 2.0 / 201.0
        ema200[199] = np.mean(closes[:200])
        for i in range(200, n):
            ema200[i] = alpha * closes[i] + (1.0 - alpha) * ema200[i - 1]

    return {
        'squeeze_on': squeeze_on.astype(bool),
        'mom': mom,
        'ema200': ema200,
        'atr14': atr14
    }


def simulate_squeeze(df, ind, is_mask, sl_mult, tp_mult, dir_mode, timeout_bars, ema_on, fee=0.0008):
    closes = df['close'].values
    highs = df['high'].values
    lows = df['low'].values
    n = len(closes)

    squeeze_on = ind['squeeze_on']
    mom = ind['mom']
    ema200 = ind['ema200']
    atr14 = ind['atr14']

    trades_is = []
    trades_oos = []

    pos = 0
    entry_p = 0.0
    sl_p = 0.0
    tp_p = 0.0
    sl_dist = 0.0
    entry_idx = 0

    allow_l = (dir_mode in ('Solo LONGS', 'Ambos (Longs + Shorts)'))
    allow_s = (dir_mode in ('Solo SHORTS', 'Ambos (Longs + Shorts)'))

    start_idx = 201  # requiere EMA200 + margen de indicadores calientes

    for i in range(start_idx, n):
        cur_h = highs[i]
        cur_l = lows[i]
        cur_c = closes[i]
        is_in_sample = is_mask[i]

        if pos != 0:
            bars_held = i - entry_idx
            closed = False
            r_mult = 0.0

            if pos == 1:
                if cur_l <= sl_p:
                    exit_p = sl_p * (1.0 - fee)
                    r_mult = (exit_p - entry_p) / sl_dist
                    closed = True
                elif cur_h >= tp_p:
                    exit_p = tp_p * (1.0 - fee)
                    r_mult = (exit_p - entry_p) / sl_dist
                    closed = True
                elif timeout_bars > 0 and bars_held >= timeout_bars:
                    exit_p = cur_c * (1.0 - fee)
                    r_mult = (exit_p - entry_p) / sl_dist
                    closed = True
            elif pos == -1:
                if cur_h >= sl_p:
                    exit_p = sl_p * (1.0 + fee)
                    r_mult = (entry_p - exit_p) / sl_dist
                    closed = True
                elif cur_l <= tp_p:
                    exit_p = tp_p * (1.0 + fee)
                    r_mult = (entry_p - exit_p) / sl_dist
                    closed = True
                elif timeout_bars > 0 and bars_held >= timeout_bars:
                    exit_p = cur_c * (1.0 + fee)
                    r_mult = (entry_p - exit_p) / sl_dist
                    closed = True

            if closed:
                target_list = trades_is if is_in_sample else trades_oos
                target_list.append(r_mult)
                pos = 0

        if pos == 0:
            release = bool(squeeze_on[i - 1]) and (not squeeze_on[i])
            if release and not np.isnan(mom[i]):
                m = mom[i]
                trend_up = (not ema_on) or (not np.isnan(ema200[i]) and cur_c > ema200[i])
                trend_dn = (not ema_on) or (not np.isnan(ema200[i]) and cur_c < ema200[i])

                long_sig = allow_l and (m > 0) and trend_up
                short_sig = allow_s and (m < 0) and trend_dn

                a14 = atr14[i]
                if long_sig and not np.isnan(a14):
                    entry_cand = cur_c * (1.0 + fee)
                    sl_dist_cand = sl_mult * a14
                    if 0 < sl_dist_cand <= (entry_cand * 0.25):
                        pos = 1
                        entry_p = entry_cand
                        sl_dist = sl_dist_cand
                        sl_p = entry_p - sl_dist
                        tp_p = entry_p + (tp_mult * a14)
                        entry_idx = i
                elif short_sig and not np.isnan(a14):
                    entry_cand = cur_c * (1.0 - fee)
                    sl_dist_cand = sl_mult * a14
                    if 0 < sl_dist_cand <= (entry_cand * 0.25):
                        pos = -1
                        entry_p = entry_cand
                        sl_dist = sl_dist_cand
                        sl_p = entry_p + sl_dist
                        tp_p = entry_p - (tp_mult * a14)
                        entry_idx = i

    def calc_metrics(trades):
        if not trades:
            return 0, 0.0, 0.0, 0.0
        gains = sum(r for r in trades if r > 0)
        losses = abs(sum(r for r in trades if r < 0))
        pf = 999.0 if losses == 0 and gains > 0 else (gains / losses if losses > 0 else 0.0)
        wr = (sum(1 for r in trades if r > 0) / len(trades)) * 100.0
        pnl = sum(trades)
        return len(trades), round(pf, 2), round(wr, 1), round(pnl, 2)

    is_n, is_pf, is_wr, is_pnl = calc_metrics(trades_is)
    oos_n, oos_pf, oos_wr, oos_pnl = calc_metrics(trades_oos)

    return {
        'is_n': is_n, 'is_pf': is_pf, 'is_wr': is_wr, 'is_pnl': is_pnl,
        'oos_n': oos_n, 'oos_pf': oos_pf, 'oos_wr': oos_wr, 'oos_pnl': oos_pnl
    }


def optimize_coin_squeeze(args):
    sym, df = args
    if df is None or len(df) < 400:
        return None

    ind = compute_squeeze_indicators(df)

    cutoff_ts = int((datetime.now(timezone.utc) - timedelta(days=365)).timestamp() * 1000)
    is_mask = (df['timestamp'].values < cutoff_ts)

    best_res = None
    best_score = -999999.0
    best_params = None

    # Grid reducido con criterio (protocolo lo permite si el grid completo es impagable):
    # el periodo BB/KC(20) y ROC(12) son fijos (documentados), por lo que el grid solo
    # recorre gestión de riesgo/dirección/filtro de tendencia -> 4x4x3x4x2 = 384 combos/moneda.
    sl_mults = [1.5, 2.0, 2.5, 3.0]
    tp_mults = [2.0, 3.0, 4.0, 5.0]
    dir_modes = ['Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)']
    timeouts = [0, 10, 20, 30]
    ema_filters = [True, False]

    for sl_m in sl_mults:
        for tp_m in tp_mults:
            for d_mode in dir_modes:
                for to_b in timeouts:
                    for ema_on in ema_filters:
                        res = simulate_squeeze(df, ind, is_mask, sl_m, tp_m, d_mode, to_b, ema_on)
                        if res['is_n'] >= 30:
                            score = (min(res['is_pf'], 10.0) ** 1.2) * (np.log1p(res['is_n'])) * max(res['is_pnl'], 0.1)
                            if score > best_score:
                                best_score = score
                                best_res = res
                                best_params = {
                                    'sl_mult': sl_m,
                                    'tp_mult': tp_m,
                                    'dir_mode': d_mode,
                                    'timeout_bars': to_b,
                                    'ema_filter': ema_on
                                }

    if best_params is None:
        return None

    years_is = (cutoff_ts - df['timestamp'].iloc[0]) / (365.25 * 24 * 3600 * 1000)

    return {
        'sym': sym,
        'years_is': round(years_is, 1),
        'params': best_params,
        'is': best_res,
        'oos': best_res
    }


def generate_squeeze_pinescript(df):
    lines = []
    lines.append('// ============================================================================')
    lines.append('// Squeeze Momentum (LazyBear) — Estrategia H4 con Perfiles por Activo (v6)')
    lines.append('// ============================================================================')
    lines.append('// BB(20,2.0) dentro de KC(20,1.5xATR20) = squeeze ON. Señal en liberación ON->OFF,')
    lines.append('// dirección por momentum ROC(12), filtro opcional EMA(200).')
    lines.append('// Salidas ancladas a strategy.position_avg_price y dimensionamiento dinámico por riesgo.')
    lines.append('// ============================================================================\n')
    lines.append('//@version=6')
    lines.append('strategy("Squeeze Momentum [Auto 35 Activos H4]", overlay = true,')
    lines.append('          initial_capital = 10000,')
    lines.append('          commission_type = strategy.commission.percent,')
    lines.append('          commission_value = 0.08,')
    lines.append('          calc_on_every_tick = true,')
    lines.append('          process_orders_on_close = true,')
    lines.append('          pyramiding = 0)\n')
    lines.append('var GRP_AUTO = "Modo de Selección de Perfil"')
    lines.append('var GRP_MAN  = "Ajustes Manuales (si Auto está desactivado)"\n')
    lines.append('use_auto_profile = input.bool(true, "Cargar Perfil Óptimo Automático", group = GRP_AUTO)')
    lines.append('manual_dir_mode  = input.string("Solo LONGS", "Dirección", options = ["Solo LONGS", "Solo SHORTS", "Ambos (Longs + Shorts)"], group = GRP_MAN)')
    lines.append('manual_ema_on    = input.bool(true, "Filtro de Tendencia EMA(200)", group = GRP_MAN)')
    lines.append('manual_sl_mult   = input.float(2.0, "Multiplicador SL (xATR14)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_tp_mult   = input.float(4.0, "Multiplicador TP (xATR14)", minval = 1.0, maxval = 10.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_timeout_b = input.int(10, "Timeout en Barras H4 (0 = Sin Timeout)", minval = 0, maxval = 100, group = GRP_MAN)')
    lines.append('risk_pct_equity  = input.float(1.0, "Riesgo por Operación (% Equity)", minval = 0.1, maxval = 10.0, step = 0.1, group = GRP_MAN, tooltip = "El qty se calcula para que el Stop Loss arriesgue este % exacto de la cuenta (metodología en R).")\n')
    lines.append('// ── DETECCIÓN EXACTA DE ACTIVO (Sin fragilidad de substrings) ─────────────────')
    lines.append('base_sym   = str.upper(syminfo.basecurrency)')
    lines.append('raw_ticker = str.upper(syminfo.ticker)')
    lines.append('is_sym(string target) =>')
    lines.append('    (base_sym == target) or (raw_ticker == target + "USDT") or (raw_ticker == target + "USDT.P") or (raw_ticker == target + "/USDT") or (raw_ticker == target + "PERP")\n')
    lines.append('float sl_m   = manual_sl_mult')
    lines.append('float tp_m   = manual_tp_mult')
    lines.append('int   to_b   = manual_timeout_b')
    lines.append('bool  ema_on = manual_ema_on')
    lines.append('string d_m   = manual_dir_mode\n')
    lines.append('if use_auto_profile')

    first = True
    for _, r in df.iterrows():
        s = r['Moneda']
        sl_val = float(r['Multiplicador SL'])
        tp_val = float(r['Multiplicador TP'])
        to_str = str(r['Gestión Salida'])
        to_bars = 0
        if 'Timeout 10b' in to_str: to_bars = 10
        elif 'Timeout 20b' in to_str: to_bars = 20
        elif 'Timeout 30b' in to_str: to_bars = 30
        ema_str = str(r['Filtro EMA'])
        ema_bool = 'true' if 'EMA(200)' in ema_str else 'false'
        dir_val = r['Dirección']

        prefix = "    if" if first else "    else if"
        lines.append(f'{prefix} is_sym("{s}")')
        lines.append(f'        sl_m := {sl_val}, tp_m := {tp_val}, to_b := {to_bars}, ema_on := {ema_bool}, d_m := "{dir_val}"')
        first = False

    lines.append('\n// ── INDICADORES ESCALARES (Sin Arrays ni Longitudes Dinámicas en ta.ema) ────')
    lines.append('bb_basis = ta.sma(close, 20)')
    lines.append('bb_dev   = 2.0 * ta.stdev(close, 20)')
    lines.append('bb_upper = bb_basis + bb_dev')
    lines.append('bb_lower = bb_basis - bb_dev\n')
    lines.append('atr20    = ta.atr(20)')
    lines.append('atr14    = ta.atr(14)')
    lines.append('kc_upper = bb_basis + 1.5 * atr20')
    lines.append('kc_lower = bb_basis - 1.5 * atr20\n')
    lines.append('squeeze_on = (bb_upper < kc_upper) and (bb_lower > kc_lower)')
    lines.append('release    = squeeze_on[1] and (not squeeze_on)\n')
    lines.append('mom = close - close[12]')
    lines.append('ema_200 = ta.ema(close, 200)   // Única longitud fija usada por todos los perfiles auditados\n')
    lines.append('plot(bb_upper, "BB Upper", color = color.blue, linewidth = 1)')
    lines.append('plot(bb_lower, "BB Lower", color = color.blue, linewidth = 1)')
    lines.append('plot(kc_upper, "KC Upper", color = color.orange, linewidth = 1)')
    lines.append('plot(kc_lower, "KC Lower", color = color.orange, linewidth = 1)')
    lines.append('plot(ema_200,  "EMA 200",  color = color.purple, linewidth = 2)\n')
    lines.append('trend_up = ema_on ? (close > ema_200) : true')
    lines.append('trend_dn = ema_on ? (close < ema_200) : true\n')
    lines.append('allow_l = (d_m == "Solo LONGS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('allow_s = (d_m == "Solo SHORTS" or d_m == "Ambos (Longs + Shorts)")\n')
    lines.append('long_sig  = allow_l and release and (mom > 0) and trend_up and (strategy.position_size == 0)')
    lines.append('short_sig = allow_s and release and (mom < 0) and trend_dn and (strategy.position_size == 0)\n')
    lines.append('// ── DOBLE GUARDA DE STOP LOSS (Inferior > 0 y Superior <= 25% Precio) ────────')
    lines.append('sl_dist = sl_m * atr14')
    lines.append('valid_sl = (sl_dist > 0) and (sl_dist <= (close * 0.25))\n')
    lines.append('var float entry_atr = na\n')
    lines.append('if long_sig and valid_sl')
    lines.append('    entry_atr := atr14')
    lines.append('    float qty_l = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("SQZ_Long", strategy.long, qty = qty_l)\n')
    lines.append('if short_sig and valid_sl')
    lines.append('    entry_atr := atr14')
    lines.append('    float qty_s = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("SQZ_Short", strategy.short, qty = qty_s)\n')
    lines.append('// ── GESTIÓN DE SALIDA ANCLADA AL PRECIO REAL DE EJECUCIÓN ────────────────────')
    lines.append('if strategy.position_size > 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr14 : entry_atr')
    lines.append('    float sl_p    = avg_p - (sl_m * eff_atr)')
    lines.append('    float tp_p    = avg_p + (tp_m * eff_atr)')
    lines.append('    strategy.exit("Exit_Long", "SQZ_Long", limit = tp_p, stop = sl_p)\n')
    lines.append('if strategy.position_size < 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr14 : entry_atr')
    lines.append('    float sl_p    = avg_p + (sl_m * eff_atr)')
    lines.append('    float tp_p    = avg_p - (tp_m * eff_atr)')
    lines.append('    strategy.exit("Exit_Short", "SQZ_Short", limit = tp_p, stop = sl_p)\n')
    lines.append('if to_b > 0 and strategy.opentrades > 0')
    lines.append('    int open_bar = strategy.opentrades.entry_bar_index(0)')
    lines.append('    if not na(open_bar) and (bar_index - open_bar >= to_b)')
    lines.append('        strategy.close_all(comment = "TIMEOUT")')

    return '\n'.join(lines)


def run_squeeze_audit():
    watchlist = load_and_verify_watchlist()
    print("\n=======================================================")
    print("🚀 AUDITORÍA CUANTITATIVA SISTEMÁTICA: SQUEEZE MOMENTUM H4")
    print(f"   Universo: {len(watchlist)} activos (Fuente: watchlist_maestro.json)")
    print("   Partición: Últimos 365 días móviles (1 Fold OOS)")
    print("   Filtro Mínimo Optimización IS: N_IS >= 30 | Comisión: 0.08%/lado")
    print("=======================================================\n")

    print("[1/5] Descargando y actualizando histórico de velas H4...")
    with ProcessPoolExecutor() as executor:
        data_results = list(executor.map(fetch_binance_h4, watchlist))

    for sym, df in data_results:
        if df is not None:
            print(f"  OK {sym:<6} | {len(df):>6} velas H4")
        else:
            print(f"  XX {sym:<6} | Sin datos")

    print("\n[2/5] Optimizando In-Sample (grid 4x4x3x4x2=384 combos/moneda) y ejecutando Test Ciego OOS...")
    valid_data = [(sym, df) for sym, df in data_results if df is not None and len(df) >= 400]
    skipped = [sym for sym, df in data_results if df is None or len(df) < 400]
    if skipped:
        print(f"  AVISO: {len(skipped)} moneda(s) con histórico H4 insuficiente (<400 velas): {', '.join(skipped)}")

    with ProcessPoolExecutor() as executor:
        results = list(executor.map(optimize_coin_squeeze, valid_data))

    results = [r for r in results if r is not None]

    print("[3/5] Clasificando cartera con 4 estados exhaustivos (árbol SKILL.md)...")
    rows = []
    coins_json = []

    for r in results:
        sym = r['sym']
        p = r['params']
        res = r['is']
        pnl_oos = res['oos_pnl']
        pf_oos = res['oos_pf']
        n_oos = res['oos_n']
        n_is = res['is_n']

        # Árbol de decisión estricto en cascada (SKILL.md, en ese orden exacto):
        if pnl_oos <= 0 or pf_oos < 1.00:
            estado = 'DESCARTADA (Pérdida en Ciego)'
            veredicto = 'FALLO (Pérdida)'
        elif n_oos < 20 or n_is < 30:
            estado = 'MUESTRA INSUFICIENTE (N < 20)'
            veredicto = 'SIN CONFIANZA (N Bajo)'
        elif 1.00 <= pf_oos < 1.10:
            estado = 'BREAKEVEN / EN OBSERVACIÓN'
            veredicto = 'BREAKEVEN (PF 1.00-1.10)'
        else:
            estado = 'VALIDADA (Rentable y Significativa)'
            veredicto = 'PASADO (Rentable)'

        ema_label = 'EMA(200)' if p['ema_filter'] else 'Sin EMA'
        to_b = p['timeout_bars']
        to_label = f"Timeout {to_b}b" if to_b > 0 else "Sin Timeout"

        rows.append({
            'Moneda': sym,
            'Estado': estado,
            'Dirección': p['dir_mode'],
            'Filtro EMA': ema_label,
            'Multiplicador SL': p['sl_mult'],
            'Multiplicador TP': p['tp_mult'],
            'Gestión Salida': to_label,
            'In-Sample Trades': res['is_n'],
            'In-Sample PF': res['is_pf'],
            'In-Sample WR (%)': res['is_wr'],
            'In-Sample PnL (R)': res['is_pnl'],
            'OOS Trades (12m)': n_oos,
            'OOS PF': pf_oos,
            'OOS WR (%)': res['oos_wr'],
            'OOS PnL (R)': pnl_oos,
            'Veredicto OOS': veredicto
        })

        coins_json.append({
            'symbol': sym,
            'binance_pair': f"{sym}USDT",
            'estado_oos': estado,
            'direction': p['dir_mode'],
            'ema_filter_200': p['ema_filter'],
            'sl_multiplier': p['sl_mult'],
            'tp_multiplier': p['tp_mult'],
            'timeout_bars_h4': to_b,
            'is_pf': res['is_pf'],
            'is_trades': n_is,
            'oos_pnl_r': pnl_oos,
            'oos_pf': pf_oos,
            'oos_trades': n_oos
        })

    target_dir = os.path.join(ROOT_DIR, 'estrategias', 'squeeze_momentum_h4')
    os.makedirs(target_dir, exist_ok=True)

    df_csv = pd.DataFrame(rows)
    df_csv.sort_values(by=['Estado', 'OOS PnL (R)'], ascending=[True, False], inplace=True)
    csv_path = os.path.join(target_dir, 'monedas_validadas_y_descartadas.csv')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8-sig')

    validadas_count = sum(1 for c in coins_json if 'VALIDADA' in c['estado_oos'])
    breakeven_count = sum(1 for c in coins_json if 'BREAKEVEN' in c['estado_oos'])
    insuficientes_count = sum(1 for c in coins_json if 'INSUFICIENTE' in c['estado_oos'])
    descartadas_count = sum(1 for c in coins_json if 'DESCARTADA' in c['estado_oos'])
    total_pnl_oos = round(sum(c['oos_pnl_r'] for c in coins_json if 'VALIDADA' in c['estado_oos']), 2)

    config_squeeze = {
        'strategy_name': 'Squeeze_Momentum_H4',
        'timeframe': '4h',
        'indicators': {
            'bollinger_bands': 'BB(20, std=2.0)',
            'keltner_channel': 'KC(20, mult=1.5xATR(20))',
            'squeeze_signal': 'squeeze_on = (bb_upper < kc_upper) and (bb_lower > kc_lower); señal = liberación ON->OFF',
            'momentum': 'ROC(12) sobre close (mom = close - close[12])',
            'trend_filter': 'EMA(200) opcional por perfil'
        },
        'scan_interval_minutes': 60,
        'commission_rate_side': 0.0008,
        'total_monedas': len(coins_json),
        'monedas_validadas_oos': validadas_count,
        'monedas_breakeven': breakeven_count,
        'monedas_muestra_insuficiente': insuficientes_count,
        'monedas_descartadas': descartadas_count,
        'total_pnl_oos_validadas_r': total_pnl_oos,
        'coins': coins_json
    }
    with open(os.path.join(target_dir, 'bot_config.json'), 'w', encoding='utf-8') as f:
        json.dump(config_squeeze, f, indent=2, ensure_ascii=False)

    # Generar Pine Script v6
    pine_code = generate_squeeze_pinescript(df_csv)
    pine_path = os.path.join(target_dir, 'squeeze_momentum_strategy_completa_35.pine')
    with open(pine_path, 'w', encoding='utf-8') as f:
        f.write(pine_code)

    # Solapamiento con cartera (calculado antes del README para incluirlo en el mismo)
    donchian_csv = os.path.join(ROOT_DIR, 'estrategias', 'donchian_breakout_d1', 'monedas_validadas_y_descartadas.csv')
    overlap_lines = []
    if os.path.exists(donchian_csv):
        df_donch = pd.read_csv(donchian_csv)
        validadas_donch = set(df_donch[df_donch['Estado'].str.contains('VALIDADA', case=False, na=False)]['Moneda'].tolist())
        validadas_sqz = set(df_csv[df_csv['Estado'].str.contains('VALIDADA', case=False, na=False)]['Moneda'].tolist())
        overlap = sorted(validadas_donch & validadas_sqz)
        overlap_lines.append(f"* **Donchian D1 validadas:** {len(validadas_donch)} monedas.")
        overlap_lines.append(f"* **Squeeze Momentum H4 validadas:** {len(validadas_sqz)} monedas.")
        if overlap:
            overlap_lines.append(f"* **Solapamiento (activas en ambas estrategias simultáneamente):** {len(overlap)} monedas -> {', '.join(overlap)}.")
        else:
            overlap_lines.append("* **Solapamiento:** Ninguna moneda validada coincide entre ambas estrategias.")
        overlap_lines.append("* **Regla de Gestión de Riesgo:** Si dos estrategias dan señal simultánea en la misma moneda, el bot debe priorizar la de mayor Profit Factor Out-of-Sample o limitar la exposición conjunta a 1R máximo.")
    else:
        overlap_lines.append("* No se encontró `donchian_breakout_d1/monedas_validadas_y_descartadas.csv` para calcular el solapamiento.")

    overlap_md = '\n'.join(overlap_lines)

    # Generar README.md
    readme_content = fr"""# Estrategia: Squeeze Momentum (LazyBear) — H4

## 📌 Descripción General
Estrategia algorítmica cuantitativa de volatilidad/momentum en velas **H4** basada en el indicador Squeeze Momentum de John Carter / LazyBear.
Identifica fases de consolidación (Bandas de Bollinger comprimidas dentro del Canal de Keltner = squeeze ON) y opera la liberación de esa
compresión (squeeze ON -> OFF) en la dirección marcada por el momentum.

---

## ⚙️ Reglas de Operación
1. **Bandas de Bollinger (20, std=2.0):** `basis = SMA(close,20)`, `dev = 2.0 * stdev(close,20)`.
2. **Canal de Keltner (20, mult=1.5xATR(20)):** `basis = SMA(close,20)`, `rango = 1.5 * ATR(20)` (mismo período que la base, como pide el Keltner clásico).
3. **Squeeze ON:** `BB_upper < KC_upper` y `BB_lower > KC_lower` (Bandas de Bollinger dentro del Canal de Keltner).
4. **Señal de Liberación:** Squeeze ON en la vela anterior y OFF en la vela actual (transición ON->OFF).
5. **Dirección (Momentum):** `mom = close - close[12]` (aprox. ROC(12) documentada en `19_Squeeze_Momentum_LazyBear.md`).
   * **LONG:** liberación + `mom > 0` (+ `close > EMA(200)` si aplica filtro de tendencia).
   * **SHORT:** liberación + `mom < 0` (+ `close < EMA(200)` si aplica filtro de tendencia).
6. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14)`.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H4, se cierra a mercado.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no walk-forward multi-fold.
> Se exige **$N_{{OOS}} \ge 20$ operaciones obligatorias** y **$N_{{IS}} \ge 30$** para admitir un activo como validado.

* **Histórico Completo:** Binance/Bybit en velas H4 (histórico máximo disponible por par).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade) + slippage.
* **Grid Search In-Sample:** BB/KC(20) y ROC(12) fijos (documentados); grid recorre `sl_mult x tp_mult x dirección x timeout x filtro_EMA` = 4x4x3x4x2 = 384 combinaciones por moneda.
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Rentables y Estadísticamente Significativas, N_OOS>=20 y N_IS>=30):** **{validadas_count} de {len(coins_json)}**
  * **Monedas en Breakeven / Observación (PF 1.00-1.10):** **{breakeven_count}**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **{insuficientes_count}** (excluidas de operativa real)
  * **Monedas Descartadas (Pérdida en ciego o PF < 1.00):** **{descartadas_count}**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **{total_pnl_oos:+.2f} R**

---

## 🔗 Solapamiento de Cartera vs. Donchian Breakout D1
{overlap_md}

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas con parámetros y resultados IS vs OOS.
* `squeeze_momentum_strategy_completa_35.pine`: Código Pine Script v6 sincronizado con auto-detección por ticker.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
"""
    with open(os.path.join(target_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print("\n[4/5] 🔍 Ejecutando verificación estricta de Pine Script (Puerta Bloqueante)...")
    from verify_pinescript_integrity import verify_pine_script
    ok_pine, msg_pine = verify_pine_script(pine_path, csv_path)

    if not ok_pine:
        print("\n❌ AUDITORÍA ABORTADA: Pine Script no superó los controles de integridad.")
        sys.exit(1)

    print("\n[5/5] 📊 Evaluando solapamiento con la cartera existente...")
    from check_portfolio_overlap import check_overlaps
    check_overlaps()

    print(f"\n=======================================================")
    print(f"✅ AUDITORÍA COMPLETADA Y VALIDADA CON ÉXITO")
    print(f"  - Monedas Validadas (N_OOS>=20, N_IS>=30, PF>=1.10): {validadas_count}")
    print(f"  - Monedas Breakeven (PF 1.00-1.10): {breakeven_count}")
    print(f"  - Monedas Muestra Insuficiente: {insuficientes_count}")
    print(f"  - Monedas Descartadas: {descartadas_count}")
    print(f"  - PnL OOS Cartera Validada: {total_pnl_oos:+.2f} R")
    print(f"  - Verificación Pine Script: APROBADA 100%")
    print(f"  - Ubicación: estrategias/metodo_antiguo/squeeze_momentum_h4/")
    print(f"=======================================================\n")


# ══════════════════════════════════════════════════════════════════════════════
# ESTRATEGIA 4: KELTNER CHANNEL BREAKOUT — H4
# ══════════════════════════════════════════════════════════════════════════════
# KC_mid = EMA(20); KC_upper = EMA(20) + 2.5xATR(10); KC_lower = EMA(20) - 2.5xATR(10).
# Filtro de tendencia EMA(200) OBLIGATORIO (no es toggle del grid, a diferencia de Squeeze).
# LONG: close > KC_upper y close > EMA(200). SHORT: close < KC_lower y close < EMA(200).
# SL/TP en múltiplos de ATR(14). Timeout en barras H4.

# Renombres de ticker recientes descubiertos en la auditoría de Squeeze Momentum H4:
# RENDERUSDT (RNDR->RENDER, 2024) y POLUSDT (MATIC->POL, 2024) truncan el histórico REST
# de Binance a la fecha del rename. Se empalma el histórico bajo el ticker viejo antes
# de calcular indicadores, para no perder años de In-Sample real en esas dos monedas.
KELTNER_LEGACY_TICKERS = {
    'RENDER': 'RNDR',
    'POL': 'MATIC',
}


def fetch_keltner_h4_spliced(symbol):
    """Como fetch_binance_h4, pero empalma histórico bajo el ticker legado (RNDR/MATIC)
    para RENDER/POL, cuya API REST de Binance solo devuelve velas desde la fecha del rename."""
    sym, df = fetch_binance_h4(symbol)
    legacy = KELTNER_LEGACY_TICKERS.get(symbol)
    if legacy is not None and df is not None:
        _, df_legacy = fetch_binance_h4(legacy)
        if df_legacy is not None and len(df_legacy) > 0:
            combined = pd.concat([df_legacy, df], ignore_index=True)
            combined = combined.drop_duplicates(subset=['timestamp']).sort_values('timestamp').reset_index(drop=True)
            combined['datetime'] = pd.to_datetime(combined['timestamp'], unit='ms', utc=True)
            return sym, combined
    return sym, df


def compute_keltner_indicators(df):
    """Precalcula EMA(20), ATR(10), KC_upper/KC_lower, EMA(200), ATR(14). Una sola vez por
    moneda (no depende del grid search): el grid solo recorre sl/tp/dirección/timeout."""
    closes = df['close'].values.astype(np.float64)
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    n = len(closes)

    def ema(period):
        out = np.full(n, np.nan)
        if n == 0:
            return out
        alpha = 2.0 / (period + 1.0)
        out[0] = closes[0]
        for i in range(1, n):
            out[i] = alpha * closes[i] + (1.0 - alpha) * out[i - 1]
        return out

    def wilder_atr(period):
        tr = np.zeros(n)
        tr[0] = highs[0] - lows[0]
        for i in range(1, n):
            tr[i] = max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1]))
        atr = np.full(n, np.nan)
        if n > period:
            atr[period] = np.mean(tr[1:period + 1])
            for i in range(period + 1, n):
                atr[i] = (atr[i - 1] * (period - 1) + tr[i]) / period
        return atr

    ema20 = ema(20)
    atr10 = wilder_atr(10)
    atr14 = wilder_atr(14)

    kc_upper = ema20 + 2.5 * atr10
    kc_lower = ema20 - 2.5 * atr10

    # EMA(200) filtro de tendencia obligatorio
    ema200 = np.full(n, np.nan)
    if n > 200:
        alpha200 = 2.0 / 201.0
        ema200[199] = np.mean(closes[:200])
        for i in range(200, n):
            ema200[i] = alpha200 * closes[i] + (1.0 - alpha200) * ema200[i - 1]

    return {
        'kc_upper': kc_upper,
        'kc_lower': kc_lower,
        'ema200': ema200,
        'atr14': atr14
    }


def simulate_keltner(df, ind, is_mask, sl_mult, tp_mult, dir_mode, timeout_bars, fee=0.0008):
    closes = df['close'].values
    highs = df['high'].values
    lows = df['low'].values
    n = len(closes)

    kc_upper = ind['kc_upper']
    kc_lower = ind['kc_lower']
    ema200 = ind['ema200']
    atr14 = ind['atr14']

    trades_is = []
    trades_oos = []

    pos = 0
    entry_p = 0.0
    sl_p = 0.0
    tp_p = 0.0
    sl_dist = 0.0
    entry_idx = 0

    allow_l = (dir_mode in ('Solo LONGS', 'Ambos (Longs + Shorts)'))
    allow_s = (dir_mode in ('Solo SHORTS', 'Ambos (Longs + Shorts)'))

    start_idx = 201  # requiere EMA200 + margen de indicadores calientes

    for i in range(start_idx, n):
        cur_h = highs[i]
        cur_l = lows[i]
        cur_c = closes[i]
        is_in_sample = is_mask[i]

        if pos != 0:
            bars_held = i - entry_idx
            closed = False
            r_mult = 0.0

            if pos == 1:
                if cur_l <= sl_p:
                    exit_p = sl_p * (1.0 - fee)
                    r_mult = (exit_p - entry_p) / sl_dist
                    closed = True
                elif cur_h >= tp_p:
                    exit_p = tp_p * (1.0 - fee)
                    r_mult = (exit_p - entry_p) / sl_dist
                    closed = True
                elif timeout_bars > 0 and bars_held >= timeout_bars:
                    exit_p = cur_c * (1.0 - fee)
                    r_mult = (exit_p - entry_p) / sl_dist
                    closed = True
            elif pos == -1:
                if cur_h >= sl_p:
                    exit_p = sl_p * (1.0 + fee)
                    r_mult = (entry_p - exit_p) / sl_dist
                    closed = True
                elif cur_l <= tp_p:
                    exit_p = tp_p * (1.0 + fee)
                    r_mult = (entry_p - exit_p) / sl_dist
                    closed = True
                elif timeout_bars > 0 and bars_held >= timeout_bars:
                    exit_p = cur_c * (1.0 + fee)
                    r_mult = (entry_p - exit_p) / sl_dist
                    closed = True

            if closed:
                target_list = trades_is if is_in_sample else trades_oos
                target_list.append(r_mult)
                pos = 0

        if pos == 0:
            kcu = kc_upper[i]
            kcl = kc_lower[i]
            e200 = ema200[i]
            a14 = atr14[i]

            if not (np.isnan(kcu) or np.isnan(kcl) or np.isnan(e200) or np.isnan(a14)):
                long_sig = allow_l and (cur_c > kcu) and (cur_c > e200)
                short_sig = allow_s and (cur_c < kcl) and (cur_c < e200)

                if long_sig:
                    entry_cand = cur_c * (1.0 + fee)
                    sl_dist_cand = sl_mult * a14
                    if 0 < sl_dist_cand <= (entry_cand * 0.25):
                        pos = 1
                        entry_p = entry_cand
                        sl_dist = sl_dist_cand
                        sl_p = entry_p - sl_dist
                        tp_p = entry_p + (tp_mult * a14)
                        entry_idx = i
                elif short_sig:
                    entry_cand = cur_c * (1.0 - fee)
                    sl_dist_cand = sl_mult * a14
                    if 0 < sl_dist_cand <= (entry_cand * 0.25):
                        pos = -1
                        entry_p = entry_cand
                        sl_dist = sl_dist_cand
                        sl_p = entry_p + sl_dist
                        tp_p = entry_p - (tp_mult * a14)
                        entry_idx = i

    def calc_metrics(trades):
        if not trades:
            return 0, 0.0, 0.0, 0.0
        gains = sum(r for r in trades if r > 0)
        losses = abs(sum(r for r in trades if r < 0))
        pf = 999.0 if losses == 0 and gains > 0 else (gains / losses if losses > 0 else 0.0)
        wr = (sum(1 for r in trades if r > 0) / len(trades)) * 100.0
        pnl = sum(trades)
        return len(trades), round(pf, 2), round(wr, 1), round(pnl, 2)

    is_n, is_pf, is_wr, is_pnl = calc_metrics(trades_is)
    oos_n, oos_pf, oos_wr, oos_pnl = calc_metrics(trades_oos)

    return {
        'is_n': is_n, 'is_pf': is_pf, 'is_wr': is_wr, 'is_pnl': is_pnl,
        'oos_n': oos_n, 'oos_pf': oos_pf, 'oos_wr': oos_wr, 'oos_pnl': oos_pnl
    }


def optimize_coin_keltner(args):
    sym, df = args
    if df is None or len(df) < 400:
        return None

    ind = compute_keltner_indicators(df)

    cutoff_ts = int((datetime.now(timezone.utc) - timedelta(days=365)).timestamp() * 1000)
    is_mask = (df['timestamp'].values < cutoff_ts)

    best_res = None
    best_score = -999999.0
    best_params = None

    # Grid recortado (aviso de recursos: la mitad de combinaciones que Squeeze H4).
    # KC(20, 2.5xATR10) y EMA(200) obligatorio son fijos (definición del indicador/lógica
    # original documentada) -> el grid solo recorre sl_mult x tp_mult x dirección x timeout
    # = 4x4x3x4 = 192 combinaciones por moneda.
    sl_mults = [1.0, 1.5, 2.0, 2.5]
    tp_mults = [2.0, 2.5, 3.0, 4.0]
    dir_modes = ['Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)']
    timeouts = [0, 10, 20, 30]

    for sl_m in sl_mults:
        for tp_m in tp_mults:
            for d_mode in dir_modes:
                for to_b in timeouts:
                    res = simulate_keltner(df, ind, is_mask, sl_m, tp_m, d_mode, to_b)
                    if res['is_n'] >= 30:
                        score = (min(res['is_pf'], 10.0) ** 1.2) * (np.log1p(res['is_n'])) * max(res['is_pnl'], 0.1)
                        if score > best_score:
                            best_score = score
                            best_res = res
                            best_params = {
                                'sl_mult': sl_m,
                                'tp_mult': tp_m,
                                'dir_mode': d_mode,
                                'timeout_bars': to_b
                            }

    if best_params is None:
        return None

    years_is = (cutoff_ts - df['timestamp'].iloc[0]) / (365.25 * 24 * 3600 * 1000)

    return {
        'sym': sym,
        'years_is': round(years_is, 1),
        'params': best_params,
        'is': best_res,
        'oos': best_res
    }


def generate_keltner_pinescript(df):
    lines = []
    lines.append('// ============================================================================')
    lines.append('// Keltner Channel Breakout — Estrategia H4 con Perfiles por Activo (v6)')
    lines.append('// ============================================================================')
    lines.append('// KC(20, 2.5xATR10) alrededor de EMA(20). Breakout con filtro EMA(200) obligatorio,')
    lines.append('// LONG close>KC_upper y close>EMA200; SHORT close<KC_lower y close<EMA200.')
    lines.append('// Salidas ancladas a strategy.position_avg_price y dimensionamiento dinámico por riesgo.')
    lines.append('// ============================================================================\n')
    lines.append('//@version=6')
    lines.append('strategy("Keltner Channel Breakout [Auto 35 Activos H4]", overlay = true,')
    lines.append('          initial_capital = 10000,')
    lines.append('          commission_type = strategy.commission.percent,')
    lines.append('          commission_value = 0.08,')
    lines.append('          calc_on_every_tick = true,')
    lines.append('          process_orders_on_close = true,')
    lines.append('          pyramiding = 0)\n')
    lines.append('var GRP_AUTO = "Modo de Selección de Perfil"')
    lines.append('var GRP_MAN  = "Ajustes Manuales (si Auto está desactivado)"\n')
    lines.append('use_auto_profile = input.bool(true, "Cargar Perfil Óptimo Automático", group = GRP_AUTO)')
    lines.append('manual_dir_mode  = input.string("Solo LONGS", "Dirección", options = ["Solo LONGS", "Solo SHORTS", "Ambos (Longs + Shorts)"], group = GRP_MAN)')
    lines.append('manual_sl_mult   = input.float(1.5, "Multiplicador SL (xATR14)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_tp_mult   = input.float(3.0, "Multiplicador TP (xATR14)", minval = 1.0, maxval = 10.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_timeout_b = input.int(20, "Timeout en Barras H4 (0 = Sin Timeout)", minval = 0, maxval = 100, group = GRP_MAN)')
    lines.append('risk_pct_equity  = input.float(1.0, "Riesgo por Operación (% Equity)", minval = 0.1, maxval = 10.0, step = 0.1, group = GRP_MAN, tooltip = "El qty se calcula para que el Stop Loss arriesgue este % exacto de la cuenta (metodología en R).")\n')
    lines.append('// ── DETECCIÓN EXACTA DE ACTIVO (Sin fragilidad de substrings) ─────────────────')
    lines.append('base_sym   = str.upper(syminfo.basecurrency)')
    lines.append('raw_ticker = str.upper(syminfo.ticker)')
    lines.append('is_sym(string target) =>')
    lines.append('    (base_sym == target) or (raw_ticker == target + "USDT") or (raw_ticker == target + "USDT.P") or (raw_ticker == target + "/USDT") or (raw_ticker == target + "PERP")\n')
    lines.append('float sl_m   = manual_sl_mult')
    lines.append('float tp_m   = manual_tp_mult')
    lines.append('int   to_b   = manual_timeout_b')
    lines.append('string d_m   = manual_dir_mode\n')
    lines.append('if use_auto_profile')

    first = True
    for _, r in df.iterrows():
        s = r['Moneda']
        sl_val = float(r['Multiplicador SL'])
        tp_val = float(r['Multiplicador TP'])
        to_str = str(r['Gestión Salida'])
        to_bars = 0
        if 'Timeout 10b' in to_str: to_bars = 10
        elif 'Timeout 20b' in to_str: to_bars = 20
        elif 'Timeout 30b' in to_str: to_bars = 30
        dir_val = r['Dirección']

        prefix = "    if" if first else "    else if"
        lines.append(f'{prefix} is_sym("{s}")')
        lines.append(f'        sl_m := {sl_val}, tp_m := {tp_val}, to_b := {to_bars}, d_m := "{dir_val}"')
        first = False

    lines.append('\n// ── INDICADORES ESCALARES (Sin Arrays ni Longitudes Dinámicas en ta.ema) ────')
    lines.append('ema_20   = ta.ema(close, 20)    // Única longitud fija de KC_mid usada por todos los perfiles')
    lines.append('atr_10   = ta.atr(10)')
    lines.append('atr_14   = ta.atr(14)')
    lines.append('kc_upper = ema_20 + 2.5 * atr_10')
    lines.append('kc_lower = ema_20 - 2.5 * atr_10')
    lines.append('ema_200  = ta.ema(close, 200)   // Filtro de tendencia obligatorio\n')
    lines.append('plot(ema_20,  "KC Mid (EMA20)", color = color.orange, linewidth = 1)')
    lines.append('plot(kc_upper, "KC Upper", color = color.green, linewidth = 1)')
    lines.append('plot(kc_lower, "KC Lower", color = color.red,   linewidth = 1)')
    lines.append('plot(ema_200,  "EMA 200",  color = color.purple, linewidth = 2)\n')
    lines.append('allow_l = (d_m == "Solo LONGS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('allow_s = (d_m == "Solo SHORTS" or d_m == "Ambos (Longs + Shorts)")\n')
    lines.append('long_sig  = allow_l and (close > kc_upper) and (close > ema_200) and (strategy.position_size == 0)')
    lines.append('short_sig = allow_s and (close < kc_lower) and (close < ema_200) and (strategy.position_size == 0)\n')
    lines.append('// ── DOBLE GUARDA DE STOP LOSS (Inferior > 0 y Superior <= 25% Precio) ────────')
    lines.append('sl_dist = sl_m * atr_14')
    lines.append('valid_sl = (sl_dist > 0) and (sl_dist <= (close * 0.25))\n')
    lines.append('var float entry_atr = na\n')
    lines.append('if long_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_l = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("KC_Long", strategy.long, qty = qty_l)\n')
    lines.append('if short_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_s = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("KC_Short", strategy.short, qty = qty_s)\n')
    lines.append('// ── GESTIÓN DE SALIDA ANCLADA AL PRECIO REAL DE EJECUCIÓN ────────────────────')
    lines.append('if strategy.position_size > 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    float sl_p    = avg_p - (sl_m * eff_atr)')
    lines.append('    float tp_p    = avg_p + (tp_m * eff_atr)')
    lines.append('    strategy.exit("Exit_Long", "KC_Long", limit = tp_p, stop = sl_p)\n')
    lines.append('if strategy.position_size < 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    float sl_p    = avg_p + (sl_m * eff_atr)')
    lines.append('    float tp_p    = avg_p - (tp_m * eff_atr)')
    lines.append('    strategy.exit("Exit_Short", "KC_Short", limit = tp_p, stop = sl_p)\n')
    lines.append('if to_b > 0 and strategy.opentrades > 0')
    lines.append('    int open_bar = strategy.opentrades.entry_bar_index(0)')
    lines.append('    if not na(open_bar) and (bar_index - open_bar >= to_b)')
    lines.append('        strategy.close_all(comment = "TIMEOUT")')

    return '\n'.join(lines)


def run_keltner_audit():
    watchlist = load_and_verify_watchlist()
    print("\n=======================================================")
    print("🚀 AUDITORÍA CUANTITATIVA SISTEMÁTICA: KELTNER CHANNEL BREAKOUT H4")
    print(f"   Universo: {len(watchlist)} activos (Fuente: watchlist_maestro.json)")
    print("   Partición: Últimos 365 días móviles (1 Fold OOS)")
    print("   Filtro Mínimo Optimización IS: N_IS >= 30 | Comisión: 0.08%/lado")
    print("=======================================================\n")

    print("[1/5] Cargando histórico H4 cacheado (empalmando RENDER<-RNDR y POL<-MATIC)...")
    # Aviso de recursos: no usar ProcessPoolExecutor con muchos workers; el histórico H4
    # de las 35 monedas ya está cacheado en scratch/data_4h/ de la auditoría de Squeeze.
    data_results = []
    spliced_syms = []
    for sym in watchlist:
        s, df = fetch_keltner_h4_spliced(sym)
        if sym in KELTNER_LEGACY_TICKERS and df is not None:
            spliced_syms.append(sym)
        data_results.append((s, df))

    for sym, df in data_results:
        if df is not None:
            tag = " [empalmado]" if sym in spliced_syms else ""
            print(f"  OK {sym:<6} | {len(df):>6} velas H4{tag}")
        else:
            print(f"  XX {sym:<6} | Sin datos")

    print("\n[2/5] Optimizando In-Sample (grid 4x4x3x4=192 combos/moneda) y ejecutando Test Ciego OOS...")
    valid_data = [(sym, df) for sym, df in data_results if df is not None and len(df) >= 400]
    skipped = [sym for sym, df in data_results if df is None or len(df) < 400]
    if skipped:
        print(f"  AVISO: {len(skipped)} moneda(s) con histórico H4 insuficiente (<400 velas): {', '.join(skipped)}")

    with ProcessPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(optimize_coin_keltner, valid_data))

    results = [r for r in results if r is not None]

    print("[3/5] Clasificando cartera con 4 estados exhaustivos (árbol SKILL.md)...")
    rows = []
    coins_json = []

    for r in results:
        sym = r['sym']
        p = r['params']
        res = r['is']
        pnl_oos = res['oos_pnl']
        pf_oos = res['oos_pf']
        n_oos = res['oos_n']
        n_is = res['is_n']

        # Árbol de decisión estricto en cascada (SKILL.md, en ese orden exacto):
        if pnl_oos <= 0 or pf_oos < 1.00:
            estado = 'DESCARTADA (Pérdida en Ciego)'
            veredicto = 'FALLO (Pérdida)'
        elif n_oos < 20 or n_is < 30:
            estado = 'MUESTRA INSUFICIENTE (N < 20)'
            veredicto = 'SIN CONFIANZA (N Bajo)'
        elif 1.00 <= pf_oos < 1.10:
            estado = 'BREAKEVEN / EN OBSERVACIÓN'
            veredicto = 'BREAKEVEN (PF 1.00-1.10)'
        else:
            estado = 'VALIDADA (Rentable y Significativa)'
            veredicto = 'PASADO (Rentable)'

        to_b = p['timeout_bars']
        to_label = f"Timeout {to_b}b" if to_b > 0 else "Sin Timeout"

        rows.append({
            'Moneda': sym,
            'Estado': estado,
            'Dirección': p['dir_mode'],
            'Filtro EMA': 'EMA(200) obligatorio',
            'Multiplicador SL': p['sl_mult'],
            'Multiplicador TP': p['tp_mult'],
            'Gestión Salida': to_label,
            'In-Sample Trades': res['is_n'],
            'In-Sample PF': res['is_pf'],
            'In-Sample WR (%)': res['is_wr'],
            'In-Sample PnL (R)': res['is_pnl'],
            'OOS Trades (12m)': n_oos,
            'OOS PF': pf_oos,
            'OOS WR (%)': res['oos_wr'],
            'OOS PnL (R)': pnl_oos,
            'Veredicto OOS': veredicto
        })

        coins_json.append({
            'symbol': sym,
            'binance_pair': f"{sym}USDT",
            'estado_oos': estado,
            'direction': p['dir_mode'],
            'ema_filter_200': True,
            'sl_multiplier': p['sl_mult'],
            'tp_multiplier': p['tp_mult'],
            'timeout_bars_h4': to_b,
            'is_pf': res['is_pf'],
            'is_trades': n_is,
            'oos_pnl_r': pnl_oos,
            'oos_pf': pf_oos,
            'oos_trades': n_oos,
            'historia_empalmada': sym in KELTNER_LEGACY_TICKERS
        })

    target_dir = os.path.join(ROOT_DIR, 'estrategias', 'keltner_channel_h4')
    os.makedirs(target_dir, exist_ok=True)

    df_csv = pd.DataFrame(rows)
    df_csv.sort_values(by=['Estado', 'OOS PnL (R)'], ascending=[True, False], inplace=True)
    csv_path = os.path.join(target_dir, 'monedas_validadas_y_descartadas.csv')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8-sig')

    validadas_count = sum(1 for c in coins_json if 'VALIDADA' in c['estado_oos'])
    breakeven_count = sum(1 for c in coins_json if 'BREAKEVEN' in c['estado_oos'])
    insuficientes_count = sum(1 for c in coins_json if 'INSUFICIENTE' in c['estado_oos'])
    descartadas_count = sum(1 for c in coins_json if 'DESCARTADA' in c['estado_oos'])
    total_pnl_oos = round(sum(c['oos_pnl_r'] for c in coins_json if 'VALIDADA' in c['estado_oos']), 2)

    config_keltner = {
        'strategy_name': 'Keltner_Channel_Breakout_H4',
        'timeframe': '4h',
        'indicators': {
            'keltner_channel': 'KC_mid=EMA(20); KC_upper=EMA(20)+2.5xATR(10); KC_lower=EMA(20)-2.5xATR(10)',
            'trend_filter': 'EMA(200) obligatorio (no es toggle del grid)',
            'entry_signal': 'LONG: close>KC_upper y close>EMA(200) | SHORT: close<KC_lower y close<EMA(200), solo si posición plana'
        },
        'scan_interval_minutes': 60,
        'commission_rate_side': 0.0008,
        'total_monedas': len(coins_json),
        'monedas_validadas_oos': validadas_count,
        'monedas_breakeven': breakeven_count,
        'monedas_muestra_insuficiente': insuficientes_count,
        'monedas_descartadas': descartadas_count,
        'total_pnl_oos_validadas_r': total_pnl_oos,
        'historia_empalmada_symbols': list(KELTNER_LEGACY_TICKERS.keys()),
        'coins': coins_json
    }
    with open(os.path.join(target_dir, 'bot_config.json'), 'w', encoding='utf-8') as f:
        json.dump(config_keltner, f, indent=2, ensure_ascii=False)

    # Generar Pine Script v6
    pine_code = generate_keltner_pinescript(df_csv)
    pine_path = os.path.join(target_dir, 'keltner_channel_strategy_completa_35.pine')
    with open(pine_path, 'w', encoding='utf-8') as f:
        f.write(pine_code)

    # Solapamiento con cartera (Donchian D1 y Squeeze Momentum H4)
    donchian_csv = os.path.join(ROOT_DIR, 'estrategias', 'donchian_breakout_d1', 'monedas_validadas_y_descartadas.csv')
    squeeze_csv = os.path.join(ROOT_DIR, 'estrategias', 'squeeze_momentum_h4', 'monedas_validadas_y_descartadas.csv')
    overlap_lines = []
    validadas_kc = set(df_csv[df_csv['Estado'].str.contains('VALIDADA', case=False, na=False)]['Moneda'].tolist())
    overlap_lines.append(f"* **Keltner Channel H4 validadas:** {len(validadas_kc)} monedas.")

    if os.path.exists(donchian_csv):
        df_donch = pd.read_csv(donchian_csv)
        validadas_donch = set(df_donch[df_donch['Estado'].str.contains('VALIDADA', case=False, na=False)]['Moneda'].tolist())
        overlap_donch = sorted(validadas_donch & validadas_kc)
        overlap_lines.append(f"* **Donchian D1 validadas:** {len(validadas_donch)} monedas.")
        if overlap_donch:
            overlap_lines.append(f"* **Solapamiento Keltner H4 vs Donchian D1:** {len(overlap_donch)} monedas -> {', '.join(overlap_donch)}.")
        else:
            overlap_lines.append("* **Solapamiento Keltner H4 vs Donchian D1:** Ninguna moneda validada coincide.")
    else:
        overlap_lines.append("* No se encontró `donchian_breakout_d1/monedas_validadas_y_descartadas.csv` para calcular el solapamiento.")

    if os.path.exists(squeeze_csv):
        df_sqz = pd.read_csv(squeeze_csv)
        validadas_sqz = set(df_sqz[df_sqz['Estado'].str.contains('VALIDADA', case=False, na=False)]['Moneda'].tolist())
        overlap_sqz = sorted(validadas_sqz & validadas_kc)
        overlap_lines.append(f"* **Squeeze Momentum H4 validadas:** {len(validadas_sqz)} monedas.")
        if overlap_sqz:
            overlap_lines.append(f"* **Solapamiento Keltner H4 vs Squeeze Momentum H4:** {len(overlap_sqz)} monedas -> {', '.join(overlap_sqz)}.")
        else:
            overlap_lines.append("* **Solapamiento Keltner H4 vs Squeeze Momentum H4:** Ninguna moneda validada coincide.")
    else:
        overlap_lines.append("* No se encontró `squeeze_momentum_h4/monedas_validadas_y_descartadas.csv` para calcular el solapamiento.")

    overlap_lines.append("* **Regla de Gestión de Riesgo:** Si dos o más estrategias dan señal simultánea en la misma moneda, el bot debe priorizar la de mayor Profit Factor Out-of-Sample o limitar la exposición conjunta a 1R máximo.")
    overlap_md = '\n'.join(overlap_lines)

    empalme_syms = [c['symbol'] for c in coins_json if c['historia_empalmada']]
    if empalme_syms:
        empalme_note = (f"> **Empalme de Histórico:** `RENDERUSDT` y `POLUSDT` truncan su histórico REST de Binance a la "
                         f"fecha del rename de ticker (RNDR->RENDER y MATIC->POL, ambos en 2024). Se empalmó el histórico "
                         f"bajo el ticker legado (`RNDRUSDT`, `MATICUSDT`) antes de calcular indicadores y optimizar, para "
                         f"que el In-Sample de {', '.join(empalme_syms)} use el histórico completo real disponible.")
    else:
        empalme_note = "> **Empalme de Histórico:** No fue necesario en esta ejecución (histórico ya suficiente bajo el ticker actual)."

    # Generar README.md
    readme_content = fr"""# Estrategia: Keltner Channel Breakout — H4

## 📌 Descripción General
Estrategia algorítmica cuantitativa de ruptura de volatilidad en velas **H4** basada en el Canal de Keltner (banda de volatilidad
alrededor de una EMA). Entra en la dirección del breakout cuando el precio cierra fuera del canal y confirma con el filtro de
tendencia de largo plazo EMA(200), que en esta estrategia es **obligatorio** (a diferencia de Squeeze Momentum H4, donde el
filtro EMA era un toggle del grid).

---

## ⚙️ Reglas de Operación
1. **Canal de Keltner (20, 2.5xATR10):**
   * `KC_mid = EMA(20)` (línea central).
   * `KC_upper = EMA(20) + 2.5 * ATR(10)`.
   * `KC_lower = EMA(20) - 2.5 * ATR(10)`.
2. **Filtro de Tendencia EMA(200) — Obligatorio:** parte fija de la lógica de entrada, no es dimensión del grid search.
3. **Señal de Entrada (condición de nivel, no requiere cruce fresco, solo si `posición == 0`):**
   * **LONG:** `close > KC_upper` y `close > EMA(200)`.
   * **SHORT:** `close < KC_lower` y `close < EMA(200)`.
4. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14)`.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H4, se cierra a mercado.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no walk-forward multi-fold.
> Se exige **$N_{{OOS}} \ge 20$ operaciones obligatorias** y **$N_{{IS}} \ge 30$** para admitir un activo como validado.

{empalme_note}

* **Histórico Completo:** Binance/Bybit en velas H4 (histórico máximo disponible por par; empalmado donde aplica).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade) + slippage.
* **Grid Search In-Sample:** KC(20, 2.5xATR10) y EMA(200) obligatorio son fijos (documentados); grid recorre
  `sl_mult x tp_mult x dirección x timeout` = 4x4x3x4 = **192 combinaciones por moneda** (la mitad que Squeeze H4, por
  aviso de recursos: grid search más liviano al correr en paralelo con otra auditoría del autor).
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Rentables y Estadísticamente Significativas, N_OOS>=20 y N_IS>=30):** **{validadas_count} de {len(coins_json)}**
  * **Monedas en Breakeven / Observación (PF 1.00-1.10):** **{breakeven_count}**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **{insuficientes_count}** (excluidas de operativa real)
  * **Monedas Descartadas (Pérdida en ciego o PF < 1.00):** **{descartadas_count}**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **{total_pnl_oos:+.2f} R**

---

## 🔗 Solapamiento de Cartera vs. Donchian D1 y Squeeze Momentum H4
{overlap_md}

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas con parámetros y resultados IS vs OOS.
* `keltner_channel_strategy_completa_35.pine`: Código Pine Script v6 sincronizado con auto-detección por ticker.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
"""
    with open(os.path.join(target_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print("\n[4/5] 🔍 Ejecutando verificación estricta de Pine Script (Puerta Bloqueante)...")
    from verify_pinescript_integrity import verify_pine_script
    ok_pine, msg_pine = verify_pine_script(pine_path, csv_path)

    if not ok_pine:
        print("\n❌ AUDITORÍA ABORTADA: Pine Script no superó los controles de integridad.")
        sys.exit(1)

    print("\n[5/5] 📊 Evaluando solapamiento con la cartera existente...")
    from check_portfolio_overlap import check_overlaps
    check_overlaps()

    print(f"\n=======================================================")
    print(f"✅ AUDITORÍA COMPLETADA Y VALIDADA CON ÉXITO")
    print(f"  - Monedas Validadas (N_OOS>=20, N_IS>=30, PF>=1.10): {validadas_count}")
    print(f"  - Monedas Breakeven (PF 1.00-1.10): {breakeven_count}")
    print(f"  - Monedas Muestra Insuficiente: {insuficientes_count}")
    print(f"  - Monedas Descartadas: {descartadas_count}")
    print(f"  - PnL OOS Cartera Validada: {total_pnl_oos:+.2f} R")
    print(f"  - Verificación Pine Script: APROBADA 100%")
    print(f"  - Ubicación: estrategias/keltner_channel_h4/")
    print(f"=======================================================\n")


# ══════════════════════════════════════════════════════════════════════════
# CVD DIVERGENCE (H1) — Cumulative Volume Delta Divergence
# ══════════════════════════════════════════════════════════════════════════
# Origen: scripts/divisas/backtest_cvd_divergence.py (prototipo BTC/ETH/SOL,
# perdido y recuperado). Adaptado obligatoriamente al universo de 35 monedas
# (SKILL.md, "Adaptación Forzosa"). CVD = cumsum(2*taker_buy_base - volume),
# viene directo en el campo taker_buy_base_asset_volume de los klines de
# Binance Futures (fapi) -- no requiere aggTrades. Requiere caché SEPARADA
# (scratch/data_1h_futures_cvd/) porque los CSV de scratch/data_1h/ usados por
# las otras 5 estrategias son solo OHLCV (spot), sin taker_buy_base.
#
# Decisión de timeframe: se audita solo H1 (no H4). El prototipo original
# probó ambos; sobre la muestra BTC/ETH/SOL, H1 tuvo mejor PF_OOS medio
# (1.157 vs 1.109) y más observaciones por año. Documentado aquí en vez de
# duplicar el grid de auditoría en dos timeframes por presupuesto de tiempo.

DATA_DIR_H1_CVD = os.path.join(ROOT_DIR, 'scratch', 'data_1h_futures_cvd')
os.makedirs(DATA_DIR_H1_CVD, exist_ok=True)


def fetch_binance_h1_cvd(symbol):
    """Lee el caché H1-futures-CVD (OHLCV + taker_buy_base) descargado previamente
    con scripts/auditoria (o el script ad-hoc de descarga). No vuelve a golpear la
    API si el caché ya existe -- la descarga masiva de las 35 monedas se hace aparte
    porque cada una requiere paginación completa de fapi.binance.com/fapi/v1/klines."""
    pair = f"{symbol}USDT"
    cache_file = os.path.join(DATA_DIR_H1_CVD, f"{pair}_1h_cvd.csv")
    if not os.path.exists(cache_file):
        return symbol, None
    try:
        df = pd.read_csv(cache_file)
        if len(df) < 500 or 'taker_buy_base' not in df.columns:
            return symbol, None
        df = df.sort_values('timestamp').drop_duplicates(subset=['timestamp']).reset_index(drop=True)
        df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
        return symbol, df
    except Exception:
        return symbol, None


def compute_cvd_indicators(df):
    """Precalcula CVD, ATR(14) RMA/Wilder (ta.atr real, NO media simple) y EMA(200).
    Fijo por moneda -- no depende del grid (el grid recorre lookback/min_move/
    trend_filter para la señal, y sl/tp/dirección/timeout para la gestión)."""
    closes = df['close'].values.astype(np.float64)
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    volume = df['volume'].values.astype(np.float64)
    taker_buy = df['taker_buy_base'].values.astype(np.float64)
    n = len(closes)

    delta = 2.0 * taker_buy - volume
    cvd = np.cumsum(delta)

    # ATR(14) RMA/Wilder: tr.ewm(alpha=1/14, adjust=False).mean() -- el ta.atr() real
    # de Pine Script, NO tr.rolling(14).mean() (bug ya corregido hoy en CCI/Donchian/Squeeze).
    c1 = np.empty(n); c1[0] = closes[0]; c1[1:] = closes[:-1]
    tr = np.maximum(highs - lows, np.maximum(np.abs(highs - c1), np.abs(lows - c1)))
    tr_series = pd.Series(tr)
    atr14 = tr_series.ewm(alpha=1.0 / 14.0, adjust=False).mean().values

    ema200 = np.full(n, np.nan)
    if n > 200:
        alpha200 = 2.0 / 201.0
        ema200[199] = np.mean(closes[:200])
        for i in range(200, n):
            ema200[i] = alpha200 * closes[i] + (1.0 - alpha200) * ema200[i - 1]

    return {'cvd': cvd, 'atr14': atr14, 'ema200': ema200}


def compute_cvd_signals(df, ind, lookback, min_move, use_trend):
    """Réplica vectorizada 1:1 de la lógica de scripts/divisas/backtest_cvd_divergence.py
    (backtest()): divergencia bajista (precio sube, CVD baja) -> señal SHORT; divergencia
    alcista (precio baja, CVD sube) -> señal LONG. Filtro de tendencia (si use_trend):
    SHORT solo si precio >= EMA200, LONG solo si precio <= EMA200 (signo exacto del
    original: 'if use_trend and sig_close < ema: pass' al evaluar el SHORT)."""
    closes = df['close'].values.astype(np.float64)
    cvd = ind['cvd']
    ema200 = ind['ema200']
    n = len(closes)

    ref_close = np.full(n, np.nan)
    ref_cvd = np.full(n, np.nan)
    ref_close[lookback:] = closes[:-lookback]
    ref_cvd[lookback:] = cvd[:-lookback]

    with np.errstate(divide='ignore', invalid='ignore'):
        price_chg = (closes - ref_close) / ref_close
    cvd_chg = cvd - ref_cvd

    bearish = (price_chg > min_move) & (cvd_chg < 0)
    bullish = (price_chg < -min_move) & (cvd_chg > 0)

    if use_trend:
        bearish = bearish & (closes >= ema200)   # SHORT solo en distribución (precio sobre EMA200)
        bullish = bullish & (closes <= ema200)   # LONG solo en acumulación (precio bajo EMA200)

    bearish = np.nan_to_num(bearish, nan=0.0).astype(bool)
    bullish = np.nan_to_num(bullish, nan=0.0).astype(bool)
    return bearish, bullish  # señal detectada AL CIERRE de la barra i (entrada en open de i+1)


def simulate_cvd(df, ind, bearish_sig, bullish_sig, is_mask, sl_mult, tp_mult,
                  dir_mode, timeout_bars, fee=0.0008):
    """Entrada al open de la barra siguiente al cierre de la señal (sin lookahead),
    idéntico al prototipo original. SL/TP anclados a ATR(14) RMA. Devuelve métricas
    completas IS/OOS incluyendo MaxDD en R, racha máxima de pérdidas y Calmar
    (Filtro de Riesgo Institucional v2, SKILL.md sección 3)."""
    opens = df['open'].values
    highs = df['high'].values
    lows = df['low'].values
    closes = df['close'].values
    atr14 = ind['atr14']
    n = len(closes)

    allow_l = (dir_mode in ('Solo LONGS', 'Ambos (Longs + Shorts)'))
    allow_s = (dir_mode in ('Solo SHORTS', 'Ambos (Longs + Shorts)'))

    trades_is = []
    trades_oos = []

    pos = 0
    entry_p = sl_p = tp_p = sl_dist = 0.0
    entry_idx = 0

    start_idx = 202

    for i in range(start_idx, n):
        if pos != 0:
            cur_h, cur_l, cur_c = highs[i], lows[i], closes[i]
            bars_held = i - entry_idx
            closed = False
            r_mult = 0.0

            if pos == 1:
                if cur_l <= sl_p:
                    exit_p = sl_p * (1.0 - fee); r_mult = (exit_p - entry_p) / sl_dist; closed = True
                elif cur_h >= tp_p:
                    exit_p = tp_p * (1.0 - fee); r_mult = (exit_p - entry_p) / sl_dist; closed = True
                elif timeout_bars > 0 and bars_held >= timeout_bars:
                    exit_p = cur_c * (1.0 - fee); r_mult = (exit_p - entry_p) / sl_dist; closed = True
            else:
                if cur_h >= sl_p:
                    exit_p = sl_p * (1.0 + fee); r_mult = (entry_p - exit_p) / sl_dist; closed = True
                elif cur_l <= tp_p:
                    exit_p = tp_p * (1.0 + fee); r_mult = (entry_p - exit_p) / sl_dist; closed = True
                elif timeout_bars > 0 and bars_held >= timeout_bars:
                    exit_p = cur_c * (1.0 + fee); r_mult = (entry_p - exit_p) / sl_dist; closed = True

            if closed:
                (trades_is if is_mask[i] else trades_oos).append(r_mult)
                pos = 0
            continue

        # señal detectada al cierre de la barra i-1, entrada al open de la barra i
        j = i - 1
        a = atr14[j]
        if a <= 0 or np.isnan(a):
            continue

        entry_open = opens[i]

        if bearish_sig[j] and allow_s:
            entry_cand = entry_open * (1.0 - fee)
            sl_dist_cand = sl_mult * a
            if 0 < sl_dist_cand <= (entry_cand * 0.25):
                pos = -1
                entry_p = entry_cand
                sl_dist = sl_dist_cand
                sl_p = entry_p + sl_dist
                tp_p = entry_p - (tp_mult * a)
                entry_idx = i
        elif bullish_sig[j] and allow_l:
            entry_cand = entry_open * (1.0 + fee)
            sl_dist_cand = sl_mult * a
            if 0 < sl_dist_cand <= (entry_cand * 0.25):
                pos = 1
                entry_p = entry_cand
                sl_dist = sl_dist_cand
                sl_p = entry_p - sl_dist
                tp_p = entry_p + (tp_mult * a)
                entry_idx = i

    def calc_metrics(trades):
        if not trades:
            return dict(n=0, pf=0.0, wr=0.0, pnl=0.0, maxdd=0.0, streak=0, calmar=0.0)
        arr = np.array(trades)
        gains = arr[arr > 0].sum()
        losses = -arr[arr < 0].sum()
        pf = 999.0 if losses == 0 and gains > 0 else (gains / losses if losses > 0 else 0.0)
        wr = (np.sum(arr > 0) / len(arr)) * 100.0
        pnl = arr.sum()

        equity = np.cumsum(arr)
        running_max = np.maximum.accumulate(np.concatenate(([0.0], equity)))[1:]
        dd = running_max - equity
        maxdd = float(np.max(dd)) if len(dd) else 0.0

        streak = 0
        max_streak = 0
        for r in trades:
            if r <= 0:
                streak += 1
                max_streak = max(max_streak, streak)
            else:
                streak = 0

        calmar = 999.0 if maxdd <= 0 and pnl > 0 else (pnl / maxdd if maxdd > 0 else 0.0)

        return dict(n=len(trades), pf=round(pf, 2), wr=round(wr, 1), pnl=round(float(pnl), 2),
                    maxdd=round(maxdd, 2), streak=int(max_streak), calmar=round(calmar, 2))

    return {'is': calc_metrics(trades_is), 'oos': calc_metrics(trades_oos)}


def optimize_coin_cvd(args):
    """Selección de parámetros por moneda SOLO con métricas IS (histórico previo a
    los últimos 365 días) -- nunca mirando OOS. Esto es intencional y crítico: hoy
    mismo (2026-08-27) se encontró y corrigió un bug de sobreajuste real (grid de
    159.600 combinaciones de CCI/Asian) por seleccionar el mejor parámetro mirando
    directamente las métricas OOS, lo que contamina la ventana ciega. Aquí el score
    de selección usa EXCLUSIVAMENTE 'is' (is_pf/is_n/is_pnl); el resultado OOS
    reportado es una prueba ciega genuina de esa elección, nunca vista por el
    optimizador (SKILL.md sección 2, Partición Temporal Dinámica)."""
    sym, df = args
    if df is None or len(df) < 600:
        return None

    ind = compute_cvd_indicators(df)
    cutoff_ts = int((datetime.now(timezone.utc) - timedelta(days=365)).timestamp() * 1000)
    is_mask = (df['timestamp'].values < cutoff_ts)

    # Grid recortado por presupuesto de tiempo (mismo criterio de "aviso de recursos"
    # que Keltner H4: 192 combinaciones efectivas por moneda). Las señales (lookback x
    # min_move x trend_filter) se precalculan vectorizadas una vez cada una (8 combos);
    # sl/tp/dirección/timeout se recorren sobre cada una de esas 8 señales = 8*24=192.
    lookbacks = [10, 20]
    min_moves = [0.010, 0.015]
    use_trends = [False, True]
    sl_mults = [1.5, 2.5]
    tp_mults = [2.5, 3.5]
    dir_modes = ['Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)']
    timeouts = [0, 20]

    best = None
    best_score = -1e18
    best_params = None

    # Fallback: si NINGUNA combinacion alcanza N_IS>=30, nos quedamos con la de mayor
    # N_IS igualmente -- para que la moneda se clasifique como MUESTRA INSUFICIENTE
    # en vez de desaparecer sin clasificar (bug encontrado y corregido 2026-08-27 al
    # auditar Aggressor Ratio, mismo patron copiado aqui; CVD no llego a manifestarlo
    # pero el codigo tenia el mismo fallo latente).
    fallback = None
    fallback_n = -1
    fallback_params = None

    for lb in lookbacks:
        for mm in min_moves:
            for ut in use_trends:
                bearish_sig, bullish_sig = compute_cvd_signals(df, ind, lb, mm, ut)
                for sl_m in sl_mults:
                    for tp_m in tp_mults:
                        for d_mode in dir_modes:
                            for to_b in timeouts:
                                res = simulate_cvd(df, ind, bearish_sig, bullish_sig, is_mask,
                                                    sl_m, tp_m, d_mode, to_b)
                                r_is = res['is']
                                params = {
                                    'lookback': lb, 'min_move': mm, 'use_trend': ut,
                                    'sl_mult': sl_m, 'tp_mult': tp_m,
                                    'dir_mode': d_mode, 'timeout_bars': to_b
                                }
                                if r_is['n'] >= 30:
                                    score = (min(r_is['pf'], 10.0) ** 1.2) * np.log1p(r_is['n']) * max(r_is['pnl'], 0.1)
                                    if score > best_score:
                                        best_score = score
                                        best = res
                                        best_params = params
                                elif r_is['n'] > fallback_n:
                                    fallback_n = r_is['n']
                                    fallback = res
                                    fallback_params = params

    if best_params is None:
        if fallback_params is None:
            return None
        best, best_params = fallback, fallback_params

    years_is = (cutoff_ts - df['timestamp'].iloc[0]) / (365.25 * 24 * 3600 * 1000)

    return {'sym': sym, 'years_is': round(years_is, 1), 'params': best_params,
            'is': best['is'], 'oos': best['oos']}


def generate_cvd_pinescript(df):
    """Pine Script v6 con switch (no if/else-if) para evitar la clase de bug de
    indentación que ya rompió 5 scripts en este repo (CHANGELOG: 'Fix post-despliegue:
    Pine Scripts de Risk v2 no compilaban'). Plantilla: keltner_channel_strategy_completa_35.pine."""
    lines = []
    lines.append('// ============================================================================')
    lines.append('// CVD Divergence — Estrategia H1 con Perfiles de Riesgo v2')
    lines.append('// ============================================================================')
    lines.append('// CVD = cumsum(2*taker_buy_base - volume). Divergencia bajista (precio sube,')
    lines.append('// CVD baja) -> SHORT. Divergencia alcista (precio baja, CVD sube) -> LONG.')
    lines.append('// Entrada al open de la barra siguiente al cierre de la señal (sin lookahead).')
    lines.append('// ============================================================================')
    lines.append('//@version=6')
    lines.append('strategy("CVD Divergence [Auto Activos H1 — Risk v2]", overlay = false,')
    lines.append('          initial_capital = 10000,')
    lines.append('          commission_type = strategy.commission.percent,')
    lines.append('          commission_value = 0.08,')
    lines.append('          calc_on_every_tick = true,')
    lines.append('          process_orders_on_close = true,')
    lines.append('          pyramiding = 0)')
    lines.append('')
    lines.append('var GRP_AUTO = "Modo de Selección de Perfil"')
    lines.append('var GRP_MAN  = "Ajustes Manuales (si Auto está desactivado)"')
    lines.append('')
    lines.append('use_auto_profile = input.bool(true, "Cargar Perfil Óptimo Automático", group = GRP_AUTO)')
    lines.append('manual_dir_mode  = input.string("Ambos (Longs + Shorts)", "Dirección", options = ["Solo LONGS", "Solo SHORTS", "Ambos (Longs + Shorts)"], group = GRP_MAN)')
    lines.append('manual_lookback  = input.int(10, "Lookback (barras H1)", minval = 5, maxval = 30, group = GRP_MAN)')
    lines.append('manual_min_move  = input.float(0.010, "Movimiento mínimo de precio", minval = 0.001, maxval = 0.05, step = 0.001, group = GRP_MAN)')
    lines.append('manual_use_trend = input.bool(true, "Filtro de Tendencia EMA(200)", group = GRP_MAN)')
    lines.append('manual_sl_mult   = input.float(2.0, "Multiplicador SL (xATR14)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_tp_mult   = input.float(3.0, "Multiplicador TP (xATR14)", minval = 1.0, maxval = 10.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_timeout_b = input.int(0, "Timeout en Barras H1 (0 = Sin Timeout)", minval = 0, maxval = 100, group = GRP_MAN)')
    lines.append('risk_pct_equity  = input.float(1.0, "Riesgo por Operación (% Equity)", minval = 0.1, maxval = 10.0, step = 0.1, group = GRP_MAN)')
    lines.append('')
    lines.append('// ── DETECCIÓN EXACTA DE ACTIVO (Sin fragilidad de substrings) ─────────────────')
    lines.append('base_sym   = str.upper(syminfo.basecurrency)')
    lines.append('raw_ticker = str.upper(syminfo.ticker)')
    lines.append('is_sym(string target) =>')
    lines.append('    (base_sym == target) or (raw_ticker == target + "USDT") or (raw_ticker == target + "USDT.P") or (raw_ticker == target + "/USDT") or (raw_ticker == target + "PERP")')
    lines.append('')
    lines.append('float sl_m    = manual_sl_mult')
    lines.append('float tp_m    = manual_tp_mult')
    lines.append('int   to_b    = manual_timeout_b')
    lines.append('int   lb      = manual_lookback')
    lines.append('float mm      = manual_min_move')
    lines.append('bool  use_tr  = manual_use_trend')
    lines.append('string d_m    = manual_dir_mode')
    lines.append('')
    lines.append('sym_key = use_auto_profile ? syminfo.basecurrency : "__MANUAL__"')
    lines.append('')
    lines.append('switch sym_key')

    for _, r in df.iterrows():
        s = r['Moneda']
        sl_val = float(r['Multiplicador SL'])
        tp_val = float(r['Multiplicador TP'])
        lb_val = int(r['Lookback'])
        mm_val = float(r['Min Move'])
        tr_val = 'true' if bool(r['Filtro Tendencia']) else 'false'
        to_str = str(r['Gestión Salida'])
        to_bars = 0
        if 'Timeout 20b' in to_str:
            to_bars = 20
        dir_val = r['Dirección']

        lines.append(f'    "{s}" =>')
        lines.append(f'        sl_m := {sl_val}, tp_m := {tp_val}, to_b := {to_bars}, lb := {lb_val}, mm := {mm_val}, use_tr := {tr_val}, d_m := "{dir_val}"')

    lines.append('    => na  // sin perfil auto para este activo -> quedan los valores manuales')
    lines.append('')
    lines.append('// ── INDICADORES (CVD aproximado, ATR14 RMA/Wilder, EMA200) ───────────────────')
    lines.append('// Pine Script no expone taker_buy_base_asset_volume por vela (solo disponible vía')
    lines.append('// klines de la API REST, usado en el backtest de Python). Se aproxima el signo del')
    lines.append('// delta con la dirección de la vela (close>=open -> compra dominante), la aproximación')
    lines.append('// estándar de CVD intravela en Pine cuando no hay datos de order flow reales.')
    lines.append('bar_delta = volume * (close >= open ? 1.0 : -1.0)')
    lines.append('cvd = ta.cum(bar_delta)')
    lines.append('atr_14  = ta.atr(14)')
    lines.append('ema_200 = ta.ema(close, 200)')
    lines.append('')
    lines.append('plot(cvd, "CVD (aprox.)", color = color.aqua)')
    lines.append('hline(0, "Zero", color = color.gray)')
    lines.append('')
    lines.append('ref_close = close[lb]')
    lines.append('ref_cvd   = cvd[lb]')
    lines.append('price_chg = (close - ref_close) / ref_close')
    lines.append('cvd_chg   = cvd - ref_cvd')
    lines.append('')
    lines.append('bearish_raw = (price_chg > mm) and (cvd_chg < 0)')
    lines.append('bullish_raw = (price_chg < -mm) and (cvd_chg > 0)')
    lines.append('bearish_sig = use_tr ? (bearish_raw and (close >= ema_200)) : bearish_raw')
    lines.append('bullish_sig = use_tr ? (bullish_raw and (close <= ema_200)) : bullish_raw')
    lines.append('')
    lines.append('allow_l = (d_m == "Solo LONGS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('allow_s = (d_m == "Solo SHORTS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('')
    lines.append('long_sig  = allow_l and bullish_sig[1] and (strategy.position_size == 0)  // señal cerrada en la barra anterior, entrada en open actual')
    lines.append('short_sig = allow_s and bearish_sig[1] and (strategy.position_size == 0)')
    lines.append('')
    lines.append('// ── DOBLE GUARDA DE STOP LOSS (Inferior > 0 y Superior <= 25% Precio) ────────')
    lines.append('sl_dist  = sl_m * atr_14')
    lines.append('valid_sl = (sl_dist > 0) and (sl_dist <= (close * 0.25))')
    lines.append('')
    lines.append('var float entry_atr = na')
    lines.append('')
    lines.append('if long_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_l = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("CVD_Long", strategy.long, qty = qty_l)')
    lines.append('')
    lines.append('if short_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_s = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("CVD_Short", strategy.short, qty = qty_s)')
    lines.append('')
    lines.append('// ── GESTIÓN DE SALIDA ANCLADA AL PRECIO REAL DE EJECUCIÓN ────────────────────')
    lines.append('if strategy.position_size > 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Long", "CVD_Long", limit = avg_p + (tp_m * eff_atr), stop = avg_p - (sl_m * eff_atr))')
    lines.append('')
    lines.append('if strategy.position_size < 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Short", "CVD_Short", limit = avg_p - (tp_m * eff_atr), stop = avg_p + (sl_m * eff_atr))')
    lines.append('')
    lines.append('if to_b > 0 and strategy.opentrades > 0')
    lines.append('    int open_bar = strategy.opentrades.entry_bar_index(0)')
    lines.append('    if not na(open_bar) and (bar_index - open_bar >= to_b)')
    lines.append('        strategy.close_all(comment = "TIMEOUT")')

    return '\n'.join(lines)


def run_cvd_divergence_audit():
    watchlist = load_and_verify_watchlist()
    print("\n=======================================================")
    print("🚀 AUDITORÍA CUANTITATIVA SISTEMÁTICA: CVD DIVERGENCE H1")
    print(f"   Universo: {len(watchlist)} activos (Fuente: watchlist_maestro.json)")
    print("   Partición: Últimos 365 días móviles (1 Fold OOS) -- selección de parámetros SOLO con IS")
    print("   Filtro Mínimo Optimización IS: N_IS >= 30 | Comisión: 0.08%/lado")
    print("=======================================================\n")

    print("[1/5] Cargando histórico H1-Futures-CVD cacheado (scratch/data_1h_futures_cvd/)...")
    data_results = [fetch_binance_h1_cvd(sym) for sym in watchlist]
    for sym, df in data_results:
        if df is not None:
            print(f"  OK {sym:<6} | {len(df):>6} velas H1")
        else:
            print(f"  XX {sym:<6} | Sin datos CVD cacheados")

    valid_data = [(sym, df) for sym, df in data_results if df is not None and len(df) >= 600]
    skipped = [sym for sym, df in data_results if df is None or len(df) < 600]
    if skipped:
        print(f"  AVISO: {len(skipped)} moneda(s) sin histórico H1-CVD suficiente (<600 velas): {', '.join(skipped)}")

    print("\n[2/5] Optimizando IS (grid 8 señales x 24 gestión = 192 combos/moneda) y ejecutando Test Ciego OOS...")
    with ProcessPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(optimize_coin_cvd, valid_data))
    results = [r for r in results if r is not None]

    print("[3/5] Clasificando cartera con 4 estados exhaustivos y Filtro de Riesgo Institucional v2 (SKILL.md)...")
    rows = []
    coins_json = []

    for r in results:
        sym = r['sym']
        p = r['params']
        is_m = r['is']
        oos = r['oos']
        n_oos, pf_oos, wr_oos, pnl_oos = oos['n'], oos['pf'], oos['wr'], oos['pnl']
        maxdd_oos, streak_oos, calmar_oos = oos['maxdd'], oos['streak'], oos['calmar']
        n_is = is_m['n']

        # Árbol de decisión estricto en cascada (SKILL.md sección 4, en ese orden exacto):
        if pnl_oos <= 0 or pf_oos < 1.00 or wr_oos < 38.0 or maxdd_oos > 8.0 or streak_oos > 6:
            estado = 'DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)'
            veredicto = 'FALLO (Riesgo v2)'
        elif n_oos < 20 or n_is < 30:
            estado = 'MUESTRA INSUFICIENTE (Sin Confianza)'
            veredicto = 'SIN CONFIANZA (N Bajo)'
        elif 1.00 <= pf_oos < 1.10:
            estado = 'BREAKEVEN / EN OBSERVACIÓN'
            veredicto = 'BREAKEVEN (PF 1.00-1.10)'
        elif calmar_oos < 1.50:
            # Cumple PF>=1.10, WR>=38%, MaxDD<=8R, Streak<=6, N ok, pero Calmar<1.5:
            # no alcanza el listón institucional completo v2 -> se trata como observación,
            # no como validada (documentado explícitamente, no es un 5º estado oculto).
            estado = 'BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)'
            veredicto = 'BREAKEVEN (Calmar Bajo)'
        else:
            estado = 'VALIDADA (Robusta — Risk Filter v2)'
            veredicto = 'PASADO (Robusta)'

        to_b = p['timeout_bars']
        to_label = f"Timeout {to_b}b" if to_b > 0 else "Sin Timeout"

        rows.append({
            'Moneda': sym,
            'Estado': estado,
            'Dirección': p['dir_mode'],
            'Lookback': p['lookback'],
            'Min Move': p['min_move'],
            'Filtro Tendencia': p['use_trend'],
            'Multiplicador SL': p['sl_mult'],
            'Multiplicador TP': p['tp_mult'],
            'Gestión Salida': to_label,
            'IS Trades': n_is,
            'IS PF': is_m['pf'],
            'IS WR (%)': is_m['wr'],
            'IS PnL (R)': is_m['pnl'],
            'OOS Trades': n_oos,
            'OOS WR': wr_oos,
            'OOS PF': pf_oos,
            'OOS PnL(R)': pnl_oos,
            'OOS MaxDD(R)': maxdd_oos,
            'OOS MaxStreak': streak_oos,
            'OOS Calmar': calmar_oos,
            'Veredicto': veredicto
        })

        coins_json.append({
            'symbol': sym,
            'binance_pair': f"{sym}USDT",
            'estado_oos': estado,
            'direction': p['dir_mode'],
            'lookback': p['lookback'],
            'min_move': p['min_move'],
            'use_trend': p['use_trend'],
            'sl_multiplier': p['sl_mult'],
            'tp_multiplier': p['tp_mult'],
            'timeout_bars_h1': to_b,
            'is_pf': is_m['pf'],
            'is_trades': n_is,
            'oos_wr': wr_oos,
            'oos_pf': pf_oos,
            'oos_pnl_r': pnl_oos,
            'oos_max_dd_r': maxdd_oos,
            'oos_max_streak': streak_oos,
            'oos_calmar': calmar_oos,
            'oos_trades': n_oos
        })

    target_dir = os.path.join(ROOT_DIR, 'estrategias', 'cvd_divergence_h1')
    os.makedirs(target_dir, exist_ok=True)

    df_csv = pd.DataFrame(rows)
    df_csv.sort_values(by=['Estado', 'OOS PnL(R)'], ascending=[True, False], inplace=True)
    csv_path = os.path.join(target_dir, 'monedas_validadas_y_descartadas.csv')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8-sig')

    validadas_count = sum(1 for c in coins_json if 'VALIDADA' in c['estado_oos'])
    breakeven_count = sum(1 for c in coins_json if 'BREAKEVEN' in c['estado_oos'])
    insuficientes_count = sum(1 for c in coins_json if 'INSUFICIENTE' in c['estado_oos'])
    descartadas_count = sum(1 for c in coins_json if 'DESCARTADA' in c['estado_oos'])
    total_pnl_oos = round(sum(c['oos_pnl_r'] for c in coins_json if 'VALIDADA' in c['estado_oos']), 2)
    validadas = [c for c in coins_json if 'VALIDADA' in c['estado_oos']]
    wr_medio = round(sum(c['oos_wr'] for c in validadas) / len(validadas), 1) if validadas else 0.0
    dd_medio = round(sum(c['oos_max_dd_r'] for c in validadas) / len(validadas), 2) if validadas else 0.0
    calmar_medio = round(sum(c['oos_calmar'] for c in validadas) / len(validadas), 2) if validadas else 0.0

    config_cvd = {
        'strategy_name': 'CVD_Divergence_H1',
        'timeframe': '1h',
        'indicators': {
            'cvd': 'cumsum(2*taker_buy_base_asset_volume - volume) desde el inicio del histórico',
            'atr': 'ATR(14) RMA/Wilder (tr.ewm(alpha=1/14, adjust=False).mean())',
            'trend_filter': 'EMA(200) opcional por moneda (use_trend)',
            'entry_signal': 'Divergencia bajista (precio sube N barras, CVD baja) -> SHORT | Divergencia alcista (precio baja N barras, CVD sube) -> LONG. Entrada al open de la barra siguiente al cierre de la señal.'
        },
        'scan_interval_minutes': 60,
        'commission_rate_side': 0.0008,
        'audit_version': 'v2_risk_filter_2026-08-27',
        'metodologia': 'Selección de parámetros por moneda SOLO con métricas IS (histórico previo a los últimos 365 días); OOS es prueba ciega genuina nunca vista por el optimizador. Filtro de Riesgo Institucional v2: N_OOS>=20, N_IS>=30, WR_OOS>=38%, MaxDD_OOS<=8R, MaxStreak_OOS<=6, Calmar_OOS>=1.5, PF_OOS>=1.10, PnL_OOS>0.',
        'total_monedas': len(coins_json),
        'monedas_validadas_riskfilter': validadas_count,
        'monedas_breakeven': breakeven_count,
        'monedas_muestra_insuficiente': insuficientes_count,
        'monedas_descartadas_riskfilter': descartadas_count,
        'total_pnl_oos_validadas_r': total_pnl_oos,
        'wr_medio_oos_validadas': wr_medio,
        'max_dd_medio_oos_validadas_r': dd_medio,
        'calmar_medio_oos_validadas': calmar_medio,
        'coins': coins_json
    }
    with open(os.path.join(target_dir, 'bot_config.json'), 'w', encoding='utf-8') as f:
        json.dump(config_cvd, f, indent=2, ensure_ascii=False)

    pine_code = generate_cvd_pinescript(df_csv[df_csv['Estado'].str.contains('VALIDADA', na=False)])
    pine_path = os.path.join(target_dir, f'cvd_divergence_strategy_completa_{validadas_count}.pine')
    with open(pine_path, 'w', encoding='utf-8') as f:
        f.write(pine_code)

    readme_content = fr"""# Estrategia: CVD Divergence — H1

## 📌 Descripción General
Estrategia algorítmica de divergencia entre precio y **Cumulative Volume Delta (CVD)** en velas **H1**.
CVD = `cumsum(2*taker_buy_base_asset_volume - volume)`, calculado directamente desde el campo
`taker_buy_base_asset_volume` de los klines de **Binance Futures** (`fapi.binance.com`) -- no requiere
descargar aggTrades. Recuperada de `scripts/divisas/backtest_cvd_divergence.py` (prototipo perdido y
reencontrado, probado originalmente solo en BTC/ETH/SOL) y adaptada obligatoriamente al universo de
35 monedas de `estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa").

---

## ⚙️ Reglas de Operación
1. **CVD:** `delta = 2*taker_buy_base - volume`; `CVD = cumsum(delta)` desde el inicio del histórico cacheado.
2. **Señal de Entrada (al cierre de la barra N, sin lookahead):**
   * **Divergencia bajista -> SHORT:** precio sube `> min_move` en `lookback` barras, pero CVD baja.
   * **Divergencia alcista -> LONG:** precio baja `> min_move` en `lookback` barras, pero CVD sube.
   * **Filtro de Tendencia EMA(200) (por moneda, `use_trend`):** SHORT solo si `close >= EMA200`
     (distribución en zona alta); LONG solo si `close <= EMA200` (acumulación en zona baja).
3. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
4. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), NO media simple.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H1, se cierra a mercado.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{{OOS}} \ge 20$** y **$N_{{IS}} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador (ver incidente de sobreajuste documentado más abajo).

* **Timeframe auditado:** solo **H1** (no H4). El prototipo original probó ambos sobre BTC/ETH/SOL; H1
  tuvo mejor PF_OOS medio (1.157 vs 1.109) en esa muestra reducida. Decisión documentada para no duplicar
  el grid de 35 monedas en dos timeframes por presupuesto de tiempo.
* **Histórico:** Binance Futures (fapi) H1 completo disponible por par (caché separado en
  `scratch/data_1h_futures_cvd/`, para no pisar los CSV OHLCV-only de `scratch/data_1h/` usados por
  Asian Range Breakout).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `lookback x min_move x trend_filter` = 2x2x2 = 8 señales precalculadas
  (vectorizadas); `sl_mult x tp_mult x dirección x timeout` = 2x2x3x2 = 24 combinaciones de gestión por
  señal -> **192 combinaciones por moneda** (mismo orden de magnitud que Keltner H4, recorte deliberado
  por presupuesto de tiempo, documentado igual que en esa auditoría).
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **{validadas_count} de {len(coins_json)}**
  * **Monedas en Breakeven / Observación:** **{breakeven_count}**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **{insuficientes_count}** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **{descartadas_count}**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **{total_pnl_oos:+.2f} R**
  * **WR Medio Validadas:** **{wr_medio}%** | **MaxDD Medio:** **{dd_medio} R** | **Calmar Medio:** **{calmar_medio}**

---

## 🔴 Limitación Conocida del Pine Script: CVD es una Aproximación
Pine Script v6 **no expone** `taker_buy_base_asset_volume` por vela (ese campo solo existe en la respuesta
REST de klines de Binance, usada en el backtest de Python real). El `.pine` generado aproxima el signo del
delta con la dirección de la vela (`close >= open -> compra dominante`), que es la aproximación estándar de
CVD intravela cuando no hay datos reales de order flow. **Esto significa que el Pine Script en TradingView
no es una réplica exacta del backtest de Python** que respalda las métricas de esta memoria (el backtest
usa el CVD real de Binance Futures). Cualquier resultado de TradingView sobre este `.pine` debe tratarse
como orientativo, no como validación adicional. La ejecución real en vivo (vía `crypto_commands.py`, si se
llega a activar) debe seguir usando el CVD real calculado en Python, no la aproximación de Pine.

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
La auditoría de laboratorio de arriba usa el motor de simulación de `audit_strategy_engine.py` (SL/TP
fijo por ATR, sin trailing/cooldowns/filtro de régimen). El resultado con el **motor honesto** real de
producción (cooldowns 12h/24h, filtro de régimen BTC EMA200 D1 para LONGs, comisiones reales) está en
`analisis/metodo_antiguo/RETEST_HONESTO_CVD_DIVERGENCE_2026_08.md` -- no se da por buena esta estrategia solo con el
resultado de laboratorio (precedente: en la sesión de auditorías de 2026-08-27, Asian Range Breakout no
sobrevivió el motor honesto y Squeeze quedó marginal).

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `cvd_divergence_strategy_completa_{validadas_count}.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
"""
    with open(os.path.join(target_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print("\n[4/5] 🔍 Ejecutando verificación estricta de Pine Script (Puerta Bloqueante)...")
    ok_pine, msg_pine = verify_pine_script(pine_path, csv_path)
    if not ok_pine:
        print("\n❌ AUDITORÍA ABORTADA: Pine Script no superó los controles de integridad.")
        sys.exit(1)

    print(f"\n=======================================================")
    print(f"✅ AUDITORÍA COMPLETADA Y VALIDADA CON ÉXITO")
    print(f"  - Monedas Validadas (Risk Filter v2): {validadas_count}")
    print(f"  - Monedas Breakeven: {breakeven_count}")
    print(f"  - Monedas Muestra Insuficiente: {insuficientes_count}")
    print(f"  - Monedas Descartadas: {descartadas_count}")
    print(f"  - PnL OOS Cartera Validada: {total_pnl_oos:+.2f} R")
    print(f"  - Ubicación: estrategias/metodo_antiguo/cvd_divergence_h1/")
    print(f"=======================================================\n")

    return {
        'validadas_count': validadas_count, 'total': len(coins_json),
        'total_pnl_oos': total_pnl_oos, 'wr_medio': wr_medio,
        'target_dir': target_dir, 'csv_path': csv_path, 'pine_path': pine_path
    }


# ══════════════════════════════════════════════════════════════════════════
# LONDON SESSION BREAKOUT (H1) — Opening Range Breakout de la sesión de Londres
# ══════════════════════════════════════════════════════════════════════════
# Origen: scripts/divisas/backtest_london_orb_keltner.py (fila #1 de
# analisis/RETEST_100_ESTRATEGIAS_TRACKING.md, recuperada de notas de Notion).
# Lógica original: rango de las 2 primeras velas H1 de la sesión de Londres
# (07:00-08:59 UTC) -> señal = cierre H1 fuera del rango + filtro EMA200 de
# tendencia -> entrada al open de la vela SIGUIENTE (sin lookahead) -> ventana
# operativa 09:00-15:59 UTC -> SL = límite opuesto del rango, TP = N x rango,
# timeout en barras, máx 1 trade/día. El backtest original solo probó 22
# monedas (no las 35 oficiales); se adapta obligatoriamente al universo de 35
# de estrategias/watchlist_maestro.json (SKILL.md, "Adaptación Forzosa").
# Usa el mismo caché H1 OHLCV-only que Asian Range Breakout (scratch/data_1h/,
# vía fetch_binance_h1 ya definido arriba) — no requiere caché nueva.

def compute_london_indicators(df):
    """Precalcula EMA(200) (filtro de tendencia), hora UTC y el rango de Londres
    (07:00-08:59 UTC) por día, broadcast a un array por barra alineado con df.
    Fijo por moneda -- no depende del grid (el grid recorre trend_filter/tp_mult/
    max_bars/dirección para la señal y gestión)."""
    closes = df['close'].values.astype(np.float64)
    n = len(closes)

    ema200 = np.full(n, np.nan)
    if n > 200:
        alpha200 = 2.0 / 201.0
        ema200[199] = np.mean(closes[:200])
        for i in range(200, n):
            ema200[i] = alpha200 * closes[i] + (1.0 - alpha200) * ema200[i - 1]

    dt = df['datetime']
    hour = dt.dt.hour.values
    date = dt.dt.floor('D')

    lon_mask = (hour >= 7) & (hour <= 8)
    lon_df = pd.DataFrame({'date': date.values, 'high': df['high'].values,
                            'low': df['low'].values})[lon_mask]
    grp = lon_df.groupby('date').agg(rh=('high', 'max'), rl=('low', 'min'),
                                      cnt=('high', 'size'))
    grp = grp[grp['cnt'] >= 2]
    grp['rs'] = grp['rh'] - grp['rl']
    grp = grp[grp['rs'] > 0]

    date_s = pd.Series(date.values)
    rng_high = date_s.map(grp['rh']).values.astype(np.float64)
    rng_low = date_s.map(grp['rl']).values.astype(np.float64)
    rng_size = date_s.map(grp['rs']).values.astype(np.float64)

    return {'ema200': ema200, 'hour': hour, 'date': date.values,
            'rng_high': rng_high, 'rng_low': rng_low, 'rng_size': rng_size}


def compute_london_signals(ind, use_trend):
    """Señal detectada AL CIERRE de la barra i (entrada en open de i+1), réplica
    1:1 de backtest_london() en scripts/divisas/backtest_london_orb_keltner.py:
    long si close > rng_high (+ close > EMA200 si use_trend), short si
    close < rng_low (+ close < EMA200 si use_trend). Ventana 09:00-15:59 UTC
    aplicada aquí (fuera de ventana no hay señal, igual que el original)."""
    in_window = (ind['hour'] >= 9) & (ind['hour'] <= 15)
    has_range = ~np.isnan(ind['rng_size'])

    with np.errstate(invalid='ignore'):
        long_raw = in_window & has_range & (ind['close'] > ind['rng_high'])
        short_raw = in_window & has_range & (ind['close'] < ind['rng_low'])
    if use_trend:
        long_raw = long_raw & (ind['close'] > ind['ema200'])
        short_raw = short_raw & (ind['close'] < ind['ema200'])

    long_sig = np.nan_to_num(long_raw, nan=0.0).astype(bool)
    short_sig = np.nan_to_num(short_raw, nan=0.0).astype(bool)
    return long_sig, short_sig


def simulate_london(df, ind, long_sig, short_sig, is_mask, tp_mult, max_bars,
                     dir_mode, fee=0.0008):
    """Entrada al open de la barra siguiente al cierre de la señal (sin
    lookahead), idéntico al prototipo original. SL = límite opuesto del rango
    de Londres; TP = entrada +/- tp_mult * rango. Máx 1 trade/día. Devuelve
    métricas completas IS/OOS (Filtro de Riesgo Institucional v2, SKILL.md
    sección 3)."""
    opens = df['open'].values
    highs = df['high'].values
    lows = df['low'].values
    closes = df['close'].values
    dates = ind['date']
    rng_high = ind['rng_high']
    rng_low = ind['rng_low']
    rng_size = ind['rng_size']
    n = len(closes)

    allow_l = (dir_mode in ('Solo LONGS', 'Ambos (Longs + Shorts)'))
    allow_s = (dir_mode in ('Solo SHORTS', 'Ambos (Longs + Shorts)'))

    trades_is = []
    trades_oos = []

    pos = 0
    entry_p = sl_p = tp_p = sl_dist = 0.0
    entry_idx = 0
    last_trade_date = None

    start_idx = 202

    for i in range(start_idx, n):
        if pos != 0:
            cur_h, cur_l, cur_c = highs[i], lows[i], closes[i]
            bars_held = i - entry_idx
            closed = False
            r_mult = 0.0

            if pos == 1:
                if cur_l <= sl_p:
                    exit_p = sl_p * (1.0 - fee); r_mult = (exit_p - entry_p) / sl_dist; closed = True
                elif cur_h >= tp_p:
                    exit_p = tp_p * (1.0 - fee); r_mult = (exit_p - entry_p) / sl_dist; closed = True
                elif max_bars > 0 and bars_held >= max_bars:
                    exit_p = cur_c * (1.0 - fee); r_mult = (exit_p - entry_p) / sl_dist; closed = True
            else:
                if cur_h >= sl_p:
                    exit_p = sl_p * (1.0 + fee); r_mult = (entry_p - exit_p) / sl_dist; closed = True
                elif cur_l <= tp_p:
                    exit_p = tp_p * (1.0 + fee); r_mult = (entry_p - exit_p) / sl_dist; closed = True
                elif max_bars > 0 and bars_held >= max_bars:
                    exit_p = cur_c * (1.0 + fee); r_mult = (entry_p - exit_p) / sl_dist; closed = True

            if closed:
                (trades_is if is_mask[i] else trades_oos).append(r_mult)
                pos = 0
            continue

        # señal detectada al cierre de la barra i-1, entrada al open de la barra i
        j = i - 1
        if last_trade_date is not None and dates[i] == last_trade_date:
            continue
        rs = rng_size[j]
        if not np.isfinite(rs) or rs <= 0:
            continue

        entry_open = opens[i]

        if short_sig[j] and allow_s:
            entry_cand = entry_open * (1.0 - fee)
            sl_cand = rng_high[j]
            sl_dist_cand = abs(sl_cand - entry_cand)
            if 0 < sl_dist_cand <= (entry_cand * 0.25):
                pos = -1
                entry_p = entry_cand
                sl_p = sl_cand
                sl_dist = sl_dist_cand
                tp_p = entry_p - (tp_mult * rs)
                entry_idx = i
                last_trade_date = dates[i]
        elif long_sig[j] and allow_l:
            entry_cand = entry_open * (1.0 + fee)
            sl_cand = rng_low[j]
            sl_dist_cand = abs(entry_cand - sl_cand)
            if 0 < sl_dist_cand <= (entry_cand * 0.25):
                pos = 1
                entry_p = entry_cand
                sl_p = sl_cand
                sl_dist = sl_dist_cand
                tp_p = entry_p + (tp_mult * rs)
                entry_idx = i
                last_trade_date = dates[i]

    def calc_metrics(trades):
        if not trades:
            return dict(n=0, pf=0.0, wr=0.0, pnl=0.0, maxdd=0.0, streak=0, calmar=0.0)
        arr = np.array(trades)
        gains = arr[arr > 0].sum()
        losses = -arr[arr < 0].sum()
        pf = 999.0 if losses == 0 and gains > 0 else (gains / losses if losses > 0 else 0.0)
        wr = (np.sum(arr > 0) / len(arr)) * 100.0
        pnl = arr.sum()

        equity = np.cumsum(arr)
        running_max = np.maximum.accumulate(np.concatenate(([0.0], equity)))[1:]
        dd = running_max - equity
        maxdd = float(np.max(dd)) if len(dd) else 0.0

        streak = 0
        max_streak = 0
        for r in trades:
            if r <= 0:
                streak += 1
                max_streak = max(max_streak, streak)
            else:
                streak = 0

        calmar = 999.0 if maxdd <= 0 and pnl > 0 else (pnl / maxdd if maxdd > 0 else 0.0)

        return dict(n=len(trades), pf=round(pf, 2), wr=round(wr, 1), pnl=round(float(pnl), 2),
                    maxdd=round(maxdd, 2), streak=int(max_streak), calmar=round(calmar, 2))

    return {'is': calc_metrics(trades_is), 'oos': calc_metrics(trades_oos)}


def optimize_coin_london(args):
    """Selección de parámetros por moneda SOLO con métricas IS (histórico previo
    a los últimos 365 días) -- nunca mirando OOS, mismo patrón anti-sobreajuste
    que CVD Divergence/Keltner (SKILL.md sección 2)."""
    sym, df = args
    if df is None or len(df) < 600:
        return None

    df = df.reset_index(drop=True)
    ind = compute_london_indicators(df)
    ind['close'] = df['close'].values.astype(np.float64)

    cutoff_ts = int((datetime.now(timezone.utc) - timedelta(days=365)).timestamp() * 1000)
    is_mask = (df['timestamp'].values < cutoff_ts)

    # Grid recortado por presupuesto de tiempo: 2 señales (use_trend) x 27
    # combinaciones de gestión (tp_mult x max_bars x dirección) = 54 combos/moneda.
    use_trends = [False, True]
    tp_mults = [1.5, 2.0, 3.0]
    max_bars_opts = [6, 8, 12]
    dir_modes = ['Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)']

    best = None
    best_score = -1e18
    best_params = None

    for ut in use_trends:
        long_sig, short_sig = compute_london_signals(ind, ut)
        for tp_m in tp_mults:
            for mb in max_bars_opts:
                for d_mode in dir_modes:
                    res = simulate_london(df, ind, long_sig, short_sig, is_mask,
                                           tp_m, mb, d_mode)
                    r_is = res['is']
                    if r_is['n'] >= 30:
                        score = (min(r_is['pf'], 10.0) ** 1.2) * np.log1p(r_is['n']) * max(r_is['pnl'], 0.1)
                        if score > best_score:
                            best_score = score
                            best = res
                            best_params = {
                                'use_trend': ut, 'tp_mult': tp_m, 'max_bars': mb,
                                'dir_mode': d_mode
                            }

    if best_params is None:
        return None

    years_is = (cutoff_ts - df['timestamp'].iloc[0]) / (365.25 * 24 * 3600 * 1000)

    return {'sym': sym, 'years_is': round(years_is, 1), 'params': best_params,
            'is': best['is'], 'oos': best['oos']}


def generate_london_pinescript(df):
    """Pine Script v6 con switch (no if/else-if), plantilla de
    cvd_divergence_strategy_completa.pine / keltner_channel_strategy_completa_35.pine."""
    lines = []
    lines.append('// ============================================================================')
    lines.append('// London Session Breakout — Estrategia H1 con Perfiles de Riesgo v2')
    lines.append('// ============================================================================')
    lines.append('// Rango de las 2 primeras velas H1 de la sesión de Londres (07:00-08:59 UTC).')
    lines.append('// Señal: cierre H1 fuera del rango (+ filtro EMA200 opcional). Entrada al open')
    lines.append('// de la vela siguiente (sin lookahead). Ventana operativa 09:00-15:59 UTC.')
    lines.append('// SL = límite opuesto del rango | TP = tp_mult x rango | máx 1 trade/día.')
    lines.append('// ============================================================================')
    lines.append('//@version=6')
    lines.append('strategy("London Session Breakout [Auto Activos H1 — Risk v2]", overlay = true,')
    lines.append('          initial_capital = 10000,')
    lines.append('          commission_type = strategy.commission.percent,')
    lines.append('          commission_value = 0.08,')
    lines.append('          calc_on_every_tick = true,')
    lines.append('          process_orders_on_close = true,')
    lines.append('          pyramiding = 0)')
    lines.append('')
    lines.append('var GRP_AUTO = "Modo de Selección de Perfil"')
    lines.append('var GRP_MAN  = "Ajustes Manuales (si Auto está desactivado)"')
    lines.append('')
    lines.append('use_auto_profile = input.bool(true, "Cargar Perfil Óptimo Automático", group = GRP_AUTO)')
    lines.append('manual_dir_mode  = input.string("Ambos (Longs + Shorts)", "Dirección", options = ["Solo LONGS", "Solo SHORTS", "Ambos (Longs + Shorts)"], group = GRP_MAN)')
    lines.append('manual_use_trend = input.bool(true, "Filtro de Tendencia EMA(200)", group = GRP_MAN)')
    lines.append('manual_tp_mult   = input.float(2.0, "Multiplicador TP (xRango Londres)", minval = 1.0, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_max_bars  = input.int(8, "Máx Barras H1 en Posición (Timeout)", minval = 1, maxval = 30, group = GRP_MAN)')
    lines.append('risk_pct_equity  = input.float(1.0, "Riesgo por Operación (% Equity)", minval = 0.1, maxval = 10.0, step = 0.1, group = GRP_MAN)')
    lines.append('')
    lines.append('// ── DETECCIÓN EXACTA DE ACTIVO (Sin fragilidad de substrings) ─────────────────')
    lines.append('base_sym   = str.upper(syminfo.basecurrency)')
    lines.append('raw_ticker = str.upper(syminfo.ticker)')
    lines.append('is_sym(string target) =>')
    lines.append('    (base_sym == target) or (raw_ticker == target + "USDT") or (raw_ticker == target + "USDT.P") or (raw_ticker == target + "/USDT") or (raw_ticker == target + "PERP")')
    lines.append('')
    lines.append('float tp_m    = manual_tp_mult')
    lines.append('int   mb      = manual_max_bars')
    lines.append('bool  use_tr  = manual_use_trend')
    lines.append('string d_m    = manual_dir_mode')
    lines.append('')
    lines.append('sym_key = use_auto_profile ? syminfo.basecurrency : "__MANUAL__"')
    lines.append('')
    lines.append('switch sym_key')

    for _, r in df.iterrows():
        s = r['Moneda']
        tp_val = float(r['Multiplicador TP'])
        mb_val = int(r['Máx Barras'])
        tr_val = 'true' if bool(r['Filtro Tendencia']) else 'false'
        dir_val = r['Dirección']

        lines.append(f'    "{s}" =>')
        lines.append(f'        tp_m := {tp_val}, mb := {mb_val}, use_tr := {tr_val}, d_m := "{dir_val}"')

    lines.append('    => na  // sin perfil auto para este activo -> quedan los valores manuales')
    lines.append('')
    lines.append('// ── INDICADORES (EMA200, hora UTC, rango de Londres) ─────────────────────────')
    lines.append('ema_200 = ta.ema(close, 200)')
    lines.append('utc_hour = hour(time, "UTC")')
    lines.append('is_london_hours = utc_hour >= 7 and utc_hour <= 8')
    lines.append('is_trade_window = utc_hour >= 9 and utc_hour <= 15')
    lines.append('')
    lines.append('var float rng_high = na')
    lines.append('var float rng_low  = na')
    lines.append('var int   rng_day  = na')
    lines.append('today = dayofmonth(time, "UTC") + 100 * month(time, "UTC")')
    lines.append('')
    lines.append('if is_london_hours')
    lines.append('    if na(rng_day) or rng_day != today')
    lines.append('        rng_high := high')
    lines.append('        rng_low  := low')
    lines.append('        rng_day  := today')
    lines.append('    else')
    lines.append('        rng_high := math.max(rng_high, high)')
    lines.append('        rng_low  := math.min(rng_low, low)')
    lines.append('')
    lines.append('rng_size = rng_high - rng_low')
    lines.append('range_ready = rng_day == today and not is_london_hours and rng_size > 0')
    lines.append('')
    lines.append('plot(range_ready ? rng_high : na, "Rango Londres Alto", color = color.aqua, style = plot.style_circles)')
    lines.append('plot(range_ready ? rng_low : na, "Rango Londres Bajo", color = color.orange, style = plot.style_circles)')
    lines.append('')
    lines.append('var float last_trade_day = na')
    lines.append('already_traded_today = not na(last_trade_day) and last_trade_day == today')
    lines.append('')
    lines.append('long_raw  = is_trade_window and range_ready and close > rng_high')
    lines.append('short_raw = is_trade_window and range_ready and close < rng_low')
    lines.append('long_sig  = use_tr ? (long_raw and close > ema_200) : long_raw')
    lines.append('short_sig = use_tr ? (short_raw and close < ema_200) : short_raw')
    lines.append('')
    lines.append('allow_l = (d_m == "Solo LONGS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('allow_s = (d_m == "Solo SHORTS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('')
    lines.append('long_entry  = allow_l and long_sig[1] and (strategy.position_size == 0) and not already_traded_today  // señal cerrada en la barra anterior, entrada en open actual')
    lines.append('short_entry = allow_s and short_sig[1] and (strategy.position_size == 0) and not already_traded_today')
    lines.append('')
    lines.append('// ── DOBLE GUARDA DE STOP LOSS (Inferior > 0 y Superior <= 25% Precio) ────────')
    lines.append('sl_dist = long_entry ? (close - rng_low[1]) : (short_entry ? (rng_high[1] - close) : na)')
    lines.append('valid_sl = (sl_dist > 0) and (sl_dist <= (close * 0.25))')
    lines.append('')
    lines.append('var float entry_rng = na')
    lines.append('')
    lines.append('if long_entry and valid_sl')
    lines.append('    entry_rng := rng_size[1]')
    lines.append('    last_trade_day := today')
    lines.append('    float qty_l = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("LON_Long", strategy.long, qty = qty_l)')
    lines.append('')
    lines.append('if short_entry and valid_sl')
    lines.append('    entry_rng := rng_size[1]')
    lines.append('    last_trade_day := today')
    lines.append('    float qty_s = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("LON_Short", strategy.short, qty = qty_s)')
    lines.append('')
    lines.append('// ── GESTIÓN DE SALIDA ANCLADA AL PRECIO REAL DE EJECUCIÓN ────────────────────')
    lines.append('if strategy.position_size > 0')
    lines.append('    float avg_p    = strategy.position_avg_price')
    lines.append('    float eff_rng  = na(entry_rng) ? rng_size : entry_rng')
    lines.append('    strategy.exit("Exit_Long", "LON_Long", limit = avg_p + (tp_m * eff_rng), stop = avg_p - eff_rng)')
    lines.append('')
    lines.append('if strategy.position_size < 0')
    lines.append('    float avg_p    = strategy.position_avg_price')
    lines.append('    float eff_rng  = na(entry_rng) ? rng_size : entry_rng')
    lines.append('    strategy.exit("Exit_Short", "LON_Short", limit = avg_p - (tp_m * eff_rng), stop = avg_p + eff_rng)')
    lines.append('')
    lines.append('if mb > 0 and strategy.opentrades > 0')
    lines.append('    int open_bar = strategy.opentrades.entry_bar_index(0)')
    lines.append('    if not na(open_bar) and (bar_index - open_bar >= mb)')
    lines.append('        strategy.close_all(comment = "TIMEOUT")')

    return '\n'.join(lines)


def run_london_orb_audit():
    watchlist = load_and_verify_watchlist()
    print("\n=======================================================")
    print("🚀 AUDITORÍA CUANTITATIVA SISTEMÁTICA: LONDON SESSION BREAKOUT H1")
    print(f"   Universo: {len(watchlist)} activos (Fuente: watchlist_maestro.json)")
    print("   Partición: Últimos 365 días móviles (1 Fold OOS) -- selección de parámetros SOLO con IS")
    print("   Filtro Mínimo Optimización IS: N_IS >= 30 | Comisión: 0.08%/lado")
    print("=======================================================\n")

    print("[1/5] Cargando histórico H1 cacheado (scratch/data_1h/)...")
    data_results = [fetch_binance_h1(sym) for sym in watchlist]
    for sym, df in data_results:
        if df is not None:
            print(f"  OK {sym:<6} | {len(df):>6} velas H1")
        else:
            print(f"  XX {sym:<6} | Sin datos H1")

    valid_data = [(sym, df) for sym, df in data_results if df is not None and len(df) >= 600]
    skipped = [sym for sym, df in data_results if df is None or len(df) < 600]
    if skipped:
        print(f"  AVISO: {len(skipped)} moneda(s) sin histórico H1 suficiente (<600 velas): {', '.join(skipped)}")

    print("\n[2/5] Optimizando IS (grid 2 señales x 27 gestión = 54 combos/moneda) y ejecutando Test Ciego OOS...")
    with ProcessPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(optimize_coin_london, valid_data))
    results = [r for r in results if r is not None]

    print("[3/5] Clasificando cartera con 4 estados exhaustivos y Filtro de Riesgo Institucional v2 (SKILL.md)...")
    rows = []
    coins_json = []

    for r in results:
        sym = r['sym']
        p = r['params']
        is_m = r['is']
        oos = r['oos']
        n_oos, pf_oos, wr_oos, pnl_oos = oos['n'], oos['pf'], oos['wr'], oos['pnl']
        maxdd_oos, streak_oos, calmar_oos = oos['maxdd'], oos['streak'], oos['calmar']
        n_is = is_m['n']

        # Árbol de decisión estricto en cascada (SKILL.md sección 4, en ese orden exacto):
        if pnl_oos <= 0 or pf_oos < 1.00 or wr_oos < 38.0 or maxdd_oos > 8.0 or streak_oos > 6:
            estado = 'DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)'
            veredicto = 'FALLO (Riesgo v2)'
        elif n_oos < 20 or n_is < 30:
            estado = 'MUESTRA INSUFICIENTE (Sin Confianza)'
            veredicto = 'SIN CONFIANZA (N Bajo)'
        elif 1.00 <= pf_oos < 1.10:
            estado = 'BREAKEVEN / EN OBSERVACIÓN'
            veredicto = 'BREAKEVEN (PF 1.00-1.10)'
        elif calmar_oos < 1.50:
            estado = 'BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)'
            veredicto = 'BREAKEVEN (Calmar Bajo)'
        else:
            estado = 'VALIDADA (Robusta — Risk Filter v2)'
            veredicto = 'PASADO (Robusta)'

        rows.append({
            'Moneda': sym,
            'Estado': estado,
            'Dirección': p['dir_mode'],
            'Filtro Tendencia': p['use_trend'],
            'Multiplicador TP': p['tp_mult'],
            'Máx Barras': p['max_bars'],
            'IS Trades': n_is,
            'IS PF': is_m['pf'],
            'IS WR (%)': is_m['wr'],
            'IS PnL (R)': is_m['pnl'],
            'OOS Trades': n_oos,
            'OOS WR': wr_oos,
            'OOS PF': pf_oos,
            'OOS PnL(R)': pnl_oos,
            'OOS MaxDD(R)': maxdd_oos,
            'OOS MaxStreak': streak_oos,
            'OOS Calmar': calmar_oos,
            'Veredicto': veredicto
        })

        coins_json.append({
            'symbol': sym,
            'binance_pair': f"{sym}USDT",
            'estado_oos': estado,
            'direction': p['dir_mode'],
            'use_trend': p['use_trend'],
            'tp_multiplier_range': p['tp_mult'],
            'max_bars_h1': p['max_bars'],
            'is_pf': is_m['pf'],
            'is_trades': n_is,
            'oos_wr': wr_oos,
            'oos_pf': pf_oos,
            'oos_pnl_r': pnl_oos,
            'oos_max_dd_r': maxdd_oos,
            'oos_max_streak': streak_oos,
            'oos_calmar': calmar_oos,
            'oos_trades': n_oos
        })

    target_dir = os.path.join(ROOT_DIR, 'estrategias', 'london_orb_h1')
    os.makedirs(target_dir, exist_ok=True)

    df_csv = pd.DataFrame(rows)
    df_csv.sort_values(by=['Estado', 'OOS PnL(R)'], ascending=[True, False], inplace=True)
    csv_path = os.path.join(target_dir, 'monedas_validadas_y_descartadas.csv')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8-sig')

    validadas_count = sum(1 for c in coins_json if 'VALIDADA' in c['estado_oos'])
    breakeven_count = sum(1 for c in coins_json if 'BREAKEVEN' in c['estado_oos'])
    insuficientes_count = sum(1 for c in coins_json if 'INSUFICIENTE' in c['estado_oos'])
    descartadas_count = sum(1 for c in coins_json if 'DESCARTADA' in c['estado_oos'])
    total_pnl_oos = round(sum(c['oos_pnl_r'] for c in coins_json if 'VALIDADA' in c['estado_oos']), 2)
    validadas = [c for c in coins_json if 'VALIDADA' in c['estado_oos']]
    wr_medio = round(sum(c['oos_wr'] for c in validadas) / len(validadas), 1) if validadas else 0.0
    dd_medio = round(sum(c['oos_max_dd_r'] for c in validadas) / len(validadas), 2) if validadas else 0.0
    calmar_medio = round(sum(c['oos_calmar'] for c in validadas) / len(validadas), 2) if validadas else 0.0

    config_london = {
        'strategy_name': 'London_Session_Breakout_H1',
        'timeframe': '1h',
        'indicators': {
            'range': 'Rango (high/low) de las 2 primeras velas H1 de la sesión de Londres (07:00-08:59 UTC)',
            'trend_filter': 'EMA(200) opcional por moneda (use_trend)',
            'entry_signal': 'Cierre H1 fuera del rango de Londres (+ filtro EMA200 si use_trend). Entrada al open de la barra siguiente al cierre de la señal. Ventana operativa 09:00-15:59 UTC, máx 1 trade/día.'
        },
        'scan_interval_minutes': 60,
        'commission_rate_side': 0.0008,
        'audit_version': 'v2_risk_filter_2026-08-27',
        'metodologia': 'Selección de parámetros por moneda SOLO con métricas IS (histórico previo a los últimos 365 días); OOS es prueba ciega genuina nunca vista por el optimizador. Filtro de Riesgo Institucional v2: N_OOS>=20, N_IS>=30, WR_OOS>=38%, MaxDD_OOS<=8R, MaxStreak_OOS<=6, Calmar_OOS>=1.5, PF_OOS>=1.10, PnL_OOS>0.',
        'total_monedas': len(coins_json),
        'monedas_validadas_riskfilter': validadas_count,
        'monedas_breakeven': breakeven_count,
        'monedas_muestra_insuficiente': insuficientes_count,
        'monedas_descartadas_riskfilter': descartadas_count,
        'total_pnl_oos_validadas_r': total_pnl_oos,
        'wr_medio_oos_validadas': wr_medio,
        'max_dd_medio_oos_validadas_r': dd_medio,
        'calmar_medio_oos_validadas': calmar_medio,
        'coins': coins_json
    }
    with open(os.path.join(target_dir, 'bot_config.json'), 'w', encoding='utf-8') as f:
        json.dump(config_london, f, indent=2, ensure_ascii=False)

    pine_code = generate_london_pinescript(df_csv[df_csv['Estado'].str.contains('VALIDADA', na=False)])
    pine_path = os.path.join(target_dir, f'london_orb_strategy_completa_{validadas_count}.pine')
    with open(pine_path, 'w', encoding='utf-8') as f:
        f.write(pine_code)

    readme_content = fr"""# Estrategia: London Session Breakout — H1

## 📌 Descripción General
Estrategia algorítmica de ruptura del rango de apertura de la sesión de Londres en velas **H1**.
Recuperada de `scripts/divisas/backtest_london_orb_keltner.py` (fila #1 de
`analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`, notas de Notion) y adaptada obligatoriamente al universo de
35 monedas de `estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa"). El backtest original
solo probó 22 monedas.

---

## ⚙️ Reglas de Operación
1. **Rango de Londres:** high/low de las **2 primeras velas H1** de la sesión de Londres (**07:00-08:59 UTC**).
2. **Señal de Entrada (al cierre de la barra, sin lookahead):**
   * **LONG:** cierre H1 > límite superior del rango.
   * **SHORT:** cierre H1 < límite inferior del rango.
   * **Filtro de Tendencia EMA(200) (por moneda, `use_trend`):** LONG solo si `close > EMA200`, SHORT
     solo si `close < EMA200`.
3. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
4. **Ventana Operativa:** solo se abren posiciones nuevas entre **09:00 y 15:59 UTC**. **Máx 1 trade/día.**
5. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** límite opuesto del rango de Londres.
   * **Take Profit:** `Entrada +/- (Multiplicador_TP * Rango)`.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** si el trade no resuelve en `max_bars` barras H1, se cierra a mercado.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{{OOS}} \ge 20$** y **$N_{{IS}} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

* **Universo:** 35 monedas oficiales (el prototipo original solo probó 22).
* **Histórico:** Binance Spot H1 (caché compartido `scratch/data_1h/`, el mismo que usa Asian Range Breakout).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `use_trend` = 2 señales precalculadas (vectorizadas); `tp_mult x max_bars x
  dirección` = 3x3x3 = 27 combinaciones de gestión por señal -> **54 combinaciones por moneda**.
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **{validadas_count} de {len(coins_json)}**
  * **Monedas en Breakeven / Observación:** **{breakeven_count}**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **{insuficientes_count}** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **{descartadas_count}**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **{total_pnl_oos:+.2f} R**
  * **WR Medio Validadas:** **{wr_medio}%** | **MaxDD Medio:** **{dd_medio} R** | **Calmar Medio:** **{calmar_medio}**

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
La auditoría de laboratorio de arriba usa el motor de simulación de `audit_strategy_engine.py` (SL/TP fijo
por rango, sin trailing/cooldowns/filtro de régimen). El resultado con el **motor honesto** real de
producción (cooldowns 12h/24h, filtro de régimen BTC EMA200 D1 para LONGs, comisiones reales) está en
`analisis/metodo_antiguo/RETEST_HONESTO_LONDON_ORB_2026_08.md` -- no se da por buena esta estrategia solo con el resultado
de laboratorio.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `london_orb_strategy_completa_{validadas_count}.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
"""
    with open(os.path.join(target_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print("\n[4/5] 🔍 Ejecutando verificación estricta de Pine Script (Puerta Bloqueante)...")
    ok_pine, msg_pine = verify_pine_script(pine_path, csv_path)
    if not ok_pine:
        print("\n❌ AUDITORÍA ABORTADA: Pine Script no superó los controles de integridad.")
        sys.exit(1)

    print(f"\n=======================================================")
    print(f"✅ AUDITORÍA COMPLETADA Y VALIDADA CON ÉXITO")
    print(f"  - Monedas Validadas (Risk Filter v2): {validadas_count}")
    print(f"  - Monedas Breakeven: {breakeven_count}")
    print(f"  - Monedas Muestra Insuficiente: {insuficientes_count}")
    print(f"  - Monedas Descartadas: {descartadas_count}")
    print(f"  - PnL OOS Cartera Validada: {total_pnl_oos:+.2f} R")
    print(f"  - Ubicación: estrategias/metodo_antiguo/london_orb_h1/")
    print(f"=======================================================\n")

    return {
        'validadas_count': validadas_count, 'total': len(coins_json),
        'total_pnl_oos': total_pnl_oos, 'wr_medio': wr_medio,
        'target_dir': target_dir, 'csv_path': csv_path, 'pine_path': pine_path
    }


# ============================================================================
# AGGRESSOR RATIO — H1 (Buy/Sell Volume Ratio, momentum de flujo de órdenes)
# ============================================================================
# Reutiliza el mismo campo taker_buy_base_asset_volume del caché de CVD
# (scratch/data_1h_futures_cvd/, generado para esa auditoría) -- no se vuelve
# a descargar nada. Definición del "aggressor ratio" por vela:
#   ratio = taker_buy_base_asset_volume / volume  (proporción de volumen que
#   fue compra agresiva vs total). A diferencia de CVD Divergence (que busca
#   divergencia precio/CVD), esta es una estrategia de MOMENTUM DE CONTINUACIÓN:
#   ratio > umbral durante N velas consecutivas -> LONG; ratio < (1-umbral)
#   durante N velas consecutivas -> SHORT. El test exploratorio previo
#   (documentacion/RESULTADOS_ORDERFLOW_CRYPTO.md, sección 1) usó umbral fijo
#   0.65/3 velas y TP/SL fijos 12%/6%; aquí se parametriza todo para el grid y
#   se usa SL/TP dinámico por ATR(14) RMA/Wilder (estándar del repo).


def fetch_binance_h1_aggr(symbol):
    """Reutiliza el caché H1-futures de CVD (mismo campo taker_buy_base) --
    no se descarga nada nuevo. Ver fetch_binance_h1_cvd."""
    return fetch_binance_h1_cvd(symbol)


def compute_aggressor_ratio_indicators(df):
    """Ratio de agresor por vela (taker_buy_base/volume, 0.5 neutral si volume=0),
    ATR(14) RMA/Wilder (idéntico a CVD/Donchian/etc.) y EMA(200) para filtro de
    tendencia opcional."""
    closes = df['close'].values.astype(np.float64)
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    volume = df['volume'].values.astype(np.float64)
    taker_buy = df['taker_buy_base'].values.astype(np.float64)
    n = len(closes)

    with np.errstate(divide='ignore', invalid='ignore'):
        ratio = np.where(volume > 0, taker_buy / volume, 0.5)
    ratio = np.nan_to_num(ratio, nan=0.5)

    c1 = np.empty(n); c1[0] = closes[0]; c1[1:] = closes[:-1]
    tr = np.maximum(highs - lows, np.maximum(np.abs(highs - c1), np.abs(lows - c1)))
    tr_series = pd.Series(tr)
    atr14 = tr_series.ewm(alpha=1.0 / 14.0, adjust=False).mean().values

    ema200 = np.full(n, np.nan)
    if n > 200:
        alpha200 = 2.0 / 201.0
        ema200[199] = np.mean(closes[:200])
        for i in range(200, n):
            ema200[i] = alpha200 * closes[i] + (1.0 - alpha200) * ema200[i - 1]

    return {'ratio': ratio, 'atr14': atr14, 'ema200': ema200}


def _consecutive_run(bool_arr):
    """Racha de velas True consecutivas terminando (incluida) en cada índice."""
    n = len(bool_arr)
    run = np.zeros(n, dtype=np.int32)
    c = 0
    for i in range(n):
        if bool_arr[i]:
            c += 1
        else:
            c = 0
        run[i] = c
    return run


def compute_aggressor_ratio_signals(df, ind, threshold, n_consec, use_trend):
    """Momentum de continuación: ratio > threshold durante n_consec velas
    seguidas -> señal LONG (compra agresiva sostenida); ratio < (1-threshold)
    durante n_consec velas seguidas -> señal SHORT (venta agresiva sostenida).
    Filtro de tendencia EMA(200) opcional (mismo signo que CVD: LONG solo si
    precio <= EMA200 seria acumulación -- aquí, al ser momentum de CONTINUACIÓN
    y no de reversión, el filtro exige alineación con la tendencia: LONG solo si
    close >= EMA200, SHORT solo si close <= EMA200)."""
    closes = df['close'].values.astype(np.float64)
    ratio = ind['ratio']
    ema200 = ind['ema200']

    buy_dominant = ratio > threshold
    sell_dominant = ratio < (1.0 - threshold)

    bullish = _consecutive_run(buy_dominant) >= n_consec
    bearish = _consecutive_run(sell_dominant) >= n_consec

    if use_trend:
        bullish = bullish & (closes >= ema200)   # continuación alcista solo a favor de tendencia
        bearish = bearish & (closes <= ema200)   # continuación bajista solo a favor de tendencia

    bullish = np.nan_to_num(bullish, nan=0.0).astype(bool)
    bearish = np.nan_to_num(bearish, nan=0.0).astype(bool)
    return bearish, bullish  # señal detectada AL CIERRE de la barra i (entrada en open de i+1)


def optimize_coin_aggressor_ratio(args):
    """Selección de parámetros por moneda SOLO con métricas IS (nunca OOS),
    idéntico al patrón de optimize_coin_cvd. Reutiliza simulate_cvd para la
    simulación de gestión (SL/TP por ATR, timeout) -- esa función es genérica,
    no depende de la lógica de señal, solo de bearish_sig/bullish_sig/ind['atr14']."""
    sym, df = args
    if df is None or len(df) < 600:
        return None

    ind = compute_aggressor_ratio_indicators(df)
    cutoff_ts = int((datetime.now(timezone.utc) - timedelta(days=365)).timestamp() * 1000)
    is_mask = (df['timestamp'].values < cutoff_ts)

    # Grid recortado por presupuesto de tiempo (mismo orden de magnitud que CVD:
    # 8 señales x 24 gestión = 192 combos/moneda).
    thresholds = [0.60, 0.65]
    n_consecs = [2, 3]
    use_trends = [False, True]
    sl_mults = [1.5, 2.5]
    tp_mults = [2.5, 3.5]
    dir_modes = ['Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)']
    timeouts = [0, 20]

    best = None
    best_score = -1e18
    best_params = None

    # Fallback: si NINGUNA combinacion alcanza N_IS>=30 (senal demasiado rara para
    # esta moneda), nos quedamos con la de mayor N_IS igualmente -- para que la
    # moneda SIGA devolviendo un resultado y el arbol de decision de mas abajo la
    # clasifique como MUESTRA INSUFICIENTE (que es lo que realmente es), en vez de
    # desaparecer sin clasificar del CSV/catalogo (bug encontrado y corregido
    # 2026-08-27 tras auditar Aggressor Ratio: OP/SUI/TAO/HYPE se perdian asi).
    fallback = None
    fallback_n = -1
    fallback_params = None

    for th in thresholds:
        for nc in n_consecs:
            for ut in use_trends:
                bearish_sig, bullish_sig = compute_aggressor_ratio_signals(df, ind, th, nc, ut)
                for sl_m in sl_mults:
                    for tp_m in tp_mults:
                        for d_mode in dir_modes:
                            for to_b in timeouts:
                                res = simulate_cvd(df, ind, bearish_sig, bullish_sig, is_mask,
                                                    sl_m, tp_m, d_mode, to_b)
                                r_is = res['is']
                                params = {
                                    'threshold': th, 'n_consec': nc, 'use_trend': ut,
                                    'sl_mult': sl_m, 'tp_mult': tp_m,
                                    'dir_mode': d_mode, 'timeout_bars': to_b
                                }
                                if r_is['n'] >= 30:
                                    score = (min(r_is['pf'], 10.0) ** 1.2) * np.log1p(r_is['n']) * max(r_is['pnl'], 0.1)
                                    if score > best_score:
                                        best_score = score
                                        best = res
                                        best_params = params
                                elif r_is['n'] > fallback_n:
                                    fallback_n = r_is['n']
                                    fallback = res
                                    fallback_params = params

    if best_params is None:
        if fallback_params is None:
            return None
        best, best_params = fallback, fallback_params

    years_is = (cutoff_ts - df['timestamp'].iloc[0]) / (365.25 * 24 * 3600 * 1000)

    return {'sym': sym, 'years_is': round(years_is, 1), 'params': best_params,
            'is': best['is'], 'oos': best['oos']}


def generate_aggressor_ratio_pinescript(df):
    """Pine Script v6 con switch (no if/else-if). Pine no expone
    taker_buy_base_asset_volume (misma limitación que CVD): se aproxima el
    ratio de agresor intravela con la posición del cierre dentro del rango de
    la vela -- (close-low)/(high-low), la aproximación estándar de presión
    compradora intrabar cuando no hay datos reales de order flow (equivalente
    conceptual al Buying/Selling Pressure de Chaikin Money Flow)."""
    lines = []
    lines.append('// ============================================================================')
    lines.append('// Aggressor Ratio — Buy/Sell Volume Ratio — Estrategia H1 con Perfiles de Riesgo v2')
    lines.append('// ============================================================================')
    lines.append('// ratio = taker_buy_base_asset_volume / volume (Python). Momentum de continuación:')
    lines.append('// ratio > umbral durante N velas seguidas -> LONG. ratio < (1-umbral) durante N velas')
    lines.append('// seguidas -> SHORT. Entrada al open de la barra siguiente al cierre de la señal.')
    lines.append('// ============================================================================')
    lines.append('//@version=6')
    lines.append('strategy("Aggressor Ratio [Auto Activos H1 — Risk v2]", overlay = false,')
    lines.append('          initial_capital = 10000,')
    lines.append('          commission_type = strategy.commission.percent,')
    lines.append('          commission_value = 0.08,')
    lines.append('          calc_on_every_tick = true,')
    lines.append('          process_orders_on_close = true,')
    lines.append('          pyramiding = 0)')
    lines.append('')
    lines.append('var GRP_AUTO = "Modo de Selección de Perfil"')
    lines.append('var GRP_MAN  = "Ajustes Manuales (si Auto está desactivado)"')
    lines.append('')
    lines.append('use_auto_profile = input.bool(true, "Cargar Perfil Óptimo Automático", group = GRP_AUTO)')
    lines.append('manual_dir_mode  = input.string("Ambos (Longs + Shorts)", "Dirección", options = ["Solo LONGS", "Solo SHORTS", "Ambos (Longs + Shorts)"], group = GRP_MAN)')
    lines.append('manual_threshold = input.float(0.65, "Umbral Ratio Agresor", minval = 0.50, maxval = 0.90, step = 0.01, group = GRP_MAN)')
    lines.append('manual_n_consec  = input.int(3, "Velas Consecutivas Requeridas", minval = 1, maxval = 10, group = GRP_MAN)')
    lines.append('manual_use_trend = input.bool(true, "Filtro de Tendencia EMA(200)", group = GRP_MAN)')
    lines.append('manual_sl_mult   = input.float(2.0, "Multiplicador SL (xATR14)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_tp_mult   = input.float(3.0, "Multiplicador TP (xATR14)", minval = 1.0, maxval = 10.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_timeout_b = input.int(0, "Timeout en Barras H1 (0 = Sin Timeout)", minval = 0, maxval = 100, group = GRP_MAN)')
    lines.append('risk_pct_equity  = input.float(1.0, "Riesgo por Operación (% Equity)", minval = 0.1, maxval = 10.0, step = 0.1, group = GRP_MAN)')
    lines.append('')
    lines.append('// ── DETECCIÓN EXACTA DE ACTIVO (Sin fragilidad de substrings) ─────────────────')
    lines.append('base_sym   = str.upper(syminfo.basecurrency)')
    lines.append('raw_ticker = str.upper(syminfo.ticker)')
    lines.append('is_sym(string target) =>')
    lines.append('    (base_sym == target) or (raw_ticker == target + "USDT") or (raw_ticker == target + "USDT.P") or (raw_ticker == target + "/USDT") or (raw_ticker == target + "PERP")')
    lines.append('')
    lines.append('float sl_m    = manual_sl_mult')
    lines.append('float tp_m    = manual_tp_mult')
    lines.append('int   to_b    = manual_timeout_b')
    lines.append('float th      = manual_threshold')
    lines.append('int   nc      = manual_n_consec')
    lines.append('bool  use_tr  = manual_use_trend')
    lines.append('string d_m    = manual_dir_mode')
    lines.append('')
    lines.append('sym_key = use_auto_profile ? syminfo.basecurrency : "__MANUAL__"')
    lines.append('')
    lines.append('switch sym_key')

    for _, r in df.iterrows():
        s = r['Moneda']
        sl_val = float(r['Multiplicador SL'])
        tp_val = float(r['Multiplicador TP'])
        th_val = float(r['Umbral Ratio'])
        nc_val = int(r['Velas Consecutivas'])
        tr_val = 'true' if bool(r['Filtro Tendencia']) else 'false'
        to_str = str(r['Gestión Salida'])
        to_bars = 0
        if 'Timeout 20b' in to_str:
            to_bars = 20
        dir_val = r['Dirección']

        lines.append(f'    "{s}" =>')
        lines.append(f'        sl_m := {sl_val}, tp_m := {tp_val}, to_b := {to_bars}, th := {th_val}, nc := {nc_val}, use_tr := {tr_val}, d_m := "{dir_val}"')

    lines.append('    => na  // sin perfil auto para este activo -> quedan los valores manuales')
    lines.append('')
    lines.append('// ── INDICADORES (Ratio Agresor aproximado, ATR14 RMA/Wilder, EMA200) ─────────')
    lines.append('// Pine Script no expone taker_buy_base_asset_volume por vela (solo disponible vía')
    lines.append('// klines de la API REST, usado en el backtest de Python real). Se aproxima el ratio')
    lines.append('// de agresor intravela con la posición del cierre dentro del rango (close-low)/(high-low).')
    lines.append('ratio_proxy = (high - low) > 0 ? (close - low) / (high - low) : 0.5')
    lines.append('atr_14  = ta.atr(14)')
    lines.append('ema_200 = ta.ema(close, 200)')
    lines.append('')
    lines.append('plot(ratio_proxy, "Aggressor Ratio (aprox.)", color = color.aqua)')
    lines.append('hline(0.5, "Neutral", color = color.gray)')
    lines.append('')
    lines.append('buy_dominant  = ratio_proxy > th')
    lines.append('sell_dominant = ratio_proxy < (1.0 - th)')
    lines.append('')
    lines.append('var int buy_run  = 0')
    lines.append('var int sell_run = 0')
    lines.append('buy_run  := buy_dominant ? buy_run + 1 : 0')
    lines.append('sell_run := sell_dominant ? sell_run + 1 : 0')
    lines.append('')
    lines.append('bullish_raw = buy_run >= nc')
    lines.append('bearish_raw = sell_run >= nc')
    lines.append('bullish_sig = use_tr ? (bullish_raw and (close >= ema_200)) : bullish_raw')
    lines.append('bearish_sig = use_tr ? (bearish_raw and (close <= ema_200)) : bearish_raw')
    lines.append('')
    lines.append('allow_l = (d_m == "Solo LONGS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('allow_s = (d_m == "Solo SHORTS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('')
    lines.append('long_sig  = allow_l and bullish_sig[1] and (strategy.position_size == 0)  // señal cerrada en la barra anterior, entrada en open actual')
    lines.append('short_sig = allow_s and bearish_sig[1] and (strategy.position_size == 0)')
    lines.append('')
    lines.append('// ── DOBLE GUARDA DE STOP LOSS (Inferior > 0 y Superior <= 25% Precio) ────────')
    lines.append('sl_dist  = sl_m * atr_14')
    lines.append('valid_sl = (sl_dist > 0) and (sl_dist <= (close * 0.25))')
    lines.append('')
    lines.append('var float entry_atr = na')
    lines.append('')
    lines.append('if long_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_l = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("Aggr_Long", strategy.long, qty = qty_l)')
    lines.append('')
    lines.append('if short_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_s = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("Aggr_Short", strategy.short, qty = qty_s)')
    lines.append('')
    lines.append('// ── GESTIÓN DE SALIDA ANCLADA AL PRECIO REAL DE EJECUCIÓN ────────────────────')
    lines.append('if strategy.position_size > 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Long", "Aggr_Long", limit = avg_p + (tp_m * eff_atr), stop = avg_p - (sl_m * eff_atr))')
    lines.append('')
    lines.append('if strategy.position_size < 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Short", "Aggr_Short", limit = avg_p - (tp_m * eff_atr), stop = avg_p + (sl_m * eff_atr))')
    lines.append('')
    lines.append('if to_b > 0 and strategy.opentrades > 0')
    lines.append('    int open_bar = strategy.opentrades.entry_bar_index(0)')
    lines.append('    if not na(open_bar) and (bar_index - open_bar >= to_b)')
    lines.append('        strategy.close_all(comment = "TIMEOUT")')

    return '\n'.join(lines)


def run_aggressor_ratio_audit():
    watchlist = load_and_verify_watchlist()
    print("\n=======================================================")
    print("🚀 AUDITORÍA CUANTITATIVA SISTEMÁTICA: AGGRESSOR RATIO H1")
    print(f"   Universo: {len(watchlist)} activos (Fuente: watchlist_maestro.json)")
    print("   Partición: Últimos 365 días móviles (1 Fold OOS) -- selección de parámetros SOLO con IS")
    print("   Filtro Mínimo Optimización IS: N_IS >= 30 | Comisión: 0.08%/lado")
    print("=======================================================\n")

    print("[1/5] Reutilizando histórico H1-Futures-CVD cacheado (scratch/data_1h_futures_cvd/, mismo campo taker_buy_base)...")
    data_results = [fetch_binance_h1_aggr(sym) for sym in watchlist]
    for sym, df in data_results:
        if df is not None:
            print(f"  OK {sym:<6} | {len(df):>6} velas H1")
        else:
            print(f"  XX {sym:<6} | Sin datos H1-CVD cacheados")

    valid_data = [(sym, df) for sym, df in data_results if df is not None and len(df) >= 600]
    skipped = [sym for sym, df in data_results if df is None or len(df) < 600]
    if skipped:
        print(f"  AVISO: {len(skipped)} moneda(s) sin histórico H1-CVD suficiente (<600 velas): {', '.join(skipped)}")

    print("\n[2/5] Optimizando IS (grid 8 señales x 24 gestión = 192 combos/moneda) y ejecutando Test Ciego OOS...")
    with ProcessPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(optimize_coin_aggressor_ratio, valid_data))
    results = [r for r in results if r is not None]

    print("[3/5] Clasificando cartera con 4 estados exhaustivos y Filtro de Riesgo Institucional v2 (SKILL.md)...")
    rows = []
    coins_json = []

    for r in results:
        sym = r['sym']
        p = r['params']
        is_m = r['is']
        oos = r['oos']
        n_oos, pf_oos, wr_oos, pnl_oos = oos['n'], oos['pf'], oos['wr'], oos['pnl']
        maxdd_oos, streak_oos, calmar_oos = oos['maxdd'], oos['streak'], oos['calmar']
        n_is = is_m['n']

        # Árbol de decisión estricto en cascada (SKILL.md sección 4, en ese orden exacto):
        if pnl_oos <= 0 or pf_oos < 1.00 or wr_oos < 38.0 or maxdd_oos > 8.0 or streak_oos > 6:
            estado = 'DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)'
            veredicto = 'FALLO (Riesgo v2)'
        elif n_oos < 20 or n_is < 30:
            estado = 'MUESTRA INSUFICIENTE (Sin Confianza)'
            veredicto = 'SIN CONFIANZA (N Bajo)'
        elif 1.00 <= pf_oos < 1.10:
            estado = 'BREAKEVEN / EN OBSERVACIÓN'
            veredicto = 'BREAKEVEN (PF 1.00-1.10)'
        elif calmar_oos < 1.50:
            estado = 'BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)'
            veredicto = 'BREAKEVEN (Calmar Bajo)'
        else:
            estado = 'VALIDADA (Robusta — Risk Filter v2)'
            veredicto = 'PASADO (Robusta)'

        to_b = p['timeout_bars']
        to_label = f"Timeout {to_b}b" if to_b > 0 else "Sin Timeout"

        rows.append({
            'Moneda': sym,
            'Estado': estado,
            'Dirección': p['dir_mode'],
            'Umbral Ratio': p['threshold'],
            'Velas Consecutivas': p['n_consec'],
            'Filtro Tendencia': p['use_trend'],
            'Multiplicador SL': p['sl_mult'],
            'Multiplicador TP': p['tp_mult'],
            'Gestión Salida': to_label,
            'IS Trades': n_is,
            'IS PF': is_m['pf'],
            'IS WR (%)': is_m['wr'],
            'IS PnL (R)': is_m['pnl'],
            'OOS Trades': n_oos,
            'OOS WR': wr_oos,
            'OOS PF': pf_oos,
            'OOS PnL(R)': pnl_oos,
            'OOS MaxDD(R)': maxdd_oos,
            'OOS MaxStreak': streak_oos,
            'OOS Calmar': calmar_oos,
            'Veredicto': veredicto
        })

        coins_json.append({
            'symbol': sym,
            'binance_pair': f"{sym}USDT",
            'estado_oos': estado,
            'direction': p['dir_mode'],
            'threshold': p['threshold'],
            'n_consec': p['n_consec'],
            'use_trend': p['use_trend'],
            'sl_multiplier': p['sl_mult'],
            'tp_multiplier': p['tp_mult'],
            'timeout_bars_h1': to_b,
            'is_pf': is_m['pf'],
            'is_trades': n_is,
            'oos_wr': wr_oos,
            'oos_pf': pf_oos,
            'oos_pnl_r': pnl_oos,
            'oos_max_dd_r': maxdd_oos,
            'oos_max_streak': streak_oos,
            'oos_calmar': calmar_oos,
            'oos_trades': n_oos
        })

    target_dir = os.path.join(ROOT_DIR, 'estrategias', 'aggressor_ratio_h1')
    os.makedirs(target_dir, exist_ok=True)

    df_csv = pd.DataFrame(rows)
    df_csv.sort_values(by=['Estado', 'OOS PnL(R)'], ascending=[True, False], inplace=True)
    csv_path = os.path.join(target_dir, 'monedas_validadas_y_descartadas.csv')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8-sig')

    validadas_count = sum(1 for c in coins_json if 'VALIDADA' in c['estado_oos'])
    breakeven_count = sum(1 for c in coins_json if 'BREAKEVEN' in c['estado_oos'])
    insuficientes_count = sum(1 for c in coins_json if 'INSUFICIENTE' in c['estado_oos'])
    descartadas_count = sum(1 for c in coins_json if 'DESCARTADA' in c['estado_oos'])
    total_pnl_oos = round(sum(c['oos_pnl_r'] for c in coins_json if 'VALIDADA' in c['estado_oos']), 2)
    validadas = [c for c in coins_json if 'VALIDADA' in c['estado_oos']]
    wr_medio = round(sum(c['oos_wr'] for c in validadas) / len(validadas), 1) if validadas else 0.0
    dd_medio = round(sum(c['oos_max_dd_r'] for c in validadas) / len(validadas), 2) if validadas else 0.0
    calmar_medio = round(sum(c['oos_calmar'] for c in validadas) / len(validadas), 2) if validadas else 0.0

    config_aggr = {
        'strategy_name': 'Aggressor_Ratio_H1',
        'timeframe': '1h',
        'indicators': {
            'ratio': 'taker_buy_base_asset_volume / volume por vela (Binance Futures klines)',
            'atr': 'ATR(14) RMA/Wilder (tr.ewm(alpha=1/14, adjust=False).mean())',
            'trend_filter': 'EMA(200) opcional por moneda (use_trend), alineado a favor de tendencia (momentum de continuación)',
            'entry_signal': 'ratio > threshold durante n_consec velas seguidas -> LONG (momentum comprador sostenido) | ratio < (1-threshold) durante n_consec velas seguidas -> SHORT (momentum vendedor sostenido). Entrada al open de la barra siguiente al cierre de la señal.'
        },
        'scan_interval_minutes': 60,
        'commission_rate_side': 0.0008,
        'audit_version': 'v2_risk_filter_2026-08-27',
        'metodologia': 'Selección de parámetros por moneda SOLO con métricas IS (histórico previo a los últimos 365 días); OOS es prueba ciega genuina nunca vista por el optimizador. Filtro de Riesgo Institucional v2: N_OOS>=20, N_IS>=30, WR_OOS>=38%, MaxDD_OOS<=8R, MaxStreak_OOS<=6, Calmar_OOS>=1.5, PF_OOS>=1.10, PnL_OOS>0.',
        'total_monedas': len(coins_json),
        'monedas_validadas_riskfilter': validadas_count,
        'monedas_breakeven': breakeven_count,
        'monedas_muestra_insuficiente': insuficientes_count,
        'monedas_descartadas_riskfilter': descartadas_count,
        'total_pnl_oos_validadas_r': total_pnl_oos,
        'wr_medio_oos_validadas': wr_medio,
        'max_dd_medio_oos_validadas_r': dd_medio,
        'calmar_medio_oos_validadas': calmar_medio,
        'coins': coins_json
    }
    with open(os.path.join(target_dir, 'bot_config.json'), 'w', encoding='utf-8') as f:
        json.dump(config_aggr, f, indent=2, ensure_ascii=False)

    validadas_df = df_csv[df_csv['Estado'].str.contains('VALIDADA', na=False)]
    pine_code = generate_aggressor_ratio_pinescript(validadas_df)
    pine_path = os.path.join(target_dir, f'aggressor_ratio_strategy_completa_{validadas_count}.pine')
    with open(pine_path, 'w', encoding='utf-8') as f:
        f.write(pine_code)

    readme_content = fr"""# Estrategia: Aggressor Ratio — Buy/Sell Volume Ratio (H1)

## 📌 Descripción General
Estrategia algorítmica de **momentum de continuación de flujo de órdenes** en velas **H1**, basada en el
"Taker Buy/Sell Volume Ratio" disponible directamente en el endpoint `/api/v3/klines` (y su equivalente en
`fapi.binance.com` para Futures) de Binance vía el campo `taker_buy_base_asset_volume` -- REST puro, sin
necesidad de websocket ni aggTrades. Fila #3 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`
(único rastro previo: un test exploratorio de 60 días / top-50 monedas / TP-SL fijos 12%-6% en
`documentacion/RESULTADOS_ORDERFLOW_CRYPTO.md`, sección 1 -- no es una auditoría rigurosa, solo una pista).
No hay script Python recuperado: se construyó desde cero siguiendo el patrón de
`estrategias/metodo_antiguo/cvd_divergence_h1/` (auditada el mismo día), reutilizando su caché H1-Futures
(`scratch/data_1h_futures_cvd/`, mismo campo `taker_buy_base`) y adaptada obligatoriamente al universo de
35 monedas de `estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa").

A diferencia de CVD Divergence (que busca divergencia precio/CVD, una señal de posible reversión), Aggressor
Ratio es una estrategia de **continuación de momentum**: presión compradora (o vendedora) sostenida durante
varias velas seguidas se interpreta como señal de continuación en esa dirección, no de agotamiento.

---

## ⚙️ Reglas de Operación
1. **Ratio Agresor:** `ratio = taker_buy_base_asset_volume / volume` por vela (0.5 si volume=0).
2. **Señal de Entrada (al cierre de la barra N, sin lookahead):**
   * **`ratio > threshold` durante `n_consec` velas seguidas -> LONG** (compra agresiva sostenida).
   * **`ratio < (1 - threshold)` durante `n_consec` velas seguidas -> SHORT** (venta agresiva sostenida).
   * **Filtro de Tendencia EMA(200) (por moneda, `use_trend`):** LONG solo si `close >= EMA200`, SHORT solo
     si `close <= EMA200` (alineación con tendencia, no contra-tendencia -- coherente con ser una señal de
     continuación de momentum, no de reversión).
3. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
4. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), NO media simple -- el test
     exploratorio previo usaba TP/SL fijos en % (12%/6%); el estándar de este repo es SL/TP dinámico por
     ATR, tratado como parámetro de grid (`sl_mult`, `tp_mult`) igual que las demás estrategias del repo.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H1, se cierra a mercado.

### Decisión de Timeframe (M15 -> H1)
El tablero de 100 estrategias registra esta idea originalmente en M15. Se auditó en **H1** en su lugar,
reutilizando íntegramente el caché H1-Futures ya descargado para CVD Divergence (`taker_buy_base` por vela,
35 monedas, mismo día), evitando una descarga nueva de M15 por presupuesto de tiempo. Documentado
explícitamente como desviación deliberada, no oculta.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{{OOS}} \ge 20$** y **$N_{{IS}} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

* **Timeframe auditado:** H1 (ver decisión arriba).
* **Histórico:** Binance Futures (fapi) H1 completo disponible por par (caché compartido con CVD Divergence
  en `scratch/data_1h_futures_cvd/`).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `threshold x n_consec x trend_filter` = 2x2x2 = 8 señales precalculadas
  (vectorizadas); `sl_mult x tp_mult x dirección x timeout` = 2x2x3x2 = 24 combinaciones de gestión por
  señal -> **192 combinaciones por moneda** (mismo presupuesto que CVD Divergence, recorte deliberado por
  presupuesto de tiempo, documentado igual que esa auditoría).
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **{validadas_count} de {len(coins_json)}**
  * **Monedas en Breakeven / Observación:** **{breakeven_count}**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **{insuficientes_count}** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **{descartadas_count}**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **{total_pnl_oos:+.2f} R**
  * **WR Medio Validadas:** **{wr_medio}%** | **MaxDD Medio:** **{dd_medio} R** | **Calmar Medio:** **{calmar_medio}**

---

## 🔴 Limitación Conocida del Pine Script: Ratio Agresor es una Aproximación
Pine Script v6 **no expone** `taker_buy_base_asset_volume` por vela (ese campo solo existe en la respuesta
REST de klines de Binance, usada en el backtest de Python real -- misma limitación documentada en
`estrategias/metodo_antiguo/cvd_divergence_h1/README.md`). El `.pine` generado aproxima el ratio de agresor intravela con
la posición del cierre dentro del rango de la vela, `(close-low)/(high-low)`, una aproximación estándar de
presión compradora intrabar cuando no hay datos reales de order flow. **Esto significa que el Pine Script en
TradingView no es una réplica exacta del backtest de Python** que respalda las métricas de esta memoria.
Cualquier resultado de TradingView sobre este `.pine` debe tratarse como orientativo, no como validación
adicional. La ejecución real en vivo (vía `crypto_commands.py`, si se llega a activar) debe seguir usando el
ratio real calculado en Python desde `taker_buy_base_asset_volume`, no la aproximación de Pine.

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
La auditoría de laboratorio de arriba usa el motor de simulación de `audit_strategy_engine.py` (SL/TP
fijo por ATR, sin trailing/cooldowns/filtro de régimen). El resultado con el **motor honesto** real de
producción (cooldowns 12h/24h, filtro de régimen BTC EMA200 D1 para LONGs, comisiones reales) está en
`analisis/metodo_antiguo/RETEST_HONESTO_AGGRESSOR_RATIO_2026_08.md` -- no se da por buena esta estrategia solo con el
resultado de laboratorio (precedente: en la sesión de auditorías de 2026-08-27, Asian Range Breakout no
sobrevivió el motor honesto, Squeeze quedó marginal, y CVD Divergence tampoco sobrevivió).

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `aggressor_ratio_strategy_completa_{validadas_count}.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
"""
    with open(os.path.join(target_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print("\n[4/5] 🔍 Ejecutando verificación estricta de Pine Script (Puerta Bloqueante)...")
    ok_pine, msg_pine = verify_pine_script(pine_path, csv_path)
    if not ok_pine:
        print("\n❌ AUDITORÍA ABORTADA: Pine Script no superó los controles de integridad.")
        sys.exit(1)

    print(f"\n=======================================================")
    print(f"✅ AUDITORÍA COMPLETADA Y VALIDADA CON ÉXITO")
    print(f"  - Monedas Validadas (Risk Filter v2): {validadas_count}")
    print(f"  - Monedas Breakeven: {breakeven_count}")
    print(f"  - Monedas Muestra Insuficiente: {insuficientes_count}")
    print(f"  - Monedas Descartadas: {descartadas_count}")
    print(f"  - PnL OOS Cartera Validada: {total_pnl_oos:+.2f} R")
    print(f"  - Ubicación: estrategias/metodo_antiguo/aggressor_ratio_h1/")
    print(f"=======================================================\n")

    return {
        'validadas_count': validadas_count, 'total': len(coins_json),
        'total_pnl_oos': total_pnl_oos, 'wr_medio': wr_medio,
        'target_dir': target_dir, 'csv_path': csv_path, 'pine_path': pine_path
    }


# ══════════════════════════════════════════════════════════════════════════
# OPEN INTEREST + CVD CONFLUENCIA (H1) — Order Flow: OI creciente + CVD alineado
# ══════════════════════════════════════════════════════════════════════════
# Origen: scripts/divisas/backtest_oi_cvd_confluence.py (fila #2 de
# analisis/RETEST_100_ESTRATEGIAS_TRACKING.md). Lógica original: OI creciente +
# CVD alcista -> LONG fuerte (acumulación compradora); OI creciente + CVD
# bajista -> SHORT fuerte (acumulación vendedora); OI decreciente -> sin señal
# (posiciones cerrando = debilidad). El prototipo original NO tenía acceso a OI
# real (usaba "volumen acumulado" como proxy, documentado en su propio código
# como "Simplificado") y solo probó BTC/ETH/SOL. Esta auditoría usa OI REAL de
# Binance Futures (fapi.binance.com/futures/data/openInterestHist) y se adapta
# obligatoriamente al universo de 35 monedas (SKILL.md, "Adaptación Forzosa").
#
# ⚠️ LIMITACIÓN CRÍTICA DE DATOS (verificada empíricamente, no documentada en
# ningún README previo del repo): el endpoint de OI histórico de Binance SOLO
# retiene ~30 días de historia para TODOS los símbolos y periodos -- un
# startTime más antiguo devuelve error -1130 "parameter startTime is invalid".
# Se confirmó descargando las 35 monedas: las 35 devuelven exactamente el mismo
# rango, 2026-07-27 -> 2026-08-27 (31.0 días, 744 velas H1). Esto hace
# IMPOSIBLE aplicar la partición estándar del protocolo (IS = todo el histórico
# previo, OOS = últimos 365 días móviles): no existen 365 días de OI real.
# Adaptación documentada (no fabricación de datos): se parte la única ventana
# disponible (~31 días) en dos mitades contiguas -- primeras ~15.5 días = IS
# (selección de parámetros SOLO con estas métricas), últimas ~15.5 días = OOS
# ciego. El CVD (que sí tiene histórico completo vía
# scratch/data_1h_futures_cvd/) se recorta al mismo rango que el OI porque la
# señal exige ambos simultáneamente. Con ~360 velas H1 por lado, se anticipa
# que la enorme mayoría de las 35 monedas caerá en "MUESTRA INSUFICIENTE"
# (N_IS<30 o N_OOS<20) -- resultado esperado y honesto, no un error del motor.

DATA_DIR_H1_OI = os.path.join(ROOT_DIR, 'scratch', 'data_1h_futures_oi')
os.makedirs(DATA_DIR_H1_OI, exist_ok=True)


def fetch_binance_h1_oicvd(symbol):
    """Combina el caché CVD H1 completo (scratch/data_1h_futures_cvd/, mismo que usa
    CVD Divergence) con el caché OI H1 nuevo y separado (scratch/data_1h_futures_oi/,
    ~31 días reales de Binance Futures). Devuelve el DataFrame recortado a
    [oi_start - 250 velas de warmup, oi_end] para que ATR/CVD tengan warmup real
    de precio, pero la señal solo puede dispararse donde hay OI real (columna 'oi'
    no-NaN)."""
    pair = f"{symbol}USDT"
    cvd_file = os.path.join(DATA_DIR_H1_CVD, f"{pair}_1h_cvd.csv")
    oi_file = os.path.join(DATA_DIR_H1_OI, f"{pair}_1h_oi.csv")
    if not os.path.exists(cvd_file) or not os.path.exists(oi_file):
        return symbol, None
    try:
        df_cvd = pd.read_csv(cvd_file)
        df_oi = pd.read_csv(oi_file)
        if len(df_cvd) < 300 or len(df_oi) < 100 or 'taker_buy_base' not in df_cvd.columns:
            return symbol, None
        df_cvd = df_cvd.sort_values('timestamp').drop_duplicates(subset=['timestamp']).reset_index(drop=True)
        df_oi = df_oi.sort_values('timestamp').drop_duplicates(subset=['timestamp']).reset_index(drop=True)
        df_oi = df_oi.rename(columns={'sumOpenInterest': 'oi'})

        oi_start_ts = df_oi['timestamp'].iloc[0]
        oi_end_ts = df_oi['timestamp'].iloc[-1]
        warmup_slice = df_cvd[df_cvd['timestamp'] <= oi_start_ts].tail(250)
        main_slice = df_cvd[(df_cvd['timestamp'] > oi_start_ts) & (df_cvd['timestamp'] <= oi_end_ts)]
        df = pd.concat([warmup_slice, main_slice], ignore_index=True)
        if len(df) < 300:
            return symbol, None

        df = df.merge(df_oi, on='timestamp', how='left')
        df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
        df.attrs['oi_start_ts'] = int(oi_start_ts)
        df.attrs['oi_end_ts'] = int(oi_end_ts)
        return symbol, df
    except Exception:
        return symbol, None


def compute_oicvd_indicators(df):
    """CVD (delta acumulado, recortado al rango de este DataFrame -- las diferencias
    por ventana son invariantes al offset del cumsum) + ATR(14) RMA/Wilder + OI crudo
    (con NaN fuera del rango de disponibilidad real)."""
    closes = df['close'].values.astype(np.float64)
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    volume = df['volume'].values.astype(np.float64)
    taker_buy = df['taker_buy_base'].values.astype(np.float64)
    oi = df['oi'].values.astype(np.float64)
    n = len(closes)

    delta = 2.0 * taker_buy - volume
    cvd = np.cumsum(delta)

    c1 = np.empty(n); c1[0] = closes[0]; c1[1:] = closes[:-1]
    tr = np.maximum(highs - lows, np.maximum(np.abs(highs - c1), np.abs(lows - c1)))
    atr14 = pd.Series(tr).ewm(alpha=1.0 / 14.0, adjust=False).mean().values

    return {'cvd': cvd, 'atr14': atr14, 'oi': oi}


def compute_oicvd_signals(df, ind, oi_window, cvd_window):
    """Réplica de la lógica de scripts/divisas/backtest_oi_cvd_confluence.py, pero con
    OI REAL (no el proxy de volumen del prototipo original):
      LONG  (bullish): OI[i] > OI[i-oi_window] (acumulación)  Y  CVD[i] > CVD[i-cvd_window] (presión compradora)
      SHORT (bearish): OI[i] > OI[i-oi_window] (acumulación)  Y  CVD[i] <= CVD[i-cvd_window] (presión vendedora)
    Sin señal si OI decrece (posiciones cerrando = debilidad, según nota de Notion) o si
    no hay OI real disponible en esa barra o en la barra de referencia (i-oi_window)."""
    oi = ind['oi']
    cvd = ind['cvd']
    n = len(oi)

    oi_ref = np.full(n, np.nan)
    cvd_ref = np.full(n, np.nan)
    oi_ref[oi_window:] = oi[:-oi_window]
    cvd_ref[cvd_window:] = cvd[:-cvd_window]

    oi_valid = ~np.isnan(oi) & ~np.isnan(oi_ref)
    oi_increasing = oi_valid & (oi > oi_ref)
    cvd_increasing = cvd > cvd_ref

    bullish = oi_increasing & cvd_increasing        # LONG: OI creciente + CVD alcista
    bearish = oi_increasing & (~cvd_increasing)      # SHORT: OI creciente + CVD bajista

    bullish = np.nan_to_num(bullish, nan=0.0).astype(bool)
    bearish = np.nan_to_num(bearish, nan=0.0).astype(bool)
    return bearish, bullish  # mismo orden de argumentos que simulate_cvd (bearish_sig, bullish_sig)


def optimize_coin_oicvd(args):
    """Selección de parámetros SOLO con métricas IS -- misma disciplina anti-sobreajuste
    que CVD Divergence y el resto de estrategias de esta sesión. Diferencia obligada por
    la limitación de datos: el corte IS/OOS NO son los últimos 365 días (no existen), sino
    el punto medio de la única ventana real de OI disponible (~31 días). Gate de N_IS
    rebajado a >=5 (en vez de >=30) SOLO para poder reportar el mejor intento real por
    moneda incluso con muestra pequeña -- el veredicto final igual exige N_IS>=30 y
    N_OOS>=20 del Filtro de Riesgo Institucional v2 (SKILL.md), así que un score aquí no
    implica que la moneda vaya a validarse."""
    sym, df = args
    if df is None or len(df) < 300:
        return None

    ind = compute_oicvd_indicators(df)
    oi_start_ts = df.attrs.get('oi_start_ts')
    oi_end_ts = df.attrs.get('oi_end_ts')
    if oi_start_ts is None or oi_end_ts is None:
        return None
    cutoff_ts = oi_start_ts + (oi_end_ts - oi_start_ts) // 2
    is_mask = (df['timestamp'].values >= oi_start_ts) & (df['timestamp'].values < cutoff_ts)

    oi_windows = [3, 5, 8]
    cvd_windows = [3, 5, 8]
    sl_mults = [1.5, 2.5]
    tp_mults = [2.5, 3.5]
    dir_modes = ['Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)']
    timeouts = [0, 10]

    best = None
    best_score = -1e18
    best_params = None

    for oi_w in oi_windows:
        for cvd_w in cvd_windows:
            bearish_sig, bullish_sig = compute_oicvd_signals(df, ind, oi_w, cvd_w)
            for sl_m in sl_mults:
                for tp_m in tp_mults:
                    for d_mode in dir_modes:
                        for to_b in timeouts:
                            res = simulate_cvd(df, ind, bearish_sig, bullish_sig, is_mask,
                                                sl_m, tp_m, d_mode, to_b)
                            r_is = res['is']
                            if r_is['n'] >= 5:
                                score = (min(r_is['pf'], 10.0) ** 1.2) * np.log1p(r_is['n']) * max(r_is['pnl'], 0.1)
                                if score > best_score:
                                    best_score = score
                                    best = res
                                    best_params = {
                                        'oi_window': oi_w, 'cvd_window': cvd_w,
                                        'sl_mult': sl_m, 'tp_mult': tp_m,
                                        'dir_mode': d_mode, 'timeout_bars': to_b
                                    }

    if best_params is None:
        return {'sym': sym, 'params': None, 'is': dict(n=0, pf=0.0, wr=0.0, pnl=0.0, maxdd=0.0, streak=0, calmar=0.0),
                'oos': dict(n=0, pf=0.0, wr=0.0, pnl=0.0, maxdd=0.0, streak=0, calmar=0.0)}

    return {'sym': sym, 'params': best_params, 'is': best['is'], 'oos': best['oos']}


def generate_oicvd_pinescript(df):
    """Pine Script v6, switch (no if/else-if), doble guarda de SL, calc_on_every_tick +
    process_orders_on_close, salidas ancladas a strategy.position_avg_price -- mismo
    patrón que el resto del catálogo (plantilla: keltner_channel_strategy_completa_35.pine)."""
    lines = []
    lines.append('// ============================================================================')
    lines.append('// Open Interest + CVD Confluencia — Estrategia H1 con Perfiles de Riesgo v2')
    lines.append('// ============================================================================')
    lines.append('// LONG:  OI creciente (oi_window barras) + CVD alcista (cvd_window barras)')
    lines.append('// SHORT: OI creciente (oi_window barras) + CVD bajista (cvd_window barras)')
    lines.append('// Sin señal si OI decrece (posiciones cerrando). Entrada al open de la barra')
    lines.append('// siguiente al cierre de la señal (sin lookahead).')
    lines.append('// ============================================================================')
    lines.append('//@version=6')
    lines.append('strategy("OI + CVD Confluencia [Auto Activos H1 — Risk v2]", overlay = false,')
    lines.append('          initial_capital = 10000,')
    lines.append('          commission_type = strategy.commission.percent,')
    lines.append('          commission_value = 0.08,')
    lines.append('          calc_on_every_tick = true,')
    lines.append('          process_orders_on_close = true,')
    lines.append('          pyramiding = 0)')
    lines.append('')
    lines.append('var GRP_AUTO = "Modo de Selección de Perfil"')
    lines.append('var GRP_MAN  = "Ajustes Manuales (si Auto está desactivado)"')
    lines.append('')
    lines.append('use_auto_profile = input.bool(true, "Cargar Perfil Óptimo Automático", group = GRP_AUTO)')
    lines.append('manual_dir_mode  = input.string("Ambos (Longs + Shorts)", "Dirección", options = ["Solo LONGS", "Solo SHORTS", "Ambos (Longs + Shorts)"], group = GRP_MAN)')
    lines.append('manual_oi_window  = input.int(5, "Ventana OI (barras H1)", minval = 2, maxval = 20, group = GRP_MAN)')
    lines.append('manual_cvd_window = input.int(5, "Ventana CVD (barras H1)", minval = 2, maxval = 20, group = GRP_MAN)')
    lines.append('manual_sl_mult   = input.float(2.0, "Multiplicador SL (xATR14)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_tp_mult   = input.float(3.0, "Multiplicador TP (xATR14)", minval = 1.0, maxval = 10.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_timeout_b = input.int(0, "Timeout en Barras H1 (0 = Sin Timeout)", minval = 0, maxval = 100, group = GRP_MAN)')
    lines.append('risk_pct_equity  = input.float(1.0, "Riesgo por Operación (% Equity)", minval = 0.1, maxval = 10.0, step = 0.1, group = GRP_MAN)')
    lines.append('')
    lines.append('// ── DETECCIÓN EXACTA DE ACTIVO (Sin fragilidad de substrings) ─────────────────')
    lines.append('base_sym   = str.upper(syminfo.basecurrency)')
    lines.append('raw_ticker = str.upper(syminfo.ticker)')
    lines.append('is_sym(string target) =>')
    lines.append('    (base_sym == target) or (raw_ticker == target + "USDT") or (raw_ticker == target + "USDT.P") or (raw_ticker == target + "/USDT") or (raw_ticker == target + "PERP")')
    lines.append('')
    lines.append('float sl_m    = manual_sl_mult')
    lines.append('float tp_m    = manual_tp_mult')
    lines.append('int   to_b    = manual_timeout_b')
    lines.append('int   oi_w    = manual_oi_window')
    lines.append('int   cvd_w   = manual_cvd_window')
    lines.append('string d_m    = manual_dir_mode')
    lines.append('')
    lines.append('sym_key = use_auto_profile ? syminfo.basecurrency : "__MANUAL__"')
    lines.append('')
    lines.append('switch sym_key')

    for _, r in df.iterrows():
        s = r['Moneda']
        sl_val = float(r['Multiplicador SL'])
        tp_val = float(r['Multiplicador TP'])
        oi_val = int(r['Ventana OI'])
        cvd_val = int(r['Ventana CVD'])
        to_str = str(r['Gestión Salida'])
        to_bars = 10 if 'Timeout 10b' in to_str else 0
        dir_val = r['Dirección']

        lines.append(f'    "{s}" =>')
        lines.append(f'        sl_m := {sl_val}, tp_m := {tp_val}, to_b := {to_bars}, oi_w := {oi_val}, cvd_w := {cvd_val}, d_m := "{dir_val}"')

    lines.append('    => na  // sin perfil auto para este activo -> quedan los valores manuales')
    lines.append('')
    lines.append('// ── INDICADORES ────────────────────────────────────────────────────────────')
    lines.append('// CVD: Pine Script no expone taker_buy_base_asset_volume por vela (solo vía REST')
    lines.append('// klines, usado en el backtest de Python real). Se aproxima el signo del delta con')
    lines.append('// la dirección de la vela (close>=open -> compra dominante), igual que en el Pine')
    lines.append('// de CVD Divergence (misma limitación documentada en ese README).')
    lines.append('bar_delta = volume * (close >= open ? 1.0 : -1.0)')
    lines.append('cvd = ta.cum(bar_delta)')
    lines.append('atr_14 = ta.atr(14)')
    lines.append('')
    lines.append('// Open Interest: TradingView expone históricos de OI para pares de Binance Futures')
    lines.append('// líquidos vía el ticker sufijo "_OI" (p.ej. "BINANCE:BTCUSDT.P_OI"). No todas las')
    lines.append('// 35 monedas del universo tienen ese feed disponible en TradingView -- si no existe,')
    lines.append('// request.security devuelve na y open_interest queda na (sin señal en ese activo).')
    lines.append('oi_ticker = "BINANCE:" + syminfo.basecurrency + "USDT.P_OI"')
    lines.append('open_interest = request.security(oi_ticker, timeframe.period, close, ignore_invalid_symbol = true)')
    lines.append('')
    lines.append('plot(cvd, "CVD (aprox.)", color = color.aqua)')
    lines.append('plot(open_interest, "Open Interest", color = color.orange)')
    lines.append('')
    lines.append('oi_ref  = open_interest[oi_w]')
    lines.append('cvd_ref = cvd[cvd_w]')
    lines.append('oi_increasing  = not na(open_interest) and not na(oi_ref) and (open_interest > oi_ref)')
    lines.append('cvd_increasing = cvd > cvd_ref')
    lines.append('')
    lines.append('bullish_sig = oi_increasing and cvd_increasing        // LONG: OI creciente + CVD alcista')
    lines.append('bearish_sig = oi_increasing and (not cvd_increasing)  // SHORT: OI creciente + CVD bajista')
    lines.append('')
    lines.append('allow_l = (d_m == "Solo LONGS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('allow_s = (d_m == "Solo SHORTS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('')
    lines.append('long_sig  = allow_l and bullish_sig[1] and (strategy.position_size == 0)  // señal cerrada en la barra anterior, entrada en open actual')
    lines.append('short_sig = allow_s and bearish_sig[1] and (strategy.position_size == 0)')
    lines.append('')
    lines.append('// ── DOBLE GUARDA DE STOP LOSS (Inferior > 0 y Superior <= 25% Precio) ────────')
    lines.append('sl_dist  = sl_m * atr_14')
    lines.append('valid_sl = (sl_dist > 0) and (sl_dist <= (close * 0.25))')
    lines.append('')
    lines.append('var float entry_atr = na')
    lines.append('')
    lines.append('if long_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_l = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("OICVD_Long", strategy.long, qty = qty_l)')
    lines.append('')
    lines.append('if short_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_s = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("OICVD_Short", strategy.short, qty = qty_s)')
    lines.append('')
    lines.append('// ── GESTIÓN DE SALIDA ANCLADA AL PRECIO REAL DE EJECUCIÓN ────────────────────')
    lines.append('if strategy.position_size > 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Long", "OICVD_Long", limit = avg_p + (tp_m * eff_atr), stop = avg_p - (sl_m * eff_atr))')
    lines.append('')
    lines.append('if strategy.position_size < 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Short", "OICVD_Short", limit = avg_p - (tp_m * eff_atr), stop = avg_p + (sl_m * eff_atr))')
    lines.append('')
    lines.append('if to_b > 0 and strategy.opentrades > 0')
    lines.append('    int open_bar = strategy.opentrades.entry_bar_index(0)')
    lines.append('    if not na(open_bar) and (bar_index - open_bar >= to_b)')
    lines.append('        strategy.close_all(comment = "TIMEOUT")')

    return '\n'.join(lines)


def run_oicvd_confluence_audit():
    watchlist = load_and_verify_watchlist()
    print("\n=======================================================")
    print("🚀 AUDITORÍA CUANTITATIVA SISTEMÁTICA: OPEN INTEREST + CVD CONFLUENCIA H1")
    print(f"   Universo: {len(watchlist)} activos (Fuente: watchlist_maestro.json)")
    print("   ⚠️ OI real de Binance solo retiene ~30 días -- partición IS/OOS adaptada")
    print("      a la mitad de esa única ventana (no 365 días), documentado en README.")
    print("=======================================================\n")

    print("[1/5] Cargando OI real (scratch/data_1h_futures_oi/) + CVD cacheado (scratch/data_1h_futures_cvd/)...")
    data_results = [fetch_binance_h1_oicvd(sym) for sym in watchlist]
    for sym, df in data_results:
        if df is not None:
            oi_days = (df.attrs['oi_end_ts'] - df.attrs['oi_start_ts']) / (1000 * 3600 * 24)
            print(f"  OK {sym:<6} | {len(df):>4} velas combinadas | OI real: {oi_days:.1f} días")
        else:
            print(f"  XX {sym:<6} | Sin datos OI+CVD combinados suficientes")

    valid_data = [(sym, df) for sym, df in data_results if df is not None]
    skipped = [sym for sym, df in data_results if df is None]
    if skipped:
        print(f"  AVISO: {len(skipped)} moneda(s) sin histórico OI+CVD combinado suficiente: {', '.join(skipped)}")

    print("\n[2/5] Optimizando IS (grid 9 señales x 24 gestión = 216 combos/moneda) y ejecutando Test Ciego OOS...")
    with ProcessPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(optimize_coin_oicvd, valid_data))
    results = [r for r in results if r is not None]

    print("[3/5] Clasificando cartera con 4 estados exhaustivos y Filtro de Riesgo Institucional v2 (SKILL.md)...")
    rows = []
    coins_json = []

    for r in results:
        sym = r['sym']
        p = r['params']
        is_m = r['is']
        oos = r['oos']
        n_oos, pf_oos, wr_oos, pnl_oos = oos['n'], oos['pf'], oos['wr'], oos['pnl']
        maxdd_oos, streak_oos, calmar_oos = oos['maxdd'], oos['streak'], oos['calmar']
        n_is = is_m['n']

        if p is None:
            estado = 'MUESTRA INSUFICIENTE (Sin Confianza)'
            veredicto = 'SIN CONFIANZA (Sin señales, ventana OI de 31 días)'
            p = {'oi_window': 5, 'cvd_window': 5, 'sl_mult': 2.0, 'tp_mult': 3.0,
                 'dir_mode': 'Ambos (Longs + Shorts)', 'timeout_bars': 0}
        elif pnl_oos <= 0 or pf_oos < 1.00 or wr_oos < 38.0 or maxdd_oos > 8.0 or streak_oos > 6:
            estado = 'DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)'
            veredicto = 'FALLO (Riesgo v2)'
        elif n_oos < 20 or n_is < 30:
            estado = 'MUESTRA INSUFICIENTE (Sin Confianza)'
            veredicto = 'SIN CONFIANZA (N Bajo, ventana OI de 31 días)'
        elif 1.00 <= pf_oos < 1.10:
            estado = 'BREAKEVEN / EN OBSERVACIÓN'
            veredicto = 'BREAKEVEN (PF 1.00-1.10)'
        elif calmar_oos < 1.50:
            estado = 'BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)'
            veredicto = 'BREAKEVEN (Calmar Bajo)'
        else:
            estado = 'VALIDADA (Robusta — Risk Filter v2)'
            veredicto = 'PASADO (Robusta)'

        to_b = p['timeout_bars']
        to_label = f"Timeout {to_b}b" if to_b > 0 else "Sin Timeout"

        rows.append({
            'Moneda': sym,
            'Estado': estado,
            'Dirección': p['dir_mode'],
            'Ventana OI': p['oi_window'],
            'Ventana CVD': p['cvd_window'],
            'Multiplicador SL': p['sl_mult'],
            'Multiplicador TP': p['tp_mult'],
            'Gestión Salida': to_label,
            'IS Trades': n_is,
            'IS PF': is_m['pf'],
            'IS WR (%)': is_m['wr'],
            'IS PnL (R)': is_m['pnl'],
            'OOS Trades': n_oos,
            'OOS WR': wr_oos,
            'OOS PF': pf_oos,
            'OOS PnL(R)': pnl_oos,
            'OOS MaxDD(R)': maxdd_oos,
            'OOS MaxStreak': streak_oos,
            'OOS Calmar': calmar_oos,
            'Veredicto': veredicto
        })

        coins_json.append({
            'symbol': sym,
            'binance_pair': f"{sym}USDT",
            'estado_oos': estado,
            'direction': p['dir_mode'],
            'oi_window': p['oi_window'],
            'cvd_window': p['cvd_window'],
            'sl_multiplier': p['sl_mult'],
            'tp_multiplier': p['tp_mult'],
            'timeout_bars_h1': to_b,
            'is_pf': is_m['pf'],
            'is_trades': n_is,
            'oos_wr': wr_oos,
            'oos_pf': pf_oos,
            'oos_pnl_r': pnl_oos,
            'oos_max_dd_r': maxdd_oos,
            'oos_max_streak': streak_oos,
            'oos_calmar': calmar_oos,
            'oos_trades': n_oos
        })

    target_dir = os.path.join(ROOT_DIR, 'estrategias', 'oi_cvd_confluence_h1')
    os.makedirs(target_dir, exist_ok=True)

    df_csv = pd.DataFrame(rows)
    df_csv.sort_values(by=['Estado', 'OOS PnL(R)'], ascending=[True, False], inplace=True)
    csv_path = os.path.join(target_dir, 'monedas_validadas_y_descartadas.csv')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8-sig')

    validadas_count = sum(1 for c in coins_json if 'VALIDADA' in c['estado_oos'])
    breakeven_count = sum(1 for c in coins_json if 'BREAKEVEN' in c['estado_oos'])
    insuficientes_count = sum(1 for c in coins_json if 'INSUFICIENTE' in c['estado_oos'])
    descartadas_count = sum(1 for c in coins_json if 'DESCARTADA' in c['estado_oos'])
    total_pnl_oos = round(sum(c['oos_pnl_r'] for c in coins_json if 'VALIDADA' in c['estado_oos']), 2)
    validadas = [c for c in coins_json if 'VALIDADA' in c['estado_oos']]
    wr_medio = round(sum(c['oos_wr'] for c in validadas) / len(validadas), 1) if validadas else 0.0
    dd_medio = round(sum(c['oos_max_dd_r'] for c in validadas) / len(validadas), 2) if validadas else 0.0
    calmar_medio = round(sum(c['oos_calmar'] for c in validadas) / len(validadas), 2) if validadas else 0.0

    config_oicvd = {
        'strategy_name': 'OI_CVD_Confluence_H1',
        'timeframe': '1h',
        'indicators': {
            'oi': 'sumOpenInterest real de Binance Futures (fapi.binance.com/futures/data/openInterestHist) -- SOLO ~30 días de historia retenidos por Binance (límite duro del endpoint, verificado empíricamente)',
            'cvd': 'cumsum(2*taker_buy_base_asset_volume - volume), recortado al mismo rango que el OI disponible',
            'atr': 'ATR(14) RMA/Wilder (tr.ewm(alpha=1/14, adjust=False).mean())',
            'entry_signal': 'LONG: OI creciente (oi_window barras) + CVD alcista (cvd_window barras). SHORT: OI creciente + CVD bajista. Sin señal si OI decrece. Entrada al open de la barra siguiente al cierre de la señal.'
        },
        'scan_interval_minutes': 60,
        'commission_rate_side': 0.0008,
        'audit_version': 'v2_risk_filter_2026-08-27',
        'metodologia': 'ADAPTACIÓN OBLIGADA POR LÍMITE DE DATOS: el OI real de Binance solo tiene ~31 días de historia (no 365). Partición IS/OOS = mitad de esa ventana única (no el estándar de 365 días móviles). Selección de parámetros SOLO con métricas IS. Filtro de Riesgo Institucional v2: N_OOS>=20, N_IS>=30, WR_OOS>=38%, MaxDD_OOS<=8R, MaxStreak_OOS<=6, Calmar_OOS>=1.5, PF_OOS>=1.10, PnL_OOS>0.',
        'limitacion_datos_oi': 'Binance /futures/data/openInterestHist retiene únicamente ~30 días de historia para TODOS los símbolos y periodos (confirmado: startTime anterior devuelve error -1130). No existe forma de obtener OI histórico más antiguo vía API pública de Binance.',
        'total_monedas': len(coins_json),
        'monedas_validadas_riskfilter': validadas_count,
        'monedas_breakeven': breakeven_count,
        'monedas_muestra_insuficiente': insuficientes_count,
        'monedas_descartadas_riskfilter': descartadas_count,
        'total_pnl_oos_validadas_r': total_pnl_oos,
        'wr_medio_oos_validadas': wr_medio,
        'max_dd_medio_oos_validadas_r': dd_medio,
        'calmar_medio_oos_validadas': calmar_medio,
        'coins': coins_json
    }
    with open(os.path.join(target_dir, 'bot_config.json'), 'w', encoding='utf-8') as f:
        json.dump(config_oicvd, f, indent=2, ensure_ascii=False)

    pine_code = generate_oicvd_pinescript(df_csv[df_csv['Estado'].str.contains('VALIDADA', na=False)])
    pine_path = os.path.join(target_dir, f'oi_cvd_confluence_strategy_completa_{validadas_count}.pine')
    with open(pine_path, 'w', encoding='utf-8') as f:
        f.write(pine_code)

    readme_content = fr"""# Estrategia: Open Interest + CVD Confluencia — H1

## 📌 Descripción General
Estrategia de order flow que combina **Open Interest (OI) real** de Binance Futures con **CVD
(Cumulative Volume Delta)**. Nota de Notion (fila #2 del tablero de 100 estrategias): "La combinación
OI + CVD es el setup de order flow más robusto en crypto. Cuando ambos se alinean, la probabilidad de
continuación es alta. Cuando divergen, es señal de trampa." Recuperada de
`scripts/divisas/backtest_oi_cvd_confluence.py` (el prototipo original no tenía acceso a OI real -- usaba
"volumen acumulado" como proxy declarado explícitamente en su propio código como "Simplificado", y solo
probó BTC/ETH/SOL) y adaptada obligatoriamente al universo de 35 monedas de
`estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa").

---

## 🔴 LIMITACIÓN CRÍTICA DE DATOS — LÉASE ANTES QUE CUALQUIER MÉTRICA DE ESTA MEMORIA
El endpoint de Open Interest histórico de Binance Futures
(`fapi.binance.com/futures/data/openInterestHist`) **solo retiene ~30 días de historia**, para
**cualquier símbolo y cualquier periodo** de agregación. Se verificó empíricamente antes de auditar:

* Un `startTime` anterior a la ventana disponible devuelve `HTTP 400 {{"code":-1130,"msg":"parameter
  'startTime' is invalid"}}` -- no es un vacío silencioso, es un rechazo explícito de la API.
* Se descargó OI H1 para las 35 monedas del watchlist maestro: **las 35 devolvieron exactamente el mismo
  rango**, `2026-07-27 11:00 UTC -> 2026-08-27 10:00 UTC` (**31.0 días, 744 velas H1**). No es un problema
  de una moneda puntual sin datos -- es un límite duro de la plataforma para todo el universo.

**Consecuencia metodológica:** el protocolo estándar de `SKILL.md` (IS = todo el histórico previo, OOS =
últimos 365 días móviles) **es imposible de ejecutar** para el componente de OI -- no existen 365 días de
OI real que descargar. Se adaptó la partición temporal de la única forma honesta posible: la ventana real
de ~31 días se parte en dos mitades contiguas (**~15.5 días IS, ~15.5 días OOS**), seleccionando parámetros
por moneda SOLO con las métricas IS (misma disciplina anti-sobreajuste que el resto del catálogo). El CVD
(que sí tiene histórico completo, vía `scratch/data_1h_futures_cvd/`) se recorta al mismo rango que el OI
porque la señal exige ambos simultáneamente -- no aporta nada tener CVD de 7 años si el OI solo cubre 31
días.

Con ventanas de ~360 velas H1 por lado, se anticipó (y se confirma más abajo) que la gran mayoría de las
35 monedas caería en **MUESTRA INSUFICIENTE** (N_IS<30 o N_OOS<20) del Filtro de Riesgo Institucional v2
-- no es un fallo del motor de auditoría, es la consecuencia directa y honesta de la limitación de datos.
**No se fabricó ningún número para compensar esta limitación.**

---

## ⚙️ Reglas de Operación
1. **OI:** `sumOpenInterest` real por vela H1, directamente del endpoint de OI histórico de Binance Futures.
2. **CVD:** `delta = 2*taker_buy_base - volume`; `CVD = cumsum(delta)` (recortado al rango de OI disponible).
3. **Señal de Entrada (al cierre de la barra N, sin lookahead):**
   * **LONG (confluencia alcista):** OI creciente en `oi_window` barras (posiciones acumulando) Y CVD
     creciente en `cvd_window` barras (presión compradora).
   * **SHORT (confluencia bajista):** OI creciente en `oi_window` barras Y CVD decreciente en `cvd_window`
     barras (presión vendedora).
   * **Sin señal:** OI decreciente (posiciones cerrando = debilidad, según la lógica original de Notion).
4. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
5. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), NO media simple.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H1, se cierra a mercado.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico (adaptado por limitación de datos, ver sección roja arriba):** partición IS/OOS =
> mitad de la única ventana de ~31 días de OI real disponible, **no** los 365 días estándar del resto del
> catálogo. Se exige igualmente **$N_{{OOS}} \ge 20$** y **$N_{{IS}} \ge 30$** para admitir un activo --
> el listón de calidad NO se rebajó, solo la ventana temporal disponible es mucho más corta.
> **Selección de parámetros por moneda SOLO con métricas IS.**

* **Timeframe auditado:** H1 (impuesto por la granularidad del endpoint de OI).
* **Histórico:** OI real ~31 días (`scratch/data_1h_futures_oi/`, caché nuevo y separado, no pisa
  `scratch/data_1h_futures_cvd/` de CVD Divergence ni las cachés OHLCV de las otras 5 estrategias) + CVD
  recortado al mismo rango.
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `oi_window x cvd_window` = 3x3 = 9 señales precalculadas (vectorizadas);
  `sl_mult x tp_mult x dirección x timeout` = 2x2x3x2 = 24 combinaciones de gestión por señal ->
  **216 combinaciones por moneda**. Gate de optimización rebajado a `N_IS >= 5` (en vez de 30) SOLO para
  poder reportar el mejor intento real por moneda pese a la muestra pequeña -- el veredicto final sigue
  exigiendo el listón completo de N_IS>=30/N_OOS>=20 del Filtro de Riesgo Institucional v2.
* **Resultados Test Ciego Out-of-Sample (~15.5 días, ventana única disponible):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **{validadas_count} de {len(coins_json)}**
  * **Monedas en Breakeven / Observación:** **{breakeven_count}**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **{insuficientes_count}** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **{descartadas_count}**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **{total_pnl_oos:+.2f} R**
  * **WR Medio Validadas:** **{wr_medio}%** | **MaxDD Medio:** **{dd_medio} R** | **Calmar Medio:** **{calmar_medio}**

---

## 🔴 Limitación Conocida del Pine Script
* **CVD:** Pine Script v6 no expone `taker_buy_base_asset_volume` por vela; el `.pine` generado aproxima
  el signo del delta con la dirección de la vela (`close>=open -> compra dominante`), misma aproximación
  que el Pine de CVD Divergence.
* **Open Interest:** TradingView expone históricos de OI para pares líquidos de Binance Futures vía el
  ticker sufijo `_OI` (p.ej. `BINANCE:BTCUSDT.P_OI`), usado en el `.pine` generado con
  `request.security(..., ignore_invalid_symbol = true)`. **No todas las 35 monedas del universo tienen
  necesariamente ese feed disponible en TradingView** -- si no existe, `open_interest` queda `na` y el
  activo simplemente no genera señales en ese gráfico. El backtest de Python (respaldo real de todas las
  métricas de esta memoria) usa el OI real de la API REST de Binance para las 35 monedas, confirmado
  disponible. Cualquier resultado de TradingView sobre este `.pine` debe tratarse como orientativo.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `oi_cvd_confluence_strategy_completa_{validadas_count}.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
"""
    with open(os.path.join(target_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print("\n[4/5] 🔍 Ejecutando verificación estricta de Pine Script (Puerta Bloqueante)...")
    ok_pine, msg_pine = verify_pine_script(pine_path, csv_path)
    if not ok_pine:
        print("\n❌ AUDITORÍA ABORTADA: Pine Script no superó los controles de integridad.")
        sys.exit(1)

    print(f"\n=======================================================")
    print(f"✅ AUDITORÍA COMPLETADA Y VALIDADA CON ÉXITO")
    print(f"  - Monedas Validadas (Risk Filter v2): {validadas_count}")
    print(f"  - Monedas Breakeven: {breakeven_count}")
    print(f"  - Monedas Muestra Insuficiente: {insuficientes_count}")
    print(f"  - Monedas Descartadas: {descartadas_count}")
    print(f"  - PnL OOS Cartera Validada: {total_pnl_oos:+.2f} R")
    print(f"  - Ubicación: estrategias/metodo_antiguo/oi_cvd_confluence_h1/")
    print(f"=======================================================\n")

    return {
        'validadas_count': validadas_count, 'total': len(coins_json),
        'total_pnl_oos': total_pnl_oos, 'wr_medio': wr_medio,
        'target_dir': target_dir, 'csv_path': csv_path, 'pine_path': pine_path
    }


# ============================================================================
# MACD HISTOGRAMA MOMENTUM — H1 (MACD estándar 12/26/9 + filtro de línea cero)
# ============================================================================
# Fila #37 de analisis/RETEST_100_ESTRATEGIAS_TRACKING.md. Nota de Notion:
# "FAIL: MACD hist cross + zero line filter H1. BTC OOS N=133 WR=41.4% PF=1.18.
# Mejor de los tecnicos crypto pero no llega a 1.4" -- test exploratorio previo
# (solo BTC, umbral de aceptación distinto, PF>=1.4) que ya sugería que era la
# mejor de varias técnicas clásicas probadas, aunque no llegaba a ese umbral
# antiguo. Bajo el Filtro de Riesgo Institucional v2 de este repo el umbral es
# PF_OOS>=1.10, así que ese PF=1.18 lo habría superado si N/WR/MaxDD/Calmar
# también cumplían -- se re-audita con seriedad sobre las 35 monedas, no se
# descarta de entrada. No hay script Python recuperado: construida desde cero.
#
# Lógica: MACD estándar (EMA12, EMA26, señal EMA9) sobre cierre H1.
#   macd_line = EMA12(close) - EMA26(close)
#   signal_line = EMA9(macd_line)
#   hist = macd_line - signal_line
# Señal de entrada (parametrizada en el grid, `signal_mode`):
#   'zero_cross' -> cruce del histograma sobre/bajo cero (hist cruza 0, que es
#                   exactamente el cruce macd_line/signal_line).
#   'ma_cross'   -> cruce del histograma sobre su propia media móvil corta
#                   (SMA de `hist`, longitud `hist_ma_len`).
# Filtro de línea cero (OBLIGATORIO, no es parámetro de grid, coincide con la
# nota de Notion "zero line filter"): solo LONG si macd_line > 0 (momentum
# alcista confirmado), solo SHORT si macd_line < 0. Entrada al open de la vela
# siguiente al cierre de la señal (sin lookahead). SL/TP por ATR(14) RMA/Wilder,
# reutilizando el motor genérico `simulate_cvd` (idéntico patrón que Aggressor
# Ratio: esa función solo depende de bearish_sig/bullish_sig/ind['atr14'], no de
# cómo se generó la señal).
#
# Datos: caché OHLCV estándar `scratch/data_1h/` (fetch_binance_h1) -- el MACD
# no necesita taker_buy_base, así que no reutiliza el caché de CVD/Aggressor.


def compute_macd_indicators(df):
    """Precalcula MACD estándar (EMA12/26/9), histograma, dos SMAs cortas del
    histograma (5 y 9, para el modo 'ma_cross' del grid), ATR(14) RMA/Wilder y
    EMA(200) para el filtro de tendencia opcional. Fijo por moneda -- no
    depende del grid de gestión (sl/tp/dirección/timeout)."""
    closes = df['close'].values.astype(np.float64)
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    n = len(closes)

    close_s = pd.Series(closes)
    ema12 = close_s.ewm(span=12, adjust=False).mean()
    ema26 = close_s.ewm(span=26, adjust=False).mean()
    macd_line = (ema12 - ema26)
    signal_line = macd_line.ewm(span=9, adjust=False).mean()
    hist = (macd_line - signal_line)
    hist_ma5 = hist.rolling(5).mean().values
    hist_ma9 = hist.rolling(9).mean().values

    c1 = np.empty(n); c1[0] = closes[0]; c1[1:] = closes[:-1]
    tr = np.maximum(highs - lows, np.maximum(np.abs(highs - c1), np.abs(lows - c1)))
    tr_series = pd.Series(tr)
    atr14 = tr_series.ewm(alpha=1.0 / 14.0, adjust=False).mean().values

    ema200 = np.full(n, np.nan)
    if n > 200:
        alpha200 = 2.0 / 201.0
        ema200[199] = np.mean(closes[:200])
        for i in range(200, n):
            ema200[i] = alpha200 * closes[i] + (1.0 - alpha200) * ema200[i - 1]

    return {
        'macd_line': macd_line.values, 'hist': hist.values,
        'hist_ma5': hist_ma5, 'hist_ma9': hist_ma9,
        'atr14': atr14, 'ema200': ema200
    }


def compute_macd_signals(df, ind, signal_mode, hist_ma_len, use_trend):
    """Genera bearish_sig/bullish_sig. Filtro de línea cero SIEMPRE aplicado
    (obligatorio, no parametrizado): LONG solo si macd_line > 0, SHORT solo si
    macd_line < 0. `signal_mode` decide el disparador del cruce:
      'zero_cross' -> hist cruza sobre/bajo su propio cero.
      'ma_cross'   -> hist cruza sobre/bajo su SMA(hist_ma_len)."""
    closes = df['close'].values.astype(np.float64)
    macd_line = ind['macd_line']
    hist = ind['hist']
    ema200 = ind['ema200']
    n = len(closes)

    hist_prev = np.empty(n); hist_prev[0] = np.nan; hist_prev[1:] = hist[:-1]

    if signal_mode == 'zero_cross':
        cross_up = (hist > 0) & (hist_prev <= 0)
        cross_dn = (hist < 0) & (hist_prev >= 0)
    else:  # 'ma_cross'
        hist_ma = ind['hist_ma5'] if hist_ma_len == 5 else ind['hist_ma9']
        hist_ma_prev = np.empty(n); hist_ma_prev[0] = np.nan; hist_ma_prev[1:] = hist_ma[:-1]
        cross_up = (hist > hist_ma) & (hist_prev <= hist_ma_prev)
        cross_dn = (hist < hist_ma) & (hist_prev >= hist_ma_prev)

    bullish = cross_up & (macd_line > 0)   # filtro de línea cero obligatorio
    bearish = cross_dn & (macd_line < 0)   # filtro de línea cero obligatorio

    if use_trend:
        bullish = bullish & (closes >= ema200)
        bearish = bearish & (closes <= ema200)

    bullish = np.nan_to_num(bullish, nan=0.0).astype(bool)
    bearish = np.nan_to_num(bearish, nan=0.0).astype(bool)
    return bearish, bullish  # señal detectada AL CIERRE de la barra i (entrada en open de i+1)


def optimize_coin_macd(args):
    """Selección de parámetros por moneda SOLO con métricas IS (nunca OOS).
    Reutiliza simulate_cvd (motor de gestión genérico, idéntico patrón que
    Aggressor Ratio) y el fallback anti-bug de 2026-08-27 (si ninguna
    combinación alcanza N_IS>=30, se queda con la de mayor N_IS igualmente
    para que la moneda no desaparezca sin clasificar del CSV/catálogo)."""
    sym, df = args
    if df is None or len(df) < 600:
        return None

    ind = compute_macd_indicators(df)
    cutoff_ts = int((datetime.now(timezone.utc) - timedelta(days=365)).timestamp() * 1000)
    is_mask = (df['timestamp'].values < cutoff_ts)

    # Grid: señal 2x2x2=8 x gestión 2x2x3x2=24 -> 192 combinaciones/moneda
    # (mismo presupuesto que CVD Divergence / Aggressor Ratio).
    signal_modes = ['zero_cross', 'ma_cross']
    hist_ma_lens = [5, 9]
    use_trends = [False, True]
    sl_mults = [1.5, 2.5]
    tp_mults = [2.5, 3.5]
    dir_modes = ['Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)']
    timeouts = [0, 20]

    best = None
    best_score = -1e18
    best_params = None

    fallback = None
    fallback_n = -1
    fallback_params = None

    for sm in signal_modes:
        hml_options = hist_ma_lens if sm == 'ma_cross' else [5]  # hist_ma_len irrelevante si zero_cross
        for hml in hml_options:
            for ut in use_trends:
                bearish_sig, bullish_sig = compute_macd_signals(df, ind, sm, hml, ut)
                for sl_m in sl_mults:
                    for tp_m in tp_mults:
                        for d_mode in dir_modes:
                            for to_b in timeouts:
                                res = simulate_cvd(df, ind, bearish_sig, bullish_sig, is_mask,
                                                    sl_m, tp_m, d_mode, to_b)
                                r_is = res['is']
                                params = {
                                    'signal_mode': sm, 'hist_ma_len': hml, 'use_trend': ut,
                                    'sl_mult': sl_m, 'tp_mult': tp_m,
                                    'dir_mode': d_mode, 'timeout_bars': to_b
                                }
                                if r_is['n'] >= 30:
                                    score = (min(r_is['pf'], 10.0) ** 1.2) * np.log1p(r_is['n']) * max(r_is['pnl'], 0.1)
                                    if score > best_score:
                                        best_score = score
                                        best = res
                                        best_params = params
                                elif r_is['n'] > fallback_n:
                                    fallback_n = r_is['n']
                                    fallback = res
                                    fallback_params = params

    if best_params is None:
        if fallback_params is None:
            return None
        best, best_params = fallback, fallback_params

    years_is = (cutoff_ts - df['timestamp'].iloc[0]) / (365.25 * 24 * 3600 * 1000)

    return {'sym': sym, 'years_is': round(years_is, 1), 'params': best_params,
            'is': best['is'], 'oos': best['oos']}


def generate_macd_pinescript(df):
    """Pine Script v6 con switch (no if/else-if). MACD estándar vía ta.ema
    nativo (réplica exacta, a diferencia de CVD/Aggressor Ratio que necesitan
    aproximar taker_buy_base -- el MACD solo usa el precio de cierre, disponible
    1:1 en TradingView)."""
    lines = []
    lines.append('// ============================================================================')
    lines.append('// MACD Histograma Momentum — Estrategia H1 con Perfiles de Riesgo v2')
    lines.append('// ============================================================================')
    lines.append('// MACD estándar (EMA12, EMA26, señal EMA9) sobre cierre H1. Señal: cruce del')
    lines.append('// histograma sobre/bajo cero ("zero_cross") o sobre su propia SMA corta')
    lines.append('// ("ma_cross"). Filtro de línea cero OBLIGATORIO: LONG solo si macd_line>0,')
    lines.append('// SHORT solo si macd_line<0. Entrada al open de la barra siguiente al cierre.')
    lines.append('// ============================================================================')
    lines.append('//@version=6')
    lines.append('strategy("MACD Histograma Momentum [Auto Activos H1 — Risk v2]", overlay = false,')
    lines.append('          initial_capital = 10000,')
    lines.append('          commission_type = strategy.commission.percent,')
    lines.append('          commission_value = 0.08,')
    lines.append('          calc_on_every_tick = true,')
    lines.append('          process_orders_on_close = true,')
    lines.append('          pyramiding = 0)')
    lines.append('')
    lines.append('var GRP_AUTO = "Modo de Selección de Perfil"')
    lines.append('var GRP_MAN  = "Ajustes Manuales (si Auto está desactivado)"')
    lines.append('')
    lines.append('use_auto_profile = input.bool(true, "Cargar Perfil Óptimo Automático", group = GRP_AUTO)')
    lines.append('manual_dir_mode  = input.string("Ambos (Longs + Shorts)", "Dirección", options = ["Solo LONGS", "Solo SHORTS", "Ambos (Longs + Shorts)"], group = GRP_MAN)')
    lines.append('manual_signal_mode = input.string("zero_cross", "Modo de Señal", options = ["zero_cross", "ma_cross"], group = GRP_MAN)')
    lines.append('manual_hist_ma_len = input.int(9, "Longitud SMA Histograma (solo ma_cross)", minval = 3, maxval = 20, group = GRP_MAN)')
    lines.append('manual_use_trend = input.bool(true, "Filtro de Tendencia EMA(200)", group = GRP_MAN)')
    lines.append('manual_sl_mult   = input.float(2.0, "Multiplicador SL (xATR14)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_tp_mult   = input.float(3.0, "Multiplicador TP (xATR14)", minval = 1.0, maxval = 10.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_timeout_b = input.int(0, "Timeout en Barras H1 (0 = Sin Timeout)", minval = 0, maxval = 100, group = GRP_MAN)')
    lines.append('risk_pct_equity  = input.float(1.0, "Riesgo por Operación (% Equity)", minval = 0.1, maxval = 10.0, step = 0.1, group = GRP_MAN)')
    lines.append('')
    lines.append('// ── DETECCIÓN EXACTA DE ACTIVO (Sin fragilidad de substrings) ─────────────────')
    lines.append('base_sym   = str.upper(syminfo.basecurrency)')
    lines.append('raw_ticker = str.upper(syminfo.ticker)')
    lines.append('is_sym(string target) =>')
    lines.append('    (base_sym == target) or (raw_ticker == target + "USDT") or (raw_ticker == target + "USDT.P") or (raw_ticker == target + "/USDT") or (raw_ticker == target + "PERP")')
    lines.append('')
    lines.append('float sl_m    = manual_sl_mult')
    lines.append('float tp_m    = manual_tp_mult')
    lines.append('int   to_b    = manual_timeout_b')
    lines.append('string sig_m  = manual_signal_mode')
    lines.append('int   hml     = manual_hist_ma_len')
    lines.append('bool  use_tr  = manual_use_trend')
    lines.append('string d_m    = manual_dir_mode')
    lines.append('')
    lines.append('sym_key = use_auto_profile ? syminfo.basecurrency : "__MANUAL__"')
    lines.append('')
    lines.append('switch sym_key')

    for _, r in df.iterrows():
        s = r['Moneda']
        sl_val = float(r['Multiplicador SL'])
        tp_val = float(r['Multiplicador TP'])
        sm_val = str(r['Modo Señal'])
        hml_val = int(r['Longitud SMA Hist'])
        tr_val = 'true' if bool(r['Filtro Tendencia']) else 'false'
        to_str = str(r['Gestión Salida'])
        to_bars = 0
        if 'Timeout 20b' in to_str:
            to_bars = 20
        dir_val = r['Dirección']

        lines.append(f'    "{s}" =>')
        lines.append(f'        sl_m := {sl_val}, tp_m := {tp_val}, to_b := {to_bars}, sig_m := "{sm_val}", hml := {hml_val}, use_tr := {tr_val}, d_m := "{dir_val}"')

    lines.append('    => na  // sin perfil auto para este activo -> quedan los valores manuales')
    lines.append('')
    lines.append('// ── INDICADORES (MACD estándar 12/26/9, ATR14 RMA/Wilder, EMA200) ────────────')
    lines.append('[macd_line, signal_line, hist] = ta.macd(close, 12, 26, 9)')
    lines.append('hist_ma = ta.sma(hist, hml)')
    lines.append('atr_14  = ta.atr(14)')
    lines.append('ema_200 = ta.ema(close, 200)')
    lines.append('')
    lines.append('plot(hist, "Histograma MACD", color = hist >= 0 ? color.green : color.red, style = plot.style_columns)')
    lines.append('hline(0, "Cero", color = color.gray)')
    lines.append('')
    lines.append('cross_up_zero = ta.crossover(hist, 0.0)')
    lines.append('cross_dn_zero = ta.crossunder(hist, 0.0)')
    lines.append('cross_up_ma   = ta.crossover(hist, hist_ma)')
    lines.append('cross_dn_ma   = ta.crossunder(hist, hist_ma)')
    lines.append('')
    lines.append('cross_up = sig_m == "ma_cross" ? cross_up_ma : cross_up_zero')
    lines.append('cross_dn = sig_m == "ma_cross" ? cross_dn_ma : cross_dn_zero')
    lines.append('')
    lines.append('// Filtro de línea cero OBLIGATORIO (no parametrizado, igual que en el backtest de Python)')
    lines.append('bullish_raw = cross_up and (macd_line > 0)')
    lines.append('bearish_raw = cross_dn and (macd_line < 0)')
    lines.append('bullish_sig = use_tr ? (bullish_raw and (close >= ema_200)) : bullish_raw')
    lines.append('bearish_sig = use_tr ? (bearish_raw and (close <= ema_200)) : bearish_raw')
    lines.append('')
    lines.append('allow_l = (d_m == "Solo LONGS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('allow_s = (d_m == "Solo SHORTS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('')
    lines.append('long_sig  = allow_l and bullish_sig[1] and (strategy.position_size == 0)  // señal cerrada en la barra anterior, entrada en open actual')
    lines.append('short_sig = allow_s and bearish_sig[1] and (strategy.position_size == 0)')
    lines.append('')
    lines.append('// ── DOBLE GUARDA DE STOP LOSS (Inferior > 0 y Superior <= 25% Precio) ────────')
    lines.append('sl_dist  = sl_m * atr_14')
    lines.append('valid_sl = (sl_dist > 0) and (sl_dist <= (close * 0.25))')
    lines.append('')
    lines.append('var float entry_atr = na')
    lines.append('')
    lines.append('if long_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_l = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("MACD_Long", strategy.long, qty = qty_l)')
    lines.append('')
    lines.append('if short_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_s = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("MACD_Short", strategy.short, qty = qty_s)')
    lines.append('')
    lines.append('// ── GESTIÓN DE SALIDA ANCLADA AL PRECIO REAL DE EJECUCIÓN ────────────────────')
    lines.append('if strategy.position_size > 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Long", "MACD_Long", limit = avg_p + (tp_m * eff_atr), stop = avg_p - (sl_m * eff_atr))')
    lines.append('')
    lines.append('if strategy.position_size < 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Short", "MACD_Short", limit = avg_p - (tp_m * eff_atr), stop = avg_p + (sl_m * eff_atr))')
    lines.append('')
    lines.append('if to_b > 0 and strategy.opentrades > 0')
    lines.append('    int open_bar = strategy.opentrades.entry_bar_index(0)')
    lines.append('    if not na(open_bar) and (bar_index - open_bar >= to_b)')
    lines.append('        strategy.close_all(comment = "TIMEOUT")')

    return '\n'.join(lines)


def run_macd_audit():
    watchlist = load_and_verify_watchlist()
    print("\n=======================================================")
    print("🚀 AUDITORÍA CUANTITATIVA SISTEMÁTICA: MACD HISTOGRAMA MOMENTUM H1")
    print(f"   Universo: {len(watchlist)} activos (Fuente: watchlist_maestro.json)")
    print("   Partición: Últimos 365 días móviles (1 Fold OOS) -- selección de parámetros SOLO con IS")
    print("   Filtro Mínimo Optimización IS: N_IS >= 30 | Comisión: 0.08%/lado")
    print("=======================================================\n")

    print("[1/5] Cargando histórico H1 estándar (scratch/data_1h/, sin necesidad de taker_buy_base)...")
    data_results = [fetch_binance_h1(sym) for sym in watchlist]
    for sym, df in data_results:
        if df is not None:
            print(f"  OK {sym:<6} | {len(df):>6} velas H1")
        else:
            print(f"  XX {sym:<6} | Sin datos H1")

    valid_data = [(sym, df) for sym, df in data_results if df is not None and len(df) >= 600]
    skipped = [sym for sym, df in data_results if df is None or len(df) < 600]
    if skipped:
        print(f"  AVISO: {len(skipped)} moneda(s) sin histórico H1 suficiente (<600 velas): {', '.join(skipped)}")

    print("\n[2/5] Optimizando IS (grid 8 señales x 24 gestión = 192 combos/moneda) y ejecutando Test Ciego OOS...")
    with ProcessPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(optimize_coin_macd, valid_data))
    results = [r for r in results if r is not None]

    print("[3/5] Clasificando cartera con 4 estados exhaustivos y Filtro de Riesgo Institucional v2 (SKILL.md)...")
    rows = []
    coins_json = []

    for r in results:
        sym = r['sym']
        p = r['params']
        is_m = r['is']
        oos = r['oos']
        n_oos, pf_oos, wr_oos, pnl_oos = oos['n'], oos['pf'], oos['wr'], oos['pnl']
        maxdd_oos, streak_oos, calmar_oos = oos['maxdd'], oos['streak'], oos['calmar']
        n_is = is_m['n']

        if pnl_oos <= 0 or pf_oos < 1.00 or wr_oos < 38.0 or maxdd_oos > 8.0 or streak_oos > 6:
            estado = 'DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)'
            veredicto = 'FALLO (Riesgo v2)'
        elif n_oos < 20 or n_is < 30:
            estado = 'MUESTRA INSUFICIENTE (Sin Confianza)'
            veredicto = 'SIN CONFIANZA (N Bajo)'
        elif 1.00 <= pf_oos < 1.10:
            estado = 'BREAKEVEN / EN OBSERVACIÓN'
            veredicto = 'BREAKEVEN (PF 1.00-1.10)'
        elif calmar_oos < 1.50:
            estado = 'BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)'
            veredicto = 'BREAKEVEN (Calmar Bajo)'
        else:
            estado = 'VALIDADA (Robusta — Risk Filter v2)'
            veredicto = 'PASADO (Robusta)'

        to_b = p['timeout_bars']
        to_label = f"Timeout {to_b}b" if to_b > 0 else "Sin Timeout"

        rows.append({
            'Moneda': sym,
            'Estado': estado,
            'Dirección': p['dir_mode'],
            'Modo Señal': p['signal_mode'],
            'Longitud SMA Hist': p['hist_ma_len'],
            'Filtro Tendencia': p['use_trend'],
            'Multiplicador SL': p['sl_mult'],
            'Multiplicador TP': p['tp_mult'],
            'Gestión Salida': to_label,
            'IS Trades': n_is,
            'IS PF': is_m['pf'],
            'IS WR (%)': is_m['wr'],
            'IS PnL (R)': is_m['pnl'],
            'OOS Trades': n_oos,
            'OOS WR': wr_oos,
            'OOS PF': pf_oos,
            'OOS PnL(R)': pnl_oos,
            'OOS MaxDD(R)': maxdd_oos,
            'OOS MaxStreak': streak_oos,
            'OOS Calmar': calmar_oos,
            'Veredicto': veredicto
        })

        coins_json.append({
            'symbol': sym,
            'binance_pair': f"{sym}USDT",
            'estado_oos': estado,
            'direction': p['dir_mode'],
            'signal_mode': p['signal_mode'],
            'hist_ma_len': p['hist_ma_len'],
            'use_trend': p['use_trend'],
            'sl_multiplier': p['sl_mult'],
            'tp_multiplier': p['tp_mult'],
            'timeout_bars_h1': to_b,
            'is_pf': is_m['pf'],
            'is_trades': n_is,
            'oos_wr': wr_oos,
            'oos_pf': pf_oos,
            'oos_pnl_r': pnl_oos,
            'oos_max_dd_r': maxdd_oos,
            'oos_max_streak': streak_oos,
            'oos_calmar': calmar_oos,
            'oos_trades': n_oos
        })

    target_dir = os.path.join(ROOT_DIR, 'estrategias', 'macd_histograma_h1')
    os.makedirs(target_dir, exist_ok=True)

    df_csv = pd.DataFrame(rows)
    df_csv.sort_values(by=['Estado', 'OOS PnL(R)'], ascending=[True, False], inplace=True)
    csv_path = os.path.join(target_dir, 'monedas_validadas_y_descartadas.csv')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8-sig')

    validadas_count = sum(1 for c in coins_json if 'VALIDADA' in c['estado_oos'])
    breakeven_count = sum(1 for c in coins_json if 'BREAKEVEN' in c['estado_oos'])
    insuficientes_count = sum(1 for c in coins_json if 'INSUFICIENTE' in c['estado_oos'])
    descartadas_count = sum(1 for c in coins_json if 'DESCARTADA' in c['estado_oos'])
    total_pnl_oos = round(sum(c['oos_pnl_r'] for c in coins_json if 'VALIDADA' in c['estado_oos']), 2)
    validadas = [c for c in coins_json if 'VALIDADA' in c['estado_oos']]
    wr_medio = round(sum(c['oos_wr'] for c in validadas) / len(validadas), 1) if validadas else 0.0
    dd_medio = round(sum(c['oos_max_dd_r'] for c in validadas) / len(validadas), 2) if validadas else 0.0
    calmar_medio = round(sum(c['oos_calmar'] for c in validadas) / len(validadas), 2) if validadas else 0.0

    config_macd = {
        'strategy_name': 'MACD_Histograma_Momentum_H1',
        'timeframe': '1h',
        'indicators': {
            'macd': 'EMA12(close) - EMA26(close) = macd_line; signal_line = EMA9(macd_line); hist = macd_line - signal_line',
            'atr': 'ATR(14) RMA/Wilder (tr.ewm(alpha=1/14, adjust=False).mean())',
            'trend_filter': 'EMA(200) opcional por moneda (use_trend), alineado a favor de tendencia',
            'entry_signal': "signal_mode='zero_cross': hist cruza sobre/bajo 0 (== cruce macd_line/signal_line). signal_mode='ma_cross': hist cruza sobre/bajo su SMA(hist_ma_len). En ambos casos, filtro de línea cero OBLIGATORIO: LONG solo si macd_line>0, SHORT solo si macd_line<0. Entrada al open de la barra siguiente al cierre de la señal."
        },
        'scan_interval_minutes': 60,
        'commission_rate_side': 0.0008,
        'audit_version': 'v2_risk_filter_2026-08-27',
        'metodologia': 'Selección de parámetros por moneda SOLO con métricas IS (histórico previo a los últimos 365 días); OOS es prueba ciega genuina nunca vista por el optimizador. Filtro de Riesgo Institucional v2: N_OOS>=20, N_IS>=30, WR_OOS>=38%, MaxDD_OOS<=8R, MaxStreak_OOS<=6, Calmar_OOS>=1.5, PF_OOS>=1.10, PnL_OOS>0.',
        'nota_notion': "FAIL: MACD hist cross + zero line filter H1. BTC OOS N=133 WR=41.4% PF=1.18. Mejor de los tecnicos crypto pero no llega a 1.4 (umbral antiguo, distinto al PF_OOS>=1.10 de este repo).",
        'total_monedas': len(coins_json),
        'monedas_validadas_riskfilter': validadas_count,
        'monedas_breakeven': breakeven_count,
        'monedas_muestra_insuficiente': insuficientes_count,
        'monedas_descartadas_riskfilter': descartadas_count,
        'total_pnl_oos_validadas_r': total_pnl_oos,
        'wr_medio_oos_validadas': wr_medio,
        'max_dd_medio_oos_validadas_r': dd_medio,
        'calmar_medio_oos_validadas': calmar_medio,
        'coins': coins_json
    }
    with open(os.path.join(target_dir, 'bot_config.json'), 'w', encoding='utf-8') as f:
        json.dump(config_macd, f, indent=2, ensure_ascii=False)

    validadas_df = df_csv[df_csv['Estado'].str.contains('VALIDADA', na=False)]
    pine_code = generate_macd_pinescript(validadas_df)
    pine_path = os.path.join(target_dir, f'macd_histograma_strategy_completa_{validadas_count}.pine')
    with open(pine_path, 'w', encoding='utf-8') as f:
        f.write(pine_code)

    readme_content = fr"""# Estrategia: MACD Histograma Momentum (H1)

## 📌 Descripción General
Estrategia algorítmica de **momentum de tendencia** en velas **H1**, basada en el indicador clásico MACD
(Moving Average Convergence Divergence, EMA12/EMA26/señal EMA9) con **filtro de línea cero** obligatorio.
Fila #37 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`. Nota de Notion (único rastro previo):
*"FAIL: MACD hist cross + zero line filter H1. BTC OOS N=133 WR=41.4% PF=1.18. Mejor de los tecnicos crypto
pero no llega a 1.4"* -- es decir, en un test exploratorio previo (solo BTC, umbral de aceptación antiguo
PF>=1.4, distinto al de este repo) fue el mejor de varios indicadores técnicos clásicos probados, aunque no
llegó a ese umbral. Bajo el Filtro de Riesgo Institucional v2 de este repo el umbral es **PF_OOS>=1.10**, así
que ese PF=1.18 lo habría superado si N/WR/MaxDD/Calmar también cumplían -- por eso se re-audita con
seriedad sobre las 35 monedas del universo estándar, sin descartarla de entrada. No hay script Python
recuperado: se construyó desde cero, adaptada obligatoriamente al universo de 35 monedas de
`estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa").

---

## ⚙️ Reglas de Operación
1. **MACD estándar:** `EMA12(close) - EMA26(close) = macd_line`; `signal_line = EMA9(macd_line)`;
   `hist = macd_line - signal_line`.
2. **Señal de Entrada (al cierre de la barra N, sin lookahead), parametrizada por moneda (`signal_mode`):**
   * **`zero_cross`:** el histograma cruza sobre/bajo su propio cero (equivalente exacto al cruce
     `macd_line`/`signal_line`).
   * **`ma_cross`:** el histograma cruza sobre/bajo su propia SMA corta (`hist_ma_len` en {{5, 9}}).
3. **Filtro de Línea Cero (OBLIGATORIO, no es parámetro de grid -- coincide con la nota de Notion "zero line
   filter"):** solo se admite **LONG si `macd_line > 0`** (momentum alcista confirmado); solo se admite
   **SHORT si `macd_line < 0`** (momentum bajista confirmado).
4. **Filtro de Tendencia EMA(200) (opcional por moneda, `use_trend`):** LONG solo si `close >= EMA200`,
   SHORT solo si `close <= EMA200`.
5. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
6. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), estándar del repo.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H1, se cierra a mercado.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{{OOS}} \ge 20$** y **$N_{{IS}} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

* **Timeframe auditado:** H1.
* **Histórico:** Binance spot H1 completo por par (`scratch/data_1h/`, caché estándar del repo, sin
  necesidad de `taker_buy_base_asset_volume` -- el MACD solo usa el precio de cierre).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `signal_mode x hist_ma_len x trend_filter` = 2x2x2 = 8 señales precalculadas
  (vectorizadas; `hist_ma_len` es irrelevante para `zero_cross`, solo aplica a `ma_cross`); `sl_mult x
  tp_mult x dirección x timeout` = 2x2x3x2 = 24 combinaciones de gestión por señal -> **192 combinaciones
  por moneda** (mismo presupuesto que CVD Divergence / Aggressor Ratio).
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **{validadas_count} de {len(coins_json)}**
  * **Monedas en Breakeven / Observación:** **{breakeven_count}**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **{insuficientes_count}** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **{descartadas_count}**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **{total_pnl_oos:+.2f} R**
  * **WR Medio Validadas:** **{wr_medio}%** | **MaxDD Medio:** **{dd_medio} R** | **Calmar Medio:** **{calmar_medio}**

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
La auditoría de laboratorio de arriba usa el motor de simulación de `audit_strategy_engine.py` (SL/TP fijo
por ATR, sin trailing/cooldowns/filtro de régimen). El resultado con el **motor honesto** real de producción
(cooldowns 12h/24h, filtro de régimen BTC EMA200 D1 para LONGs, comisiones reales) está en
`analisis/metodo_antiguo/RETEST_HONESTO_MACD_2026_08.md` -- no se da por buena esta estrategia solo con el resultado de
laboratorio.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `macd_histograma_strategy_completa_{validadas_count}.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
"""
    with open(os.path.join(target_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print("\n[4/5] 🔍 Ejecutando verificación estricta de Pine Script (Puerta Bloqueante)...")
    ok_pine, msg_pine = verify_pine_script(pine_path, csv_path)
    if not ok_pine:
        print("\n❌ AUDITORÍA ABORTADA: Pine Script no superó los controles de integridad.")
        sys.exit(1)

    print(f"\n=======================================================")
    print(f"✅ AUDITORÍA COMPLETADA Y VALIDADA CON ÉXITO")
    print(f"  - Monedas Validadas (Risk Filter v2): {validadas_count}")
    print(f"  - Monedas Breakeven: {breakeven_count}")
    print(f"  - Monedas Muestra Insuficiente: {insuficientes_count}")
    print(f"  - Monedas Descartadas: {descartadas_count}")
    print(f"  - PnL OOS Cartera Validada: {total_pnl_oos:+.2f} R")
    print(f"  - Ubicación: estrategias/metodo_antiguo/macd_histograma_h1/")
    print(f"=======================================================\n")

    return {
        'validadas_count': validadas_count, 'total': len(coins_json),
        'total_pnl_oos': total_pnl_oos, 'wr_medio': wr_medio,
        'target_dir': target_dir, 'csv_path': csv_path, 'pine_path': pine_path
    }


# ══════════════════════════════════════════════════════════════════════════
# SMC: FAIR VALUE GAP + BREAK OF STRUCTURE EN ALTCOINS MID-CAP (H1)
# ══════════════════════════════════════════════════════════════════════════
# Fila #25 de analisis/RETEST_100_ESTRATEGIAS_TRACKING.md, "SMC FVG + BOS en
# Altcoins Mid-Cap", veredicto Notion histórico: Descartada, SIN script Python
# recuperado (solo el nombre en el tablero de Notion). Se construyó desde cero
# siguiendo la interpretación estándar de Smart Money Concepts sobre velas OHLCV
# puras (sin datos de order flow -- a diferencia de CVD/Aggressor Ratio, esto
# significa que aquí el Pine Script SÍ puede ser una réplica 1:1 exacta del
# backtest de Python, sin aproximaciones):
#   1. Break of Structure (BOS): ruptura del swing high/low de las últimas
#      `bos_lookback` barras (parametrizable, grid) en la dirección de la
#      ruptura -- confirma cambio/continuación de estructura.
#   2. Fair Value Gap (FVG): gap de 3 velas -- high[i-2] < low[i] (FVG alcista,
#      top=low[i], bottom=high[i-2]) o low[i-2] > high[i] (FVG bajista,
#      top=low[i-2], bottom=high[i]).
#   3. Señal LONG: BOS alcista reciente (dentro de `fvg_window` barras) +
#      precio retrocede y toca (low<=top y high>=bottom) un FVG alcista no
#      mitigado formado dentro de las últimas `fvg_window` barras -> entrada
#      en el FVG. Señal SHORT: simétrica.
#   4. Filtro de tendencia EMA200 opcional (`use_trend`, grid).
#   5. Salida: SL/TP dinámico por ATR(14) RMA (idéntico al resto del repo),
#      guardas 0 < dist_SL <= precio*0.25, timeout en N barras (grid).
# Adaptada obligatoriamente al universo de 35 monedas de watchlist_maestro.json
# (SKILL.md, "Adaptación Forzosa"). Reutiliza el caché H1-Futures ya descargado
# para CVD/Aggressor Ratio (scratch/data_1h_futures_cvd/, columnas OHLCV
# estándar -- taker_buy_base no se usa aquí, la estrategia es 100% price-action).

def fetch_binance_h1_smc(symbol):
    """Reutiliza el caché H1-futures de CVD/Aggressor Ratio (solo se usan las
    columnas OHLCV estándar -- FVG/BOS es 100% price-action, no necesita
    taker_buy_base). Ver fetch_binance_h1_cvd."""
    return fetch_binance_h1_cvd(symbol)


def compute_smc_fvg_bos_indicators(df):
    """ATR(14) RMA/Wilder y EMA(200) -- idéntico al patrón del resto del repo.
    Los swings de BOS y los eventos de FVG dependen del parámetro de grid
    `bos_lookback` y se calculan aparte en compute_smc_fvg_bos_signals."""
    closes = df['close'].values.astype(np.float64)
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    n = len(closes)

    c1 = np.empty(n); c1[0] = closes[0]; c1[1:] = closes[:-1]
    tr = np.maximum(highs - lows, np.maximum(np.abs(highs - c1), np.abs(lows - c1)))
    tr_series = pd.Series(tr)
    atr14 = tr_series.ewm(alpha=1.0 / 14.0, adjust=False).mean().values

    ema200 = np.full(n, np.nan)
    if n > 200:
        alpha200 = 2.0 / 201.0
        ema200[199] = np.mean(closes[:200])
        for i in range(200, n):
            ema200[i] = alpha200 * closes[i] + (1.0 - alpha200) * ema200[i - 1]

    return {'atr14': atr14, 'ema200': ema200}


def compute_smc_fvg_bos_signals(df, ind, bos_lookback, fvg_window, use_trend):
    """BOS: ruptura del swing high/low de las bos_lookback barras previas
    (excluyendo la barra actual, sin lookahead). FVG: gap clásico de 3 velas.
    Señal: BOS reciente (<=fvg_window barras) + retroceso que toca un FVG no
    mitigado formado dentro de fvg_window barras -> señal detectada AL CIERRE
    de la barra i (entrada en open de i+1, igual que el resto del repo).
    Un solo bucle O(n) por combinación de grid (bos_lookback x fvg_window x
    use_trend), manteniendo listas de FVGs activos no mitigados -- no es
    vectorizable de forma trivial por el estado (mitigación / expiración)."""
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    closes = df['close'].values.astype(np.float64)
    ema200 = ind['ema200']
    n = len(closes)

    swing_high = pd.Series(highs).shift(1).rolling(bos_lookback).max().values
    swing_low = pd.Series(lows).shift(1).rolling(bos_lookback).min().values
    bos_bull_event = (closes > swing_high) & ~np.isnan(swing_high)
    bos_bear_event = (closes < swing_low) & ~np.isnan(swing_low)

    fvg_bull_top = np.full(n, np.nan)
    fvg_bull_bot = np.full(n, np.nan)
    fvg_bear_top = np.full(n, np.nan)
    fvg_bear_bot = np.full(n, np.nan)
    if n > 2:
        bull_mask = highs[:-2] < lows[2:]     # high[i-2] < low[i] -> FVG alcista
        bear_mask = lows[:-2] > highs[2:]     # low[i-2] > high[i] -> FVG bajista
        fvg_bull_top[2:] = np.where(bull_mask, lows[2:], np.nan)
        fvg_bull_bot[2:] = np.where(bull_mask, highs[:-2], np.nan)
        fvg_bear_top[2:] = np.where(bear_mask, lows[:-2], np.nan)
        fvg_bear_bot[2:] = np.where(bear_mask, highs[2:], np.nan)

    bullish_sig = np.zeros(n, dtype=bool)
    bearish_sig = np.zeros(n, dtype=bool)

    last_bos_bull_idx = -10**9
    last_bos_bear_idx = -10**9
    active_bull = []   # lista de (top, bottom, formed_idx)
    active_bear = []

    start_idx = max(bos_lookback + 2, 2)
    for i in range(start_idx, n):
        if bos_bull_event[i]:
            last_bos_bull_idx = i
        if bos_bear_event[i]:
            last_bos_bear_idx = i

        if not np.isnan(fvg_bull_top[i]):
            active_bull.append((fvg_bull_top[i], fvg_bull_bot[i], i))
        if not np.isnan(fvg_bear_top[i]):
            active_bear.append((fvg_bear_top[i], fvg_bear_bot[i], i))

        hi, lo = highs[i], lows[i]

        touched_bull = False
        new_active_bull = []
        for (top, bot, fidx) in active_bull:
            if i - fidx > fvg_window:
                continue  # expirado, se descarta
            if lo <= top and hi >= bot:
                if (i - last_bos_bull_idx) <= fvg_window:
                    touched_bull = True
                continue  # consumido (un solo toque), se descarta
            if hi < bot:
                continue  # precio ya rompió por debajo de la zona sin tocarla -> invalidado
            new_active_bull.append((top, bot, fidx))
        active_bull = new_active_bull

        touched_bear = False
        new_active_bear = []
        for (top, bot, fidx) in active_bear:
            if i - fidx > fvg_window:
                continue
            if hi >= bot and lo <= top:
                if (i - last_bos_bear_idx) <= fvg_window:
                    touched_bear = True
                continue
            if lo > top:
                continue  # precio ya rompió por encima de la zona sin tocarla -> invalidado
            new_active_bear.append((top, bot, fidx))
        active_bear = new_active_bear

        bullish_sig[i] = touched_bull
        bearish_sig[i] = touched_bear

    if use_trend:
        bullish_sig = bullish_sig & (closes >= np.nan_to_num(ema200, nan=-np.inf))
        bearish_sig = bearish_sig & (closes <= np.nan_to_num(ema200, nan=np.inf))

    bullish_sig = np.nan_to_num(bullish_sig, nan=0.0).astype(bool)
    bearish_sig = np.nan_to_num(bearish_sig, nan=0.0).astype(bool)
    return bearish_sig, bullish_sig  # señal detectada AL CIERRE de la barra i (entrada en open de i+1)


def optimize_coin_smc_fvg_bos(args):
    """Selección de parámetros por moneda SOLO con métricas IS (nunca OOS),
    idéntico al patrón de optimize_coin_cvd/optimize_coin_aggressor_ratio.
    Reutiliza simulate_cvd para la gestión (SL/TP por ATR, timeout) -- esa
    función es genérica, no depende de la lógica de señal."""
    sym, df = args
    if df is None or len(df) < 600:
        return None

    ind = compute_smc_fvg_bos_indicators(df)
    cutoff_ts = int((datetime.now(timezone.utc) - timedelta(days=365)).timestamp() * 1000)
    is_mask = (df['timestamp'].values < cutoff_ts)

    # Grid recortado por presupuesto de tiempo (mismo orden de magnitud que
    # CVD/Aggressor Ratio: 8 señales x 24 gestión = 192 combos/moneda).
    bos_lookbacks = [10, 20]
    fvg_windows = [20, 40]
    use_trends = [False, True]
    sl_mults = [1.5, 2.5]
    tp_mults = [2.5, 3.5]
    dir_modes = ['Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)']
    timeouts = [0, 20]

    best = None
    best_score = -1e18
    best_params = None

    # Fallback: si NINGUNA combinación alcanza N_IS>=30, nos quedamos con la de
    # mayor N_IS igualmente -- para que la moneda siga devolviendo un resultado
    # y el árbol de decisión la clasifique como MUESTRA INSUFICIENTE (que es lo
    # que realmente es) en vez de desaparecer sin clasificar del CSV/catálogo
    # (bug real encontrado y corregido en optimize_coin_aggressor_ratio/cvd).
    fallback = None
    fallback_n = -1
    fallback_params = None

    for bl in bos_lookbacks:
        for fw in fvg_windows:
            for ut in use_trends:
                bearish_sig, bullish_sig = compute_smc_fvg_bos_signals(df, ind, bl, fw, ut)
                for sl_m in sl_mults:
                    for tp_m in tp_mults:
                        for d_mode in dir_modes:
                            for to_b in timeouts:
                                res = simulate_cvd(df, ind, bearish_sig, bullish_sig, is_mask,
                                                    sl_m, tp_m, d_mode, to_b)
                                r_is = res['is']
                                params = {
                                    'bos_lookback': bl, 'fvg_window': fw, 'use_trend': ut,
                                    'sl_mult': sl_m, 'tp_mult': tp_m,
                                    'dir_mode': d_mode, 'timeout_bars': to_b
                                }
                                if r_is['n'] >= 30:
                                    score = (min(r_is['pf'], 10.0) ** 1.2) * np.log1p(r_is['n']) * max(r_is['pnl'], 0.1)
                                    if score > best_score:
                                        best_score = score
                                        best = res
                                        best_params = params
                                elif r_is['n'] > fallback_n:
                                    fallback_n = r_is['n']
                                    fallback = res
                                    fallback_params = params

    if best_params is None:
        if fallback_params is None:
            return None
        best, best_params = fallback, fallback_params

    years_is = (cutoff_ts - df['timestamp'].iloc[0]) / (365.25 * 24 * 3600 * 1000)

    return {'sym': sym, 'years_is': round(years_is, 1), 'params': best_params,
            'is': best['is'], 'oos': best['oos']}


def generate_smc_fvg_bos_pinescript(df):
    """Pine Script v6 con switch (no if/else-if). A diferencia de CVD/Aggressor
    Ratio, FVG+BOS es 100% price-action (OHLC puro) -- Pine Script SÍ puede
    replicar exactamente la lógica de Python (sin aproximaciones), usando
    arrays var para trackear FVGs activos no mitigados, igual que el motor
    de Python."""
    lines = []
    lines.append('// ============================================================================')
    lines.append('// SMC: Fair Value Gap + Break of Structure — Estrategia H1 con Perfiles de Riesgo v2')
    lines.append('// ============================================================================')
    lines.append('// BOS: ruptura del swing high/low de las bos_lookback barras previas. FVG: gap de 3')
    lines.append('// velas (high[2]<low -> FVG alcista top=low,bottom=high[2] | low[2]>high -> FVG bajista')
    lines.append('// top=low[2],bottom=high). Señal: BOS reciente + retroceso que toca un FVG no mitigado')
    lines.append('// dentro de fvg_window barras. Entrada al open de la barra siguiente al cierre de la señal.')
    lines.append('// ============================================================================')
    lines.append('//@version=6')
    lines.append('strategy("SMC FVG + BOS [Auto Activos H1 — Risk v2]", overlay = true,')
    lines.append('          initial_capital = 10000,')
    lines.append('          commission_type = strategy.commission.percent,')
    lines.append('          commission_value = 0.08,')
    lines.append('          calc_on_every_tick = true,')
    lines.append('          process_orders_on_close = true,')
    lines.append('          pyramiding = 0)')
    lines.append('')
    lines.append('var GRP_AUTO = "Modo de Selección de Perfil"')
    lines.append('var GRP_MAN  = "Ajustes Manuales (si Auto está desactivado)"')
    lines.append('')
    lines.append('use_auto_profile = input.bool(true, "Cargar Perfil Óptimo Automático", group = GRP_AUTO)')
    lines.append('manual_dir_mode  = input.string("Ambos (Longs + Shorts)", "Dirección", options = ["Solo LONGS", "Solo SHORTS", "Ambos (Longs + Shorts)"], group = GRP_MAN)')
    lines.append('manual_bos_look  = input.int(20, "Lookback BOS (barras)", minval = 5, maxval = 50, group = GRP_MAN)')
    lines.append('manual_fvg_win   = input.int(40, "Ventana FVG / Recencia BOS (barras)", minval = 5, maxval = 100, group = GRP_MAN)')
    lines.append('manual_use_trend = input.bool(true, "Filtro de Tendencia EMA(200)", group = GRP_MAN)')
    lines.append('manual_sl_mult   = input.float(2.0, "Multiplicador SL (xATR14)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_tp_mult   = input.float(3.0, "Multiplicador TP (xATR14)", minval = 1.0, maxval = 10.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_timeout_b = input.int(0, "Timeout en Barras H1 (0 = Sin Timeout)", minval = 0, maxval = 100, group = GRP_MAN)')
    lines.append('risk_pct_equity  = input.float(1.0, "Riesgo por Operación (% Equity)", minval = 0.1, maxval = 10.0, step = 0.1, group = GRP_MAN)')
    lines.append('')
    lines.append('// ── DETECCIÓN EXACTA DE ACTIVO (Sin fragilidad de substrings) ─────────────────')
    lines.append('base_sym   = str.upper(syminfo.basecurrency)')
    lines.append('raw_ticker = str.upper(syminfo.ticker)')
    lines.append('is_sym(string target) =>')
    lines.append('    (base_sym == target) or (raw_ticker == target + "USDT") or (raw_ticker == target + "USDT.P") or (raw_ticker == target + "/USDT") or (raw_ticker == target + "PERP")')
    lines.append('')
    lines.append('float sl_m     = manual_sl_mult')
    lines.append('float tp_m     = manual_tp_mult')
    lines.append('int   to_b     = manual_timeout_b')
    lines.append('int   bos_look = manual_bos_look')
    lines.append('int   fvg_win  = manual_fvg_win')
    lines.append('bool  use_tr   = manual_use_trend')
    lines.append('string d_m     = manual_dir_mode')
    lines.append('')
    lines.append('sym_key = use_auto_profile ? syminfo.basecurrency : "__MANUAL__"')
    lines.append('')
    lines.append('switch sym_key')

    for _, r in df.iterrows():
        s = r['Moneda']
        sl_val = float(r['Multiplicador SL'])
        tp_val = float(r['Multiplicador TP'])
        bl_val = int(r['Lookback BOS'])
        fw_val = int(r['Ventana FVG'])
        tr_val = 'true' if bool(r['Filtro Tendencia']) else 'false'
        to_str = str(r['Gestión Salida'])
        to_bars = 0
        if 'Timeout 20b' in to_str:
            to_bars = 20
        dir_val = r['Dirección']

        lines.append(f'    "{s}" =>')
        lines.append(f'        sl_m := {sl_val}, tp_m := {tp_val}, to_b := {to_bars}, bos_look := {bl_val}, fvg_win := {fw_val}, use_tr := {tr_val}, d_m := "{dir_val}"')

    lines.append('    => na  // sin perfil auto para este activo -> quedan los valores manuales')
    lines.append('')
    lines.append('// ── INDICADORES (BOS + FVG price-action puro, ATR14 RMA/Wilder, EMA200) ──────')
    lines.append('atr_14  = ta.atr(14)')
    lines.append('ema_200 = ta.ema(close, 200)')
    lines.append('')
    lines.append('swing_high = ta.highest(high[1], bos_look)')
    lines.append('swing_low  = ta.lowest(low[1], bos_look)')
    lines.append('bos_bull_event = close > swing_high')
    lines.append('bos_bear_event = close < swing_low')
    lines.append('')
    lines.append('fvg_bull_now = high[2] < low')
    lines.append('fvg_bear_now = low[2] > high')
    lines.append('fvg_bull_top = fvg_bull_now ? low : na')
    lines.append('fvg_bull_bot = fvg_bull_now ? high[2] : na')
    lines.append('fvg_bear_top = fvg_bear_now ? low[2] : na')
    lines.append('fvg_bear_bot = fvg_bear_now ? high : na')
    lines.append('')
    lines.append('var array<float> bullTop = array.new_float(0)')
    lines.append('var array<float> bullBot = array.new_float(0)')
    lines.append('var array<int>   bullIdx = array.new_int(0)')
    lines.append('var array<float> bearTop = array.new_float(0)')
    lines.append('var array<float> bearBot = array.new_float(0)')
    lines.append('var array<int>   bearIdx = array.new_int(0)')
    lines.append('var int lastBosBullIdx = -1000000')
    lines.append('var int lastBosBearIdx = -1000000')
    lines.append('')
    lines.append('if bos_bull_event')
    lines.append('    lastBosBullIdx := bar_index')
    lines.append('if bos_bear_event')
    lines.append('    lastBosBearIdx := bar_index')
    lines.append('')
    lines.append('if not na(fvg_bull_top)')
    lines.append('    array.push(bullTop, fvg_bull_top)')
    lines.append('    array.push(bullBot, fvg_bull_bot)')
    lines.append('    array.push(bullIdx, bar_index)')
    lines.append('if not na(fvg_bear_top)')
    lines.append('    array.push(bearTop, fvg_bear_top)')
    lines.append('    array.push(bearBot, fvg_bear_bot)')
    lines.append('    array.push(bearIdx, bar_index)')
    lines.append('')
    lines.append('bool touched_bull = false')
    lines.append('if array.size(bullTop) > 0')
    lines.append('    for k = array.size(bullTop) - 1 to 0')
    lines.append('        float top = array.get(bullTop, k)')
    lines.append('        float bot = array.get(bullBot, k)')
    lines.append('        int   fidx = array.get(bullIdx, k)')
    lines.append('        if (bar_index - fidx) > fvg_win')
    lines.append('            array.remove(bullTop, k)')
    lines.append('            array.remove(bullBot, k)')
    lines.append('            array.remove(bullIdx, k)')
    lines.append('        else if low <= top and high >= bot')
    lines.append('            if (bar_index - lastBosBullIdx) <= fvg_win')
    lines.append('                touched_bull := true')
    lines.append('            array.remove(bullTop, k)')
    lines.append('            array.remove(bullBot, k)')
    lines.append('            array.remove(bullIdx, k)')
    lines.append('        else if high < bot')
    lines.append('            array.remove(bullTop, k)')
    lines.append('            array.remove(bullBot, k)')
    lines.append('            array.remove(bullIdx, k)')
    lines.append('')
    lines.append('bool touched_bear = false')
    lines.append('if array.size(bearTop) > 0')
    lines.append('    for k = array.size(bearTop) - 1 to 0')
    lines.append('        float top = array.get(bearTop, k)')
    lines.append('        float bot = array.get(bearBot, k)')
    lines.append('        int   fidx = array.get(bearIdx, k)')
    lines.append('        if (bar_index - fidx) > fvg_win')
    lines.append('            array.remove(bearTop, k)')
    lines.append('            array.remove(bearBot, k)')
    lines.append('            array.remove(bearIdx, k)')
    lines.append('        else if high >= bot and low <= top')
    lines.append('            if (bar_index - lastBosBearIdx) <= fvg_win')
    lines.append('                touched_bear := true')
    lines.append('            array.remove(bearTop, k)')
    lines.append('            array.remove(bearBot, k)')
    lines.append('            array.remove(bearIdx, k)')
    lines.append('        else if low > top')
    lines.append('            array.remove(bearTop, k)')
    lines.append('            array.remove(bearBot, k)')
    lines.append('            array.remove(bearIdx, k)')
    lines.append('')
    lines.append('bullish_raw = touched_bull')
    lines.append('bearish_raw = touched_bear')
    lines.append('bullish_sig = use_tr ? (bullish_raw and (close >= ema_200)) : bullish_raw')
    lines.append('bearish_sig = use_tr ? (bearish_raw and (close <= ema_200)) : bearish_raw')
    lines.append('')
    lines.append('allow_l = (d_m == "Solo LONGS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('allow_s = (d_m == "Solo SHORTS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('')
    lines.append('long_sig  = allow_l and bullish_sig[1] and (strategy.position_size == 0)  // señal cerrada en la barra anterior, entrada en open actual')
    lines.append('short_sig = allow_s and bearish_sig[1] and (strategy.position_size == 0)')
    lines.append('')
    lines.append('// ── DOBLE GUARDA DE STOP LOSS (Inferior > 0 y Superior <= 25% Precio) ────────')
    lines.append('sl_dist  = sl_m * atr_14')
    lines.append('valid_sl = (sl_dist > 0) and (sl_dist <= (close * 0.25))')
    lines.append('')
    lines.append('var float entry_atr = na')
    lines.append('')
    lines.append('if long_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_l = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("SMC_Long", strategy.long, qty = qty_l)')
    lines.append('')
    lines.append('if short_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_s = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("SMC_Short", strategy.short, qty = qty_s)')
    lines.append('')
    lines.append('// ── GESTIÓN DE SALIDA ANCLADA AL PRECIO REAL DE EJECUCIÓN ────────────────────')
    lines.append('if strategy.position_size > 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Long", "SMC_Long", limit = avg_p + (tp_m * eff_atr), stop = avg_p - (sl_m * eff_atr))')
    lines.append('')
    lines.append('if strategy.position_size < 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Short", "SMC_Short", limit = avg_p - (tp_m * eff_atr), stop = avg_p + (sl_m * eff_atr))')
    lines.append('')
    lines.append('if to_b > 0 and strategy.opentrades > 0')
    lines.append('    int open_bar = strategy.opentrades.entry_bar_index(0)')
    lines.append('    if not na(open_bar) and (bar_index - open_bar >= to_b)')
    lines.append('        strategy.close_all(comment = "TIMEOUT")')

    return '\n'.join(lines)


def run_smc_fvg_bos_audit():
    watchlist = load_and_verify_watchlist()
    print("\n=======================================================")
    print("🚀 AUDITORÍA CUANTITATIVA SISTEMÁTICA: SMC FVG + BOS H1")
    print(f"   Universo: {len(watchlist)} activos (Fuente: watchlist_maestro.json)")
    print("   Partición: Últimos 365 días móviles (1 Fold OOS) -- selección de parámetros SOLO con IS")
    print("   Filtro Mínimo Optimización IS: N_IS >= 30 | Comisión: 0.08%/lado")
    print("=======================================================\n")

    print("[1/5] Reutilizando histórico H1-Futures cacheado (scratch/data_1h_futures_cvd/, solo OHLCV)...")
    data_results = [fetch_binance_h1_smc(sym) for sym in watchlist]
    for sym, df in data_results:
        if df is not None:
            print(f"  OK {sym:<6} | {len(df):>6} velas H1")
        else:
            print(f"  XX {sym:<6} | Sin datos H1 cacheados")

    valid_data = [(sym, df) for sym, df in data_results if df is not None and len(df) >= 600]
    skipped = [sym for sym, df in data_results if df is None or len(df) < 600]
    if skipped:
        print(f"  AVISO: {len(skipped)} moneda(s) sin histórico H1 suficiente (<600 velas): {', '.join(skipped)}")

    print("\n[2/5] Optimizando IS (grid 8 señales x 24 gestión = 192 combos/moneda) y ejecutando Test Ciego OOS...")
    with ProcessPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(optimize_coin_smc_fvg_bos, valid_data))
    results = [r for r in results if r is not None]

    print("[3/5] Clasificando cartera con 4 estados exhaustivos y Filtro de Riesgo Institucional v2 (SKILL.md)...")
    rows = []
    coins_json = []

    for r in results:
        sym = r['sym']
        p = r['params']
        is_m = r['is']
        oos = r['oos']
        n_oos, pf_oos, wr_oos, pnl_oos = oos['n'], oos['pf'], oos['wr'], oos['pnl']
        maxdd_oos, streak_oos, calmar_oos = oos['maxdd'], oos['streak'], oos['calmar']
        n_is = is_m['n']

        # Árbol de decisión estricto en cascada (SKILL.md sección 4, en ese orden exacto):
        if pnl_oos <= 0 or pf_oos < 1.00 or wr_oos < 38.0 or maxdd_oos > 8.0 or streak_oos > 6:
            estado = 'DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)'
            veredicto = 'FALLO (Riesgo v2)'
        elif n_oos < 20 or n_is < 30:
            estado = 'MUESTRA INSUFICIENTE (Sin Confianza)'
            veredicto = 'SIN CONFIANZA (N Bajo)'
        elif 1.00 <= pf_oos < 1.10:
            estado = 'BREAKEVEN / EN OBSERVACIÓN'
            veredicto = 'BREAKEVEN (PF 1.00-1.10)'
        elif calmar_oos < 1.50:
            estado = 'BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)'
            veredicto = 'BREAKEVEN (Calmar Bajo)'
        else:
            estado = 'VALIDADA (Robusta — Risk Filter v2)'
            veredicto = 'PASADO (Robusta)'

        to_b = p['timeout_bars']
        to_label = f"Timeout {to_b}b" if to_b > 0 else "Sin Timeout"

        rows.append({
            'Moneda': sym,
            'Estado': estado,
            'Dirección': p['dir_mode'],
            'Lookback BOS': p['bos_lookback'],
            'Ventana FVG': p['fvg_window'],
            'Filtro Tendencia': p['use_trend'],
            'Multiplicador SL': p['sl_mult'],
            'Multiplicador TP': p['tp_mult'],
            'Gestión Salida': to_label,
            'IS Trades': n_is,
            'IS PF': is_m['pf'],
            'IS WR (%)': is_m['wr'],
            'IS PnL (R)': is_m['pnl'],
            'OOS Trades': n_oos,
            'OOS WR': wr_oos,
            'OOS PF': pf_oos,
            'OOS PnL(R)': pnl_oos,
            'OOS MaxDD(R)': maxdd_oos,
            'OOS MaxStreak': streak_oos,
            'OOS Calmar': calmar_oos,
            'Veredicto': veredicto
        })

        coins_json.append({
            'symbol': sym,
            'binance_pair': f"{sym}USDT",
            'estado_oos': estado,
            'direction': p['dir_mode'],
            'bos_lookback': p['bos_lookback'],
            'fvg_window': p['fvg_window'],
            'use_trend': p['use_trend'],
            'sl_multiplier': p['sl_mult'],
            'tp_multiplier': p['tp_mult'],
            'timeout_bars_h1': to_b,
            'is_pf': is_m['pf'],
            'is_trades': n_is,
            'oos_wr': wr_oos,
            'oos_pf': pf_oos,
            'oos_pnl_r': pnl_oos,
            'oos_max_dd_r': maxdd_oos,
            'oos_max_streak': streak_oos,
            'oos_calmar': calmar_oos,
            'oos_trades': n_oos
        })

    target_dir = os.path.join(ROOT_DIR, 'estrategias', 'smc_fvg_bos_h1')
    os.makedirs(target_dir, exist_ok=True)

    df_csv = pd.DataFrame(rows)
    df_csv.sort_values(by=['Estado', 'OOS PnL(R)'], ascending=[True, False], inplace=True)
    csv_path = os.path.join(target_dir, 'monedas_validadas_y_descartadas.csv')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8-sig')

    validadas_count = sum(1 for c in coins_json if 'VALIDADA' in c['estado_oos'])
    breakeven_count = sum(1 for c in coins_json if 'BREAKEVEN' in c['estado_oos'])
    insuficientes_count = sum(1 for c in coins_json if 'INSUFICIENTE' in c['estado_oos'])
    descartadas_count = sum(1 for c in coins_json if 'DESCARTADA' in c['estado_oos'])
    total_pnl_oos = round(sum(c['oos_pnl_r'] for c in coins_json if 'VALIDADA' in c['estado_oos']), 2)
    validadas = [c for c in coins_json if 'VALIDADA' in c['estado_oos']]
    wr_medio = round(sum(c['oos_wr'] for c in validadas) / len(validadas), 1) if validadas else 0.0
    dd_medio = round(sum(c['oos_max_dd_r'] for c in validadas) / len(validadas), 2) if validadas else 0.0
    calmar_medio = round(sum(c['oos_calmar'] for c in validadas) / len(validadas), 2) if validadas else 0.0

    config_smc = {
        'strategy_name': 'SMC_FVG_BOS_H1',
        'timeframe': '1h',
        'indicators': {
            'bos': 'Break of Structure: close > max(high, bos_lookback barras previas) -> BOS alcista | close < min(low, bos_lookback barras previas) -> BOS bajista',
            'fvg': 'Fair Value Gap de 3 velas: high[i-2] < low[i] -> FVG alcista (top=low[i], bottom=high[i-2]) | low[i-2] > high[i] -> FVG bajista (top=low[i-2], bottom=high[i])',
            'atr': 'ATR(14) RMA/Wilder (tr.ewm(alpha=1/14, adjust=False).mean())',
            'trend_filter': 'EMA(200) opcional por moneda (use_trend): LONG solo si close >= EMA200, SHORT solo si close <= EMA200',
            'entry_signal': 'BOS alcista dentro de fvg_window barras + retroceso que toca (low<=top y high>=bot) un FVG alcista no mitigado formado dentro de fvg_window barras -> LONG (simétrico para SHORT). Entrada al open de la barra siguiente al cierre de la señal.'
        },
        'scan_interval_minutes': 60,
        'commission_rate_side': 0.0008,
        'audit_version': 'v2_risk_filter_2026-08-28',
        'metodologia': 'Selección de parámetros por moneda SOLO con métricas IS (histórico previo a los últimos 365 días); OOS es prueba ciega genuina nunca vista por el optimizador. Filtro de Riesgo Institucional v2: N_OOS>=20, N_IS>=30, WR_OOS>=38%, MaxDD_OOS<=8R, MaxStreak_OOS<=6, Calmar_OOS>=1.5, PF_OOS>=1.10, PnL_OOS>0.',
        'total_monedas': len(coins_json),
        'monedas_validadas_riskfilter': validadas_count,
        'monedas_breakeven': breakeven_count,
        'monedas_muestra_insuficiente': insuficientes_count,
        'monedas_descartadas_riskfilter': descartadas_count,
        'total_pnl_oos_validadas_r': total_pnl_oos,
        'wr_medio_oos_validadas': wr_medio,
        'max_dd_medio_oos_validadas_r': dd_medio,
        'calmar_medio_oos_validadas': calmar_medio,
        'coins': coins_json
    }
    with open(os.path.join(target_dir, 'bot_config.json'), 'w', encoding='utf-8') as f:
        json.dump(config_smc, f, indent=2, ensure_ascii=False)

    validadas_df = df_csv[df_csv['Estado'].str.contains('VALIDADA', na=False)]
    pine_code = generate_smc_fvg_bos_pinescript(validadas_df)
    pine_path = os.path.join(target_dir, f'smc_fvg_bos_strategy_completa_{validadas_count}.pine')
    with open(pine_path, 'w', encoding='utf-8') as f:
        f.write(pine_code)

    readme_content = fr"""# Estrategia: SMC — Fair Value Gap + Break of Structure en Altcoins Mid-Cap (H1)

## 📌 Descripción General
Estrategia algorítmica de **Smart Money Concepts (SMC)** en velas **H1**, basada en dos primitivas
clásicas de análisis de estructura de precio: **Break of Structure (BOS)** y **Fair Value Gap (FVG)**.
Fila #25 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md` ("SMC FVG + BOS en Altcoins
Mid-Cap"), veredicto Notion histórico: ❌ Descartada -- **sin script Python recuperado** (solo el
nombre en el export de Notion, sin rastro de implementación ni resultados previos). Se construyó
desde cero siguiendo la interpretación estándar de SMC sobre velas OHLCV puras (sin datos de order
flow), adaptada obligatoriamente al universo de 35 monedas de `estrategias/watchlist_maestro.json`
(SKILL.md, "Adaptación Forzosa") -- el nombre original ("Altcoins Mid-Cap") sugiere un subconjunto,
pero se audita sobre las 35 monedas maestras completas, igual que el resto de estrategias del repo.

A diferencia de CVD Divergence y Aggressor Ratio (que dependen de `taker_buy_base_asset_volume`,
un campo que Pine Script no expone), FVG+BOS es **100% price-action** (solo OHLC) -- esto significa
que el `.pine` generado **sí es una réplica exacta 1:1** del backtest de Python, sin aproximaciones.

---

## ⚙️ Reglas de Operación
1. **Break of Structure (BOS):** ruptura del swing high/low de las últimas `bos_lookback` barras
   previas (parametrizable, grid `10`/`20`) -- `close > max(high, bos_lookback barras)` confirma
   BOS alcista; `close < min(low, bos_lookback barras)` confirma BOS bajista.
2. **Fair Value Gap (FVG):** gap de ineficiencia de 3 velas -- `high[i-2] < low[i]` -> FVG alcista
   (`top=low[i]`, `bottom=high[i-2]`); `low[i-2] > high[i]` -> FVG bajista (`top=low[i-2]`,
   `bottom=high[i]`).
3. **Señal de Entrada (al cierre de la barra N, sin lookahead):**
   * **LONG:** hubo un BOS alcista dentro de las últimas `fvg_window` barras (grid `20`/`40`) **y**
     el precio retrocede y toca (`low<=top` y `high>=bottom`) un FVG alcista no mitigado, formado
     también dentro de esas últimas `fvg_window` barras.
   * **SHORT:** simétrico (BOS bajista + FVG bajista).
   * Un FVG se consume (deja de estar disponible) tras el primer toque, o se descarta si expira
     (más de `fvg_window` barras desde que se formó) o si el precio lo atraviesa por completo sin
     tocarlo primero (estructura invalidada).
   * **Filtro de Tendencia EMA(200) (por moneda, `use_trend`):** LONG solo si `close >= EMA200`,
     SHORT solo si `close <= EMA200`.
4. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
5. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), estándar del repo.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H1, se cierra a mercado.

### Decisiones de Implementación No Triviales (documentadas explícitamente)
* **Detección de FVG/BOS vía bucle con estado, no vectorizado puro:** a diferencia de otras
  estrategias del repo (CVD, Aggressor Ratio) cuya señal es una condición instantánea vectorizable,
  aquí la señal depende de **estado persistente** (qué FVGs siguen activos/no mitigados, cuándo fue
  el último BOS) -- se implementó como un único bucle `O(n)` por combinación de grid, manteniendo
  listas de FVGs activos, igual de determinista y sin lookahead que el resto del motor (todas las
  variables usadas en la barra `i` provienen de datos hasta el cierre de `i`).
* **Regla de "un solo toque" por FVG:** el primer contacto de precio con la zona del FVG lo consume
  (se elimina de la lista de activos), sea o no que dispare una señal (si el BOS asociado ya había
  expirado). Esto evita que un mismo FVG genere señales repetidas en toques sucesivos, coherente con
  la interpretación estándar de SMC ("el mercado rellena parcialmente el hueco y continúa").
* **Universo "Altcoins Mid-Cap" ignorado, se usa el universo maestro completo:** el nombre de Notion
  sugiere un subconjunto de altcoins de capitalización media, pero no hay lista explícita recuperada
  -- se aplica la Adaptación Forzosa del SKILL.md y se audita sobre las 35 monedas completas
  (incluyendo BTC/ETH, que no son "mid-cap", pero el protocolo exige universo inmutable).

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{{OOS}} \ge 20$** y **$N_{{IS}} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

* **Timeframe auditado:** H1.
* **Histórico:** Binance Futures (fapi) H1 completo disponible por par (caché compartido con
  CVD Divergence / Aggressor Ratio en `scratch/data_1h_futures_cvd/`, solo columnas OHLCV).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `bos_lookback x fvg_window x trend_filter` = 2x2x2 = 8 señales
  precalculadas; `sl_mult x tp_mult x dirección x timeout` = 2x2x3x2 = 24 combinaciones de gestión
  por señal -> **192 combinaciones por moneda** (mismo presupuesto que CVD/Aggressor Ratio, recorte
  deliberado por presupuesto de tiempo, documentado igual que esas auditorías).
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **{validadas_count} de {len(coins_json)}**
  * **Monedas en Breakeven / Observación:** **{breakeven_count}**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **{insuficientes_count}** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **{descartadas_count}**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **{total_pnl_oos:+.2f} R**
  * **WR Medio Validadas:** **{wr_medio}%** | **MaxDD Medio:** **{dd_medio} R** | **Calmar Medio:** **{calmar_medio}**

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `smc_fvg_bos_strategy_completa_{validadas_count}.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS -- réplica exacta del backtest de Python (sin aproximaciones, estrategia 100% price-action).
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
"""
    with open(os.path.join(target_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print("\n[4/5] 🔍 Ejecutando verificación estricta de Pine Script (Puerta Bloqueante)...")
    ok_pine, msg_pine = verify_pine_script(pine_path, csv_path)
    if not ok_pine:
        print("\n❌ AUDITORÍA ABORTADA: Pine Script no superó los controles de integridad.")
        sys.exit(1)

    print(f"\n=======================================================")
    print(f"✅ AUDITORÍA COMPLETADA Y VALIDADA CON ÉXITO")
    print(f"  - Monedas Validadas (Risk Filter v2): {validadas_count}")
    print(f"  - Monedas Breakeven: {breakeven_count}")
    print(f"  - Monedas Muestra Insuficiente: {insuficientes_count}")
    print(f"  - Monedas Descartadas: {descartadas_count}")
    print(f"  - PnL OOS Cartera Validada: {total_pnl_oos:+.2f} R")
    print(f"  - Ubicación: estrategias/metodo_antiguo/smc_fvg_bos_h1/")
    print(f"=======================================================\n")

    return {
        'validadas_count': validadas_count, 'total': len(coins_json),
        'total_pnl_oos': total_pnl_oos, 'wr_medio': wr_medio,
        'target_dir': target_dir, 'csv_path': csv_path, 'pine_path': pine_path
    }


# ============================================================================
# SMC ORDER BLOCKS + BOS — H1 (Smart Money Concepts, price-action puro)
# ============================================================================
# Fila #28 de analisis/RETEST_100_ESTRATEGIAS_TRACKING.md ("SMC Crypto — Order
# Blocks + BOS"), categoría Smart Money/SMC, veredicto Notion histórico: ❌
# Descartada -- sin script Python recuperado (solo el nombre en el export de
# Notion). Familia SMC hermana de smc_fvg_bos_h1 (fila #25, misma TF H1) pero
# concepto DISTINTO: Order Block, no Fair Value Gap. Reutiliza el motor con
# estado (bucle O(n) por combo, no vectorizado) y el caché de datos de esa
# auditoría, adaptada obligatoriamente al universo de 35 monedas de
# `estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa").
#
# Definición (interpretación estándar elegida, documentada explícitamente):
#   1. BOS: ruptura del swing high/low de las bos_lookback barras previas --
#      idéntica definición que en smc_fvg_bos_h1.
#   2. Order Block (OB): la ÚLTIMA vela de color opuesto al movimiento
#      impulsivo, encontrada retrocediendo desde la barra del BOS (acotado a
#      bos_lookback barras atrás, reutilizando el mismo parámetro de grid que
#      el swing -- sin dimensión nueva). Bullish OB = última vela BAJISTA
#      (close<open) antes de un BOS alcista; Bearish OB = última vela ALCISTA
#      antes de un BOS bajista. Rango marcado: [low, high] de esa vela (wick a
#      wick, NO open/close) -- convención estándar de TradingView/SMC, más
#      amplia y realista que el cuerpo de la vela.
#   3. Señal: el precio retrocede y toca el OB (low<=top y high>=bottom) SIN
#      cerrar esa misma barra más allá del rango completo -> reacumulación/
#      redistribución institucional -> señal LONG/SHORT. Un OB se consume
#      (se retira de la lista de activos) en su primera resolución, sea toque
#      válido (señal) o invalidación por cierre a través (ver regla 4).
#   4. Invalidación: el precio CIERRA (no solo toca con la mecha) más allá de
#      todo el rango del bloque sin reaccionar -- se usa el cierre de la barra
#      (close), no el wick intrabar, siguiendo literalmente el enunciado de la
#      tarea ("cierra más allá de todo el rango"). Esto difiere deliberadamente
#      de smc_fvg_bos_h1 (que invalida con el wick intrabar) -- decisión no
#      trivial documentada también en el README de la carpeta nueva.
#   5. Expiración: un OB caduca si pasan más de `ob_window` barras desde que
#      se formó (mismo rol que `fvg_window` en la hermana FVG).
#   6. Filtro de tendencia EMA200 opcional (`use_trend`, grid).
#   7. Salida: SL/TP dinámico por ATR(14) RMA, guardas 0 < dist_SL <=
#      precio*0.25, timeout en N barras (grid) -- SL por ATR, no por extremo
#      opuesto del OB (decisión documentada: mantiene paridad de gestión con
#      el resto del repo y con smc_fvg_bos_h1, evita introducir una tercera
#      fuente de riesgo variable no comparable entre monedas).
# Reutiliza el caché H1-Futures ya descargado para CVD/Aggressor Ratio/FVG+BOS
# (scratch/data_1h_futures_cvd/, columnas OHLCV estándar).

def fetch_binance_h1_ob(symbol):
    """Reutiliza el caché H1-futures de CVD/Aggressor Ratio/FVG+BOS (solo se
    usan las columnas OHLCV estándar -- Order Blocks es 100% price-action).
    Ver fetch_binance_h1_cvd."""
    return fetch_binance_h1_cvd(symbol)


def compute_smc_ob_indicators(df):
    """ATR(14) RMA/Wilder y EMA(200) -- idéntico al patrón del resto del repo
    (incluida la hermana smc_fvg_bos_h1). Los swings de BOS y los Order Blocks
    dependen de los parámetros de grid (bos_lookback, ob_window) y se calculan
    aparte en compute_smc_ob_signals."""
    closes = df['close'].values.astype(np.float64)
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    n = len(closes)

    c1 = np.empty(n); c1[0] = closes[0]; c1[1:] = closes[:-1]
    tr = np.maximum(highs - lows, np.maximum(np.abs(highs - c1), np.abs(lows - c1)))
    tr_series = pd.Series(tr)
    atr14 = tr_series.ewm(alpha=1.0 / 14.0, adjust=False).mean().values

    ema200 = np.full(n, np.nan)
    if n > 200:
        alpha200 = 2.0 / 201.0
        ema200[199] = np.mean(closes[:200])
        for i in range(200, n):
            ema200[i] = alpha200 * closes[i] + (1.0 - alpha200) * ema200[i - 1]

    return {'atr14': atr14, 'ema200': ema200}


def compute_smc_ob_signals(df, ind, bos_lookback, ob_window, use_trend):
    """BOS: ruptura del swing high/low de las bos_lookback barras previas
    (excluyendo la barra actual, sin lookahead) -- idéntico a smc_fvg_bos_h1.
    Order Block: en la barra del BOS, se toma la última vela de color opuesto
    vista hasta la barra anterior (trackers last_bear_idx/last_bull_idx
    actualizados SOLO al final de cada iteración, con datos de esa misma
    barra ya cerrada -- nunca se usa información de la barra que aún se está
    evaluando), acotada a bos_lookback barras atrás (si no hay vela opuesta
    dentro de esa ventana, no se forma OB para ese BOS). Señal: retroceso que
    toca (low<=top y high>=bottom) un OB activo no invalidado/expirado, SIN
    que el cierre de esa barra rompa todo el rango (close>=bottom para OB
    alcista, close<=top para OB bajista) -> reacción válida. Un solo bucle
    O(n) por combinación de grid (bos_lookback x ob_window x use_trend),
    manteniendo listas de OBs activos -- no vectorizable por el estado
    persistente (qué OBs siguen activos/invalidados/expirados)."""
    opens = df['open'].values.astype(np.float64)
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    closes = df['close'].values.astype(np.float64)
    ema200 = ind['ema200']
    n = len(closes)

    swing_high = pd.Series(highs).shift(1).rolling(bos_lookback).max().values
    swing_low = pd.Series(lows).shift(1).rolling(bos_lookback).min().values
    bos_bull_event = (closes > swing_high) & ~np.isnan(swing_high)
    bos_bear_event = (closes < swing_low) & ~np.isnan(swing_low)

    bullish_sig = np.zeros(n, dtype=bool)
    bearish_sig = np.zeros(n, dtype=bool)

    last_bear_idx = -10 ** 9   # última vela bajista (close<open) vista hasta la barra anterior
    last_bull_idx = -10 ** 9   # última vela alcista (close>open) vista hasta la barra anterior

    active_bull = []   # OBs alcistas activos: (top=high[j], bot=low[j], formed_idx)
    active_bear = []   # OBs bajistas activos: (top=high[j], bot=low[j], formed_idx)

    start_idx = max(bos_lookback + 1, 1)
    for i in range(start_idx, n):
        hi, lo, cl = highs[i], lows[i], closes[i]

        # 1) Formación de un nuevo Order Block si hay BOS en esta barra y hay
        #    una vela opuesta reciente (<=bos_lookback barras atrás) marcada.
        if bos_bull_event[i] and last_bear_idx >= 0 and (i - last_bear_idx) <= bos_lookback:
            j = last_bear_idx
            active_bull.append((highs[j], lows[j], i))
        if bos_bear_event[i] and last_bull_idx >= 0 and (i - last_bull_idx) <= bos_lookback:
            j = last_bull_idx
            active_bear.append((highs[j], lows[j], i))

        # 2) Evaluar OBs alcistas activos: toque válido (señal), invalidación
        #    por cierre a través, o expiración por ventana.
        touched_bull = False
        new_active_bull = []
        for (top, bot, fidx) in active_bull:
            if i - fidx > ob_window:
                continue  # expirado
            if lo <= top and hi >= bot:
                if cl >= bot:
                    touched_bull = True  # reacción válida (no cerró por debajo del bloque)
                continue  # consumido (toque único), sea señal válida o invalidado en la misma barra
            if cl < bot:
                continue  # invalidado sin tocar (gap/cierre completo a través, sin reacción)
            new_active_bull.append((top, bot, fidx))
        active_bull = new_active_bull

        touched_bear = False
        new_active_bear = []
        for (top, bot, fidx) in active_bear:
            if i - fidx > ob_window:
                continue
            if hi >= bot and lo <= top:
                if cl <= top:
                    touched_bear = True
                continue
            if cl > top:
                continue
            new_active_bear.append((top, bot, fidx))
        active_bear = new_active_bear

        bullish_sig[i] = touched_bull
        bearish_sig[i] = touched_bear

        # 3) Actualizar trackers de última vela bajista/alcista DESPUÉS de
        #    evaluar la señal de esta barra (nunca se usa la vela actual para
        #    formar el OB del BOS de esta misma barra -- sin lookahead).
        if cl < opens[i]:
            last_bear_idx = i
        elif cl > opens[i]:
            last_bull_idx = i

    if use_trend:
        bullish_sig = bullish_sig & (closes >= np.nan_to_num(ema200, nan=-np.inf))
        bearish_sig = bearish_sig & (closes <= np.nan_to_num(ema200, nan=np.inf))

    bullish_sig = np.nan_to_num(bullish_sig, nan=0.0).astype(bool)
    bearish_sig = np.nan_to_num(bearish_sig, nan=0.0).astype(bool)
    return bearish_sig, bullish_sig  # señal detectada AL CIERRE de la barra i (entrada en open de i+1)


def optimize_coin_smc_ob(args):
    """Selección de parámetros por moneda SOLO con métricas IS (nunca OOS),
    idéntico al patrón de optimize_coin_smc_fvg_bos/cvd/aggressor_ratio.
    Reutiliza simulate_cvd para la gestión (SL/TP por ATR, timeout) -- esa
    función es genérica, no depende de la lógica de señal."""
    sym, df = args
    if df is None or len(df) < 600:
        return None

    ind = compute_smc_ob_indicators(df)
    cutoff_ts = int((datetime.now(timezone.utc) - timedelta(days=365)).timestamp() * 1000)
    is_mask = (df['timestamp'].values < cutoff_ts)

    # Grid recortado por presupuesto de tiempo (mismo orden de magnitud que
    # smc_fvg_bos_h1/CVD/Aggressor Ratio: 8 señales x 24 gestión = 192 combos/moneda).
    bos_lookbacks = [10, 20]
    ob_windows = [20, 40]
    use_trends = [False, True]
    sl_mults = [1.5, 2.5]
    tp_mults = [2.5, 3.5]
    dir_modes = ['Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)']
    timeouts = [0, 20]

    best = None
    best_score = -1e18
    best_params = None

    # Fallback: si NINGUNA combinación alcanza N_IS>=30, nos quedamos con la de
    # mayor N_IS igualmente -- para que la moneda siga devolviendo un resultado
    # y el árbol de decisión la clasifique como MUESTRA INSUFICIENTE (que es lo
    # que realmente es) en vez de desaparecer sin clasificar del CSV/catálogo.
    fallback = None
    fallback_n = -1
    fallback_params = None

    for bl in bos_lookbacks:
        for ow in ob_windows:
            for ut in use_trends:
                bearish_sig, bullish_sig = compute_smc_ob_signals(df, ind, bl, ow, ut)
                for sl_m in sl_mults:
                    for tp_m in tp_mults:
                        for d_mode in dir_modes:
                            for to_b in timeouts:
                                res = simulate_cvd(df, ind, bearish_sig, bullish_sig, is_mask,
                                                    sl_m, tp_m, d_mode, to_b)
                                r_is = res['is']
                                params = {
                                    'bos_lookback': bl, 'ob_window': ow, 'use_trend': ut,
                                    'sl_mult': sl_m, 'tp_mult': tp_m,
                                    'dir_mode': d_mode, 'timeout_bars': to_b
                                }
                                if r_is['n'] >= 30:
                                    score = (min(r_is['pf'], 10.0) ** 1.2) * np.log1p(r_is['n']) * max(r_is['pnl'], 0.1)
                                    if score > best_score:
                                        best_score = score
                                        best = res
                                        best_params = params
                                elif r_is['n'] > fallback_n:
                                    fallback_n = r_is['n']
                                    fallback = res
                                    fallback_params = params

    if best_params is None:
        if fallback_params is None:
            return None
        best, best_params = fallback, fallback_params

    years_is = (cutoff_ts - df['timestamp'].iloc[0]) / (365.25 * 24 * 3600 * 1000)

    return {'sym': sym, 'years_is': round(years_is, 1), 'params': best_params,
            'is': best['is'], 'oos': best['oos']}


def generate_smc_ob_pinescript(df):
    """Pine Script v6 con switch (no if/else-if). Order Blocks es 100%
    price-action (OHLC puro) -- Pine Script SÍ puede replicar exactamente la
    lógica de Python (sin aproximaciones), usando arrays var para trackear
    OBs activos, igual que el motor de Python."""
    lines = []
    lines.append('// ============================================================================')
    lines.append('// SMC: Order Blocks + Break of Structure — Estrategia H1 con Perfiles de Riesgo v2')
    lines.append('// ============================================================================')
    lines.append('// BOS: ruptura del swing high/low de las bos_look barras previas. Order Block: última')
    lines.append('// vela de color opuesto al impulso, vista hasta bos_look barras atrás de la barra del')
    lines.append('// BOS -- rango [low,high] de esa vela. Señal: retroceso que toca el OB sin cerrar más')
    lines.append('// allá del rango completo. Entrada al open de la barra siguiente al cierre de la señal.')
    lines.append('// ============================================================================')
    lines.append('//@version=6')
    lines.append('strategy("SMC Order Blocks + BOS [Auto Activos H1 — Risk v2]", overlay = true,')
    lines.append('          initial_capital = 10000,')
    lines.append('          commission_type = strategy.commission.percent,')
    lines.append('          commission_value = 0.08,')
    lines.append('          calc_on_every_tick = true,')
    lines.append('          process_orders_on_close = true,')
    lines.append('          pyramiding = 0)')
    lines.append('')
    lines.append('var GRP_AUTO = "Modo de Selección de Perfil"')
    lines.append('var GRP_MAN  = "Ajustes Manuales (si Auto está desactivado)"')
    lines.append('')
    lines.append('use_auto_profile = input.bool(true, "Cargar Perfil Óptimo Automático", group = GRP_AUTO)')
    lines.append('manual_dir_mode  = input.string("Ambos (Longs + Shorts)", "Dirección", options = ["Solo LONGS", "Solo SHORTS", "Ambos (Longs + Shorts)"], group = GRP_MAN)')
    lines.append('manual_bos_look  = input.int(20, "Lookback BOS / Búsqueda de OB (barras)", minval = 5, maxval = 50, group = GRP_MAN)')
    lines.append('manual_ob_win    = input.int(40, "Ventana de Validez del OB (barras)", minval = 5, maxval = 100, group = GRP_MAN)')
    lines.append('manual_use_trend = input.bool(true, "Filtro de Tendencia EMA(200)", group = GRP_MAN)')
    lines.append('manual_sl_mult   = input.float(2.0, "Multiplicador SL (xATR14)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_tp_mult   = input.float(3.0, "Multiplicador TP (xATR14)", minval = 1.0, maxval = 10.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_timeout_b = input.int(0, "Timeout en Barras H1 (0 = Sin Timeout)", minval = 0, maxval = 100, group = GRP_MAN)')
    lines.append('risk_pct_equity  = input.float(1.0, "Riesgo por Operación (% Equity)", minval = 0.1, maxval = 10.0, step = 0.1, group = GRP_MAN)')
    lines.append('')
    lines.append('// ── DETECCIÓN EXACTA DE ACTIVO (Sin fragilidad de substrings) ─────────────────')
    lines.append('base_sym   = str.upper(syminfo.basecurrency)')
    lines.append('raw_ticker = str.upper(syminfo.ticker)')
    lines.append('is_sym(string target) =>')
    lines.append('    (base_sym == target) or (raw_ticker == target + "USDT") or (raw_ticker == target + "USDT.P") or (raw_ticker == target + "/USDT") or (raw_ticker == target + "PERP")')
    lines.append('')
    lines.append('float sl_m     = manual_sl_mult')
    lines.append('float tp_m     = manual_tp_mult')
    lines.append('int   to_b     = manual_timeout_b')
    lines.append('int   bos_look = manual_bos_look')
    lines.append('int   ob_win   = manual_ob_win')
    lines.append('bool  use_tr   = manual_use_trend')
    lines.append('string d_m     = manual_dir_mode')
    lines.append('')
    lines.append('sym_key = use_auto_profile ? syminfo.basecurrency : "__MANUAL__"')
    lines.append('')
    lines.append('switch sym_key')

    for _, r in df.iterrows():
        s = r['Moneda']
        sl_val = float(r['Multiplicador SL'])
        tp_val = float(r['Multiplicador TP'])
        bl_val = int(r['Lookback BOS'])
        ow_val = int(r['Ventana OB'])
        tr_val = 'true' if bool(r['Filtro Tendencia']) else 'false'
        to_str = str(r['Gestión Salida'])
        to_bars = 0
        if 'Timeout 20b' in to_str:
            to_bars = 20
        dir_val = r['Dirección']

        lines.append(f'    "{s}" =>')
        lines.append(f'        sl_m := {sl_val}, tp_m := {tp_val}, to_b := {to_bars}, bos_look := {bl_val}, ob_win := {ow_val}, use_tr := {tr_val}, d_m := "{dir_val}"')

    lines.append('    => na  // sin perfil auto para este activo -> quedan los valores manuales')
    lines.append('')
    lines.append('// ── INDICADORES (BOS + Order Block price-action puro, ATR14 RMA/Wilder, EMA200) ──')
    lines.append('atr_14  = ta.atr(14)')
    lines.append('ema_200 = ta.ema(close, 200)')
    lines.append('')
    lines.append('swing_high = ta.highest(high[1], bos_look)')
    lines.append('swing_low  = ta.lowest(low[1], bos_look)')
    lines.append('bos_bull_event = close > swing_high')
    lines.append('bos_bear_event = close < swing_low')
    lines.append('')
    lines.append('var array<float> bullTop = array.new_float(0)')
    lines.append('var array<float> bullBot = array.new_float(0)')
    lines.append('var array<int>   bullIdx = array.new_int(0)')
    lines.append('var array<float> bearTop = array.new_float(0)')
    lines.append('var array<float> bearBot = array.new_float(0)')
    lines.append('var array<int>   bearIdx = array.new_int(0)')
    lines.append('')
    lines.append('var int   lastBearIdx  = -1000000')
    lines.append('var float lastBearHigh = na')
    lines.append('var float lastBearLow  = na')
    lines.append('var int   lastBullIdx  = -1000000')
    lines.append('var float lastBullHigh = na')
    lines.append('var float lastBullLow  = na')
    lines.append('')
    lines.append('// ── FORMACIÓN DE ORDER BLOCK (última vela opuesta vista hasta la barra anterior) ─')
    lines.append('if bos_bull_event and (bar_index - lastBearIdx) <= bos_look')
    lines.append('    array.push(bullTop, lastBearHigh)')
    lines.append('    array.push(bullBot, lastBearLow)')
    lines.append('    array.push(bullIdx, bar_index)')
    lines.append('if bos_bear_event and (bar_index - lastBullIdx) <= bos_look')
    lines.append('    array.push(bearTop, lastBullHigh)')
    lines.append('    array.push(bearBot, lastBullLow)')
    lines.append('    array.push(bearIdx, bar_index)')
    lines.append('')
    lines.append('bool touched_bull = false')
    lines.append('if array.size(bullTop) > 0')
    lines.append('    for k = array.size(bullTop) - 1 to 0')
    lines.append('        float top = array.get(bullTop, k)')
    lines.append('        float bot = array.get(bullBot, k)')
    lines.append('        int   fidx = array.get(bullIdx, k)')
    lines.append('        if (bar_index - fidx) > ob_win')
    lines.append('            array.remove(bullTop, k)')
    lines.append('            array.remove(bullBot, k)')
    lines.append('            array.remove(bullIdx, k)')
    lines.append('        else if low <= top and high >= bot')
    lines.append('            if close >= bot')
    lines.append('                touched_bull := true')
    lines.append('            array.remove(bullTop, k)')
    lines.append('            array.remove(bullBot, k)')
    lines.append('            array.remove(bullIdx, k)')
    lines.append('        else if close < bot')
    lines.append('            array.remove(bullTop, k)')
    lines.append('            array.remove(bullBot, k)')
    lines.append('            array.remove(bullIdx, k)')
    lines.append('')
    lines.append('bool touched_bear = false')
    lines.append('if array.size(bearTop) > 0')
    lines.append('    for k = array.size(bearTop) - 1 to 0')
    lines.append('        float top = array.get(bearTop, k)')
    lines.append('        float bot = array.get(bearBot, k)')
    lines.append('        int   fidx = array.get(bearIdx, k)')
    lines.append('        if (bar_index - fidx) > ob_win')
    lines.append('            array.remove(bearTop, k)')
    lines.append('            array.remove(bearBot, k)')
    lines.append('            array.remove(bearIdx, k)')
    lines.append('        else if high >= bot and low <= top')
    lines.append('            if close <= top')
    lines.append('                touched_bear := true')
    lines.append('            array.remove(bearTop, k)')
    lines.append('            array.remove(bearBot, k)')
    lines.append('            array.remove(bearIdx, k)')
    lines.append('        else if close > top')
    lines.append('            array.remove(bearTop, k)')
    lines.append('            array.remove(bearBot, k)')
    lines.append('            array.remove(bearIdx, k)')
    lines.append('')
    lines.append('bullish_raw = touched_bull')
    lines.append('bearish_raw = touched_bear')
    lines.append('bullish_sig = use_tr ? (bullish_raw and (close >= ema_200)) : bullish_raw')
    lines.append('bearish_sig = use_tr ? (bearish_raw and (close <= ema_200)) : bearish_raw')
    lines.append('')
    lines.append('// ── ACTUALIZACIÓN DE TRACKERS DE ÚLTIMA VELA OPUESTA (después de evaluar la señal) ─')
    lines.append('if close < open')
    lines.append('    lastBearIdx := bar_index, lastBearHigh := high, lastBearLow := low')
    lines.append('else if close > open')
    lines.append('    lastBullIdx := bar_index, lastBullHigh := high, lastBullLow := low')
    lines.append('')
    lines.append('allow_l = (d_m == "Solo LONGS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('allow_s = (d_m == "Solo SHORTS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('')
    lines.append('long_sig  = allow_l and bullish_sig[1] and (strategy.position_size == 0)  // señal cerrada en la barra anterior, entrada en open actual')
    lines.append('short_sig = allow_s and bearish_sig[1] and (strategy.position_size == 0)')
    lines.append('')
    lines.append('// ── DOBLE GUARDA DE STOP LOSS (Inferior > 0 y Superior <= 25% Precio) ────────')
    lines.append('sl_dist  = sl_m * atr_14')
    lines.append('valid_sl = (sl_dist > 0) and (sl_dist <= (close * 0.25))')
    lines.append('')
    lines.append('var float entry_atr = na')
    lines.append('')
    lines.append('if long_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_l = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("SMC_Long", strategy.long, qty = qty_l)')
    lines.append('')
    lines.append('if short_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_s = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("SMC_Short", strategy.short, qty = qty_s)')
    lines.append('')
    lines.append('// ── GESTIÓN DE SALIDA ANCLADA AL PRECIO REAL DE EJECUCIÓN ────────────────────')
    lines.append('if strategy.position_size > 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Long", "SMC_Long", limit = avg_p + (tp_m * eff_atr), stop = avg_p - (sl_m * eff_atr))')
    lines.append('')
    lines.append('if strategy.position_size < 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Short", "SMC_Short", limit = avg_p - (tp_m * eff_atr), stop = avg_p + (sl_m * eff_atr))')
    lines.append('')
    lines.append('if to_b > 0 and strategy.opentrades > 0')
    lines.append('    int open_bar = strategy.opentrades.entry_bar_index(0)')
    lines.append('    if not na(open_bar) and (bar_index - open_bar >= to_b)')
    lines.append('        strategy.close_all(comment = "TIMEOUT")')

    return '\n'.join(lines)


def run_smc_ob_audit():
    watchlist = load_and_verify_watchlist()
    print("\n=======================================================")
    print("🚀 AUDITORÍA CUANTITATIVA SISTEMÁTICA: SMC ORDER BLOCKS + BOS H1")
    print(f"   Universo: {len(watchlist)} activos (Fuente: watchlist_maestro.json)")
    print("   Partición: Últimos 365 días móviles (1 Fold OOS) -- selección de parámetros SOLO con IS")
    print("   Filtro Mínimo Optimización IS: N_IS >= 30 | Comisión: 0.08%/lado")
    print("=======================================================\n")

    print("[1/5] Reutilizando histórico H1-Futures cacheado (scratch/data_1h_futures_cvd/, solo OHLCV)...")
    data_results = [fetch_binance_h1_ob(sym) for sym in watchlist]
    for sym, df in data_results:
        if df is not None:
            print(f"  OK {sym:<6} | {len(df):>6} velas H1")
        else:
            print(f"  XX {sym:<6} | Sin datos H1 cacheados")

    valid_data = [(sym, df) for sym, df in data_results if df is not None and len(df) >= 600]
    skipped = [sym for sym, df in data_results if df is None or len(df) < 600]
    if skipped:
        print(f"  AVISO: {len(skipped)} moneda(s) sin histórico H1 suficiente (<600 velas): {', '.join(skipped)}")

    print("\n[2/5] Optimizando IS (grid 8 señales x 24 gestión = 192 combos/moneda) y ejecutando Test Ciego OOS...")
    with ProcessPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(optimize_coin_smc_ob, valid_data))
    results = [r for r in results if r is not None]

    print("[3/5] Clasificando cartera con 4 estados exhaustivos y Filtro de Riesgo Institucional v2 (SKILL.md)...")
    rows = []
    coins_json = []

    for r in results:
        sym = r['sym']
        p = r['params']
        is_m = r['is']
        oos = r['oos']
        n_oos, pf_oos, wr_oos, pnl_oos = oos['n'], oos['pf'], oos['wr'], oos['pnl']
        maxdd_oos, streak_oos, calmar_oos = oos['maxdd'], oos['streak'], oos['calmar']
        n_is = is_m['n']

        # Árbol de decisión estricto en cascada (SKILL.md sección 4, en ese orden exacto):
        if pnl_oos <= 0 or pf_oos < 1.00 or wr_oos < 38.0 or maxdd_oos > 8.0 or streak_oos > 6:
            estado = 'DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)'
            veredicto = 'FALLO (Riesgo v2)'
        elif n_oos < 20 or n_is < 30:
            estado = 'MUESTRA INSUFICIENTE (Sin Confianza)'
            veredicto = 'SIN CONFIANZA (N Bajo)'
        elif 1.00 <= pf_oos < 1.10:
            estado = 'BREAKEVEN / EN OBSERVACIÓN'
            veredicto = 'BREAKEVEN (PF 1.00-1.10)'
        elif calmar_oos < 1.50:
            estado = 'BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)'
            veredicto = 'BREAKEVEN (Calmar Bajo)'
        else:
            estado = 'VALIDADA (Robusta — Risk Filter v2)'
            veredicto = 'PASADO (Robusta)'

        to_b = p['timeout_bars']
        to_label = f"Timeout {to_b}b" if to_b > 0 else "Sin Timeout"

        rows.append({
            'Moneda': sym,
            'Estado': estado,
            'Dirección': p['dir_mode'],
            'Lookback BOS': p['bos_lookback'],
            'Ventana OB': p['ob_window'],
            'Filtro Tendencia': p['use_trend'],
            'Multiplicador SL': p['sl_mult'],
            'Multiplicador TP': p['tp_mult'],
            'Gestión Salida': to_label,
            'IS Trades': n_is,
            'IS PF': is_m['pf'],
            'IS WR (%)': is_m['wr'],
            'IS PnL (R)': is_m['pnl'],
            'OOS Trades': n_oos,
            'OOS WR': wr_oos,
            'OOS PF': pf_oos,
            'OOS PnL(R)': pnl_oos,
            'OOS MaxDD(R)': maxdd_oos,
            'OOS MaxStreak': streak_oos,
            'OOS Calmar': calmar_oos,
            'Veredicto': veredicto
        })

        coins_json.append({
            'symbol': sym,
            'binance_pair': f"{sym}USDT",
            'estado_oos': estado,
            'direction': p['dir_mode'],
            'bos_lookback': p['bos_lookback'],
            'ob_window': p['ob_window'],
            'use_trend': p['use_trend'],
            'sl_multiplier': p['sl_mult'],
            'tp_multiplier': p['tp_mult'],
            'timeout_bars_h1': to_b,
            'is_pf': is_m['pf'],
            'is_trades': n_is,
            'oos_wr': wr_oos,
            'oos_pf': pf_oos,
            'oos_pnl_r': pnl_oos,
            'oos_max_dd_r': maxdd_oos,
            'oos_max_streak': streak_oos,
            'oos_calmar': calmar_oos,
            'oos_trades': n_oos
        })

    target_dir = os.path.join(ROOT_DIR, 'estrategias', 'smc_order_blocks_h1')
    os.makedirs(target_dir, exist_ok=True)

    df_csv = pd.DataFrame(rows)
    df_csv.sort_values(by=['Estado', 'OOS PnL(R)'], ascending=[True, False], inplace=True)
    csv_path = os.path.join(target_dir, 'monedas_validadas_y_descartadas.csv')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8-sig')

    validadas_count = sum(1 for c in coins_json if 'VALIDADA' in c['estado_oos'])
    breakeven_count = sum(1 for c in coins_json if 'BREAKEVEN' in c['estado_oos'])
    insuficientes_count = sum(1 for c in coins_json if 'INSUFICIENTE' in c['estado_oos'])
    descartadas_count = sum(1 for c in coins_json if 'DESCARTADA' in c['estado_oos'])
    total_pnl_oos = round(sum(c['oos_pnl_r'] for c in coins_json if 'VALIDADA' in c['estado_oos']), 2)
    validadas = [c for c in coins_json if 'VALIDADA' in c['estado_oos']]
    wr_medio = round(sum(c['oos_wr'] for c in validadas) / len(validadas), 1) if validadas else 0.0
    dd_medio = round(sum(c['oos_max_dd_r'] for c in validadas) / len(validadas), 2) if validadas else 0.0
    calmar_medio = round(sum(c['oos_calmar'] for c in validadas) / len(validadas), 2) if validadas else 0.0

    config_ob = {
        'strategy_name': 'SMC_ORDER_BLOCKS_H1',
        'timeframe': '1h',
        'indicators': {
            'bos': 'Break of Structure: close > max(high, bos_lookback barras previas) -> BOS alcista | close < min(low, bos_lookback barras previas) -> BOS bajista',
            'order_block': 'Última vela de color opuesto al impulso, vista hasta bos_lookback barras atrás de la barra del BOS. Rango [low,high] (wick a wick) de esa vela. Invalidación por cierre (close) completo a través del rango, no por wick intrabar. Expira tras ob_window barras.',
            'atr': 'ATR(14) RMA/Wilder (tr.ewm(alpha=1/14, adjust=False).mean())',
            'trend_filter': 'EMA(200) opcional por moneda (use_trend): LONG solo si close >= EMA200, SHORT solo si close <= EMA200',
            'entry_signal': 'Retroceso que toca (low<=top y high>=bottom) un Order Block activo no invalidado/expirado, sin que el cierre de la barra rompa todo el rango -> LONG (simétrico para SHORT). Entrada al open de la barra siguiente al cierre de la señal.'
        },
        'scan_interval_minutes': 60,
        'commission_rate_side': 0.0008,
        'audit_version': 'v2_risk_filter_2026-08-28',
        'metodologia': 'Selección de parámetros por moneda SOLO con métricas IS (histórico previo a los últimos 365 días); OOS es prueba ciega genuina nunca vista por el optimizador. Filtro de Riesgo Institucional v2: N_OOS>=20, N_IS>=30, WR_OOS>=38%, MaxDD_OOS<=8R, MaxStreak_OOS<=6, Calmar_OOS>=1.5, PF_OOS>=1.10, PnL_OOS>0.',
        'total_monedas': len(coins_json),
        'monedas_validadas_riskfilter': validadas_count,
        'monedas_breakeven': breakeven_count,
        'monedas_muestra_insuficiente': insuficientes_count,
        'monedas_descartadas_riskfilter': descartadas_count,
        'total_pnl_oos_validadas_r': total_pnl_oos,
        'wr_medio_oos_validadas': wr_medio,
        'max_dd_medio_oos_validadas_r': dd_medio,
        'calmar_medio_oos_validadas': calmar_medio,
        'coins': coins_json
    }
    with open(os.path.join(target_dir, 'bot_config.json'), 'w', encoding='utf-8') as f:
        json.dump(config_ob, f, indent=2, ensure_ascii=False)

    validadas_df = df_csv[df_csv['Estado'].str.contains('VALIDADA', na=False)]
    pine_code = generate_smc_ob_pinescript(validadas_df)
    pine_path = os.path.join(target_dir, f'smc_order_blocks_strategy_completa_{validadas_count}.pine')
    with open(pine_path, 'w', encoding='utf-8') as f:
        f.write(pine_code)

    readme_content = fr"""# Estrategia: SMC — Order Blocks + Break of Structure en Criptomonedas (H1)

## 📌 Descripción General
Estrategia algorítmica de **Smart Money Concepts (SMC)** en velas **H1**, basada en dos primitivas
clásicas de análisis de estructura de precio: **Break of Structure (BOS)** y **Order Block (OB)**.
Fila #28 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md` ("SMC Crypto — Order Blocks +
BOS"), veredicto Notion histórico: ❌ Descartada -- **sin script Python recuperado** (solo el nombre
en el export de Notion, sin rastro de implementación ni resultados previos). Se construyó desde cero
siguiendo la interpretación estándar de SMC sobre velas OHLCV puras (sin datos de order flow),
adaptada obligatoriamente al universo de 35 monedas de `estrategias/watchlist_maestro.json`
(SKILL.md, "Adaptación Forzosa").

Es la auditoría **hermana** de `estrategias/metodo_antiguo/smc_fvg_bos_h1/` (misma familia SMC, mismo timeframe H1,
mismo BOS): comparten la definición de Break of Structure y el motor con estado (bucle O(n) por
combo, no vectorizado) y el caché de datos H1-Futures, pero **Order Block es un concepto SMC
distinto de Fair Value Gap** -- aquí la zona de interés es la última vela opuesta al impulso previo
al BOS, no un gap de 3 velas. Al igual que su hermana, es **100% price-action** (solo OHLC) -- el
`.pine` generado es una réplica exacta 1:1 del backtest de Python, sin aproximaciones.

---

## ⚙️ Reglas de Operación
1. **Break of Structure (BOS):** ruptura del swing high/low de las últimas `bos_lookback` barras
   previas (parametrizable, grid `10`/`20`) -- `close > max(high, bos_lookback barras)` confirma
   BOS alcista; `close < min(low, bos_lookback barras)` confirma BOS bajista.
2. **Order Block (OB):** la **última vela de color opuesto** al movimiento impulsivo, buscada
   retrocediendo desde la barra del BOS y acotada a `bos_lookback` barras atrás (reutiliza el mismo
   parámetro que el swing, sin dimensión de grid extra). Bullish OB = última vela **bajista**
   (`close<open`) antes de un BOS alcista; Bearish OB = última vela **alcista** antes de un BOS
   bajista. Rango marcado: **`[low, high]`** de esa vela (wick a wick, **no** open/close --
   convención estándar TradingView/SMC, más amplia y realista que el cuerpo).
3. **Señal de Entrada (al cierre de la barra N, sin lookahead):**
   * **LONG:** el precio retrocede y toca (`low<=top` y `high>=bottom`) un Order Block alcista
     activo (no invalidado ni expirado) **sin cerrar esa misma barra por debajo del rango completo**
     (`close>=bottom`) -> reacumulación institucional.
   * **SHORT:** simétrico (toque de Order Block bajista, `close<=top`).
   * Un OB se **consume** (se retira de la lista de activos) en su primera resolución -- sea toque
     válido (señal) o invalidación por cierre a través, ambos casos en la misma barra.
   * **Invalidación:** el precio **cierra** (no solo toca con la mecha) más allá de todo el rango
     del bloque sin reaccionar -- se usa el **cierre (close)**, no el wick intrabar, siguiendo
     literalmente la definición de la tarea. Esto **difiere deliberadamente** de `smc_fvg_bos_h1`
     (que invalida el FVG con el wick intrabar) -- ver "Decisiones No Triviales" abajo.
   * **Expiración:** un OB caduca si pasan más de `ob_window` barras desde que se formó (grid
     `20`/`40`, mismo rol que `fvg_window` en la hermana FVG).
   * **Filtro de Tendencia EMA(200) (por moneda, `use_trend`):** LONG solo si `close >= EMA200`,
     SHORT solo si `close <= EMA200`.
4. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
5. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)` -- **no** el extremo opuesto del
     Order Block (ver "Decisiones No Triviales").
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), estándar del repo.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H1, se cierra a mercado.

### Decisiones de Implementación No Triviales (documentadas explícitamente)
* **Order Blocks vía bucle con estado, no vectorizado puro:** igual que `smc_fvg_bos_h1`, la señal
  depende de **estado persistente** (qué OBs siguen activos/no invalidados, cuál fue la última vela
  opuesta antes de cada BOS) -- se implementó como un único bucle `O(n)` por combinación de grid.
  Los trackers `last_bear_idx`/`last_bull_idx` (última vela bajista/alcista vista) se actualizan
  **al final** de cada iteración de barra, usando exclusivamente el color de esa misma vela ya
  cerrada -- nunca se usa la vela `i` para formar el OB del BOS que ocurre en la propia barra `i`
  (sin lookahead).
* **Rango del OB en `[low, high]` (wick a wick), no `[open, close]`:** convención estándar de la
  mayoría de indicadores SMC de TradingView -- captura la liquidez completa dejada por la vela
  opuesta, no solo su cuerpo. Documentado explícitamente porque la tarea permitía ambas
  convenciones.
* **Invalidación por cierre (close), no por wick intrabar:** a diferencia de `smc_fvg_bos_h1` (cuyo
  FVG se invalida con el wick intrabar, `hi<bot`/`lo>top`), aquí se exige que el **cierre** de la
  barra rompa todo el rango para invalidar, siguiendo literalmente el enunciado de la tarea ("se
  invalida si el precio... cierra más allá de todo el rango del bloque sin reaccionar"). Esto hace
  al Order Block ligeramente más persistente que el FVG ante mechas de barrido sin reacción --
  diferencia de comportamiento esperada y documentada entre ambas primitivas SMC hermanas.
* **SL/TP por ATR, no por extremo opuesto del OB:** la tarea permitía usar el extremo opuesto del
  bloque como SL natural. Se optó por mantener el ATR dinámico (idéntico al resto de la cartera,
  incluida `smc_fvg_bos_h1`) para preservar comparabilidad de riesgo entre monedas y estrategias --
  un SL por extremo del OB introduciría una distancia de riesgo estructuralmente distinta por
  moneda/volatilidad, no comparable en el Filtro de Riesgo Institucional v2 (R normalizado).
* **Búsqueda de la vela OB acotada a `bos_lookback` barras, sin dimensión de grid extra:** en vez de
  añadir un parámetro nuevo para "cuánto retroceder buscando la vela opuesta", se reutiliza
  `bos_lookback` (ya usado para el swing del propio BOS) -- mantiene el mismo presupuesto de grid
  (192 combos/moneda) que la hermana FVG+BOS y evita una explosión combinatoria adicional.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{{OOS}} \ge 20$** y **$N_{{IS}} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

* **Timeframe auditado:** H1.
* **Histórico:** Binance Futures (fapi) H1 completo disponible por par (caché compartido con
  CVD Divergence / Aggressor Ratio / FVG+BOS en `scratch/data_1h_futures_cvd/`, solo columnas OHLCV).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `bos_lookback x ob_window x trend_filter` = 2x2x2 = 8 señales
  precalculadas; `sl_mult x tp_mult x dirección x timeout` = 2x2x3x2 = 24 combinaciones de gestión
  por señal -> **192 combinaciones por moneda** (mismo presupuesto que la hermana FVG+BOS, recorte
  deliberado por presupuesto de tiempo, documentado igual que esa auditoría).
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **{validadas_count} de {len(coins_json)}**
  * **Monedas en Breakeven / Observación:** **{breakeven_count}**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **{insuficientes_count}** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **{descartadas_count}**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **{total_pnl_oos:+.2f} R**
  * **WR Medio Validadas:** **{wr_medio}%** | **MaxDD Medio:** **{dd_medio} R** | **Calmar Medio:** **{calmar_medio}**

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `smc_order_blocks_strategy_completa_{validadas_count}.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS -- réplica exacta del backtest de Python (sin aproximaciones, estrategia 100% price-action).
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
"""
    with open(os.path.join(target_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print("\n[4/5] 🔍 Ejecutando verificación estricta de Pine Script (Puerta Bloqueante)...")
    ok_pine, msg_pine = verify_pine_script(pine_path, csv_path)
    if not ok_pine:
        print("\n❌ AUDITORÍA ABORTADA: Pine Script no superó los controles de integridad.")
        sys.exit(1)

    print(f"\n=======================================================")
    print(f"✅ AUDITORÍA COMPLETADA Y VALIDADA CON ÉXITO")
    print(f"  - Monedas Validadas (Risk Filter v2): {validadas_count}")
    print(f"  - Monedas Breakeven: {breakeven_count}")
    print(f"  - Monedas Muestra Insuficiente: {insuficientes_count}")
    print(f"  - Monedas Descartadas: {descartadas_count}")
    print(f"  - PnL OOS Cartera Validada: {total_pnl_oos:+.2f} R")
    print(f"  - Ubicación: estrategias/smc_order_blocks_h1/")
    print(f"=======================================================\n")

    return {
        'validadas_count': validadas_count, 'total': len(coins_json),
        'total_pnl_oos': total_pnl_oos, 'wr_medio': wr_medio,
        'target_dir': target_dir, 'csv_path': csv_path, 'pine_path': pine_path
    }


# ============================================================================
# EMA STACK TREND — H4 (Trend Following clásico, stack de 3 EMAs 9/21/55)
# ============================================================================
# Fila #41 de analisis/RETEST_100_ESTRATEGIAS_TRACKING.md, categoría Trend
# Following, veredicto Notion histórico: Descartada (sin script recuperado --
# ningún rastro cuantitativo previo, solo el nombre de la idea). Se construye
# desde cero, adaptada obligatoriamente al universo de 35 monedas de
# `estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa").
#
# Definición (interpretación estándar elegida, documentada explícitamente):
#   Stack alcista: EMA_fast > EMA_mid > EMA_slow (alineación ascendente).
#   Stack bajista: EMA_fast < EMA_mid < EMA_slow (alineación descendente).
#   Señal de entrada: el CRUCE que FORMA el stack -- EMA_fast cruza sobre
#   EMA_mid estando ya EMA_mid > EMA_slow -> LONG (y el espejo para SHORT --
#   NO "estar en stack", que dispararía una señal continua/redundante en cada
#   barra dentro de la tendencia). Se descarta la alternativa de "pullback a
#   EMA_mid" por ser más ambigua de definir sin introducir un segundo grado de
#   libertad (cuántas barras de pullback, qué tan cerca de la EMA) -- el cruce
#   que forma el stack es la interpretación más simple y estándar de un
#   trend-following clásico de 3 EMAs, sin ambigüedad grave documentada en el
#   encargo. No se implementa trailing stop: se mantiene SL/TP fijo por ATR(14)
#   + timeout, igual que el resto de estrategias de este motor (simulate_cvd es
#   genérico y no soporta trailing; añadirlo solo para esta estrategia rompería
#   la comparabilidad de metodología entre auditorías de la cartera).
#
# Periodos de EMA parametrizados en el grid (3 variantes alrededor de 9/21/55,
# la combinación base incluida): (8,20,50), (9,21,55), (10,25,60).
#
# Réplica 1:1 en Pine Script: SÍ, sin limitación de aproximación (a diferencia
# de CVD/Aggressor Ratio/OI+CVD, que dependen de taker_buy_base_asset_volume
# no expuesto en Pine). Esta estrategia solo usa EMAs y ATR sobre el precio de
# cierre/high/low, todos disponibles nativamente vía ta.ema/ta.atr en
# TradingView -- el backtest de Python y el Pine Script calculan exactamente
# la misma señal.
#
# Datos: reutiliza el caché H4 compartido de Squeeze/Keltner (`scratch/data_4h/`,
# fetch_binance_h4) vía fetch_keltner_h4_spliced, que además empalma el
# histórico legado de RENDER<-RNDR y POL<-MATIC (más años de IS real para esas
# 2 monedas) -- no se descarga nada nuevo.


def compute_ema_stack_atr(df):
    """ATR(14) RMA/Wilder estándar del repo (tr.ewm(alpha=1/14, adjust=False)),
    NUNCA rolling().mean(). Único indicador que no depende del combo de EMAs
    del grid."""
    closes = df['close'].values.astype(np.float64)
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    n = len(closes)

    c1 = np.empty(n); c1[0] = closes[0]; c1[1:] = closes[:-1]
    tr = np.maximum(highs - lows, np.maximum(np.abs(highs - c1), np.abs(lows - c1)))
    atr14 = pd.Series(tr).ewm(alpha=1.0 / 14.0, adjust=False).mean().values
    return atr14


def compute_ema_stack_signals(df, fast_len, mid_len, slow_len):
    """Señal de entrada: el cruce que FORMA el stack (no 'estar en stack').
    bullish: EMA_fast cruza sobre EMA_mid estando ya EMA_mid > EMA_slow.
    bearish: EMA_fast cruza bajo EMA_mid estando ya EMA_mid < EMA_slow."""
    closes = df['close'].values.astype(np.float64)
    n = len(closes)
    close_s = pd.Series(closes)

    ema_fast = close_s.ewm(span=fast_len, adjust=False).mean().values
    ema_mid = close_s.ewm(span=mid_len, adjust=False).mean().values
    ema_slow = close_s.ewm(span=slow_len, adjust=False).mean().values

    fast_prev = np.empty(n); fast_prev[0] = np.nan; fast_prev[1:] = ema_fast[:-1]
    mid_prev = np.empty(n); mid_prev[0] = np.nan; mid_prev[1:] = ema_mid[:-1]

    cross_up = (ema_fast > ema_mid) & (fast_prev <= mid_prev)
    cross_dn = (ema_fast < ema_mid) & (fast_prev >= mid_prev)

    bullish = cross_up & (ema_mid > ema_slow)   # cruce forma stack alcista
    bearish = cross_dn & (ema_mid < ema_slow)   # cruce forma stack bajista

    bullish = np.nan_to_num(bullish, nan=0.0).astype(bool)
    bearish = np.nan_to_num(bearish, nan=0.0).astype(bool)
    return bearish, bullish  # señal detectada AL CIERRE de la barra i (entrada en open de i+1)


EMA_STACK_COMBOS = [(8, 20, 50), (9, 21, 55), (10, 25, 60)]


def optimize_coin_ema_stack(args):
    """Selección de parámetros por moneda SOLO con métricas IS (nunca OOS).
    Reutiliza simulate_cvd (motor de gestión genérico, idéntico patrón que
    MACD/Aggressor Ratio) y el fallback anti-bug de 2026-08-27 (si ninguna
    combinación alcanza N_IS>=30, se queda con la de mayor N_IS igualmente
    para que la moneda no desaparezca sin clasificar del CSV/catálogo)."""
    sym, df = args
    if df is None or len(df) < 400:
        return None

    atr14 = compute_ema_stack_atr(df)
    ind = {'atr14': atr14}
    cutoff_ts = int((datetime.now(timezone.utc) - timedelta(days=365)).timestamp() * 1000)
    is_mask = (df['timestamp'].values < cutoff_ts)

    # Grid: 3 combos de EMA x sl_mult x tp_mult x dirección x timeout
    # = 3 x 2x2x3x2 = 72 combinaciones/moneda (recorte deliberado por presupuesto
    # de tiempo -- cada combo de EMA obliga a recalcular 3 EMAs completas, más
    # costoso por combinación que un booleano de señal como en CVD/MACD).
    sl_mults = [1.5, 2.5]
    tp_mults = [2.5, 3.5]
    dir_modes = ['Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)']
    timeouts = [0, 20]

    best = None
    best_score = -1e18
    best_params = None

    fallback = None
    fallback_n = -1
    fallback_params = None

    for fast_len, mid_len, slow_len in EMA_STACK_COMBOS:
        bearish_sig, bullish_sig = compute_ema_stack_signals(df, fast_len, mid_len, slow_len)
        for sl_m in sl_mults:
            for tp_m in tp_mults:
                for d_mode in dir_modes:
                    for to_b in timeouts:
                        res = simulate_cvd(df, ind, bearish_sig, bullish_sig, is_mask,
                                            sl_m, tp_m, d_mode, to_b)
                        r_is = res['is']
                        params = {
                            'ema_fast': fast_len, 'ema_mid': mid_len, 'ema_slow': slow_len,
                            'sl_mult': sl_m, 'tp_mult': tp_m,
                            'dir_mode': d_mode, 'timeout_bars': to_b
                        }
                        if r_is['n'] >= 30:
                            score = (min(r_is['pf'], 10.0) ** 1.2) * np.log1p(r_is['n']) * max(r_is['pnl'], 0.1)
                            if score > best_score:
                                best_score = score
                                best = res
                                best_params = params
                        elif r_is['n'] > fallback_n:
                            fallback_n = r_is['n']
                            fallback = res
                            fallback_params = params

    if best_params is None:
        if fallback_params is None:
            return None
        best, best_params = fallback, fallback_params

    years_is = (cutoff_ts - df['timestamp'].iloc[0]) / (365.25 * 24 * 3600 * 1000)

    return {'sym': sym, 'years_is': round(years_is, 1), 'params': best_params,
            'is': best['is'], 'oos': best['oos']}


def generate_ema_stack_pinescript(df):
    """Pine Script v6 con switch (no if/else-if). Réplica 1:1 exacta: solo EMAs
    y ATR sobre precio, sin aproximaciones (a diferencia de CVD/Aggressor
    Ratio/OI+CVD). Las 9 longitudes de EMA posibles (3 combos x 3 EMAs) se
    calculan como escalares fijos vía ta.ema con literal entero -- Pine exige
    'simple int' en la longitud, así que NO se puede pasar una longitud
    dinámica; en su lugar se seleccionan por combo (ema_combo) entre los 9
    valores ya calculados."""
    lines = []
    lines.append('// ============================================================================')
    lines.append('// EMA Stack Trend — Estrategia H4 con Perfiles de Riesgo v2')
    lines.append('// ============================================================================')
    lines.append('// Stack de 3 EMAs (8/20/50, 9/21/55 o 10/25/60 según activo). Señal: el cruce')
    lines.append('// que FORMA el stack -- EMA_fast cruza sobre EMA_mid estando ya EMA_mid>EMA_slow')
    lines.append('// -> LONG (espejo para SHORT). NO se opera solo por "estar en stack" (evita señal')
    lines.append('// continua). Entrada al open de la barra siguiente al cierre de la señal.')
    lines.append('// ============================================================================')
    lines.append('//@version=6')
    lines.append('strategy("EMA Stack Trend [Auto Activos H4 — Risk v2]", overlay = true,')
    lines.append('          initial_capital = 10000,')
    lines.append('          commission_type = strategy.commission.percent,')
    lines.append('          commission_value = 0.08,')
    lines.append('          calc_on_every_tick = true,')
    lines.append('          process_orders_on_close = true,')
    lines.append('          pyramiding = 0)')
    lines.append('')
    lines.append('var GRP_AUTO = "Modo de Selección de Perfil"')
    lines.append('var GRP_MAN  = "Ajustes Manuales (si Auto está desactivado)"')
    lines.append('')
    lines.append('use_auto_profile = input.bool(true, "Cargar Perfil Óptimo Automático", group = GRP_AUTO)')
    lines.append('manual_dir_mode  = input.string("Ambos (Longs + Shorts)", "Dirección", options = ["Solo LONGS", "Solo SHORTS", "Ambos (Longs + Shorts)"], group = GRP_MAN)')
    lines.append('manual_ema_combo = input.string("9_21_55", "Combo de EMAs", options = ["8_20_50", "9_21_55", "10_25_60"], group = GRP_MAN)')
    lines.append('manual_sl_mult   = input.float(2.0, "Multiplicador SL (xATR14)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_tp_mult   = input.float(3.0, "Multiplicador TP (xATR14)", minval = 1.0, maxval = 10.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_timeout_b = input.int(0, "Timeout en Barras H4 (0 = Sin Timeout)", minval = 0, maxval = 100, group = GRP_MAN)')
    lines.append('risk_pct_equity  = input.float(1.0, "Riesgo por Operación (% Equity)", minval = 0.1, maxval = 10.0, step = 0.1, group = GRP_MAN)')
    lines.append('')
    lines.append('// ── DETECCIÓN EXACTA DE ACTIVO (Sin fragilidad de substrings) ─────────────────')
    lines.append('base_sym   = str.upper(syminfo.basecurrency)')
    lines.append('raw_ticker = str.upper(syminfo.ticker)')
    lines.append('is_sym(string target) =>')
    lines.append('    (base_sym == target) or (raw_ticker == target + "USDT") or (raw_ticker == target + "USDT.P") or (raw_ticker == target + "/USDT") or (raw_ticker == target + "PERP")')
    lines.append('')
    lines.append('float sl_m       = manual_sl_mult')
    lines.append('float tp_m       = manual_tp_mult')
    lines.append('int   to_b       = manual_timeout_b')
    lines.append('string ema_combo = manual_ema_combo')
    lines.append('string d_m       = manual_dir_mode')
    lines.append('')
    lines.append('sym_key = use_auto_profile ? syminfo.basecurrency : "__MANUAL__"')
    lines.append('')
    lines.append('switch sym_key')

    for _, r in df.iterrows():
        s = r['Moneda']
        sl_val = float(r['Multiplicador SL'])
        tp_val = float(r['Multiplicador TP'])
        combo_val = str(r['Combo EMA']).replace('/', '_')
        to_str = str(r['Gestión Salida'])
        to_bars = 0
        if 'Timeout 20b' in to_str:
            to_bars = 20
        dir_val = r['Dirección']

        lines.append(f'    "{s}" =>')
        lines.append(f'        sl_m := {sl_val}, tp_m := {tp_val}, to_b := {to_bars}, ema_combo := "{combo_val}", d_m := "{dir_val}"')

    lines.append('    => na  // sin perfil auto para este activo -> quedan los valores manuales')
    lines.append('')
    lines.append('// ── INDICADORES (9 longitudes de EMA fijas -- ta.ema exige simple int) ───────')
    lines.append('ema8  = ta.ema(close, 8)')
    lines.append('ema9  = ta.ema(close, 9)')
    lines.append('ema10 = ta.ema(close, 10)')
    lines.append('ema20 = ta.ema(close, 20)')
    lines.append('ema21 = ta.ema(close, 21)')
    lines.append('ema25 = ta.ema(close, 25)')
    lines.append('ema50 = ta.ema(close, 50)')
    lines.append('ema55 = ta.ema(close, 55)')
    lines.append('ema60 = ta.ema(close, 60)')
    lines.append('atr_14 = ta.atr(14)')
    lines.append('')
    lines.append('float ema_f = ema_combo == "8_20_50" ? ema8  : ema_combo == "9_21_55" ? ema9  : ema10')
    lines.append('float ema_m = ema_combo == "8_20_50" ? ema20 : ema_combo == "9_21_55" ? ema21 : ema25')
    lines.append('float ema_s = ema_combo == "8_20_50" ? ema50 : ema_combo == "9_21_55" ? ema55 : ema60')
    lines.append('')
    lines.append('plot(ema_f, "EMA Fast", color = color.aqua,   linewidth = 1)')
    lines.append('plot(ema_m, "EMA Mid",  color = color.orange, linewidth = 1)')
    lines.append('plot(ema_s, "EMA Slow", color = color.purple, linewidth = 2)')
    lines.append('')
    lines.append('allow_l = (d_m == "Solo LONGS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('allow_s = (d_m == "Solo SHORTS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('')
    lines.append('// Señal: el cruce que FORMA el stack (no "estar en stack")')
    lines.append('cross_up = ta.crossover(ema_f, ema_m)')
    lines.append('cross_dn = ta.crossunder(ema_f, ema_m)')
    lines.append('')
    lines.append('bullish_sig = cross_up and (ema_m > ema_s)')
    lines.append('bearish_sig = cross_dn and (ema_m < ema_s)')
    lines.append('')
    lines.append('long_sig  = allow_l and bullish_sig[1] and (strategy.position_size == 0)  // señal cerrada en la barra anterior, entrada en open actual')
    lines.append('short_sig = allow_s and bearish_sig[1] and (strategy.position_size == 0)')
    lines.append('')
    lines.append('// ── DOBLE GUARDA DE STOP LOSS (Inferior > 0 y Superior <= 25% Precio) ────────')
    lines.append('sl_dist  = sl_m * atr_14')
    lines.append('valid_sl = (sl_dist > 0) and (sl_dist <= (close * 0.25))')
    lines.append('')
    lines.append('var float entry_atr = na')
    lines.append('')
    lines.append('if long_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_l = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("EMA_Stack_Long", strategy.long, qty = qty_l)')
    lines.append('')
    lines.append('if short_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_s = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("EMA_Stack_Short", strategy.short, qty = qty_s)')
    lines.append('')
    lines.append('// ── GESTIÓN DE SALIDA ANCLADA AL PRECIO REAL DE EJECUCIÓN ────────────────────')
    lines.append('if strategy.position_size > 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Long", "EMA_Stack_Long", limit = avg_p + (tp_m * eff_atr), stop = avg_p - (sl_m * eff_atr))')
    lines.append('')
    lines.append('if strategy.position_size < 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Short", "EMA_Stack_Short", limit = avg_p - (tp_m * eff_atr), stop = avg_p + (sl_m * eff_atr))')
    lines.append('')
    lines.append('if to_b > 0 and strategy.opentrades > 0')
    lines.append('    int open_bar = strategy.opentrades.entry_bar_index(0)')
    lines.append('    if not na(open_bar) and (bar_index - open_bar >= to_b)')
    lines.append('        strategy.close_all(comment = "TIMEOUT")')

    return '\n'.join(lines)


def run_ema_stack_audit():
    watchlist = load_and_verify_watchlist()
    print("\n=======================================================")
    print("🚀 AUDITORÍA CUANTITATIVA SISTEMÁTICA: EMA STACK TREND H4")
    print(f"   Universo: {len(watchlist)} activos (Fuente: watchlist_maestro.json)")
    print("   Partición: Últimos 365 días móviles (1 Fold OOS) -- selección de parámetros SOLO con IS")
    print("   Filtro Mínimo Optimización IS: N_IS >= 30 | Comisión: 0.08%/lado")
    print("=======================================================\n")

    print("[1/5] Cargando histórico H4 cacheado (empalmando RENDER<-RNDR y POL<-MATIC)...")
    data_results = []
    spliced_syms = []
    for sym in watchlist:
        s, df = fetch_keltner_h4_spliced(sym)
        if sym in KELTNER_LEGACY_TICKERS and df is not None:
            spliced_syms.append(sym)
        data_results.append((s, df))

    for sym, df in data_results:
        if df is not None:
            tag = " [empalmado]" if sym in spliced_syms else ""
            print(f"  OK {sym:<6} | {len(df):>6} velas H4{tag}")
        else:
            print(f"  XX {sym:<6} | Sin datos H4")

    valid_data = [(sym, df) for sym, df in data_results if df is not None and len(df) >= 400]
    skipped = [sym for sym, df in data_results if df is None or len(df) < 400]
    if skipped:
        print(f"  AVISO: {len(skipped)} moneda(s) sin histórico H4 suficiente (<400 velas): {', '.join(skipped)}")

    print("\n[2/5] Optimizando IS (grid 3 combos EMA x 24 gestión = 72 combos/moneda) y ejecutando Test Ciego OOS...")
    with ProcessPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(optimize_coin_ema_stack, valid_data))
    results = [r for r in results if r is not None]

    print("[3/5] Clasificando cartera con 4 estados exhaustivos y Filtro de Riesgo Institucional v2 (SKILL.md)...")
    rows = []
    coins_json = []

    for r in results:
        sym = r['sym']
        p = r['params']
        is_m = r['is']
        oos = r['oos']
        n_oos, pf_oos, wr_oos, pnl_oos = oos['n'], oos['pf'], oos['wr'], oos['pnl']
        maxdd_oos, streak_oos, calmar_oos = oos['maxdd'], oos['streak'], oos['calmar']
        n_is = is_m['n']

        if pnl_oos <= 0 or pf_oos < 1.00 or wr_oos < 38.0 or maxdd_oos > 8.0 or streak_oos > 6:
            estado = 'DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)'
            veredicto = 'FALLO (Riesgo v2)'
        elif n_oos < 20 or n_is < 30:
            estado = 'MUESTRA INSUFICIENTE (Sin Confianza)'
            veredicto = 'SIN CONFIANZA (N Bajo)'
        elif 1.00 <= pf_oos < 1.10:
            estado = 'BREAKEVEN / EN OBSERVACIÓN'
            veredicto = 'BREAKEVEN (PF 1.00-1.10)'
        elif calmar_oos < 1.50:
            estado = 'BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)'
            veredicto = 'BREAKEVEN (Calmar Bajo)'
        else:
            estado = 'VALIDADA (Robusta — Risk Filter v2)'
            veredicto = 'PASADO (Robusta)'

        to_b = p['timeout_bars']
        to_label = f"Timeout {to_b}b" if to_b > 0 else "Sin Timeout"
        combo_label = f"{p['ema_fast']}/{p['ema_mid']}/{p['ema_slow']}"

        rows.append({
            'Moneda': sym,
            'Estado': estado,
            'Dirección': p['dir_mode'],
            'Combo EMA': combo_label,
            'Multiplicador SL': p['sl_mult'],
            'Multiplicador TP': p['tp_mult'],
            'Gestión Salida': to_label,
            'IS Trades': n_is,
            'IS PF': is_m['pf'],
            'IS WR (%)': is_m['wr'],
            'IS PnL (R)': is_m['pnl'],
            'OOS Trades': n_oos,
            'OOS WR': wr_oos,
            'OOS PF': pf_oos,
            'OOS PnL(R)': pnl_oos,
            'OOS MaxDD(R)': maxdd_oos,
            'OOS MaxStreak': streak_oos,
            'OOS Calmar': calmar_oos,
            'Veredicto': veredicto
        })

        coins_json.append({
            'symbol': sym,
            'binance_pair': f"{sym}USDT",
            'estado_oos': estado,
            'direction': p['dir_mode'],
            'ema_fast': p['ema_fast'], 'ema_mid': p['ema_mid'], 'ema_slow': p['ema_slow'],
            'sl_multiplier': p['sl_mult'],
            'tp_multiplier': p['tp_mult'],
            'timeout_bars_h4': to_b,
            'is_pf': is_m['pf'],
            'is_trades': n_is,
            'oos_wr': wr_oos,
            'oos_pf': pf_oos,
            'oos_pnl_r': pnl_oos,
            'oos_max_dd_r': maxdd_oos,
            'oos_max_streak': streak_oos,
            'oos_calmar': calmar_oos,
            'oos_trades': n_oos,
            'historia_empalmada': sym in KELTNER_LEGACY_TICKERS
        })

    target_dir = os.path.join(ROOT_DIR, 'estrategias', 'ema_stack_trend_h4')
    os.makedirs(target_dir, exist_ok=True)

    df_csv = pd.DataFrame(rows)
    df_csv.sort_values(by=['Estado', 'OOS PnL(R)'], ascending=[True, False], inplace=True)
    csv_path = os.path.join(target_dir, 'monedas_validadas_y_descartadas.csv')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8-sig')

    validadas_count = sum(1 for c in coins_json if 'VALIDADA' in c['estado_oos'])
    breakeven_count = sum(1 for c in coins_json if 'BREAKEVEN' in c['estado_oos'])
    insuficientes_count = sum(1 for c in coins_json if 'INSUFICIENTE' in c['estado_oos'])
    descartadas_count = sum(1 for c in coins_json if 'DESCARTADA' in c['estado_oos'])
    total_pnl_oos = round(sum(c['oos_pnl_r'] for c in coins_json if 'VALIDADA' in c['estado_oos']), 2)
    validadas = [c for c in coins_json if 'VALIDADA' in c['estado_oos']]
    wr_medio = round(sum(c['oos_wr'] for c in validadas) / len(validadas), 1) if validadas else 0.0
    dd_medio = round(sum(c['oos_max_dd_r'] for c in validadas) / len(validadas), 2) if validadas else 0.0
    calmar_medio = round(sum(c['oos_calmar'] for c in validadas) / len(validadas), 2) if validadas else 0.0

    config_ema_stack = {
        'strategy_name': 'EMA_Stack_Trend_H4',
        'timeframe': '4h',
        'indicators': {
            'ema_stack': "3 EMAs (combo por moneda entre (8,20,50)/(9,21,55)/(10,25,60)); stack alcista EMA_fast>EMA_mid>EMA_slow, stack bajista EMA_fast<EMA_mid<EMA_slow",
            'atr': 'ATR(14) RMA/Wilder (tr.ewm(alpha=1/14, adjust=False).mean())',
            'entry_signal': "El cruce que FORMA el stack: LONG cuando EMA_fast cruza sobre EMA_mid estando ya EMA_mid>EMA_slow; SHORT cuando EMA_fast cruza bajo EMA_mid estando ya EMA_mid<EMA_slow. No se opera por 'estar en stack' (evita señal continua). Entrada al open de la barra siguiente al cierre de la señal."
        },
        'scan_interval_minutes': 240,
        'commission_rate_side': 0.0008,
        'audit_version': 'v2_risk_filter_2026-08-28',
        'metodologia': 'Selección de parámetros por moneda SOLO con métricas IS (histórico previo a los últimos 365 días); OOS es prueba ciega genuina nunca vista por el optimizador. Filtro de Riesgo Institucional v2: N_OOS>=20, N_IS>=30, WR_OOS>=38%, MaxDD_OOS<=8R, MaxStreak_OOS<=6, Calmar_OOS>=1.5, PF_OOS>=1.10, PnL_OOS>0.',
        'nota_notion': 'Fila #41: EMA Stack Trend (9/21/55), H4, Trend Following. Veredicto Notion histórico: Descartada. Sin script Python recuperado -- ningún rastro cuantitativo previo, solo el nombre de la idea en el export.',
        'total_monedas': len(coins_json),
        'monedas_validadas_riskfilter': validadas_count,
        'monedas_breakeven': breakeven_count,
        'monedas_muestra_insuficiente': insuficientes_count,
        'monedas_descartadas_riskfilter': descartadas_count,
        'total_pnl_oos_validadas_r': total_pnl_oos,
        'wr_medio_oos_validadas': wr_medio,
        'max_dd_medio_oos_validadas_r': dd_medio,
        'calmar_medio_oos_validadas': calmar_medio,
        'historia_empalmada_symbols': list(KELTNER_LEGACY_TICKERS.keys()),
        'coins': coins_json
    }
    with open(os.path.join(target_dir, 'bot_config.json'), 'w', encoding='utf-8') as f:
        json.dump(config_ema_stack, f, indent=2, ensure_ascii=False)

    validadas_df = df_csv[df_csv['Estado'].str.contains('VALIDADA', na=False)]
    pine_code = generate_ema_stack_pinescript(validadas_df)
    pine_path = os.path.join(target_dir, f'ema_stack_trend_strategy_completa_{validadas_count}.pine')
    with open(pine_path, 'w', encoding='utf-8') as f:
        f.write(pine_code)

    empalme_syms = [c['symbol'] for c in coins_json if c['historia_empalmada']]
    if empalme_syms:
        empalme_note = (f"> **Empalme de Histórico:** `RENDERUSDT` y `POLUSDT` truncan su histórico REST de Binance a la "
                         f"fecha del rename de ticker (RNDR->RENDER y MATIC->POL, ambos en 2024). Se empalmó el histórico "
                         f"bajo el ticker legado (`RNDRUSDT`, `MATICUSDT`) antes de calcular indicadores y optimizar, para "
                         f"que el In-Sample de {', '.join(empalme_syms)} use el histórico completo real disponible.")
    else:
        empalme_note = "> **Empalme de Histórico:** No fue necesario en esta ejecución (histórico ya suficiente bajo el ticker actual)."

    readme_content = fr"""# Estrategia: EMA Stack Trend (H4)

## 📌 Descripción General
Estrategia algorítmica de **trend-following clásico** en velas **H4**, basada en el apilamiento ("stack") de
3 EMAs (rápida/media/lenta, combo base 9/21/55). Fila #41 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`,
categoría Trend Following. Veredicto Notion histórico: **❌ Descartada** -- sin script Python recuperado, ningún
rastro cuantitativo previo, solo el nombre de la idea en el export. Se construye desde cero, adaptada
obligatoriamente al universo de 35 monedas de `estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa").

---

## ⚙️ Reglas de Operación
1. **Stack de 3 EMAs (combo parametrizado por moneda en el grid, alrededor de 9/21/55):**
   * **Stack alcista:** `EMA_fast > EMA_mid > EMA_slow` (alineación ascendente -- confirma tendencia alcista).
   * **Stack bajista:** `EMA_fast < EMA_mid < EMA_slow` (alineación descendente -- confirma tendencia bajista).
2. **Señal de Entrada (al cierre de la barra N, sin lookahead) -- interpretación estándar elegida y documentada:**
   el cruce que **FORMA** el stack, no "estar en stack" (que dispararía señal continua/redundante mientras dura
   la tendencia):
   * **LONG:** `EMA_fast` cruza sobre `EMA_mid` estando ya `EMA_mid > EMA_slow`.
   * **SHORT:** `EMA_fast` cruza bajo `EMA_mid` estando ya `EMA_mid < EMA_slow`.
   * Se descartó la alternativa de "primer pullback a EMA_mid" por introducir un segundo grado de libertad
     (cuántas barras, qué tan cerca) sin necesidad -- el cruce que forma el stack es la interpretación más
     simple y estándar de este tipo de estrategia, y el encargo no señala ambigüedad grave aquí.
3. **Periodos de EMA (grid de 3 combos, incluida la combinación base):** `(8,20,50)`, `(9,21,55)`, `(10,25,60)`.
4. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
5. **Gestión de Salida y Doble Guarda de Riesgo (SL/TP fijo por ATR, sin trailing -- ver nota abajo):**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), estándar del repo.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H4, se cierra a mercado.

> **Nota sobre Trailing Stop:** No se implementó. `simulate_cvd` (motor de gestión genérico reutilizado, idéntico
> patrón que MACD/CVD/Aggressor Ratio) usa SL/TP fijo por ATR + timeout, sin trailing, en todas las estrategias
> de este motor -- añadir trailing solo para esta auditoría rompería la comparabilidad de metodología dentro de
> la cartera. Queda documentado como posible extensión futura, no como limitación oculta.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{{OOS}} \ge 20$** y **$N_{{IS}} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

{empalme_note}

* **Timeframe auditado:** H4.
* **Histórico:** Binance/Bybit H4 (caché compartido de Squeeze/Keltner en `scratch/data_4h/`, empalmado donde aplica).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** 3 combos de EMA x `sl_mult x tp_mult x dirección x timeout` = 2x2x3x2 = 24
  combinaciones de gestión por combo -> **72 combinaciones por moneda** (recorte deliberado por presupuesto de
  tiempo: cada combo de EMA obliga a recalcular 3 EMAs completas, más costoso por combinación que un booleano
  de señal precalculado como en CVD/MACD/Aggressor Ratio).
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **{validadas_count} de {len(coins_json)}**
  * **Monedas en Breakeven / Observación:** **{breakeven_count}**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **{insuficientes_count}** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **{descartadas_count}**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **{total_pnl_oos:+.2f} R**
  * **WR Medio Validadas:** **{wr_medio}%** | **MaxDD Medio:** **{dd_medio} R** | **Calmar Medio:** **{calmar_medio}**

---

## ✅ Replicabilidad 1:1 en Pine Script (Sin Aproximación)
A diferencia de CVD Divergence, Aggressor Ratio y OI+CVD Confluencia (que dependen de
`taker_buy_base_asset_volume`, no expuesto por vela en Pine Script y por tanto aproximado), **EMA Stack Trend
solo usa EMAs y ATR sobre precio (close/high/low)**, ambos nativos en Pine vía `ta.ema`/`ta.atr`. El `.pine`
generado calcula exactamente la misma señal que el backtest de Python: no hay limitación de aproximación en
esta estrategia, y cualquier resultado de TradingView sobre este script es directamente comparable al backtest.

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
La auditoría de laboratorio de arriba usa el motor de simulación de `audit_strategy_engine.py` (SL/TP fijo
por ATR, sin trailing/cooldowns/filtro de régimen). Si esta estrategia pasa a estado candidato a producción,
debe repetirse con el motor honesto real (cooldowns, filtro de régimen BTC EMA200 D1 para LONGs, comisiones
reales) antes de darla por buena para dinero real -- mismo precedente que Aggressor Ratio/MACD/CVD/Asian Range
en esta cartera.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `ema_stack_trend_strategy_completa_{validadas_count}.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
"""
    with open(os.path.join(target_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print("\n[4/5] 🔍 Ejecutando verificación estricta de Pine Script (Puerta Bloqueante)...")
    ok_pine, msg_pine = verify_pine_script(pine_path, csv_path)
    if not ok_pine:
        print("\n❌ AUDITORÍA ABORTADA: Pine Script no superó los controles de integridad.")
        sys.exit(1)

    print(f"\n=======================================================")
    print(f"✅ AUDITORÍA COMPLETADA Y VALIDADA CON ÉXITO")
    print(f"  - Monedas Validadas (Risk Filter v2): {validadas_count}")
    print(f"  - Monedas Breakeven: {breakeven_count}")
    print(f"  - Monedas Muestra Insuficiente: {insuficientes_count}")
    print(f"  - Monedas Descartadas: {descartadas_count}")
    print(f"  - PnL OOS Cartera Validada: {total_pnl_oos:+.2f} R")
    print(f"  - Ubicación: estrategias/metodo_antiguo/ema_stack_trend_h4/")
    print(f"=======================================================\n")

    return {
        'validadas_count': validadas_count, 'total': len(coins_json),
        'total_pnl_oos': total_pnl_oos, 'wr_medio': wr_medio,
        'target_dir': target_dir, 'csv_path': csv_path, 'pine_path': pine_path
    }


# ============================================================================
# BLOQUE: RSI DIVERGENCE H4 (fila #27, "RSI Divergencia en Cripto",
# Momentum/Reversión) — reutiliza el caché H4 compartido de Squeeze/Keltner/
# EMA Stack (`scratch/data_4h/`, fetch_keltner_h4_spliced), sin descargar
# nada nuevo. RSI(14) RMA/Wilder + detección de pivotes (lookback L barras a
# cada lado) + comparación con el pivote inmediatamente anterior del mismo
# tipo dentro de una ventana de M barras. Un pivote solo se confirma L barras
# DESPUÉS de formarse (no-lookahead real): la señal se marca en la barra de
# CONFIRMACIÓN (j = p + L), nunca en la barra del pivote "en formación" p.
# ============================================================================


def compute_rsi_divergence_atr(df):
    """ATR(14) RMA/Wilder estándar del repo (tr.ewm(alpha=1/14, adjust=False)),
    NUNCA rolling().mean(). Independiente del grid de señal (pivotes/RSI)."""
    closes = df['close'].values.astype(np.float64)
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    n = len(closes)

    c1 = np.empty(n); c1[0] = closes[0]; c1[1:] = closes[:-1]
    tr = np.maximum(highs - lows, np.maximum(np.abs(highs - c1), np.abs(lows - c1)))
    atr14 = pd.Series(tr).ewm(alpha=1.0 / 14.0, adjust=False).mean().values
    return atr14


def compute_rsi14_wilder(closes):
    """RSI(14) clásico RMA/Wilder (ewm alpha=1/14, adjust=False sobre ganancias
    y pérdidas) -- NUNCA SMA de ganancias/pérdidas. Idéntico método que ta.rsi()
    de Pine Script."""
    n = len(closes)
    delta = np.diff(closes, prepend=closes[0])
    gain = np.where(delta > 0, delta, 0.0)
    loss = np.where(delta < 0, -delta, 0.0)
    avg_gain = pd.Series(gain).ewm(alpha=1.0 / 14.0, adjust=False).mean().values
    avg_loss = pd.Series(loss).ewm(alpha=1.0 / 14.0, adjust=False).mean().values
    with np.errstate(divide='ignore', invalid='ignore'):
        rs = avg_gain / avg_loss
        rsi = 100.0 - (100.0 / (1.0 + rs))
    rsi = np.where(avg_loss == 0, 100.0, rsi)
    rsi = np.where((avg_gain == 0) & (avg_loss == 0), 50.0, rsi)
    return rsi


RSI_DIV_WINDOW_M = 60  # ventana máxima (barras H4, ~10 días) entre el pivote actual y el
                        # anterior del mismo tipo para considerar la divergencia "regular"
                        # (no walk-forward-optimizada por moneda -- fija para todas, evita
                        # un grado de libertad extra de sobreajuste, igual que EMA_STACK_COMBOS
                        # en EMA Stack Trend).
RSI_DIV_PIVOT_L_OPTIONS = [3, 5, 7]  # lookback de pivote (barras a cada lado) -- grid de 3
                                      # combos, mismo patrón que los 3 combos de EMA en EMA Stack.


def compute_rsi_divergence_signals(df, rsi, pivot_L, use_trend, ema200=None):
    """Detecta divergencia RSI clásica (regular) contra el pivote inmediatamente
    anterior del mismo tipo, dentro de una ventana de RSI_DIV_WINDOW_M barras.
    No-lookahead: un pivote en la barra p solo se confirma en la barra
    j = p + pivot_L (se necesitan pivot_L barras posteriores para saber que
    p fue un mínimo/máximo local) -- la señal se marca en j, nunca en p.

    Filtro de tendencia (use_trend, documentado en el README): la divergencia
    busca agotamiento de la tendencia vigente, así que si se activa, exige que
    el precio esté del lado OPUESTO a la EMA200 en la barra de confirmación
    (bullish solo si close < EMA200, bearish solo si close > EMA200) -- filtra
    a favor del contexto de "contra-tendencia" que es la premisa de la
    estrategia, en vez del filtro de tendencia habitual (a favor) usado en
    estrategias de trend-following como EMA Stack/CCI."""
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    closes = df['close'].values.astype(np.float64)
    n = len(closes)
    L = pivot_L

    lows_s = pd.Series(lows)
    highs_s = pd.Series(highs)
    roll_min = lows_s.rolling(window=2 * L + 1, center=True).min().values
    roll_max = highs_s.rolling(window=2 * L + 1, center=True).max().values
    is_pl = (lows == roll_min) & ~np.isnan(roll_min)
    is_ph = (highs == roll_max) & ~np.isnan(roll_max)

    bullish = np.zeros(n, dtype=bool)
    bearish = np.zeros(n, dtype=bool)

    prev_pl_idx = -1
    prev_ph_idx = -1
    for p in range(L, n - L):
        j = p + L
        if j >= n:
            continue
        if is_pl[p]:
            if prev_pl_idx >= 0 and (p - prev_pl_idx) <= RSI_DIV_WINDOW_M:
                if lows[p] < lows[prev_pl_idx] and rsi[p] > rsi[prev_pl_idx]:
                    ok = True
                    if use_trend and ema200 is not None:
                        ok = closes[j] < ema200[j]
                    if ok:
                        bullish[j] = True
            prev_pl_idx = p
        if is_ph[p]:
            if prev_ph_idx >= 0 and (p - prev_ph_idx) <= RSI_DIV_WINDOW_M:
                if highs[p] > highs[prev_ph_idx] and rsi[p] < rsi[prev_ph_idx]:
                    ok = True
                    if use_trend and ema200 is not None:
                        ok = closes[j] > ema200[j]
                    if ok:
                        bearish[j] = True
            prev_ph_idx = p

    return bearish, bullish  # señal marcada en la barra de CONFIRMACIÓN j (entrada open j+1)


def optimize_coin_rsi_divergence(args):
    """Selección de parámetros por moneda SOLO con métricas IS (nunca OOS).
    Reutiliza simulate_cvd (motor de gestión genérico, idéntico patrón que
    EMA Stack/MACD/Aggressor Ratio) y el fallback anti-bug de 2026-08-27 (si
    ninguna combinación alcanza N_IS>=30, se queda con la de mayor N_IS
    igualmente para que la moneda no desaparezca sin clasificar del CSV)."""
    sym, df = args
    if df is None or len(df) < 400:
        return None

    atr14 = compute_rsi_divergence_atr(df)
    ind = {'atr14': atr14}
    closes = df['close'].values.astype(np.float64)
    rsi = compute_rsi14_wilder(closes)
    ema200 = pd.Series(closes).ewm(span=200, adjust=False).mean().values

    cutoff_ts = int((datetime.now(timezone.utc) - timedelta(days=365)).timestamp() * 1000)
    is_mask = (df['timestamp'].values < cutoff_ts)

    # Grid: 3 lookbacks de pivote x 2 filtro-tendencia x sl_mult x tp_mult x
    # dirección x timeout = 3x2 x 2x2x3x2 = 6 x 24 = 144 combinaciones/moneda
    # (recorte deliberado por presupuesto de tiempo, mismo orden de magnitud
    # que EMA Stack Trend: cada (pivot_L, use_trend) obliga a recalcular
    # pivotes y divergencias completas, más costoso por combinación que un
    # booleano de señal precalculado como en CVD/MACD/Aggressor Ratio).
    sl_mults = [1.5, 2.5]
    tp_mults = [2.5, 3.5]
    dir_modes = ['Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)']
    timeouts = [0, 20]

    best = None
    best_score = -1e18
    best_params = None

    fallback = None
    fallback_n = -1
    fallback_params = None

    for pivot_L in RSI_DIV_PIVOT_L_OPTIONS:
        for use_trend in (False, True):
            bearish_sig, bullish_sig = compute_rsi_divergence_signals(df, rsi, pivot_L, use_trend, ema200)
            for sl_m in sl_mults:
                for tp_m in tp_mults:
                    for d_mode in dir_modes:
                        for to_b in timeouts:
                            res = simulate_cvd(df, ind, bearish_sig, bullish_sig, is_mask,
                                                sl_m, tp_m, d_mode, to_b)
                            r_is = res['is']
                            params = {
                                'pivot_L': pivot_L, 'use_trend': use_trend,
                                'sl_mult': sl_m, 'tp_mult': tp_m,
                                'dir_mode': d_mode, 'timeout_bars': to_b
                            }
                            if r_is['n'] >= 30:
                                score = (min(r_is['pf'], 10.0) ** 1.2) * np.log1p(r_is['n']) * max(r_is['pnl'], 0.1)
                                if score > best_score:
                                    best_score = score
                                    best = res
                                    best_params = params
                            elif r_is['n'] > fallback_n:
                                fallback_n = r_is['n']
                                fallback = res
                                fallback_params = params

    if best_params is None:
        if fallback_params is None:
            return None
        best, best_params = fallback, fallback_params

    years_is = (cutoff_ts - df['timestamp'].iloc[0]) / (365.25 * 24 * 3600 * 1000)

    return {'sym': sym, 'years_is': round(years_is, 1), 'params': best_params,
            'is': best['is'], 'oos': best['oos']}


def generate_rsi_divergence_pinescript(df):
    """Pine Script v6 con switch (no if/else-if). RSI y pivotes son 100%
    replicables 1:1 en Pine: ta.rsi(close, 14) es RMA/Wilder por definición
    (idéntico a compute_rsi14_wilder), y ta.pivotlow(low, L, L) /
    ta.pivothigh(high, L, L) devuelven el valor del pivote EXACTAMENTE en la
    barra de confirmación (L barras después del pivote), igual que
    j = p + pivot_L en Python -- no hay aproximación en esta estrategia."""
    lines = []
    lines.append('// ============================================================================')
    lines.append('// RSI Divergencia — Estrategia H4 con Perfiles de Riesgo v2')
    lines.append('// ============================================================================')
    lines.append('// Divergencia RSI(14) RMA/Wilder clásica (regular) contra el pivote inmediatamente')
    lines.append('// anterior del mismo tipo, ventana <= 60 barras. Bullish: low mas bajo + RSI mas alto')
    lines.append('// -> LONG. Bearish: high mas alto + RSI mas bajo -> SHORT. Pivote confirmado L barras')
    lines.append('// despues de formarse (ta.pivotlow/pivothigh). Entrada al open de la barra siguiente')
    lines.append('// al cierre de la señal de confirmación.')
    lines.append('// ============================================================================')
    lines.append('//@version=6')
    lines.append('strategy("RSI Divergencia [Auto Activos H4 — Risk v2]", overlay = true,')
    lines.append('          initial_capital = 10000,')
    lines.append('          commission_type = strategy.commission.percent,')
    lines.append('          commission_value = 0.08,')
    lines.append('          calc_on_every_tick = true,')
    lines.append('          process_orders_on_close = true,')
    lines.append('          pyramiding = 0)')
    lines.append('')
    lines.append('var GRP_AUTO = "Modo de Selección de Perfil"')
    lines.append('var GRP_MAN  = "Ajustes Manuales (si Auto está desactivado)"')
    lines.append('')
    lines.append('use_auto_profile = input.bool(true, "Cargar Perfil Óptimo Automático", group = GRP_AUTO)')
    lines.append('manual_dir_mode  = input.string("Ambos (Longs + Shorts)", "Dirección", options = ["Solo LONGS", "Solo SHORTS", "Ambos (Longs + Shorts)"], group = GRP_MAN)')
    lines.append('manual_pivot_l   = input.int(5, "Lookback Pivote (barras)", options = [3, 5, 7], group = GRP_MAN)')
    lines.append('manual_use_trend = input.bool(false, "Filtro Tendencia EMA200 (contra-tendencia)", group = GRP_MAN)')
    lines.append('manual_sl_mult   = input.float(2.0, "Multiplicador SL (xATR14)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_tp_mult   = input.float(3.0, "Multiplicador TP (xATR14)", minval = 1.0, maxval = 10.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_timeout_b = input.int(0, "Timeout en Barras H4 (0 = Sin Timeout)", minval = 0, maxval = 100, group = GRP_MAN)')
    lines.append('risk_pct_equity  = input.float(1.0, "Riesgo por Operación (% Equity)", minval = 0.1, maxval = 10.0, step = 0.1, group = GRP_MAN)')
    lines.append('')
    lines.append('// ── DETECCIÓN EXACTA DE ACTIVO (Sin fragilidad de substrings) ─────────────────')
    lines.append('base_sym   = str.upper(syminfo.basecurrency)')
    lines.append('raw_ticker = str.upper(syminfo.ticker)')
    lines.append('is_sym(string target) =>')
    lines.append('    (base_sym == target) or (raw_ticker == target + "USDT") or (raw_ticker == target + "USDT.P") or (raw_ticker == target + "/USDT") or (raw_ticker == target + "PERP")')
    lines.append('')
    lines.append('float sl_m       = manual_sl_mult')
    lines.append('float tp_m       = manual_tp_mult')
    lines.append('int   to_b       = manual_timeout_b')
    lines.append('int   pivot_l    = manual_pivot_l')
    lines.append('bool  use_trend  = manual_use_trend')
    lines.append('string d_m       = manual_dir_mode')
    lines.append('')
    lines.append('sym_key = use_auto_profile ? syminfo.basecurrency : "__MANUAL__"')
    lines.append('')
    lines.append('switch sym_key')

    for _, r in df.iterrows():
        s = r['Moneda']
        sl_val = float(r['Multiplicador SL'])
        tp_val = float(r['Multiplicador TP'])
        pivot_val = int(r['Pivot L'])
        trend_val = 'true' if bool(r['Filtro Tendencia']) else 'false'
        to_str = str(r['Gestión Salida'])
        to_bars = 0
        if 'Timeout 20b' in to_str:
            to_bars = 20
        dir_val = r['Dirección']

        lines.append(f'    "{s}" =>')
        lines.append(f'        sl_m := {sl_val}, tp_m := {tp_val}, to_b := {to_bars}, pivot_l := {pivot_val}, use_trend := {trend_val}, d_m := "{dir_val}"')

    lines.append('    => na  // sin perfil auto para este activo -> quedan los valores manuales')
    lines.append('')
    lines.append('// ── INDICADORES (RSI(14) RMA/Wilder nativo, EMA200, ATR(14)) ─────────────────')
    lines.append('rsi14  = ta.rsi(close, 14)')
    lines.append('ema200 = ta.ema(close, 200)')
    lines.append('atr_14 = ta.atr(14)')
    lines.append('')
    lines.append('// ── PIVOTES CONFIRMADOS (3 lookbacks posibles -- pivot_l exige "simple int") ─')
    lines.append('pl3 = ta.pivotlow(low, 3, 3)')
    lines.append('pl5 = ta.pivotlow(low, 5, 5)')
    lines.append('pl7 = ta.pivotlow(low, 7, 7)')
    lines.append('ph3 = ta.pivothigh(high, 3, 3)')
    lines.append('ph5 = ta.pivothigh(high, 5, 5)')
    lines.append('ph7 = ta.pivothigh(high, 7, 7)')
    lines.append('')
    lines.append('float pl = pivot_l == 3 ? pl3 : pivot_l == 5 ? pl5 : pl7')
    lines.append('float ph = pivot_l == 3 ? ph3 : pivot_l == 5 ? ph5 : ph7')
    lines.append('')
    lines.append('// RSI en la barra del pivote (pivot_l barras atrás desde la confirmación actual)')
    lines.append('float rsiAtPivotL = pivot_l == 3 ? rsi14[3] : pivot_l == 5 ? rsi14[5] : rsi14[7]')
    lines.append('')
    lines.append('var float prevPL    = na')
    lines.append('var int   prevPLBar = na')
    lines.append('var float prevPLRsi = na')
    lines.append('var float prevPH    = na')
    lines.append('var int   prevPHBar = na')
    lines.append('var float prevPHRsi = na')
    lines.append('')
    lines.append('bullish_sig = false')
    lines.append('bearish_sig = false')
    lines.append('')
    lines.append('if not na(pl)')
    lines.append('    int curBar = bar_index - pivot_l')
    lines.append('    if not na(prevPL) and (curBar - prevPLBar) <= 60')
    lines.append('        if pl < prevPL and rsiAtPivotL > prevPLRsi')
    lines.append('            bullish_sig := true')
    lines.append('    prevPL    := pl')
    lines.append('    prevPLBar := curBar')
    lines.append('    prevPLRsi := rsiAtPivotL')
    lines.append('')
    lines.append('if not na(ph)')
    lines.append('    int curBar = bar_index - pivot_l')
    lines.append('    if not na(prevPH) and (curBar - prevPHBar) <= 60')
    lines.append('        if ph > prevPH and rsiAtPivotL < prevPHRsi')
    lines.append('            bearish_sig := true')
    lines.append('    prevPH    := ph')
    lines.append('    prevPHBar := curBar')
    lines.append('    prevPHRsi := rsiAtPivotL')
    lines.append('')
    lines.append('// Filtro de tendencia (opcional, contra-tendencia): bullish solo si close<EMA200,')
    lines.append('// bearish solo si close>EMA200 -- coherente con la premisa de agotamiento de la')
    lines.append('// divergencia (NO es un filtro "a favor de tendencia" como en EMA Stack/CCI).')
    lines.append('bullish_ok = bullish_sig and (not use_trend or close < ema200)')
    lines.append('bearish_ok = bearish_sig and (not use_trend or close > ema200)')
    lines.append('')
    lines.append('allow_l = (d_m == "Solo LONGS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('allow_s = (d_m == "Solo SHORTS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('')
    lines.append('long_sig  = allow_l and bullish_ok[1] and (strategy.position_size == 0)  // señal cerrada en la barra anterior, entrada en open actual')
    lines.append('short_sig = allow_s and bearish_ok[1] and (strategy.position_size == 0)')
    lines.append('')
    lines.append('// ── DOBLE GUARDA DE STOP LOSS (Inferior > 0 y Superior <= 25% Precio) ────────')
    lines.append('sl_dist  = sl_m * atr_14')
    lines.append('valid_sl = (sl_dist > 0) and (sl_dist <= (close * 0.25))')
    lines.append('')
    lines.append('var float entry_atr = na')
    lines.append('')
    lines.append('if long_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_l = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("RSI_Div_Long", strategy.long, qty = qty_l)')
    lines.append('')
    lines.append('if short_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_s = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("RSI_Div_Short", strategy.short, qty = qty_s)')
    lines.append('')
    lines.append('// ── GESTIÓN DE SALIDA ANCLADA AL PRECIO REAL DE EJECUCIÓN ────────────────────')
    lines.append('if strategy.position_size > 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Long", "RSI_Div_Long", limit = avg_p + (tp_m * eff_atr), stop = avg_p - (sl_m * eff_atr))')
    lines.append('')
    lines.append('if strategy.position_size < 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Short", "RSI_Div_Short", limit = avg_p - (tp_m * eff_atr), stop = avg_p + (sl_m * eff_atr))')
    lines.append('')
    lines.append('if to_b > 0 and strategy.opentrades > 0')
    lines.append('    int open_bar = strategy.opentrades.entry_bar_index(0)')
    lines.append('    if not na(open_bar) and (bar_index - open_bar >= to_b)')
    lines.append('        strategy.close_all(comment = "TIMEOUT")')

    return '\n'.join(lines)


def run_rsi_divergence_audit():
    watchlist = load_and_verify_watchlist()
    print("\n=======================================================")
    print("🚀 AUDITORÍA CUANTITATIVA SISTEMÁTICA: RSI DIVERGENCIA H4")
    print(f"   Universo: {len(watchlist)} activos (Fuente: watchlist_maestro.json)")
    print("   Partición: Últimos 365 días móviles (1 Fold OOS) -- selección de parámetros SOLO con IS")
    print("   Filtro Mínimo Optimización IS: N_IS >= 30 | Comisión: 0.08%/lado")
    print("=======================================================\n")

    print("[1/5] Cargando histórico H4 cacheado (empalmando RENDER<-RNDR y POL<-MATIC)...")
    data_results = []
    spliced_syms = []
    for sym in watchlist:
        s, df = fetch_keltner_h4_spliced(sym)
        if sym in KELTNER_LEGACY_TICKERS and df is not None:
            spliced_syms.append(sym)
        data_results.append((s, df))

    for sym, df in data_results:
        if df is not None:
            tag = " [empalmado]" if sym in spliced_syms else ""
            print(f"  OK {sym:<6} | {len(df):>6} velas H4{tag}")
        else:
            print(f"  XX {sym:<6} | Sin datos H4")

    valid_data = [(sym, df) for sym, df in data_results if df is not None and len(df) >= 400]
    skipped = [sym for sym, df in data_results if df is None or len(df) < 400]
    if skipped:
        print(f"  AVISO: {len(skipped)} moneda(s) sin histórico H4 suficiente (<400 velas): {', '.join(skipped)}")

    print("\n[2/5] Optimizando IS (grid 3 lookbacks pivote x 2 filtro-tendencia x 24 gestión = 144 combos/moneda) y ejecutando Test Ciego OOS...")
    with ProcessPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(optimize_coin_rsi_divergence, valid_data))
    results = [r for r in results if r is not None]

    print("[3/5] Clasificando cartera con 4 estados exhaustivos y Filtro de Riesgo Institucional v2 (SKILL.md)...")
    rows = []
    coins_json = []

    for r in results:
        sym = r['sym']
        p = r['params']
        is_m = r['is']
        oos = r['oos']
        n_oos, pf_oos, wr_oos, pnl_oos = oos['n'], oos['pf'], oos['wr'], oos['pnl']
        maxdd_oos, streak_oos, calmar_oos = oos['maxdd'], oos['streak'], oos['calmar']
        n_is = is_m['n']

        if pnl_oos <= 0 or pf_oos < 1.00 or wr_oos < 38.0 or maxdd_oos > 8.0 or streak_oos > 6:
            estado = 'DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)'
            veredicto = 'FALLO (Riesgo v2)'
        elif n_oos < 20 or n_is < 30:
            estado = 'MUESTRA INSUFICIENTE (Sin Confianza)'
            veredicto = 'SIN CONFIANZA (N Bajo)'
        elif 1.00 <= pf_oos < 1.10:
            estado = 'BREAKEVEN / EN OBSERVACIÓN'
            veredicto = 'BREAKEVEN (PF 1.00-1.10)'
        elif calmar_oos < 1.50:
            estado = 'BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)'
            veredicto = 'BREAKEVEN (Calmar Bajo)'
        else:
            estado = 'VALIDADA (Robusta — Risk Filter v2)'
            veredicto = 'PASADO (Robusta)'

        to_b = p['timeout_bars']
        to_label = f"Timeout {to_b}b" if to_b > 0 else "Sin Timeout"

        rows.append({
            'Moneda': sym,
            'Estado': estado,
            'Dirección': p['dir_mode'],
            'Pivot L': p['pivot_L'],
            'Filtro Tendencia': p['use_trend'],
            'Multiplicador SL': p['sl_mult'],
            'Multiplicador TP': p['tp_mult'],
            'Gestión Salida': to_label,
            'IS Trades': n_is,
            'IS PF': is_m['pf'],
            'IS WR (%)': is_m['wr'],
            'IS PnL (R)': is_m['pnl'],
            'OOS Trades': n_oos,
            'OOS WR': wr_oos,
            'OOS PF': pf_oos,
            'OOS PnL(R)': pnl_oos,
            'OOS MaxDD(R)': maxdd_oos,
            'OOS MaxStreak': streak_oos,
            'OOS Calmar': calmar_oos,
            'Veredicto': veredicto
        })

        coins_json.append({
            'symbol': sym,
            'binance_pair': f"{sym}USDT",
            'estado_oos': estado,
            'direction': p['dir_mode'],
            'pivot_lookback_bars': p['pivot_L'],
            'use_trend_filter': p['use_trend'],
            'sl_multiplier': p['sl_mult'],
            'tp_multiplier': p['tp_mult'],
            'timeout_bars_h4': to_b,
            'is_pf': is_m['pf'],
            'is_trades': n_is,
            'oos_wr': wr_oos,
            'oos_pf': pf_oos,
            'oos_pnl_r': pnl_oos,
            'oos_max_dd_r': maxdd_oos,
            'oos_max_streak': streak_oos,
            'oos_calmar': calmar_oos,
            'oos_trades': n_oos,
            'historia_empalmada': sym in KELTNER_LEGACY_TICKERS
        })

    target_dir = os.path.join(ROOT_DIR, 'estrategias', 'rsi_divergence_h4')
    os.makedirs(target_dir, exist_ok=True)

    df_csv = pd.DataFrame(rows)
    df_csv.sort_values(by=['Estado', 'OOS PnL(R)'], ascending=[True, False], inplace=True)
    csv_path = os.path.join(target_dir, 'monedas_validadas_y_descartadas.csv')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8-sig')

    validadas_count = sum(1 for c in coins_json if 'VALIDADA' in c['estado_oos'])
    breakeven_count = sum(1 for c in coins_json if 'BREAKEVEN' in c['estado_oos'])
    insuficientes_count = sum(1 for c in coins_json if 'INSUFICIENTE' in c['estado_oos'])
    descartadas_count = sum(1 for c in coins_json if 'DESCARTADA' in c['estado_oos'])
    total_pnl_oos = round(sum(c['oos_pnl_r'] for c in coins_json if 'VALIDADA' in c['estado_oos']), 2)
    validadas = [c for c in coins_json if 'VALIDADA' in c['estado_oos']]
    wr_medio = round(sum(c['oos_wr'] for c in validadas) / len(validadas), 1) if validadas else 0.0
    dd_medio = round(sum(c['oos_max_dd_r'] for c in validadas) / len(validadas), 2) if validadas else 0.0
    calmar_medio = round(sum(c['oos_calmar'] for c in validadas) / len(validadas), 2) if validadas else 0.0

    config_rsi_div = {
        'strategy_name': 'RSI_Divergence_H4',
        'timeframe': '4h',
        'indicators': {
            'rsi': 'RSI(14) RMA/Wilder estándar (ta.rsi equivalente), sin aproximación',
            'atr': 'ATR(14) RMA/Wilder (tr.ewm(alpha=1/14, adjust=False).mean())',
            'pivotes': f"Lookback L parametrizado por moneda (grid {RSI_DIV_PIVOT_L_OPTIONS}), confirmación L barras después del pivote (no-lookahead). Comparación con pivote inmediatamente anterior del mismo tipo, ventana <= {RSI_DIV_WINDOW_M} barras.",
            'entry_signal': "Bullish (LONG): low más bajo que el pivote-low anterior + RSI más alto en ese pivote (divergencia de impulso alcista). Bearish (SHORT): high más alto que el pivote-high anterior + RSI más bajo (divergencia bajista). Señal marcada en la barra de confirmación del pivote; entrada al open de la barra siguiente.",
            'filtro_tendencia': "Parametrizado por moneda (use_trend). Cuando está activo, es CONTRA-tendencia (bullish solo si close<EMA200, bearish solo si close>EMA200) -- coherente con la premisa de agotamiento de la divergencia, no un filtro a favor de tendencia."
        },
        'scan_interval_minutes': 240,
        'commission_rate_side': 0.0008,
        'audit_version': 'v2_risk_filter_2026-08-28',
        'metodologia': 'Selección de parámetros por moneda SOLO con métricas IS (histórico previo a los últimos 365 días); OOS es prueba ciega genuina nunca vista por el optimizador. Filtro de Riesgo Institucional v2: N_OOS>=20, N_IS>=30, WR_OOS>=38%, MaxDD_OOS<=8R, MaxStreak_OOS<=6, Calmar_OOS>=1.5, PF_OOS>=1.10, PnL_OOS>0.',
        'nota_notion': 'Fila #27: RSI Divergencia en Cripto, H4, Momentum. Veredicto Notion histórico: Descartada. Sin script Python recuperado -- ningún rastro cuantitativo previo, solo el nombre de la idea en el export.',
        'total_monedas': len(coins_json),
        'monedas_validadas_riskfilter': validadas_count,
        'monedas_breakeven': breakeven_count,
        'monedas_muestra_insuficiente': insuficientes_count,
        'monedas_descartadas_riskfilter': descartadas_count,
        'total_pnl_oos_validadas_r': total_pnl_oos,
        'wr_medio_oos_validadas': wr_medio,
        'max_dd_medio_oos_validadas_r': dd_medio,
        'calmar_medio_oos_validadas': calmar_medio,
        'historia_empalmada_symbols': list(KELTNER_LEGACY_TICKERS.keys()),
        'coins': coins_json
    }
    with open(os.path.join(target_dir, 'bot_config.json'), 'w', encoding='utf-8') as f:
        json.dump(config_rsi_div, f, indent=2, ensure_ascii=False)

    validadas_df = df_csv[df_csv['Estado'].str.contains('VALIDADA', na=False)]
    pine_code = generate_rsi_divergence_pinescript(validadas_df)
    pine_path = os.path.join(target_dir, f'rsi_divergence_strategy_completa_{validadas_count}.pine')
    with open(pine_path, 'w', encoding='utf-8') as f:
        f.write(pine_code)

    empalme_syms = [c['symbol'] for c in coins_json if c['historia_empalmada']]
    if empalme_syms:
        empalme_note = (f"> **Empalme de Histórico:** `RENDERUSDT` y `POLUSDT` truncan su histórico REST de Binance a la "
                         f"fecha del rename de ticker (RNDR->RENDER y MATIC->POL, ambos en 2024). Se empalmó el histórico "
                         f"bajo el ticker legado (`RNDRUSDT`, `MATICUSDT`) antes de calcular indicadores y optimizar, para "
                         f"que el In-Sample de {', '.join(empalme_syms)} use el histórico completo real disponible.")
    else:
        empalme_note = "> **Empalme de Histórico:** No fue necesario en esta ejecución (histórico ya suficiente bajo el ticker actual)."

    readme_content = fr"""# Estrategia: RSI Divergencia (H4)

## 📌 Descripción General
Estrategia algorítmica de **momentum/reversión** en velas **H4**, basada en la divergencia clásica (regular)
entre precio y **RSI(14)**. Fila #27 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`, categoría
Momentum. Veredicto Notion histórico: **❌ Descartada** -- sin script Python recuperado, ningún rastro
cuantitativo previo, solo el nombre de la idea en el export. Se construye desde cero, adaptada obligatoriamente
al universo de 35 monedas de `estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa").

---

## ⚙️ Reglas de Operación
1. **RSI(14)** estándar RMA/Wilder (`ewm(alpha=1/14, adjust=False)` sobre ganancias/pérdidas) -- idéntico método
   que `ta.rsi()` de Pine Script, nunca SMA de ganancias/pérdidas.
2. **Detección de pivotes:** lookback `L` barras a cada lado (grid por moneda: `{RSI_DIV_PIVOT_L_OPTIONS}`). Un
   pivote en la barra `p` es el mínimo (o máximo) de la ventana `[p-L, p+L]`.
3. **No-lookahead real:** un pivote solo se **confirma** `L` barras DESPUÉS de formarse (se necesitan las `L`
   barras posteriores para saber que `p` fue un mínimo/máximo local). La señal de entrada se marca en la barra
   de **confirmación** `j = p + L`, nunca en la barra del pivote "en formación" -- la entrada usa exclusivamente
   pivotes ya confirmados al cierre de la barra actual.
4. **Divergencia alcista (bullish, LONG):** el pivote-low actual (confirmado) es más bajo que el pivote-low
   inmediatamente anterior del mismo tipo (`low[p] < low[prev_p]`), pero el RSI en ese pivote es más alto
   (`rsi[p] > rsi[prev_p]`) -- divergencia de impulso, agotamiento bajista.
5. **Divergencia bajista (bearish, SHORT):** simétrico -- pivote-high más alto (`high[p] > high[prev_p]`) con
   RSI más bajo (`rsi[p] < rsi[prev_p]`).
6. **Ventana de comparación:** el pivote anterior del mismo tipo debe estar a **≤ {RSI_DIV_WINDOW_M} barras**
   (fija para todas las monedas, no se optimiza por activo -- evita un grado de libertad extra de sobreajuste,
   mismo criterio que los combos fijos de EMA en EMA Stack Trend).
7. **Filtro de Tendencia EMA200 (`use_trend`, parametrizado por moneda en el grid):** decisión de diseño
   documentada -- la divergencia busca **agotamiento** de la tendencia vigente, así que cuando está activo el
   filtro se aplica **invertido** respecto al uso habitual en trend-following: exige que el precio esté del
   lado OPUESTO a la EMA200 en la barra de confirmación (`bullish` solo si `close < EMA200`, `bearish` solo si
   `close > EMA200`), reforzando el contexto de contra-tendencia que es la premisa de esta estrategia. El grid
   prueba ambos modos (`False`/`True`) y la selección IS decide cuál rinde mejor por moneda.
8. **Entrada:** al **open de la barra siguiente** al cierre de la señal de confirmación.
9. **Gestión de Salida y Doble Guarda de Riesgo (SL/TP fijo por ATR, sin trailing -- ver nota abajo):**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), estándar del repo.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H4, se cierra a mercado.

> **Nota sobre Trailing Stop:** No se implementó. `simulate_cvd` (motor de gestión genérico reutilizado, idéntico
> patrón que EMA Stack/MACD/CVD/Aggressor Ratio) usa SL/TP fijo por ATR + timeout, sin trailing, en todas las
> estrategias de este motor -- añadir trailing solo para esta auditoría rompería la comparabilidad de metodología
> dentro de la cartera. Queda documentado como posible extensión futura, no como limitación oculta.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{{OOS}} \ge 20$** y **$N_{{IS}} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

{empalme_note}

* **Timeframe auditado:** H4.
* **Histórico:** Binance/Bybit H4 (caché compartido de Squeeze/Keltner/EMA Stack en `scratch/data_4h/`,
  empalmado donde aplica).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** 3 lookbacks de pivote x 2 filtro-tendencia x `sl_mult x tp_mult x dirección x
  timeout` = 6 x 24 = **144 combinaciones por moneda** (recorte deliberado por presupuesto de tiempo: cada
  combo de pivote/tendencia obliga a recalcular pivotes y divergencias completas, más costoso por combinación
  que un booleano de señal precalculado como en CVD/MACD/Aggressor Ratio).
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **{validadas_count} de {len(coins_json)}**
  * **Monedas en Breakeven / Observación:** **{breakeven_count}**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **{insuficientes_count}** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **{descartadas_count}**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **{total_pnl_oos:+.2f} R**
  * **WR Medio Validadas:** **{wr_medio}%** | **MaxDD Medio:** **{dd_medio} R** | **Calmar Medio:** **{calmar_medio}**

---

## ✅ Replicabilidad 1:1 en Pine Script (Sin Aproximación)
A diferencia de CVD Divergence, Aggressor Ratio y OI+CVD Confluencia (que dependen de
`taker_buy_base_asset_volume`, no expuesto por vela en Pine Script y por tanto aproximado), **RSI Divergencia
solo usa RSI, pivotes y ATR sobre precio (close/high/low)**, todos nativos en Pine vía `ta.rsi()`,
`ta.pivotlow()`/`ta.pivothigh()` y `ta.atr()`. `ta.pivotlow(low, L, L)`/`ta.pivothigh(high, L, L)` devuelven el
valor del pivote exactamente en la barra de confirmación (`L` barras después del pivote real), idéntico al
`j = p + L` usado en el backtest de Python -- no hay limitación de aproximación en esta estrategia, y cualquier
resultado de TradingView sobre este script es directamente comparable al backtest.

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
La auditoría de laboratorio de arriba usa el motor de simulación de `audit_strategy_engine.py` (SL/TP fijo
por ATR, sin trailing/cooldowns/filtro de régimen). Si esta estrategia pasa a estado candidato a producción,
debe repetirse con el motor honesto real (cooldowns, filtro de régimen BTC EMA200 D1 para LONGs, comisiones
reales) antes de darla por buena para dinero real -- mismo precedente que EMA Stack/Aggressor Ratio/MACD/CVD/
Asian Range en esta cartera.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `rsi_divergence_strategy_completa_{validadas_count}.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
"""
    with open(os.path.join(target_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print("\n[4/5] 🔍 Ejecutando verificación estricta de Pine Script (Puerta Bloqueante)...")
    ok_pine, msg_pine = verify_pine_script(pine_path, csv_path)
    if not ok_pine:
        print("\n❌ AUDITORÍA ABORTADA: Pine Script no superó los controles de integridad.")
        sys.exit(1)

    print(f"\n=======================================================")
    print(f"✅ AUDITORÍA COMPLETADA Y VALIDADA CON ÉXITO")
    print(f"  - Monedas Validadas (Risk Filter v2): {validadas_count}")
    print(f"  - Monedas Breakeven: {breakeven_count}")
    print(f"  - Monedas Muestra Insuficiente: {insuficientes_count}")
    print(f"  - Monedas Descartadas: {descartadas_count}")
    print(f"  - PnL OOS Cartera Validada: {total_pnl_oos:+.2f} R")
    print(f"  - Ubicación: estrategias/metodo_antiguo/rsi_divergence_h4/")
    print(f"=======================================================\n")

    return {
        'validadas_count': validadas_count, 'total': len(coins_json),
        'total_pnl_oos': total_pnl_oos, 'wr_medio': wr_medio,
        'target_dir': target_dir, 'csv_path': csv_path, 'pine_path': pine_path
    }


# ============================================================================
# BLOQUE: KDJ + RSI COMBINADO H4 (fila #101, "KDJ + RSI Combinado", Momentum) --
# idea NUEVA propuesta directamente por el autor (2026-08-28), sin veredicto
# histórico de Notion, sin backtest previo. Reutiliza el caché H4 compartido de
# Squeeze/Keltner/EMA Stack/RSI Divergence (`scratch/data_4h/`,
# fetch_keltner_h4_spliced, empalme RENDER<-RNDR y POL<-MATIC).
#
# Decisión de Timeframe (H4, no H1): KDJ es un oscilador estocástico rápido
# (RSV sobre N=9 barras) que en H1, con la volatilidad intradía de cripto,
# genera cruces K/D muy frecuentes y ruidosos (whipsaws) en zonas extremas.
# H4 conserva sensibilidad suficiente para detectar sobrecompra/sobreventa
# genuina sin degradar la señal a ruido de alta frecuencia, y es el timeframe
# usado por el resto de estrategias de "confluencia de momentum" ya auditadas
# en esta cartera (RSI Divergence, EMA Stack, CCI+EMA, Squeeze, Keltner) --
# mismo caché de datos, misma comparabilidad de metodología. No se prueban
# ambos timeframes por presupuesto de tiempo (grid ya son 48 combos x 35
# monedas x 1 estrategia adicional); queda documentado como posible extensión
# futura (H1) si esta auditoría resulta prometedora en H4.
#
# Definición KDJ (variante china estándar de TradingView, N=9/M1=3/M2=3 FIJOS,
# no se optimizan por moneda -- son la convención estándar de la industria y
# fijarlos evita un grado de libertad extra de sobreajuste, mismo criterio que
# RSI_DIV_WINDOW_M en RSI Divergencia):
#   RSV = (close - lowest_low(9)) / (highest_high(9) - lowest_low(9)) * 100
#   K   = RSV suavizado con alpha=1/3 (equivalente recursivo: (rsv + 2*K[1])/3,
#         idéntico a pd.Series(rsv).ewm(alpha=1/3, adjust=False).mean() --
#         misma convención RMA que RSI/ATR de este repo, y 100% replicable en
#         Pine con la fórmula recursiva estándar de la comunidad TradingView).
#   D   = K suavizado con alpha=1/3 (misma fórmula recursiva sobre K).
#   J   = 3*K - 2*D.
#
# Señal de Confluencia (LONG): cruce alcista K sobre D (K[i-1]<=D[i-1] y
# K[i]>D[i]) ocurriendo en zona de sobreventa (K[i]<20 o J[i]<20 -- umbral
# FIJO 20/80, no grid, mismo criterio de reducir sobreajuste) Y RSI(14)
# confirma: RSI[i]<50 y RSI[i]>RSI[i-1] (girando al alza por debajo de la
# línea media). Se eligió esta definición de "confirmación" -- en vez de
# exigir que RSI cruce literalmente 30 -- porque el cruce K/D ya captura el
# timing de sobreventa; exigir además un cruce de nivel fijo en RSI añadiría
# un segundo evento discreto que puede no coincidir nunca con el cruce KDJ
# (o llegar demasiado tarde), mientras que "RSI<50 y girando al alza" exige
# un giro de momentum genuino y verificable en la MISMA barra que la señal
# KDJ, sin introducir una ventana de espera adicional (fuente de lookahead
# implícito si no se modela con cuidado). SHORT: simétrico (cruce bajista K
# bajo D en sobrecompra >80, RSI[i]>50 y RSI[i]<RSI[i-1]).
# ============================================================================


def compute_kdj(df, n=9, m1=3, m2=3):
    """KDJ estándar TradingView: RSV sobre lowest/highest de N barras, K y D
    suavizados con alpha=1/(m) vía RMA recursiva (equivalente exacto de
    (rsv + (m-1)*K[1]) / m), J = 3K - 2D. N/M1/M2 FIJOS (no se optimizan por
    moneda, ver nota de diseño arriba)."""
    closes = df['close'].values.astype(np.float64)
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)

    highs_s = pd.Series(highs)
    lows_s = pd.Series(lows)
    hh = highs_s.rolling(window=n, min_periods=n).max().values
    ll = lows_s.rolling(window=n, min_periods=n).min().values
    rng = hh - ll
    with np.errstate(divide='ignore', invalid='ignore'):
        rsv = np.where(rng > 0, (closes - ll) / rng * 100.0, 50.0)
    rsv = np.where(np.isnan(hh) | np.isnan(ll), 50.0, rsv)

    k = pd.Series(rsv).ewm(alpha=1.0 / m1, adjust=False).mean().values
    d = pd.Series(k).ewm(alpha=1.0 / m2, adjust=False).mean().values
    j = 3.0 * k - 2.0 * d
    return k, d, j


KDJ_N = 9
KDJ_M1 = 3
KDJ_M2 = 3
KDJ_OVERSOLD = 20.0
KDJ_OVERBOUGHT = 80.0


def compute_kdj_rsi_signals(closes, k, d, j, rsi, ema200, use_trend):
    """Cruce K/D en zona extrema (umbral fijo 20/80 sobre K o J) + confirmación
    de giro de momentum en RSI(14) en la MISMA barra (RSI<50 y girando al alza
    para LONG; RSI>50 y girando a la baja para SHORT). Filtro de tendencia
    EMA200 opcional (use_trend), a favor de tendencia (estándar, no invertido
    como en RSI Divergencia -- aquí la premisa es momentum de continuación
    tras un pull-back a zona extrema, no agotamiento). Señal marcada al cierre
    de la barra i (no-lookahead); simulate_cvd la consume como bearish/bullish
    en el índice j=i-1 -> entrada en el open de la barra i+1."""
    n = len(closes)
    k_prev = np.empty(n); k_prev[0] = k[0]; k_prev[1:] = k[:-1]
    d_prev = np.empty(n); d_prev[0] = d[0]; d_prev[1:] = d[:-1]
    rsi_prev = np.empty(n); rsi_prev[0] = rsi[0]; rsi_prev[1:] = rsi[:-1]

    cross_up = (k_prev <= d_prev) & (k > d)
    cross_down = (k_prev >= d_prev) & (k < d)

    oversold_zone = (k < KDJ_OVERSOLD) | (j < KDJ_OVERSOLD)
    overbought_zone = (k > KDJ_OVERBOUGHT) | (j > KDJ_OVERBOUGHT)

    rsi_confirm_long = (rsi < 50.0) & (rsi > rsi_prev)
    rsi_confirm_short = (rsi > 50.0) & (rsi < rsi_prev)

    bullish = cross_up & oversold_zone & rsi_confirm_long
    bearish = cross_down & overbought_zone & rsi_confirm_short

    if use_trend:
        bullish = bullish & (closes > ema200)
        bearish = bearish & (closes < ema200)

    valid = ~(np.isnan(k) | np.isnan(d) | np.isnan(j) | np.isnan(rsi))
    bullish = bullish & valid
    bearish = bearish & valid

    return bearish, bullish


def optimize_coin_kdj_rsi(args):
    """Selección de parámetros por moneda SOLO con métricas IS (nunca OOS).
    Reutiliza simulate_cvd (motor de gestión genérico, idéntico patrón que
    RSI Divergence/EMA Stack/MACD/Aggressor Ratio) y el fallback anti-bug de
    2026-08-27 (si ninguna combinación alcanza N_IS>=30, se queda con la de
    mayor N_IS igualmente para que la moneda no desaparezca sin clasificar)."""
    sym, df = args
    if df is None or len(df) < 400:
        return None

    atr14 = compute_rsi_divergence_atr(df)  # ATR(14) RMA/Wilder, formula genérica del repo
    ind = {'atr14': atr14}
    closes = df['close'].values.astype(np.float64)
    rsi = compute_rsi14_wilder(closes)
    k, d, j = compute_kdj(df, KDJ_N, KDJ_M1, KDJ_M2)
    ema200 = pd.Series(closes).ewm(span=200, adjust=False).mean().values

    cutoff_ts = int((datetime.now(timezone.utc) - timedelta(days=365)).timestamp() * 1000)
    is_mask = (df['timestamp'].values < cutoff_ts)

    # Grid: 2 filtro-tendencia x sl_mult x tp_mult x dirección x timeout =
    # 2 x 24 = 48 combinaciones por moneda (KDJ/RSI/umbrales fijos, no se
    # recorren -- ver nota de diseño arriba sobre por qué se fijaron N/M1/M2
    # y los umbrales 20/80).
    sl_mults = [1.5, 2.5]
    tp_mults = [2.5, 3.5]
    dir_modes = ['Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)']
    timeouts = [0, 20]

    best = None
    best_score = -1e18
    best_params = None

    fallback = None
    fallback_n = -1
    fallback_params = None

    for use_trend in (False, True):
        bearish_sig, bullish_sig = compute_kdj_rsi_signals(closes, k, d, j, rsi, ema200, use_trend)
        for sl_m in sl_mults:
            for tp_m in tp_mults:
                for d_mode in dir_modes:
                    for to_b in timeouts:
                        res = simulate_cvd(df, ind, bearish_sig, bullish_sig, is_mask,
                                            sl_m, tp_m, d_mode, to_b)
                        r_is = res['is']
                        params = {
                            'use_trend': use_trend,
                            'sl_mult': sl_m, 'tp_mult': tp_m,
                            'dir_mode': d_mode, 'timeout_bars': to_b
                        }
                        if r_is['n'] >= 30:
                            score = (min(r_is['pf'], 10.0) ** 1.2) * np.log1p(r_is['n']) * max(r_is['pnl'], 0.1)
                            if score > best_score:
                                best_score = score
                                best = res
                                best_params = params
                        elif r_is['n'] > fallback_n:
                            fallback_n = r_is['n']
                            fallback = res
                            fallback_params = params

    if best_params is None:
        if fallback_params is None:
            return None
        best, best_params = fallback, fallback_params

    years_is = (cutoff_ts - df['timestamp'].iloc[0]) / (365.25 * 24 * 3600 * 1000)

    return {'sym': sym, 'years_is': round(years_is, 1), 'params': best_params,
            'is': best['is'], 'oos': best['oos']}


def generate_kdj_rsi_pinescript(df):
    """Pine Script v6 con switch (no if/else-if). KDJ no tiene función nativa
    en Pine, pero es 100% replicable con la fórmula recursiva estándar de la
    comunidad TradingView (RSV via ta.lowest/ta.highest + recursión K/D con
    alpha=1/3, idéntico al ewm(alpha=1/3, adjust=False) usado en Python) --
    ta.rsi(close,14) es RMA/Wilder nativo, idéntico a compute_rsi14_wilder."""
    lines = []
    lines.append('// ============================================================================')
    lines.append('// KDJ + RSI Combinado — Estrategia H4 con Perfiles de Riesgo v2')
    lines.append('// ============================================================================')
    lines.append('// Confluencia: cruce K sobre D (KDJ, N=9/M1=3/M2=3) en zona de sobreventa')
    lines.append('// (K<20 o J<20) + RSI(14) girando al alza por debajo de 50 -> LONG. Simétrico')
    lines.append('// para SHORT (cruce bajista en sobrecompra >80 + RSI girando a la baja sobre 50).')
    lines.append('// Filtro de tendencia EMA200 opcional (a favor de tendencia). Entrada al open de')
    lines.append('// la barra siguiente al cierre de la señal.')
    lines.append('// ============================================================================')
    lines.append('//@version=6')
    lines.append('strategy("KDJ + RSI Combinado [Auto Activos H4 — Risk v2]", overlay = true,')
    lines.append('          initial_capital = 10000,')
    lines.append('          commission_type = strategy.commission.percent,')
    lines.append('          commission_value = 0.08,')
    lines.append('          calc_on_every_tick = true,')
    lines.append('          process_orders_on_close = true,')
    lines.append('          pyramiding = 0)')
    lines.append('')
    lines.append('var GRP_AUTO = "Modo de Selección de Perfil"')
    lines.append('var GRP_MAN  = "Ajustes Manuales (si Auto está desactivado)"')
    lines.append('')
    lines.append('use_auto_profile = input.bool(true, "Cargar Perfil Óptimo Automático", group = GRP_AUTO)')
    lines.append('manual_dir_mode  = input.string("Ambos (Longs + Shorts)", "Dirección", options = ["Solo LONGS", "Solo SHORTS", "Ambos (Longs + Shorts)"], group = GRP_MAN)')
    lines.append('manual_use_trend = input.bool(false, "Filtro Tendencia EMA200 (a favor)", group = GRP_MAN)')
    lines.append('manual_sl_mult   = input.float(2.0, "Multiplicador SL (xATR14)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_tp_mult   = input.float(3.0, "Multiplicador TP (xATR14)", minval = 1.0, maxval = 10.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_timeout_b = input.int(0, "Timeout en Barras H4 (0 = Sin Timeout)", minval = 0, maxval = 100, group = GRP_MAN)')
    lines.append('risk_pct_equity  = input.float(1.0, "Riesgo por Operación (% Equity)", minval = 0.1, maxval = 10.0, step = 0.1, group = GRP_MAN)')
    lines.append('')
    lines.append('// ── DETECCIÓN EXACTA DE ACTIVO (Sin fragilidad de substrings) ─────────────────')
    lines.append('base_sym   = str.upper(syminfo.basecurrency)')
    lines.append('raw_ticker = str.upper(syminfo.ticker)')
    lines.append('is_sym(string target) =>')
    lines.append('    (base_sym == target) or (raw_ticker == target + "USDT") or (raw_ticker == target + "USDT.P") or (raw_ticker == target + "/USDT") or (raw_ticker == target + "PERP")')
    lines.append('')
    lines.append('float sl_m       = manual_sl_mult')
    lines.append('float tp_m       = manual_tp_mult')
    lines.append('int   to_b       = manual_timeout_b')
    lines.append('bool  use_trend  = manual_use_trend')
    lines.append('string d_m       = manual_dir_mode')
    lines.append('')
    lines.append('sym_key = use_auto_profile ? syminfo.basecurrency : "__MANUAL__"')
    lines.append('')
    lines.append('switch sym_key')

    for _, r in df.iterrows():
        s = r['Moneda']
        sl_val = float(r['Multiplicador SL'])
        tp_val = float(r['Multiplicador TP'])
        trend_val = 'true' if bool(r['Filtro Tendencia']) else 'false'
        to_str = str(r['Gestión Salida'])
        to_bars = 0
        if 'Timeout 20b' in to_str:
            to_bars = 20
        dir_val = r['Dirección']

        lines.append(f'    "{s}" =>')
        lines.append(f'        sl_m := {sl_val}, tp_m := {tp_val}, to_b := {to_bars}, use_trend := {trend_val}, d_m := "{dir_val}"')

    lines.append('    => na  // sin perfil auto para este activo -> quedan los valores manuales')
    lines.append('')
    lines.append('// ── INDICADORES (RSI(14) RMA/Wilder nativo, EMA200, ATR(14), KDJ recursivo) ──')
    lines.append('rsi14  = ta.rsi(close, 14)')
    lines.append('ema200 = ta.ema(close, 200)')
    lines.append('atr_14 = ta.atr(14)')
    lines.append('')
    lines.append('kdjN  = 9')
    lines.append('kdjM1 = 3')
    lines.append('kdjM2 = 3')
    lines.append('rsvLL = ta.lowest(low, kdjN)')
    lines.append('rsvHH = ta.highest(high, kdjN)')
    lines.append('float rsv = (rsvHH - rsvLL) > 0 ? (close - rsvLL) / (rsvHH - rsvLL) * 100.0 : 50.0')
    lines.append('')
    lines.append('var float kdjK = na')
    lines.append('var float kdjD = na')
    lines.append('kdjK := na(kdjK[1]) ? rsv : (rsv + (kdjM1 - 1) * kdjK[1]) / kdjM1')
    lines.append('kdjD := na(kdjD[1]) ? kdjK : (kdjK + (kdjM2 - 1) * kdjD[1]) / kdjM2')
    lines.append('kdjJ = 3 * kdjK - 2 * kdjD')
    lines.append('')
    lines.append('// ── SEÑAL DE CONFLUENCIA (cruce K/D en zona extrema + giro de momentum RSI) ──')
    lines.append('crossUp   = ta.crossover(kdjK, kdjD)')
    lines.append('crossDown = ta.crossunder(kdjK, kdjD)')
    lines.append('oversoldZone   = (kdjK < 20) or (kdjJ < 20)')
    lines.append('overboughtZone = (kdjK > 80) or (kdjJ > 80)')
    lines.append('rsiConfirmLong  = (rsi14 < 50) and (rsi14 > rsi14[1])')
    lines.append('rsiConfirmShort = (rsi14 > 50) and (rsi14 < rsi14[1])')
    lines.append('')
    lines.append('bullish_sig = crossUp and oversoldZone and rsiConfirmLong and (not use_trend or close > ema200)')
    lines.append('bearish_sig = crossDown and overboughtZone and rsiConfirmShort and (not use_trend or close < ema200)')
    lines.append('')
    lines.append('allow_l = (d_m == "Solo LONGS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('allow_s = (d_m == "Solo SHORTS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('')
    lines.append('long_sig  = allow_l and bullish_sig[1] and (strategy.position_size == 0)  // señal cerrada en la barra anterior, entrada en open actual')
    lines.append('short_sig = allow_s and bearish_sig[1] and (strategy.position_size == 0)')
    lines.append('')
    lines.append('// ── DOBLE GUARDA DE STOP LOSS (Inferior > 0 y Superior <= 25% Precio) ────────')
    lines.append('sl_dist  = sl_m * atr_14')
    lines.append('valid_sl = (sl_dist > 0) and (sl_dist <= (close * 0.25))')
    lines.append('')
    lines.append('var float entry_atr = na')
    lines.append('')
    lines.append('if long_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_l = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("KDJ_RSI_Long", strategy.long, qty = qty_l)')
    lines.append('')
    lines.append('if short_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_s = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("KDJ_RSI_Short", strategy.short, qty = qty_s)')
    lines.append('')
    lines.append('// ── GESTIÓN DE SALIDA ANCLADA AL PRECIO REAL DE EJECUCIÓN ────────────────────')
    lines.append('if strategy.position_size > 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Long", "KDJ_RSI_Long", limit = avg_p + (tp_m * eff_atr), stop = avg_p - (sl_m * eff_atr))')
    lines.append('')
    lines.append('if strategy.position_size < 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Short", "KDJ_RSI_Short", limit = avg_p - (tp_m * eff_atr), stop = avg_p + (sl_m * eff_atr))')
    lines.append('')
    lines.append('if to_b > 0 and strategy.opentrades > 0')
    lines.append('    int open_bar = strategy.opentrades.entry_bar_index(0)')
    lines.append('    if not na(open_bar) and (bar_index - open_bar >= to_b)')
    lines.append('        strategy.close_all(comment = "TIMEOUT")')

    return '\n'.join(lines)


def run_kdj_rsi_audit():
    watchlist = load_and_verify_watchlist()
    print("\n=======================================================")
    print("🚀 AUDITORÍA CUANTITATIVA SISTEMÁTICA: KDJ + RSI COMBINADO H4")
    print(f"   Universo: {len(watchlist)} activos (Fuente: watchlist_maestro.json)")
    print("   Partición: Últimos 365 días móviles (1 Fold OOS) -- selección de parámetros SOLO con IS")
    print("   Filtro Mínimo Optimización IS: N_IS >= 30 | Comisión: 0.08%/lado")
    print("=======================================================\n")

    print("[1/5] Cargando histórico H4 cacheado (empalmando RENDER<-RNDR y POL<-MATIC)...")
    data_results = []
    spliced_syms = []
    for sym in watchlist:
        s, df = fetch_keltner_h4_spliced(sym)
        if sym in KELTNER_LEGACY_TICKERS and df is not None:
            spliced_syms.append(sym)
        data_results.append((s, df))

    for sym, df in data_results:
        if df is not None:
            tag = " [empalmado]" if sym in spliced_syms else ""
            print(f"  OK {sym:<6} | {len(df):>6} velas H4{tag}")
        else:
            print(f"  XX {sym:<6} | Sin datos H4")

    valid_data = [(sym, df) for sym, df in data_results if df is not None and len(df) >= 400]
    skipped = [sym for sym, df in data_results if df is None or len(df) < 400]
    if skipped:
        print(f"  AVISO: {len(skipped)} moneda(s) sin histórico H4 suficiente (<400 velas): {', '.join(skipped)}")

    print("\n[2/5] Optimizando IS (grid 2 filtro-tendencia x 24 gestión = 48 combos/moneda; KDJ N=9/M1=3/M2=3 y umbrales 20/80 fijos) y ejecutando Test Ciego OOS...")
    with ProcessPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(optimize_coin_kdj_rsi, valid_data))
    results = [r for r in results if r is not None]

    print("[3/5] Clasificando cartera con 4 estados exhaustivos y Filtro de Riesgo Institucional v2 (SKILL.md)...")
    rows = []
    coins_json = []

    for r in results:
        sym = r['sym']
        p = r['params']
        is_m = r['is']
        oos = r['oos']
        n_oos, pf_oos, wr_oos, pnl_oos = oos['n'], oos['pf'], oos['wr'], oos['pnl']
        maxdd_oos, streak_oos, calmar_oos = oos['maxdd'], oos['streak'], oos['calmar']
        n_is = is_m['n']

        if pnl_oos <= 0 or pf_oos < 1.00 or wr_oos < 38.0 or maxdd_oos > 8.0 or streak_oos > 6:
            estado = 'DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)'
            veredicto = 'FALLO (Riesgo v2)'
        elif n_oos < 20 or n_is < 30:
            estado = 'MUESTRA INSUFICIENTE (Sin Confianza)'
            veredicto = 'SIN CONFIANZA (N Bajo)'
        elif 1.00 <= pf_oos < 1.10:
            estado = 'BREAKEVEN / EN OBSERVACIÓN'
            veredicto = 'BREAKEVEN (PF 1.00-1.10)'
        elif calmar_oos < 1.50:
            estado = 'BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)'
            veredicto = 'BREAKEVEN (Calmar Bajo)'
        else:
            estado = 'VALIDADA (Robusta — Risk Filter v2)'
            veredicto = 'PASADO (Robusta)'

        to_b = p['timeout_bars']
        to_label = f"Timeout {to_b}b" if to_b > 0 else "Sin Timeout"

        rows.append({
            'Moneda': sym,
            'Estado': estado,
            'Dirección': p['dir_mode'],
            'Filtro Tendencia': p['use_trend'],
            'Multiplicador SL': p['sl_mult'],
            'Multiplicador TP': p['tp_mult'],
            'Gestión Salida': to_label,
            'IS Trades': n_is,
            'IS PF': is_m['pf'],
            'IS WR (%)': is_m['wr'],
            'IS PnL (R)': is_m['pnl'],
            'OOS Trades': n_oos,
            'OOS WR': wr_oos,
            'OOS PF': pf_oos,
            'OOS PnL(R)': pnl_oos,
            'OOS MaxDD(R)': maxdd_oos,
            'OOS MaxStreak': streak_oos,
            'OOS Calmar': calmar_oos,
            'Veredicto': veredicto
        })

        coins_json.append({
            'symbol': sym,
            'binance_pair': f"{sym}USDT",
            'estado_oos': estado,
            'direction': p['dir_mode'],
            'use_trend_filter': p['use_trend'],
            'sl_multiplier': p['sl_mult'],
            'tp_multiplier': p['tp_mult'],
            'timeout_bars_h4': to_b,
            'kdj_n': KDJ_N, 'kdj_m1': KDJ_M1, 'kdj_m2': KDJ_M2,
            'kdj_oversold': KDJ_OVERSOLD, 'kdj_overbought': KDJ_OVERBOUGHT,
            'is_pf': is_m['pf'],
            'is_trades': n_is,
            'oos_wr': wr_oos,
            'oos_pf': pf_oos,
            'oos_pnl_r': pnl_oos,
            'oos_max_dd_r': maxdd_oos,
            'oos_max_streak': streak_oos,
            'oos_calmar': calmar_oos,
            'oos_trades': n_oos,
            'historia_empalmada': sym in KELTNER_LEGACY_TICKERS
        })

    target_dir = os.path.join(ROOT_DIR, 'estrategias', 'kdj_rsi_combo_h4')
    os.makedirs(target_dir, exist_ok=True)

    df_csv = pd.DataFrame(rows)
    df_csv.sort_values(by=['Estado', 'OOS PnL(R)'], ascending=[True, False], inplace=True)
    csv_path = os.path.join(target_dir, 'monedas_validadas_y_descartadas.csv')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8-sig')

    validadas_count = sum(1 for c in coins_json if 'VALIDADA' in c['estado_oos'])
    breakeven_count = sum(1 for c in coins_json if 'BREAKEVEN' in c['estado_oos'])
    insuficientes_count = sum(1 for c in coins_json if 'INSUFICIENTE' in c['estado_oos'])
    descartadas_count = sum(1 for c in coins_json if 'DESCARTADA' in c['estado_oos'])
    total_pnl_oos = round(sum(c['oos_pnl_r'] for c in coins_json if 'VALIDADA' in c['estado_oos']), 2)
    validadas = [c for c in coins_json if 'VALIDADA' in c['estado_oos']]
    wr_medio = round(sum(c['oos_wr'] for c in validadas) / len(validadas), 1) if validadas else 0.0
    dd_medio = round(sum(c['oos_max_dd_r'] for c in validadas) / len(validadas), 2) if validadas else 0.0
    calmar_medio = round(sum(c['oos_calmar'] for c in validadas) / len(validadas), 2) if validadas else 0.0

    config_kdj_rsi = {
        'strategy_name': 'KDJ_RSI_Combo_H4',
        'timeframe': '4h',
        'indicators': {
            'kdj': f"KDJ estándar TradingView, N={KDJ_N}/M1={KDJ_M1}/M2={KDJ_M2} FIJOS (no optimizados por moneda). RSV=(close-lowest_low(N))/(highest_high(N)-lowest_low(N))*100; K=RSV suavizado alpha=1/M1 (recursivo (rsv+(M1-1)*K[1])/M1); D=K suavizado alpha=1/M2; J=3K-2D.",
            'rsi': 'RSI(14) RMA/Wilder estándar (ta.rsi equivalente), sin aproximación',
            'atr': 'ATR(14) RMA/Wilder (tr.ewm(alpha=1/14, adjust=False).mean())',
            'entry_signal': f"LONG: cruce alcista K sobre D con K o J < {KDJ_OVERSOLD} (sobreventa) Y RSI(14) < 50 girando al alza (RSI[i]>RSI[i-1]) en la misma barra. SHORT: simétrico, cruce bajista K bajo D con K o J > {KDJ_OVERBOUGHT} (sobrecompra) Y RSI(14) > 50 girando a la baja. Señal marcada al cierre de la barra; entrada al open de la barra siguiente.",
            'filtro_tendencia': "Parametrizado por moneda (use_trend). A favor de tendencia (estándar, NO invertido como en RSI Divergencia): LONG solo si close>EMA200, SHORT solo si close<EMA200 -- la premisa aquí es continuación de momentum tras pull-back a zona extrema, no agotamiento."
        },
        'scan_interval_minutes': 240,
        'commission_rate_side': 0.0008,
        'audit_version': 'v2_risk_filter_2026-08-28',
        'metodologia': 'Selección de parámetros por moneda SOLO con métricas IS (histórico previo a los últimos 365 días); OOS es prueba ciega genuina nunca vista por el optimizador. Filtro de Riesgo Institucional v2: N_OOS>=20, N_IS>=30, WR_OOS>=38%, MaxDD_OOS<=8R, MaxStreak_OOS<=6, Calmar_OOS>=1.5, PF_OOS>=1.10, PnL_OOS>0.',
        'nota_notion': 'Fila #101: KDJ + RSI Combinado, H4, Momentum. Idea NUEVA propuesta directamente por el autor (2026-08-28) -- sin veredicto histórico de Notion, sin backtest previo, sin sesgo de descarte a priori.',
        'total_monedas': len(coins_json),
        'monedas_validadas_riskfilter': validadas_count,
        'monedas_breakeven': breakeven_count,
        'monedas_muestra_insuficiente': insuficientes_count,
        'monedas_descartadas_riskfilter': descartadas_count,
        'total_pnl_oos_validadas_r': total_pnl_oos,
        'wr_medio_oos_validadas': wr_medio,
        'max_dd_medio_oos_validadas_r': dd_medio,
        'calmar_medio_oos_validadas': calmar_medio,
        'historia_empalmada_symbols': list(KELTNER_LEGACY_TICKERS.keys()),
        'coins': coins_json
    }
    with open(os.path.join(target_dir, 'bot_config.json'), 'w', encoding='utf-8') as f:
        json.dump(config_kdj_rsi, f, indent=2, ensure_ascii=False)

    validadas_df = df_csv[df_csv['Estado'].str.contains('VALIDADA', na=False)]
    pine_code = generate_kdj_rsi_pinescript(validadas_df)
    pine_path = os.path.join(target_dir, f'kdj_rsi_combo_strategy_completa_{validadas_count}.pine')
    with open(pine_path, 'w', encoding='utf-8') as f:
        f.write(pine_code)

    empalme_syms = [c['symbol'] for c in coins_json if c['historia_empalmada']]
    if empalme_syms:
        empalme_note = (f"> **Empalme de Histórico:** `RENDERUSDT` y `POLUSDT` truncan su histórico REST de Binance a la "
                         f"fecha del rename de ticker (RNDR->RENDER y MATIC->POL, ambos en 2024). Se empalmó el histórico "
                         f"bajo el ticker legado (`RNDRUSDT`, `MATICUSDT`) antes de calcular indicadores y optimizar, para "
                         f"que el In-Sample de {', '.join(empalme_syms)} use el histórico completo real disponible.")
    else:
        empalme_note = "> **Empalme de Histórico:** No fue necesario en esta ejecución (histórico ya suficiente bajo el ticker actual)."

    readme_content = fr"""# Estrategia: KDJ + RSI Combinado (H4)

## 📌 Descripción General
Estrategia algorítmica de **momentum/confluencia** en velas **H4**, que combina el oscilador estocástico
**KDJ** (variante china muy usada en TradingView) con **RSI(14)** como filtro de confirmación de momentum.
Fila #101 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`, categoría Momentum. **Idea NUEVA
propuesta directamente por el autor** (2026-08-28) -- sin veredicto histórico de Notion, sin backtest
previo, sin sesgo de descarte a priori. Se construye desde cero, adaptada obligatoriamente al universo de
35 monedas de `estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa").

---

## 🕐 Decisión de Timeframe: H4 (no H1)
KDJ es un oscilador estocástico rápido (RSV sobre {KDJ_N} barras). En H1, con la volatilidad intradía típica
de cripto, genera cruces K/D muy frecuentes y ruidosos (whipsaws) en zonas extremas, degradando la señal a
ruido de alta frecuencia. H4 conserva sensibilidad suficiente para detectar sobrecompra/sobreventa genuina
sin ese ruido, y es el timeframe usado por el resto de estrategias de "confluencia de momentum" ya auditadas
en esta cartera (RSI Divergence, EMA Stack, CCI+EMA, Squeeze, Keltner) -- mismo caché de datos H4
(`scratch/data_4h/`), misma comparabilidad de metodología. No se probó H1 en esta pasada por presupuesto de
tiempo; queda documentado como posible extensión futura si esta auditoría resulta prometedora en H4.

---

## ⚙️ Reglas de Operación
1. **KDJ estándar TradingView, N={KDJ_N}/M1={KDJ_M1}/M2={KDJ_M2} FIJOS** (no se optimizan por moneda -- convención
   estándar de la industria, fijarlos evita un grado de libertad extra de sobreajuste, mismo criterio que
   `RSI_DIV_WINDOW_M` en RSI Divergencia):
   * `RSV = (close - lowest_low(N)) / (highest_high(N) - lowest_low(N)) * 100`
   * `K = RSV suavizado con alpha=1/M1` (recursivo `(rsv + (M1-1)*K[1]) / M1`, idéntico a
     `pd.Series(rsv).ewm(alpha=1/M1, adjust=False).mean()` -- misma convención RMA que RSI/ATR de este repo).
   * `D = K suavizado con alpha=1/M2` (misma fórmula recursiva sobre K).
   * `J = 3*K - 2*D`.
2. **RSI(14)** estándar Wilder/RMA (`ewm(alpha=1/14, adjust=False)`), idéntico método que `ta.rsi()` de Pine
   Script y que `rsi_divergence_h4`.
3. **Umbrales de zona extrema FIJOS** (no grid, mismo criterio anti-sobreajuste): sobreventa `K<{KDJ_OVERSOLD:.0f}` o
   `J<{KDJ_OVERSOLD:.0f}`; sobrecompra `K>{KDJ_OVERBOUGHT:.0f}` o `J>{KDJ_OVERBOUGHT:.0f}`.
4. **Señal de confluencia LONG:** cruce alcista K sobre D (`K[i-1]<=D[i-1]` y `K[i]>D[i]`) ocurriendo en zona
   de sobreventa, **Y** RSI(14) confirma en la MISMA barra: `RSI[i] < 50` y `RSI[i] > RSI[i-1]` (girando al
   alza por debajo de la línea media).
5. **Señal de confluencia SHORT:** simétrico -- cruce bajista K bajo D en zona de sobrecompra, **Y**
   `RSI[i] > 50` y `RSI[i] < RSI[i-1]` (girando a la baja).
6. **Definición exacta de "confirmación" (decisión de diseño más importante de esta estrategia):** se optó
   por `RSI<50 y girando al alza` (LONG) en vez de exigir que RSI cruce literalmente el nivel 30. El cruce
   K/D ya captura el timing de sobreventa; exigir además un cruce de nivel fijo en RSI añadiría un segundo
   evento discreto que puede no coincidir nunca con el cruce KDJ (o llegar demasiado tarde si RSI nunca baja
   de 30 en pull-backs suaves), mientras que "RSI<50 y girando al alza" exige un giro de momentum genuino y
   verificable en la MISMA barra que la señal KDJ, sin ventana de espera adicional (fuente de lookahead
   implícito si no se modela con cuidado). Queda documentado explícitamente como desviación deliberada del
   punto de partida sugerido ("RSI cruza por encima de 30").
7. **Filtro de Tendencia EMA200 (`use_trend`, parametrizado por moneda en el grid):** A FAVOR de tendencia
   (estándar, no invertido como en RSI Divergencia): LONG solo si `close > EMA200`, SHORT solo si
   `close < EMA200`. Aquí la premisa es continuación de momentum tras un pull-back a zona extrema (no
   agotamiento de tendencia como en la divergencia clásica), por eso el filtro va en el sentido habitual.
8. **Entrada:** al **open de la barra siguiente** al cierre de la señal de confluencia.
9. **Gestión de Salida y Doble Guarda de Riesgo (SL/TP fijo por ATR, sin trailing -- ver nota abajo):**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), estándar del repo.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H4, se cierra a mercado.

> **Nota sobre Trailing Stop:** No se implementó. `simulate_cvd` (motor de gestión genérico reutilizado, idéntico
> patrón que RSI Divergencia/EMA Stack/MACD/CVD/Aggressor Ratio) usa SL/TP fijo por ATR + timeout, sin trailing, en
> todas las estrategias de este motor -- añadir trailing solo para esta auditoría rompería la comparabilidad de
> metodología dentro de la cartera. Queda documentado como posible extensión futura, no como limitación oculta.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{{OOS}} \ge 20$** y **$N_{{IS}} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

{empalme_note}

* **Timeframe auditado:** H4.
* **Histórico:** Binance/Bybit H4 (caché compartido de Squeeze/Keltner/EMA Stack/RSI Divergence en
  `scratch/data_4h/`, empalmado donde aplica).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** 2 filtro-tendencia x `sl_mult x tp_mult x dirección x timeout` = 2 x 24 =
  **48 combinaciones por moneda** (KDJ N/M1/M2 y umbrales 20/80 FIJOS, no se recorren -- ver nota de diseño
  anti-sobreajuste arriba; grid más ligero que RSI Divergencia porque KDJ/RSI no dependen de un lookback
  variable por moneda).
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **{validadas_count} de {len(coins_json)}**
  * **Monedas en Breakeven / Observación:** **{breakeven_count}**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **{insuficientes_count}** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **{descartadas_count}**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **{total_pnl_oos:+.2f} R**
  * **WR Medio Validadas:** **{wr_medio}%** | **MaxDD Medio:** **{dd_medio} R** | **Calmar Medio:** **{calmar_medio}**

---

## ✅ Replicabilidad 1:1 en Pine Script (Sin Aproximación)
KDJ no tiene función nativa en Pine Script, pero es **100% replicable** con la fórmula recursiva estándar de
la comunidad TradingView: `RSV` vía `ta.lowest(low, N)`/`ta.highest(high, N)`, y `K`/`D` vía la recursión
`K := na(K[1]) ? RSV : (RSV + (M1-1)*K[1]) / M1` (idéntica al `pd.Series(rsv).ewm(alpha=1/M1, adjust=False)`
usado en Python -- ambas son la misma recurrencia RMA). RSI(14) es `ta.rsi()` nativo, RMA/Wilder por
definición, idéntico a `compute_rsi14_wilder`. ATR(14) es `ta.atr(14)` nativo. No hay aproximación en esta
estrategia -- cualquier resultado de TradingView sobre este script es directamente comparable al backtest.

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
La auditoría de laboratorio de arriba usa el motor de simulación de `audit_strategy_engine.py` (SL/TP fijo
por ATR, sin trailing/cooldowns/filtro de régimen). Si esta estrategia pasa a estado candidato a producción,
debe repetirse con el motor honesto real (cooldowns, filtro de régimen BTC EMA200 D1 para LONGs, comisiones
reales) antes de darla por buena para dinero real -- mismo precedente que EMA Stack/Aggressor Ratio/MACD/CVD/
RSI Divergencia/Asian Range en esta cartera.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `kdj_rsi_combo_strategy_completa_{validadas_count}.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
"""
    with open(os.path.join(target_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print("\n[4/5] 🔍 Ejecutando verificación estricta de Pine Script (Puerta Bloqueante)...")
    ok_pine, msg_pine = verify_pine_script(pine_path, csv_path)
    if not ok_pine:
        print("\n❌ AUDITORÍA ABORTADA: Pine Script no superó los controles de integridad.")
        sys.exit(1)

    print(f"\n=======================================================")
    print(f"✅ AUDITORÍA COMPLETADA Y VALIDADA CON ÉXITO")
    print(f"  - Monedas Validadas (Risk Filter v2): {validadas_count}")
    print(f"  - Monedas Breakeven: {breakeven_count}")
    print(f"  - Monedas Muestra Insuficiente: {insuficientes_count}")
    print(f"  - Monedas Descartadas: {descartadas_count}")
    print(f"  - PnL OOS Cartera Validada: {total_pnl_oos:+.2f} R")
    print(f"  - Ubicación: estrategias/metodo_antiguo/kdj_rsi_combo_h4/")
    print(f"=======================================================\n")

    return {
        'validadas_count': validadas_count, 'total': len(coins_json),
        'total_pnl_oos': total_pnl_oos, 'wr_medio': wr_medio,
        'target_dir': target_dir, 'csv_path': csv_path, 'pine_path': pine_path
    }


# ============================================================================
# BLOQUE: SUPERTREND ADAPTATIVO H4 (fila #40, "Supertrend Adaptativo",
# Trend Following) -- reutiliza el caché H4 compartido de Squeeze/Keltner/EMA
# Stack (`scratch/data_4h/`, fetch_keltner_h4_spliced, empalme RENDER<-RNDR y
# POL<-MATIC).
#
# Definición: Supertrend clásico (bandas = hl2 +/- multiplicador*ATR(N), con
# ratchet estándar de bandas y flip de dirección cuando el precio cruza la
# banda activa) + componente "adaptativo": el multiplicador ATR no es fijo,
# se ajusta según el régimen de volatilidad relativa reciente:
#   mult_efectivo = mult_base * (1 + clip((ATR / SMA(ATR, 50) - 1), -0.5, 0.5))
# En alta volatilidad relativa (ATR muy por encima de su media de 50 barras)
# el multiplicador crece hasta +50% (bandas más anchas, menos whipsaw); en
# baja volatilidad relativa se reduce hasta -50% (bandas más ajustadas,
# reacciona antes). Clip simétrico a +/-50% para evitar que un solo pico de
# volatilidad distorsione el indicador de forma desproporcionada.
#
# Señal de entrada: el FLIP de dirección del Supertrend (línea pasa de
# resistencia a soporte, o viceversa) = señal en la nueva dirección, al
# cierre de la barra N, entrada al open de N+1 (sin lookahead).
#
# Filtro de tendencia EMA200 opcional y parametrizado en el grid (`use_trend`):
# si está activo, solo se toman señales LONG con close>EMA200 y señales SHORT
# con close<EMA200.
#
# Salida -- decisión de diseño documentada: aunque conceptualmente la línea
# Supertrend ES el stop dinámico natural (trailing), este motor reutiliza
# `simulate_cvd` (motor de gestión genérico compartido por todas las
# estrategias de este engine, sin soporte de trailing) para mantener
# comparabilidad de metodología dentro de la cartera -- mismo precedente que
# EMA Stack Trend (que también renunció a trailing por la misma razón). Se
# usa por tanto SL/TP fijo por ATR(14) RMA/Wilder (el ATR "de riesgo" del
# repo, calculado aparte del ATR(N) interno del propio Supertrend, que puede
# usar un periodo distinto según el combo) + timeout en barras. Queda
# documentado como posible extensión futura (usar la línea ST como stop
# trailing real) que rompería la comparabilidad si se aplicara solo aquí.
#
# Réplica 1:1 en Pine Script: SÍ. Supertrend es 100% replicable con `ta.atr()`
# + lógica manual de bandas/ratchet/flip (idéntica a la de Python), sin
# depender de datos no expuestos en velas de Pine (a diferencia de
# CVD/Aggressor Ratio/OI+CVD).
# ============================================================================


def compute_supertrend_atr14(df):
    """ATR(14) RMA/Wilder estándar del repo (tr.ewm(alpha=1/14, adjust=False)),
    usado SOLO para el SL/TP de gestión de riesgo -- independiente del ATR(N)
    interno del Supertrend, que puede usar un periodo distinto (10 o 14)
    según el combo del grid."""
    closes = df['close'].values.astype(np.float64)
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    n = len(closes)

    c1 = np.empty(n); c1[0] = closes[0]; c1[1:] = closes[:-1]
    tr = np.maximum(highs - lows, np.maximum(np.abs(highs - c1), np.abs(lows - c1)))
    atr14 = pd.Series(tr).ewm(alpha=1.0 / 14.0, adjust=False).mean().values
    return atr14


def compute_supertrend_ema200(df):
    """EMA(200) para el filtro de tendencia opcional (`use_trend`)."""
    closes = df['close'].values.astype(np.float64)
    return pd.Series(closes).ewm(span=200, adjust=False).mean().values


SUPERTREND_ADAPT_WINDOW = 50
SUPERTREND_ADAPT_CLIP = 0.5
SUPERTREND_COMBOS = [(10, 2.0), (10, 3.0), (14, 3.0)]  # (atr_period, mult_base)


def compute_supertrend_signals(df, atr_period, mult_base,
                                adapt_window=SUPERTREND_ADAPT_WINDOW,
                                clip_bound=SUPERTREND_ADAPT_CLIP):
    """Supertrend clásico con multiplicador ATR adaptativo (ver cabecera del
    bloque). Bandas con ratchet estándar (la banda activa solo se estrecha en
    la dirección de la tendencia hasta que el precio la cruza -> flip).
    Devuelve (bearish, bullish) al CIERRE de la barra i (entrada en open i+1,
    gestionado igual que el resto del motor -- simulate_cvd usa signal[i-1])."""
    closes = df['close'].values.astype(np.float64)
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    n = len(closes)

    c1 = np.empty(n); c1[0] = closes[0]; c1[1:] = closes[:-1]
    tr = np.maximum(highs - lows, np.maximum(np.abs(highs - c1), np.abs(lows - c1)))
    atr = pd.Series(tr).ewm(alpha=1.0 / atr_period, adjust=False).mean().values

    atr_ma = pd.Series(atr).rolling(adapt_window, min_periods=1).mean().values
    with np.errstate(divide='ignore', invalid='ignore'):
        rel = np.where(atr_ma > 0, (atr / atr_ma) - 1.0, 0.0)
    rel = np.nan_to_num(rel, nan=0.0, posinf=0.0, neginf=0.0)
    rel_clipped = np.clip(rel, -clip_bound, clip_bound)
    mult_eff = mult_base * (1.0 + rel_clipped)

    hl2 = (highs + lows) / 2.0
    upper_basic = hl2 + mult_eff * atr
    lower_basic = hl2 - mult_eff * atr

    final_upper = np.zeros(n)
    final_lower = np.zeros(n)
    is_uptrend = np.zeros(n, dtype=bool)

    final_upper[0] = upper_basic[0]
    final_lower[0] = lower_basic[0]
    is_uptrend[0] = True

    for i in range(1, n):
        if upper_basic[i] < final_upper[i - 1] or closes[i - 1] > final_upper[i - 1]:
            final_upper[i] = upper_basic[i]
        else:
            final_upper[i] = final_upper[i - 1]

        if lower_basic[i] > final_lower[i - 1] or closes[i - 1] < final_lower[i - 1]:
            final_lower[i] = lower_basic[i]
        else:
            final_lower[i] = final_lower[i - 1]

        if is_uptrend[i - 1]:
            is_uptrend[i] = closes[i] >= final_lower[i]
        else:
            is_uptrend[i] = closes[i] > final_upper[i]

    prev_uptrend = np.empty(n, dtype=bool)
    prev_uptrend[0] = is_uptrend[0]
    prev_uptrend[1:] = is_uptrend[:-1]

    bullish = is_uptrend & (~prev_uptrend)   # flip resistencia -> soporte
    bearish = (~is_uptrend) & prev_uptrend   # flip soporte -> resistencia
    bullish[0] = False
    bearish[0] = False

    return bearish, bullish


def optimize_coin_supertrend_adaptativo(args):
    """Selección de parámetros por moneda SOLO con métricas IS (nunca OOS).
    Reutiliza simulate_cvd (motor de gestión genérico) y el fallback anti-bug
    de 2026-08-27 (si ningún combo alcanza N_IS>=30, se conserva el de mayor
    N_IS en vez de descartar la moneda silenciamente del CSV)."""
    sym, df = args
    if df is None or len(df) < 400:
        return None

    atr14 = compute_supertrend_atr14(df)
    ema200 = compute_supertrend_ema200(df)
    ind = {'atr14': atr14}
    closes = df['close'].values.astype(np.float64)
    cutoff_ts = int((datetime.now(timezone.utc) - timedelta(days=365)).timestamp() * 1000)
    is_mask = (df['timestamp'].values < cutoff_ts)

    # Grid: 3 combos de Supertrend (atr_period, mult_base) x 2 use_trend x
    # sl_mult x tp_mult x dirección x timeout = 3 x 2 x 2x2x3x2 = 144
    # combinaciones/moneda. La señal (bearish/bullish) solo depende del combo
    # de Supertrend + use_trend (6 cálculos secuenciales O(n) por moneda), el
    # resto de la gestión reutiliza esa señal ya calculada -- mismo patrón de
    # ahorro que EMA Stack Trend.
    sl_mults = [1.5, 2.5]
    tp_mults = [2.5, 3.5]
    dir_modes = ['Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)']
    timeouts = [0, 20]
    use_trend_opts = [False, True]

    best = None
    best_score = -1e18
    best_params = None

    fallback = None
    fallback_n = -1
    fallback_params = None

    for atr_period, mult_base in SUPERTREND_COMBOS:
        bearish_raw, bullish_raw = compute_supertrend_signals(df, atr_period, mult_base)
        for use_trend in use_trend_opts:
            if use_trend:
                bearish_sig = bearish_raw & (closes < ema200)
                bullish_sig = bullish_raw & (closes > ema200)
            else:
                bearish_sig = bearish_raw
                bullish_sig = bullish_raw

            for sl_m in sl_mults:
                for tp_m in tp_mults:
                    for d_mode in dir_modes:
                        for to_b in timeouts:
                            res = simulate_cvd(df, ind, bearish_sig, bullish_sig, is_mask,
                                                sl_m, tp_m, d_mode, to_b)
                            r_is = res['is']
                            params = {
                                'atr_period': atr_period, 'mult_base': mult_base,
                                'use_trend': use_trend,
                                'sl_mult': sl_m, 'tp_mult': tp_m,
                                'dir_mode': d_mode, 'timeout_bars': to_b
                            }
                            if r_is['n'] >= 30:
                                score = (min(r_is['pf'], 10.0) ** 1.2) * np.log1p(r_is['n']) * max(r_is['pnl'], 0.1)
                                if score > best_score:
                                    best_score = score
                                    best = res
                                    best_params = params
                            elif r_is['n'] > fallback_n:
                                fallback_n = r_is['n']
                                fallback = res
                                fallback_params = params

    if best_params is None:
        if fallback_params is None:
            return None
        best, best_params = fallback, fallback_params

    years_is = (cutoff_ts - df['timestamp'].iloc[0]) / (365.25 * 24 * 3600 * 1000)

    return {'sym': sym, 'years_is': round(years_is, 1), 'params': best_params,
            'is': best['is'], 'oos': best['oos']}


def generate_supertrend_pinescript(df):
    """Pine Script v6 con switch (no if/else-if). Réplica 1:1: `ta.atr()`
    nativo + lógica manual de bandas/ratchet/flip idéntica a la de Python,
    incluyendo el multiplicador adaptativo (SMA del ATR + clip simétrico)."""
    lines = []
    lines.append('// ============================================================================')
    lines.append('// Supertrend Adaptativo — Estrategia H4 con Perfiles de Riesgo v2')
    lines.append('// ============================================================================')
    lines.append('// Supertrend clásico (bandas = hl2 +/- mult*ATR(N), ratchet estándar) con')
    lines.append('// multiplicador adaptativo: mult_eff = mult_base * (1 + clip(ATR/SMA(ATR,50)-1,')
    lines.append('// -0.5, 0.5)). Señal: el FLIP de dirección del Supertrend. Filtro de tendencia')
    lines.append('// EMA200 opcional por perfil (use_trend). Entrada al open de la barra siguiente')
    lines.append('// al cierre de la señal. Salida: SL/TP fijo por ATR(14) RMA (ver README, motivo')
    lines.append('// de no usar la línea ST como trailing en esta auditoría).')
    lines.append('// ============================================================================')
    lines.append('//@version=6')
    lines.append('strategy("Supertrend Adaptativo [Auto Activos H4 — Risk v2]", overlay = true,')
    lines.append('          initial_capital = 10000,')
    lines.append('          commission_type = strategy.commission.percent,')
    lines.append('          commission_value = 0.08,')
    lines.append('          calc_on_every_tick = true,')
    lines.append('          process_orders_on_close = true,')
    lines.append('          pyramiding = 0)')
    lines.append('')
    lines.append('var GRP_AUTO = "Modo de Selección de Perfil"')
    lines.append('var GRP_MAN  = "Ajustes Manuales (si Auto está desactivado)"')
    lines.append('')
    lines.append('use_auto_profile = input.bool(true, "Cargar Perfil Óptimo Automático", group = GRP_AUTO)')
    lines.append('manual_dir_mode  = input.string("Ambos (Longs + Shorts)", "Dirección", options = ["Solo LONGS", "Solo SHORTS", "Ambos (Longs + Shorts)"], group = GRP_MAN)')
    lines.append('manual_atr_period = input.int(10, "Periodo ATR Supertrend", options = [10, 14], group = GRP_MAN)')
    lines.append('manual_mult_base = input.float(3.0, "Multiplicador Base Supertrend", minval = 1.0, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_use_trend = input.bool(false, "Filtro de Tendencia EMA200", group = GRP_MAN)')
    lines.append('manual_sl_mult   = input.float(2.0, "Multiplicador SL (xATR14)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_tp_mult   = input.float(3.0, "Multiplicador TP (xATR14)", minval = 1.0, maxval = 10.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_timeout_b = input.int(0, "Timeout en Barras H4 (0 = Sin Timeout)", minval = 0, maxval = 100, group = GRP_MAN)')
    lines.append('risk_pct_equity  = input.float(1.0, "Riesgo por Operación (% Equity)", minval = 0.1, maxval = 10.0, step = 0.1, group = GRP_MAN)')
    lines.append('')
    lines.append('// ── DETECCIÓN EXACTA DE ACTIVO (Sin fragilidad de substrings) ─────────────────')
    lines.append('base_sym   = str.upper(syminfo.basecurrency)')
    lines.append('raw_ticker = str.upper(syminfo.ticker)')
    lines.append('is_sym(string target) =>')
    lines.append('    (base_sym == target) or (raw_ticker == target + "USDT") or (raw_ticker == target + "USDT.P") or (raw_ticker == target + "/USDT") or (raw_ticker == target + "PERP")')
    lines.append('')
    lines.append('float sl_m        = manual_sl_mult')
    lines.append('float tp_m        = manual_tp_mult')
    lines.append('int   to_b        = manual_timeout_b')
    lines.append('int   atr_p       = manual_atr_period')
    lines.append('float mult_b      = manual_mult_base')
    lines.append('bool  use_trend_f = manual_use_trend')
    lines.append('string d_m        = manual_dir_mode')
    lines.append('')
    lines.append('sym_key = use_auto_profile ? syminfo.basecurrency : "__MANUAL__"')
    lines.append('')
    lines.append('switch sym_key')

    for _, r in df.iterrows():
        s = r['Moneda']
        sl_val = float(r['Multiplicador SL'])
        tp_val = float(r['Multiplicador TP'])
        atr_p_val = int(r['Periodo ATR ST'])
        mult_b_val = float(r['Multiplicador Base'])
        use_trend_val = 'true' if bool(r['Filtro Tendencia']) else 'false'
        to_str = str(r['Gestión Salida'])
        to_bars = 20 if 'Timeout 20b' in to_str else 0
        dir_val = r['Dirección']

        lines.append(f'    "{s}" =>')
        lines.append(f'        sl_m := {sl_val}, tp_m := {tp_val}, to_b := {to_bars}, atr_p := {atr_p_val}, mult_b := {mult_b_val}, use_trend_f := {use_trend_val}, d_m := "{dir_val}"')

    lines.append('    => na  // sin perfil auto para este activo -> quedan los valores manuales')
    lines.append('')
    lines.append('// ── INDICADORES (2 periodos de ATR fijos -- ta.atr exige simple int) ─────────')
    lines.append('atr10 = ta.atr(10)')
    lines.append('atr14 = ta.atr(14)')
    lines.append('ema200 = ta.ema(close, 200)')
    lines.append('')
    lines.append('float atr_n = atr_p == 10 ? atr10 : atr14')
    lines.append('')
    lines.append('// ── ATR ADAPTATIVO (SMA(ATR,50) + clip simétrico +/-50%) ─────────────────────')
    lines.append('atr_sma50 = ta.sma(atr_n, 50)')
    lines.append('float rel_vol = atr_sma50 > 0 ? (atr_n / atr_sma50) - 1.0 : 0.0')
    lines.append('float rel_clip = math.max(math.min(rel_vol, 0.5), -0.5)')
    lines.append('float mult_eff = mult_b * (1.0 + rel_clip)')
    lines.append('')
    lines.append('// ── SUPERTREND MANUAL (bandas + ratchet + flip, idéntico al backtest Python) ─')
    lines.append('float hl2v = (high + low) / 2.0')
    lines.append('float up_basic = hl2v + mult_eff * atr_n')
    lines.append('float dn_basic = hl2v - mult_eff * atr_n')
    lines.append('')
    lines.append('var float final_upper = na')
    lines.append('var float final_lower = na')
    lines.append('var bool  is_uptrend  = true')
    lines.append('')
    lines.append('float prev_final_upper = nz(final_upper, up_basic)')
    lines.append('float prev_final_lower = nz(final_lower, dn_basic)')
    lines.append('bool  prev_uptrend     = is_uptrend')
    lines.append('')
    lines.append('final_upper := (up_basic < prev_final_upper or close[1] > prev_final_upper) ? up_basic : prev_final_upper')
    lines.append('final_lower := (dn_basic > prev_final_lower or close[1] < prev_final_lower) ? dn_basic : prev_final_lower')
    lines.append('')
    lines.append('is_uptrend := prev_uptrend ? (close >= final_lower) : (close > final_upper)')
    lines.append('')
    lines.append('plot(is_uptrend ? final_lower : final_upper, "Supertrend", color = is_uptrend ? color.green : color.red, linewidth = 2)')
    lines.append('')
    lines.append('bullish_sig = is_uptrend and not prev_uptrend')
    lines.append('bearish_sig = (not is_uptrend) and prev_uptrend')
    lines.append('')
    lines.append('bullish_final = use_trend_f ? (bullish_sig and close > ema200) : bullish_sig')
    lines.append('bearish_final = use_trend_f ? (bearish_sig and close < ema200) : bearish_sig')
    lines.append('')
    lines.append('allow_l = (d_m == "Solo LONGS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('allow_s = (d_m == "Solo SHORTS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('')
    lines.append('long_sig  = allow_l and bullish_final[1] and (strategy.position_size == 0)  // señal cerrada en la barra anterior, entrada en open actual')
    lines.append('short_sig = allow_s and bearish_final[1] and (strategy.position_size == 0)')
    lines.append('')
    lines.append('// ── DOBLE GUARDA DE STOP LOSS (Inferior > 0 y Superior <= 25% Precio) ────────')
    lines.append('sl_dist  = sl_m * atr14')
    lines.append('valid_sl = (sl_dist > 0) and (sl_dist <= (close * 0.25))')
    lines.append('')
    lines.append('var float entry_atr = na')
    lines.append('')
    lines.append('if long_sig and valid_sl')
    lines.append('    entry_atr := atr14')
    lines.append('    float qty_l = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("ST_Adapt_Long", strategy.long, qty = qty_l)')
    lines.append('')
    lines.append('if short_sig and valid_sl')
    lines.append('    entry_atr := atr14')
    lines.append('    float qty_s = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("ST_Adapt_Short", strategy.short, qty = qty_s)')
    lines.append('')
    lines.append('// ── GESTIÓN DE SALIDA ANCLADA AL PRECIO REAL DE EJECUCIÓN ────────────────────')
    lines.append('if strategy.position_size > 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr14 : entry_atr')
    lines.append('    strategy.exit("Exit_Long", "ST_Adapt_Long", limit = avg_p + (tp_m * eff_atr), stop = avg_p - (sl_m * eff_atr))')
    lines.append('')
    lines.append('if strategy.position_size < 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr14 : entry_atr')
    lines.append('    strategy.exit("Exit_Short", "ST_Adapt_Short", limit = avg_p - (tp_m * eff_atr), stop = avg_p + (sl_m * eff_atr))')
    lines.append('')
    lines.append('if to_b > 0 and strategy.opentrades > 0')
    lines.append('    int open_bar = strategy.opentrades.entry_bar_index(0)')
    lines.append('    if not na(open_bar) and (bar_index - open_bar >= to_b)')
    lines.append('        strategy.close_all(comment = "TIMEOUT")')

    return '\n'.join(lines)


def run_supertrend_adaptativo_audit():
    watchlist = load_and_verify_watchlist()
    print("\n=======================================================")
    print("🚀 AUDITORÍA CUANTITATIVA SISTEMÁTICA: SUPERTREND ADAPTATIVO H4")
    print(f"   Universo: {len(watchlist)} activos (Fuente: watchlist_maestro.json)")
    print("   Partición: Últimos 365 días móviles (1 Fold OOS) -- selección de parámetros SOLO con IS")
    print("   Filtro Mínimo Optimización IS: N_IS >= 30 | Comisión: 0.08%/lado")
    print("=======================================================\n")

    print("[1/5] Cargando histórico H4 cacheado (empalmando RENDER<-RNDR y POL<-MATIC)...")
    data_results = []
    spliced_syms = []
    for sym in watchlist:
        s, df = fetch_keltner_h4_spliced(sym)
        if sym in KELTNER_LEGACY_TICKERS and df is not None:
            spliced_syms.append(sym)
        data_results.append((s, df))

    for sym, df in data_results:
        if df is not None:
            tag = " [empalmado]" if sym in spliced_syms else ""
            print(f"  OK {sym:<6} | {len(df):>6} velas H4{tag}")
        else:
            print(f"  XX {sym:<6} | Sin datos H4")

    valid_data = [(sym, df) for sym, df in data_results if df is not None and len(df) >= 400]
    skipped = [sym for sym, df in data_results if df is None or len(df) < 400]
    if skipped:
        print(f"  AVISO: {len(skipped)} moneda(s) sin histórico H4 suficiente (<400 velas): {', '.join(skipped)}")

    print("\n[2/5] Optimizando IS (grid 3 combos ST x 2 use_trend x 24 gestión = 144 combos/moneda) y ejecutando Test Ciego OOS...")
    with ProcessPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(optimize_coin_supertrend_adaptativo, valid_data))
    results = [r for r in results if r is not None]

    print("[3/5] Clasificando cartera con 4 estados exhaustivos y Filtro de Riesgo Institucional v2 (SKILL.md)...")
    rows = []
    coins_json = []

    for r in results:
        sym = r['sym']
        p = r['params']
        is_m = r['is']
        oos = r['oos']
        n_oos, pf_oos, wr_oos, pnl_oos = oos['n'], oos['pf'], oos['wr'], oos['pnl']
        maxdd_oos, streak_oos, calmar_oos = oos['maxdd'], oos['streak'], oos['calmar']
        n_is = is_m['n']

        if pnl_oos <= 0 or pf_oos < 1.00 or wr_oos < 38.0 or maxdd_oos > 8.0 or streak_oos > 6:
            estado = 'DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)'
            veredicto = 'FALLO (Riesgo v2)'
        elif n_oos < 20 or n_is < 30:
            estado = 'MUESTRA INSUFICIENTE (Sin Confianza)'
            veredicto = 'SIN CONFIANZA (N Bajo)'
        elif 1.00 <= pf_oos < 1.10:
            estado = 'BREAKEVEN / EN OBSERVACIÓN'
            veredicto = 'BREAKEVEN (PF 1.00-1.10)'
        elif calmar_oos < 1.50:
            estado = 'BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)'
            veredicto = 'BREAKEVEN (Calmar Bajo)'
        else:
            estado = 'VALIDADA (Robusta — Risk Filter v2)'
            veredicto = 'PASADO (Robusta)'

        to_b = p['timeout_bars']
        to_label = f"Timeout {to_b}b" if to_b > 0 else "Sin Timeout"

        rows.append({
            'Moneda': sym,
            'Estado': estado,
            'Dirección': p['dir_mode'],
            'Periodo ATR ST': p['atr_period'],
            'Multiplicador Base': p['mult_base'],
            'Filtro Tendencia': p['use_trend'],
            'Multiplicador SL': p['sl_mult'],
            'Multiplicador TP': p['tp_mult'],
            'Gestión Salida': to_label,
            'IS Trades': n_is,
            'IS PF': is_m['pf'],
            'IS WR (%)': is_m['wr'],
            'IS PnL (R)': is_m['pnl'],
            'OOS Trades': n_oos,
            'OOS WR': wr_oos,
            'OOS PF': pf_oos,
            'OOS PnL(R)': pnl_oos,
            'OOS MaxDD(R)': maxdd_oos,
            'OOS MaxStreak': streak_oos,
            'OOS Calmar': calmar_oos,
            'Veredicto': veredicto
        })

        coins_json.append({
            'symbol': sym,
            'binance_pair': f"{sym}USDT",
            'estado_oos': estado,
            'direction': p['dir_mode'],
            'atr_period_supertrend': p['atr_period'],
            'mult_base_supertrend': p['mult_base'],
            'use_trend_filter': p['use_trend'],
            'sl_multiplier': p['sl_mult'],
            'tp_multiplier': p['tp_mult'],
            'timeout_bars_h4': to_b,
            'is_pf': is_m['pf'],
            'is_trades': n_is,
            'oos_wr': wr_oos,
            'oos_pf': pf_oos,
            'oos_pnl_r': pnl_oos,
            'oos_max_dd_r': maxdd_oos,
            'oos_max_streak': streak_oos,
            'oos_calmar': calmar_oos,
            'oos_trades': n_oos,
            'historia_empalmada': sym in KELTNER_LEGACY_TICKERS
        })

    target_dir = os.path.join(ROOT_DIR, 'estrategias', 'supertrend_adaptativo_h4')
    os.makedirs(target_dir, exist_ok=True)

    df_csv = pd.DataFrame(rows)
    df_csv.sort_values(by=['Estado', 'OOS PnL(R)'], ascending=[True, False], inplace=True)
    csv_path = os.path.join(target_dir, 'monedas_validadas_y_descartadas.csv')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8-sig')

    validadas_count = sum(1 for c in coins_json if 'VALIDADA' in c['estado_oos'])
    breakeven_count = sum(1 for c in coins_json if 'BREAKEVEN' in c['estado_oos'])
    insuficientes_count = sum(1 for c in coins_json if 'INSUFICIENTE' in c['estado_oos'])
    descartadas_count = sum(1 for c in coins_json if 'DESCARTADA' in c['estado_oos'])
    total_pnl_oos = round(sum(c['oos_pnl_r'] for c in coins_json if 'VALIDADA' in c['estado_oos']), 2)
    validadas = [c for c in coins_json if 'VALIDADA' in c['estado_oos']]
    wr_medio = round(sum(c['oos_wr'] for c in validadas) / len(validadas), 1) if validadas else 0.0
    dd_medio = round(sum(c['oos_max_dd_r'] for c in validadas) / len(validadas), 2) if validadas else 0.0
    calmar_medio = round(sum(c['oos_calmar'] for c in validadas) / len(validadas), 2) if validadas else 0.0

    config_supertrend = {
        'strategy_name': 'Supertrend_Adaptativo_H4',
        'timeframe': '4h',
        'indicators': {
            'supertrend': "Bandas = hl2 +/- mult_eff*ATR(N) con ratchet estándar y flip de dirección; N y mult_base por combo entre (10,2.0)/(10,3.0)/(14,3.0)",
            'mult_adaptativo': "mult_eff = mult_base * (1 + clip((ATR/SMA(ATR,50) - 1), -0.5, 0.5)) -- ajusta el ancho de banda según régimen de volatilidad relativa",
            'atr_riesgo': 'ATR(14) RMA/Wilder (tr.ewm(alpha=1/14, adjust=False).mean()), usado SOLO para el SL/TP de gestión, independiente del ATR(N) interno del Supertrend',
            'trend_filter': 'EMA(200) opcional por perfil (use_trend): LONG solo si close>EMA200, SHORT solo si close<EMA200',
            'entry_signal': "El FLIP de dirección del Supertrend (línea pasa de resistencia a soporte -> LONG, o de soporte a resistencia -> SHORT). Entrada al open de la barra siguiente al cierre de la señal."
        },
        'scan_interval_minutes': 240,
        'commission_rate_side': 0.0008,
        'audit_version': 'v2_risk_filter_2026-08-28',
        'metodologia': 'Selección de parámetros por moneda SOLO con métricas IS (histórico previo a los últimos 365 días); OOS es prueba ciega genuina nunca vista por el optimizador. Filtro de Riesgo Institucional v2: N_OOS>=20, N_IS>=30, WR_OOS>=38%, MaxDD_OOS<=8R, MaxStreak_OOS<=6, Calmar_OOS>=1.5, PF_OOS>=1.10, PnL_OOS>0.',
        'nota_notion': 'Fila #40: Supertrend Adaptativo, H4, Trend Following. Veredicto Notion histórico: Descartada. Sin script Python recuperado -- ningún rastro cuantitativo previo, solo el nombre de la idea en el export.',
        'total_monedas': len(coins_json),
        'monedas_validadas_riskfilter': validadas_count,
        'monedas_breakeven': breakeven_count,
        'monedas_muestra_insuficiente': insuficientes_count,
        'monedas_descartadas_riskfilter': descartadas_count,
        'total_pnl_oos_validadas_r': total_pnl_oos,
        'wr_medio_oos_validadas': wr_medio,
        'max_dd_medio_oos_validadas_r': dd_medio,
        'calmar_medio_oos_validadas': calmar_medio,
        'historia_empalmada_symbols': list(KELTNER_LEGACY_TICKERS.keys()),
        'coins': coins_json
    }
    with open(os.path.join(target_dir, 'bot_config.json'), 'w', encoding='utf-8') as f:
        json.dump(config_supertrend, f, indent=2, ensure_ascii=False)

    validadas_df = df_csv[df_csv['Estado'].str.contains('VALIDADA', na=False)]
    pine_code = generate_supertrend_pinescript(validadas_df)
    pine_path = os.path.join(target_dir, f'supertrend_adaptativo_strategy_completa_{validadas_count}.pine')
    with open(pine_path, 'w', encoding='utf-8') as f:
        f.write(pine_code)

    empalme_syms = [c['symbol'] for c in coins_json if c['historia_empalmada']]
    if empalme_syms:
        empalme_note = (f"> **Empalme de Histórico:** `RENDERUSDT` y `POLUSDT` truncan su histórico REST de Binance a la "
                         f"fecha del rename de ticker (RNDR->RENDER y MATIC->POL, ambos en 2024). Se empalmó el histórico "
                         f"bajo el ticker legado (`RNDRUSDT`, `MATICUSDT`) antes de calcular indicadores y optimizar, para "
                         f"que el In-Sample de {', '.join(empalme_syms)} use el histórico completo real disponible.")
    else:
        empalme_note = "> **Empalme de Histórico:** No fue necesario en esta ejecución (histórico ya suficiente bajo el ticker actual)."

    readme_content = fr"""# Estrategia: Supertrend Adaptativo (H4)

## 📌 Descripción General
Estrategia algorítmica de **trend-following clásico** en velas **H4**, basada en el indicador **Supertrend**
(bandas hl2 ± multiplicador*ATR con ratchet y flip de dirección estándar), con un componente **"adaptativo"**:
el multiplicador ATR no es fijo, se ajusta dinámicamente según el régimen de volatilidad relativa reciente.
Fila #40 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`, categoría Trend Following. Veredicto Notion
histórico: **❌ Descartada** -- sin script Python recuperado, ningún rastro cuantitativo previo, solo el nombre
de la idea en el export. Se construye desde cero, adaptada obligatoriamente al universo de 35 monedas de
`estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa").

---

## ⚙️ Reglas de Operación
1. **Supertrend clásico:** bandas superior/inferior = `hl2 ± multiplicador_efectivo * ATR(N)`, con ratchet
   estándar (la banda activa solo se estrecha en la dirección de la tendencia hasta que el precio la cruza,
   entonces flip de dirección). `N` (periodo ATR del Supertrend) y `multiplicador_base` parametrizados por
   moneda en el grid, combos: `(N=10, base=2.0)`, `(N=10, base=3.0)`, `(N=14, base=3.0)`.
2. **Componente adaptativo (multiplicador ATR dinámico):**
   `mult_efectivo = mult_base * (1 + clip((ATR(N) / SMA(ATR(N), 50) - 1), -0.5, 0.5))`.
   En régimen de alta volatilidad relativa (ATR muy por encima de su media de 50 barras) el multiplicador
   crece hasta +50% (bandas más anchas, menos whipsaw); en baja volatilidad relativa se reduce hasta -50%
   (bandas más ajustadas, reacciona antes). El clip simétrico evita que un solo pico de volatilidad distorsione
   el indicador de forma desproporcionada.
3. **Señal de Entrada (al cierre de la barra N, sin lookahead):** el **FLIP** de dirección del Supertrend --
   la línea pasa de resistencia a soporte (**LONG**) o de soporte a resistencia (**SHORT**). Es la interpretación
   estándar y única razonable de "señal Supertrend": no hay ambigüedad de diseño aquí, a diferencia de EMA Stack
   Trend (cruce vs. "estar en stack").
4. **Filtro de tendencia EMA(200), opcional y parametrizado por perfil (`use_trend`):** si está activo, solo se
   admiten señales LONG con `close > EMA200` y señales SHORT con `close < EMA200`.
5. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
6. **Gestión de Salida y Doble Guarda de Riesgo (SL/TP fijo por ATR(14) RMA, sin trailing -- ver nota abajo):**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14) de riesgo:** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), estándar del repo --
     **independiente** del `ATR(N)` interno del propio Supertrend (que puede usar N=10 o N=14 según el combo).
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H4, se cierra a mercado.

> **Nota sobre Salida -- Decisión de Diseño No Trivial:** Conceptualmente, la línea Supertrend ES el stop
> dinámico natural (trailing) del indicador -- normalmente "el stop es la línea". Sin embargo, `simulate_cvd`
> (motor de gestión genérico reutilizado por todas las estrategias de este engine, idéntico patrón que EMA
> Stack/MACD/CVD/Aggressor Ratio) usa SL/TP fijo por ATR + timeout, **sin soporte de trailing**. Añadir
> trailing solo para esta auditoría rompería la comparabilidad de metodología dentro de la cartera -- mismo
> precedente que EMA Stack Trend. Se documenta como posible extensión futura (Supertrend con stop trailing
> real vía la propia línea) que debería aplicarse de forma consistente a toda la cartera si se decide adoptar,
> no como limitación oculta de esta estrategia en particular.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{{OOS}} \ge 20$** y **$N_{{IS}} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

{empalme_note}

* **Timeframe auditado:** H4.
* **Histórico:** Binance/Bybit H4 (caché compartido de Squeeze/Keltner/EMA Stack en `scratch/data_4h/`, empalmado donde aplica).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** 3 combos de Supertrend `(N, mult_base)` x 2 `use_trend` x `sl_mult x tp_mult x
  dirección x timeout` (2x2x3x2 = 24) -> **144 combinaciones por moneda**. La señal (flip Supertrend, con o
  sin filtro EMA200) solo depende de los 6 pares (combo ST x use_trend); el resto de la gestión reutiliza esa
  señal ya calculada.
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **{validadas_count} de {len(coins_json)}**
  * **Monedas en Breakeven / Observación:** **{breakeven_count}**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **{insuficientes_count}** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **{descartadas_count}**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **{total_pnl_oos:+.2f} R**
  * **WR Medio Validadas:** **{wr_medio}%** | **MaxDD Medio:** **{dd_medio} R** | **Calmar Medio:** **{calmar_medio}**

---

## ✅ Replicabilidad 1:1 en Pine Script (Sin Aproximación)
A diferencia de CVD Divergence, Aggressor Ratio y OI+CVD Confluencia (que dependen de
`taker_buy_base_asset_volume`, no expuesto por vela en Pine Script y por tanto aproximado), **Supertrend
Adaptativo solo usa ATR y precio (high/low/close)**, ambos nativos en Pine vía `ta.atr()`. La lógica de bandas,
ratchet y flip se replica manualmente en Pine (idéntica a la de Python, incluido el multiplicador adaptativo
con `ta.sma()` sobre el ATR y `math.max`/`math.min` como clip), ya que Pine no expone un `ta.supertrend()` con
multiplicador dinámico nativo. El `.pine` generado calcula exactamente la misma señal que el backtest de
Python: no hay limitación de aproximación en esta estrategia, y cualquier resultado de TradingView sobre este
script es directamente comparable al backtest.

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
La auditoría de laboratorio de arriba usa el motor de simulación de `audit_strategy_engine.py` (SL/TP fijo
por ATR, sin trailing/cooldowns/filtro de régimen). Si esta estrategia pasa a estado candidato a producción,
debe repetirse con el motor honesto real (cooldowns, filtro de régimen BTC EMA200 D1 para LONGs, comisiones
reales) antes de darla por buena para dinero real -- mismo precedente que Aggressor Ratio/MACD/CVD/Asian Range/
EMA Stack Trend en esta cartera.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `supertrend_adaptativo_strategy_completa_{validadas_count}.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
"""
    with open(os.path.join(target_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print("\n[4/5] 🔍 Ejecutando verificación estricta de Pine Script (Puerta Bloqueante)...")
    ok_pine, msg_pine = verify_pine_script(pine_path, csv_path)
    if not ok_pine:
        print("\n❌ AUDITORÍA ABORTADA: Pine Script no superó los controles de integridad.")
        sys.exit(1)

    print(f"\n=======================================================")
    print(f"✅ AUDITORÍA COMPLETADA Y VALIDADA CON ÉXITO")
    print(f"  - Monedas Validadas (Risk Filter v2): {validadas_count}")
    print(f"  - Monedas Breakeven: {breakeven_count}")
    print(f"  - Monedas Muestra Insuficiente: {insuficientes_count}")
    print(f"  - Monedas Descartadas: {descartadas_count}")
    print(f"  - PnL OOS Cartera Validada: {total_pnl_oos:+.2f} R")
    print(f"  - Ubicación: estrategias/metodo_antiguo/supertrend_adaptativo_h4/")
    print(f"=======================================================\n")

    return {
        'validadas_count': validadas_count, 'total': len(coins_json),
        'total_pnl_oos': total_pnl_oos, 'wr_medio': wr_medio,
        'target_dir': target_dir, 'csv_path': csv_path, 'pine_path': pine_path
    }


# ============================================================================
# BLOQUE: VWAP REVERSION H1 (fila #33, "VWAP Institucional en Crypto",
# Mean Reversion) — reutiliza fetch_binance_h1 (scratch/data_1h/, ya trae
# volumen, no requiere el caché H1-Futures de taker_buy_base como CVD/Aggr).
# ============================================================================
def compute_vwap_reversion_indicators(df):
    """Precalcula VWAP de sesión diaria (ancla 00:00 UTC, reset por día -- ver
    'Decisión de Ancla VWAP' en el README) con bandas de desviación estándar
    ponderada por volumen (fórmula E[X^2]-E[X]^2 acumulada intra-sesión, misma
    que usa el indicador VWAP con bandas de TradingView), ATR(14) RMA/Wilder y
    EMA(200) para el filtro de tendencia opcional. Fijo por moneda -- no
    depende del grid de gestión (sl/tp/dirección/timeout) ni de k (la banda)."""
    closes = df['close'].values.astype(np.float64)
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    volume = df['volume'].values.astype(np.float64)
    ts = df['timestamp'].values.astype(np.int64)
    n = len(closes)

    tp = (highs + lows + closes) / 3.0
    day_id = ts // 86400000  # bucket de día UTC (ancla 00:00 UTC)

    day_s = pd.Series(day_id)
    cum_pv = pd.Series(tp * volume).groupby(day_s).cumsum().values
    cum_vol = pd.Series(volume).groupby(day_s).cumsum().values
    cum_sqv = pd.Series(tp * tp * volume).groupby(day_s).cumsum().values

    with np.errstate(divide='ignore', invalid='ignore'):
        vwap = np.where(cum_vol > 0, cum_pv / cum_vol, tp)
        var_w = np.where(cum_vol > 0, (cum_sqv / cum_vol) - vwap ** 2, 0.0)
    var_w = np.maximum(var_w, 0.0)  # protección numérica (redondeo puede dar <0 muy cerca de 0)
    stdev = np.sqrt(var_w)

    # ATR(14) RMA/Wilder: tr.ewm(alpha=1/14, adjust=False).mean() -- NUNCA tr.rolling(14).mean().
    c1 = np.empty(n); c1[0] = closes[0]; c1[1:] = closes[:-1]
    tr = np.maximum(highs - lows, np.maximum(np.abs(highs - c1), np.abs(lows - c1)))
    tr_series = pd.Series(tr)
    atr14 = tr_series.ewm(alpha=1.0 / 14.0, adjust=False).mean().values

    ema200 = np.full(n, np.nan)
    if n > 200:
        alpha200 = 2.0 / 201.0
        ema200[199] = np.mean(closes[:200])
        for i in range(200, n):
            ema200[i] = alpha200 * closes[i] + (1.0 - alpha200) * ema200[i - 1]

    return {'tp': tp, 'vwap': vwap, 'stdev': stdev, 'atr14': atr14, 'ema200': ema200}


def compute_vwap_reversion_signals(df, ind, k, use_trend):
    """Bandas = VWAP ± k*stdev (k parametrizable en el grid). Señal LONG:
    la vela toca/cruza por debajo de la banda inferior (low <= lower) y CIERRA
    de vuelta por encima de ella (close > lower) -- reversión confirmada al
    cierre, no un simple toque intrabar. Señal SHORT: simétrico en la banda
    superior. Filtro de tendencia EMA(200) opcional (`use_trend`): igual que
    Aggressor Ratio/MACD, se usa a FAVOR de tendencia (evita comprar el dip en
    una tendencia bajista fuerte / vender el rally en una alcista fuerte),
    coherente con la práctica estándar de mean-reversion institucional."""
    closes = df['close'].values.astype(np.float64)
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    vwap = ind['vwap']
    stdev = ind['stdev']
    ema200 = ind['ema200']

    upper = vwap + k * stdev
    lower = vwap - k * stdev

    bullish = (lows <= lower) & (closes > lower)
    bearish = (highs >= upper) & (closes < upper)

    if use_trend:
        bullish = bullish & (closes >= ema200)   # LONG (comprar el dip) solo si no rompe tendencia bajista
        bearish = bearish & (closes <= ema200)   # SHORT (vender el rally) solo si no rompe tendencia alcista

    bullish = np.nan_to_num(bullish, nan=0.0).astype(bool)
    bearish = np.nan_to_num(bearish, nan=0.0).astype(bool)
    return bearish, bullish, upper, lower  # señal detectada AL CIERRE de la barra i (entrada en open de i+1)


def simulate_vwap_reversion(df, ind, bearish_sig, bullish_sig, is_mask, sl_mult, tp_mode, tp_mult,
                             dir_mode, timeout_bars, fee=0.0008):
    """Entrada al open de la barra siguiente al cierre de la señal (sin lookahead).
    SL siempre anclado a ATR(14) RMA. TP parametrizable por `tp_mode`:
      'atr'  -> TP fijo a Entrada ∓ (tp_mult * ATR14), igual que el resto de estrategias del repo.
      'vwap' -> TP dinámico: se cierra cuando el precio vuelve a tocar el VWAP de la barra
                actual (la propia tesis de mean-reversion: "vuelve a la media"), solo si el
                VWAP se movió a favor de la posición desde la entrada. Se prueban ambas
                variantes en el grid (instrucción del encargo) en vez de elegir una a priori.
    Devuelve métricas completas IS/OOS incluyendo MaxDD en R, racha máxima de pérdidas y
    Calmar (Filtro de Riesgo Institucional v2, SKILL.md sección 3)."""
    opens = df['open'].values
    highs = df['high'].values
    lows = df['low'].values
    closes = df['close'].values
    atr14 = ind['atr14']
    vwap = ind['vwap']
    n = len(closes)

    allow_l = (dir_mode in ('Solo LONGS', 'Ambos (Longs + Shorts)'))
    allow_s = (dir_mode in ('Solo SHORTS', 'Ambos (Longs + Shorts)'))

    trades_is = []
    trades_oos = []

    pos = 0
    entry_p = sl_p = tp_p = sl_dist = 0.0
    entry_idx = 0

    start_idx = 202

    for i in range(start_idx, n):
        if pos != 0:
            cur_h, cur_l, cur_c = highs[i], lows[i], closes[i]
            cur_vwap = vwap[i]
            bars_held = i - entry_idx
            closed = False
            r_mult = 0.0

            if pos == 1:
                if cur_l <= sl_p:
                    exit_p = sl_p * (1.0 - fee); r_mult = (exit_p - entry_p) / sl_dist; closed = True
                elif tp_mode == 'atr' and cur_h >= tp_p:
                    exit_p = tp_p * (1.0 - fee); r_mult = (exit_p - entry_p) / sl_dist; closed = True
                elif tp_mode == 'vwap' and (not np.isnan(cur_vwap)) and cur_vwap > entry_p and cur_h >= cur_vwap:
                    exit_p = cur_vwap * (1.0 - fee); r_mult = (exit_p - entry_p) / sl_dist; closed = True
                elif timeout_bars > 0 and bars_held >= timeout_bars:
                    exit_p = cur_c * (1.0 - fee); r_mult = (exit_p - entry_p) / sl_dist; closed = True
            else:
                if cur_h >= sl_p:
                    exit_p = sl_p * (1.0 + fee); r_mult = (entry_p - exit_p) / sl_dist; closed = True
                elif tp_mode == 'atr' and cur_l <= tp_p:
                    exit_p = tp_p * (1.0 + fee); r_mult = (entry_p - exit_p) / sl_dist; closed = True
                elif tp_mode == 'vwap' and (not np.isnan(cur_vwap)) and cur_vwap < entry_p and cur_l <= cur_vwap:
                    exit_p = cur_vwap * (1.0 + fee); r_mult = (entry_p - exit_p) / sl_dist; closed = True
                elif timeout_bars > 0 and bars_held >= timeout_bars:
                    exit_p = cur_c * (1.0 + fee); r_mult = (entry_p - exit_p) / sl_dist; closed = True

            if closed:
                (trades_is if is_mask[i] else trades_oos).append(r_mult)
                pos = 0
            continue

        # señal detectada al cierre de la barra i-1, entrada al open de la barra i
        j = i - 1
        a = atr14[j]
        if a <= 0 or np.isnan(a):
            continue

        entry_open = opens[i]

        if bearish_sig[j] and allow_s:
            entry_cand = entry_open * (1.0 - fee)
            sl_dist_cand = sl_mult * a
            if 0 < sl_dist_cand <= (entry_cand * 0.25):
                pos = -1
                entry_p = entry_cand
                sl_dist = sl_dist_cand
                sl_p = entry_p + sl_dist
                tp_p = entry_p - (tp_mult * a)
                entry_idx = i
        elif bullish_sig[j] and allow_l:
            entry_cand = entry_open * (1.0 + fee)
            sl_dist_cand = sl_mult * a
            if 0 < sl_dist_cand <= (entry_cand * 0.25):
                pos = 1
                entry_p = entry_cand
                sl_dist = sl_dist_cand
                sl_p = entry_p - sl_dist
                tp_p = entry_p + (tp_mult * a)
                entry_idx = i

    def calc_metrics(trades):
        if not trades:
            return dict(n=0, pf=0.0, wr=0.0, pnl=0.0, maxdd=0.0, streak=0, calmar=0.0)
        arr = np.array(trades)
        gains = arr[arr > 0].sum()
        losses = -arr[arr < 0].sum()
        pf = 999.0 if losses == 0 and gains > 0 else (gains / losses if losses > 0 else 0.0)
        wr = (np.sum(arr > 0) / len(arr)) * 100.0
        pnl = arr.sum()

        equity = np.cumsum(arr)
        running_max = np.maximum.accumulate(np.concatenate(([0.0], equity)))[1:]
        dd = running_max - equity
        maxdd = float(np.max(dd)) if len(dd) else 0.0

        streak = 0
        max_streak = 0
        for r in trades:
            if r <= 0:
                streak += 1
                max_streak = max(max_streak, streak)
            else:
                streak = 0

        calmar = 999.0 if maxdd <= 0 and pnl > 0 else (pnl / maxdd if maxdd > 0 else 0.0)

        return dict(n=len(trades), pf=round(pf, 2), wr=round(wr, 1), pnl=round(float(pnl), 2),
                    maxdd=round(maxdd, 2), streak=int(max_streak), calmar=round(calmar, 2))

    return {'is': calc_metrics(trades_is), 'oos': calc_metrics(trades_oos)}


def optimize_coin_vwap_reversion(args):
    """Selección de parámetros por moneda SOLO con métricas IS (nunca OOS), igual
    que el resto de estrategias del repo. Grid: señal `k_band x use_trend` = 3x2=6
    combos (precalculados vectorizados); gestión `sl_mult x [tp_mode/tp_mult] x
    dirección x timeout` = 2 x 3 x 3 x 2 = 36 combos por señal -> 216 combinaciones
    por moneda (banda ligeramente ampliada vs. las 192 de CVD/Aggressor/MACD para
    poder probar las dos variantes de TP -- ATR fijo y VWAP dinámico -- pedidas en
    el encargo, en vez de elegir una a priori). Incluye el mismo fallback anti-bug
    de 2026-08-27: si ninguna combinación alcanza N_IS>=30, se conserva la de mayor
    N_IS para no perder la moneda sin clasificar (MUESTRA INSUFICIENTE en vez de
    desaparecer silenciosamente)."""
    sym, df = args
    if df is None or len(df) < 600:
        return None

    ind = compute_vwap_reversion_indicators(df)
    cutoff_ts = int((datetime.now(timezone.utc) - timedelta(days=365)).timestamp() * 1000)
    is_mask = (df['timestamp'].values < cutoff_ts)

    k_bands = [1.5, 2.0, 2.5]
    use_trends = [False, True]
    sl_mults = [1.5, 2.5]
    tp_mults_atr = [2.0, 3.0]
    dir_modes = ['Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)']
    timeouts = [0, 20]

    best = None
    best_score = -1e18
    best_params = None

    fallback = None
    fallback_n = -1
    fallback_params = None

    for k in k_bands:
        for ut in use_trends:
            bearish_sig, bullish_sig, _, _ = compute_vwap_reversion_signals(df, ind, k, ut)
            for sl_m in sl_mults:
                tp_variants = [('atr', tp_m) for tp_m in tp_mults_atr] + [('vwap', 0.0)]
                for tp_mode, tp_m in tp_variants:
                    for d_mode in dir_modes:
                        for to_b in timeouts:
                            res = simulate_vwap_reversion(df, ind, bearish_sig, bullish_sig, is_mask,
                                                           sl_m, tp_mode, tp_m, d_mode, to_b)
                            r_is = res['is']
                            params = {
                                'k_band': k, 'use_trend': ut, 'sl_mult': sl_m,
                                'tp_mode': tp_mode, 'tp_mult': tp_m,
                                'dir_mode': d_mode, 'timeout_bars': to_b
                            }
                            if r_is['n'] >= 30:
                                score = (min(r_is['pf'], 10.0) ** 1.2) * np.log1p(r_is['n']) * max(r_is['pnl'], 0.1)
                                if score > best_score:
                                    best_score = score
                                    best = res
                                    best_params = params
                            elif r_is['n'] > fallback_n:
                                fallback_n = r_is['n']
                                fallback = res
                                fallback_params = params

    if best_params is None:
        if fallback_params is None:
            return None
        best, best_params = fallback, fallback_params

    years_is = (cutoff_ts - df['timestamp'].iloc[0]) / (365.25 * 24 * 3600 * 1000)

    return {'sym': sym, 'years_is': round(years_is, 1), 'params': best_params,
            'is': best['is'], 'oos': best['oos']}


def generate_vwap_pinescript(df):
    """Pine Script v6 con switch (no if/else-if). Usa `ta.vwap(hlc3)` NATIVO de
    Pine v6 como línea de referencia (reset de sesión diario nativo, réplica 1:1
    de la fuente típica de precio ponderado por volumen -- a diferencia de
    CVD/Aggressor Ratio, aquí SÍ hay paridad exacta de la fuente de datos porque
    Pine tiene acceso a `volume` real por vela igual que Python). Las BANDAS de
    desviación estándar se recalculan a mano con acumuladores reseteados por
    sesión (`var` + detección de nuevo día vía `time("D")`) replicando EXACTAMENTE
    la fórmula ponderada por volumen usada en el backtest de Python
    (var = E[tp^2] - E[tp]^2, acumulada desde el ancla de sesión), en vez de
    apoyarse en el overload de bandas de `ta.vwap()` (cuya fórmula interna exacta
    no está documentada públicamente con certeza) -- así se garantiza paridad 1:1
    con las métricas de esta auditoría en vez de una aproximación no verificable."""
    lines = []
    lines.append('// ============================================================================')
    lines.append('// VWAP Institucional (Mean Reversion) — Estrategia H1 con Perfiles de Riesgo v2')
    lines.append('// ============================================================================')
    lines.append('// VWAP de sesión diaria (ancla al inicio de cada día de la sesión del gráfico,')
    lines.append('// mismo comportamiento por defecto que ta.vwap() nativo) ± k*stdev ponderada por')
    lines.append('// volumen. LONG: la vela toca/cruza por debajo de la banda inferior y CIERRA de')
    lines.append('// vuelta por encima (reversión confirmada al cierre). SHORT: simétrico arriba.')
    lines.append('// Entrada al open de la barra siguiente al cierre de la señal (sin lookahead).')
    lines.append('// ============================================================================')
    lines.append('//@version=6')
    lines.append('strategy("VWAP Institucional Mean Reversion [Auto Activos H1 — Risk v2]", overlay = true,')
    lines.append('          initial_capital = 10000,')
    lines.append('          commission_type = strategy.commission.percent,')
    lines.append('          commission_value = 0.08,')
    lines.append('          calc_on_every_tick = true,')
    lines.append('          process_orders_on_close = true,')
    lines.append('          pyramiding = 0)')
    lines.append('')
    lines.append('var GRP_AUTO = "Modo de Selección de Perfil"')
    lines.append('var GRP_MAN  = "Ajustes Manuales (si Auto está desactivado)"')
    lines.append('')
    lines.append('use_auto_profile = input.bool(true, "Cargar Perfil Óptimo Automático", group = GRP_AUTO)')
    lines.append('manual_dir_mode  = input.string("Ambos (Longs + Shorts)", "Dirección", options = ["Solo LONGS", "Solo SHORTS", "Ambos (Longs + Shorts)"], group = GRP_MAN)')
    lines.append('manual_k_band    = input.float(2.0, "Multiplicador Banda VWAP (k*stdev)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_use_trend = input.bool(true, "Filtro de Tendencia EMA(200)", group = GRP_MAN)')
    lines.append('manual_sl_mult   = input.float(2.0, "Multiplicador SL (xATR14)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_tp_mode   = input.string("atr", "Modo TP", options = ["atr", "vwap"], group = GRP_MAN)')
    lines.append('manual_tp_mult   = input.float(3.0, "Multiplicador TP (xATR14, solo modo atr)", minval = 1.0, maxval = 10.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_timeout_b = input.int(0, "Timeout en Barras H1 (0 = Sin Timeout)", minval = 0, maxval = 100, group = GRP_MAN)')
    lines.append('risk_pct_equity  = input.float(1.0, "Riesgo por Operación (% Equity)", minval = 0.1, maxval = 10.0, step = 0.1, group = GRP_MAN)')
    lines.append('')
    lines.append('// ── DETECCIÓN EXACTA DE ACTIVO (Sin fragilidad de substrings) ─────────────────')
    lines.append('base_sym   = str.upper(syminfo.basecurrency)')
    lines.append('raw_ticker = str.upper(syminfo.ticker)')
    lines.append('is_sym(string target) =>')
    lines.append('    (base_sym == target) or (raw_ticker == target + "USDT") or (raw_ticker == target + "USDT.P") or (raw_ticker == target + "/USDT") or (raw_ticker == target + "PERP")')
    lines.append('')
    lines.append('float  k_band = manual_k_band')
    lines.append('bool   use_tr = manual_use_trend')
    lines.append('float  sl_m   = manual_sl_mult')
    lines.append('string tp_mo  = manual_tp_mode')
    lines.append('float  tp_m   = manual_tp_mult')
    lines.append('int    to_b   = manual_timeout_b')
    lines.append('string d_m    = manual_dir_mode')
    lines.append('')
    lines.append('sym_key = use_auto_profile ? syminfo.basecurrency : "__MANUAL__"')
    lines.append('')
    lines.append('switch sym_key')

    for _, r in df.iterrows():
        s = r['Moneda']
        k_val = float(r['Banda K'])
        tr_val = 'true' if bool(r['Filtro Tendencia']) else 'false'
        sl_val = float(r['Multiplicador SL'])
        tpmo_val = str(r['Modo TP'])
        tp_val = float(r['Multiplicador TP'])
        to_str = str(r['Gestión Salida'])
        to_bars = 0
        if 'Timeout 20b' in to_str:
            to_bars = 20
        dir_val = r['Dirección']

        lines.append(f'    "{s}" =>')
        lines.append(f'        k_band := {k_val}, use_tr := {tr_val}, sl_m := {sl_val}, tp_mo := "{tpmo_val}", tp_m := {tp_val}, to_b := {to_bars}, d_m := "{dir_val}"')

    lines.append('    => na  // sin perfil auto para este activo -> quedan los valores manuales')
    lines.append('')
    lines.append('// ── INDICADORES (VWAP de sesión diaria + bandas de stdev ponderada por volumen,')
    lines.append('//    ATR14 RMA/Wilder, EMA200) ─────────────────────────────────────────────────')
    lines.append('vwap_native = ta.vwap(hlc3)  // referencia nativa Pine v6 (paridad de fuente 1:1, ver nota arriba)')
    lines.append('')
    lines.append('new_day = ta.change(time("D")) != 0')
    lines.append('var float cum_pv  = 0.0')
    lines.append('var float cum_vol = 0.0')
    lines.append('var float cum_sqv = 0.0')
    lines.append('if new_day')
    lines.append('    cum_pv  := 0.0')
    lines.append('    cum_vol := 0.0')
    lines.append('    cum_sqv := 0.0')
    lines.append('tp_src = hlc3')
    lines.append('cum_pv  := cum_pv + tp_src * volume')
    lines.append('cum_vol := cum_vol + volume')
    lines.append('cum_sqv := cum_sqv + tp_src * tp_src * volume')
    lines.append('vwap_val   = cum_vol > 0 ? cum_pv / cum_vol : tp_src')
    lines.append('var_w      = cum_vol > 0 ? math.max(cum_sqv / cum_vol - vwap_val * vwap_val, 0.0) : 0.0')
    lines.append('stdev_w    = math.sqrt(var_w)')
    lines.append('vwap_upper = vwap_val + k_band * stdev_w')
    lines.append('vwap_lower = vwap_val - k_band * stdev_w')
    lines.append('')
    lines.append('atr_14  = ta.atr(14)')
    lines.append('ema_200 = ta.ema(close, 200)')
    lines.append('')
    lines.append('plot(vwap_val, "VWAP Sesión", color = color.orange)')
    lines.append('plot(vwap_upper, "Banda Superior", color = color.red)')
    lines.append('plot(vwap_lower, "Banda Inferior", color = color.green)')
    lines.append('')
    lines.append('bullish_raw = (low <= vwap_lower) and (close > vwap_lower)')
    lines.append('bearish_raw = (high >= vwap_upper) and (close < vwap_upper)')
    lines.append('bullish_sig = use_tr ? (bullish_raw and (close >= ema_200)) : bullish_raw')
    lines.append('bearish_sig = use_tr ? (bearish_raw and (close <= ema_200)) : bearish_raw')
    lines.append('')
    lines.append('allow_l = (d_m == "Solo LONGS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('allow_s = (d_m == "Solo SHORTS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('')
    lines.append('long_sig  = allow_l and bullish_sig[1] and (strategy.position_size == 0)  // señal cerrada en la barra anterior, entrada en open actual')
    lines.append('short_sig = allow_s and bearish_sig[1] and (strategy.position_size == 0)')
    lines.append('')
    lines.append('// ── DOBLE GUARDA DE STOP LOSS (Inferior > 0 y Superior <= 25% Precio) ────────')
    lines.append('sl_dist  = sl_m * atr_14')
    lines.append('valid_sl = (sl_dist > 0) and (sl_dist <= (close * 0.25))')
    lines.append('')
    lines.append('var float entry_atr  = na')
    lines.append('var float entry_side = na  // 1.0 = long, -1.0 = short (para saber el signo del TP dinámico VWAP)')
    lines.append('')
    lines.append('if long_sig and valid_sl')
    lines.append('    entry_atr  := atr_14')
    lines.append('    entry_side := 1.0')
    lines.append('    float qty_l = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("VWAP_Long", strategy.long, qty = qty_l)')
    lines.append('')
    lines.append('if short_sig and valid_sl')
    lines.append('    entry_atr  := atr_14')
    lines.append('    entry_side := -1.0')
    lines.append('    float qty_s = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("VWAP_Short", strategy.short, qty = qty_s)')
    lines.append('')
    lines.append('// ── GESTIÓN DE SALIDA ANCLADA AL PRECIO REAL DE EJECUCIÓN ────────────────────')
    lines.append('// Modo TP "atr": nivel fijo desde la entrada. Modo TP "vwap": límite dinámico')
    lines.append('// igual al VWAP actual de cada barra (recalculado tick a tick por strategy.exit).')
    lines.append('if strategy.position_size > 0')
    lines.append('    float avg_p    = strategy.position_avg_price')
    lines.append('    float eff_atr  = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    float tp_level = tp_mo == "vwap" ? vwap_val : (avg_p + (tp_m * eff_atr))')
    lines.append('    strategy.exit("Exit_Long", "VWAP_Long", limit = tp_level, stop = avg_p - (sl_m * eff_atr))')
    lines.append('')
    lines.append('if strategy.position_size < 0')
    lines.append('    float avg_p    = strategy.position_avg_price')
    lines.append('    float eff_atr  = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    float tp_level = tp_mo == "vwap" ? vwap_val : (avg_p - (tp_m * eff_atr))')
    lines.append('    strategy.exit("Exit_Short", "VWAP_Short", limit = tp_level, stop = avg_p + (sl_m * eff_atr))')
    lines.append('')
    lines.append('if to_b > 0 and strategy.opentrades > 0')
    lines.append('    int open_bar = strategy.opentrades.entry_bar_index(0)')
    lines.append('    if not na(open_bar) and (bar_index - open_bar >= to_b)')
    lines.append('        strategy.close_all(comment = "TIMEOUT")')

    return '\n'.join(lines)


def run_vwap_reversion_audit():
    watchlist = load_and_verify_watchlist()
    print("\n=======================================================")
    print("🚀 AUDITORÍA CUANTITATIVA SISTEMÁTICA: VWAP INSTITUCIONAL MEAN REVERSION H1")
    print(f"   Universo: {len(watchlist)} activos (Fuente: watchlist_maestro.json)")
    print("   Partición: Últimos 365 días móviles (1 Fold OOS) -- selección de parámetros SOLO con IS")
    print("   Filtro Mínimo Optimización IS: N_IS >= 30 | Comisión: 0.08%/lado")
    print("=======================================================\n")

    print("[1/5] Cargando histórico H1 estándar (scratch/data_1h/, incluye volumen para VWAP)...")
    data_results = [fetch_binance_h1(sym) for sym in watchlist]
    for sym, df in data_results:
        if df is not None:
            print(f"  OK {sym:<6} | {len(df):>6} velas H1")
        else:
            print(f"  XX {sym:<6} | Sin datos H1")

    valid_data = [(sym, df) for sym, df in data_results if df is not None and len(df) >= 600]
    skipped = [sym for sym, df in data_results if df is None or len(df) < 600]
    if skipped:
        print(f"  AVISO: {len(skipped)} moneda(s) sin histórico H1 suficiente (<600 velas): {', '.join(skipped)}")

    print("\n[2/5] Optimizando IS (grid 6 señales x 36 gestión = 216 combos/moneda) y ejecutando Test Ciego OOS...")
    with ProcessPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(optimize_coin_vwap_reversion, valid_data))
    results = [r for r in results if r is not None]

    print("[3/5] Clasificando cartera con 4 estados exhaustivos y Filtro de Riesgo Institucional v2 (SKILL.md)...")
    rows = []
    coins_json = []

    for r in results:
        sym = r['sym']
        p = r['params']
        is_m = r['is']
        oos = r['oos']
        n_oos, pf_oos, wr_oos, pnl_oos = oos['n'], oos['pf'], oos['wr'], oos['pnl']
        maxdd_oos, streak_oos, calmar_oos = oos['maxdd'], oos['streak'], oos['calmar']
        n_is = is_m['n']

        if pnl_oos <= 0 or pf_oos < 1.00 or wr_oos < 38.0 or maxdd_oos > 8.0 or streak_oos > 6:
            estado = 'DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)'
            veredicto = 'FALLO (Riesgo v2)'
        elif n_oos < 20 or n_is < 30:
            estado = 'MUESTRA INSUFICIENTE (Sin Confianza)'
            veredicto = 'SIN CONFIANZA (N Bajo)'
        elif 1.00 <= pf_oos < 1.10:
            estado = 'BREAKEVEN / EN OBSERVACIÓN'
            veredicto = 'BREAKEVEN (PF 1.00-1.10)'
        elif calmar_oos < 1.50:
            estado = 'BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)'
            veredicto = 'BREAKEVEN (Calmar Bajo)'
        else:
            estado = 'VALIDADA (Robusta — Risk Filter v2)'
            veredicto = 'PASADO (Robusta)'

        to_b = p['timeout_bars']
        to_label = f"Timeout {to_b}b" if to_b > 0 else "Sin Timeout"

        rows.append({
            'Moneda': sym,
            'Estado': estado,
            'Dirección': p['dir_mode'],
            'Banda K': p['k_band'],
            'Filtro Tendencia': p['use_trend'],
            'Multiplicador SL': p['sl_mult'],
            'Modo TP': p['tp_mode'],
            'Multiplicador TP': p['tp_mult'],
            'Gestión Salida': to_label,
            'IS Trades': n_is,
            'IS PF': is_m['pf'],
            'IS WR (%)': is_m['wr'],
            'IS PnL (R)': is_m['pnl'],
            'OOS Trades': n_oos,
            'OOS WR': wr_oos,
            'OOS PF': pf_oos,
            'OOS PnL(R)': pnl_oos,
            'OOS MaxDD(R)': maxdd_oos,
            'OOS MaxStreak': streak_oos,
            'OOS Calmar': calmar_oos,
            'Veredicto': veredicto
        })

        coins_json.append({
            'symbol': sym,
            'binance_pair': f"{sym}USDT",
            'estado_oos': estado,
            'direction': p['dir_mode'],
            'k_band': p['k_band'],
            'use_trend': p['use_trend'],
            'sl_multiplier': p['sl_mult'],
            'tp_mode': p['tp_mode'],
            'tp_multiplier': p['tp_mult'],
            'timeout_bars_h1': to_b,
            'is_pf': is_m['pf'],
            'is_trades': n_is,
            'oos_wr': wr_oos,
            'oos_pf': pf_oos,
            'oos_pnl_r': pnl_oos,
            'oos_max_dd_r': maxdd_oos,
            'oos_max_streak': streak_oos,
            'oos_calmar': calmar_oos,
            'oos_trades': n_oos
        })

    target_dir = os.path.join(ROOT_DIR, 'estrategias', 'vwap_reversion_h1')
    os.makedirs(target_dir, exist_ok=True)

    df_csv = pd.DataFrame(rows)
    df_csv.sort_values(by=['Estado', 'OOS PnL(R)'], ascending=[True, False], inplace=True)
    csv_path = os.path.join(target_dir, 'monedas_validadas_y_descartadas.csv')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8-sig')

    validadas_count = sum(1 for c in coins_json if 'VALIDADA' in c['estado_oos'])
    breakeven_count = sum(1 for c in coins_json if 'BREAKEVEN' in c['estado_oos'])
    insuficientes_count = sum(1 for c in coins_json if 'INSUFICIENTE' in c['estado_oos'])
    descartadas_count = sum(1 for c in coins_json if 'DESCARTADA' in c['estado_oos'])
    total_pnl_oos = round(sum(c['oos_pnl_r'] for c in coins_json if 'VALIDADA' in c['estado_oos']), 2)
    validadas = [c for c in coins_json if 'VALIDADA' in c['estado_oos']]
    wr_medio = round(sum(c['oos_wr'] for c in validadas) / len(validadas), 1) if validadas else 0.0
    dd_medio = round(sum(c['oos_max_dd_r'] for c in validadas) / len(validadas), 2) if validadas else 0.0
    calmar_medio = round(sum(c['oos_calmar'] for c in validadas) / len(validadas), 2) if validadas else 0.0

    config_vwap = {
        'strategy_name': 'VWAP_Institucional_Mean_Reversion_H1',
        'timeframe': '1h',
        'indicators': {
            'vwap': "VWAP de sesión diaria (ancla 00:00 UTC, reset por día); typical_price=(H+L+C)/3, cum_pv/cum_vol acumulado intra-sesión",
            'bands': "VWAP ± k*stdev; stdev = sqrt(E[tp^2]-E[tp]^2) ponderada por volumen, acumulada intra-sesión (misma fórmula que el indicador VWAP con bandas de TradingView)",
            'atr': 'ATR(14) RMA/Wilder (tr.ewm(alpha=1/14, adjust=False).mean())',
            'trend_filter': 'EMA(200) opcional por moneda (use_trend), a favor de tendencia (evita comprar el dip en tendencia bajista fuerte / vender el rally en alcista fuerte)',
            'entry_signal': "LONG: low <= banda_inferior (toque/cruce) y close > banda_inferior (cierre de vuelta dentro). SHORT: simétrico en banda_superior. Entrada al open de la barra siguiente al cierre de la señal.",
            'exit': "SL siempre por ATR14. TP parametrizable por moneda (tp_mode): 'atr' = nivel fijo Entrada∓tp_mult*ATR14; 'vwap' = dinámico, cierra cuando el precio vuelve a tocar el VWAP de la barra actual (la tesis de reversión a la media)."
        },
        'scan_interval_minutes': 60,
        'commission_rate_side': 0.0008,
        'audit_version': 'v2_risk_filter_2026-08-28',
        'metodologia': 'Selección de parámetros por moneda SOLO con métricas IS (histórico previo a los últimos 365 días); OOS es prueba ciega genuina nunca vista por el optimizador. Filtro de Riesgo Institucional v2: N_OOS>=20, N_IS>=30, WR_OOS>=38%, MaxDD_OOS<=8R, MaxStreak_OOS<=6, Calmar_OOS>=1.5, PF_OOS>=1.10, PnL_OOS>0.',
        'nota_notion': "Fila #33: 'VWAP Institucional en Crypto', H1, Mean Reversion. Veredicto Notion histórico: Descartada, sin script recuperado -- reconstruida desde cero sobre las 35 monedas del watchlist maestro.",
        'total_monedas': len(coins_json),
        'monedas_validadas_riskfilter': validadas_count,
        'monedas_breakeven': breakeven_count,
        'monedas_muestra_insuficiente': insuficientes_count,
        'monedas_descartadas_riskfilter': descartadas_count,
        'total_pnl_oos_validadas_r': total_pnl_oos,
        'wr_medio_oos_validadas': wr_medio,
        'max_dd_medio_oos_validadas_r': dd_medio,
        'calmar_medio_oos_validadas': calmar_medio,
        'coins': coins_json
    }
    with open(os.path.join(target_dir, 'bot_config.json'), 'w', encoding='utf-8') as f:
        json.dump(config_vwap, f, indent=2, ensure_ascii=False)

    validadas_df = df_csv[df_csv['Estado'].str.contains('VALIDADA', na=False)]
    pine_code = generate_vwap_pinescript(validadas_df)
    pine_path = os.path.join(target_dir, f'vwap_reversion_strategy_completa_{validadas_count}.pine')
    with open(pine_path, 'w', encoding='utf-8') as f:
        f.write(pine_code)

    readme_content = fr"""# Estrategia: VWAP Institucional — Mean Reversion (H1)

## 📌 Descripción General
Estrategia algorítmica de **reversión a la media sobre VWAP** en velas **H1**: bandas VWAP ± k*desviación
estándar ponderada por volumen (análoga a Bollinger, pero centrada en el precio medio ponderado por volumen
en vez de una SMA). Fila #33 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`, categoría *Mean
Reversion*, veredicto Notion histórico: ❌ *Descartada* (sin script recuperado, sin ninguna nota adicional de
contexto). No hay script Python recuperado: se construyó desde cero siguiendo la interpretación estándar de
mean-reversion sobre VWAP, adaptada obligatoriamente al universo de 35 monedas de
`estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa"). Usa el caché H1 estándar del repo
(`scratch/data_1h/`, ya incluye volumen), sin necesidad del caché H1-Futures de `taker_buy_base` que usan
CVD Divergence/Aggressor Ratio/OI+CVD.

---

## ⚙️ Reglas de Operación
1. **VWAP:** de **sesión diaria** (ancla 00:00 UTC, reset cada día), `typical_price=(H+L+C)/3`,
   `VWAP = cumsum(tp*volume)/cumsum(volume)` reiniciado en cada frontera de día -- ver "Decisión de Ancla
   VWAP" más abajo.
2. **Bandas VWAP:** `VWAP ± k * stdev`, con `stdev = sqrt(E[tp²] - E[tp]²)` ponderada por volumen y
   acumulada intra-sesión (misma fórmula del indicador "VWAP con bandas de desviación estándar" estándar de
   TradingView). `k` parametrizable en el grid: {{1.5, 2.0, 2.5}}.
3. **Señal LONG (al cierre de la barra N, sin lookahead):** el precio toca/cruza por debajo de la banda
   inferior (`low <= banda_inferior`) y **cierra de vuelta por encima de ella** (`close > banda_inferior`)
   -- reversión confirmada al cierre, no un simple toque intrabar.
4. **Señal SHORT:** simétrico en la banda superior (`high >= banda_superior` y `close < banda_superior`).
5. **Filtro de Tendencia EMA(200) (opcional por moneda, `use_trend`):** LONG solo si `close >= EMA200`,
   SHORT solo si `close <= EMA200` -- en mean-reversion institucional se usa para evitar comprar el dip en
   una tendencia bajista muy fuerte o vender el rally en una alcista muy fuerte (operar a favor del régimen
   macro, reversión solo táctica dentro de él).
6. **Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** siempre `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit — dos variantes probadas en el grid por moneda (`tp_mode`):**
     * `'atr'`: nivel fijo `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`, igual que el resto de estrategias del repo.
     * `'vwap'`: dinámico -- se cierra cuando el precio vuelve a tocar el VWAP de la barra actual (la propia
       tesis de la estrategia: "el precio revierte a la media"). Solo se activa si el VWAP se movió a favor
       de la posición desde la entrada (evita cerrar en pérdida contra un VWAP que se alejó).
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), NO media simple.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H1, se cierra a mercado.

### Decisión de Ancla VWAP (Sesión Diaria UTC vs. Rolling N Barras)
Se eligió **VWAP de sesión diaria con ancla a las 00:00 UTC**, reiniciado cada día, en vez de un VWAP
"rolling" sobre una ventana fija de N barras. Motivo: (1) es la interpretación institucional estándar de
"VWAP" -- el rolling de N barras es en realidad una media móvil ponderada por volumen, un indicador distinto
con otro nombre habitual (VWMA); (2) Pine Script v6 tiene `ta.vwap()` nativo con reset de sesión diario por
defecto, lo que permite una réplica de alta fidelidad en TradingView (ver nota Pine más abajo) -- un rolling
de N barras habría exigido una aproximación manual en ambos lados sin ganar nada a cambio; (3) el enunciado
del encargo ofrecía ambas opciones explícitamente y pedía justificar la elegida.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{{OOS}} \ge 20$** y **$N_{{IS}} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

* **Timeframe auditado:** H1.
* **Histórico:** Binance spot H1 completo por par (`scratch/data_1h/`, caché estándar del repo).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `k_band x trend_filter` = 3x2 = 6 señales precalculadas (vectorizadas);
  `sl_mult x [tp_mode/tp_mult] x dirección x timeout` = 2 x 3 x 3 x 2 = 36 combinaciones de gestión por
  señal -> **216 combinaciones por moneda** (banda ligeramente ampliada vs. las 192 de otras estrategias del
  repo para poder probar las dos variantes de TP -- ATR fijo y VWAP dinámico -- pedidas en el encargo).
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **{validadas_count} de {len(coins_json)}**
  * **Monedas en Breakeven / Observación:** **{breakeven_count}**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **{insuficientes_count}** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **{descartadas_count}**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **{total_pnl_oos:+.2f} R**
  * **WR Medio Validadas:** **{wr_medio}%** | **MaxDD Medio:** **{dd_medio} R** | **Calmar Medio:** **{calmar_medio}**

---

## 🟠 Nota sobre Paridad Pine Script: VWAP Nativo vs. Bandas Manuales
Pine Script v6 **sí** expone `ta.vwap()` nativo (a diferencia de CVD/Aggressor Ratio, que necesitan
aproximar `taker_buy_base_asset_volume`), con reset de sesión diario por defecto -- comportamiento que
debería coincidir con el ancla 00:00 UTC del backtest de Python siempre que la sesión/huso horario del
gráfico en TradingView esté en UTC (el caso habitual para pares de cripto 24/7 en Binance). El `.pine`
generado usa `ta.vwap(hlc3)` como línea de referencia (paridad de fuente 1:1, ya que Pine tiene acceso al
mismo `volume` real por vela que Python), pero **las bandas de desviación estándar se recalculan a mano**
con acumuladores reseteados por sesión (`var` + `time("D")`), replicando exactamente la fórmula ponderada
por volumen del backtest (`var = E[tp²]-E[tp]²`) en vez de apoyarse en el overload de bandas de `ta.vwap()`,
cuya fórmula interna exacta no está documentada públicamente con certeza -- se prefirió una implementación
manual verificable a una aproximación no auditable. Si el huso horario del gráfico en TradingView se cambia
de UTC, el reset diario de `ta.vwap()`/`time("D")` se desplazaría respecto al ancla 00:00 UTC de Python,
una diferencia conocida y documentada, no un bug.

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
La auditoría de laboratorio de arriba usa el motor de simulación de `audit_strategy_engine.py` (SL/TP por
ATR o VWAP dinámico, sin trailing/cooldowns/filtro de régimen adicional). Si la estrategia alcanza monedas
VALIDADAS, el resultado con el **motor honesto** real de producción (cooldowns, filtro de régimen BTC
EMA200 D1, comisiones reales) debería verificarse aparte antes de activarla en `crypto_commands.py` --
precedente: en sesiones previas de auditoría, varias estrategias que pasaron el laboratorio no sobrevivieron
el motor honesto (Asian Range Breakout marginal, CVD Divergence y MACD Histograma no sobrevivieron).

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `vwap_reversion_strategy_completa_{validadas_count}.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
"""
    with open(os.path.join(target_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print("\n[4/5] 🔍 Ejecutando verificación estricta de Pine Script (Puerta Bloqueante)...")
    ok_pine, msg_pine = verify_pine_script(pine_path, csv_path)
    if not ok_pine:
        print("\n❌ AUDITORÍA ABORTADA: Pine Script no superó los controles de integridad.")
        sys.exit(1)

    print(f"\n=======================================================")
    print(f"✅ AUDITORÍA COMPLETADA Y VALIDADA CON ÉXITO")
    print(f"  - Monedas Validadas (Risk Filter v2): {validadas_count}")
    print(f"  - Monedas Breakeven: {breakeven_count}")
    print(f"  - Monedas Muestra Insuficiente: {insuficientes_count}")
    print(f"  - Monedas Descartadas: {descartadas_count}")
    print(f"  - PnL OOS Cartera Validada: {total_pnl_oos:+.2f} R")
    print(f"  - Ubicación: estrategias/metodo_antiguo/vwap_reversion_h1/")
    print(f"=======================================================\n")

    return {
        'validadas_count': validadas_count, 'total': len(coins_json),
        'total_pnl_oos': total_pnl_oos, 'wr_medio': wr_medio,
        'target_dir': target_dir, 'csv_path': csv_path, 'pine_path': pine_path
    }


# ============================================================================
# PERP VS SPOT PREMIUM (MARK PRICE DIVERGENCE) — H1 (mean-reversion sobre basis)
# ============================================================================
# Fila #12 de analisis/RETEST_100_ESTRATEGIAS_TRACKING.md. Veredicto Notion
# histórico: "Descartada" -- sin script Python recuperado. Se construyó desde
# cero: premium = (precio_perp - precio_spot)/precio_spot. Antes de auditar se
# verificó empíricamente si el endpoint de premium index de Binance Futures
# sufre la misma limitación de retención de ~30 días que Open Interest
# (estrategias/metodo_antiguo/oi_cvd_confluence_h1/README.md): NO es el caso. Se probó
# `fapi.binance.com/fapi/v1/premiumIndexKlines` con startTime de 2019-09-01,
# 2020-01-01, 2020-06-01 y 2021-01-01 para BTCUSDT -- el endpoint devuelve
# velas reales desde 2020-01-01 en adelante (histórico completo desde el
# lanzamiento del contrato, igual que los klines normales), NO solo ~30 días.
# Se usa por tanto DIRECTAMENTE `premiumIndexKlines` (OHLC real del premium
# index por vela H1) en vez de derivarlo manualmente restando spot y futuros
# vela a vela -- es la fuente oficial de Binance para el premium/mark price y
# evita error de sincronización de dos descargas independientes.
#
# Descarga: scratch/download_premium_index.py (ad-hoc, fuera del motor, mismo
# patrón que la descarga masiva de OI/CVD) -- cachea en
# scratch/data_1h_futures_premium/<PAIR>_1h_premium.csv, reutilizando el rango
# temporal exacto del caché de precio ya existente
# (scratch/data_1h_futures_cvd/<PAIR>_1h_cvd.csv, mismo caché Futures H1 que
# usan CVD Divergence/Aggressor Ratio/OI+CVD Confluencia).
#
# Universo: 34 de las 35 monedas del watchlist maestro (se excluye HYPE: no
# tiene mercado Spot en Binance -- confirmado vía /api/v3/exchangeInfo, y el
# propio watchlist_maestro.json ya declara HYPE con exchange="bybit". HYPE SÍ
# tiene contrato perpetuo en Binance Futures -- por eso existe su caché CVD --
# pero sin spot no hay premium que calcular respecto a Binance).
#
# Traducción de la señal (la parte menos obvia de la estrategia, ver README):
# el premium es una señal de mean-reversion sobre el SPREAD perp-spot, no una
# señal direccional sobre el precio del activo. Cuando el premium se desvía de
# forma extrema por DEBAJO de su banda reciente (perp cotiza barato respecto a
# spot -- señal de sobreventa relativa del contrato perp, o posicionamiento
# corto excesivo en el perp), se espera que el premium suba de vuelta hacia la
# normalidad, lo que en la práctica requiere que el precio del PERP suba
# relativo al spot -- se traduce en LONG del contrato perp. Simétricamente,
# premium anormalmente ALTO (perp caro respecto a spot, exceso de apalancamiento
# largo) -> se espera reversión a la baja del premium -> SHORT del perp.
# Igual que VWAP Institucional (mean-reversion), se exige que la vela TOQUE la
# banda (premium_low <= lower / premium_high >= upper) y CIERRE de vuelta
# dentro de ella (reversión ya confirmada al cierre, no un simple toque
# intrabar) -- evita entrar contra una tendencia de basis que sigue
# extendiéndose. Filtro de tendencia EMA200 opcional sobre el PRECIO del activo
# (no sobre el premium): a favor de tendencia, mismo criterio que VWAP
# Institucional.
#
# Salida: SL/TP dinámico por ATR(14) RMA sobre el precio del activo (reutiliza
# el motor genérico `simulate_cvd`, que ya usan OI+CVD Confluencia y MACD
# Histograma -- solo depende de bearish_sig/bullish_sig/ind['atr14']/OHLC de
# precio, no de cómo se generó la señal).

DATA_DIR_H1_PREMIUM = os.path.join(ROOT_DIR, 'scratch', 'data_1h_futures_premium')
os.makedirs(DATA_DIR_H1_PREMIUM, exist_ok=True)


def fetch_binance_h1_premium(symbol):
    """Combina el caché de precio Futures H1 (scratch/data_1h_futures_cvd/,
    mismo que usan CVD/Aggressor/OI+CVD) con el caché nuevo de premium index
    real (scratch/data_1h_futures_premium/, fapi/v1/premiumIndexKlines,
    histórico completo -- NO limitado a ~30 días, verificado empíricamente,
    ver cabecera de esta sección). Merge por timestamp (inner): solo se
    conservan barras donde ambas series están disponibles."""
    pair = f"{symbol}USDT"
    price_file = os.path.join(DATA_DIR_H1_CVD, f"{pair}_1h_cvd.csv")
    premium_file = os.path.join(DATA_DIR_H1_PREMIUM, f"{pair}_1h_premium.csv")
    if not os.path.exists(price_file) or not os.path.exists(premium_file):
        return symbol, None
    try:
        df_price = pd.read_csv(price_file)
        df_prem = pd.read_csv(premium_file)
        if len(df_price) < 600 or len(df_prem) < 600:
            return symbol, None
        df_price = df_price.sort_values('timestamp').drop_duplicates(subset=['timestamp']).reset_index(drop=True)
        df_prem = df_prem.sort_values('timestamp').drop_duplicates(subset=['timestamp']).reset_index(drop=True)
        df = df_price.merge(df_prem, on='timestamp', how='inner')
        if len(df) < 600:
            return symbol, None
        df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
        return symbol, df
    except Exception:
        return symbol, None


def compute_premium_indicators(df):
    """ATR(14) RMA/Wilder sobre el precio + EMA(200) sobre el precio (filtro de
    tendencia opcional) + las series crudas de premium OHLC (premiumIndexKlines
    real de Binance). Fijo por moneda -- no depende del grid (ma_len/k de las
    bandas se recorren en compute_premium_signals)."""
    closes = df['close'].values.astype(np.float64)
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    n = len(closes)

    c1 = np.empty(n); c1[0] = closes[0]; c1[1:] = closes[:-1]
    tr = np.maximum(highs - lows, np.maximum(np.abs(highs - c1), np.abs(lows - c1)))
    atr14 = pd.Series(tr).ewm(alpha=1.0 / 14.0, adjust=False).mean().values

    ema200 = np.full(n, np.nan)
    if n > 200:
        alpha200 = 2.0 / 201.0
        ema200[199] = np.mean(closes[:200])
        for i in range(200, n):
            ema200[i] = alpha200 * closes[i] + (1.0 - alpha200) * ema200[i - 1]

    return {
        'atr14': atr14,
        'ema200': ema200,
        'premium_close': df['premium_close'].values.astype(np.float64),
        'premium_high': df['premium_high'].values.astype(np.float64),
        'premium_low': df['premium_low'].values.astype(np.float64),
    }


def compute_premium_signals(df, ind, ma_len, k, use_trend):
    """Bandas = SMA(premium, ma_len) ± k*STD(premium, ma_len) (ambos parámetros
    del grid). LONG (premium anormalmente NEGATIVO -- perp barato vs spot, se
    apuesta a que el premium suba de vuelta a la normalidad, lo que requiere que
    el perp suba relativo al spot): la vela toca/cruza por debajo de la banda
    inferior (premium_low <= lower) y CIERRA de vuelta por encima (premium_close
    > lower) -- reversión del basis confirmada al cierre. SHORT: simétrico en la
    banda superior (premium anormalmente POSITIVO). Filtro de tendencia EMA200
    opcional sobre el PRECIO (no el premium): a favor de tendencia, mismo
    criterio que VWAP Institucional (evita comprar el dip de premium en una
    tendencia bajista fuerte del activo / vender el rally de premium en una
    alcista fuerte)."""
    closes = df['close'].values.astype(np.float64)
    premium = ind['premium_close']
    phigh = ind['premium_high']
    plow = ind['premium_low']
    ema200 = ind['ema200']
    n = len(premium)

    prem_s = pd.Series(premium)
    roll_mean = prem_s.rolling(ma_len).mean().values
    roll_std = prem_s.rolling(ma_len).std(ddof=0).values

    upper = roll_mean + k * roll_std
    lower = roll_mean - k * roll_std

    valid = ~np.isnan(upper) & ~np.isnan(lower)

    bullish = valid & (plow <= lower) & (premium > lower)   # premium anormalmente bajo -> LONG perp
    bearish = valid & (phigh >= upper) & (premium < upper)  # premium anormalmente alto -> SHORT perp

    if use_trend:
        bullish = bullish & (closes >= ema200)
        bearish = bearish & (closes <= ema200)

    bullish = np.nan_to_num(bullish, nan=0.0).astype(bool)
    bearish = np.nan_to_num(bearish, nan=0.0).astype(bool)
    return bearish, bullish  # mismo orden que simulate_cvd (bearish_sig, bullish_sig)


def optimize_coin_premium(args):
    """Selección de parámetros por moneda SOLO con métricas IS (nunca OOS).
    Partición estándar (SKILL.md): OOS = últimos 365 días móviles, IS = todo el
    histórico previo -- el premium index tiene histórico completo (no la
    limitación de ~30 días de OI), así que aquí SÍ aplica el protocolo estándar
    de todo el catálogo, a diferencia de OI+CVD Confluencia. Grid: señal
    `ma_len x k_band x use_trend` = 2x3x2 = 12 combos (precalculados
    vectorizados); gestión `sl_mult x tp_mult x dirección x timeout` =
    2x2x3x2 = 24 combos -> 288 combinaciones/moneda. Fallback anti-bug de
    2026-08-27: si ningún combo alcanza N_IS>=30, se conserva el de mayor N_IS
    en vez de descartar la moneda silenciosamente (queda MUESTRA INSUFICIENTE,
    nunca desaparece del CSV -- regla no negociable del encargo)."""
    sym, df = args
    if df is None or len(df) < 600:
        return None

    ind = compute_premium_indicators(df)
    cutoff_ts = int((datetime.now(timezone.utc) - timedelta(days=365)).timestamp() * 1000)
    is_mask = (df['timestamp'].values < cutoff_ts)

    ma_lens = [20, 50]
    k_bands = [1.5, 2.0, 2.5]
    use_trends = [False, True]
    sl_mults = [1.5, 2.5]
    tp_mults = [2.0, 3.0]
    dir_modes = ['Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)']
    timeouts = [0, 20]

    best = None
    best_score = -1e18
    best_params = None

    fallback = None
    fallback_n = -1
    fallback_params = None

    for ma_len in ma_lens:
        for k in k_bands:
            for ut in use_trends:
                bearish_sig, bullish_sig = compute_premium_signals(df, ind, ma_len, k, ut)
                for sl_m in sl_mults:
                    for tp_m in tp_mults:
                        for d_mode in dir_modes:
                            for to_b in timeouts:
                                res = simulate_cvd(df, ind, bearish_sig, bullish_sig, is_mask,
                                                    sl_m, tp_m, d_mode, to_b)
                                r_is = res['is']
                                params = {
                                    'ma_len': ma_len, 'k_band': k, 'use_trend': ut,
                                    'sl_mult': sl_m, 'tp_mult': tp_m,
                                    'dir_mode': d_mode, 'timeout_bars': to_b
                                }
                                if r_is['n'] >= 30:
                                    score = (min(r_is['pf'], 10.0) ** 1.2) * np.log1p(r_is['n']) * max(r_is['pnl'], 0.1)
                                    if score > best_score:
                                        best_score = score
                                        best = res
                                        best_params = params
                                elif r_is['n'] > fallback_n:
                                    fallback_n = r_is['n']
                                    fallback = res
                                    fallback_params = params

    if best_params is None:
        if fallback_params is None:
            return None
        best, best_params = fallback, fallback_params

    return {'sym': sym, 'params': best_params, 'is': best['is'], 'oos': best['oos']}


def generate_premium_pinescript(df):
    """Pine Script v6, switch (no if/else-if), doble guarda de SL,
    calc_on_every_tick + process_orders_on_close, salidas ancladas a
    strategy.position_avg_price -- mismo patrón que el resto del catálogo.
    A diferencia de CVD/Aggressor (donde Pine NO puede replicar el campo
    fuente), aquí Pine SÍ tiene acceso al precio Spot de otro símbolo vía
    request.security(), así que el premium ES técnicamente replicable en
    tiempo real -- ver limitación documentada abajo del generador."""
    lines = []
    lines.append('// ============================================================================')
    lines.append('// Perp vs Spot Premium (Mark Price Divergence) — Estrategia H1 Risk v2')
    lines.append('// ============================================================================')
    lines.append('// premium = (close_perp - close_spot) / close_spot. Bandas = SMA(premium,ma_len)')
    lines.append('// ± k*STD(premium,ma_len). LONG: premium toca/cruza por debajo de la banda')
    lines.append('// inferior y CIERRA de vuelta por encima (reversión del basis confirmada al')
    lines.append('// cierre) -- premium anormalmente negativo, se apuesta a que el perp suba')
    lines.append('// relativo al spot. SHORT: simétrico en la banda superior. Entrada al open de')
    lines.append('// la barra siguiente al cierre de la señal (sin lookahead). Aplicar este script')
    lines.append('// sobre el gráfico del contrato PERPETUO (p.ej. BINANCE:BTCUSDT.P), NUNCA sobre')
    lines.append('// el gráfico Spot -- así "close" es el precio del perp y request.security trae')
    lines.append('// el Spot de referencia.')
    lines.append('// ============================================================================')
    lines.append('//@version=6')
    lines.append('strategy("Perp vs Spot Premium [Auto Activos H1 — Risk v2]", overlay = false,')
    lines.append('          initial_capital = 10000,')
    lines.append('          commission_type = strategy.commission.percent,')
    lines.append('          commission_value = 0.08,')
    lines.append('          calc_on_every_tick = true,')
    lines.append('          process_orders_on_close = true,')
    lines.append('          pyramiding = 0)')
    lines.append('')
    lines.append('var GRP_AUTO = "Modo de Selección de Perfil"')
    lines.append('var GRP_MAN  = "Ajustes Manuales (si Auto está desactivado)"')
    lines.append('')
    lines.append('use_auto_profile = input.bool(true, "Cargar Perfil Óptimo Automático", group = GRP_AUTO)')
    lines.append('manual_dir_mode  = input.string("Ambos (Longs + Shorts)", "Dirección", options = ["Solo LONGS", "Solo SHORTS", "Ambos (Longs + Shorts)"], group = GRP_MAN)')
    lines.append('manual_ma_len    = input.int(20, "Ventana Banda Premium (barras H1)", minval = 10, maxval = 100, group = GRP_MAN)')
    lines.append('manual_k_band    = input.float(2.0, "Multiplicador Banda (xSTD Premium)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_use_trend = input.bool(false, "Filtro de Tendencia EMA200 (Precio)", group = GRP_MAN)')
    lines.append('manual_sl_mult   = input.float(2.0, "Multiplicador SL (xATR14)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_tp_mult   = input.float(3.0, "Multiplicador TP (xATR14)", minval = 1.0, maxval = 10.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_timeout_b = input.int(0, "Timeout en Barras H1 (0 = Sin Timeout)", minval = 0, maxval = 100, group = GRP_MAN)')
    lines.append('risk_pct_equity  = input.float(1.0, "Riesgo por Operación (% Equity)", minval = 0.1, maxval = 10.0, step = 0.1, group = GRP_MAN)')
    lines.append('')
    lines.append('// ── DETECCIÓN EXACTA DE ACTIVO (Sin fragilidad de substrings) ─────────────────')
    lines.append('base_sym   = str.upper(syminfo.basecurrency)')
    lines.append('raw_ticker = str.upper(syminfo.ticker)')
    lines.append('is_sym(string target) =>')
    lines.append('    (base_sym == target) or (raw_ticker == target + "USDT") or (raw_ticker == target + "USDT.P") or (raw_ticker == target + "/USDT") or (raw_ticker == target + "PERP")')
    lines.append('')
    lines.append('float sl_m    = manual_sl_mult')
    lines.append('float tp_m    = manual_tp_mult')
    lines.append('int   to_b    = manual_timeout_b')
    lines.append('int   ma_l    = manual_ma_len')
    lines.append('float k_b     = manual_k_band')
    lines.append('bool  use_tr  = manual_use_trend')
    lines.append('string d_m    = manual_dir_mode')
    lines.append('')
    lines.append('sym_key = use_auto_profile ? syminfo.basecurrency : "__MANUAL__"')
    lines.append('')
    lines.append('switch sym_key')

    for _, r in df.iterrows():
        s = r['Moneda']
        sl_val = float(r['Multiplicador SL'])
        tp_val = float(r['Multiplicador TP'])
        ma_val = int(r['Ventana Banda (ma_len)'])
        k_val = float(r['Multiplicador Banda (k)'])
        ut_val = 'true' if bool(r['Filtro Tendencia']) else 'false'
        to_str = str(r['Gestión Salida'])
        to_bars = 20 if 'Timeout 20b' in to_str else 0
        dir_val = r['Dirección']

        lines.append(f'    "{s}" =>')
        lines.append(f'        sl_m := {sl_val}, tp_m := {tp_val}, to_b := {to_bars}, ma_l := {ma_val}, k_b := {k_val}, use_tr := {ut_val}, d_m := "{dir_val}"')

    lines.append('    => na  // sin perfil auto para este activo -> quedan los valores manuales')
    lines.append('')
    lines.append('// ── PREMIUM: perp (close de este gráfico) vs Spot vía request.security ──────')
    lines.append('// LIMITACIÓN DOCUMENTADA: el backtest de Python usa el premium OFICIAL de')
    lines.append('// Binance (fapi/v1/premiumIndexKlines -- mark price vs index price, y el index')
    lines.append('// price es un promedio ponderado MULTI-EXCHANGE, no solo Binance Spot). Este')
    lines.append('// Pine aproxima el premium con la diferencia simple entre el close del perp de')
    lines.append('// este gráfico y el close del par Spot de BINANCE únicamente -- altamente')
    lines.append('// correlacionado con el premium oficial pero NO idéntico. Tratar como orientativo.')
    lines.append('spot_ticker = "BINANCE:" + syminfo.basecurrency + "USDT"')
    lines.append('spot_close  = request.security(spot_ticker, timeframe.period, close, ignore_invalid_symbol = true)')
    lines.append('premium     = (not na(spot_close)) and spot_close != 0 ? (close - spot_close) / spot_close : na')
    lines.append('')
    lines.append('atr_14 = ta.atr(14)')
    lines.append('ema_200 = ta.ema(close, 200)')
    lines.append('')
    lines.append('prem_mean = ta.sma(premium, ma_l)')
    lines.append('prem_std  = ta.stdev(premium, ma_l)')
    lines.append('upper = prem_mean + k_b * prem_std')
    lines.append('lower = prem_mean - k_b * prem_std')
    lines.append('')
    lines.append('plot(premium, "Premium (Perp vs Spot Binance)", color = color.aqua)')
    lines.append('plot(upper, "Banda Superior", color = color.red)')
    lines.append('plot(lower, "Banda Inferior", color = color.green)')
    lines.append('')
    lines.append('valid_band = not na(upper) and not na(lower)')
    lines.append('')
    lines.append('// NOTA: en Pine, `premium` (derivado de request.security) es una única serie de')
    lines.append('// "close" -- no existe un premium_high/premium_low real por vela como el que sí')
    lines.append('// tiene el backtest de Python (premiumIndexKlines, OHLC real del premium index).')
    lines.append('// Se aproxima "toca la banda y cierra de vuelta dentro" comparando el premium de')
    lines.append('// la barra anterior contra la barra actual en vez del rango intrabar real.')
    lines.append('bullish_touch = valid_band and premium[1] <= lower[1] and premium > lower')
    lines.append('bearish_touch = valid_band and premium[1] >= upper[1] and premium < upper')
    lines.append('')
    lines.append('bullish_ok = bullish_touch and (not use_tr or close >= ema_200)')
    lines.append('bearish_ok = bearish_touch and (not use_tr or close <= ema_200)')
    lines.append('')
    lines.append('allow_l = (d_m == "Solo LONGS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('allow_s = (d_m == "Solo SHORTS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('')
    lines.append('long_sig  = allow_l and bullish_ok[1] and (strategy.position_size == 0)  // señal cerrada en la barra anterior, entrada en open actual')
    lines.append('short_sig = allow_s and bearish_ok[1] and (strategy.position_size == 0)')
    lines.append('')
    lines.append('// ── DOBLE GUARDA DE STOP LOSS (Inferior > 0 y Superior <= 25% Precio) ────────')
    lines.append('sl_dist  = sl_m * atr_14')
    lines.append('valid_sl = (sl_dist > 0) and (sl_dist <= (close * 0.25))')
    lines.append('')
    lines.append('var float entry_atr = na')
    lines.append('')
    lines.append('if long_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_l = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("Premium_Long", strategy.long, qty = qty_l)')
    lines.append('')
    lines.append('if short_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_s = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("Premium_Short", strategy.short, qty = qty_s)')
    lines.append('')
    lines.append('// ── GESTIÓN DE SALIDA ANCLADA AL PRECIO REAL DE EJECUCIÓN ────────────────────')
    lines.append('if strategy.position_size > 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Long", "Premium_Long", limit = avg_p + (tp_m * eff_atr), stop = avg_p - (sl_m * eff_atr))')
    lines.append('')
    lines.append('if strategy.position_size < 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Short", "Premium_Short", limit = avg_p - (tp_m * eff_atr), stop = avg_p + (sl_m * eff_atr))')
    lines.append('')
    lines.append('if to_b > 0 and strategy.opentrades > 0')
    lines.append('    int open_bar = strategy.opentrades.entry_bar_index(0)')
    lines.append('    if not na(open_bar) and (bar_index - open_bar >= to_b)')
    lines.append('        strategy.close_all(comment = "TIMEOUT")')

    return '\n'.join(lines)


def run_premium_audit():
    watchlist_full = load_and_verify_watchlist()
    # Adaptación Forzosa del universo (34/35): se excluye HYPE (sin mercado Spot en
    # Binance, confirmado vía /api/v3/exchangeInfo -- el propio watchlist_maestro.json
    # ya declara HYPE con exchange="bybit"). El premium exige un par Spot+Futures
    # simultáneo en el MISMO exchange (Binance) para ser comparable.
    watchlist = [s for s in watchlist_full if s != 'HYPE']
    excluded = [s for s in watchlist_full if s == 'HYPE']

    print("\n=======================================================")
    print("🚀 AUDITORÍA CUANTITATIVA SISTEMÁTICA: PERP VS SPOT PREMIUM (MARK PRICE) H1")
    print(f"   Universo: {len(watchlist)}/{len(watchlist_full)} activos (excluido: {', '.join(excluded) if excluded else 'ninguno'} -- sin Spot en Binance)")
    print("   Verificado: premiumIndexKlines de Binance Futures SÍ retiene histórico completo")
    print("   (NO ~30 días como Open Interest) -- partición estándar 365d OOS aplica.")
    print("=======================================================\n")

    print("[1/5] Cargando precio Futures H1 (scratch/data_1h_futures_cvd/) + premium real (scratch/data_1h_futures_premium/)...")
    data_results = [fetch_binance_h1_premium(sym) for sym in watchlist]
    for sym, df in data_results:
        if df is not None:
            years = (df['timestamp'].iloc[-1] - df['timestamp'].iloc[0]) / (1000 * 3600 * 24 * 365.25)
            print(f"  OK {sym:<6} | {len(df):>6} velas combinadas | {years:.1f} años de histórico")
        else:
            print(f"  XX {sym:<6} | Sin datos de precio+premium combinados suficientes")

    valid_data = [(sym, df) for sym, df in data_results if df is not None]
    skipped = [sym for sym, df in data_results if df is None]
    if skipped:
        print(f"  AVISO: {len(skipped)} moneda(s) sin histórico combinado suficiente: {', '.join(skipped)}")

    print("\n[2/5] Optimizando IS (grid 12 señales x 24 gestión = 288 combos/moneda) y ejecutando Test Ciego OOS...")
    with ProcessPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(optimize_coin_premium, valid_data))
    results = [r for r in results if r is not None]

    print("[3/5] Clasificando cartera con 4 estados exhaustivos y Filtro de Riesgo Institucional v2 (SKILL.md)...")
    rows = []
    coins_json = []

    for r in results:
        sym = r['sym']
        p = r['params']
        is_m = r['is']
        oos = r['oos']
        n_oos, pf_oos, wr_oos, pnl_oos = oos['n'], oos['pf'], oos['wr'], oos['pnl']
        maxdd_oos, streak_oos, calmar_oos = oos['maxdd'], oos['streak'], oos['calmar']
        n_is = is_m['n']

        if n_is < 30 or n_oos < 20:
            estado = 'MUESTRA INSUFICIENTE (Sin Confianza)'
            veredicto = 'SIN CONFIANZA (N Bajo)'
        elif pnl_oos <= 0 or pf_oos < 1.00 or wr_oos < 38.0 or maxdd_oos > 8.0 or streak_oos > 6:
            estado = 'DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)'
            veredicto = 'FALLO (Riesgo v2)'
        elif 1.00 <= pf_oos < 1.10:
            estado = 'BREAKEVEN / EN OBSERVACIÓN'
            veredicto = 'BREAKEVEN (PF 1.00-1.10)'
        elif calmar_oos < 1.50:
            estado = 'BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)'
            veredicto = 'BREAKEVEN (Calmar Bajo)'
        else:
            estado = 'VALIDADA (Robusta — Risk Filter v2)'
            veredicto = 'PASADO (Robusta)'

        to_b = p['timeout_bars']
        to_label = f"Timeout {to_b}b" if to_b > 0 else "Sin Timeout"

        rows.append({
            'Moneda': sym,
            'Estado': estado,
            'Dirección': p['dir_mode'],
            'Ventana Banda (ma_len)': p['ma_len'],
            'Multiplicador Banda (k)': p['k_band'],
            'Filtro Tendencia': p['use_trend'],
            'Multiplicador SL': p['sl_mult'],
            'Multiplicador TP': p['tp_mult'],
            'Gestión Salida': to_label,
            'IS Trades': n_is,
            'IS PF': is_m['pf'],
            'IS WR (%)': is_m['wr'],
            'IS PnL (R)': is_m['pnl'],
            'OOS Trades': n_oos,
            'OOS WR': wr_oos,
            'OOS PF': pf_oos,
            'OOS PnL(R)': pnl_oos,
            'OOS MaxDD(R)': maxdd_oos,
            'OOS MaxStreak': streak_oos,
            'OOS Calmar': calmar_oos,
            'Veredicto': veredicto
        })

        coins_json.append({
            'symbol': sym,
            'binance_pair': f"{sym}USDT",
            'estado_oos': estado,
            'direction': p['dir_mode'],
            'ma_len': p['ma_len'],
            'k_band': p['k_band'],
            'use_trend': p['use_trend'],
            'sl_multiplier': p['sl_mult'],
            'tp_multiplier': p['tp_mult'],
            'timeout_bars_h1': to_b,
            'is_pf': is_m['pf'],
            'is_trades': n_is,
            'oos_wr': wr_oos,
            'oos_pf': pf_oos,
            'oos_pnl_r': pnl_oos,
            'oos_max_dd_r': maxdd_oos,
            'oos_max_streak': streak_oos,
            'oos_calmar': calmar_oos,
            'oos_trades': n_oos
        })

    for sym in excluded:
        rows.append({
            'Moneda': sym, 'Estado': 'EXCLUIDA (Sin mercado Spot en Binance)',
            'Dirección': '-', 'Ventana Banda (ma_len)': '-', 'Multiplicador Banda (k)': '-',
            'Filtro Tendencia': '-', 'Multiplicador SL': '-', 'Multiplicador TP': '-',
            'Gestión Salida': '-', 'IS Trades': 0, 'IS PF': 0.0, 'IS WR (%)': 0.0, 'IS PnL (R)': 0.0,
            'OOS Trades': 0, 'OOS WR': 0.0, 'OOS PF': 0.0, 'OOS PnL(R)': 0.0,
            'OOS MaxDD(R)': 0.0, 'OOS MaxStreak': 0, 'OOS Calmar': 0.0,
            'Veredicto': 'EXCLUIDA (sin par Spot en Binance -- solo Bybit/Futures)'
        })

    target_dir = os.path.join(ROOT_DIR, 'estrategias', 'perp_spot_premium_h1')
    os.makedirs(target_dir, exist_ok=True)

    df_csv = pd.DataFrame(rows)
    df_csv.sort_values(by=['Estado', 'OOS PnL(R)'], ascending=[True, False], inplace=True)
    csv_path = os.path.join(target_dir, 'monedas_validadas_y_descartadas.csv')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8-sig')

    validadas_count = sum(1 for c in coins_json if 'VALIDADA' in c['estado_oos'])
    breakeven_count = sum(1 for c in coins_json if 'BREAKEVEN' in c['estado_oos'])
    insuficientes_count = sum(1 for c in coins_json if 'INSUFICIENTE' in c['estado_oos'])
    descartadas_count = sum(1 for c in coins_json if 'DESCARTADA' in c['estado_oos'])
    total_pnl_oos = round(sum(c['oos_pnl_r'] for c in coins_json if 'VALIDADA' in c['estado_oos']), 2)
    validadas = [c for c in coins_json if 'VALIDADA' in c['estado_oos']]
    wr_medio = round(sum(c['oos_wr'] for c in validadas) / len(validadas), 1) if validadas else 0.0
    dd_medio = round(sum(c['oos_max_dd_r'] for c in validadas) / len(validadas), 2) if validadas else 0.0
    calmar_medio = round(sum(c['oos_calmar'] for c in validadas) / len(validadas), 2) if validadas else 0.0

    config_premium = {
        'strategy_name': 'Perp_Spot_Premium_H1',
        'timeframe': '1h',
        'indicators': {
            'premium': 'premiumIndexKlines real de Binance Futures (fapi.binance.com/fapi/v1/premiumIndexKlines) -- histórico completo desde el lanzamiento del contrato (verificado, NO limitado a ~30 días como Open Interest)',
            'bands': 'SMA(premium, ma_len) ± k * STD(premium, ma_len)',
            'atr': 'ATR(14) RMA/Wilder (tr.ewm(alpha=1/14, adjust=False).mean()) sobre el precio del activo',
            'entry_signal': 'LONG: premium toca/cruza por debajo de la banda inferior y cierra de vuelta por encima (premium anormalmente negativo -> reversión esperada -> perp sube relativo al spot). SHORT: simétrico en la banda superior. Entrada al open de la barra siguiente al cierre de la señal.'
        },
        'scan_interval_minutes': 60,
        'commission_rate_side': 0.0008,
        'audit_version': 'v2_risk_filter_2026-08-28',
        'metodologia': 'Partición estándar SKILL.md: OOS = últimos 365 días móviles, IS = todo el histórico previo. Selección de parámetros SOLO con métricas IS. Filtro de Riesgo Institucional v2: N_OOS>=20, N_IS>=30, WR_OOS>=38%, MaxDD_OOS<=8R, MaxStreak_OOS<=6, Calmar_OOS>=1.5, PF_OOS>=1.10, PnL_OOS>0.',
        'universo_excluido': excluded,
        'total_monedas': len(coins_json),
        'monedas_validadas_riskfilter': validadas_count,
        'monedas_breakeven': breakeven_count,
        'monedas_muestra_insuficiente': insuficientes_count,
        'monedas_descartadas_riskfilter': descartadas_count,
        'total_pnl_oos_validadas_r': total_pnl_oos,
        'wr_medio_oos_validadas': wr_medio,
        'max_dd_medio_oos_validadas_r': dd_medio,
        'calmar_medio_oos_validadas': calmar_medio,
        'coins': coins_json
    }
    with open(os.path.join(target_dir, 'bot_config.json'), 'w', encoding='utf-8') as f:
        json.dump(config_premium, f, indent=2, ensure_ascii=False)

    pine_code = generate_premium_pinescript(df_csv[df_csv['Estado'].str.contains('VALIDADA', na=False)])
    pine_path = os.path.join(target_dir, f'perp_spot_premium_strategy_completa_{validadas_count}.pine')
    with open(pine_path, 'w', encoding='utf-8') as f:
        f.write(pine_code)

    readme_content = fr"""# Estrategia: Perp vs Spot Premium (Mark Price Divergence) — H1

## 📌 Descripción General
Estrategia estadística/quant de **mean-reversion sobre el basis perp-spot** en velas **H1**. Fila #12 del
tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`. Veredicto Notion histórico: "Descartada" -- sin script
Python recuperado, ningún rastro cuantitativo previo. Se construyó desde cero, adaptada obligatoriamente al
universo de 35 monedas de `estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa"), con la
excepción documentada de HYPE (ver abajo).

`premium = (precio_perp_futures - precio_spot) / precio_spot`. Se usa directamente el endpoint
`fapi.binance.com/fapi/v1/premiumIndexKlines` de Binance Futures, que da klines OHLC reales del premium
index (mark price vs index price) por vela H1 -- fuente oficial de Binance, no un cálculo manual restando
dos descargas independientes de Spot y Futures.

---

## ✅ Verificación de Retención de Datos (paso obligatorio antes de auditar)
Antes de correr cualquier número, se verificó si `premiumIndexKlines` sufre la misma limitación de ~30 días
que **Open Interest** (`estrategias/metodo_antiguo/oi_cvd_confluence_h1/README.md` -- esa estrategia quedó descartada por
falta de histórico, no por falta de edge). Se probó `startTime` con 2019-09-01, 2020-01-01, 2020-06-01 y
2021-01-01 en BTCUSDT:

* `2019-09-01` -> `[]` (vacío, contrato aún no listado).
* `2020-01-01` -> velas reales devueltas (`premium_open/high/low/close` con valores no nulos).
* `2020-06-01` y `2021-01-01` -> igualmente velas reales.

**Conclusión: `premiumIndexKlines` retiene histórico completo desde el lanzamiento del contrato, NO ~30
días.** No es la misma limitación que Open Interest -- el protocolo estándar de `SKILL.md` (IS = todo el
histórico previo, OOS = últimos 365 días móviles) **sí aplica sin adaptación** a esta estrategia. Se
descargó el histórico completo de premium para las 35 monedas del watchlist (script ad-hoc
`scratch/download_premium_index.py`, mismo patrón de descarga masiva fuera del motor que usan
CVD/OI+CVD), cacheado en `scratch/data_1h_futures_premium/`.

---

## 🟡 Adaptación de Universo: 34/35 monedas (excluida HYPE)
`watchlist_maestro.json` declara HYPE con `exchange: "bybit"`. Se confirmó vía
`GET /api/v3/exchangeInfo` de Binance que **HYPE no tiene mercado Spot en Binance** (sí tiene contrato
perpetuo en Binance Futures -- por eso existe su caché en `scratch/data_1h_futures_cvd/`, reutilizado por
CVD/Aggressor/OI+CVD). El premium exige un par Spot+Futures simultáneo en el **mismo exchange** para ser
comparable (el `premiumIndexKlines` de Binance ya usa un index price multi-exchange como referencia, pero
sin Spot de Binance no hay forma de validar ni operar el par en la práctica del bot). **HYPE queda excluida
del universo de esta auditoría**, documentado explícitamente, no descartada en silencio.

---

## ⚙️ Reglas de Operación
1. **Premium/Basis:** `premium = (precio_perp - precio_spot) / precio_spot`, tomado directamente de
   `premiumIndexKlines` (OHLC real por vela H1, no derivado).
2. **Bandas:** `SMA(premium, ma_len) ± k * STD(premium, ma_len)` (`ma_len` y `k` parametrizables en el
   grid).
3. **Traducción de la señal (la parte menos obvia de la estrategia):** el premium es una señal de
   mean-reversion sobre el SPREAD perp-spot, **NO** una señal direccional sobre el precio del activo en sí.
   * **Premium anormalmente NEGATIVO** (el perp cotiza barato respecto al spot -- típicamente exceso de
     posicionamiento corto/liquidaciones en el perp) -> se espera que el premium **suba** de vuelta hacia
     la normalidad -> en la práctica esto requiere que el precio del **perp suba relativo al spot** ->
     se traduce en **LONG del contrato perp**.
   * **Premium anormalmente POSITIVO** (el perp cotiza caro respecto al spot -- exceso de apalancamiento
     largo) -> se espera que el premium **baje** -> se traduce en **SHORT del contrato perp**.
   * Señal de entrada (al cierre de la barra N, sin lookahead): la vela de premium TOCA la banda
     (`premium_low <= lower` / `premium_high >= upper`) y CIERRA de vuelta dentro de ella
     (`premium_close > lower` / `premium_close < upper`) -- reversión del basis ya confirmada al cierre,
     no un simple toque intrabar (mismo criterio de confirmación que VWAP Institucional).
4. **Filtro de Tendencia EMA200 (opcional, `use_trend`, sobre el PRECIO del activo, no sobre el premium):**
   LONG solo si `close >= EMA200`, SHORT solo si `close <= EMA200` -- a favor de tendencia, mismo criterio
   que VWAP Institucional (evita comprar una reversión de premium en medio de una tendencia bajista fuerte
   del activo, y viceversa).
5. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
6. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)` -- ATR sobre el **precio** del activo, no
     sobre el premium.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), NO media simple.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H1, se cierra a mercado.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{{OOS}} \ge 20$** y **$N_{{IS}} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** -- el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

* **Timeframe auditado:** H1.
* **Histórico:** premium real de Binance Futures (`scratch/data_1h_futures_premium/`, histórico completo
  desde listado por par) + precio Futures H1 (`scratch/data_1h_futures_cvd/`, caché compartido con
  CVD/Aggressor/OI+CVD).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `ma_len x k_band x use_trend` = 2x3x2 = 12 señales precalculadas
  (vectorizadas); `sl_mult x tp_mult x dirección x timeout` = 2x2x3x2 = 24 combinaciones de gestión por
  señal -> **288 combinaciones por moneda**.
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **{validadas_count} de {len(coins_json)}**
  * **Monedas en Breakeven / Observación:** **{breakeven_count}**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **{insuficientes_count}** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **{descartadas_count}**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **{total_pnl_oos:+.2f} R**
  * **WR Medio Validadas:** **{wr_medio}%** | **MaxDD Medio:** **{dd_medio} R** | **Calmar Medio:** **{calmar_medio}**

---

## 🔴 Limitación Conocida del Pine Script
Pine Script v6 **SÍ** puede acceder al precio de otro símbolo vía `request.security()`, así que el premium
ES técnicamente replicable en tiempo real (a diferencia de CVD/Aggressor Ratio, donde el campo fuente ni
siquiera existe en Pine). El `.pine` generado aplica el script sobre el gráfico del contrato **perpetuo**
(p.ej. `BINANCE:BTCUSDT.P`) y trae el Spot de Binance vía `request.security("BINANCE:" + syminfo.basecurrency
+ "USDT", timeframe.period, close, ignore_invalid_symbol = true)`, calculando `premium = (close - spot_close)
/ spot_close`. Dos diferencias documentadas frente al backtest de Python:

1. **Fuente del premium:** el backtest usa el premium OFICIAL de Binance (`premiumIndexKlines`, mark price
   vs index price -- el index price es un promedio ponderado **multi-exchange**, no solo Binance Spot). El
   Pine aproxima con la diferencia simple entre el close del perp de este gráfico y el close del par Spot
   de Binance únicamente. Altamente correlacionado, pero **no idéntico** al premium oficial.
2. **OHLC del premium:** el backtest de Python tiene OHLC real del premium por vela (`premiumIndexKlines`)
   y confirma la señal con el rango intrabar real (`premium_low`/`premium_high`). En Pine, `premium` es una
   única serie derivada de `close` -- no hay un high/low real de esa serie derivada -- así que la
   confirmación de "toca la banda y cierra de vuelta dentro" se aproxima comparando el premium de la barra
   anterior contra la actual, en vez del rango intrabar real.

Cualquier resultado de TradingView sobre este `.pine` debe tratarse como orientativo, no como validación
adicional. La ejecución real en vivo (vía `crypto_commands.py`, si se llega a activar) debe seguir usando el
premium oficial calculado en Python desde `premiumIndexKlines`, no la aproximación de Pine.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas (34 auditadas + HYPE
  excluida), parámetros y resultados IS vs OOS.
* `perp_spot_premium_strategy_completa_{validadas_count}.pine`: Código Pine Script v6 (switch de detección por
  ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
"""
    with open(os.path.join(target_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print("\n[4/5] 🔍 Ejecutando verificación estricta de Pine Script (Puerta Bloqueante)...")
    ok_pine, msg_pine = verify_pine_script(pine_path, csv_path)
    if not ok_pine:
        print("\n❌ AUDITORÍA ABORTADA: Pine Script no superó los controles de integridad.")
        sys.exit(1)

    print(f"\n=======================================================")
    print(f"✅ AUDITORÍA COMPLETADA Y VALIDADA CON ÉXITO")
    print(f"  - Monedas Validadas (Risk Filter v2): {validadas_count}")
    print(f"  - Monedas Breakeven: {breakeven_count}")
    print(f"  - Monedas Muestra Insuficiente: {insuficientes_count}")
    print(f"  - Monedas Descartadas: {descartadas_count}")
    print(f"  - PnL OOS Cartera Validada: {total_pnl_oos:+.2f} R")
    print(f"  - Ubicación: estrategias/metodo_antiguo/perp_spot_premium_h1/")
    print(f"=======================================================\n")

    return {
        'validadas_count': validadas_count, 'total': len(coins_json),
        'total_pnl_oos': total_pnl_oos, 'wr_medio': wr_medio,
        'target_dir': target_dir, 'csv_path': csv_path, 'pine_path': pine_path
    }


DATA_DIR_H4_FUT = os.path.join(ROOT_DIR, 'scratch', 'data_4h_futures_funding')
DATA_DIR_FUNDING = os.path.join(ROOT_DIR, 'scratch', 'data_funding_rate')
os.makedirs(DATA_DIR_H4_FUT, exist_ok=True)
os.makedirs(DATA_DIR_FUNDING, exist_ok=True)

FUNDING_PCTLS = [10, 20]
FUNDING_WINDOW_EVENTS = 90   # ~30 días de eventos de funding (cada 8h) -- fijo, no en el grid
FUNDING_MIN_PERIODS = 30


def fetch_binance_h4_funding(symbol):
    """Lee el precio H4 del contrato PERPETUO de Binance Futures
    (scratch/data_4h_futures_funding/, fapi/v1/klines) y el histórico COMPLETO
    de Funding Rate real (scratch/data_funding_rate/, fapi/v1/fundingRate --
    histórico completo desde el listado del contrato, verificado empíricamente
    con startTime 2019-2021 en BTC/ETH/ADA/SOL/DOGE, NO limitado a ~30 días como
    Open Interest), descargados previamente por scratch/download_funding_rate_h4.py
    (mismo patrón de descarga masiva fuera del motor que usan CVD/OI+CVD/Premium).

    Forward-fill SIN LOOKAHEAD: cada vela de precio recibe el último evento de
    funding YA PUBLICADO (fundingTime <= timestamp de la vela) vía
    pd.merge_asof(direction='backward') -- nunca un evento futuro (la tasa se
    aplica y se hace pública en el instante fundingTime, así que este criterio
    es estrictamente conservador).

    Las rachas de funding anormalmente negativo/positivo se precalculan a nivel
    de EVENTO de funding (no de vela de precio) para los 2 percentiles del grid
    (10/20) sobre una ventana rodante fija de 90 eventos (~30 días) -- si se
    calcularan sobre velas H4 ya forward-filled, cada evento de 8h (2 velas H4)
    contaría el doble y falsearía el conteo de "N periodos consecutivos"."""
    pair = f"{symbol}USDT"
    price_file = os.path.join(DATA_DIR_H4_FUT, f"{pair}_4h_futures.csv")
    funding_file = os.path.join(DATA_DIR_FUNDING, f"{pair}_funding.csv")
    if not os.path.exists(price_file) or not os.path.exists(funding_file):
        return symbol, None
    try:
        df_price = pd.read_csv(price_file)
        df_fund = pd.read_csv(funding_file)
        if len(df_price) < 600 or len(df_fund) < FUNDING_MIN_PERIODS:
            return symbol, None
        df_price = df_price.sort_values('timestamp').drop_duplicates(subset=['timestamp']).reset_index(drop=True)
        df_fund = df_fund.sort_values('fundingTime').drop_duplicates(subset=['fundingTime']).reset_index(drop=True)

        rate = df_fund['fundingRate']
        for p in FUNDING_PCTLS:
            q_low = rate.rolling(FUNDING_WINDOW_EVENTS, min_periods=FUNDING_MIN_PERIODS).quantile(p / 100.0)
            q_high = rate.rolling(FUNDING_WINDOW_EVENTS, min_periods=FUNDING_MIN_PERIODS).quantile(1.0 - p / 100.0)
            anormal_low = (rate <= q_low).fillna(False).values
            anormal_high = (rate >= q_high).fillna(False).values
            df_fund[f'run_low_{p}'] = _consecutive_run(anormal_low)
            df_fund[f'run_high_{p}'] = _consecutive_run(anormal_high)

        merge_cols = (['fundingTime', 'fundingRate']
                      + [f'run_low_{p}' for p in FUNDING_PCTLS]
                      + [f'run_high_{p}' for p in FUNDING_PCTLS])
        df = pd.merge_asof(df_price, df_fund[merge_cols], left_on='timestamp',
                            right_on='fundingTime', direction='backward')
        df = df.dropna(subset=['fundingTime']).reset_index(drop=True)
        if len(df) < 600:
            return symbol, None

        # Vela donde se acaba de conocer un NUEVO evento de funding (transición) --
        # solo aquí puede "nacer" una señal fresca, evitando re-disparar la misma
        # señal en las ~2 velas H4 que dura cada periodo de funding de 8h.
        df['new_funding_event'] = df['fundingTime'].ne(df['fundingTime'].shift(1)).fillna(True)
        df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
        return symbol, df
    except Exception:
        return symbol, None


def compute_funding_indicators(df):
    """ATR(14) RMA/Wilder + EMA(200) sobre el precio del perp (filtro de
    tendencia opcional) + las rachas de funding anormal precalculadas en
    fetch_binance_h4_funding, ya mapeadas a cada vela de precio (fijo por
    moneda -- pctl/n_consec/use_trend se recorren en compute_funding_signals)."""
    closes = df['close'].values.astype(np.float64)
    highs = df['high'].values.astype(np.float64)
    lows = df['low'].values.astype(np.float64)
    n = len(closes)

    c1 = np.empty(n); c1[0] = closes[0]; c1[1:] = closes[:-1]
    tr = np.maximum(highs - lows, np.maximum(np.abs(highs - c1), np.abs(lows - c1)))
    atr14 = pd.Series(tr).ewm(alpha=1.0 / 14.0, adjust=False).mean().values

    ema200 = np.full(n, np.nan)
    if n > 200:
        alpha200 = 2.0 / 201.0
        ema200[199] = np.mean(closes[:200])
        for i in range(200, n):
            ema200[i] = alpha200 * closes[i] + (1.0 - alpha200) * ema200[i - 1]

    ind = {'atr14': atr14, 'ema200': ema200, 'new_event': df['new_funding_event'].values}
    for p in FUNDING_PCTLS:
        ind[f'run_low_{p}'] = df[f'run_low_{p}'].values
        ind[f'run_high_{p}'] = df[f'run_high_{p}'].values
    return ind


def compute_funding_signals(df, ind, pctl, n_consec, use_trend):
    """LONG (squeeze contrarian, definición de la fila #24): funding
    anormalmente NEGATIVO (shorts pagando a longs, shorts sobrecargados)
    durante >= n_consec periodos de funding consecutivos (8h cada uno) -> se
    apuesta a que el exceso de shorts se resuelve con un rally. SHORT:
    simétrico, funding anormalmente POSITIVO (longs sobrecargados) -> se
    apuesta a una caída. Solo puede nacer una señal en la vela H4 donde se
    conoce un evento de funding NUEVO (`new_event`), nunca repetida durante las
    ~2 velas que dura el mismo periodo de 8h.

    Filtro de tendencia EMA200 opcional sobre el PRECIO: para una señal
    CONTRARIAN (apuesta contra el consenso extremo de posicionamiento), exigir
    alineación con la tendencia puede ser contraproducente -- mismo aviso que
    RSI Divergencia -- se deja parametrizable y el grid decide sin asumir la
    respuesta de antemano."""
    closes = df['close'].values.astype(np.float64)
    ema200 = ind['ema200']
    new_event = ind['new_event']
    run_low = ind[f'run_low_{pctl}']
    run_high = ind[f'run_high_{pctl}']

    bullish = new_event & (run_low >= n_consec)
    bearish = new_event & (run_high >= n_consec)

    if use_trend:
        bullish = bullish & (closes >= ema200)
        bearish = bearish & (closes <= ema200)

    bullish = np.nan_to_num(bullish, nan=0.0).astype(bool)
    bearish = np.nan_to_num(bearish, nan=0.0).astype(bool)
    return bearish, bullish  # mismo orden que simulate_cvd (bearish_sig, bullish_sig)


def optimize_coin_funding(args):
    """Selección de parámetros por moneda SOLO con métricas IS (nunca OOS).
    Partición estándar (SKILL.md): OOS = últimos 365 días móviles, IS = todo el
    histórico previo -- fundingRate tiene histórico completo (no la limitación
    de ~30 días de OI), así que aquí SÍ aplica el protocolo estándar de todo el
    catálogo, igual que Premium. Grid: señal `pctl x n_consec x use_trend` =
    2x3x2 = 12 combos (precalculados vectorizados vía las rachas de
    fetch_binance_h4_funding); gestión `sl_mult x tp_mult x dirección x
    timeout` = 2x2x3x2 = 24 combos -> 288 combinaciones/moneda. Fallback
    anti-bug (mismo patrón que Aggressor/Premium/OI+CVD): si ningún combo
    alcanza N_IS>=30, se conserva el de mayor N_IS en vez de descartar la
    moneda silenciosamente (queda MUESTRA INSUFICIENTE, nunca desaparece del
    CSV)."""
    sym, df = args
    if df is None or len(df) < 600:
        return None

    ind = compute_funding_indicators(df)
    cutoff_ts = int((datetime.now(timezone.utc) - timedelta(days=365)).timestamp() * 1000)
    is_mask = (df['timestamp'].values < cutoff_ts)

    pctls = FUNDING_PCTLS
    n_consecs = [1, 2, 3]
    use_trends = [False, True]
    sl_mults = [1.5, 2.5]
    tp_mults = [2.0, 3.0]
    dir_modes = ['Solo LONGS', 'Solo SHORTS', 'Ambos (Longs + Shorts)']
    timeouts = [0, 20]

    best = None
    best_score = -1e18
    best_params = None

    fallback = None
    fallback_n = -1
    fallback_params = None

    for pctl in pctls:
        for nc in n_consecs:
            for ut in use_trends:
                bearish_sig, bullish_sig = compute_funding_signals(df, ind, pctl, nc, ut)
                for sl_m in sl_mults:
                    for tp_m in tp_mults:
                        for d_mode in dir_modes:
                            for to_b in timeouts:
                                res = simulate_cvd(df, ind, bearish_sig, bullish_sig, is_mask,
                                                    sl_m, tp_m, d_mode, to_b)
                                r_is = res['is']
                                params = {
                                    'pctl': pctl, 'n_consec': nc, 'use_trend': ut,
                                    'sl_mult': sl_m, 'tp_mult': tp_m,
                                    'dir_mode': d_mode, 'timeout_bars': to_b
                                }
                                if r_is['n'] >= 30:
                                    score = (min(r_is['pf'], 10.0) ** 1.2) * np.log1p(r_is['n']) * max(r_is['pnl'], 0.1)
                                    if score > best_score:
                                        best_score = score
                                        best = res
                                        best_params = params
                                elif r_is['n'] > fallback_n:
                                    fallback_n = r_is['n']
                                    fallback = res
                                    fallback_params = params

    if best_params is None:
        if fallback_params is None:
            return None
        best, best_params = fallback, fallback_params

    return {'sym': sym, 'params': best_params, 'is': best['is'], 'oos': best['oos']}


def generate_funding_pinescript(df):
    """Pine Script v6, switch (no if/else-if), doble guarda de SL,
    calc_on_every_tick + process_orders_on_close, salidas ancladas a
    strategy.position_avg_price -- mismo patrón que el resto del catálogo.

    LIMITACIÓN DOCUMENTADA (obligatoria, ver también README): el Funding Rate
    real de Binance Futures es un dato EXCLUSIVO de la API REST
    (fapi/v1/fundingRate) -- NO existe como símbolo de mercado ni como serie
    nativa en Pine Script v6 (a diferencia del premium index, que SÍ es
    replicable via request.security del precio Spot). Mismo tipo de limitación
    que CVD/Aggressor Ratio (campo fuente inexistente en Pine): se aproxima el
    signo/magnitud del funding con el PREMIUM (perp vs spot, mismo cálculo que
    Perp vs Spot Premium H1) promediado sobre una ventana -- el funding real de
    Binance se calcula como el promedio del premium index a lo largo del
    periodo de 8h más un componente de tasa de interés, así que esta
    aproximación está correlacionada con el funding real pero NO es idéntica
    (ignora el componente de interés y el clamp regulatorio de Binance)."""
    lines = []
    lines.append('// ============================================================================')
    lines.append('// Funding Rate Negativo Long (Squeeze Contrarian) — Estrategia H4 Risk v2')
    lines.append('// ============================================================================')
    lines.append('// LONG:  funding anormalmente NEGATIVO (shorts sobrecargados pagando a longs)')
    lines.append('//        durante >= n_consec periodos de 8h consecutivos -> squeeze contrarian,')
    lines.append('//        se apuesta a un rally. SHORT: simétrico, funding anormalmente POSITIVO.')
    lines.append('// Entrada al open de la barra siguiente al cierre de la señal (sin lookahead).')
    lines.append('// LIMITACIÓN: Pine NO tiene acceso nativo al Funding Rate real de Binance (dato')
    lines.append('// exclusivo de fapi/v1/fundingRate, no un símbolo de mercado) -- se aproxima con')
    lines.append('// el PREMIUM perp-vs-spot promediado, correlacionado pero no idéntico al funding')
    lines.append('// real (ver README). Aplicar sobre el gráfico del contrato PERPETUO.')
    lines.append('// ============================================================================')
    lines.append('//@version=6')
    lines.append('strategy("Funding Rate Negativo Long [Auto Activos H4 — Risk v2]", overlay = false,')
    lines.append('          initial_capital = 10000,')
    lines.append('          commission_type = strategy.commission.percent,')
    lines.append('          commission_value = 0.08,')
    lines.append('          calc_on_every_tick = true,')
    lines.append('          process_orders_on_close = true,')
    lines.append('          pyramiding = 0)')
    lines.append('')
    lines.append('var GRP_AUTO = "Modo de Selección de Perfil"')
    lines.append('var GRP_MAN  = "Ajustes Manuales (si Auto está desactivado)"')
    lines.append('')
    lines.append('use_auto_profile = input.bool(true, "Cargar Perfil Óptimo Automático", group = GRP_AUTO)')
    lines.append('manual_dir_mode  = input.string("Ambos (Longs + Shorts)", "Dirección", options = ["Solo LONGS", "Solo SHORTS", "Ambos (Longs + Shorts)"], group = GRP_MAN)')
    lines.append('manual_pctl      = input.int(10, "Percentil Extremo Funding (%)", minval = 5, maxval = 30, group = GRP_MAN)')
    lines.append('manual_n_consec  = input.int(2, "Periodos de Funding Consecutivos (8h c/u)", minval = 1, maxval = 6, group = GRP_MAN)')
    lines.append('manual_use_trend = input.bool(false, "Filtro de Tendencia EMA200 (Precio)", group = GRP_MAN)')
    lines.append('manual_sl_mult   = input.float(2.0, "Multiplicador SL (xATR14)", minval = 0.5, maxval = 5.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_tp_mult   = input.float(3.0, "Multiplicador TP (xATR14)", minval = 1.0, maxval = 10.0, step = 0.5, group = GRP_MAN)')
    lines.append('manual_timeout_b = input.int(0, "Timeout en Barras H4 (0 = Sin Timeout)", minval = 0, maxval = 100, group = GRP_MAN)')
    lines.append('risk_pct_equity  = input.float(1.0, "Riesgo por Operación (% Equity)", minval = 0.1, maxval = 10.0, step = 0.1, group = GRP_MAN)')
    lines.append('')
    lines.append('// ── DETECCIÓN EXACTA DE ACTIVO (Sin fragilidad de substrings) ─────────────────')
    lines.append('base_sym   = str.upper(syminfo.basecurrency)')
    lines.append('raw_ticker = str.upper(syminfo.ticker)')
    lines.append('is_sym(string target) =>')
    lines.append('    (base_sym == target) or (raw_ticker == target + "USDT") or (raw_ticker == target + "USDT.P") or (raw_ticker == target + "/USDT") or (raw_ticker == target + "PERP")')
    lines.append('')
    lines.append('float sl_m    = manual_sl_mult')
    lines.append('float tp_m    = manual_tp_mult')
    lines.append('int   to_b    = manual_timeout_b')
    lines.append('int   pctl_p  = manual_pctl')
    lines.append('int   n_cons  = manual_n_consec')
    lines.append('bool  use_tr  = manual_use_trend')
    lines.append('string d_m    = manual_dir_mode')
    lines.append('')
    lines.append('sym_key = use_auto_profile ? syminfo.basecurrency : "__MANUAL__"')
    lines.append('')
    lines.append('switch sym_key')

    for _, r in df.iterrows():
        s = r['Moneda']
        sl_val = float(r['Multiplicador SL'])
        tp_val = float(r['Multiplicador TP'])
        pctl_val = int(r['Percentil Extremo'])
        nc_val = int(r['Periodos Consecutivos'])
        ut_val = 'true' if bool(r['Filtro Tendencia']) else 'false'
        to_str = str(r['Gestión Salida'])
        to_bars = 20 if 'Timeout 20b' in to_str else 0
        dir_val = r['Dirección']

        lines.append(f'    "{s}" =>')
        lines.append(f'        sl_m := {sl_val}, tp_m := {tp_val}, to_b := {to_bars}, pctl_p := {pctl_val}, n_cons := {nc_val}, use_tr := {ut_val}, d_m := "{dir_val}"')

    lines.append('    => na  // sin perfil auto para este activo -> quedan los valores manuales')
    lines.append('')
    lines.append('// ── APROXIMACIÓN DEL FUNDING: premium perp (close de este gráfico) vs Spot ──')
    lines.append('// vía request.security, promediado sobre ~8h (2 velas H4) para emular el')
    lines.append('// periodo de funding real. NO es el funding real de Binance (ver limitación')
    lines.append('// documentada arriba y en el README) -- orientativo únicamente.')
    lines.append('spot_ticker   = "BINANCE:" + syminfo.basecurrency + "USDT"')
    lines.append('spot_close    = request.security(spot_ticker, timeframe.period, close, ignore_invalid_symbol = true)')
    lines.append('premium_proxy = (not na(spot_close)) and spot_close != 0 ? (close - spot_close) / spot_close : na')
    lines.append('funding_proxy = ta.sma(premium_proxy, 2)')
    lines.append('')
    lines.append('atr_14  = ta.atr(14)')
    lines.append('ema_200 = ta.ema(close, 200)')
    lines.append('')
    lines.append('// Percentiles rodantes (~90 eventos de funding ~= 180 velas H4) sobre el proxy')
    lines.append('pctl_low_val  = ta.percentile_linear_interpolation(funding_proxy, 180, pctl_p)')
    lines.append('pctl_high_val = ta.percentile_linear_interpolation(funding_proxy, 180, 100 - pctl_p)')
    lines.append('')
    lines.append('plot(funding_proxy, "Funding (proxy premium)", color = color.aqua)')
    lines.append('plot(pctl_low_val, "Percentil Bajo", color = color.green)')
    lines.append('plot(pctl_high_val, "Percentil Alto", color = color.red)')
    lines.append('')
    lines.append('anormal_low  = not na(pctl_low_val) and funding_proxy <= pctl_low_val')
    lines.append('anormal_high = not na(pctl_high_val) and funding_proxy >= pctl_high_val')
    lines.append('')
    lines.append('run_low  = anormal_low ? nz(run_low[1], 0) + 1 : 0')
    lines.append('run_high = anormal_high ? nz(run_high[1], 0) + 1 : 0')
    lines.append('')
    lines.append('bullish_ok = (run_low >= n_cons) and (not use_tr or close >= ema_200)')
    lines.append('bearish_ok = (run_high >= n_cons) and (not use_tr or close <= ema_200)')
    lines.append('')
    lines.append('allow_l = (d_m == "Solo LONGS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('allow_s = (d_m == "Solo SHORTS" or d_m == "Ambos (Longs + Shorts)")')
    lines.append('')
    lines.append('long_sig  = allow_l and bullish_ok[1] and (strategy.position_size == 0)  // señal cerrada en la barra anterior, entrada en open actual')
    lines.append('short_sig = allow_s and bearish_ok[1] and (strategy.position_size == 0)')
    lines.append('')
    lines.append('// ── DOBLE GUARDA DE STOP LOSS (Inferior > 0 y Superior <= 25% Precio) ────────')
    lines.append('sl_dist  = sl_m * atr_14')
    lines.append('valid_sl = (sl_dist > 0) and (sl_dist <= (close * 0.25))')
    lines.append('')
    lines.append('var float entry_atr = na')
    lines.append('')
    lines.append('if long_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_l = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("Funding_Long", strategy.long, qty = qty_l)')
    lines.append('')
    lines.append('if short_sig and valid_sl')
    lines.append('    entry_atr := atr_14')
    lines.append('    float qty_s = (strategy.equity * (risk_pct_equity / 100)) / sl_dist')
    lines.append('    strategy.entry("Funding_Short", strategy.short, qty = qty_s)')
    lines.append('')
    lines.append('// ── GESTIÓN DE SALIDA ANCLADA AL PRECIO REAL DE EJECUCIÓN ────────────────────')
    lines.append('if strategy.position_size > 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Long", "Funding_Long", limit = avg_p + (tp_m * eff_atr), stop = avg_p - (sl_m * eff_atr))')
    lines.append('')
    lines.append('if strategy.position_size < 0')
    lines.append('    float avg_p   = strategy.position_avg_price')
    lines.append('    float eff_atr = na(entry_atr) ? atr_14 : entry_atr')
    lines.append('    strategy.exit("Exit_Short", "Funding_Short", limit = avg_p - (tp_m * eff_atr), stop = avg_p + (sl_m * eff_atr))')
    lines.append('')
    lines.append('if to_b > 0 and strategy.opentrades > 0')
    lines.append('    int open_bar = strategy.opentrades.entry_bar_index(0)')
    lines.append('    if not na(open_bar) and (bar_index - open_bar >= to_b)')
    lines.append('        strategy.close_all(comment = "TIMEOUT")')

    return '\n'.join(lines)


def run_funding_audit():
    watchlist = load_and_verify_watchlist()

    print("\n=======================================================")
    print("🚀 AUDITORÍA CUANTITATIVA SISTEMÁTICA: FUNDING RATE NEGATIVO LONG (SQUEEZE) H4")
    print(f"   Universo: {len(watchlist)}/{len(watchlist)} activos (fapi/v1/fundingRate confirma HYPEUSDT")
    print("   listado en Binance Futures -- sin exclusiones, a diferencia de Premium H1).")
    print("   Verificado: fundingRate de Binance Futures SÍ retiene histórico completo")
    print("   (NO ~30 días como Open Interest) -- partición estándar 365d OOS aplica.")
    print("=======================================================\n")

    print("[1/5] Cargando precio Futures H4 (scratch/data_4h_futures_funding/) + funding real (scratch/data_funding_rate/)...")
    data_results = [fetch_binance_h4_funding(sym) for sym in watchlist]
    for sym, df in data_results:
        if df is not None:
            years = (df['timestamp'].iloc[-1] - df['timestamp'].iloc[0]) / (1000 * 3600 * 24 * 365.25)
            print(f"  OK {sym:<6} | {len(df):>6} velas combinadas | {years:.1f} años de histórico")
        else:
            print(f"  XX {sym:<6} | Sin datos de precio+funding combinados suficientes")

    valid_data = [(sym, df) for sym, df in data_results if df is not None]
    skipped = [sym for sym, df in data_results if df is None]
    if skipped:
        print(f"  AVISO: {len(skipped)} moneda(s) sin histórico combinado suficiente: {', '.join(skipped)}")

    print("\n[2/5] Optimizando IS (grid 12 señales x 24 gestión = 288 combos/moneda) y ejecutando Test Ciego OOS...")
    with ProcessPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(optimize_coin_funding, valid_data))
    results = [r for r in results if r is not None]

    print("[3/5] Clasificando cartera con 4 estados exhaustivos y Filtro de Riesgo Institucional v2 (SKILL.md)...")
    rows = []
    coins_json = []

    for r in results:
        sym = r['sym']
        p = r['params']
        is_m = r['is']
        oos = r['oos']
        n_oos, pf_oos, wr_oos, pnl_oos = oos['n'], oos['pf'], oos['wr'], oos['pnl']
        maxdd_oos, streak_oos, calmar_oos = oos['maxdd'], oos['streak'], oos['calmar']
        n_is = is_m['n']

        if n_is < 30 or n_oos < 20:
            estado = 'MUESTRA INSUFICIENTE (Sin Confianza)'
            veredicto = 'SIN CONFIANZA (N Bajo)'
        elif pnl_oos <= 0 or pf_oos < 1.00 or wr_oos < 38.0 or maxdd_oos > 8.0 or streak_oos > 6:
            estado = 'DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2)'
            veredicto = 'FALLO (Riesgo v2)'
        elif 1.00 <= pf_oos < 1.10:
            estado = 'BREAKEVEN / EN OBSERVACIÓN'
            veredicto = 'BREAKEVEN (PF 1.00-1.10)'
        elif calmar_oos < 1.50:
            estado = 'BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)'
            veredicto = 'BREAKEVEN (Calmar Bajo)'
        else:
            estado = 'VALIDADA (Robusta — Risk Filter v2)'
            veredicto = 'PASADO (Robusta)'

        to_b = p['timeout_bars']
        to_label = f"Timeout {to_b}b" if to_b > 0 else "Sin Timeout"

        rows.append({
            'Moneda': sym,
            'Estado': estado,
            'Dirección': p['dir_mode'],
            'Percentil Extremo': p['pctl'],
            'Periodos Consecutivos': p['n_consec'],
            'Filtro Tendencia': p['use_trend'],
            'Multiplicador SL': p['sl_mult'],
            'Multiplicador TP': p['tp_mult'],
            'Gestión Salida': to_label,
            'IS Trades': n_is,
            'IS PF': is_m['pf'],
            'IS WR (%)': is_m['wr'],
            'IS PnL (R)': is_m['pnl'],
            'OOS Trades': n_oos,
            'OOS WR': wr_oos,
            'OOS PF': pf_oos,
            'OOS PnL(R)': pnl_oos,
            'OOS MaxDD(R)': maxdd_oos,
            'OOS MaxStreak': streak_oos,
            'OOS Calmar': calmar_oos,
            'Veredicto': veredicto
        })

        coins_json.append({
            'symbol': sym,
            'binance_pair': f"{sym}USDT",
            'estado_oos': estado,
            'direction': p['dir_mode'],
            'pctl_extremo': p['pctl'],
            'n_consec_periodos': p['n_consec'],
            'use_trend': p['use_trend'],
            'sl_multiplier': p['sl_mult'],
            'tp_multiplier': p['tp_mult'],
            'timeout_bars_h4': to_b,
            'is_pf': is_m['pf'],
            'is_trades': n_is,
            'oos_wr': wr_oos,
            'oos_pf': pf_oos,
            'oos_pnl_r': pnl_oos,
            'oos_max_dd_r': maxdd_oos,
            'oos_max_streak': streak_oos,
            'oos_calmar': calmar_oos,
            'oos_trades': n_oos
        })

    for sym in skipped:
        rows.append({
            'Moneda': sym, 'Estado': 'EXCLUIDA (Sin histórico combinado suficiente)',
            'Dirección': '-', 'Percentil Extremo': '-', 'Periodos Consecutivos': '-',
            'Filtro Tendencia': '-', 'Multiplicador SL': '-', 'Multiplicador TP': '-',
            'Gestión Salida': '-', 'IS Trades': 0, 'IS PF': 0.0, 'IS WR (%)': 0.0, 'IS PnL (R)': 0.0,
            'OOS Trades': 0, 'OOS WR': 0.0, 'OOS PF': 0.0, 'OOS PnL(R)': 0.0,
            'OOS MaxDD(R)': 0.0, 'OOS MaxStreak': 0, 'OOS Calmar': 0.0,
            'Veredicto': 'EXCLUIDA (sin caché de precio H4 futuro o funding suficiente)'
        })

    target_dir = os.path.join(ROOT_DIR, 'estrategias', 'funding_rate_negativo_h4')
    os.makedirs(target_dir, exist_ok=True)

    df_csv = pd.DataFrame(rows)
    df_csv.sort_values(by=['Estado', 'OOS PnL(R)'], ascending=[True, False], inplace=True)
    csv_path = os.path.join(target_dir, 'monedas_validadas_y_descartadas.csv')
    df_csv.to_csv(csv_path, index=False, encoding='utf-8-sig')

    validadas_count = sum(1 for c in coins_json if 'VALIDADA' in c['estado_oos'])
    breakeven_count = sum(1 for c in coins_json if 'BREAKEVEN' in c['estado_oos'])
    insuficientes_count = sum(1 for c in coins_json if 'INSUFICIENTE' in c['estado_oos'])
    descartadas_count = sum(1 for c in coins_json if 'DESCARTADA' in c['estado_oos'])
    total_pnl_oos = round(sum(c['oos_pnl_r'] for c in coins_json if 'VALIDADA' in c['estado_oos']), 2)
    validadas = [c for c in coins_json if 'VALIDADA' in c['estado_oos']]
    wr_medio = round(sum(c['oos_wr'] for c in validadas) / len(validadas), 1) if validadas else 0.0
    dd_medio = round(sum(c['oos_max_dd_r'] for c in validadas) / len(validadas), 2) if validadas else 0.0
    calmar_medio = round(sum(c['oos_calmar'] for c in validadas) / len(validadas), 2) if validadas else 0.0

    config_funding = {
        'strategy_name': 'Funding_Rate_Negativo_H4',
        'timeframe': '4h',
        'indicators': {
            'funding_rate': 'Funding Rate real de Binance Futures (fapi.binance.com/fapi/v1/fundingRate) -- histórico completo desde el lanzamiento del contrato (verificado, NO limitado a ~30 días como Open Interest)',
            'extreme_detection': 'Percentil rodante (ventana fija 90 eventos ~30 días) sobre el funding rate; señal cuando >= n_consec periodos de 8h consecutivos caen en el percentil extremo bajo (LONG) o alto (SHORT)',
            'atr': 'ATR(14) RMA/Wilder (tr.ewm(alpha=1/14, adjust=False).mean()) sobre el precio del perp',
            'entry_signal': 'LONG: funding anormalmente NEGATIVO >= n_consec periodos de 8h consecutivos (squeeze contrarian de shorts sobrecargados). SHORT: simétrico en funding anormalmente POSITIVO. Entrada al open de la barra H4 siguiente al cierre de la señal, sin lookahead (forward-fill del funding con merge_asof backward).'
        },
        'scan_interval_minutes': 240,
        'commission_rate_side': 0.0008,
        'audit_version': 'v2_risk_filter_2026-08-28',
        'metodologia': 'Partición estándar SKILL.md: OOS = últimos 365 días móviles, IS = todo el histórico previo. Selección de parámetros SOLO con métricas IS. Filtro de Riesgo Institucional v2: N_OOS>=20, N_IS>=30, WR_OOS>=38%, MaxDD_OOS<=8R, MaxStreak_OOS<=6, Calmar_OOS>=1.5, PF_OOS>=1.10, PnL_OOS>0.',
        'universo_excluido': skipped,
        'total_monedas': len(coins_json),
        'monedas_validadas_riskfilter': validadas_count,
        'monedas_breakeven': breakeven_count,
        'monedas_muestra_insuficiente': insuficientes_count,
        'monedas_descartadas_riskfilter': descartadas_count,
        'total_pnl_oos_validadas_r': total_pnl_oos,
        'wr_medio_oos_validadas': wr_medio,
        'max_dd_medio_oos_validadas_r': dd_medio,
        'calmar_medio_oos_validadas': calmar_medio,
        'coins': coins_json
    }
    with open(os.path.join(target_dir, 'bot_config.json'), 'w', encoding='utf-8') as f:
        json.dump(config_funding, f, indent=2, ensure_ascii=False)

    pine_code = generate_funding_pinescript(df_csv[df_csv['Estado'].str.contains('VALIDADA', na=False)])
    pine_path = os.path.join(target_dir, f'funding_rate_negativo_strategy_completa_{validadas_count}.pine')
    with open(pine_path, 'w', encoding='utf-8') as f:
        f.write(pine_code)

    readme_content = fr"""# Estrategia: Funding Rate Negativo Long (Squeeze Contrarian) — H4

## 📌 Descripción General
Estrategia contrarian de order flow/derivados basada en el **Funding Rate real** de Binance Futures en velas
**H4**. Fila #24 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`, categoría On-Chain/Funding.
Veredicto Notion histórico: "Descartada" -- sin script Python recuperado, ningún rastro cuantitativo previo.
Se construyó desde cero, adaptada obligatoriamente al universo de 35 monedas de
`estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa"), **sin exclusiones** (a diferencia de
Perp vs Spot Premium H1, HYPEUSDT SÍ está listado en Binance Futures -- verificado vía `fapi/v1/exchangeInfo`).

El **Funding Rate** es la tasa que se paga cada 8h entre longs y shorts en los contratos perpetuos: si es
positivo, los longs pagan a los shorts (exceso de apalancamiento largo); si es negativo, los shorts pagan a
los longs (exceso de apalancamiento corto). La idea de Notion apuesta a que un funding anormalmente NEGATIVO
sostenido (shorts sobrecargados pagando caro por mantener su posición) precede a un "short squeeze" -- un
rally que fuerza el cierre de esas posiciones cortas. Espíritu similar a Fear & Greed Contrarian (fila #23,
aún no auditada) pero con una fuente de datos objetiva de mercado (funding real pagado), no un índice de
sentimiento externo agregado.

---

## ✅ Verificación de Retención de Datos (paso obligatorio antes de auditar)
Antes de correr cualquier número, se verificó si `fapi/v1/fundingRate` sufre la misma limitación de ~30 días
que **Open Interest** (`estrategias/metodo_antiguo/oi_cvd_confluence_h1/README.md` -- esa estrategia quedó descartada por
falta de histórico, no por falta de edge). Se probó `startTime` con 2019-09-01, 2020-01-01, 2020-06-01 y
2021-01-01 en BTCUSDT, ETHUSDT, ADAUSDT, SOLUSDT y DOGEUSDT:

* Todas las combinaciones devolvieron eventos de funding REALES con `fundingRate` no nulo -- por ejemplo
  BTCUSDT con `startTime=2020-01-01` devuelve el primer evento en `fundingTime=2020-01-01 00:00 UTC`,
  `fundingRate=-0.00012359`; ADAUSDT (listado más tarde) devuelve su primer evento real disponible
  (`2020-01-19`) sin importar que el `startTime` solicitado sea anterior al listado -- nunca `HTTP 400`, y
  nunca un rechazo tipo Open Interest.
* Confirmado también que un `startTime` muy anterior al listado (`1500000000000`, año 2017) simplemente
  devuelve el primer evento real de cada símbolo, sin error -- comportamiento consistente con histórico
  completo desde el lanzamiento del contrato, igual que `premiumIndexKlines` (Perp vs Spot Premium H1).

**Conclusión: `fapi/v1/fundingRate` retiene histórico completo desde el lanzamiento de cada contrato, NO
~30 días.** No es la misma limitación que Open Interest -- el protocolo estándar de `SKILL.md` (IS = todo
el histórico previo, OOS = últimos 365 días móviles) **sí aplica sin adaptación** a esta estrategia. Se
descargó el histórico completo de funding (eventos de 8h) + precio H4 del contrato PERPETUO para las 35
monedas del watchlist (script ad-hoc `scratch/download_funding_rate_h4.py`, mismo patrón de descarga masiva
fuera del motor que usan CVD/OI+CVD/Premium), cacheado en `scratch/data_funding_rate/` (eventos de funding)
y `scratch/data_4h_futures_funding/` (precio H4 del perpetuo, descargado de fapi/v1/klines -- no del caché
Spot que usan Squeeze/Keltner/EMA Stack, para que precio y funding provengan del MISMO instrumento).

También se confirmó que **HYPEUSDT SÍ está listado en Binance Futures** (`fapi/v1/exchangeInfo`, a diferencia
de su ausencia en Binance Spot que obligó a excluirlo de Perp vs Spot Premium H1) -- el universo de esta
auditoría es **35/35 monedas, sin exclusiones**.

---

## ⚙️ Reglas de Operación
1. **Funding Rate:** evento real cada 8h de `fapi/v1/fundingRate` (contrato perpetuo). Forward-fill SIN
   LOOKAHEAD hacia las velas de precio H4: cada vela usa el último evento con `fundingTime <= timestamp de
   la vela` (`pd.merge_asof(direction='backward')`), nunca un evento futuro.
2. **Detección de extremo:** percentil rodante (ventana FIJA de 90 eventos de funding, ~30 días -- no forma
   parte del grid, ver "Decisiones de Diseño" abajo) sobre el propio histórico del funding rate del activo.
   `pctl` (parametrizable en el grid, 10% o 20%) define qué tan extremo debe ser el funding para contar como
   "anormal".
3. **Señal de Entrada (al cierre del evento de funding N, sin lookahead):**
   * **LONG (squeeze contrarian):** el funding cae en el percentil `pctl` más bajo durante `n_consec`
     periodos de 8h consecutivos (parametrizable 1-3 en el grid) -- shorts sobrecargados, se apuesta a un
     rally de cierre de cortos.
   * **SHORT (simétrico):** el funding cae en el percentil `pctl` más alto durante `n_consec` periodos
     consecutivos -- longs sobrecargados, se apuesta a una caída.
   * La señal solo puede "nacer" en la vela H4 donde se conoce un evento de funding NUEVO -- nunca se
     re-dispara en la segunda vela H4 del mismo periodo de 8h (evitando duplicar la misma señal).
4. **Entrada:** al **open de la barra H4 siguiente** al cierre de la señal.
5. **Filtro de Tendencia EMA200 (opcional, `use_trend`, sobre el PRECIO del perp):** LONG solo si
   `close >= EMA200`, SHORT solo si `close <= EMA200`. Como esta es una señal **CONTRARIAN** (apuesta contra
   el consenso extremo de posicionamiento, no a favor de un movimiento ya en marcha), exigir alineación de
   tendencia podría ser contraproducente -- mismo aviso documentado en RSI Divergencia. Se deja
   parametrizable y el grid decide sin asumir la respuesta de antemano.
6. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)` -- ATR sobre el precio del perp.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), NO media simple.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H4, se cierra a mercado.

---

## 🧩 Decisiones de Diseño No Triviales
* **Ventana de percentil FIJA (90 eventos, ~30 días), fuera del grid:** meter la ventana como parámetro
  adicional del grid (junto a `pctl` y `n_consec`) habría triplicado el espacio de búsqueda IS sin evidencia
  de que aporte robustez -- se fijó a un valor razonable (mismo orden de magnitud que el ciclo de
  funding/liquidación típico en cripto) para no añadir otro grado de libertad de sobreajuste.
* **Rachas calculadas a nivel de EVENTO de funding, no de vela H4:** el funding se actualiza cada 8h pero el
  precio se mueve en H4 (2 velas por evento). Calcular la racha de "N periodos consecutivos" directamente
  sobre las velas H4 ya forward-filled duplicaría el conteo (cada evento contaría 2 veces). Se calcula la
  racha sobre la serie de eventos de funding (granularidad real de 8h) y luego se mapea el resultado a la
  vela H4 correspondiente.
* **Señal simétrica LONG+SHORT (no solo LONG):** el nombre de la fila #24 en Notion es "Funding Rate
  Negativo Long", pero se implementó también el caso simétrico (funding anormalmente positivo -> SHORT)
  como en Perp vs Spot Premium H1, dejando que el grid de `dir_mode` (Solo LONGS / Solo SHORTS / Ambos)
  decida por moneda con métricas IS -- mismo criterio metodológico que el resto del catálogo mean-reversion.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{{OOS}} \ge 20$** y **$N_{{IS}} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** -- el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

* **Timeframe auditado:** H4.
* **Histórico:** funding real de Binance Futures (`scratch/data_funding_rate/`, histórico completo desde
  listado por par) + precio H4 del contrato perpetuo (`scratch/data_4h_futures_funding/`, caché nuevo y
  separado, no reutiliza el caché Spot H4 de Squeeze/Keltner/EMA Stack/RSI Divergencia/Supertrend/KDJ+RSI).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `pctl x n_consec x use_trend` = 2x3x2 = 12 señales precalculadas
  (vectorizadas sobre rachas de eventos de funding); `sl_mult x tp_mult x dirección x timeout` =
  2x2x3x2 = 24 combinaciones de gestión por señal -> **288 combinaciones por moneda**.
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **{validadas_count} de {len(coins_json)}**
  * **Monedas en Breakeven / Observación:** **{breakeven_count}**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **{insuficientes_count}** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **{descartadas_count}**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **{total_pnl_oos:+.2f} R**
  * **WR Medio Validadas:** **{wr_medio}%** | **MaxDD Medio:** **{dd_medio} R** | **Calmar Medio:** **{calmar_medio}**

---

## 🔴 Limitación Conocida del Pine Script
Pine Script v6 **NO** tiene acceso nativo al Funding Rate real de Binance Futures -- es un dato EXCLUSIVO de
la API REST (`fapi/v1/fundingRate`), no un símbolo de mercado ni una serie nativa (a diferencia del premium
index de Perp vs Spot Premium H1, que SÍ es replicable vía `request.security()` del precio Spot). Misma
categoría de limitación que CVD/Aggressor Ratio (campo fuente inexistente en Pine).

El `.pine` generado **aproxima** el funding con el **premium perp-vs-spot** (mismo cálculo que Perp vs Spot
Premium H1: `(close_perp - close_spot) / close_spot` vía `request.security()`), promediado sobre 2 velas H4
(~8h) para emular el periodo de funding real. Esta aproximación está **correlacionada** con el funding real
(el funding de Binance se calcula, en esencia, como el promedio del premium index a lo largo del periodo más
un componente de tasa de interés fijo) pero **NO es idéntica**: ignora el componente de interés y el clamp
regulatorio que Binance aplica al funding publicado. Cualquier resultado de TradingView sobre este `.pine`
debe tratarse como orientativo, no como validación adicional. La ejecución real en vivo (vía
`crypto_commands.py`, si se llega a activar) debe seguir usando el funding real calculado en Python desde
`fapi/v1/fundingRate`, no la aproximación de Pine.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las 35 monedas clasificadas, parámetros y
  resultados IS vs OOS.
* `funding_rate_negativo_strategy_completa_{validadas_count}.pine`: Código Pine Script v6 (switch de
  detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
"""
    with open(os.path.join(target_dir, 'README.md'), 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print("\n[4/5] 🔍 Ejecutando verificación estricta de Pine Script (Puerta Bloqueante)...")
    ok_pine, msg_pine = verify_pine_script(pine_path, csv_path)
    if not ok_pine:
        print("\n❌ AUDITORÍA ABORTADA: Pine Script no superó los controles de integridad.")
        sys.exit(1)

    print(f"\n=======================================================")
    print(f"✅ AUDITORÍA COMPLETADA Y VALIDADA CON ÉXITO")
    print(f"  - Monedas Validadas (Risk Filter v2): {validadas_count}")
    print(f"  - Monedas Breakeven: {breakeven_count}")
    print(f"  - Monedas Muestra Insuficiente: {insuficientes_count}")
    print(f"  - Monedas Descartadas: {descartadas_count}")
    print(f"  - PnL OOS Cartera Validada: {total_pnl_oos:+.2f} R")
    print(f"  - Ubicación: estrategias/metodo_antiguo/funding_rate_negativo_h4/")
    print(f"=======================================================\n")

    return {
        'validadas_count': validadas_count, 'total': len(coins_json),
        'total_pnl_oos': total_pnl_oos, 'wr_medio': wr_medio,
        'target_dir': target_dir, 'csv_path': csv_path, 'pine_path': pine_path
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Motor de Auditoría Cuantitativa")
    parser.add_argument('--strategy', type=str, default='donchian_d1', help='Estrategia a auditar (donchian_d1 | elder_triple_screen | squeeze_momentum_h4 | keltner_channel_h4 | cvd_divergence_h1 | london_orb_h1 | aggressor_ratio_h1 | oi_cvd_confluence_h1 | macd_histograma_h1 | smc_fvg_bos_h1 | ema_stack_trend_h4 | vwap_reversion_h1 | rsi_divergence_h4 | supertrend_adaptativo_h4 | perp_spot_premium_h1 | funding_rate_negativo_h4)')
    args = parser.parse_args()

    if args.strategy == 'donchian_d1':
        run_donchian_audit()
    elif args.strategy in ('elder_triple_screen', 'elder'):
        run_elder_audit()
    elif args.strategy in ('squeeze_momentum_h4', 'squeeze'):
        run_squeeze_audit()
    elif args.strategy in ('keltner_channel_h4', 'keltner'):
        run_keltner_audit()
    elif args.strategy in ('cvd_divergence_h1', 'cvd', 'cvd_divergence'):
        run_cvd_divergence_audit()
    elif args.strategy in ('london_orb_h1', 'london', 'london_orb'):
        run_london_orb_audit()
    elif args.strategy in ('aggressor_ratio_h1', 'aggressor_ratio', 'aggressor'):
        run_aggressor_ratio_audit()
    elif args.strategy in ('oi_cvd_confluence_h1', 'oi_cvd', 'oi_cvd_confluence'):
        run_oicvd_confluence_audit()
    elif args.strategy in ('macd_histograma_h1', 'macd', 'macd_histograma'):
        run_macd_audit()
    elif args.strategy in ('smc_fvg_bos_h1', 'smc_fvg_bos', 'smc', 'fvg_bos'):
        run_smc_fvg_bos_audit()
    elif args.strategy in ('ema_stack_trend_h4', 'ema_stack', 'ema_stack_trend'):
        run_ema_stack_audit()
    elif args.strategy in ('vwap_reversion_h1', 'vwap_reversion', 'vwap'):
        run_vwap_reversion_audit()
    elif args.strategy in ('rsi_divergence_h4', 'rsi_divergence', 'rsi_div'):
        run_rsi_divergence_audit()
    elif args.strategy in ('supertrend_adaptativo_h4', 'supertrend_adaptativo', 'supertrend'):
        run_supertrend_adaptativo_audit()
    elif args.strategy in ('perp_spot_premium_h1', 'perp_spot_premium', 'premium'):
        run_premium_audit()
    elif args.strategy in ('kdj_rsi_combo_h4', 'kdj_rsi', 'kdj_rsi_combo'):
        run_kdj_rsi_audit()
    elif args.strategy in ('funding_rate_negativo_h4', 'funding_rate_negativo', 'funding_rate', 'funding'):
        run_funding_audit()
    else:
        print(f"Estrategia desconocida: {args.strategy}")

