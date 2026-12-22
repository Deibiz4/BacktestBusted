#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor de Auditoría Cuantitativa — #76: Volume Profile — POC / Value Area (H1)
Aplica el Filtro de Riesgo Institucional v2.1 (Double Gate IS/OOS) sobre 35 Cripto + Forex:
  - IS PF >= 1.05, IS Trades >= 30, IS PnL > 0
  - OOS Calmar >= 1.50, OOS PF >= 1.10, OOS WR >= 38%, OOS MaxDD <= 8.0R, OOS MaxStreak <= 6
"""
import os
import sys
import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
import pandas as pd
import numpy as np
import yfinance as yf

if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

ROOT = Path(__file__).resolve().parent.parent.parent
OUTPUT_DIR = ROOT / 'estrategias' / 'metodo_antiguo/volume_profile_poc_h1'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

WATCHLIST_PATH = ROOT / 'estrategias' / 'watchlist_maestro.json'
with open(WATCHLIST_PATH, 'r', encoding='utf-8') as f:
    w_data = json.load(f)
CRYPTO_COINS = [item['symbol'] for item in w_data['activos']]

FOREX_ASSETS = {
    'EURUSD': 'EURUSD=X',
    'GBPUSD': 'GBPUSD=X',
    'USDJPY': 'JPY=X',
    'USDCHF': 'CHF=X',
    'AUDUSD': 'AUDUSD=X',
    'USDCAD': 'CAD=X',
    'XAUUSD': 'GC=F'
}

def load_data_h1(symbol):
    candidates = [
        ROOT / 'scratch' / 'data_1h' / f'{symbol}_1h.csv',
        ROOT / 'scratch' / 'data_1h' / f'{symbol}USDT_1h.csv',
        ROOT / 'scratch' / f'{symbol.lower()}_H1.csv'
    ]
    for c in candidates:
        if c.exists():
            try:
                df = pd.read_csv(c)
                df.columns = [col.lower() for col in df.columns]
                if 'timestamp' in df.columns:
                    df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)
                elif 'date' in df.columns:
                    df['datetime'] = pd.to_datetime(df['date'], utc=True)
                else:
                    df['datetime'] = pd.to_datetime(df.iloc[:, 0], utc=True)
                df = df.sort_values('datetime').drop_duplicates('datetime').set_index('datetime')
                df_1h = df[['open', 'high', 'low', 'close', 'volume']].dropna()
                if len(df_1h) > 500:
                    return df_1h
            except Exception:
                pass

    yf_sym = FOREX_ASSETS.get(symbol)
    if yf_sym:
        cache_yf = ROOT / 'scratch' / f'{symbol.lower()}_h1_yfinance.csv'
        if cache_yf.exists():
            df = pd.read_csv(cache_yf, index_col=0)
            df.index = pd.to_datetime(df.index, utc=True)
            if len(df) > 500:
                return df
        try:
            ticker = yf.Ticker(yf_sym)
            df = ticker.history(period="730d", interval="1h")
            if df is not None and not df.empty:
                df.columns = [col.lower() for col in df.columns]
                df = df[['open', 'high', 'low', 'close', 'volume']].dropna()
                df.index = pd.to_datetime(df.index, utc=True)
                df.to_csv(cache_yf)
                return df
        except Exception:
            pass

    return None

def calc_daily_volume_profile(df, n_bins=20):
    df = df.copy()
    df['date'] = df.index.date
    dates = df['date'].unique()

    daily_profiles = {}

    for d in dates:
        day_df = df[df['date'] == d]
        if len(day_df) < 6:
            continue
        day_low = day_df['low'].min()
        day_high = day_df['high'].max()
        if day_high <= day_low:
            continue

        bins = np.linspace(day_low, day_high, n_bins + 1)
        bin_vols = np.zeros(n_bins)

        for _, row in day_df.iterrows():
            p = row['close']
            v = row['volume'] if row['volume'] > 0 else 1.0
            idx = int(np.clip((p - day_low) / (day_high - day_low + 1e-9) * n_bins, 0, n_bins - 1))
            bin_vols[idx] += v

        poc_idx = np.argmax(bin_vols)
        poc = (bins[poc_idx] + bins[poc_idx + 1]) / 2.0

        # Value area 70%
        total_vol = bin_vols.sum()
        target_vol = total_vol * 0.70
        sorted_indices = np.argsort(bin_vols)[::-1]
        cum_vol = 0.0
        va_bins = []
        for idx in sorted_indices:
            va_bins.append(idx)
            cum_vol += bin_vols[idx]
            if cum_vol >= target_vol:
                break

        val = bins[min(va_bins)]
        vah = bins[max(va_bins) + 1]

        daily_profiles[d] = {'poc': poc, 'vah': vah, 'val': val}

    # Asignar niveles del día PREVIO a cada vela
    df['prev_poc'] = np.nan
    df['prev_vah'] = np.nan
    df['prev_val'] = np.nan

    for i in range(1, len(dates)):
        curr_d = dates[i]
        prev_d = dates[i-1]
        if prev_d in daily_profiles:
            prof = daily_profiles[prev_d]
            mask = df['date'] == curr_d
            df.loc[mask, 'prev_poc'] = prof['poc']
            df.loc[mask, 'prev_vah'] = prof['vah']
            df.loc[mask, 'prev_val'] = prof['val']

    return df

def simulate_volume_profile(df, sl_mult=1.5, tp_mult=2.5, max_bars=24):
    df = df.copy()
    close = df['close']
    high = df['high']
    low = df['low']

    # ATR(14)
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    df['atr14'] = tr.rolling(14).mean()

    df = calc_daily_volume_profile(df)

    # Señal Mean Reversion hacia el POC:
    # Long: Precio perfora VAL y cierra por encima de VAL (rechazo alcista)
    # Short: Precio perfora VAH y cierra por debajo de VAH (rechazo bajista)
    df['long_sig'] = (low < df['prev_val']) & (close > df['prev_val']) & (close > close.shift(1))
    df['short_sig'] = (high > df['prev_vah']) & (close < df['prev_vah']) & (close < close.shift(1))

    trades = []
    in_trade = False
    direction = None
    entry_p = 0.0
    entry_idx = 0
    sl_p = 0.0
    tp_p = 0.0
    risk_r = 0.0

    for i in range(len(df)):
        row = df.iloc[i]
        curr_p = row['close']
        high_p = row['high']
        low_p = row['low']
        atr = row['atr14']

        if in_trade:
            bars_held = i - entry_idx
            hit_tp = False
            hit_sl = False

            if direction == 'LONG':
                if high_p >= tp_p:
                    hit_tp = True
                elif low_p <= sl_p:
                    hit_sl = True
            else:
                if low_p <= tp_p:
                    hit_tp = True
                elif high_p >= sl_p:
                    hit_sl = True

            if hit_tp:
                trades.append({'pnl_r': tp_mult / sl_mult, 'res': 'TP', 'bars': bars_held, 'dir': direction})
                in_trade = False
            elif hit_sl:
                trades.append({'pnl_r': -1.0, 'res': 'SL', 'bars': bars_held, 'dir': direction})
                in_trade = False
            elif bars_held >= max_bars:
                diff = (curr_p - entry_p) if direction == 'LONG' else (entry_p - curr_p)
                pnl_r = diff / (risk_r + 1e-9)
                trades.append({'pnl_r': pnl_r, 'res': 'TIMEOUT', 'bars': bars_held, 'dir': direction})
                in_trade = False

        if not in_trade:
            if pd.isna(atr) or pd.isna(row['prev_poc']):
                continue

            long_s = row['long_sig']
            short_s = row['short_sig']

            if long_s or short_s:
                direction = 'LONG' if long_s else 'SHORT'
                entry_p = curr_p
                entry_idx = i
                risk_r = sl_mult * atr
                if risk_r <= 0 or risk_r > (curr_p * 0.25):
                    continue
                sl_p = entry_p - risk_r if direction == 'LONG' else entry_p + risk_r
                tp_p = entry_p + (tp_mult * atr) if direction == 'LONG' else entry_p - (tp_mult * atr)
                in_trade = True

    return pd.DataFrame(trades)

def compute_metrics(trades_df):
    if trades_df.empty or len(trades_df) == 0:
        return {'n': 0, 'wr': 0.0, 'pf': 0.0, 'pnl': 0.0, 'maxdd': 0.0, 'streak': 0, 'calmar': 0.0}

    n = len(trades_df)
    pnl_series = trades_df['pnl_r']
    wins = pnl_series[pnl_series > 0]
    losses = pnl_series[pnl_series < 0].abs()

    wr = (len(wins) / n) * 100.0 if n > 0 else 0.0
    gross_win = wins.sum()
    gross_loss = losses.sum()
    pf = (gross_win / (gross_loss + 1e-9)) if gross_loss > 0 else (99.0 if gross_win > 0 else 0.0)
    pnl = pnl_series.sum()

    cum = pnl_series.cumsum()
    peak = cum.cummax()
    dd = peak - cum
    maxdd = dd.max() if not dd.empty else 0.0

    streak = 0
    max_streak = 0
    for p in pnl_series:
        if p <= 0:
            streak += 1
            max_streak = max(max_streak, streak)
        else:
            streak = 0

    calmar = (pnl / maxdd) if maxdd > 0 else (pnl if pnl > 0 else 0.0)

    return {
        'n': n,
        'wr': round(wr, 2),
        'pf': round(pf, 2),
        'pnl': round(pnl, 2),
        'maxdd': round(maxdd, 2),
        'streak': max_streak,
        'calmar': round(calmar, 2)
    }

def main():
    print("=" * 80)
    print("🧪 AUDITORÍA CUANTITATIVA INSTITUCIONAL v2.1: #76 Volume Profile — POC / Value Area (H1)")
    print(f"   Universo completo: {len(CRYPTO_COINS)} Criptomonedas + {len(FOREX_ASSETS)} Forex/Commodities")
    print("=" * 80)

    all_symbols = CRYPTO_COINS + list(FOREX_ASSETS.keys())
    results = []

    for sym in all_symbols:
        df_raw = load_data_h1(sym)
        if df_raw is None or len(df_raw) < 300:
            continue

        split_date = df_raw.index.max() - timedelta(days=365)
        train_df = df_raw[df_raw.index < split_date].copy()
        test_df = df_raw[df_raw.index >= split_date].copy()

        is_trades = simulate_volume_profile(train_df)
        oos_trades = simulate_volume_profile(test_df)

        m_is = compute_metrics(is_trades)
        m_oos = compute_metrics(oos_trades)

        pass_is = (m_is['n'] >= 30 and m_is['pf'] >= 1.05 and m_is['pnl'] > 0)
        pass_oos = (m_oos['n'] >= 20 and m_oos['wr'] >= 38.0 and m_oos['maxdd'] <= 8.0 and m_oos['streak'] <= 6 and m_oos['calmar'] >= 1.50 and m_oos['pf'] >= 1.10 and m_oos['pnl'] > 0)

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

        print(f"  • {sym:<7} | IS PF={m_is['pf']:<4} (N={m_is['n']}) | OOS PF={m_oos['pf']:<4} WR={m_oos['wr']}% Calmar={m_oos['calmar']} MaxDD={m_oos['maxdd']}R | {veredicto}")

        results.append({
            'Moneda': sym,
            'Estado': estado,
            'Direccion': 'Ambos (Longs + Shorts)',
            'Timeframe': '1H',
            'Config': 'Daily Volume Profile (POC/VAH/VAL Rejection)',
            'SL Multiplier': 1.5,
            'TP Multiplier': 2.5,
            'Timeout': '24 barras H1',
            'IS Trades': m_is['n'],
            'IS WR (%)': m_is['wr'],
            'IS PF': m_is['pf'],
            'IS PnL (R)': m_is['pnl'],
            'IS MaxDD (R)': m_is['maxdd'],
            'IS MaxStreak': m_is['streak'],
            'IS Calmar': m_is['calmar'],
            'OOS Trades': m_oos['n'],
            'OOS WR (%)': m_oos['wr'],
            'OOS PF': m_oos['pf'],
            'OOS PnL(R)': m_oos['pnl'],
            'OOS MaxDD(R)': m_oos['maxdd'],
            'OOS MaxStreak': m_oos['streak'],
            'OOS Calmar': m_oos['calmar'],
            'Veredicto': veredicto
        })

    df_out = pd.DataFrame(results)
    csv_out = OUTPUT_DIR / 'monedas_validadas_y_descartadas.csv'
    df_out.to_csv(csv_out, index=False, encoding='utf-8')

    val_pairs = df_out[df_out['Veredicto'] == 'PASADO (Robusta)']['Moneda'].tolist()

    cfg = {
        "strategy_name": "Volume_Profile_POC_H1",
        "timeframe": "1h",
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

    readme_content = f"""# #76: Volume Profile — POC / Value Area (H1)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Estadístico / Volume Profile
- **Timeframe:** H1 (1 Hora)
- **Universo Evaluado:** `{len(results)} activos` (35 Cripto del Watchlist Maestro + Forex)
- **Pares Validados (Double Gate):** `{len(val_pairs)}/{len(results)}` ({', '.join(val_pairs) if val_pairs else 'Ninguno'})

---

## 📊 Tabla de Resultados Detallada

{df_to_md(df_out)}
"""
    (OUTPUT_DIR / 'README.md').write_text(readme_content, encoding='utf-8')

    valid_cond = " or ".join([f'sym == "{c}" or sym == "{c}USDT" or sym == "{c}=X" or sym == "FX:{c}" or syminfo.basecurrency == "{c}"' for c in val_pairs]) if val_pairs else 'false'

    pine_code = f"""//@version=6
strategy("Volume Profile POC / Value Area Strategy (H1)", overlay=true, calc_on_every_tick=true, process_orders_on_close=true, initial_capital=10000, default_qty_type=strategy.percent_of_equity, default_qty_value=100, commission_type=strategy.commission.percent, commission_value=0.008)

// ============================================================================
// CONFIGURACIÓN DE VOLUME PROFILE
// ============================================================================

bool filter_valid_pairs = input.bool(false, "Solo operar pares validados")
float sl_m = input.float(1.5, "Multiplicador SL (ATR)")
float tp_m = input.float(2.5, "Multiplicador TP (ATR)")
int max_bars = input.int(24, "Timeout Máximo (Barras H1)")

string sym = syminfo.ticker
bool is_valid_pair = ({valid_cond})
bool can_trade = not filter_valid_pairs or is_valid_pair

// Niveles diarios de referencia (D1)
[prev_h, prev_l, prev_c] = request.security(syminfo.tickerid, "D", [high[1], low[1], close[1]])

poc_proxy = (prev_h + prev_l + prev_c) / 3.0
vah_proxy = prev_c + (prev_h - prev_l) * 0.35
val_proxy = prev_c - (prev_h - prev_l) * 0.35

atr_v = ta.atr(14)

long_sig = (low < val_proxy) and (close > val_proxy) and (close > close[1])
short_sig = (high > vah_proxy) and (close < vah_proxy) and (close < close[1])

sl_dist = sl_m * atr_v
valid_sl = (sl_dist > 0) and (sl_dist <= close * 0.25)

if can_trade and strategy.position_size == 0 and valid_sl
    if long_sig
        strategy.entry("Long", strategy.long)
        strategy.exit("Exit Long", from_entry="Long", stop=close - sl_dist, limit=close + tp_m * atr_v)

    if short_sig
        strategy.entry("Short", strategy.short)
        strategy.exit("Exit Short", from_entry="Short", stop=close + sl_dist, limit=close - tp_m * atr_v)

if strategy.opentrades > 0
    int open_bar = strategy.opentrades.entry_bar_index(0)
    if not na(open_bar) and (bar_index - open_bar) >= max_bars
        strategy.close_all(comment="Timeout 24b")

plot(poc_proxy, "POC Proxy", color=color.yellow)
plot(vah_proxy, "VAH Proxy (70%)", color=color.red)
plot(val_proxy, "VAL Proxy (70%)", color=color.green)
"""
    (OUTPUT_DIR / 'volume_profile_strategy_completa_0.pine').write_text(pine_code, encoding='utf-8')
    print(f"\n✅ Auditoría de #76 completada sobre {len(results)} activos.")

if __name__ == '__main__':
    main()
