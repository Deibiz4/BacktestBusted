#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor de Auditoría Cuantitativa — #84: Pairs Trading Estadístico (H1)
Adaptación obligatoria a cripto (par original EUR/GBP no disponible en el universo del bot): cointegración
estadística vía hedge ratio OLS rodante + z-score del spread sobre pares de altcoins correlacionados del
watchlist. Distinta de #36 (ratio directo A/B, ya descartada) y #39 (cointegración BTC/ETH, ya descartada)
por usar hedge ratio dinámico (beta rodante) en vez de ratio fijo o precio bruto.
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
OUTPUT_DIR = ROOT / 'estrategias' / 'metodo_antiguo/pairs_trading_h1'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

PAIRS = [
    ('ETH', 'BTC'), ('SOL', 'BNB'), ('LINK', 'UNI'), ('AVAX', 'DOT'),
    ('ADA', 'XRP'), ('ATOM', 'DOT'), ('AAVE', 'SNX'), ('MANA', 'SAND'),
    ('NEAR', 'SOL'), ('OP', 'ARB'), ('LTC', 'BCH'), ('ALGO', 'HBAR'),
]

BETA_WINDOW = 240
Z_WINDOW = 240
Z_ENTRY = 2.0
SL_MULT = 1.5
TP_MULT = 2.0
MAX_BARS = 30


def load_data_h1(symbol):
    cache_dirs = [ROOT / 'scratch' / 'data_1h', ROOT / 'scratch' / 'data_1h_futures_cvd', ROOT / 'scratch']
    file_path = None
    for c_dir in cache_dirs:
        if not c_dir.exists():
            continue
        for name in (f"{symbol.upper()}USDT_1h.csv", f"{symbol.upper()}USDT_1h_cvd.csv", f"{symbol.lower()}_1h.csv"):
            p = c_dir / name
            if p.exists():
                file_path = p
                break
        if file_path:
            break
    if not file_path:
        return None

    df = pd.read_csv(file_path)
    if 'timestamp' in df.columns:
        df['dt'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
    elif 'open_time' in df.columns:
        df['dt'] = pd.to_datetime(df['open_time'], utc=True)
    elif 'time' in df.columns:
        df['dt'] = pd.to_datetime(df['time'], utc=True)
    else:
        df['dt'] = pd.to_datetime(df.iloc[:, 0], utc=True)

    for c in ('open', 'high', 'low', 'close'):
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce')

    df = df.dropna(subset=['open', 'high', 'low', 'close']).set_index('dt').sort_index()
    if len(df) < 500:
        return None
    return df[['close']].rename(columns={'close': symbol})


def build_pair_df(sym_a, sym_b):
    da = load_data_h1(sym_a)
    db = load_data_h1(sym_b)
    if da is None or db is None:
        return None
    merged = da.join(db, how='inner').dropna()
    if len(merged) < 800:
        return None
    return merged


def calc_indicators(df, sym_a, sym_b):
    df = df.copy()
    cov = df[sym_a].rolling(BETA_WINDOW).cov(df[sym_b])
    var_b = df[sym_b].rolling(BETA_WINDOW).var()
    beta = cov / (var_b + 1e-12)
    spread = df[sym_a] - beta * df[sym_b]
    spread_mean = spread.rolling(Z_WINDOW).mean()
    spread_std = spread.rolling(Z_WINDOW).std()
    df['spread'] = spread
    df['zscore'] = (spread - spread_mean) / (spread_std + 1e-9)

    # ATR del spread para dimensionar SL/TP en unidades del spread
    spread_diff = spread.diff().abs()
    df['spread_atr'] = spread_diff.rolling(14).mean()
    return df


def simulate(df, sym_a, sym_b):
    df = calc_indicators(df, sym_a, sym_b)
    trades = []
    in_trade = False
    direction = None
    entry_spread = entry_idx = sl_dist = tp_dist = 0.0

    for i in range(len(df)):
        row = df.iloc[i]
        z = row['zscore']
        spread = row['spread']
        atr_s = row['spread_atr']

        if in_trade:
            bars_held = i - entry_idx
            diff = (spread - entry_spread) if direction == 'LONG' else (entry_spread - spread)
            hit_tp = diff >= tp_dist
            hit_sl = diff <= -sl_dist

            if hit_tp:
                trades.append({'pnl_r': TP_MULT / SL_MULT})
                in_trade = False
            elif hit_sl:
                trades.append({'pnl_r': -1.0})
                in_trade = False
            elif bars_held >= MAX_BARS:
                pnl_r = diff / (sl_dist + 1e-9)
                trades.append({'pnl_r': pnl_r})
                in_trade = False

        if not in_trade:
            if pd.isna(z) or pd.isna(atr_s) or atr_s <= 0:
                continue

            long_sig = z <= -Z_ENTRY
            short_sig = z >= Z_ENTRY

            if long_sig or short_sig:
                direction = 'LONG' if long_sig else 'SHORT'
                entry_spread = spread
                entry_idx = i
                sl_dist = SL_MULT * atr_s
                tp_dist = TP_MULT * atr_s
                if sl_dist <= 0:
                    continue
                in_trade = True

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
    print("AUDITORIA CUANTITATIVA INSTITUCIONAL v2.1: #84 Pairs Trading Estadistico (H1)")
    print("=" * 80)

    results = []
    for sym_a, sym_b in PAIRS:
        pair_df = build_pair_df(sym_a, sym_b)
        pair_name = f"{sym_a}/{sym_b}"
        if pair_df is None:
            continue

        split_date = pair_df.index.max() - timedelta(days=365)
        train = pair_df[pair_df.index < split_date].copy()
        test = pair_df[pair_df.index >= (split_date - timedelta(hours=BETA_WINDOW))].copy()

        is_trades = simulate(train, sym_a, sym_b)
        oos_trades = simulate(test, sym_a, sym_b)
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

        print(f"  • {pair_name:<12} | IS PF={m_is['pf']:<5} (N={m_is['n']}) | OOS PF={m_oos['pf']:<5} WR={m_oos['wr']}% Calmar={m_oos['calmar']} MaxDD={m_oos['maxdd']}R | {veredicto}")

        results.append({
            'Par': pair_name, 'Estado': estado, 'Direccion': 'Ambos (Spread Long/Short)', 'Timeframe': '1H',
            'Config': f'Hedge ratio OLS rodante {BETA_WINDOW}b, z-score {Z_WINDOW}b, entrada |z|>={Z_ENTRY}',
            'SL Multiplier': SL_MULT, 'TP Multiplier': TP_MULT, 'Timeout': f'{MAX_BARS} barras H1',
            'IS Trades': m_is['n'], 'IS WR (%)': m_is['wr'], 'IS PF': m_is['pf'], 'IS PnL (R)': m_is['pnl'],
            'IS MaxDD (R)': m_is['maxdd'], 'IS MaxStreak': m_is['streak'], 'IS Calmar': m_is['calmar'],
            'OOS Trades': m_oos['n'], 'OOS WR (%)': m_oos['wr'], 'OOS PF': m_oos['pf'], 'OOS PnL(R)': m_oos['pnl'],
            'OOS MaxDD(R)': m_oos['maxdd'], 'OOS MaxStreak': m_oos['streak'], 'OOS Calmar': m_oos['calmar'],
            'Veredicto': veredicto
        })

    df_out = pd.DataFrame(results)
    csv_out = OUTPUT_DIR / 'monedas_validadas_y_descartadas.csv'
    df_out.to_csv(csv_out, index=False, encoding='utf-8')

    val_pairs = df_out[df_out['Veredicto'] == 'PASADO (Robusta)']['Par'].tolist() if not df_out.empty else []

    cfg = {
        "strategy_name": "Pairs_Trading_H1",
        "timeframe": "1h",
        "status": "ACTIVE" if len(val_pairs) > 0 else "DISABLED",
        "audit_version": "v2_1_double_gate",
        "pairs": val_pairs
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
    readme_content = f"""# #84: Pairs Trading Estadístico (H1)

## Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Estadístico / Quant
- **Timeframe:** H1
- **Adaptación forzosa:** el par original de Notion (EUR/GBP) no está disponible en el universo del bot (solo cripto). Se prueba la misma lógica de pairs trading estadístico -- hedge ratio OLS rodante ({BETA_WINDOW} barras) + z-score del spread ({Z_WINDOW} barras), entrada en |z| >= {Z_ENTRY} -- sobre {len(PAIRS)} pares de altcoins correlacionados del watchlist. Distinta de #36 (ratio directo A/B) y #39 (cointegración BTC/ETH, precio bruto) por usar beta dinámico.
- **Pares Validados (Double Gate):** `{len(val_pairs)}/{total}` ({', '.join(val_pairs) if val_pairs else 'Ninguno'})

---

## Tabla de Resultados Detallada

{df_to_md(df_out)}
"""
    (OUTPUT_DIR / 'README.md').write_text(readme_content, encoding='utf-8')

    pine_code = """//@version=6
// Pairs Trading requiere dos símbolos simultáneos (request.security) -- no representable en un único
// script de estrategia standalone. Ver script de auditoría Python para la lógica exacta (hedge ratio OLS
// rodante + z-score del spread).
indicator("Pairs Trading Estadistico (H1) - Referencia", overlay=false)
plot(0)
"""
    (OUTPUT_DIR / 'pairs_trading_strategy_completa_0.pine').write_text(pine_code, encoding='utf-8')
    print("\nAuditoría de #84 completada.")


if __name__ == '__main__':
    main()
