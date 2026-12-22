#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Fase 1 – Autopsia. Reconstruye en Solana (1 h y 4 h) una versión canónica de cada familia probada y descompone
por qué gana o pierde, SOLO con entrenamiento + validación:
  - régimen al entrar: tendencia (ADX), a favor/en contra de la EMA200, volatilidad (percentil del ATR %), sesión.
  - ventaja de la ENTRADA sin salidas: rendimiento a 4/12/24/48 velas en la dirección de la señal (en ATR), frente
    al de todas las velas (deriva del mercado).
  - salidas: % de operaciones que llegaron a +1 R y acabaron perdiendo; R capturado frente al MFE.
  - stops: % de stops en los que, 24 velas después, el precio iba a favor.
  - costes: R bruto frente a R neto.
Escribe investigacion/autopsia.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor_sol as M  # noqa: E402

AQUI = Path(__file__).resolve().parent


# ═══════════════════ familias canónicas (señal al cierre, +1/-1) ═══════════════════

def cruce(a, b):
    return ((a > b) & (a.shift(1) <= b.shift(1))).astype(int) - ((a < b) & (a.shift(1) >= b.shift(1))).astype(int)


def familias(d):
    c, h, l = d["close"], d["high"], d["low"]
    a = M.atr(d)
    e200 = M.ema(c, 200)
    f = {}
    # tendencia / ruptura
    hh, ll = h.rolling(20).max().shift(1), l.rolling(20).min().shift(1)
    f["donchian20"] = ((c > hh).astype(int) - (c < ll).astype(int), "tendencia")
    mid = M.ema(c, 20)
    a10 = M.atr(d, 10)
    f["keltner_ema200"] = (((c > mid + 2.5 * a10) & (c > e200)).astype(int) - ((c < mid - 2.5 * a10) & (c < e200)).astype(int), "tendencia")
    hl2 = (h + l) / 2
    up, dn = hl2 - 3 * M.atr(d, 10), hl2 + 3 * M.atr(d, 10)
    st = np.zeros(len(d)); fu, fd = up.to_numpy().copy(), dn.to_numpy().copy(); cc = c.to_numpy()
    for i in range(1, len(d)):
        fu[i] = max(fu[i], fu[i - 1]) if cc[i - 1] > fu[i - 1] else fu[i]
        fd[i] = min(fd[i], fd[i - 1]) if cc[i - 1] < fd[i - 1] else fd[i]
        st[i] = 1 if cc[i] > fd[i - 1] else (-1 if cc[i] < fu[i - 1] else st[i - 1])
    st = pd.Series(st, d.index)
    f["supertrend"] = (((st == 1) & (st.shift(1) == -1)).astype(int) - ((st == -1) & (st.shift(1) == 1)).astype(int), "tendencia")
    f["ema20_50"] = (cruce(M.ema(c, 20), M.ema(c, 50)), "tendencia")
    ten = (h.rolling(9).max() + l.rolling(9).min()) / 2
    kij = (h.rolling(26).max() + l.rolling(26).min()) / 2
    f["ichimoku_tk"] = (cruce(ten, kij), "tendencia")
    macd = M.ema(c, 12) - M.ema(c, 26)
    f["macd"] = (cruce(macd, M.ema(macd, 9)), "tendencia")
    roc = c / c.shift(24) - 1
    f["roc24"] = (cruce(roc, pd.Series(0.0, d.index)), "momentum")
    # reversión
    r2 = M.rsi(c, 2)
    f["rsi2"] = ((r2 < 10).astype(int) - (r2 > 90).astype(int), "reversion")
    f["rsi2_con_tendencia"] = (((r2 < 10) & (c > e200)).astype(int) - ((r2 > 90) & (c < e200)).astype(int), "reversion")
    m20, s20 = M.sma(c, 20), c.rolling(20).std()
    f["bollinger_reentrada"] = (((c > m20 - 2 * s20) & (c.shift(1) < m20.shift(1) - 2 * s20.shift(1))).astype(int)
                                - ((c < m20 + 2 * s20) & (c.shift(1) > m20.shift(1) + 2 * s20.shift(1))).astype(int), "reversion")
    z = (c - m20) / s20
    f["zscore_fade"] = ((z < -2).astype(int) - (z > 2).astype(int), "reversion")
    f["turtle_soup"] = (((l < ll) & (c > ll)).astype(int) - ((h > hh) & (c < hh)).astype(int), "reversion")
    k = 100 * (c - l.rolling(14).min()) / (h.rolling(14).max() - l.rolling(14).min())
    ks = M.sma(k, 3)
    f["estocastico"] = (((ks > 20) & (ks.shift(1) <= 20)).astype(int) - ((ks < 80) & (ks.shift(1) >= 80)).astype(int), "reversion")
    # volatilidad
    bw_bb = 2 * s20
    bw_kc = 1.5 * M.atr(d, 20)
    squeeze = (bw_bb < bw_kc)
    rel = squeeze.shift(1).fillna(False) & ~squeeze
    f["squeeze_release"] = ((rel & (c > m20)).astype(int) - (rel & (c < m20)).astype(int), "volatilidad")
    rng = h - l
    nr7 = rng == rng.rolling(7).min()
    f["nr7_ruptura"] = (((nr7.shift(1).fillna(False)) & (c > h.shift(1))).astype(int)
                        - ((nr7.shift(1).fillna(False)) & (c < l.shift(1))).astype(int), "volatilidad")
    # velas
    cuerpo = c - d["open"]
    env_alc = (cuerpo > 0) & (cuerpo.shift(1) < 0) & (c > d["open"].shift(1)) & (d["open"] < c.shift(1))
    env_baj = (cuerpo < 0) & (cuerpo.shift(1) > 0) & (c < d["open"].shift(1)) & (d["open"] > c.shift(1))
    f["envolvente"] = (env_alc.astype(int) - env_baj.astype(int), "patron")
    return {k: (v.fillna(0).astype(int).to_numpy(), tipo) for k, (v, tipo) in f.items()}


REGLAS = {"tendencia": M.Reglas(sl_atr=2.0, trail_atr=3.0, max_velas=200),
          "momentum": M.Reglas(sl_atr=2.0, trail_atr=3.0, max_velas=200),
          "volatilidad": M.Reglas(sl_atr=2.0, tp_atr=4.0, max_velas=48),
          "reversion": M.Reglas(sl_atr=2.0, tp_atr=1.5, max_velas=24),
          "patron": M.Reglas(sl_atr=1.5, tp_atr=3.0, max_velas=48)}


# ═══════════════════ contexto de cada vela ═══════════════════

def contexto(d):
    c = d["close"]
    a = M.atr(d)
    ax = M.adx(d)
    e200 = M.ema(c, 200)
    atr_pct = a / c
    pct = atr_pct.rolling(24 * 180 if len(d) > 30000 else 6 * 180, min_periods=200).rank(pct=True)
    hora = d.index.hour
    sesion = np.select([hora < 8, hora < 13, hora < 21], ["asia", "europa", "eeuu"], "noche")
    fwd = {k: (c.shift(-k) - c) / a for k in (4, 12, 24, 48)}
    return pd.DataFrame({"adx": ax, "sobre_e200": (c > e200).astype(int), "pend_e200": np.sign(e200 - e200.shift(24)),
                         "vol_pct": pct, "sesion": sesion, "finde": (d.index.dayofweek >= 5).astype(int),
                         **{f"fwd{k}": v for k, v in fwd.items()}, "atr_rel": a / c}, index=d.index)


def autopsia(marco):
    d = M.cargar("SOL", marco)
    hv = {"1h": 1, "4h": 4}[marco]
    ctx = contexto(d)
    tr = np.array([M.tramo_de(t) for t in d.index])
    vista = tr != "test"
    base = {k: float(ctx.loc[vista, f"fwd{k}"].abs().mean()) for k in (4, 12, 24, 48)}
    deriva = {k: float(ctx.loc[vista, f"fwd{k}"].mean()) for k in (4, 12, 24, 48)}
    out = {}
    for nombre, (sen, tipo) in familias(d).items():
        sen = sen.copy()
        sen[tr == "test"] = 0                                   # el test no se toca
        reg = REGLAS[tipo]
        ops = M.simular(d, sen, reg, horas_vela=hv)
        if len(ops) < 30:
            continue
        ops = ops.join(ctx, on="t")
        coste_ida_vuelta_atr = 2 * M.COSTE_LADO / ops["atr_rel"]
        res = {"tipo": tipo, "tramos": M.por_tramo(ops), "total": M.metricas(ops)}
        # ventaja de la entrada (sin salidas): rendimiento en dirección de la señal, en ATR, neto de costes
        pos = np.where(sen != 0)[0]
        cs = ctx.iloc[pos]
        s = sen[pos]
        res["entrada_atr"] = {k: round(float((s * cs[f"fwd{k}"]).mean() - (2 * M.COSTE_LADO / cs["atr_rel"]).mean()), 3) for k in (4, 12, 24, 48)}
        res["entrada_atr_bruta"] = {k: round(float((s * cs[f"fwd{k}"]).mean()), 3) for k in (4, 12, 24, 48)}
        res["coste_atr"] = round(float(coste_ida_vuelta_atr.mean()), 3)
        # salidas
        res["mfe1_y_pierde_pct"] = round(float(((ops["mfe"] >= 1) & (ops["r"] < 0)).mean() * 100), 1)
        res["captura"] = round(float(ops["r_bruto"].clip(lower=0).sum() / ops["mfe"].clip(lower=0).sum()), 3)
        res["salidas"] = ops["motivo"].value_counts(normalize=True).round(3).to_dict()
        st = ops[ops["motivo"] == "stop"]
        if len(st):
            res["stop_y_luego_acierta_pct"] = round(float((st["lado"] * st["fwd24"] > 0).mean() * 100), 1)
        res["coste_parte_pct"] = round(float((ops["r_bruto"] - ops["r"]).mean() / max(ops["r_bruto"].abs().mean(), 1e-9) * 100), 1)
        # regímenes (R/op neto)
        reg_tab = {}
        g = lambda m: (round(float(ops.loc[m, "r"].mean()), 3), int(m.sum()))
        reg_tab["adx>25"] = g(ops["adx"] > 25)
        reg_tab["adx<20"] = g(ops["adx"] < 20)
        favor = (ops["lado"] == 1) & (ops["sobre_e200"] == 1) | (ops["lado"] == -1) & (ops["sobre_e200"] == 0)
        reg_tab["a_favor_e200"] = g(favor)
        reg_tab["contra_e200"] = g(~favor)
        reg_tab["vol_alta"] = g(ops["vol_pct"] > 0.66)
        reg_tab["vol_baja"] = g(ops["vol_pct"] < 0.33)
        for se in ("asia", "europa", "eeuu", "noche"):
            reg_tab[f"ses_{se}"] = g(ops["sesion"] == se)
        reg_tab["finde"] = g(ops["finde"] == 1)
        reg_tab["largos"] = g(ops["lado"] == 1)
        reg_tab["cortos"] = g(ops["lado"] == -1)
        res["regimen"] = reg_tab
        out[nombre] = res
    return {"base_mov_atr": base, "deriva_atr": deriva, "familias": out}


if __name__ == "__main__":
    if sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    todo = {}
    for marco in ("1h", "4h"):
        r = autopsia(marco)
        todo[marco] = r
        print(f"\n===== SOL {marco} · deriva (ATR, largo) {r['deriva_atr']}")
        print(f"{'familia':<22}{'n':>5}{'R/op':>8}{'bruto':>8}{'PF':>6}{'entr24':>8}{'entr24b':>8}{'coste':>7}{'mfe1→-':>8}{'capt':>6}{'stop→ok':>8}")
        for k, v in r["familias"].items():
            t = v["total"]
            print(f"{k:<22}{t['n']:>5}{t['r_op']:>8.3f}{t['bruto_op']:>8.3f}{t['pf']:>6.2f}{v['entrada_atr'][24]:>8.3f}"
                  f"{v['entrada_atr_bruta'][24]:>8.3f}{v['coste_atr']:>7.3f}{v['mfe1_y_pierde_pct']:>8.1f}{v['captura']:>6.2f}"
                  f"{v.get('stop_y_luego_acierta_pct', 0):>8.1f}")
    (AQUI / "autopsia.json").write_text(json.dumps(todo, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
