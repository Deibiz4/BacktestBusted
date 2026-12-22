#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor de Auditoría Cuantitativa — #20: Cash & Carry Arbitrage (Basis Trade) (D1)
Estrategia de rendimiento delta-neutral (no direccional): usando el índice de prima perp-spot cacheado
(`scratch/data_1h_futures_premium`), se abre una posición sintética short-perp/long-spot cuando la prima
media rodante supera un umbral, capturando la convergencia de la base hacia cero durante el periodo de
mantenimiento. El PnL es el nivel de base capturado (no direccional en precio), normalizado a R usando el
umbral de entrada como unidad de riesgo (coste de ejecución/divergencia de base).
Aplica el Filtro de Riesgo Institucional v2.1 (Double Gate IS/OOS):
  - IS PF >= 1.05, IS Trades >= 30, IS PnL > 0
  - OOS Calmar >= 1.50, OOS PF >= 1.10, OOS WR >= 38%, OOS MaxDD <= 8.0R, OOS MaxStreak <= 6, OOS Trades >= 20
"""
import sys
import json
from pathlib import Path
from datetime import timedelta
import pandas as pd
import numpy as np

if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).resolve().parent.parent.parent
OUTPUT_DIR = ROOT / 'estrategias' / 'metodo_antiguo/cash_carry_basis_d1'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
PREMIUM_DIR = ROOT / 'scratch' / 'data_1h_futures_premium'

WATCHLIST_PATH = ROOT / 'estrategias' / 'watchlist_maestro.json'
with open(WATCHLIST_PATH, 'r', encoding='utf-8') as f:
    WATCHLIST = json.load(f)

COINS = [a['symbol'] for a in WATCHLIST.get('activos', [])]
if not COINS:
    COINS = ['BTC', 'ETH', 'SOL', 'BNB', 'XRP', 'ADA', 'DOGE', 'AVAX', 'LINK', 'SUI']

ENTRY_WINDOW = 3
BASIS_THRESHOLD = 0.0008
HOLD_DAYS = 5
EXEC_COST = 0.0016
RISK_UNIT = BASIS_THRESHOLD


def load_premium_d1(symbol):
    p = PREMIUM_DIR / f"{symbol.upper()}USDT_1h_premium.csv"
    if not p.exists():
        return None
    df = pd.read_csv(p)
    if 'timestamp' not in df.columns:
        return None
    df['dt'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
    df['premium_close'] = pd.to_numeric(df['premium_close'], errors='coerce')
    df = df.dropna(subset=['premium_close']).set_index('dt').sort_index()
    if len(df) < 500:
        return None
    d1 = df['premium_close'].resample('1D').mean().dropna()
    return d1


def simulate(basis_d1):
    roll_basis = basis_d1.rolling(ENTRY_WINDOW).mean()
    idx = basis_d1.index
    n = len(idx)
    trades = []
    in_trade = False
    entry_idx = 0

    for i in range(n):
        if in_trade:
            days_held = i - entry_idx
            if days_held >= HOLD_DAYS:
                capture = roll_basis.iloc[entry_idx]
                pnl_frac = capture - EXEC_COST
                pnl_r = pnl_frac / RISK_UNIT
                trades.append({'pnl_r': pnl_r, 'dt': idx[i]})
                in_trade = False

        if not in_trade:
            rb = roll_basis.iloc[i]
            if pd.isna(rb):
                continue
            if rb > BASIS_THRESHOLD:
                in_trade = True
                entry_idx = i

    return pd.DataFrame(trades)


def compute_metrics(trades_df):
    if trades_df.empty:
        return {'n': 0, 'wr': 0.0, 'pf': 0.0, 'pnl': 0.0, 'maxdd': 0.0, 'streak': 0, 'calmar': 0.0}
    n = len(trades_df)
    pnl_series = trades_df['pnl_r']
    wins = pnl_series[pnl_series > 0]
    losses = pnl_series[pnl_series < 0].abs()
    wr = (len(wins) / n) * 100.0
    gross_win = wins.sum()
    gross_loss = losses.sum()
    pf = (gross_win / (gross_loss + 1e-9)) if gross_loss > 0 else (99.0 if gross_win > 0 else 0.0)
    pnl = pnl_series.sum()
    cum = pnl_series.cumsum()
    peak = cum.cummax()
    dd = peak - cum
    maxdd = dd.max() if not dd.empty else 0.0
    streak = max_streak = 0
    for p in pnl_series:
        if p <= 0:
            streak += 1
            max_streak = max(max_streak, streak)
        else:
            streak = 0
    calmar = (pnl / maxdd) if maxdd > 0 else (pnl if pnl > 0 else 0.0)
    return {'n': n, 'wr': round(wr, 2), 'pf': round(pf, 2), 'pnl': round(pnl, 2),
            'maxdd': round(maxdd, 2), 'streak': max_streak, 'calmar': round(calmar, 2)}


def main():
    print("=" * 80)
    print("AUDITORIA CUANTITATIVA INSTITUCIONAL v2.1: #20 Cash & Carry Arbitrage (Basis Trade) (D1)")
    print("=" * 80)

    results = []
    for sym in COINS:
        basis_d1 = load_premium_d1(sym)
        if basis_d1 is None or len(basis_d1) < 200:
            continue

        split_date = basis_d1.index.max() - timedelta(days=365)
        train = basis_d1[basis_d1.index < split_date]
        test = basis_d1[basis_d1.index >= (split_date - timedelta(days=ENTRY_WINDOW))]

        is_trades = simulate(train)
        oos_trades = simulate(test)
        m_is = compute_metrics(is_trades)
        m_oos = compute_metrics(oos_trades)

        pass_is = (m_is['n'] >= 30 and m_is['pf'] >= 1.05 and m_is['pnl'] > 0)
        pass_oos = (m_oos['n'] >= 20 and m_oos['wr'] >= 38.0 and m_oos['maxdd'] <= 8.0 and m_oos['streak'] <= 6
                    and m_oos['calmar'] >= 1.50 and m_oos['pf'] >= 1.10 and m_oos['pnl'] > 0)

        if pass_is and pass_oos:
            estado = "VALIDADA (Robusta — Risk Filter v2.1)"
            veredicto = "PASADO (Robusta)"
        elif m_oos['n'] < 20 or m_is['n'] < 30:
            estado = "MUESTRA INSUFICIENTE (Sin Confianza)"
            veredicto = "SIN CONFIANZA (N Bajo)"
        elif not pass_is:
            estado = "DESCARTADA (Falso Positivo IS / Sobreajuste Inverso)"
            veredicto = "FALLO (IS Deficitario)"
        elif m_oos['maxdd'] > 8.0:
            estado = "DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R)"
            veredicto = "FALLO (MaxDD > 8R)"
        elif m_oos['streak'] > 6:
            estado = "DESCARTADA (Racha de Pérdidas > 6)"
            veredicto = "FALLO (MaxStreak > 6)"
        elif m_oos['wr'] < 38.0:
            estado = "DESCARTADA (Win Rate Bajo < 38%)"
            veredicto = "FALLO (WR < 38%)"
        elif m_oos['calmar'] < 1.50 or m_oos['pf'] < 1.10:
            estado = "BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)"
            veredicto = "BREAKEVEN (Calmar Bajo)"
        else:
            estado = "DESCARTADA (Pérdida en Ciego / Alto Riesgo)"
            veredicto = "FALLO (Pérdida OOS)"

        print(f"  • {sym:<7} | IS PF={m_is['pf']:<5} (N={m_is['n']}) | OOS PF={m_oos['pf']:<5} WR={m_oos['wr']}% Calmar={m_oos['calmar']} MaxDD={m_oos['maxdd']}R | {veredicto}")

        results.append({
            'Moneda': sym, 'Estado': estado, 'Direccion': 'Delta-Neutral (Short Perp / Long Spot sintético)',
            'Config': f'Basis rolling {ENTRY_WINDOW}d > {BASIS_THRESHOLD}, hold {HOLD_DAYS}d, coste {EXEC_COST}',
            'IS Trades': m_is['n'], 'IS WR (%)': m_is['wr'], 'IS PF': m_is['pf'], 'IS PnL (R)': m_is['pnl'],
            'IS MaxDD (R)': m_is['maxdd'], 'IS MaxStreak': m_is['streak'], 'IS Calmar': m_is['calmar'],
            'OOS Trades': m_oos['n'], 'OOS WR (%)': m_oos['wr'], 'OOS PF': m_oos['pf'], 'OOS PnL(R)': m_oos['pnl'],
            'OOS MaxDD(R)': m_oos['maxdd'], 'OOS MaxStreak': m_oos['streak'], 'OOS Calmar': m_oos['calmar'],
            'Veredicto': veredicto
        })

    df_out = pd.DataFrame(results)
    csv_out = OUTPUT_DIR / 'monedas_validadas_y_descartadas.csv'
    df_out.to_csv(csv_out, index=False, encoding='utf-8')

    val_pairs = df_out[df_out['Veredicto'] == 'PASADO (Robusta)']['Moneda'].tolist() if not df_out.empty else []

    cfg = {
        "strategy_name": "Cash_Carry_Basis_D1",
        "timeframe": "1d",
        "status": "ACTIVE" if len(val_pairs) > 0 else "DISABLED",
        "audit_version": "v2_1_double_gate",
        "coins": val_pairs
    }
    with open(OUTPUT_DIR / 'bot_config.json', 'w', encoding='utf-8') as f:
        json.dump(cfg, f, indent=2)

    def df_to_md(df):
        headers = list(df.columns)
        lines = ['| ' + ' | '.join(headers) + ' |', '| ' + ' | '.join(['---'] * len(headers)) + ' |']
        for _, row in df.iterrows():
            lines.append('| ' + ' | '.join(str(val) for val in row.values) + ' |')
        return '\n'.join(lines)

    total = len(df_out)
    n_data = sum(1 for sym in COINS if load_premium_d1(sym) is not None)
    readme_content = f"""# #20: Cash & Carry Arbitrage (Basis Trade) (D1)

## Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Estadístico / Quant
- **Timeframe:** D1
- **Lógica:** estrategia de rendimiento delta-neutral (sin riesgo direccional de precio) usando el índice de prima perp-spot cacheado. Posición sintética short-perp/long-spot cuando la prima media rodante ({ENTRY_WINDOW} días) supera {BASIS_THRESHOLD}, mantenida {HOLD_DAYS} días, capturando la convergencia de la base. PnL = base capturada - coste de ejecución ({EXEC_COST}), normalizado a R con el umbral de entrada como unidad de riesgo.
- **Cobertura de datos:** {n_data}/{len(COINS)} monedas del watchlist tienen índice de prima cacheado (`scratch/data_1h_futures_premium`); el resto quedó fuera por falta de histórico.
- **Pares Validados (Double Gate):** `{len(val_pairs)}/{total}` ({', '.join(val_pairs) if val_pairs else 'Ninguno'})

---

## Tabla de Resultados Detallada

{df_to_md(df_out)}
"""
    (OUTPUT_DIR / 'README.md').write_text(readme_content, encoding='utf-8')

    pine_code = """//@version=6
// Cash & Carry / Basis Trade es una posicion delta-neutral (short perp + long spot sintetico) sin
// direccion de precio -- no representable como estrategia de un unico simbolo en Pine Script standalone.
// Ver script de auditoria Python para la logica exacta (indice de prima perp-spot + captura de base).
indicator("Cash and Carry Basis Trade (D1) - Referencia", overlay=false)
plot(0)
"""
    (OUTPUT_DIR / 'cash_carry_basis_strategy_completa_0.pine').write_text(pine_code, encoding='utf-8')
    print("\nAuditoría de #20 completada.")


if __name__ == '__main__':
    main()
