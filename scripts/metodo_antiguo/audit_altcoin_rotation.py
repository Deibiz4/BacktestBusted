"""
Auditoria: Altcoin Rotation Strategy (Momentum Relativo Cross-Asset, D1)
Fila #31 de analisis/RETEST_100_ESTRATEGIAS_TRACKING.md.

DESVIACION METODOLOGICA DOCUMENTADA (igual que audit_grid_bot_h1.py / audit_cointegracion_pares.py):
Esta estrategia NO es una senal tecnica aislada por moneda. Es un modelo de ROTACION DE CARTERA
sobre las 35 monedas del watchlist maestro: cada N dias se rankea el momentum (retorno de los
ultimos M dias) de todas las monedas y se abren/mantienen posiciones LONG en las top-K, cerrando
las que caen fuera del top-K. El resultado NO son 35 resultados independientes por moneda -- es
UNA sola curva de equity de cartera. Por eso no se reutiliza audit_strategy_engine.py (que asume
`optimize_coin_<x>` de una moneda aislada) sino que se implementa un motor standalone aqui.

Reglas de no-lookahead:
- El ranking del dia N solo usa retornos hasta el CIERRE de la barra N (close[N]/close[N-M]-1).
- Las ordenes derivadas del ranking (nuevas entradas / salidas por rotacion) se ejecutan al OPEN
  de la barra N+1.
- Los stops (SL por ATR) se comprueban dia a dia contra el low/high real de cada barra.

Filtro de mercado (BTC EMA200 D1): si esta activo y BTC cierra por debajo de su EMA200, no se
abren NUEVAS posiciones y se cierran TODAS las posiciones abiertas al siguiente open (interpretacion
literal del encargo: "solo mantener posiciones si BTC esta en tendencia alcista").

Solo se seleccionan monedas con momentum POSITIVO en la ventana de lookback (decision de diseno:
evita ir largo al "menos malo" de un grupo de perdedores, riesgo conocido de estrategias de
rotacion long-only). Si menos de K monedas tienen momentum positivo, la cartera queda con menos
de K posiciones (o vacia) ese periodo -- no se fuerza a completar K.

Seleccion de parametros SOLO con metricas In-Sample (score_is, misma formula que
optimize_donchian.py): Score = Calmar_IS * sqrt(N_IS) * (WR_IS/38)^2 * streak_penalty.
El resultado OOS del combo ganador es una prueba ciega genuina, nunca vista por el optimizador.

Comisiones: 0.08% por lado (0.16% por rotacion completa de entrada+salida), igual que el resto
del catalogo.

Uso:
    python scripts/auditoria/audit_altcoin_rotation.py
"""
from __future__ import annotations

import json
import os
import sys
import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(BASE_DIR, "scratch", "data_1d")
WATCHLIST_PATH = os.path.join(BASE_DIR, "estrategias", "watchlist_maestro.json")
OUT_DIR = os.path.join(BASE_DIR, "estrategias", "altcoin_rotation_d1")

COMMISSION_SIDE = 0.0008  # 0.08% por lado
COMMISSION_ROUNDTRIP = 2 * COMMISSION_SIDE

# --- Grid de parametros (busqueda solo-IS) ---
N_REBAL_GRID = [7, 14, 30]      # dias entre rebalanceos
M_LOOKBACK_GRID = [30, 60, 90]  # dias de ventana de momentum
K_TOP_GRID = [3, 5, 8]          # numero de posiciones objetivo
SL_ATR_MULT_GRID = [1.5, 2.0, 3.0]
BTC_FILTER_GRID = [True, False]

ATR_PERIOD = 14
EMA200_PERIOD = 200
OOS_DAYS = 365


def load_watchlist():
    with open(WATCHLIST_PATH, "r", encoding="utf-8") as f:
        wl = json.load(f)
    return wl["activos"]


def load_coin_df(pair: str) -> pd.DataFrame | None:
    path = os.path.join(DATA_DIR, f"{pair}_1d.csv")
    if not os.path.exists(path):
        return None
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["timestamp"], unit="ms").dt.normalize()
    df = df.drop_duplicates(subset="date").sort_values("date").reset_index(drop=True)
    return df[["date", "open", "high", "low", "close"]]


def wilder_atr(df: pd.DataFrame, period: int = ATR_PERIOD) -> pd.Series:
    high, low, close = df["high"], df["low"], df["close"]
    prev_close = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev_close).abs(),
        (low - prev_close).abs(),
    ], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / period, adjust=False).mean()


def build_master_panel():
    """Devuelve master_dates (np.array datetime64) y dict symbol -> dict de arrays alineados
    (open, high, low, close, atr14) sobre el timeline maestro (fechas de BTC, la serie mas larga)."""
    activos = load_watchlist()
    btc_pair = next(a["pair"] for a in activos if a["symbol"] == "BTC")
    btc_df = load_coin_df(btc_pair)
    if btc_df is None:
        raise RuntimeError("No se encontro histórico D1 de BTC en scratch/data_1d/")
    master_dates = btc_df["date"].to_numpy()
    n = len(master_dates)

    panel = {}
    missing = []
    for a in activos:
        sym, pair = a["symbol"], a["pair"]
        df = load_coin_df(pair)
        if df is None:
            missing.append(sym)
            continue
        df["atr14"] = wilder_atr(df)
        merged = pd.DataFrame({"date": master_dates}).merge(df, on="date", how="left")
        # forward-fill huecos intra-historial pequeños (max 3 dias), nunca hacia atras
        for col in ["open", "high", "low", "close", "atr14"]:
            merged[col] = merged[col].ffill(limit=3)
        panel[sym] = {
            "open": merged["open"].to_numpy(dtype=float),
            "high": merged["high"].to_numpy(dtype=float),
            "low": merged["low"].to_numpy(dtype=float),
            "close": merged["close"].to_numpy(dtype=float),
            "atr14": merged["atr14"].to_numpy(dtype=float),
        }

    btc_ema200 = btc_df["close"].ewm(span=EMA200_PERIOD, adjust=False).mean().to_numpy()
    btc_close = panel["BTC"]["close"]

    return master_dates, panel, btc_close, btc_ema200, missing


def simulate_combo(master_dates, panel, btc_close, btc_ema200,
                    n_rebal: int, m_lookback: int, k_top: int,
                    sl_atr_mult: float, btc_filter: bool):
    """Simula la rotacion de cartera para un combo de parametros sobre TODO el historico
    disponible y devuelve la lista de trades cerrados (con entry_date para poder trocear
    IS/OOS despues)."""
    symbols = list(panel.keys())
    n_days = len(master_dates)

    # primer dia utilizable: necesita EMA200 de BTC valida (>= EMA200_PERIOD barras) y
    # margen de lookback
    start_idx = max(EMA200_PERIOD, m_lookback + 1)
    if start_idx >= n_days - 2:
        return []

    positions = {}  # symbol -> dict(entry_date, entry_price, sl_price, entry_idx)
    trades = []
    pending_entries = []  # symbols a abrir en la apertura del dia actual
    pending_exits = []    # symbols a cerrar en la apertura del dia actual (motivo incluido)

    for i in range(start_idx, n_days):
        # 1) Ejecutar ordenes pendientes (decididas al cierre de i-1) en el open de hoy
        for sym, reason in pending_exits:
            if sym in positions:
                pos = positions.pop(sym)
                exit_price = panel[sym]["open"][i]
                if not np.isnan(exit_price):
                    trades.append(_close_trade(sym, pos, exit_price, master_dates[i], reason))
        for sym in pending_entries:
            if sym in positions:
                continue
            entry_price = panel[sym]["open"][i]
            atr = panel[sym]["atr14"][i - 1]  # ATR conocido al cierre de ayer, sin lookahead
            if np.isnan(entry_price) or np.isnan(atr) or atr <= 0:
                continue
            sl_dist = sl_atr_mult * atr
            if sl_dist <= 0 or sl_dist > entry_price * 0.9:
                continue
            positions[sym] = {
                "entry_date": master_dates[i],
                "entry_price": entry_price,
                "sl_price": entry_price - sl_dist,
                "sl_dist": sl_dist,
            }
        pending_entries = []
        pending_exits = []

        # 2) Comprobar stops de posiciones abiertas contra el rango de hoy
        for sym in list(positions.keys()):
            low_i = panel[sym]["low"][i]
            open_i = panel[sym]["open"][i]
            if np.isnan(low_i):
                continue
            sl_price = positions[sym]["sl_price"]
            if low_i <= sl_price:
                # relleno realista: si el open ya gapea por debajo del stop, se ejecuta al open
                exit_price = min(sl_price, open_i) if open_i < sl_price else sl_price
                pos = positions.pop(sym)
                trades.append(_close_trade(sym, pos, exit_price, master_dates[i], "SL"))

        # 3) Dia de rebalanceo -> decide acciones para manana (open de i+1)
        day_count = i - start_idx
        if day_count % n_rebal == 0 and i + 1 < n_days:
            btc_bullish = True
            if btc_filter:
                btc_bullish = (not np.isnan(btc_close[i])) and (not np.isnan(btc_ema200[i])) \
                    and btc_close[i] > btc_ema200[i]

            if not btc_bullish:
                # Filtro de mercado activo y BTC bajista: sin nuevas entradas, cerrar todo
                target = set()
            else:
                momentum = []
                for sym in symbols:
                    c = panel[sym]["close"]
                    c_now, c_then = c[i], c[i - m_lookback]
                    if np.isnan(c_now) or np.isnan(c_then) or c_then <= 0:
                        continue
                    mom = c_now / c_then - 1.0
                    if mom > 0:
                        momentum.append((sym, mom))
                momentum.sort(key=lambda x: x[1], reverse=True)
                target = {sym for sym, _ in momentum[:k_top]}

            held = set(positions.keys())
            pending_exits = [(sym, "BTC_FILTER" if not btc_bullish else "ROTATED_OUT")
                              for sym in held if sym not in target]
            pending_entries = [sym for sym in target if sym not in held]

    # cerrar posiciones que quedan abiertas al final del historico
    last_i = n_days - 1
    for sym, pos in positions.items():
        close_last = panel[sym]["close"][last_i]
        if not np.isnan(close_last):
            trades.append(_close_trade(sym, pos, close_last, master_dates[last_i], "END_OF_DATA"))

    return trades


def _close_trade(sym, pos, exit_price, exit_date, reason):
    entry_price = pos["entry_price"]
    risk_pct = pos["sl_dist"] / entry_price
    pnl_pct = (exit_price / entry_price - 1.0) - COMMISSION_ROUNDTRIP
    r_mult = pnl_pct / risk_pct if risk_pct > 0 else 0.0
    return {
        "symbol": sym,
        "entry_date": pd.Timestamp(pos["entry_date"]),
        "exit_date": pd.Timestamp(exit_date),
        "entry_price": entry_price,
        "exit_price": exit_price,
        "r": r_mult,
        "reason": reason,
    }


def compute_metrics(rs: list[float]) -> dict:
    n = len(rs)
    if n == 0:
        return dict(n=0, wr=0.0, pf=0.0, pnl=0.0, max_dd=0.0, streak=0, calmar=0.0)
    wins = [r for r in rs if r > 0]
    losses = [r for r in rs if r <= 0]
    wr = 100.0 * len(wins) / n
    gain = sum(wins)
    loss = abs(sum(losses))
    pf = (gain / loss) if loss > 0 else (gain if gain > 0 else 0.0)
    pnl = sum(rs)
    cum = np.cumsum(rs)
    peak = np.maximum.accumulate(cum)
    max_dd = float(np.max(peak - cum)) if n > 0 else 0.0
    max_st = cur_st = 0
    for r in rs:
        if r <= 0:
            cur_st += 1
            max_st = max(max_st, cur_st)
        else:
            cur_st = 0
    calmar = round(pnl / max_dd, 3) if max_dd > 0 else round(pnl, 3)
    return dict(n=n, wr=round(wr, 1), pf=round(pf, 3), pnl=round(pnl, 2),
                max_dd=round(max_dd, 2), streak=max_st, calmar=calmar)


def score_is(m: dict) -> float:
    if m["n"] < 30 or m["pnl"] <= 0:
        return -1.0
    st_pen = 1.0 if m["streak"] <= 4 else (0.6 if m["streak"] <= 5 else (0.3 if m["streak"] <= 7 else 0.05))
    wr_b = (m["wr"] / 38.0) ** 2 if m["wr"] >= 30 else 0.01
    return m["calmar"] * np.sqrt(m["n"]) * wr_b * st_pen


def oos_state(m_oos: dict, m_is: dict) -> str:
    if m_oos["n"] == 0:
        return "SIN_DATOS_OOS"
    if (m_oos["pnl"] <= 0 or m_oos["pf"] < 1.00 or m_oos["wr"] < 38.0
            or m_oos["max_dd"] > 8.0 or m_oos["streak"] > 6):
        return "DESCARTADA"
    if m_oos["n"] < 20 or m_is["n"] < 30:
        return "MUESTRA_INSUFICIENTE"
    if 1.00 <= m_oos["pf"] < 1.10:
        return "BREAKEVEN_OBSERVACION"
    if m_oos["pf"] >= 1.10 and m_oos["wr"] >= 38.0 and m_oos["max_dd"] <= 8.0 \
            and m_oos["streak"] <= 6 and m_oos["calmar"] >= 1.50:
        return "VALIDADA"
    return "DESCARTADA"


def main():
    print("Cargando panel de 35 monedas D1...")
    master_dates, panel, btc_close, btc_ema200, missing = build_master_panel()
    if missing:
        print(f"AVISO: sin histórico D1 cacheado para: {missing}")
    print(f"Timeline maestro: {pd.Timestamp(master_dates[0]).date()} -> "
          f"{pd.Timestamp(master_dates[-1]).date()} ({len(master_dates)} dias, {len(panel)} monedas)")

    cutoff = pd.Timestamp(master_dates[-1]) - pd.Timedelta(days=OOS_DAYS)
    print(f"Corte IS/OOS: entradas antes de {cutoff.date()} = IS, desde esa fecha = OOS (ciego)")

    rows = []
    combos = [(n, m, k, sl, bf)
              for n in N_REBAL_GRID
              for m in M_LOOKBACK_GRID
              for k in K_TOP_GRID
              for sl in SL_ATR_MULT_GRID
              for bf in BTC_FILTER_GRID]
    print(f"Grid IS-only: {len(combos)} combinaciones (N x M x K x SL_mult x BTC_filter)")

    best = None
    for idx, (n_rebal, m_lb, k_top, sl_mult, btc_f) in enumerate(combos):
        trades = simulate_combo(master_dates, panel, btc_close, btc_ema200,
                                 n_rebal, m_lb, k_top, sl_mult, btc_f)
        is_r = [t["r"] for t in trades if t["entry_date"] < cutoff]
        oos_r = [t["r"] for t in trades if t["entry_date"] >= cutoff]
        m_is = compute_metrics(is_r)
        m_oos = compute_metrics(oos_r)
        sc = score_is(m_is)
        state = oos_state(m_oos, m_is)
        row = dict(n_rebal=n_rebal, m_lookback=m_lb, k_top=k_top, sl_atr_mult=sl_mult,
                   btc_filter=btc_f, score_is=round(sc, 4),
                   is_n=m_is["n"], is_wr=m_is["wr"], is_pf=m_is["pf"], is_pnl_r=m_is["pnl"],
                   is_max_dd_r=m_is["max_dd"], is_streak=m_is["streak"], is_calmar=m_is["calmar"],
                   oos_n=m_oos["n"], oos_wr=m_oos["wr"], oos_pf=m_oos["pf"], oos_pnl_r=m_oos["pnl"],
                   oos_max_dd_r=m_oos["max_dd"], oos_streak=m_oos["streak"], oos_calmar=m_oos["calmar"],
                   oos_estado=state, n_trades_total=len(trades))
        rows.append(row)
        if sc > -1 and (best is None or sc > best[0]):
            best = (sc, row, trades)
        if (idx + 1) % 20 == 0:
            print(f"  ... {idx + 1}/{len(combos)} combos evaluados")

    df_grid = pd.DataFrame(rows).sort_values("score_is", ascending=False).reset_index(drop=True)
    os.makedirs(OUT_DIR, exist_ok=True)
    csv_path = os.path.join(OUT_DIR, "resultados_rotacion_is_oos.csv")
    df_grid.to_csv(csv_path, index=False)
    print(f"\nGrid completo guardado en {csv_path}")

    if best is None:
        print("\nNINGUN combo alcanzo N_IS>=30 y PnL_IS>0. No hay candidato IS valido.")
        print(df_grid.head(10).to_string(index=False))
        return

    sc, row, trades = best
    print("\n=== COMBO GANADOR (seleccion SOLO-IS) ===")
    for k, v in row.items():
        print(f"  {k}: {v}")

    raw_path = os.path.join(OUT_DIR, "raw_best_combo_trades.csv")
    pd.DataFrame(trades).to_csv(raw_path, index=False)
    print(f"\nTrades del combo ganador guardados en {raw_path}")


if __name__ == "__main__":
    main()
