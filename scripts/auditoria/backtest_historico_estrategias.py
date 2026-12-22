#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Backtest historico completo, estrategia a estrategia, con el codigo de señal y la ventana
de velas de cada una. Construido el
2026-09-30 para comprobar con todo el historial:
  - ¿las entradas baten a entrar al azar? (control: misma moneda, misma direccion, mismo año)
  - ¿que pasa con TP mas lejos, sin TP, sin parcial o saliendo solo por tiempo?
  - ¿se sostiene en años bajistas (2018, 2022) y con BTC por debajo de su EMA200 D1?

Resultados en R (1R = distancia al SL en la entrada), comisiones 0.05%/lado incluidas. Una
posicion por moneda y estrategia a la vez; sin cupo global de cartera.

Uso: python scripts/auditoria/backtest_historico_estrategias.py [--solo CCI_MULTI,RAMP] [--workers 8]
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "divisas"))
sys.path.insert(0, str(ROOT / "scripts" / "auditoria"))
sys.path.insert(0, str(ROOT / "scratch"))

D4 = ROOT / "scratch" / "data_4h"
D1 = ROOT / "scratch" / "data_1d"
SALIDA = ROOT / "analisis" / "backtest_historico_estrategias_resultados.json"
FEE = 0.0005           # por lado (taker 0.045% + algo de deslizamiento)
MAX_SIN_TIMEOUT = 500  # tope de vida si la estrategia no tiene timeout (500 velas)
N_AZAR = 10            # entradas aleatorias por cada señal real
PARTIAL_FRAC, PARTIAL_SIZE = 0.67, 0.5


# ═══════════════════════════════════ Datos ══════════════════════════════════════════════════════

def cargar(sym: str, tf: str):
    if tf == "4h":
        rutas = [D4 / f"{sym}_4h.csv", D4 / f"{sym}USDT_4h.csv"]
        if sym == "RENDER":
            rutas.append(D4 / "RNDRUSDT_4h.csv")
        if sym == "POL":
            rutas.append(D4 / "MATICUSDT_4h.csv")  # POL se guarda con el nombre antiguo
    else:
        rutas = [D1 / f"{sym}USDT_1d.csv"]
    # Puede haber dos ficheros de la misma moneda: el antiguo (SYM_4h.csv, sin actualizar) y el
    # actualizado cada dia (SYMUSDT_4h.csv). Se unen: historia del primero, velas
    # recientes del segundo.
    partes = []
    for r in rutas:
        if r.exists():
            df = pd.read_csv(r)
            df.columns = [c.lower() for c in df.columns]
            if "open_time" in df.columns:
                df["dt"] = pd.to_datetime(df["open_time"])
            elif "timestamp" in df.columns:
                df["dt"] = pd.to_datetime(df["timestamp"], unit="ms")
            else:
                df["dt"] = pd.to_datetime(df[df.columns[0]])
            partes.append(df[["dt", "open", "high", "low", "close", "volume"]].dropna())
    if partes:
        df = pd.concat(partes).drop_duplicates("dt", keep="last").sort_values("dt").reset_index(drop=True)
        return df
    return None


def regimen_btc():
    """dia -> True si el cierre D1 previo de BTC estaba por encima de su EMA200 D1."""
    btc = cargar("BTC", "4h")
    d = btc.set_index("dt")["close"].resample("1D").last().dropna()
    ema = d.ewm(span=200, adjust=False).mean()
    bull = (d > ema).shift(1).fillna(True)
    return {k.strftime("%Y-%m-%d"): bool(v) for k, v in bull.items()}


def atr_rma(df, n=14):
    c1 = df["close"].shift(1)
    tr = pd.concat([df["high"] - df["low"], (df["high"] - c1).abs(), (df["low"] - c1).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean().to_numpy()


def atr_sma(df, n=14):
    c1 = df["close"].shift(1)
    tr = pd.concat([df["high"] - df["low"], (df["high"] - c1).abs(), (df["low"] - c1).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean().to_numpy()


# ═══════════════════════════════════ Estrategias ════════════════════════════════════════

CONFIG_OVERRIDE = {}  # ruta relativa de config en vivo -> ruta alternativa (para validar configs candidatas)


def _validadas(rel):
    cfg = json.load(open(ROOT / CONFIG_OVERRIDE.get(rel, rel), encoding="utf-8"))
    return [c for c in cfg.get("coins", []) if "VALIDADA" in c.get("estado_oos", "")]


def definir_estrategias():
    """Cada entrada: tf, ventana (velas que descarga el bot), timeout en vivo, timeout validado,
    parcial en vivo, lista de (symbol, cfg_moneda)."""
    cci_sa = json.load(open(ROOT / "estrategias/claude/config_cci_validadas_por_moneda.json", encoding="utf-8"))
    pvoe = {"park_quant_low": 0.34, "mom_accel": 1.25, "vol_mult": 1.39, "direction_mode": "both",
            "trend_filter": True, "sl_mult": 0.96, "tp_mult": 1.06, "max_bars": 15}
    pvoe_univ = ['ADA', 'APT', 'ARB', 'ATOM', 'AVAX', 'BNB', 'DOGE', 'DOT', 'ETH', 'INJ', 'LINK', 'LTC', 'OP',
                 'POL', 'RENDER', 'SAND', 'SNX', 'STX', 'SUI', 'TAO', 'UNI', 'HYPE', 'BTC']
    watch = [a["symbol"] for a in json.load(open(ROOT / "estrategias/watchlist_maestro.json", encoding="utf-8"))["activos"]]
    return {
        "CCI_STANDALONE": dict(tf="4h", ventana=540, timeout_vivo=None, timeout_valid=None, parcial=True,
                               monedas=[(s, c) for s, c in cci_sa.items()]),
        # Mismo bot con la ventana ampliada a 120 dias: el bot real descarga 90 dias (540 velas) y
        # exige max(ema,cci,20)*3+20 -> con EMA200 son 620 y esas monedas no dan señal nunca.
        "CCI_STANDALONE_VENTANA_120D": dict(tf="4h", ventana=720, timeout_vivo=None, timeout_valid=None, parcial=True,
                                            monedas=[(s, c) for s, c in cci_sa.items()]),
        "CCI_MULTI": dict(tf="4h", ventana=270, timeout_vivo=None, timeout_valid=None, parcial=True,
                          monedas=[(c["symbol"], c) for c in _validadas("estrategias/metodo_antiguo/cci_ema_momentum_4h/bot_config.json")]),
        "KELTNER": dict(tf="4h", ventana=270, timeout_vivo=None, timeout_valid=None, parcial=True,
                        monedas=[(c["symbol"], c) for c in _validadas("estrategias/keltner_channel_h4/bot_config.json")]),
        "KERM": dict(tf="4h", ventana=270, timeout_vivo=None, timeout_valid=12, parcial=True,
                     monedas=[(c["symbol"], c) for c in _validadas("estrategias/metodo_antiguo/kerm_efficiency_momentum_4h/bot_config.json")]),
        "DONCHIAN": dict(tf="1d", ventana=230, timeout_vivo=None, timeout_valid=20, parcial=True,
                         monedas=[(c["symbol"], c) for c in _validadas("estrategias/metodo_antiguo/donchian_breakout_d1/bot_config.json")]),
        "PVOE": dict(tf="4h", ventana=540, timeout_vivo=15, timeout_valid=15, parcial=False,
                     monedas=[(s, pvoe) for s in pvoe_univ]),
        "RAMP": dict(tf="4h", ventana=270, timeout_vivo=16, timeout_valid=16, parcial=True,
                     monedas=[(s, None) for s in watch]),
    }


def generar_senales(estrategia, sym, cfg_m, df, ventana, bull_por_dia):
    """Llama a la funcion de señal vela a vela con su ventana."""
    import hyperliquid_multi_signals as ms
    import hyperliquid_cci_signals as cs
    out = []
    n = len(df)
    if estrategia == "PVOE":
        import miner_nueva_estrategia_btc as miner
    for i in range(ventana - 1, n):
        w = df.iloc[i - ventana + 1:i + 1].reset_index(drop=True)
        if estrategia.startswith("CCI_STANDALONE"):
            cands = cs.compute_candidates({sym: w}, {sym: cfg_m})
            c = cands[0] if cands else None
        elif estrategia == "PVOE":
            f = miner.precalcular_indicadores(w)
            l, s = miner.build_signals(f, "PVOE", cfg_m)
            j = len(f) - 1
            ls, ss = bool(l[j]), bool(s[j])
            if ls and not bull_por_dia.get(df["dt"].iloc[i].strftime("%Y-%m-%d"), True):
                ls = False
            if not (ls or ss):
                continue
            atr = float(f["atr"].iloc[j]); price = float(f["close"].iloc[j])
            if not np.isfinite(atr) or atr <= 0 or cfg_m["sl_mult"] * atr > price * 0.25:
                continue
            dsign = 1 if ls else -1
            out.append((i, dsign, price, cfg_m["sl_mult"] * atr, cfg_m["tp_mult"] * atr))
            continue
        else:
            fn = {"CCI_MULTI": ms.cci_signal, "KELTNER": ms.keltner_signal, "KERM": ms.kerm_signal,
                  "DONCHIAN": ms.donchian_signal}[estrategia]
            c = fn(w, cfg_m) if len(w) >= 210 else None
        if c is None:
            continue
        dsign = 1 if c.direction == "LONG" else -1
        out.append((i, dsign, float(c.entry_price), abs(c.entry_price - c.sl_price), abs(c.tp_price - c.entry_price)))
    return out


# ═══════════════════════════════════ Simulacion ═════════════════════════════════════════════════

def simular(h, l, c, i, d, e, sl_d, tp_d, parcial, timeout, usar_sl=True, usar_tp=True):
    n = len(c)
    fin = min(n - 1, i + (timeout if timeout else MAX_SIN_TIMEOUT))
    if fin <= i:
        return None, i
    sl = e - d * sl_d; tp = e + d * tp_d; tpp = e + d * PARTIAL_FRAC * tp_d
    rem, pnl, hecho = 1.0, 0.0, False
    j = i
    for j in range(i + 1, fin + 1):
        hi, lo = h[j], l[j]
        if usar_sl and ((d == 1 and lo <= sl) or (d == -1 and hi >= sl)):
            pnl += rem * d * (sl - e); rem = 0.0; break
        if usar_tp and parcial and not hecho and ((d == 1 and hi >= tpp) or (d == -1 and lo <= tpp)):
            pnl += PARTIAL_SIZE * d * (tpp - e); rem = 1.0 - PARTIAL_SIZE; hecho = True
        if usar_tp and ((d == 1 and hi >= tp) or (d == -1 and lo <= tp)):
            pnl += rem * d * (tp - e); rem = 0.0; break
    if rem > 0:
        pnl += rem * d * (c[j] - e)
    return (pnl - 2 * FEE * e) / sl_d, j


def variantes(est):
    t_def = est["timeout_vivo"] or (20 if est["tf"] == "1d" else 30)
    v = {
        "ACTUAL": dict(tp=1.0, parcial=est["parcial"], timeout=est["timeout_vivo"]),
        "SIN_PARCIAL": dict(tp=1.0, parcial=False, timeout=est["timeout_vivo"]),
        "TP_x1.5": dict(tp=1.5, parcial=est["parcial"], timeout=est["timeout_vivo"]),
        "TP_x2": dict(tp=2.0, parcial=est["parcial"], timeout=est["timeout_vivo"]),
        f"SIN_TP_{t_def}v": dict(tp=None, parcial=False, timeout=t_def),
        f"SOLO_TIEMPO_{t_def}v": dict(tp=None, parcial=False, timeout=t_def, sin_sl=True),
    }
    if est["timeout_valid"] and est["timeout_valid"] != est["timeout_vivo"]:
        v[f"CON_TIMEOUT_VALIDADO_{est['timeout_valid']}v"] = dict(tp=1.0, parcial=est["parcial"], timeout=est["timeout_valid"])
    return v


def procesar_moneda(args):
    estrategia, est, sym, cfg_m, senales, bull_por_dia, semilla = args
    df = cargar(sym, est["tf"])
    if df is None or len(df) < est["ventana"] + 50:
        return estrategia, sym, None, []
    t0 = time.time()
    if senales is None:
        senales = generar_senales(estrategia, sym, cfg_m, df, est["ventana"], bull_por_dia)
    h, l, c = df["high"].to_numpy(), df["low"].to_numpy(), df["close"].to_numpy()
    atr = atr_sma(df) if estrategia == "RAMP" else atr_rma(df)
    dts = df["dt"].dt.strftime("%Y-%m-%d").to_numpy()
    anios = df["dt"].dt.year.to_numpy()
    filas = []
    for nombre, v in variantes(est).items():
        ultimo_fin = -1
        for (i, d, e, sl_d, tp_d) in senales:
            if i <= ultimo_fin:
                continue  # ya hay posicion abierta en esta moneda (como el bot)
            tpd = tp_d * v["tp"] if v["tp"] else tp_d
            r, j = simular(h, l, c, i, d, e, sl_d, tpd, v["parcial"], v["timeout"],
                           usar_sl=not v.get("sin_sl"), usar_tp=v["tp"] is not None)
            if r is None:
                continue
            ultimo_fin = j
            filas.append((nombre, int(anios[i]), bull_por_dia.get(dts[i], True), d, round(r, 4)))
    # Control al azar: misma moneda, misma direccion, mismo año, mismos multiplos de ATR, reglas ACTUAL
    rng = random.Random(semilla)
    idx_por_anio = defaultdict(list)
    for k in range(est["ventana"], len(df) - 2):
        if np.isfinite(atr[k]) and atr[k] > 0:
            idx_por_anio[int(anios[k])].append(k)
    todas = variantes(est)
    va = todas["ACTUAL"]
    nombre_sin_tp = next(k for k in todas if k.startswith("SIN_TP"))
    vs = todas[nombre_sin_tp]
    for (i, d, e, sl_d, tp_d) in senales:
        if not (np.isfinite(atr[i]) and atr[i] > 0):
            continue
        m_sl, m_tp = sl_d / atr[i], tp_d / atr[i]
        pool = idx_por_anio.get(int(anios[i]))
        if not pool:
            continue
        for _ in range(N_AZAR):
            k = rng.choice(pool)
            r, _j = simular(h, l, c, k, d, c[k], m_sl * atr[k], m_tp * atr[k], va["parcial"], va["timeout"])
            if r is not None:
                filas.append(("AZAR", int(anios[k]), bull_por_dia.get(dts[k], True), d, round(r, 4)))
            # mismo punto de entrada al azar, pero con la salida SIN TP: separa "quitar el TP mejora
            # la estrategia" de "quitar el TP solo cabalga la subida del mercado"
            r2, _j = simular(h, l, c, k, d, c[k], m_sl * atr[k], m_tp * atr[k], False, vs["timeout"], usar_tp=False)
            if r2 is not None:
                filas.append((f"AZAR_{nombre_sin_tp}", int(anios[k]), bull_por_dia.get(dts[k], True), d, round(r2, 4)))
    info = dict(n_velas=len(df), desde=str(df["dt"].iloc[0].date()), hasta=str(df["dt"].iloc[-1].date()),
                n_senales=len(senales), seg=round(time.time() - t0, 1))
    return estrategia, sym, info, filas


# ═══════════════════════════════════ RAMP (seccion cruzada) ═════════════════════════════════════

def ramp_trozo(args):
    import hyperliquid_ramp_signals as rs
    tiempos, simbolos = args
    datos = {s: cargar(s, "4h") for s in simbolos}
    datos = {s: d for s, d in datos.items() if d is not None}
    pos = {s: pd.Index(d["dt"]) for s, d in datos.items()}
    out = defaultdict(list)
    for t in tiempos:
        coin_data = {}
        for s, d in datos.items():
            k = pos[s].searchsorted(t, side="right") - 1
            if k < 0 or d["dt"].iloc[k] != t:
                continue
            ancho = 1560 if s == "BTC" else 270
            if k + 1 < 130:
                continue
            coin_data[s] = d.iloc[max(0, k - ancho + 1):k + 1].reset_index(drop=True)
        if "BTC" not in coin_data or len(coin_data) < 6:
            continue
        for cnd in rs.compute_candidates(coin_data):
            k = pos[cnd.symbol].searchsorted(t, side="right") - 1
            out[cnd.symbol].append((int(k), 1 if cnd.direction == "LONG" else -1, float(cnd.entry_price),
                                    abs(cnd.entry_price - cnd.sl_price), abs(cnd.tp_price - cnd.entry_price)))
    return dict(out)


# ═══════════════════════════════════ Informe ════════════════════════════════════════════════════

def metricas(rs):
    if not rs:
        return dict(n=0)
    a = np.array(rs)
    g, p = a[a > 0].sum(), -a[a <= 0].sum()
    return dict(n=len(a), wr=round((a > 0).mean() * 100, 1), pf=round(g / p, 2) if p > 0 else None,
                r_media=round(a.mean(), 3), r_total=round(a.sum(), 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo", default="")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--cfg-cci-multi", default="", help="config alternativa de CCI MULTI a validar")
    ap.add_argument("--cfg-donchian", default="", help="config alternativa de DONCHIAN a validar")
    ap.add_argument("--salida", default="", help="json de resultados (por defecto el de siempre)")
    args = ap.parse_args()
    global SALIDA
    if args.salida:
        SALIDA = ROOT / args.salida
    if args.cfg_cci_multi:
        CONFIG_OVERRIDE["estrategias/metodo_antiguo/cci_ema_momentum_4h/bot_config.json"] = args.cfg_cci_multi
    if args.cfg_donchian:
        CONFIG_OVERRIDE["estrategias/metodo_antiguo/donchian_breakout_d1/bot_config.json"] = args.cfg_donchian
    ests = definir_estrategias()
    if args.solo:
        ests = {k: v for k, v in ests.items() if k in args.solo.split(",")}
    bull = regimen_btc()

    tareas = []
    senales_ramp = {}
    if "RAMP" in ests:
        simbolos = [s for s, _ in ests["RAMP"]["monedas"] if cargar(s, "4h") is not None]
        btc = cargar("BTC", "4h")
        tiempos = list(btc["dt"].iloc[1560:])
        trozos = [tiempos[k::args.workers * 4] for k in range(args.workers * 4)]
        print(f"RAMP: {len(simbolos)} monedas con datos, {len(tiempos)} velas, {len(trozos)} trozos...", flush=True)
        with ProcessPoolExecutor(args.workers) as ex:
            for parcial in ex.map(ramp_trozo, [(t, simbolos) for t in trozos]):
                for s, lst in parcial.items():
                    senales_ramp.setdefault(s, []).extend(lst)
        for s in senales_ramp:
            senales_ramp[s].sort()
        print(f"RAMP: {sum(len(v) for v in senales_ramp.values())} señales", flush=True)

    for nombre, est in ests.items():
        for k, (sym, cfg_m) in enumerate(est["monedas"]):
            sen = senales_ramp.get(sym, []) if nombre == "RAMP" else None
            tareas.append((nombre, est, sym, cfg_m, sen, bull, hash((nombre, sym)) & 0xFFFF))

    filas_por_est = defaultdict(list)
    cobertura = defaultdict(dict)
    t0 = time.time()
    with ProcessPoolExecutor(args.workers) as ex:
        for k, (nombre, sym, info, filas) in enumerate(ex.map(procesar_moneda, tareas), 1):
            cobertura[nombre][sym] = info
            filas_por_est[nombre].extend(filas)
            if k % 20 == 0:
                print(f"  {k}/{len(tareas)} monedas procesadas ({time.time() - t0:.0f}s)", flush=True)

    resultado = {}
    for nombre, filas in filas_por_est.items():
        por = defaultdict(list); por_anio = defaultdict(list); por_reg = defaultdict(list)
        for (var, anio, bull_e, d, r) in filas:
            por[var].append(r)
            if var in ("ACTUAL", "AZAR"):
                por_anio[(var, anio)].append(r)
                por_reg[(var, "BTC_alcista" if bull_e else "BTC_bajista")].append(r)
        resultado[nombre] = dict(
            cobertura={s: i for s, i in cobertura[nombre].items()},
            variantes={v: metricas(rs) for v, rs in por.items()},
            por_anio={f"{v}|{a}": metricas(rs) for (v, a), rs in sorted(por_anio.items())},
            por_regimen={f"{v}|{g}": metricas(rs) for (v, g), rs in por_reg.items()},
        )
    SALIDA.write_text(json.dumps(resultado, indent=1, ensure_ascii=False), encoding="utf-8")

    for nombre, res in resultado.items():
        cob = res["cobertura"]
        con = [s for s, i in cob.items() if i]; sin = [s for s, i in cob.items() if not i]
        print(f"\n{'=' * 96}\n{nombre}: {len(con)} monedas con datos, {len(sin)} sin datos {sin[:12]}{'...' if len(sin) > 12 else ''}")
        print(f"  señales generadas: {sum(i['n_senales'] for i in cob.values() if i)}")
        for v, m in res["variantes"].items():
            if m.get("n"):
                print(f"  {v:<28} n={m['n']:>5}  WR={m['wr']:5.1f}%  PF={m['pf']}  R/op={m['r_media']:+.3f}  R total={m['r_total']:+.1f}")
        print("  por año (ACTUAL vs AZAR, R/op):")
        anios = sorted({k.split("|")[1] for k in res["por_anio"]})
        for a in anios:
            ma, mz = res["por_anio"].get(f"ACTUAL|{a}", {}), res["por_anio"].get(f"AZAR|{a}", {})
            if ma.get("n"):
                print(f"    {a}: real n={ma['n']:>4} R/op={ma['r_media']:+.3f} PF={ma['pf']}  | azar R/op={mz.get('r_media', float('nan')):+.3f} PF={mz.get('pf')}")
        for g in ("BTC_alcista", "BTC_bajista"):
            ma, mz = res["por_regimen"].get(f"ACTUAL|{g}", {}), res["por_regimen"].get(f"AZAR|{g}", {})
            if ma.get("n"):
                print(f"  {g}: real n={ma['n']} R/op={ma['r_media']:+.3f} PF={ma['pf']}  | azar R/op={mz.get('r_media', float('nan')):+.3f} PF={mz.get('pf')}")
    print(f"\nResultados completos: {SALIDA}")


if __name__ == "__main__":
    main()
