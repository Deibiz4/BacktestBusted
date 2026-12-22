#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
"Triple RSI" de QuantifiedStrategies: compra de retrocesos en diario sobre SPY. Probada el 28-oct-2026.
Lo que venden: 83 operaciones desde 1993, 90 % de acierto y +1,4 % por operacion (Amibroker, sin control al azar ni
separacion entrenamiento/test).

Reglas (largos, sin stop):
  - Entrada al cierre si: RSI(5) < 30; el RSI baja 3 dias seguidos (r < r-1 < r-2 < r-3); hace 3 dias el RSI estaba
    por debajo de 60; y el cierre esta por encima de la media de 200 dias.
  - Salida al cierre del primer dia con el RSI(5) por encima de 50.
RSI de Wilder (motor.rsi). Costes: 0,05 % por lado; en cripto ademas funding de 0,01 % cada 8 h.

Que se mira:
  A. Replica en SPY 1993-2026 (lo que venden), con CAGR, tiempo dentro y caida maxima frente a comprar y mantener.
  B. S&P 500 (^GSPC) de 1950 a 1992: años que su backtest no usa.
  C. 26 mercados que no son SPY: 17 indices de bolsa del mundo y los 9 sectores del S&P 500 (SPDR).
  D. Las 32 criptos de la watchlist en diario y, como control de supervivencia, las 159 del universo historico
     (estrategias/claude/datos/universo_historico_h4, con LUNA, FTT, WAVES...) que no estan en las 32.
  Control: cada operacion se mueve a un dia al azar del mismo mercado, año y tramo, con la misma duracion (20 sorteos).
  Un segundo control solo sortea entre los dias con el cierre sobre la media de 200 ("azar en tendencia"): asi se ve si
  aporta algo el RSI o solo estar comprado cuando el mercado sube.
  Rejilla de vecinos: RSI 4/5/6 x entrada 25/30/35 x salida 45/50/55 x media 150/200/250.
  Tramos del liston: entrenamiento < 2024-10-02 <= validacion < 2025-10-02 <= test.

Uso: python scripts/auditoria/bateria/triple_rsi.py
"""
from __future__ import annotations

import itertools
import json
import random
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor as M  # noqa: E402

ROOT = M.ROOT
CACHE = ROOT / "scratch" / "data_diario_yf"
FEE = 0.0005
SEMILLAS = 20
CALENTAMIENTO = 260
EXACTA = (5, 30, 50, 200)
INDICES = ["^DJI", "^IXIC", "^RUT", "^N225", "^GDAXI", "^FTSE", "^FCHI", "^HSI", "^AXJO", "^GSPTSE", "^STOXX50E",
           "^KS11", "^BVSP", "^MXX", "^SSMI", "^AEX", "^IBEX"]
SECTORES = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
TRAMOS = ("train", "val", "test")


# ═══════════════════════ Datos ═══════════════════════

def yahoo(t):
    p = CACHE / f"{t.replace('^', '_')}.csv"
    if not p.exists():
        import yfinance as yf
        CACHE.mkdir(parents=True, exist_ok=True)
        d = yf.download(t, period="max", interval="1d", auto_adjust=True, progress=False)
        if isinstance(d.columns, pd.MultiIndex):
            d.columns = d.columns.get_level_values(0)
        d = d.reset_index().rename(columns={"Date": "dt", "Close": "close", "Open": "open", "High": "high", "Low": "low"})
        d[["dt", "open", "high", "low", "close"]].to_csv(p, index=False)
    d = pd.read_csv(p, parse_dates=["dt"])
    d = d[d["close"] > 0].dropna(subset=["close"]).drop_duplicates("dt").sort_values("dt")
    # festivos que Yahoo rellena con la vela anterior (O=H=L=C y mismo cierre): no son sesiones
    plano = (d["high"] == d["low"]) & (d["close"].diff() == 0)
    d = d[~plano]
    return d.reset_index(drop=True)


def cripto():
    out = {}
    for s in M.ku.universo():
        d = M._cargar(s, "1D")
        if d is not None and len(d) > CALENTAMIENTO + 50:
            out[s] = d[["dt", "open", "high", "low", "close"]].reset_index(drop=True)
    return out


def cripto_historico(excluir=()):
    base = ROOT / "estrategias" / "claude" / "datos" / "universo_historico_h4"
    out = {}
    for p in sorted(base.glob("*_4h.csv")):
        s = p.stem.replace("_4h", "")
        if s in excluir:
            continue
        d = pd.read_csv(p)
        d["dt"] = pd.to_datetime(d["dt"], utc=True).dt.tz_localize(None)
        g = d.set_index("dt").resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last"})
        g = g.dropna().reset_index()
        if len(g) > CALENTAMIENTO + 50:
            out[s] = g
    return out


# ═══════════════════════ Reglas ═══════════════════════

def operaciones(d, p, fee, fun_dia=0.0, desde=None, hasta=None):
    n_rsi, ent, sal, n_ma = p
    c = d["close"].to_numpy(float)
    r = M.rsi(c, n_rsi)
    r1, r2, r3 = (np.r_[[np.nan] * k, r[:-k]] for k in (1, 2, 3))
    ma = pd.Series(c).rolling(n_ma).mean().to_numpy()
    entra = (r < ent) & (r < r1) & (r1 < r2) & (r2 < r3) & (r3 < 60) & (c > ma)
    sale = r > sal
    idx = np.where(sale, np.arange(len(c)), len(c) - 1)
    siguiente = np.minimum.accumulate(idx[::-1])[::-1]
    dt = d["dt"].to_numpy()
    ops, libre = [], 0
    for i in np.where(entra)[0]:
        if i < CALENTAMIENTO or i < libre or i >= len(c) - 1:
            continue
        t = pd.Timestamp(dt[i])
        if (desde and t < pd.Timestamp(desde)) or (hasta and t >= pd.Timestamp(hasta)):
            continue
        j = int(siguiente[i + 1])
        libre = j + 1
        ops.append(_op(c, dt, i, j, fee, fun_dia, abierta=not sale[j]))
    return ops, c, ma, dt


def _op(c, dt, i, j, fee, fun_dia, abierta=False):
    dias = (pd.Timestamp(dt[j]) - pd.Timestamp(dt[i])).days
    seg = c[i:j + 1] / c[i]
    return dict(t=pd.Timestamp(dt[i]), fin=pd.Timestamp(dt[j]), i=int(i), j=int(j), velas=int(j - i), dias=int(dias),
                pct=float(c[j] / c[i] - 1 - 2 * fee - dias * fun_dia), peor_dentro=float(seg.min() - 1), abierta=abierta)


def azar(ops_mkt, series, fee, fun_dia, rng, en_tendencia=False):
    """ops_mkt: [(mercado, op)]. Mismo mercado, año y tramo y misma duracion en velas."""
    out = []
    for mk, x in ops_mkt:
        c, ma, dt, pools = series[mk]
        pool = pools[en_tendencia].get((x["t"].year, M.tramo(x["t"])))
        if pool is None or len(pool) == 0:
            continue
        k = int(pool[rng.randrange(len(pool))])
        j = min(len(c) - 1, k + x["velas"])
        out.append((mk, _op(c, dt, k, j, fee, fun_dia)))
    return out


def _pools(c, ma, dt):
    t = pd.DatetimeIndex(dt)
    tr = np.where(t < M.VAL_INI, "train", np.where(t < M.TEST_INI, "val", "test"))
    k = np.arange(len(c))
    base = (k >= CALENTAMIENTO) & (k < len(c) - 2)
    out = {}
    for flag, ok in ((False, base), (True, base & (c > ma))):
        g = {}
        for a, b, i in zip(t.year[ok], tr[ok], k[ok]):
            g.setdefault((int(a), str(b)), []).append(int(i))
        out[flag] = {q: np.array(v) for q, v in g.items()}
    return out


# ═══════════════════════ Resumen ═══════════════════════

def resumen(ops, filtro=None):
    sel = [x for _, x in ops if filtro is None or filtro(x)]
    if not sel:
        return dict(n=0, wr=0.0, media_pct=0.0, mediana_pct=0.0, peor_pct=0.0, peor_dentro_pct=0.0, suma_pct=0.0, dias_media=0.0)
    p = np.array([x["pct"] for x in sel])
    return dict(n=len(sel), wr=round(float((p > 0).mean()) * 100, 1), media_pct=round(float(p.mean()) * 100, 3),
                mediana_pct=round(float(np.median(p)) * 100, 3), peor_pct=round(float(p.min()) * 100, 2),
                peor_dentro_pct=round(float(min(x["peor_dentro"] for x in sel)) * 100, 2),
                suma_pct=round(float(p.sum()) * 100, 1), dias_media=round(float(np.mean([x["dias"] for x in sel])), 1))


def contra_azar(ops, series, fee, fun_dia, filtro=None):
    real = resumen(ops, filtro)["media_pct"]
    out = {}
    for flag, nombre in ((False, "azar"), (True, "azar_tendencia")):
        zs = [resumen(azar(ops, series, fee, fun_dia, random.Random(100 + s), flag), filtro)["media_pct"] for s in range(SEMILLAS)]
        out[nombre] = dict(media_pct=round(float(np.mean(zs)), 3), gana=int(sum(real > z for z in zs)))
    return out


def tramo_f(tr):
    return lambda x: M.tramo(x["t"]) == tr


# ═══════════════════════ Estudio ═══════════════════════

def panel(nombre, mercados, fee, fun_dia, desde=None, hasta=None, tramos=True, elegida=None):
    """Exacta y rejilla en un grupo de mercados; elegida = mejor suma de % en entrenamiento."""
    rej = {}
    series = {}
    for p in itertools.product((4, 5, 6), (25, 30, 35), (45, 50, 55), (150, 200, 250)):
        lst = []
        for mk, d in mercados.items():
            ops, c, ma, dt = operaciones(d, p, fee, fun_dia, desde, hasta)
            lst += [(mk, x) for x in ops]
            series.setdefault((mk, p[3]), (c, ma, dt))
        rej[p] = lst
    pools = {k: v + (_pools(*v),) for k, v in series.items()}
    ser = lambda n_ma: {mk: pools[(mk, n_ma)] for mk in mercados}
    out = {"panel": nombre, "mercados": sorted(mercados), "configs": {}}
    filtros = {tr: tramo_f(tr) for tr in TRAMOS} if tramos else {"todo": None}
    if elegida is None:
        elegida = max(rej, key=lambda k: resumen(rej[k], filtros.get("train"))["suma_pct"]) if tramos else EXACTA
    for etq, k in (("exacta", EXACTA), ("elegida", elegida)):
        if etq == "elegida" and k == EXACTA:
            out["configs"]["exacta"]["tambien_elegida"] = True
            break
        ev = {"config": _etq(k)}
        for tr, f in filtros.items():
            ev[tr] = resumen(rej[k], f) | contra_azar(rej[k], ser(k[3]), fee, fun_dia, f)
        ultimo = list(filtros)[-1]
        otros = [q for q in rej if q != k]
        ev["rejilla_positiva_pct"] = round(float(np.mean([resumen(rej[q], filtros[ultimo])["media_pct"] > 0 for q in otros])) * 100)
        out["configs"][etq] = ev
    out["por_mercado"] = {mk: resumen([z for z in rej[EXACTA] if z[0] == mk]) for mk in mercados}
    pd_ = pd.DataFrame([dict(k=x["t"].year // 10 * 10, p=x["pct"]) for _, x in rej[EXACTA]])
    out["por_decada_exacta"] = {int(k): f"n={len(v)} media={v.mean() * 100:+.2f}% acierto={(v > 0).mean() * 100:.0f}%"
                                for k, v in pd_.groupby("k")["p"]} if len(pd_) else {}
    out["peores_exacta"] = [(mk, f"{x['t']:%Y-%m-%d}", round(x["pct"] * 100, 1))
                            for mk, x in sorted(rej[EXACTA], key=lambda z: z[1]["pct"])[:5]]
    _imprimir(out, filtros)
    return out, rej


def _etq(k):
    return f"RSI{k[0]} <{k[1]} sale >{k[2]} MA{k[3]}"


def _imprimir(out, filtros):
    print(f"\n{'=' * 100}\n{out['panel']}: {len(out['mercados'])} mercados", flush=True)
    for etq, ev in out["configs"].items():
        print(f"   -- {etq}: {ev['config']}")
        for tr in filtros:
            x = ev[tr]
            print(f"      {tr:<5} n={x['n']:>4} acierto={x['wr']:>5}% media={x['media_pct']:+.3f}% mediana={x['mediana_pct']:+.3f}% "
                  f"peor={x['peor_pct']:+.1f}% (dentro {x['peor_dentro_pct']:+.1f}%) dias={x['dias_media']} | "
                  f"azar {x['azar']['media_pct']:+.3f}% ({x['azar']['gana']}/20) | en tendencia "
                  f"{x['azar_tendencia']['media_pct']:+.3f}% ({x['azar_tendencia']['gana']}/20)")
        print(f"      rejilla positiva en {list(filtros)[-1]}: {ev['rejilla_positiva_pct']} %")
    print(f"   por decada (exacta): {out['por_decada_exacta']}")
    print(f"   peores (exacta): {out['peores_exacta']}")


def replica_spy(d, fee):
    ops, c, ma, dt = operaciones(d, EXACTA, fee)
    # equity con todo el capital en cada operacion, marcada a mercado cada dia
    pos = np.zeros(len(c), bool)
    for x in ops:
        pos[x["i"] + 1:x["j"] + 1] = True
    ret = np.r_[0, c[1:] / c[:-1] - 1]
    costes = np.zeros(len(c))
    for x in ops:
        costes[x["i"]] += fee
        costes[x["j"]] += fee
    eq = np.cumprod(1 + np.where(pos, ret, 0) - costes)
    bh = c / c[CALENTAMIENTO]
    sl = slice(CALENTAMIENTO, None)
    anios = (pd.Timestamp(dt[-1]) - pd.Timestamp(dt[CALENTAMIENTO])).days / 365.25
    dd = lambda e: float((1 - e / np.maximum.accumulate(e)).max()) * 100
    o = resumen([("SPY", x) for x in ops])
    o.update(cagr_pct=round(float((eq[-1] / eq[CALENTAMIENTO]) ** (1 / anios) - 1) * 100, 2),
             cagr_bh_pct=round(float(bh[-1] ** (1 / anios) - 1) * 100, 2), dentro_pct=round(float(pos[sl].mean()) * 100, 1),
             caida_max_pct=round(dd(eq[sl]), 1), caida_max_bh_pct=round(dd(bh[sl]), 1),
             desde=f"{pd.Timestamp(dt[CALENTAMIENTO]):%Y-%m-%d}",
             peores=[(f"{x['t']:%Y-%m-%d}", round(x["pct"] * 100, 1), x["dias"]) for x in sorted(ops, key=lambda z: z["pct"])[:5]],
             por_decada={int(k): v for k, v in pd.Series([x["pct"] for x in ops], index=[x["t"].year // 10 * 10 for x in ops])
                         .groupby(level=0).agg(lambda s: f"n={len(s)} media={s.mean() * 100:+.2f}% acierto={(s > 0).mean() * 100:.0f}%").items()})
    print(f"\n{'=' * 100}\nREPLICA SPY (exacta, todo el capital): {json.dumps(o, ensure_ascii=False, default=str)}", flush=True)
    return o, ops


def main():
    res = {}
    spy = yahoo("SPY")
    res["replica_spy"], ops_spy = replica_spy(spy, FEE)
    sp = yahoo("^GSPC")
    out, _ = panel("S&P 500 (^GSPC) de 1950 a 1992, antes de su backtest", {"^GSPC": sp}, FEE, 0.0,
                   desde="1950-01-01", hasta="1993-01-29", tramos=False)
    res["gspc_1950_1992"] = out
    out, _ = panel("SPY en los tramos del liston", {"SPY": spy}, FEE, 0.0)
    res["spy_tramos"] = out
    otros = {}
    for t in INDICES + SECTORES:
        try:
            d = yahoo(t)
        except Exception as e:  # noqa: BLE001
            print(f"   {t}: sin datos ({e})")
            continue
        if len(d) > CALENTAMIENTO + 250:
            otros[t] = d
    out, _ = panel("26 mercados que no son SPY (indices del mundo + sectores del S&P 500)", otros, FEE, 0.0)
    res["otros_mercados"] = out
    out, _ = panel("Las mismas, todo su historico", otros, FEE, 0.0, tramos=False)
    res["otros_mercados_todo"] = out
    out, _ = panel("Cripto, 32 monedas en diario", cripto(), M.FEE, M.FUNDING_H * 24)
    res["cripto"] = out
    k32 = next(k for k in itertools.product((4, 5, 6), (25, 30, 35), (45, 50, 55), (150, 200, 250))
               if _etq(k) == out["configs"].get("elegida", out["configs"]["exacta"])["config"])
    out, _ = panel("Cripto, las 159 del universo historico que no estan en las 32 (con la elegida en las 32)",
                   cripto_historico(excluir=set(M.ku.universo())), M.FEE, M.FUNDING_H * 24, elegida=k32)
    res["cripto_historico_fuera_32"] = out
    dest = ROOT / "analisis" / "bateria_2026_10" / "triple_rsi.json"
    dest.write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
