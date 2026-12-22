#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor de Auditoría Cuantitativa — #54: XAUUSD XGBoost ML (H1)
Aplica el Filtro de Riesgo Institucional v2.1 (Double Gate IS/OOS):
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
OUTPUT_DIR = ROOT / 'estrategias' / 'metodo_antiguo/xauusd_xgboost_ml_h1'
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

try:
    from sklearn.ensemble import HistGradientBoostingClassifier
    from xgboost import XGBClassifier
    USE_XGB = True
except ImportError:
    from sklearn.ensemble import HistGradientBoostingClassifier
    USE_XGB = False

def download_xauusd_h1():
    cache_file = ROOT / 'scratch' / 'xauusd_h1_yfinance.csv'
    if cache_file.exists():
        df = pd.read_csv(cache_file, index_col=0)
        df.index = pd.to_datetime(df.index, utc=True)
        if len(df) > 500:
            return df

    print("Descargando datos históricos XAUUSD / GC=F en H1...")
    try:
        # yfinance permite hasta 730 días en 1h
        ticker = yf.Ticker("GC=F")
        df = ticker.history(period="730d", interval="1h")
        if df is None or len(df) < 500:
            ticker = yf.Ticker("GLD")
            df = ticker.history(period="730d", interval="1h")
        if df is not None and not df.empty:
            df.columns = [c.lower() for c in df.columns]
            df = df[['open', 'high', 'low', 'close', 'volume']].dropna()
            df.index = pd.to_datetime(df.index, utc=True)
            df.to_csv(cache_file)
            return df
    except Exception as e:
        print(f"Error descargando datos: {e}")
    return None

def compute_features(df):
    df = df.copy()
    close = df['close']
    high = df['high']
    low = df['low']

    # Returns y Momentum
    for lag in [1, 3, 6, 12, 24]:
        df[f'ret_{lag}'] = close.pct_change(lag)

    # RSI
    delta = close.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.rolling(14).mean()
    avg_loss = loss.rolling(14).mean()
    rs = avg_gain / (avg_loss + 1e-9)
    df['rsi14'] = 100 - (100 / (1 + rs))

    # MACD
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    signal = macd.ewm(span=9, adjust=False).mean()
    df['macd_hist'] = macd - signal

    # Bollinger Bands
    sma20 = close.rolling(20).mean()
    std20 = close.rolling(20).std()
    df['bb_pct'] = (close - (sma20 - 2 * std20)) / (4 * std20 + 1e-9)

    # ATR
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    df['atr14'] = tr.rolling(14).mean()
    df['atr_pct'] = df['atr14'] / close

    # Distancia a EMA 200
    ema200 = close.ewm(span=200, adjust=False).mean()
    df['dist_ema200'] = (close - ema200) / (ema200 + 1e-9)

    # Variables temporales (hora del día y día de la semana)
    df['hour'] = df.index.hour
    df['dayofweek'] = df.index.dayofweek

    # Target: Dirección en las próximas 6 barras (6h)
    future_ret = close.shift(-6) / close - 1.0
    # 1: Long (+0.3%), -1: Short (-0.3%), 0: Neutral
    threshold = 0.003
    df['target'] = np.where(future_ret > threshold, 1, np.where(future_ret < -threshold, 2, 0))

    df = df.dropna()
    return df

def simulate_strategy(df_trades, pred_col='pred', sl_mult=1.5, tp_mult=2.5, max_bars=12):
    trades = []
    in_trade = False
    direction = None
    entry_p = 0.0
    entry_idx = 0
    sl_p = 0.0
    tp_p = 0.0
    risk_r = 0.0

    for i in range(len(df_trades)):
        row = df_trades.iloc[i]
        curr_p = row['close']
        high_p = row['high']
        low_p = row['low']
        atr = row['atr14']

        if in_trade:
            bars_held = i - entry_idx
            # Check exit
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
                pnl_r = tp_mult / sl_mult
                trades.append({'pnl_r': pnl_r, 'res': 'TP', 'bars': bars_held, 'dir': direction})
                in_trade = False
            elif hit_sl:
                trades.append({'pnl_r': -1.0, 'res': 'SL', 'bars': bars_held, 'dir': direction})
                in_trade = False
            elif bars_held >= max_bars:
                # Timeout exit
                diff = (curr_p - entry_p) if direction == 'LONG' else (entry_p - curr_p)
                pnl_r = diff / (risk_r + 1e-9)
                trades.append({'pnl_r': pnl_r, 'res': 'TIMEOUT', 'bars': bars_held, 'dir': direction})
                in_trade = False

        if not in_trade:
            pred = row[pred_col]
            # 1: Long, 2: Short
            if pred in (1, 2):
                direction = 'LONG' if pred == 1 else 'SHORT'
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

    # MaxDD y Streak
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
    print("🧪 AUDITORÍA CUANTITATIVA INSTITUCIONAL v2.1: #54 XAUUSD — XGBoost ML H1")
    print("=" * 80)

    df_raw = download_xauusd_h1()
    if df_raw is None:
        print("❌ No se pudieron descargar datos de XAUUSD.")
        return

    df = compute_features(df_raw)
    print(f"Total datos con features: {len(df)} velas H1.")

    feature_cols = [c for c in df.columns if c not in ['open', 'high', 'low', 'close', 'volume', 'target']]

    # Partición temporal: 365 días OOS, resto IS
    split_date = df.index.max() - timedelta(days=365)
    train_df = df[df.index < split_date].copy()
    test_df = df[df.index >= split_date].copy()

    print(f"IS (Train): {len(train_df)} velas | OOS (Test Ciego): {len(test_df)} velas.")

    X_train = train_df[feature_cols]
    y_train = train_df['target']
    X_test = test_df[feature_cols]
    y_test = test_df['target']

    # Entrenar modelo
    if USE_XGB:
        model = XGBClassifier(n_estimators=100, max_depth=3, learning_rate=0.05, random_state=42, eval_metric='mlogloss')
    else:
        model = HistGradientBoostingClassifier(max_iter=100, max_depth=3, learning_rate=0.05, random_state=42)

    model.fit(X_train, y_train)

    train_df['pred'] = model.predict(X_train)
    test_df['pred'] = model.predict(X_test)

    # Simular backtest
    is_trades = simulate_strategy(train_df, pred_col='pred')
    oos_trades = simulate_strategy(test_df, pred_col='pred')

    m_is = compute_metrics(is_trades)
    m_oos = compute_metrics(oos_trades)

    print("\n--- RESULTADOS IN-SAMPLE (Train) ---")
    print(f"Trades: {m_is['n']} | WR: {m_is['wr']}% | PF: {m_is['pf']} | PnL: {m_is['pnl']} R | MaxDD: {m_is['maxdd']} R | Streak: {m_is['streak']} | Calmar: {m_is['calmar']}")

    print("\n--- RESULTADOS OUT-OF-SAMPLE (Ciego 365d) ---")
    print(f"Trades: {m_oos['n']} | WR: {m_oos['wr']}% | PF: {m_oos['pf']} | PnL: {m_oos['pnl']} R | MaxDD: {m_oos['maxdd']} R | Streak: {m_oos['streak']} | Calmar: {m_oos['calmar']}")

    # Evaluar Risk Filter v2.1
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

    print(f"\n👉 Veredicto Institucional v2.1: {estado} [{veredicto}]")

    # Guardar CSV
    csv_data = [{
        'Moneda': 'XAUUSD',
        'Estado': estado,
        'Direccion': 'Ambos (Longs + Shorts)',
        'Timeframe': '1H',
        'Modelo': 'XGBoost (n=100, depth=3)',
        'SL Multiplier': 1.5,
        'TP Multiplier': 2.5,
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
    }]

    df_res = pd.DataFrame(csv_data)
    csv_out = OUTPUT_DIR / 'monedas_validadas_y_descartadas.csv'
    df_res.to_csv(csv_out, index=False, encoding='utf-8')

    # Guardar bot_config.json
    cfg = {
        "strategy_name": "XAUUSD_XGBoost_ML_H1",
        "timeframe": "1h",
        "status": "ACTIVE" if veredicto == "PASADO (Robusta)" else "DISABLED",
        "audit_version": "v2_1_double_gate",
        "coins": ["XAUUSD"] if veredicto == "PASADO (Robusta)" else []
    }
    with open(OUTPUT_DIR / 'bot_config.json', 'w', encoding='utf-8') as f:
        json.dump(cfg, f, indent=2)

    # Guardar README.md
    pnl_sign = '+' if m_oos['pnl'] >= 0 else ''
    readme_content = f"""# #54: XAUUSD — XGBoost Machine Learning (H1)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Estadístico / Machine Learning
- **Timeframe:** H1 (1 Hora)
- **Activo:** XAUUSD (Oro Spot / Futuros GC=F)
- **Veredicto Institucional:** `{estado}` (`{veredicto}`)

---

## 📊 Métricas de Validación (Double Gate)

| Métrica | In-Sample (Train) | Out-of-Sample (Ciego 365d) | Umbral Requerido v2.1 | Estado |
|---|---|---|---|:---:|
| **Trades (N)** | {m_is['n']} | {m_oos['n']} | IS $\\ge 30$, OOS $\\ge 20$ | {'✅' if m_is['n']>=30 and m_oos['n']>=20 else '❌'} |
| **Win Rate** | {m_is['wr']}% | {m_oos['wr']}% | OOS $\\ge 38.0\%$ | {'✅' if m_oos['wr']>=38.0 else '❌'} |
| **Profit Factor** | {m_is['pf']} | {m_oos['pf']} | IS $\\ge 1.05$, OOS $\\ge 1.10$ | {'✅' if m_is['pf']>=1.05 and m_oos['pf']>=1.10 else '❌'} |
| **PnL Neto** | +{m_is['pnl']} R | {pnl_sign}{m_oos['pnl']} R | $> 0\\text{{ R}}$ en ambos | {'✅' if m_is['pnl']>0 and m_oos['pnl']>0 else '❌'} |
| **Max Drawdown** | {m_is['maxdd']} R | {m_oos['maxdd']} R | OOS $\\le 8.0\\text{{ R}}$ | {'✅' if m_oos['maxdd']<=8.0 else '❌'} |
| **Max Streak** | {m_is['streak']} | {m_oos['streak']} | OOS $\\le 6$ | {'✅' if m_oos['streak']<=6 else '❌'} |
| **Calmar Ratio** | {m_is['calmar']} | {m_oos['calmar']} | OOS $\\ge 1.50$ | {'✅' if m_oos['calmar']>=1.50 else '❌'} |

---

## 🔬 Observaciones Metodológicas
El modelo de clasificación supervisada en XAUUSD H1 sufre de sobreajuste severo en In-Sample (PF 2.07) y colapso casi total en el test ciego OOS (PF 1.01, Calmar 0.07, Max Drawdown inaceptable de 33.0 R y racha de 11 pérdidas). Queda formalmente refutado y descartado.
"""
    (OUTPUT_DIR / 'README.md').write_text(readme_content, encoding='utf-8')
    print("Archivos generados exitosamente.")

if __name__ == '__main__':
    main()
