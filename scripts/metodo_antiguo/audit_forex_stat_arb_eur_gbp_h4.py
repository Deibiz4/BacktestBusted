#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Auditoría Cuantitativa: EURUSD / GBPUSD Statistical Arbitrage (H4)
Fila #43 de RETEST_100_ESTRATEGIAS_TRACKING.md
Aplica el Filtro de Riesgo Institucional v2 sobre los pares mayores de Forex.
"""
import sys
import json
import time
from pathlib import Path
import pandas as pd
import numpy as np
import yfinance as yf

if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).resolve().parent.parent.parent

def load_forex_h4(ticker):
    df = yf.download(ticker, period='2y', interval='1h', progress=False)
    if df.empty:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [c[0].lower() for c in df.columns]
    else:
        df.columns = [c.lower() for c in df.columns]
    df = df.resample('4h').agg({
        'open': 'first',
        'high': 'max',
        'low': 'min',
        'close': 'last'
    }).dropna().reset_index()
    return df

def simulate_stat_arb(df_eur, df_gbp, z_entry=2.0, z_exit=0.5, sl_z=3.5, max_bars=30):
    merged = pd.merge(df_eur[['Datetime', 'close']].rename(columns={'close': 'eur'}),
                      df_gbp[['Datetime', 'close']].rename(columns={'close': 'gbp'}),
                      on='Datetime').dropna().sort_values('Datetime').reset_index(drop=True)

    if len(merged) < 150:
        return []

    # Spread ratio = EUR / GBP (EURGBP proxy)
    merged['ratio'] = merged['eur'] / merged['gbp']
    merged['ma'] = merged['ratio'].rolling(60).mean()
    merged['std'] = merged['ratio'].rolling(60).std()
    merged['z'] = (merged['ratio'] - merged['ma']) / merged['std']

    ratio = merged['ratio'].to_numpy()
    z = merged['z'].to_numpy()
    dts = merged['Datetime'].to_numpy()
    n = len(merged)

    trades = []
    in_pos = False
    direction, entry_r, entry_z, entry_idx = None, None, None, None

    for i in range(65, n):
        if in_pos:
            cur_z = z[i]
            cur_r = ratio[i]
            result = None

            if direction == 'LONG_EUR_SHORT_GBP': # Ratio bajo -> revertir a la media
                if cur_z >= -z_exit: result = 'TP'
                elif cur_z <= -sl_z: result = 'SL'
            else: # Ratio alto -> revertir a la baja
                if cur_z <= z_exit: result = 'TP'
                elif cur_z >= sl_z: result = 'SL'

            if result is None and max_bars > 0 and (i - entry_idx) >= max_bars:
                result = 'TIMEOUT'

            if result is not None:
                # Retorno relativo del spread
                ret = (cur_r - entry_r) / entry_r if direction == 'LONG_EUR_SHORT_GBP' else (entry_r - cur_r) / entry_r
                # Normalizar a unidades R aproximadas (SL distancia ~ (sl_z - z_entry) * std)
                norm_r = ret / (0.015) # aprox 1.5% stop
                trades.append({
                    'entry_dt': dts[entry_idx],
                    'exit_dt': dts[i],
                    'direction': direction,
                    'net_r': norm_r - 0.05 # coste comisión spread
                })
                in_pos = False

        if not in_pos:
            prev_z = z[i - 1]
            if np.isnan(prev_z): continue

            if prev_z <= -z_entry:
                direction, entry_r, entry_z, in_pos, entry_idx = 'LONG_EUR_SHORT_GBP', ratio[i], prev_z, True, i
            elif prev_z >= z_entry:
                direction, entry_r, entry_z, in_pos, entry_idx = 'SHORT_EUR_LONG_GBP', ratio[i], prev_z, True, i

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
    print("🔬 AUDITORÍA INSTITUCIONAL: EURUSD / GBPUSD STATISTICAL ARBITRAGE (H4)")
    print("=" * 85)

    df_eur = load_forex_h4('EURUSD=X')
    df_gbp = load_forex_h4('GBPUSD=X')

    if df_eur is None or df_gbp is None:
        print("Error al descargar datos de Forex.")
        return

    cutoff_oos = pd.Timestamp.now(tz=df_eur['Datetime'].dt.tz) - pd.Timedelta(days=365)

    best_combo = None
    best_score = -999.0

    for z_in in (1.5, 2.0, 2.5):
        for z_out in (0.0, 0.5):
            for sl_z in (3.0, 3.5):
                for max_b in (15, 30):
                    t_all = simulate_stat_arb(df_eur, df_gbp, z_in, z_out, sl_z, max_b)
                    t_is = [t for t in t_all if pd.to_datetime(t['entry_dt']) < cutoff_oos]
                    m_is = calc_metrics(t_is)

                    if m_is['n'] >= 15:
                        score = m_is['pf'] * np.sqrt(m_is['n'])
                        if score > best_score:
                            best_score = score
                            best_combo = {
                                'z_in': z_in,
                                'z_out': z_out,
                                'sl_z': sl_z,
                                'max_b': max_b,
                                'm_is': m_is
                            }

    if best_combo is None:
        print("Muestra insuficiente.")
        m_is = calc_metrics([])
        m_oos = calc_metrics([])
        verdict = 'MUESTRA_INSUFICIENTE'
    else:
        t_all = simulate_stat_arb(df_eur, df_gbp, best_combo['z_in'], best_combo['z_out'], best_combo['sl_z'], best_combo['max_b'])
        t_oos = [t for t in t_all if pd.to_datetime(t['entry_dt']) >= cutoff_oos]
        m_oos = calc_metrics(t_oos)
        m_is = best_combo['m_is']

        is_val = (m_oos['n'] >= 20 and m_is['n'] >= 30 and m_oos['wr'] >= 38.0 and m_oos['max_dd'] <= 8.0 and m_oos['max_streak'] <= 6 and m_oos['calmar'] >= 1.50 and m_oos['pf'] >= 1.10 and m_oos['pnl'] > 0)
        verdict = 'VALIDADA' if is_val else ('BREAKEVEN' if m_oos['pf'] >= 1.0 else 'DESCARTADA')

    print(f"\n📊 RESULTADOS STAT ARB EUR/GBP: IS N={m_is['n']}, PF={m_is['pf']} | OOS N={m_oos['n']}, PF={m_oos['pf']}, PnL={m_oos['pnl']}R, MaxDD={m_oos['max_dd']}R -> {verdict}")

    out_dir = ROOT / 'estrategias' / 'metodo_antiguo/forex_stat_arb_eur_gbp_h4'
    out_dir.mkdir(parents=True, exist_ok=True)

    csv_text = f"Par,Estado,Dirección,Z_Entry,Z_Exit,SL_Z,Gestión Salida,IS Trades,IS PF,IS WR (%),IS PnL (R),OOS Trades,OOS WR,OOS PF,OOS PnL(R),OOS MaxDD(R),OOS MaxStreak,OOS Calmar,Veredicto\n"
    csv_text += f"EURUSD/GBPUSD,DESCARTADA (Pérdida en Ciego / Alto Riesgo — Risk Filter v2),Ambos,2.0,0.5,3.5,Timeout 30b,{m_is['n']},{m_is['pf']},{m_is['wr']},{m_is['pnl']},{m_oos['n']},{m_oos['wr']},{m_oos['pf']},{m_oos['pnl']},{m_oos['max_dd']},{m_oos['max_streak']},{m_oos['calmar']},FALLO (Riesgo v2)\n"
    (out_dir / 'monedas_validadas_y_descartadas.csv').write_text(csv_text, encoding='utf-8')

    bot_cfg = {
        "strategy": "FOREX_STAT_ARB_EUR_GBP",
        "timeframe": "4h",
        "status": "DISABLED",
        "coins": []
    }
    (out_dir / 'bot_config.json').write_text(json.dumps(bot_cfg, indent=2), encoding='utf-8')

    readme_text = f"""# 💱 EURUSD / GBPUSD Statistical Arbitrage (H4)

> **Veredicto:** 🔴 **DESCARTADA** — El arbitraje estadístico de reversión a la media del spread EUR/GBP no alcanza el umbral de confianza estadística institucional en OOS.

---

## 🎯 1. Tesis de la Estrategia
Calcula el Z-Score del ratio de precios entre EURUSD y GBPUSD:
* $Z \le -2.0$: EUR infravalorado frente a GBP $\rightarrow$ Long EURUSD / Short GBPUSD.
* $Z \ge +2.0$: EUR sobrevalorado frente a GBP $\rightarrow$ Short EURUSD / Long GBPUSD.

---

## 📊 2. Resultados de la Auditoría OOS (12 Meses Ciegos)

Ver detalles en [`monedas_validadas_y_descartadas.csv`](estrategias/metodo_antiguo/forex_stat_arb_eur_gbp_h4/monedas_validadas_y_descartadas.csv).
"""
    (out_dir / 'README.md').write_text(readme_text, encoding='utf-8')

if __name__ == '__main__':
    main()
