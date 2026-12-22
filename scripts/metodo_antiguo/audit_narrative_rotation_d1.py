#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor de Auditoría Cuantitativa — #19: Narrative Rotation — Sector Momentum Cripto (D1)
Rotación de narrativa/sector usando el campo `tipo` de watchlist_maestro.json (L1, DeFi, L2, Gaming, AI,
etc.) como proxy de sector -- sin depender de datos de narrativa externos. Momentum de sector = media del
ROC(20) D1 de sus miembros. LONG en una moneda cuando su sector entra al Top-3 de momentum (mejora de rank)
Y la moneda tiene momentum propio positivo (líder del sector en rotación).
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
OUTPUT_DIR = ROOT / 'estrategias' / 'metodo_antiguo/narrative_rotation_d1'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

WATCHLIST_PATH = ROOT / 'estrategias' / 'watchlist_maestro.json'
with open(WATCHLIST_PATH, 'r', encoding='utf-8') as f:
    WATCHLIST = json.load(f)

ASSETS = WATCHLIST.get('activos', [])
SECTOR_OF = {a['symbol']: a.get('tipo', 'Otro') for a in ASSETS}
COINS = list(SECTOR_OF.keys())

ROC_WINDOW = 20
TOP_N_SECTORS = 3
SL_MULT = 1.5
TP_MULT = 3.0
MAX_BARS = 15


def load_data_d1(symbol):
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

    df_d1 = df.resample('1D').agg({'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last'}).dropna()
    return df_d1


def main():
    print("=" * 80)
    print("AUDITORIA CUANTITATIVA INSTITUCIONAL v2.1: #19 Narrative Rotation - Sector Momentum (D1)")
    print("=" * 80)

    raw = {}
    for sym in COINS:
        d = load_data_d1(sym)
        if d is not None:
            raw[sym] = d['close']

    close_panel = pd.DataFrame(raw).dropna(how='all')
    close_panel = close_panel.ffill()
    roc_panel = close_panel.pct_change(ROC_WINDOW) * 100.0

    sectors = {}
    for sym, sec in SECTOR_OF.items():
        if sym in roc_panel.columns:
            sectors.setdefault(sec, []).append(sym)
    sectors = {s: v for s, v in sectors.items() if len(v) >= 2}

    sector_momentum = pd.DataFrame({sec: roc_panel[cols].mean(axis=1) for sec, cols in sectors.items()})
    sector_rank = sector_momentum.rank(axis=1, ascending=False, method='min')

    atr_panels = {}
    for sym in raw:
        d = load_data_d1(sym)
        c1 = d['close'].shift(1)
        tr = pd.concat([d['high'] - d['low'], (d['high'] - c1).abs(), (d['low'] - c1).abs()], axis=1).max(axis=1)
        atr_panels[sym] = tr.rolling(14).mean()

    results = []
    for sym in COINS:
        sec = SECTOR_OF.get(sym)
        if sec not in sectors or sym not in close_panel.columns:
            continue

        close = close_panel[sym]
        atr = atr_panels[sym].reindex(close.index)
        rank_today = sector_rank[sec]
        rank_prev = sector_rank[sec].shift(1)
        own_roc = roc_panel[sym]

        rotate_in = (rank_prev > TOP_N_SECTORS) & (rank_today <= TOP_N_SECTORS)
        long_sig = rotate_in & (own_roc > 0)

        idx = close.index
        n = len(idx)
        close_v = close.to_numpy()
        high_v = load_data_d1(sym)['high'].reindex(idx).to_numpy()
        low_v = load_data_d1(sym)['low'].reindex(idx).to_numpy()
        atr_v = atr.to_numpy()
        sig_v = long_sig.reindex(idx).fillna(False).to_numpy()

        def simulate(mask_slice):
            trades = []
            in_trade = False
            entry_p = entry_idx = sl_p = tp_p = 0.0
            for i in range(1, len(mask_slice)):
                if in_trade:
                    bars_held = i - entry_idx
                    hi, lo = high_v[i], low_v[i]
                    if pd.isna(hi) or pd.isna(lo):
                        continue
                    if hi >= tp_p:
                        trades.append({'pnl_r': TP_MULT / SL_MULT})
                        in_trade = False
                    elif lo <= sl_p:
                        trades.append({'pnl_r': -1.0})
                        in_trade = False
                    elif bars_held >= MAX_BARS:
                        cur_atr = atr_v[entry_idx]
                        diff = close_v[i] - entry_p
                        pnl_r = diff / (SL_MULT * cur_atr + 1e-9) if not pd.isna(cur_atr) else 0.0
                        trades.append({'pnl_r': pnl_r})
                        in_trade = False
                if not in_trade and mask_slice[i - 1]:
                    cur_atr = atr_v[i - 1]
                    if pd.isna(cur_atr) or cur_atr <= 0:
                        continue
                    entry_p = close_v[i]
                    risk_amt = SL_MULT * cur_atr
                    if 0 < risk_amt <= (entry_p * 0.25):
                        sl_p = entry_p - risk_amt
                        tp_p = entry_p + (TP_MULT * cur_atr)
                        in_trade = True
                        entry_idx = i
            return pd.DataFrame(trades)

        split_date = idx.max() - timedelta(days=365)
        train_mask = sig_v & (idx < split_date)
        test_mask = sig_v & (idx >= split_date)

        is_trades = simulate(train_mask)
        oos_trades = simulate(test_mask)

        def compute_metrics(trades_df):
            if trades_df.empty:
                return {'n': 0, 'wr': 0.0, 'pf': 0.0, 'pnl': 0.0, 'maxdd': 0.0, 'streak': 0, 'calmar': 0.0}
            n2 = len(trades_df)
            pnl_series = trades_df['pnl_r']
            wins = pnl_series[pnl_series > 0]
            losses = pnl_series[pnl_series < 0].abs()
            wr = (len(wins) / n2) * 100.0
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
            return {'n': n2, 'wr': round(wr, 2), 'pf': round(pf, 2), 'pnl': round(pnl, 2),
                    'maxdd': round(maxdd, 2), 'streak': max_streak, 'calmar': round(calmar, 2)}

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

        print(f"  • {sym:<7} ({sec:<10}) | IS PF={m_is['pf']:<5} (N={m_is['n']}) | OOS PF={m_oos['pf']:<5} WR={m_oos['wr']}% Calmar={m_oos['calmar']} MaxDD={m_oos['maxdd']}R | {veredicto}")

        results.append({
            'Moneda': sym, 'Sector': sec, 'Estado': estado, 'Direccion': 'Solo LONGS',
            'Config': f'Sector={sec} rota a Top{TOP_N_SECTORS} + ROC{ROC_WINDOW} propio > 0',
            'SL Multiplier': SL_MULT, 'TP Multiplier': TP_MULT, 'Timeout': f'{MAX_BARS} barras D1',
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
        "strategy_name": "Narrative_Rotation_Sector_Momentum_D1",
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
    readme_content = f"""# #19: Narrative Rotation — Sector Momentum Cripto (D1)

## Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Cross-Asset
- **Timeframe:** D1
- **Adaptación de diseño:** sin fuente de datos de narrativa/sentimiento sectorial externa disponible, se usa el campo `tipo` de `watchlist_maestro.json` (L1, DeFi, L2, Gaming, AI, etc.) como proxy de sector. Momentum de sector = media del ROC({ROC_WINDOW}) D1 de sus miembros (sectores con >=2 monedas). LONG cuando el sector de una moneda entra al Top-{TOP_N_SECTORS} de momentum (mejora de ranking) y la moneda tiene momentum propio positivo.
- **Pares Validados (Double Gate):** `{len(val_pairs)}/{total}` ({', '.join(val_pairs) if val_pairs else 'Ninguno'})

---

## Tabla de Resultados Detallada

{df_to_md(df_out)}
"""
    (OUTPUT_DIR / 'README.md').write_text(readme_content, encoding='utf-8')

    pine_code = """//@version=6
// Narrative Rotation requiere ranking cross-sectional de todo el watchlist (request.security en bucle
// sobre ~35 símbolos) -- no representable en un único script de estrategia standalone de un símbolo.
// Ver script de auditoría Python para la lógica exacta (panel de ROC por sector + ranking diario).
indicator("Narrative Rotation Sector Momentum (D1) - Referencia", overlay=false)
plot(0)
"""
    (OUTPUT_DIR / 'narrative_rotation_strategy_completa_0.pine').write_text(pine_code, encoding='utf-8')
    print("\nAuditoría de #19 completada.")


if __name__ == '__main__':
    main()
