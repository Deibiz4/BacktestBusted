# -*- coding: utf-8 -*-
"""
Tendencia multimercado (time-series momentum) con datos largos (5-nov-2026).

Idea (Moskowitz-Ooi-Pedersen 2012 y los fondos de futuros): cada fin de mes, en cada mercado por separado, largo si su
rendimiento (sobre la liquidez) de los últimos L meses es positivo y corto si es negativo. Tamaño por volatilidad
(cada mercado aporta el mismo riesgo) o igual nocional. Pensada para CFD/futuros en un bróker con apalancamiento.

Universo (mensual):
  - Bolsas: VFINX, NAESX, VEURX, VPACX, VEIEX (fondos Vanguard con dividendos).
  - Bonos: VUSTX (largo), VFITX (medio).
  - Divisas frente al USD (FRED): JPY, GBP, EUR (1999+), CHF, CAD, AUD, NZD. Solo el precio: falta el carry.
  - Materias primas: WTI y Brent (spot FRED), cobre (FRED mensual), oro y plata (futuros Yahoo 2000+). Spot: falta
    el coste/beneficio del roll.
Rendimientos en exceso sobre la liquidez (letras a 3 meses): un CFD o futuro no rinde el interés del dinero.

Costes: 0,05 % por lado sobre la rotación del nocional, más un recargo de financiación anual sobre el nocional bruto
(--recargo, CFD típico 2-3 %/año; futuros ~0).

Listón (mensual): elegida en entrenamiento (≤2008) en una rejilla; val 2009-16 y test 2017-oct 2026 con CAGR > 0;
gana al azar (signos al azar, mismo tamaño) >= 16/20 en Sharpe en val y test; >= 70 % de vecinos con CAGR > 0 en test;
CAGR > 0 en al menos la mitad de los años de entrenamiento. Además se compara con «siempre largo» (mismo tamaño).

Uso: python scripts/auditoria/tendencia_multimercado.py [--recargo 2.5] [--vol-objetivo 10]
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
D_ETF = ROOT / "scratch" / "data_etf_largo" / "diario.csv"
D_FRED = ROOT / "scratch" / "data_tendencia"
SALIDA = ROOT / "estrategias" / "tendencia_multimercado"
TRAMOS = {"train": ("1900-01-01", "2008-12-31"), "val": ("2009-01-01", "2016-12-31"), "test": ("2017-01-01", "2100-01-01")}
COSTE_LADO = 0.0005
N_AZAR = 20
REJILLA = dict(look=["1", "3", "6", "9", "12", "mix"], senal=["signo", "sma"], tam=["vol", "igual"])
GRUPOS = {"Bolsas": ["VFINX", "NAESX", "VEURX", "VPACX", "VEIEX"], "Bonos": ["VUSTX", "VFITX"],
          "Divisas": ["JPY", "GBP", "EUR", "CHF", "CAD", "AUD", "NZD"], "Materias": ["WTI", "BRENT", "COBRE", "ORO", "PLATA"]}


def fred(id_):
    s = pd.read_csv(D_FRED / f"{id_}.csv", index_col=0, parse_dates=True).iloc[:, 0]
    return pd.to_numeric(s, errors="coerce").dropna()


def cargar():
    d = pd.read_csv(D_ETF, index_col=0, parse_dates=True)
    m = d.resample("ME").last()
    p = m[GRUPOS["Bolsas"] + GRUPOS["Bonos"]].copy()
    fx = {"JPY": 1 / fred("DEXJPUS"), "GBP": fred("DEXUSUK"), "EUR": fred("DEXUSEU"), "CHF": 1 / fred("DEXSZUS"),
          "CAD": 1 / fred("DEXCAUS"), "AUD": fred("DEXUSAL"), "NZD": fred("DEXUSNZ"),
          "WTI": fred("DCOILWTICO"), "BRENT": fred("DCOILBRENTEU"), "COBRE": fred("PCOPPUSDM")}
    for k, s in fx.items():
        s = s[s > 0]
        p[k] = s.resample("ME").last() if k != "COBRE" else s.resample("ME").last()
    oro = yf_futuro("GC=F")
    plata = yf_futuro("SI=F")
    p["ORO"], p["PLATA"] = oro, plata
    p = p.loc["1985-01-31":]
    cash = (fred("DTB3") / 100 / 12).resample("ME").mean().reindex(p.index).ffill()
    ret = p.pct_change(fill_method=None)
    exc = ret.sub(cash, axis=0)        # en exceso sobre la liquidez
    exc[[c for c in p.columns if c in GRUPOS["Divisas"] + GRUPOS["Materias"]]] = ret[[c for c in p.columns if c in GRUPOS["Divisas"] + GRUPOS["Materias"]]]
    return exc, cash


def yf_futuro(t):
    cache = D_FRED / f"{t.replace('=', '_')}.csv"
    if not cache.exists():
        import yfinance as yf
        s = yf.download(t, start="1999-01-01", auto_adjust=True, progress=False)["Close"].iloc[:, 0]
        s.to_csv(cache)
    s = pd.read_csv(cache, index_col=0, parse_dates=True).iloc[:, 0]
    return s.resample("ME").last()


def simular(exc, look, senal, tam, recargo, vol_obj, rng=None, siempre_largo=False):
    """Pesos fijados al cierre del mes t con datos hasta t; se aplican al rendimiento de t+1."""
    acum = (1 + exc.fillna(0)).cumprod().where(exc.notna())
    if look == "mix":
        mom = sum(acum / acum.shift(n) - 1 for n in (1, 3, 6, 12)) / 4
        n_sma = 12
    else:
        mom = acum / acum.shift(int(look)) - 1
        n_sma = max(int(look), 2)
    if senal == "sma":
        mom = acum / acum.rolling(n_sma).mean() - 1
    vol = exc.rolling(24, min_periods=12).std() * np.sqrt(12)
    sig = np.sign(mom)
    if siempre_largo:
        sig = sig.abs()
    if rng is not None:
        sig = pd.DataFrame(rng.choice([-1.0, 1.0], size=sig.shape), index=sig.index, columns=sig.columns).where(sig.notna())
    disponibles = sig.notna() & vol.notna() & exc.shift(-1).notna()
    n = disponibles.sum(axis=1)
    if tam == "vol":
        # cada mercado con vol 40 %/año, repartido entre los N -> cartera ~10-12 % si poco correlacionados
        base = (0.40 / vol).clip(upper=8)
    else:
        base = pd.DataFrame(1.0, index=sig.index, columns=sig.columns)
    w = (sig * base).where(disponibles).div(n.replace(0, np.nan), axis=0)
    # escala global para que la cartera apunte a vol_obj en entrenamiento (fija, sin mirar el futuro)
    r_bruto = (w * exc.shift(-1)).sum(axis=1, min_count=1)
    esc = 1.0
    if vol_obj:
        r_tr = r_bruto.loc[:"2008-11-30"].dropna()          # el de nov-2008 es el rendimiento de dic-2008
        if len(r_tr) > 24 and r_tr.std() > 0:
            esc = vol_obj / 100 / (r_tr.std() * np.sqrt(12))
    w = w * esc
    r = (w * exc.shift(-1)).sum(axis=1, min_count=1)
    rot = w.fillna(0).diff().abs().sum(axis=1)
    bruto = w.abs().sum(axis=1)
    r = r - rot * COSTE_LADO - bruto * recargo / 100 / 12
    r.index = r.index + pd.offsets.MonthEnd(1)
    return r.dropna(), float(bruto[bruto > 0].mean())


def metricas(r):
    if len(r) < 6:
        return dict(n=len(r), cagr=np.nan, sharpe=np.nan, dd=np.nan)
    curva = (1 + r).cumprod()
    return dict(n=len(r), cagr=(curva.iloc[-1] ** (12 / len(r)) - 1) * 100,
                sharpe=r.mean() / r.std() * np.sqrt(12) if r.std() > 0 else np.nan,
                dd=((curva / curva.cummax()) - 1).min() * 100)


def tramo(r, t):
    a, b = TRAMOS[t]
    return r.loc[a:b]


def vecinos(p):
    for clave, valores in REJILLA.items():
        i = valores.index(p[clave])
        for j in (i - 1, i + 1):
            if 0 <= j < len(valores):
                q = dict(p)
                q[clave] = valores[j]
                yield q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--recargo", type=float, default=2.5, help="financiación anual sobre el nocional bruto, %%")
    ap.add_argument("--vol-objetivo", type=float, default=10.0)
    a = ap.parse_args()
    exc, cash = cargar()
    exc = exc.loc["1986-01-31":]
    L = [f"# Tendencia multimercado (recargo {a.recargo:g} %/año, vol objetivo {a.vol_objetivo:g} %)", "",
         "Mercados con datos: " + ", ".join(f"{c} {exc[c].first_valid_index():%Y}" for c in exc.columns), ""]
    res = {}
    for v in itertools.product(*REJILLA.values()):
        p = dict(zip(REJILLA, v))
        res[v] = simular(exc, p["look"], p["senal"], p["tam"], a.recargo, a.vol_objetivo)
    filas = []
    for v, (r, br) in res.items():
        f = dict(zip(REJILLA, v), bruto=br)
        for t in TRAMOS:
            mt = metricas(tramo(r, t))
            f[f"{t}_cagr"], f[f"{t}_sharpe"] = mt["cagr"], mt["sharpe"]
        filas.append(f)
    tabla = pd.DataFrame(filas)
    el = tabla.sort_values("train_sharpe", ascending=False).iloc[0]
    p = {k: el[k] for k in REJILLA}
    r, bruto = res[tuple(p.values())]
    largo, _ = simular(exc, p["look"], p["senal"], p["tam"], a.recargo, a.vol_objetivo, siempre_largo=True)
    L.append(f"Elegida en entrenamiento entre {len(res)}: momento {p['look']} m, señal {p['senal']}, tamaño {p['tam']}. "
             f"Nocional bruto medio {bruto:.1f} veces el capital.\n")
    L.append("| Tramo | Meses | CAGR % | Sharpe | Máx. caída % | Siempre largo CAGR % | Sharpe | Caída % | Azar |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    ver = {}
    for t in TRAMOS:
        me, ml = metricas(tramo(r, t)), metricas(tramo(largo, t))
        gana = None
        if t != "train":
            az = [metricas(tramo(simular(exc, p["look"], p["senal"], p["tam"], a.recargo, a.vol_objetivo,
                                         rng=np.random.default_rng(s))[0], t))["sharpe"] for s in range(N_AZAR)]
            gana = sum(1 for x in az if me["sharpe"] > x)
        ver[t] = (me["cagr"] > 0, gana)
        L.append(f"| {t} | {me['n']} | {me['cagr']:.1f} | {me['sharpe']:.2f} | {me['dd']:.1f} | {ml['cagr']:.1f} | "
                 f"{ml['sharpe']:.2f} | {ml['dd']:.1f} | {'' if gana is None else f'{gana}/20'} |")
    vs = [q for q in vecinos(p)]
    ok_v = sum(metricas(tramo(res[tuple(q.values())][0], "test"))["cagr"] > 0 for q in vs)
    pct_v = ok_v / len(vs) * 100
    rej = (tabla["test_cagr"] > 0).mean() * 100
    tr = tramo(r, "train")
    anos = [(1 + g).prod() > 1 for _, g in tr.groupby(tr.index.year) if len(g) >= 6]
    pct_a = sum(anos) / len(anos) * 100
    puertas = {"2 val": ver["val"][0], "2 test": ver["test"][0], "3 val": ver["val"][1] >= 16,
               "3 test": ver["test"][1] >= 16, "4 vecinos": pct_v >= 70, "6 años": pct_a >= 50}
    L.append(f"\nVecinos con CAGR > 0 en test: {ok_v}/{len(vs)} ({pct_v:.0f} %). Rejilla entera: {rej:.0f} %. "
             f"Años de entrenamiento positivos: {sum(anos)}/{len(anos)} ({pct_a:.0f} %).\n")
    L.append("Puertas: " + ", ".join(f"{k} {'✔' if v else '✘'}" for k, v in puertas.items())
             + f" → **{'PASA' if all(puertas.values()) else 'NO PASA'}**\n")
    # por grupo y por año (la elegida)
    L.append("## Aportación por grupo (CAGR % de cada grupo solo, misma regla)\n")
    L.append("| Grupo | Train | Val | Test |")
    L.append("|---|---|---|---|")
    for g, cols in GRUPOS.items():
        rg, _ = simular(exc[[c for c in cols if c in exc]], p["look"], p["senal"], p["tam"], a.recargo, a.vol_objetivo)
        L.append(f"| {g} | " + " | ".join(f"{metricas(tramo(rg, t))['cagr']:.1f}" for t in TRAMOS) + " |")
    L.append("\n## Año a año (elegida)\n")
    L.append(" · ".join(f"{y}: {((1 + g).prod() - 1) * 100:+.1f} %" for y, g in r.groupby(r.index.year)))
    L.append("\n## Rejilla entera (CAGR % por tramo)\n")
    L.append(tabla.round(2).to_markdown(index=False))
    SALIDA.mkdir(parents=True, exist_ok=True)
    txt = "\n".join(L)
    (SALIDA / f"RESULTADOS_recargo{a.recargo:g}.md").write_text(txt, encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()
