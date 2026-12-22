#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DEMA 200 + SuperTrend(12, 3) de KivancOzbilgic, solo largos. Probada el 28-oct-2026: se vende con Ebix
(Nasdaq) en velas de 45 min, "100 operaciones en 3 meses y +130 %", sin comisiones ni control frente al azar.

Reglas, tal como se venden:
  - Filtro: solo largos y solo si el cierre esta por encima de la DEMA de 200.
  - Entrada: al cierre de la vela en que el SuperTrend (ATR 12, multiplicador 3, hl2, ATR de Wilder) pasa a alcista
    ("Buy").
  - Stop: la linea del SuperTrend en la vela de la señal, fija. Si una vela abre por debajo (hueco de la noche en
    acciones), sale a la apertura y no al stop.
  - Salida: al cierre de la vela en que el SuperTrend pasa a bajista ("Sell"). Sin objetivo.

Metodo, el del motor de la bateria (motor.py) y el liston:
  - Tramos: entrenamiento < 2024-10-02 <= validacion < 2025-10-02 <= test.
  - Cartera: 4 posiciones como maximo y una por valor. Tambien se da "todas" (sin tope) como informacion.
  - Costes: 0,05 % por lado; en cripto ademas funding de 0,01 % cada 8 h en contra.
  - Control: cada operacion se mueve a una vela al azar del mismo valor, año y tramo, con el mismo stop en ATR y la
    MISMA duracion (salida a las mismas velas o en el stop). Asi el azar tambien cobra la subida de fondo de las
    acciones. 20 sorteos.
  - Rejilla de vecinos: marco 30/45/60 min, ATR 10/12/14, multiplicador 2,5/3/3,5 y DEMA 150/200/250. La elegida es la
    mejor en entrenamiento; ademas se da la configuracion exacta que se vende (45 min, 12, 3, 200).

Mercados:
  - acciones_min: 10 acciones de Dukascopy en 30/45/60 min desde velas de 1 min (datos_acciones_1m.py).
  - acciones_1h: las mismas 10 en velas de 1 h de Dukascopy (datos_no_cripto.py), mientras baja lo de 1 min.
  - cripto: las 32 monedas de la watchlist en 30/45/60 min desde velas de 15 min de Binance.

Uso: python scripts/auditoria/bateria/dema200_supertrend.py [acciones_min|acciones_1h|cripto ...]
"""
from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor as M  # noqa: E402

ROOT = M.ROOT
ACCIONES = ["NVDA", "MU", "AMD", "INTC", "TSLA", "META", "GOOGL", "AAPL", "MSFT", "AMZN"]
CALENTAMIENTO = 600
# stop minimo del 0,3 % del precio (como MIN_SL_DIST_PCT del Asian Range): por debajo, con una vela plana y el ATR casi a
# cero, una operacion al azar daba miles de millones de R (28-oct-2026)
STOP_MIN = 0.003
CUPO = 4
SEMILLAS = 20
EXACTA = (45, 12, 3.0, 200)
# ~100 acciones de EE. UU. (Nasdaq-100 de 2025 y algunas del S&P 500 de otros sectores) para el control amplio con
# Yahoo: solo da 1 h de los ultimos 730 dias, asi que no hay entrenamiento, solo validacion (en parte) y test.
ACCIONES_YF = ("AAPL MSFT NVDA AMZN META GOOGL AVGO TSLA COST NFLX AMD PEP ADBE CSCO TMUS INTC CMCSA QCOM TXN AMGN INTU "
               "AMAT ISRG HON BKNG SBUX MDLZ GILD ADP VRTX LRCX REGN ADI PANW MU KLAC SNPS CDNS MELI PYPL ASML MAR CSX "
               "ORLY ABNB CTAS MNST WDAY CHTR NXPI PCAR ROP CPRT FTNT AEP MRVL KDP DXCM PAYX ODFL ROST KHC IDXX FAST "
               "EXC VRSK CTSH EA BKR XEL GEHC CCEP FANG TTWO CSGP ON CDW BIIB ZS GFS TEAM DDOG ILMN WBD MDB ARM PDD "
               "LULU CRWD AZN PLTR APP AXON MSTR SHOP TTD JPM BAC XOM CVX JNJ PFE KO WMT DIS BA NKE CAT").split()
ATRS, MULTS, DEMAS = (10, 12, 14), (2.5, 3.0, 3.5), (150, 200, 250)


# ═══════════════════════ Datos ═══════════════════════

def _limpio(d):
    return d.dropna(subset=["close"]).drop_duplicates("dt").sort_values("dt").reset_index(drop=True)


def ajustar_splits(d):
    """Dukascopy no ajusta los splits de las acciones (NVDA 4:1 y 10:1, TSLA 5:1 y 3:1, GOOGL 20:1, AAPL 4:1): el dia
    del split sale como una caida del 75-95 %. Se dividen los precios anteriores por el factor."""
    d = d.copy()
    r = (d["close"] / d["close"].shift(1)).to_numpy()
    for i in np.where(r < 0.6)[0]:
        k = round(1 / r[i])
        if k >= 2 and abs(k * r[i] - 1) < 0.1:
            for col in ("open", "high", "low", "close"):
                d.loc[:i - 1, col] = d.loc[:i - 1, col] / k
    return d


def cargar(mercado):
    """-> {marco_min: {sym: df}}, coste por lado, funding por hora."""
    if mercado == "acciones_min":
        base = ROOT / "scratch" / "data_acciones_min"
        out = {m: {s: ajustar_splits(_limpio(pd.read_csv(base / f"{s}_{m}m.csv", parse_dates=["dt"]))) for s in ACCIONES
                   if (base / f"{s}_{m}m.csv").exists()} for m in (30, 45, 60)}
        return out, 0.0005, 0.0
    if mercado == "acciones_1h":
        base = ROOT / "scratch" / "data_no_cripto"
        return {60: {s: ajustar_splits(_limpio(pd.read_csv(base / f"{s}_1h.csv", parse_dates=["dt"]))) for s in ACCIONES
                     if (base / f"{s}_1h.csv").exists()}}, 0.0005, 0.0
    if mercado == "acciones_yf":
        base = ROOT / "scratch" / "data_acciones_yf_1h"
        if not base.exists():
            _bajar_yf(base)
        return {60: {s: _limpio(pd.read_csv(base / f"{s}.csv", parse_dates=["dt"])) for s in ACCIONES_YF
                     if (base / f"{s}.csv").exists()}}, 0.0005, 0.0
    if mercado == "cripto":
        out = {30: {}, 45: {}, 60: {}}
        for s in M.ku.universo():
            d = M._cargar_15m(s)
            if d is None:
                continue
            d = d.set_index("dt")[["open", "high", "low", "close", "volume"]]
            for m in out:
                g = d.resample(f"{m}min", origin="start_day").agg({"open": "first", "high": "max", "low": "min",
                                                                   "close": "last", "volume": "sum"})
                out[m][s] = _limpio(g.reset_index())
        return out, M.FEE, M.FUNDING_H
    raise SystemExit(f"mercado desconocido: {mercado}")


def _bajar_yf(base):
    import yfinance as yf
    base.mkdir(parents=True, exist_ok=True)
    raw = yf.download(ACCIONES_YF, period="729d", interval="1h", group_by="ticker", auto_adjust=True, threads=True,
                      progress=False)
    for s in ACCIONES_YF:
        if s not in raw.columns.get_level_values(0):
            continue
        d = raw[s].dropna(subset=["Close"]).reset_index()
        d = d.rename(columns={d.columns[0]: "dt", "Open": "open", "High": "high", "Low": "low", "Close": "close",
                              "Volume": "volume"})
        d["dt"] = pd.to_datetime(d["dt"], utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
        d[["dt", "open", "high", "low", "close", "volume"]].to_csv(base / f"{s}.csv", index=False)


# ═══════════════════════ Indicadores ═══════════════════════

def atr_wilder(h, l, c, n):
    c1 = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - c1), np.abs(l - c1)]), axis=0)
    return pd.Series(tr).ewm(alpha=1 / n, adjust=False).mean().to_numpy()


def dema(c, n):
    e = pd.Series(c).ewm(span=n, adjust=False).mean()
    return (2 * e - e.ewm(span=n, adjust=False).mean()).to_numpy()


def supertrend_kivanc(h, l, c, atr, m):
    """Como el Pine de KivancOzbilgic: up/dn sobre hl2; pasa a 1 si cierra sobre el dn anterior y a -1 si cierra bajo el
    up anterior. Devuelve tendencia y la linea de abajo (up), que es donde se pinta el "Buy"."""
    hl2 = ((h + l) / 2).tolist()
    a, cl = atr.tolist(), c.tolist()
    n = len(cl)
    up, dn, tend = [0.0] * n, [0.0] * n, [1] * n
    up[0], dn[0] = hl2[0] - m * a[0], hl2[0] + m * a[0]
    for i in range(1, n):
        u, d = hl2[i] - m * a[i], hl2[i] + m * a[i]
        u1, d1 = up[i - 1], dn[i - 1]
        up[i] = max(u, u1) if cl[i - 1] > u1 else u
        dn[i] = min(d, d1) if cl[i - 1] < d1 else d
        t = tend[i - 1]
        tend[i] = 1 if (t == -1 and cl[i] > d1) else (-1 if (t == 1 and cl[i] < u1) else t)
    return np.array(tend), np.array(up)


# ═══════════════════════ Operaciones ═══════════════════════

def _salir(o, l, c, j0, fin, stop):
    """Primera vela j en (j0, fin] que toca el stop: sale al stop, o a la apertura si abre por debajo. Si ninguna lo
    toca, sale al cierre de fin (la vela del "Sell", la de la duracion sorteada o la ultima de los datos)."""
    toca = l[j0 + 1:fin + 1] <= stop
    if toca.any():
        js = int(np.argmax(toca)) + j0 + 1
        return js, min(o[js], stop)
    return fin, c[fin]


def operaciones(df, p, m, n, fee, fun_h, horas):
    o, h, l, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    atr = atr_wilder(h, l, c, p)
    tend, up = supertrend_kivanc(h, l, c, atr, m)
    de = dema(c, n)
    buy = (tend == 1) & (np.r_[1, tend[:-1]] == -1)
    sell = (tend == -1) & (np.r_[-1, tend[:-1]] == 1)
    dt = df["dt"].to_numpy()
    idx = np.where(sell, np.arange(len(c)), len(c) - 1)
    siguiente_sell = np.minimum.accumulate(idx[::-1])[::-1]
    res, libre = [], 0
    for i in np.where(buy & (c > de))[0]:
        if i < CALENTAMIENTO or i < libre or i >= len(c) - 1:
            continue
        e, stop = c[i], up[i]
        sl_d = e - stop
        if not (STOP_MIN * e <= sl_d <= 0.25 * e):
            continue
        j, px = _salir(o, l, c, i, int(siguiente_sell[i + 1]), stop)
        libre = j + 1
        res.append(_op(dt[i], dt[j], i, j, e, px, sl_d, atr[i], fee, fun_h, horas))
    return res, (o, l, c, atr, dt)


def _pools(dt, n):
    """Velas candidatas para el azar por (año, tramo)."""
    t = pd.DatetimeIndex(dt)
    tr = np.where(t < M.VAL_INI, "train", np.where(t < M.TEST_INI, "val", "test"))
    k = np.arange(n)
    ok = (k >= CALENTAMIENTO) & (k < n - 2)
    out = defaultdict(list)
    for a, b, i in zip(t.year[ok], tr[ok], k[ok]):
        out[(int(a), str(b))].append(int(i))
    return {q: np.array(v) for q, v in out.items()}


def _op(t0, t1, i, j, e, px, sl_d, a, fee, fun_h, horas):
    velas = j - i
    coste = 2 * fee * e + velas * horas * fun_h * e
    return dict(t=pd.Timestamp(t0), fin=pd.Timestamp(t1), i=int(i), velas=int(velas), sl_atr=float(sl_d / a),
                r=float((px - e - coste) / sl_d), pct=float((px - e - coste) / e))


def con_cupo(ops, cupo=CUPO):
    """ops: [(sym, op)] -> las que caben con 4 abiertas como maximo, por orden de entrada y de la lista de valores."""
    abiertas, out = [], []
    for sym, x in sorted(ops, key=lambda z: z[1]["t"]):
        abiertas = [f for f in abiertas if f > x["t"]]
        if len(abiertas) < cupo:
            abiertas.append(x["fin"])
            out.append((sym, x))
    return out


def azar(ops_sym, arrays, fee, fun_h, horas, rng):
    """Misma operacion en una vela al azar del mismo valor, año y tramo, con el mismo stop en ATR y la misma duracion."""
    out = []
    for sym, x in ops_sym:
        o, l, c, atr, dt, pools = arrays[sym]
        pool = pools.get((x["t"].year, M.tramo(x["t"])))
        if pool is None or len(pool) == 0:
            continue
        k = int(pool[rng.randrange(len(pool))])
        e, sl_d = c[k], x["sl_atr"] * atr[k]
        if not (STOP_MIN * e <= sl_d <= 0.25 * e):
            continue
        j, px = _salir(o, l, c, k, min(len(c) - 1, k + x["velas"]), e - sl_d)
        out.append((sym, _op(dt[k], dt[j], k, j, e, px, sl_d, atr[k], fee, fun_h, horas)))
    return out


# ═══════════════════════ Resumen ═══════════════════════

def resumen(ops, tr=None):
    sel = [x for _, x in ops if tr is None or M.tramo(x["t"]) == tr]
    res = M.resumen([(x["t"], None, 1, x["r"]) for x in sel])
    res["pct_op"] = round(float(np.mean([x["pct"] for x in sel])) * 100, 3) if sel else 0.0
    return res


def anios_train(ops):
    s = pd.Series([x["r"] for _, x in ops if M.tramo(x["t"]) == "train"],
                  index=[x["t"].year for _, x in ops if M.tramo(x["t"]) == "train"])
    g = s.groupby(level=0).sum() if len(s) else pd.Series(dtype=float)
    return int((g > 0).sum()), len(g), {int(k): round(float(v), 1) for k, v in g.items()}


def ventanas_3m(ops):
    """Como lo vende el anuncio: todo el capital en cada operacion de un solo valor durante 3 meses."""
    filas = []
    por_sym = defaultdict(list)
    for sym, x in ops:
        por_sym[sym].append(x)
    for sym, lst in por_sym.items():
        ini = min(x["t"] for x in lst).to_period("M").to_timestamp()
        fin = max(x["t"] for x in lst)
        t = ini
        while t + pd.DateOffset(months=3) <= fin:
            sub = [x for x in lst if t <= x["t"] < t + pd.DateOffset(months=3)]
            filas.append(dict(sym=sym, desde=t, n=len(sub), ret=float(np.prod([1 + x["pct"] for x in sub]) - 1)))
            t += pd.DateOffset(months=1)
    return pd.DataFrame(filas)


# ═══════════════════════ Estudio ═══════════════════════

def estudiar(mercado):
    datos, fee, fun_h = cargar(mercado)
    marcos = sorted(m for m in datos if datos[m])
    print(f"\n{'=' * 100}\n{mercado}: {len(datos[marcos[0]])} valores, marcos {marcos} min, coste {fee * 100:.2f} % por lado"
          f"{', funding' if fun_h else ''}", flush=True)
    for m in marcos:
        d0 = next(iter(datos[m].values()))
        print(f"   {m} min: {d0['dt'].min():%Y-%m-%d} -> {d0['dt'].max():%Y-%m-%d}", flush=True)
    rejilla, arrays = {}, {}
    for marco in marcos:
        for sym, df in datos[marco].items():
            if len(df) <= CALENTAMIENTO + 50:
                continue
            for p in ATRS:
                for mult in MULTS:
                    for n in DEMAS:
                        ops, arr = operaciones(df, p, mult, n, fee, fun_h, marco / 60)
                        rejilla.setdefault((marco, p, mult, n), []).extend((sym, x) for x in ops)
                arrays[(marco, p, sym)] = arr
        print(f"   {marco} min calculado", flush=True)
    carteras = {k: con_cupo(v) for k, v in rejilla.items()}
    orden = sorted(carteras, key=lambda k: resumen(carteras[k], "train")["r"], reverse=True)
    if mercado == "acciones_yf":
        j = ROOT / "analisis" / "bateria_2026_10" / "dema200_supertrend_acciones_1h.json"
        e = json.loads(j.read_text(encoding="utf-8"))["elegida_en_train"]
        k1 = next(k for k in carteras if _etq(k) == e)
        orden = [k1] + [k for k in orden if k != k1]
        print(f"   entrenamiento de pocos meses: se usa la elegida en acciones_1h ({e})", flush=True)
    exacta = EXACTA if EXACTA in carteras else (marcos[-1], 12, 3.0, 200)
    out = {"mercado": mercado, "coste_lado": fee, "funding_h": fun_h, "valores": sorted(datos[marcos[0]]),
           "elegida_en_train": _etq(orden[0]), "exacta": _etq(exacta), "configs": {}}
    for nombre, k in (("exacta", exacta), ("elegida", orden[0])):
        out["configs"][nombre] = _evaluar(k, rejilla[k], carteras[k], arrays, fee, fun_h, carteras)
    out["rejilla"] = {_etq(k): {tr: resumen(carteras[k], tr) for tr in ("train", "val", "test")} for k in orden}
    v3 = ventanas_3m(rejilla[exacta])
    if len(v3):
        top = v3.sort_values("ret", ascending=False).iloc[0]
        out["ventanas_3m"] = dict(n=len(v3), mediana_pct=round(float(v3["ret"].median()) * 100, 1),
                                  positivas_pct=round(float((v3["ret"] > 0).mean()) * 100, 1),
                                  mejor=dict(sym=top["sym"], desde=f"{top['desde']:%Y-%m}", ret_pct=round(float(top["ret"]) * 100, 1),
                                             n=int(top["n"])),
                                  peor_pct=round(float(v3["ret"].min()) * 100, 1),
                                  ops_por_3m_mediana=float(v3["n"].median()), ops_por_3m_max=int(v3["n"].max()))
    _imprimir(out, orden, carteras)
    dest = ROOT / "analisis" / "bateria_2026_10" / f"dema200_supertrend_{mercado}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    return out


def _etq(k):
    return f"{k[0]}m ATR{k[1]} x{k[2]:g} DEMA{k[3]}"


def _evaluar(k, todas, cartera, arrays, fee, fun_h, carteras):
    marco, p = k[0], k[1]
    arr = {sym: arrays[(marco, p, sym)] + (_pools(arrays[(marco, p, sym)][4], len(arrays[(marco, p, sym)][2])),)
           for sym in {q for q, _ in todas}}
    sueltas = [azar(todas, arr, fee, fun_h, marco / 60, random.Random(100 + s)) for s in range(SEMILLAS)]
    sorteos = [con_cupo(z) for z in sueltas]
    ev = {"tramos": {}, "todas": {}}
    for tr in ("train", "val", "test"):
        for clave, real, zz in (("tramos", cartera, sorteos), ("todas", todas, sueltas)):
            x = resumen(real, tr)
            zs = [resumen(z, tr)["r_op"] for z in zz]
            x["azar_r_op"] = round(float(np.mean(zs)), 4)
            x["gana_al_azar"] = int(sum(x["r_op"] > z for z in zs))
            ev[clave][tr] = x
    otros = [q for q in carteras if q != k]
    ev["rejilla_test_positiva_pct"] = round(float(np.mean([resumen(carteras[q], "test")["r"] > 0 for q in otros])) * 100)
    pos, tot, por = anios_train(cartera)
    ev["anios_train"] = f"{pos}/{tot}"
    ev["anios_train_r"] = por
    v, t = ev["tramos"]["val"], ev["tramos"]["test"]
    ev["aprobada"] = bool(v["r"] > 0 and t["r"] > 0 and v["gana_al_azar"] >= 16 and t["gana_al_azar"] >= 16
                          and ev["rejilla_test_positiva_pct"] >= 70 and tot and pos / tot >= 0.5)
    return ev


def _imprimir(out, orden, carteras):
    print(f"   mejores en entrenamiento:")
    for k in orden[:5]:
        x = resumen(carteras[k], "train")
        print(f"      {_etq(k):<26} train R={x['r']:+8.1f} n={x['n']}")
    for nombre in ("exacta", "elegida"):
        ev = out["configs"][nombre]
        print(f"   -- {nombre}: {out[nombre if nombre == 'exacta' else 'elegida_en_train']}")
        for tr in ("train", "val", "test"):
            x, y = ev["tramos"][tr], ev["todas"][tr]
            print(f"      {tr:<5} cupo 4: n={x['n']:>5} R={x['r']:+8.1f} R/op={x['r_op']:+.3f} %/op={x['pct_op']:+.2f} WR={x['wr']}% "
                  f"PF={x['pf']} DD={x['dd']} | azar {x['azar_r_op']:+.3f} (gana {x['gana_al_azar']}/20) | "
                  f"todas: n={y['n']} R={y['r']:+.1f} R/op={y['r_op']:+.3f} azar {y['azar_r_op']:+.3f} ({y['gana_al_azar']}/20)")
        print(f"      rejilla positiva en test: {ev['rejilla_test_positiva_pct']} % | años de entrenamiento positivos: "
              f"{ev['anios_train']} {ev['anios_train_r']} => {'APROBADA' if ev['aprobada'] else 'NO APROBADA'}")
    if "ventanas_3m" in out:
        print(f"   ventanas de 3 meses, un valor y todo el capital (exacta): {out['ventanas_3m']}")


if __name__ == "__main__":
    for mk in (sys.argv[1:] or ["acciones_1h", "cripto"]):
        estudiar(mk)
