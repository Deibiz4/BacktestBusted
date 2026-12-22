# -*- coding: utf-8 -*-
"""
Rotación mensual de ETFs por momentum con datos largos (5-nov-2026).

Idea: cada fin de mes ordenar un universo de activos por su rendimiento pasado y quedarse con los mejores.
Dos modos:
  - LO (solo largos, Trade Republic): los K mejores; si un activo no pasa el filtro de tendencia, su hueco va a liquidez.
  - LS (largo-corto): 50 % largo en los K mejores y 50 % corto en los K peores (exposición neta 0).
Dos universos con historia larga (fondos de Vanguard/Fidelity como sustitutos de los ETFs, con dividendos):
  - MULTI: bolsas EE. UU./Europa/Pacífico/emergentes, pequeñas, inmobiliario, bonos largos/medios/high yield, oro (mineras),
    energía. Desde 1997.
  - SECTORES: 21 fondos Fidelity Select (sectores e industrias de EE. UU.). Desde 1987.
Comprobación con los ETFs reales (SPDR XL*, 1999+) en el tramo de test.

Listón (adaptado a mensual):
  1. Mismas reglas para todo el universo, elegidas solo en entrenamiento (hasta 2008).
  2. Validación 2009-2016 y test 2017-2026 con costes: LO con Sharpe mayor que la cartera equiponderada;
     LS con CAGR > 0 (no la media aritmética: con volatilidad, media > 0 puede perder dinero).
  3. Gana al azar (misma estructura, activos al azar) >= 16/20 en val y test.
  4. >= 70 % de vecinos de parámetros cumplen 2 en test.
  6. Cumple 2 en al menos la mitad de los años de entrenamiento.

Uso: python scripts/auditoria/rotacion_etfs_largo.py [--coste-corto 3.0]
"""
from __future__ import annotations

import argparse
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

if sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[2]
DATOS = ROOT / "scratch" / "data_etf_largo" / "diario.csv"
SALIDA = ROOT / "estrategias" / "rotacion_etfs_largo"

UNIVERSOS = {
    "MULTI": ["VFINX", "NAESX", "VEURX", "VPACX", "VEIEX", "VGSIX", "VUSTX", "VFITX", "VWEHX", "VGPMX", "VGENX"],
    "SECTORES": ["FSPTX", "FSENX", "FSPHX", "FSRBX", "FSUTX", "FDFAX", "FSRPX", "FSDAX", "FSCHX", "FSTCX", "FSRFX",
                 "FSHOX", "FBIOX", "FSAGX", "FSELX", "FSCSX", "FSLBX", "FSDPX", "FSVLX", "FSPCX", "FBMPX"],
    "XL_ETF": ["XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI", "XLB", "XLU"],
}
TRAMOS = {"train": ("1900-01-01", "2008-12-31"), "val": ("2009-01-01", "2016-12-31"), "test": ("2017-01-01", "2100-01-01")}
COSTE_LADO = 0.001          # 0,1 % por lado y por unidad de rotación (diferencial del ETF + 1 € de TR)
N_AZAR = 20

REJILLA = dict(look=["1", "3", "6", "9", "12", "mix"], skip=[0, 1], k=[2, 3, 4], filtro=["no", "abs", "sma10"])


def cargar():
    d = pd.read_csv(DATOS, index_col=0, parse_dates=True)
    m = d.resample("ME").last()
    cash = (m["^IRX"].ffill() / 100 / 12).shift(1)      # interés del mes siguiente que se conoce al empezar el mes
    return m, cash


def momento(precios, look, skip):
    p = precios.shift(skip)
    if look == "mix":
        return sum(p / p.shift(n) - 1 for n in (1, 3, 6, 12)) / 4
    return p / p.shift(int(look)) - 1


def simular(precios, cash, look, skip, k, filtro, modo, coste_corto, rng=None):
    """Devuelve la serie de rendimientos mensuales. rng != None: activos al azar con la misma estructura."""
    ret = precios.pct_change().shift(-1)                  # rendimiento del mes siguiente
    cash_sig = cash.shift(-1)                             # interés de ese mismo mes siguiente
    mom = momento(precios, look, skip)
    sma = precios.rolling(10).mean()
    cash_acum = (1 + cash.fillna(0)).rolling(int(look) if look != "mix" else 12).apply(np.prod, raw=True) - 1
    pesos_prev = pd.Series(0.0, index=precios.columns)
    out = {}
    for t in mom.index:
        m = mom.loc[t].dropna()
        r = ret.loc[t]
        m = m[r.reindex(m.index).notna()]
        if len(m) < 2 * k + 1 or pd.isna(cash_sig.loc[t]) or t == mom.index[-1]:
            continue
        orden = list(m.sort_values(ascending=False).index)
        if rng is not None:
            orden = list(rng.permutation(orden))
        w = pd.Series(0.0, index=precios.columns)
        if modo == "LO":
            top = orden[:k]
            for a in top:
                ok = True
                if filtro == "abs":
                    ok = mom.loc[t, a] > cash_acum.loc[t]
                elif filtro == "sma10":
                    ok = precios.loc[t, a] > sma.loc[t, a]
                if ok:
                    w[a] = 1 / k
            n_cash = 1 - w.sum()
            if rng is not None and filtro != "no":
                # misma fracción en liquidez que la estrategia real en ese mes
                real_top = list(m.sort_values(ascending=False).index)[:k]
                n_ok = sum(1 for a in real_top if (mom.loc[t, a] > cash_acum.loc[t] if filtro == "abs"
                                                    else precios.loc[t, a] > sma.loc[t, a]))
                w[:] = 0.0
                for a in orden[:n_ok]:
                    w[a] = 1 / k
                n_cash = 1 - w.sum()
            r_mes = float((w * r.fillna(0)).sum() + n_cash * cash_sig.loc[t])
        else:
            w[orden[:k]] = 0.5 / k
            w[orden[-k:]] = -0.5 / k
            r_mes = float((w * r.fillna(0)).sum()) - 0.5 * coste_corto / 100 / 12
        rot = float((w - pesos_prev).abs().sum())
        r_mes -= rot * COSTE_LADO
        # deriva de los pesos con el mercado durante el mes
        crec = w * (1 + r.fillna(0))
        tot = crec.abs().sum()
        pesos_prev = crec / tot * w.abs().sum() if tot > 0 else w
        out[t + pd.offsets.MonthEnd(1)] = r_mes
    return pd.Series(out)


def ew(precios, cash):
    ret = precios.pct_change()
    return ret.mean(axis=1, skipna=True).dropna()


def metricas(r, cash):
    if len(r) < 6:
        return dict(n=len(r), cagr=np.nan, sharpe=np.nan, dd=np.nan, media=np.nan)
    c = cash.reindex(r.index).fillna(0)
    ex = r - c
    curva = (1 + r).cumprod()
    return dict(n=len(r), cagr=(curva.iloc[-1] ** (12 / len(r)) - 1) * 100,
                sharpe=ex.mean() / ex.std() * np.sqrt(12) if ex.std() > 0 else np.nan,
                dd=((curva / curva.cummax()) - 1).min() * 100, media=r.mean() * 100)


def tramo(r, nombre):
    a, b = TRAMOS[nombre]
    return r.loc[a:b]


def cumple(modo, m_est, m_bench):
    if modo == "LO":
        return m_est["sharpe"] > m_bench["sharpe"]
    return m_est["cagr"] > 0


def vecinos(p):
    for clave, valores in REJILLA.items():
        i = valores.index(p[clave])
        for j in (i - 1, i + 1):
            if 0 <= j < len(valores):
                q = dict(p)
                q[clave] = valores[j]
                yield q


def estudiar(universo, modo, m, cash, coste_corto, lineas):
    precios = m[UNIVERSOS[universo]].dropna(how="all")
    precios = precios.loc[precios.dropna().index[0]:]             # desde que existen todos
    bench = ew(precios, cash)
    combos = [dict(zip(REJILLA, v)) for v in itertools.product(*REJILLA.values())]
    if modo == "LS":
        combos = [c for c in combos if c["filtro"] == "no"]
    res = {}
    for c in combos:
        res[tuple(c.values())] = simular(precios, cash, c["look"], c["skip"], c["k"], c["filtro"], modo, coste_corto)
    clave_m = "sharpe" if modo == "LO" else "cagr"

    def m_tr(r, tr):
        return metricas(tramo(r, tr), cash)

    tabla = []
    for key, r in res.items():
        fila = dict(zip(REJILLA, key))
        for tr in TRAMOS:
            mt = m_tr(r, tr)
            fila[f"{tr}_{clave_m}"] = mt[clave_m]
            fila[f"{tr}_cagr"] = mt["cagr"]
        tabla.append(fila)
    tabla = pd.DataFrame(tabla)
    elegido = tabla.sort_values(f"train_{clave_m}", ascending=False).iloc[0]
    p = {k: elegido[k] for k in REJILLA}
    p["skip"], p["k"] = int(p["skip"]), int(p["k"])
    r = res[tuple(p.values())]

    lineas.append(f"\n## {universo} · {'solo largos' if modo == 'LO' else 'largo-corto'}\n")
    lineas.append(f"Desde {precios.index[0]:%Y-%m}, {precios.shape[1]} activos, {len(combos)} variantes. "
                  f"Elegida en entrenamiento: momento {p['look']} m, salto {p['skip']}, K={p['k']}, filtro {p['filtro']}.\n")
    lineas.append("| Tramo | Meses | CAGR % | Sharpe | Máx. caída % | Ref. CAGR % | Ref. Sharpe | Ref. caída % | Cumple | Azar |")
    lineas.append("|---|---|---|---|---|---|---|---|---|---|")
    veredicto = {}
    for tr in TRAMOS:
        me = m_tr(r, tr)
        mb = metricas(tramo(bench, tr), cash) if modo == "LO" else dict(cagr=0, sharpe=0, dd=0, media=0)
        ok = cumple(modo, me, mb)
        gana = None
        if tr != "train":
            azar = []
            for s in range(N_AZAR):
                ra = simular(precios, cash, p["look"], p["skip"], p["k"], p["filtro"], modo, coste_corto,
                             rng=np.random.default_rng(s))
                azar.append(m_tr(ra, tr)[clave_m])
            gana = sum(1 for x in azar if me[clave_m] > x)
        veredicto[tr] = (ok, gana)
        ref = (f"{mb['cagr']:.1f} | {mb['sharpe']:.2f} | {mb['dd']:.1f}" if modo == "LO" else "— | — | —")
        lineas.append(f"| {tr} | {me['n']} | {me['cagr']:.1f} | {me['sharpe']:.2f} | {me['dd']:.1f} | {ref} | "
                      f"{'sí' if ok else 'no'} | {'' if gana is None else f'{gana}/20'} |")

    # vecinos en test
    vs = [q for q in vecinos(p) if tuple(q.values()) in res]
    ok_v = 0
    for q in vs:
        me = m_tr(res[tuple(q.values())], "test")
        mb = metricas(tramo(bench, "test"), cash) if modo == "LO" else None
        ok_v += cumple(modo, me, mb or {})
    pct_v = ok_v / len(vs) * 100 if vs else 0
    # rejilla entera en test
    if modo == "LO":
        sb = metricas(tramo(bench, "test"), cash)["sharpe"]
        pct_rej = (tabla["test_sharpe"] > sb).mean() * 100
    else:
        pct_rej = (tabla["test_cagr"] > 0).mean() * 100
    # años de entrenamiento
    tr_r = tramo(r, "train")
    anos = []
    for y, g in tr_r.groupby(tr_r.index.year):
        if len(g) < 6:
            continue
        if modo == "LO":
            gb = tramo(bench, "train")
            gb = gb[gb.index.year == y]
            anos.append(metricas(g, cash)["sharpe"] > metricas(gb, cash)["sharpe"])
        else:
            anos.append((1 + g).prod() > 1)
    pct_anos = sum(anos) / len(anos) * 100 if anos else 0
    puertas = {
        "2 val": veredicto["val"][0], "2 test": veredicto["test"][0],
        "3 val": veredicto["val"][1] >= 16, "3 test": veredicto["test"][1] >= 16,
        "4 vecinos": pct_v >= 70, "6 años": pct_anos >= 50,
    }
    pasa = all(puertas.values())
    lineas.append(f"\nVecinos que cumplen en test: {ok_v}/{len(vs)} ({pct_v:.0f} %). Rejilla entera que cumple en test: "
                  f"{pct_rej:.0f} %. Años de entrenamiento que cumple: {sum(anos)}/{len(anos)} ({pct_anos:.0f} %).\n")
    lineas.append("Puertas: " + ", ".join(f"{k} {'✔' if v else '✘'}" for k, v in puertas.items())
                  + f" → **{'PASA' if pasa else 'NO PASA'}**\n")
    return dict(universo=universo, modo=modo, params=p, pasa=pasa, puertas=puertas, serie=r, bench=bench)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--coste-corto", type=float, default=3.0, help="coste anual de mantener cortos, %% del nocional")
    a = ap.parse_args()
    m, cash = cargar()
    lineas = ["# Rotación mensual de ETFs con datos largos", "",
              f"Coste por lado 0,1 %; coste de los cortos {a.coste_corto:.1f} %/año. Tramos: entrenamiento hasta 2008, "
              "validación 2009-2016, test 2017-oct 2026. Referencia LO: cartera equiponderada del universo "
              "rebalanceada cada mes. Azar: misma estructura (K, huecos en liquidez) con activos al azar."]
    resumen = []
    for u in ("MULTI", "SECTORES"):
        for modo in ("LO", "LS"):
            resumen.append(estudiar(u, modo, m, cash, a.coste_corto, lineas))
    # comprobación con ETFs reales: la variante elegida en SECTORES, aplicada a los XL* en test
    lineas.append("\n## Comprobación con los ETFs reales (SPDR XL*, la variante elegida en SECTORES)\n")
    precios = m[UNIVERSOS["XL_ETF"]].dropna()
    bench = ew(precios, cash)
    for res in resumen:
        if res["universo"] != "SECTORES":
            continue
        p = res["params"]
        k = min(p["k"], 3)
        r = simular(precios, cash, p["look"], p["skip"], k, p["filtro"], res["modo"], a.coste_corto)
        for tr in ("val", "test"):
            me = metricas(tramo(r, tr), cash)
            mb = metricas(tramo(bench, tr), cash)
            lineas.append(f"- {res['modo']} K={k} {tr}: CAGR {me['cagr']:.1f} %, Sharpe {me['sharpe']:.2f}, "
                          f"caída {me['dd']:.1f} % (equiponderada: CAGR {mb['cagr']:.1f} %, Sharpe {mb['sharpe']:.2f}, "
                          f"caída {mb['dd']:.1f} %)")
    lineas.append("\n## Resumen\n")
    for res in resumen:
        lineas.append(f"- {res['universo']} {res['modo']}: **{'PASA' if res['pasa'] else 'NO PASA'}** ({res['params']})")
    SALIDA.mkdir(parents=True, exist_ok=True)
    texto = "\n".join(lineas)
    (SALIDA / f"RESULTADOS_coste{a.coste_corto:g}.md").write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
