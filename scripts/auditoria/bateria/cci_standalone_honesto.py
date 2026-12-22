#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CCI standalone: cuanto se puede esperar de verdad (23-oct-2026).

Problema: la config antigua (estrategias/cci_ema_4h/config_cci_validadas_por_moneda.json, 2-sep) eligio
los parametros de cada moneda en IS 2020-07..2024-01 y luego se quedo SOLO con las monedas que salian bien en OOS
2024-01..2026-09 (PF >= 1,15). Ese filtro mira el futuro: el val (2024-10..2025-10) y el test (2025-10..) de nuestros
backtests quedan dentro del periodo usado para elegir monedas, asi que la referencia +0,237 R/op esta inflada (mismo
fallo que tenia CCI MULTI).

Prueba honesta (reglas fijadas ANTES de ejecutar):
  - Señal (CCI de TradingView cruzando el umbral, filtro EMA
    opcional, ATR de Wilder 14, SL = sl x ATR, sin señal si el SL supera el 25 % del precio) y salida: sin TP,
    stop o cierre a las 30 velas de 4 h. Comision 0,05 % por lado y funding 0,01 %/8 h como en el resto de pruebas.
  - Universo: todas las monedas de universo_cci_hyperliquid.json con velas de 4 h desde antes del 2022-10-01 (2 años de
    entrenamiento como minimo).
  - Rejilla por moneda: CCI 20/30/40/50 x umbral 100/125/150/175/200 x EMA 0/50/100/200 x SL 1,5/2/2,5/3 x direccion
    ambos/solo largos/solo cortos (960 combinaciones). Se elige en cada moneda la de mayor t (media/desv x raiz(n)) en
    ENTRENAMIENTO (< 2024-10-02) con n >= 30. Nada de val ni test interviene en la eleccion.
  - Carteras con el cupo real (2, una posicion por moneda, prioridad |CCI|):
      A) todas las monedas con su mejor combinacion de entrenamiento
      B) solo las monedas cuya combinacion elegida tiene PF >= 1,15 en entrenamiento (el mismo filtro del 2-sep, pero
         con datos de entrenamiento)
      C) la config antigua (34 monedas, elegidas mirando el OOS) sobre los mismos datos: referencia inflada
  - Control de A y B: mismas velas, misma direccion y mismo SL en ATR, moneda al azar del universo (20 sorteos).
Uso: python cci_standalone_honesto.py
"""
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parent))
import motor as M  # noqa: E402
import backtest_historico_estrategias as bh  # noqa: E402

ROOT = M.ROOT
FEE = 0.0005
FUNDING_H = 0.0001 / 8
VELAS = 30
CUPO = 2
INICIO_MAX = pd.Timestamp("2022-10-01")
CORTE_TRAIN = pd.Timestamp("2024-10-02")
R_CCI = [20, 30, 40, 50]
R_THR = [100.0, 125.0, 150.0, 175.0, 200.0]
R_EMA = [0, 50, 100, 200]
R_SL = [1.5, 2.0, 2.5, 3.0]
R_DIR = ["ambos", "largos", "cortos"]
SEMILLAS = 20
SALIDA = ROOT / "analisis" / "bateria_2026_10" / "cci_standalone_honesto.json"


def cargar(sym):
    d = bh.cargar(sym, "4h")
    if d is None:
        for carpeta in ("data_4h_candidatos_cci", "data_4h_hyperliquid"):
            p = ROOT / "scratch" / carpeta / f"{sym}_4h.csv"
            if p.exists():
                x = pd.read_csv(p)
                t = (pd.to_datetime(x["timestamp"], unit="ms") if "timestamp" in x
                     else pd.to_datetime(x["dt"], utc=True).dt.tz_localize(None))
                d = pd.DataFrame({"dt": t, "open": x["open"], "high": x["high"],
                                  "low": x["low"], "close": x["close"]}).dropna()
                break
    if d is None:
        return None
    d = d.drop_duplicates("dt").sort_values("dt").reset_index(drop=True)
    d["dt"] = pd.to_datetime(d["dt"]).dt.tz_localize(None) if getattr(d["dt"].dt, "tz", None) else d["dt"]
    return d


def cci_tv(d, n):
    tp = (d["high"] + d["low"] + d["close"]) / 3.0
    m = tp.rolling(n).mean()
    mad = (tp - m).abs().rolling(n).mean()
    return ((tp - m) / (0.015 * mad + 1e-10)).to_numpy()


def atr_wilder(d, n=14):
    c1 = d["close"].shift(1)
    tr = pd.concat([d["high"] - d["low"], (d["high"] - c1).abs(), (d["low"] - c1).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1.0 / n, adjust=False).mean().to_numpy()


class Moneda:
    """Resultado de entrar en cada vela (por SL y direccion), salida sin TP a 30 velas."""

    def __init__(self, sym, d):
        self.sym, self.d = sym, d
        self.t = d["dt"].to_numpy()
        h, l, c = (d[k].to_numpy(float) for k in ("high", "low", "close"))
        self.c = c
        self.atr = atr_wilder(d)
        n = len(c)
        self.cci = {k: cci_tv(d, k) for k in R_CCI}
        self.ema = {k: d["close"].ewm(span=k, adjust=False).mean().to_numpy() for k in R_EMA if k}
        self.r, self.fin = {}, {}
        idx = np.arange(n - VELAS)
        Lw = sliding_window_view(l[1:], VELAS)[:n - VELAS]
        Hw = sliding_window_view(h[1:], VELAS)[:n - VELAS]
        cfin = c[idx + VELAS]
        for sl in R_SL:
            dist = sl * self.atr[idx]
            for dd in (1, -1):
                stop = c[idx] - dd * dist
                toca = (Lw <= stop[:, None]) if dd == 1 else (Hw >= stop[:, None])
                hay = toca.any(axis=1)
                j = np.where(hay, toca.argmax(axis=1) + 1, VELAS)
                bruto = np.where(hay, -1.0, dd * (cfin - c[idx]) / np.where(dist > 0, dist, np.nan))
                coste = (2 * FEE + j * 4 * FUNDING_H) * c[idx] / np.where(dist > 0, dist, np.nan)
                r = np.full(n, np.nan)
                r[idx] = bruto - coste
                f = np.full(n, n - 1)
                f[idx] = idx + j
                self.r[(sl, dd)], self.fin[(sl, dd)] = r, f
        self.warm = {(k, e): max(e, k, 20) * 3 + 20 for k in R_CCI for e in R_EMA}

    def senales(self, k, thr, e, sl, direc):
        """[(i, d, |cci|)] con la logica de compute_candidates."""
        cc = self.cci[k]
        prev = np.r_[np.nan, cc[:-1]]
        arriba = (prev <= thr) & (cc > thr)
        abajo = (prev >= -thr) & (cc < -thr)
        if e:
            arriba &= self.c > self.ema[e]
            abajo &= self.c < self.ema[e]
        if direc == "cortos":
            arriba[:] = False
        if direc == "largos":
            abajo[:] = False
        ok = np.isfinite(self.atr) & (self.atr > 0) & (sl * self.atr <= 0.25 * self.c)
        ok[:self.warm[(k, e)]] = False
        out = [(int(i), 1, abs(cc[i])) for i in np.where(arriba & ok)[0]]
        out += [(int(i), -1, abs(cc[i])) for i in np.where(abajo & ok & ~arriba)[0]]
        return sorted(out)

    def secuencial(self, sen, sl, hasta=None):
        """Una posicion a la vez en la moneda. R de las operaciones (hasta = indice limite de entrada)."""
        res, libre = [], 0
        for i, dd, _ in sen:
            if hasta is not None and i >= hasta:
                break
            if i < libre:
                continue
            r = self.r[(sl, dd)][i]
            if not np.isfinite(r):
                continue
            res.append(r)
            libre = self.fin[(sl, dd)][i]
        return res


def t_stat(rs):
    a = np.array(rs)
    return a.mean() / a.std(ddof=1) * np.sqrt(len(a)) if len(a) > 1 and a.std(ddof=1) > 0 else -np.inf


def pf(rs):
    a = np.array(rs)
    g, p = a[a > 0].sum(), -a[a < 0].sum()
    return g / p if p > 0 else np.inf


def elegir(m):
    hasta = int(np.searchsorted(m.t, np.datetime64(CORTE_TRAIN)))
    mejor = None
    for k in R_CCI:
        for thr in R_THR:
            for e in R_EMA:
                for direc in R_DIR:
                    for sl in R_SL:
                        rs = m.secuencial(m.senales(k, thr, e, sl, direc), sl, hasta)
                        if len(rs) < 30:
                            continue
                        ts = t_stat(rs)
                        if mejor is None or ts > mejor[0]:
                            mejor = (ts, dict(cci=k, thr=thr, ema=e, sl=sl, dir=direc), len(rs), pf(rs), float(np.sum(rs)))
    return mejor


def config_vivo():
    cfg = json.load(open(ROOT / "estrategias/cci_ema_4h/config_cci_validadas_por_moneda.json", encoding="utf-8"))
    out = {}
    for s, c in cfg.items():
        direc = "largos" if "LONGS" in c["direction"] else ("cortos" if "SHORTS" in c["direction"] else "ambos")
        out[s] = dict(cci=c["cci_length"], thr=float(c["cci_threshold"]), ema=c["ema_period"], sl=c["sl_mult"], dir=direc)
    return out


def cartera(monedas, params):
    """Cupo real: eventos por vela, prioridad |CCI|, una posicion por moneda. [(t, r, sym, d)]."""
    ev = defaultdict(list)
    for s, p in params.items():
        if s not in monedas:
            continue
        m = monedas[s]
        for i, dd, prio in m.senales(p["cci"], p["thr"], p["ema"], p["sl"], p["dir"]):
            r = m.r[(p["sl"], dd)][i]
            if np.isfinite(r):
                ev[m.t[i]].append((prio, s, i, dd, r, m.t[min(m.fin[(p["sl"], dd)][i], len(m.t) - 1)]))
    abiertas, res = {}, []
    for t in sorted(ev):
        for s in [s for s, f in abiertas.items() if f <= t]:
            del abiertas[s]
        for prio, s, i, dd, r, fin in sorted(ev[t], key=lambda x: -x[0]):
            if s in abiertas or len(abiertas) >= CUPO:
                continue
            abiertas[s] = fin
            res.append((pd.Timestamp(t), float(r), s, dd))
    return res


def azar(monedas, res, params, rng):
    """Mismas velas, direccion y SL en ATR; moneda al azar entre las que tienen dato en esa vela."""
    out = []
    lista = list(monedas.values())
    for (t, r, s, dd) in res:
        sl = params[s]["sl"]
        cand = []
        for m in lista:
            i = int(np.searchsorted(m.t, np.datetime64(t)))
            if i < len(m.t) and m.t[i] == np.datetime64(t) and np.isfinite(m.r[(sl, dd)][i]) and i > 300:
                cand.append(m.r[(sl, dd)][i])
        if cand:
            out.append((t, rng.choice(cand), "", dd))
    return out


def resumen(res):
    out = {}
    for tr in ("train", "val", "test"):
        rs = np.array([r for (t, r, *_x) in res if M.tramo(t) == tr])
        if len(rs) == 0:
            out[tr] = dict(n=0, r=0.0, r_op=0.0, dd=0.0)
            continue
        cum = np.r_[0, np.cumsum(rs)]
        out[tr] = dict(n=int(len(rs)), r=round(float(rs.sum()), 1), r_op=round(float(rs.mean()), 3),
                       dd=round(float((np.maximum.accumulate(cum) - cum).max()), 1), acierto=round(float((rs > 0).mean() * 100), 1))
    return out


def linea(nombre, m):
    return f"   {nombre:<34} " + " | ".join(
        f"{tr} n {m[tr]['n']:>4} R {m[tr]['r']:+7.1f} ({m[tr]['r_op']:+.3f}/op) caída {m[tr]['dd']:5.1f}" for tr in ("train", "val", "test"))


if __name__ == "__main__":
    universo = json.load(open(ROOT / "estrategias/cci_ema_4h/universo_cci_hyperliquid.json", encoding="utf-8"))
    vivo = config_vivo()
    monedas = {}
    for s in sorted(set(universo) | set(vivo)):
        d = cargar(s)
        if d is not None and len(d) > 1500:
            monedas[s] = Moneda(s, d)
    elegibles = [s for s in monedas if s in universo and pd.Timestamp(monedas[s].t[0]) < INICIO_MAX]
    print(f"Monedas con datos: {len(monedas)} | elegibles para la prueba honesta (inicio < {INICIO_MAX:%Y-%m-%d}): {len(elegibles)}")
    print(f"Config antigua: {len(vivo)} monedas, con datos {sum(s in monedas for s in vivo)}")

    eleccion = {}
    for s in elegibles:
        e = elegir(monedas[s])
        if e is not None:
            eleccion[s] = e
    A = {s: e[1] for s, e in eleccion.items()}
    B = {s: e[1] for s, e in eleccion.items() if e[3] >= 1.15}
    print(f"Con combinacion elegible en entrenamiento: {len(A)} | con PF de entrenamiento >= 1,15: {len(B)}")
    coinciden = sum(1 for s in A if s in vivo and A[s] == vivo[s])
    print(f"Monedas de la config antigua que estan en el universo honesto: {sum(s in A for s in vivo)} "
          f"(misma combinacion exacta: {coinciden})")

    res = {"A": cartera(monedas, A), "B": cartera(monedas, B), "C": cartera(monedas, vivo)}
    C_comun = {s: p for s, p in vivo.items() if s in A}
    res["C_comun"] = cartera(monedas, C_comun)
    nombres = {"A": "A) honesta, todas las monedas", "B": "B) honesta, PF train >= 1,15",
               "C": "C) config antigua (mira el OOS)", "C_comun": "C') antigua, solo monedas de A"}
    out = {}
    print("\nRESULTADOS CON CUPO 2 (sin TP, cierre a 30 velas):")
    for k in ("A", "B", "C", "C_comun"):
        out[k] = resumen(res[k])
        print(linea(nombres[k], out[k]))

    print("\nControl: misma vela, direccion y SL, moneda al azar (20 sorteos):")
    for k in ("A", "B"):
        params = A if k == "A" else B
        gana = {"val": 0, "test": 0}
        medias = defaultdict(list)
        for sd in range(SEMILLAS):
            az = resumen(azar(monedas, res[k], params, random.Random(700 + sd)))
            for tr in ("train", "val", "test"):
                medias[tr].append(az[tr]["r_op"])
            for tr in gana:
                gana[tr] += int(out[k][tr]["r_op"] > az[tr]["r_op"])
        print(f"   {nombres[k]:<34} azar medio R/op train {np.mean(medias['train']):+.3f} val {np.mean(medias['val']):+.3f} "
              f"test {np.mean(medias['test']):+.3f} | gana {gana['val']}/20 en val y {gana['test']}/20 en test")
        out[k]["azar_gana"] = gana

    print("\nPor año (R/op):")
    for k in ("A", "B", "C"):
        s = pd.Series([r for (t, r, *_x) in res[k]], index=[t.year for (t, *_x) in res[k]])
        g = s.groupby(level=0).agg(["size", "mean", "sum"]).round(3)
        print(f"   {nombres[k]}: " + "  ".join(f"{a}: {row['sum']:+.0f}R ({row['mean']:+.2f})" for a, row in g.iterrows()))

    out["eleccion"] = {s: dict(params=e[1], t_train=round(e[0], 2), n_train=e[2], pf_train=round(e[3], 2), r_train=round(e[4], 1))
                       for s, e in eleccion.items()}
    SALIDA.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"\nGuardado en {SALIDA}")
