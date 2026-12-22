#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Keltner en mas monedas (2-oct-2026).

La version anterior usaba 8 monedas, cada una con su SL/TP, elegidos moneda a moneda con datos que
incluyen el ultimo año, asi que su resultado reciente estaba inflado. Aqui se prueba
una alternativa mas dificil de sobreajustar:

  - Universo: monedas de la watchlist que cotizan en Hyperliquid con ese nombre.
  - Señales de Keltner (ventana de 270 velas de 4 h).
  - UN SOLO par SL/TP para todas las monedas, elegido solo con ENTRENAMIENTO (antes de VAL_INI).
  - Monedas incluidas: las que con ese par comun ganan en entrenamiento (n >= 30). Tambien se
    mide la variante con todas.
  - Evaluacion con reglas de cartera (cupo de 3, una posicion por moneda, parcial,
    comisiones, funding) en VALIDACION y en TEST (una sola vez), frente a la config actual y a dos
    controles al azar (moneda al azar, momento al azar), 20 semillas.
  - Robustez: el mismo resultado con los vecinos del par elegido.
"""
from __future__ import annotations

import json
import pickle
import random
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "auditoria"))
sys.path.insert(0, str(ROOT / "scripts" / "divisas"))
import backtest_cupo_sin_tp as bc  # noqa: E402
import backtest_historico_estrategias as bh  # noqa: E402
import retest_multi as rm  # noqa: E402

VAL_INI = pd.Timestamp("2024-10-02")
TEST_INI = pd.Timestamp("2025-10-02")
SL_GRID = [1.5, 2.0, 2.5, 3.0, 3.5, 4.0]
TP_GRID = [2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 14.0]
MIN_N_TRAIN = 30
VAR = bc.VARIANTES["ACTUAL"]
CACHE = ROOT / "scratch" / "keltner_ampliado_senales.pkl"
SALIDA = ROOT / "analisis" / "keltner_universo_ampliado_2026_10_02.json"


def universo():
    w = [a["symbol"] for a in json.load(open(ROOT / "estrategias/watchlist_maestro.json", encoding="utf-8"))["activos"]]
    return [s for s in w if s not in ("MANA", "THETA", "HYPE")]  # no cotizan asi en HL / sin historial


def senales_crudas(syms):
    """Señales con multiplos 1x: sl_d y tp_d valen ATR14, se escalan despues."""
    if CACHE.exists():
        return pickle.load(open(CACHE, "rb"))
    tareas = [("KELTNER", s, {"symbol": s, "sl_multiplier": 1.0, "tp_multiplier": 1.0,
                               "direction": "Ambos (Longs + Shorts)"}, 270, k) for k, s in enumerate(syms)]
    out = {}
    with ProcessPoolExecutor(7) as ex:
        for _, s, sen in ex.map(bc.senales, tareas):
            if sen:
                out[s] = sen
    CACHE.parent.mkdir(exist_ok=True)
    pickle.dump(out, open(CACHE, "wb"))
    return out


def tramo(t):
    return "train" if t < VAL_INI else ("val" if t < TEST_INI else "test")


def por_moneda_secuencial(datos, sym, sen, sl_m, tp_m):
    """Una posicion a la vez en la moneda (sin cupo global). Devuelve [(t, r)]."""
    res, libre = [], None
    for (t, i, d, e, atr, _, _) in sen:
        if libre is not None and t < libre:
            continue
        r, fin = bc.simular(datos, sym, i, d, e, sl_m * atr, tp_m * atr, VAR)
        if r is None:
            continue
        res.append((t, r))
        libre = fin
    return res


def eventos_de(senal_por_moneda, params, orden):
    """params: sym -> (sl_m, tp_m). Prioridad: orden en la lista (como el bot)."""
    ev = defaultdict(list)
    for k, s in enumerate(orden):
        if s not in params or s not in senal_por_moneda:
            continue
        sl_m, tp_m = params[s]
        for (t, i, d, e, atr, _, _) in senal_por_moneda[s]:
            ev[t].append((s, i, d, e, sl_m * atr, tp_m * atr, -k))
    return ev


def resumen_cartera(nombre, ev, datos, uni, semillas=20):
    real = bc.cartera(ev, datos, VAR)
    az_m = [bc.cartera(bc.eventos_azar(ev, datos, uni, random.Random(s)), datos, VAR) for s in range(semillas)]
    az_t = [bc.cartera(rm.eventos_momento_azar(ev, datos, random.Random(100 + s)), datos, VAR) for s in range(semillas)]
    out = {}
    for tr in ("train", "val", "test"):
        r = [x for t, x in real if tramo(t) == tr]
        rr = float(np.mean(r)) if r else float("nan")
        zm = [np.mean([x for t, x in z if tramo(t) == tr] or [np.nan]) for z in az_m]
        zt = [np.mean([x for t, x in z if tramo(t) == tr] or [np.nan]) for z in az_t]
        g = sum(x for x in r if x > 0); p = -sum(x for x in r if x <= 0)
        out[tr] = dict(n=len(r), r_op=round(rr, 3), r_total=round(sum(r), 1), pf=round(g / p, 2) if p else None,
                       azar_moneda=round(float(np.nanmean(zm)), 3), gana_moneda=int(sum(rr > z for z in zm)),
                       azar_momento=round(float(np.nanmean(zt)), 3), gana_momento=int(sum(rr > z for z in zt)))
    print(f"\n  {nombre}")
    for tr, m in out.items():
        print(f"    {tr:<5} n={m['n']:>4} R/op={m['r_op']:+.3f} R={m['r_total']:+6.1f} PF={m['pf']} | "
              f"moneda azar {m['azar_moneda']:+.3f} (gana {m['gana_moneda']}/{semillas}) | "
              f"momento azar {m['azar_momento']:+.3f} (gana {m['gana_momento']}/{semillas})")
    return out


def main():
    syms = universo()
    sen = senales_crudas(syms)
    datos = bc.Datos(list(sen))
    uni = list(datos.df)
    print(f"Universo: {len(uni)} monedas con señales. Tramos: train < {VAL_INI.date()} <= val < {TEST_INI.date()} <= test")

    # 1) Rejilla comun, solo entrenamiento (por moneda, una posicion a la vez)
    rej = {}
    for sl in SL_GRID:
        for tp in TP_GRID:
            por_m = {s: [r for t, r in por_moneda_secuencial(datos, s, sen[s], sl, tp) if tramo(t) == "train"] for s in uni}
            todas = [r for v in por_m.values() for r in v]
            rej[(sl, tp)] = (float(np.mean(todas)) if todas else -9, len(todas), por_m)
    print("\nRejilla en ENTRENAMIENTO (R/op medio, todas las monedas):")
    print("  SL\\TP " + " ".join(f"{tp:>6}" for tp in TP_GRID))
    for sl in SL_GRID:
        print(f"  {sl:<5} " + " ".join(f"{rej[(sl, tp)][0]:+.3f}" for tp in TP_GRID))
    # Elegir por la media del par y sus vecinos inmediatos (menos sensible a un pico)
    def suavizado(sl, tp):
        i, j = SL_GRID.index(sl), TP_GRID.index(tp)
        v = [rej[(SL_GRID[a], TP_GRID[b])][0] for a in range(max(0, i - 1), min(len(SL_GRID), i + 2))
             for b in range(max(0, j - 1), min(len(TP_GRID), j + 2))]
        return float(np.mean(v))
    sl_b, tp_b = max(rej, key=lambda k: suavizado(*k))
    print(f"\nPar elegido (mejor zona en entrenamiento): SL {sl_b} x ATR, TP {tp_b} x ATR "
          f"(R/op train {rej[(sl_b, tp_b)][0]:+.3f}, zona {suavizado(sl_b, tp_b):+.3f})")

    # 2) Monedas que ganan en entrenamiento con ese par
    por_m = rej[(sl_b, tp_b)][2]
    print("\nPor moneda en ENTRENAMIENTO con el par comun:")
    incluidas = []
    for s in uni:
        r = por_m[s]
        ok = len(r) >= MIN_N_TRAIN and np.mean(r) > 0
        if ok:
            incluidas.append(s)
        print(f"  {s:<7} n={len(r):>4} R/op={np.mean(r) if r else float('nan'):+.3f} {'INCLUIDA' if ok else ''}")
    print(f"\nIncluidas: {len(incluidas)} -> {incluidas}")

    # 3) Carteras con cupo 3
    actual = [(c["symbol"], c) for c in bh._validadas("estrategias/keltner_channel_h4/bot_config.json")]
    p_actual = {s: (float(c["sl_multiplier"]), float(c["tp_multiplier"])) for s, c in actual if s in sen}
    print(f"\n{'=' * 100}\nCARTERAS (cupo {bc.CUPO}, parcial, comisiones, funding; 20 semillas por control)")
    res = {
        "actual_8": resumen_cartera(f"ACTUAL ({len(p_actual)} monedas, SL/TP por moneda; OJO: elegidas viendo el ultimo año)",
                                    eventos_de(sen, p_actual, [s for s, _ in actual]), datos, uni),
        "ampliada_incluidas": resumen_cartera(f"AMPLIADA ({len(incluidas)} monedas que ganan en train, SL {sl_b}/TP {tp_b})",
                                              eventos_de(sen, {s: (sl_b, tp_b) for s in incluidas}, incluidas), datos, uni),
        "ampliada_todas": resumen_cartera(f"TODAS ({len(uni)} monedas, SL {sl_b}/TP {tp_b})",
                                          eventos_de(sen, {s: (sl_b, tp_b) for s in uni}, uni), datos, uni),
    }

    # 4) Robustez: vecinos del par elegido, misma lista de monedas
    print(f"\n{'=' * 100}\nROBUSTEZ: vecinos del par elegido (monedas incluidas), R/op en val | test")
    vec = {}
    for sl in SL_GRID:
        for tp in TP_GRID:
            if abs(SL_GRID.index(sl) - SL_GRID.index(sl_b)) <= 1 and abs(TP_GRID.index(tp) - TP_GRID.index(tp_b)) <= 1:
                real = bc.cartera(eventos_de(sen, {s: (sl, tp) for s in incluidas}, incluidas), datos, VAR)
                v = [x for t, x in real if tramo(t) == "val"]; te = [x for t, x in real if tramo(t) == "test"]
                vec[f"{sl}/{tp}"] = (round(float(np.mean(v)), 3), round(float(np.mean(te)), 3))
                print(f"  SL {sl} / TP {tp}: val {np.mean(v):+.3f} (n={len(v)}) | test {np.mean(te):+.3f} (n={len(te)})")

    SALIDA.write_text(json.dumps(dict(par=[sl_b, tp_b], incluidas=incluidas, carteras=res, vecinos=vec,
                                      rejilla_train={f"{k[0]}/{k[1]}": round(v[0], 4) for k, v in rej.items()}),
                                 indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\nGuardado en {SALIDA}")


if __name__ == "__main__" and "--escribir" not in sys.argv:
    main()


# ═══════════════════════ Escritura de la config elegida (2-oct-2026) ═══════════════════════
# Entre los pares honestos (todos elegidos en entrenamiento) los resultados de val/test son
# equivalentes en R total; se despliega SL 2,5 / TP 6: mejor acierto en entrenamiento (48%),
# dentro de la regla de acierto >= 38% del protocolo, y drawdown moderado. El par de TP 14
# tenia un acierto del 31% y un drawdown de 35 R en entrenamiento.
SL_FINAL, TP_FINAL = 2.5, 6.0


def metricas_tramo(r):
    r = np.array(r)
    if len(r) == 0:
        return dict(n=0)
    st = mx = 0
    for x in r:
        st = st + 1 if x <= 0 else 0
        mx = max(mx, st)
    cum = np.cumsum(r)
    dd = float((np.maximum.accumulate(cum) - cum).max())
    g, p = r[r > 0].sum(), -r[r <= 0].sum()
    return dict(n=int(len(r)), wr=round(float((r > 0).mean()) * 100, 1), pf=round(float(g / p), 2) if p else None,
                r=round(float(r.sum()), 2), dd=round(dd, 2), racha=int(mx),
                calmar=round(float(r.sum()) / dd, 2) if dd > 0 else None)


def escribir_config():
    import csv
    sen = senales_crudas(universo())
    datos = bc.Datos(list(sen))
    ruta = ROOT / "estrategias/keltner_channel_h4/bot_config.json"
    cfg = json.load(open(ruta, encoding="utf-8"))
    pares = {c["symbol"]: c.get("binance_pair", f"{c['symbol']}USDT") for c in cfg["coins"]}
    coins, filas = [], []
    for s in universo():
        if s not in sen:
            continue
        res = por_moneda_secuencial(datos, s, sen[s], SL_FINAL, TP_FINAL)
        m = {tr: metricas_tramo([x for t, x in res if tramo(t) == tr]) for tr in ("train", "val", "test")}
        ok = m["train"]["n"] >= MIN_N_TRAIN and m["train"]["r"] > 0
        estado = (f"VALIDADA 2026-10-02 (universo ampliado: SL/TP comunes elegidos solo con entrenamiento < {VAL_INI.date()}; "
                  f"moneda incluida por ganar en entrenamiento con n >= {MIN_N_TRAIN}; cartera validada con cupo 3 frente a "
                  f"moneda y momento al azar, ver analisis/KELTNER_UNIVERSO_AMPLIADO_2026_10_02.md)") if ok else \
                 (f"DESCARTADA 2026-10-02 (universo ampliado): no gana en entrenamiento con SL {SL_FINAL}/TP {TP_FINAL} "
                  f"(n={m['train']['n']}, R={m['train'].get('r')})")
        t = m["test"]
        coins.append({"symbol": s, "binance_pair": pares.get(s, f"{s}USDT"), "estado_oos": estado,
                      "direction": "Ambos (Longs + Shorts)", "ema_filter_200": True,
                      "sl_multiplier": SL_FINAL, "tp_multiplier": TP_FINAL, "timeout_bars_h4": 0,
                      "oos_wr": t.get("wr"), "oos_pf": t.get("pf"), "oos_pnl_r": t.get("r"), "oos_max_dd_r": t.get("dd"),
                      "oos_max_streak": t.get("racha"), "oos_calmar": t.get("calmar"), "oos_trades": t.get("n"),
                      "historia_empalmada": False, "metricas_2026_10_02": m})
        filas.append([s, "VALIDADA" if ok else "DESCARTADA", "Ambos (Longs + Shorts)", "EMA(200) obligatorio",
                      SL_FINAL, TP_FINAL, "Sin Timeout", m["train"]["n"], m["train"].get("wr"), m["train"].get("pf"),
                      m["train"].get("r"), m["val"]["n"], m["val"].get("wr"), m["val"].get("pf"), m["val"].get("r"),
                      t.get("n"), t.get("wr"), t.get("pf"), t.get("r"), t.get("dd"), t.get("racha"), t.get("calmar")])
    val = [c for c in coins if c["estado_oos"].startswith("VALIDADA")]
    cfg.update({"audit_version": "universo_ampliado_2026_10_02",
                "metodologia": (f"Un solo par SL/TP para todas las monedas, elegido solo con entrenamiento (< {VAL_INI.date()}); "
                                f"validacion {VAL_INI.date()}..{TEST_INI.date()} y test ciego desde {TEST_INI.date()}. "
                                "Cartera con las reglas reales (cupo 3, parcial, comisiones, funding) frente a dos controles "
                                "al azar. Las metricas oos_* de cada moneda son las del test, moneda a moneda y sin cupo."),
                "total_monedas": len(coins), "monedas_validadas_riskfilter": len(val),
                "monedas_descartadas_riskfilter": len(coins) - len(val), "coins": coins})
    for k in ("total_pnl_oos_validadas_r", "wr_medio_oos_validadas", "max_dd_medio_oos_validadas_r", "calmar_medio_oos_validadas"):
        cfg.pop(k, None)
    ruta.write_text(json.dumps(cfg, indent=1, ensure_ascii=False), encoding="utf-8")
    with open(ROOT / "estrategias/keltner_channel_h4/monedas_validadas_y_descartadas.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Moneda", "Estado", "Dirección", "Filtro EMA", "Multiplicador SL", "Multiplicador TP", "Gestión Salida",
                    "Train Trades", "Train WR (%)", "Train PF", "Train PnL (R)", "Val Trades", "Val WR (%)", "Val PF",
                    "Val PnL (R)", "Test Trades", "Test WR (%)", "Test PF", "Test PnL (R)", "Test MaxDD (R)",
                    "Test MaxStreak", "Test Calmar"])
        w.writerows(filas)
    print(f"Config escrita: {len(val)} validadas de {len(coins)} -> {[c['symbol'] for c in val]}")


if __name__ == "__main__" and "--escribir" in sys.argv:
    escribir_config()
