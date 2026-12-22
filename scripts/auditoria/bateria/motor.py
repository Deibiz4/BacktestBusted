#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor comun de la bateria de estrategias pendientes (estrategias/BATERIA_PENDIENTES_2026_10.md).

Todas las estrategias de señal pasan por aqui con el MISMO metodo:
  - 32 monedas de la watchlist en Hyperliquid; velas de Binance en 1D (4h agrupadas), 4H y 1H.
  - Tramos: entrenamiento < 2024-10-02 <= validacion < 2025-10-02 <= test.
  - Cartera: cupo 4, una posicion por moneda, prioridad por la que da cada estrategia.
  - Entrada al cierre de la vela de señal (o al nivel de ruptura en las de orden stop).
  - Salidas: stop intravela (primero), objetivo en R intravela, salida por indicador al cierre, salida
    por tiempo al cierre de la vela i+K; tope de 500 velas.
  - Costes: 0,05 % por lado y funding 0,01 %/8 h en contra.
  - Parametros comunes elegidos SOLO con entrenamiento (R total de la cartera).
  - Control: mismas señales en velas al azar del mismo año y moneda (20 semillas).
  - Liston: positiva en val y test, >= 16/20 frente al azar en los dos, >= 70 % de la rejilla
    positiva en test.
Tambien genera los ficheros estandar de cada carpeta (README, CSV por moneda, bot_config, guion).
"""
from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts" / "auditoria"))
import backtest_historico_estrategias as bh  # noqa: E402
import keltner_universo_ampliado as ku  # noqa: E402
import retest_multi as rm  # noqa: E402

VAL_INI, TEST_INI = pd.Timestamp("2024-10-02"), pd.Timestamp("2025-10-02")
CUPO = 4
FEE = 0.0005
FUNDING_H = 0.0001 / 8
MAX_VELAS = 500
HORAS = {"1D": 24, "4H": 4, "1H": 1, "15M": 0.25}
SEMILLAS = 20


def tramo(t):
    return "train" if t < VAL_INI else ("val" if t < TEST_INI else "test")


# ═══════════════════════ Datos ═══════════════════════

def _cargar_1h(sym):
    for nombre in (f"{sym}_1h.csv", f"{sym}USDT_1h.csv"):
        p = ROOT / "scratch" / "data_1h" / nombre
        if p.exists():
            d = pd.read_csv(p)
            c0 = d.columns[0]
            t = pd.to_datetime(d[c0], unit="ms") if np.issubdtype(d[c0].dtype, np.number) else pd.to_datetime(d[c0])
            out = pd.DataFrame({"dt": t, "open": d.iloc[:, 1], "high": d.iloc[:, 2], "low": d.iloc[:, 3],
                                "close": d.iloc[:, 4], "volume": d.iloc[:, 5] if d.shape[1] > 5 else np.nan})
            return out.dropna(subset=["close"]).drop_duplicates("dt").sort_values("dt").reset_index(drop=True)
    return None


def _cargar_15m(sym):
    # bateria 3 (6-oct): velas de 15 m de data.binance.vision (scripts/auditoria/bateria/datos_externos.py)
    p = ROOT / "scratch" / "data_15m" / f"{sym}_15m.csv"
    if not p.exists():
        return None
    d = pd.read_csv(p)
    d.insert(0, "dt", pd.to_datetime(d.pop("timestamp"), unit="ms"))
    return d.dropna(subset=["close"]).drop_duplicates("dt").sort_values("dt").reset_index(drop=True)


def _cargar(sym, marco):
    if marco == "15M":
        return _cargar_15m(sym)
    if marco == "1H":
        return _cargar_1h(sym)
    d = bh.cargar(sym, "4h")
    if d is None:
        return None
    if marco == "4H":
        return d
    g = d.set_index("dt").resample("1D").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
    return g.dropna(subset=["close"]).reset_index()


class Datos:
    """Interfaz compatible con backtest_cupo_sin_tp.Datos (df, pos, arr) + horas por vela."""
    _cache: Dict[str, "Datos"] = {}

    def __init__(self, marco):
        self.marco, self.horas = marco, HORAS[marco]
        dfs = {s: _cargar(s, marco) for s in ku.universo()}
        self.df = {s: d.reset_index(drop=True) for s, d in dfs.items() if d is not None and len(d) > 400}
        if not self.df:
            raise SystemExit(f"No hay velas de {marco} en scratch/. Descárgalas con: python scripts/descargar_datos.py")
        # en 15 m el indice por fecha ocuparia demasiada memoria y nadie lo usa
        self.pos = {} if marco == "15M" else {s: {t: k for k, t in enumerate(d["dt"])} for s, d in self.df.items()}
        self.arr = {s: (d["high"].to_numpy(float), d["low"].to_numpy(float), d["close"].to_numpy(float), bh.atr_rma(d))
                    for s, d in self.df.items()}

    @classmethod
    def de(cls, marco):
        if marco not in cls._cache:
            cls._cache[marco] = cls(marco)
        return cls._cache[marco]


# ═══════════════════════ Indicadores ═══════════════════════

def sma(x, n):
    return pd.Series(x).rolling(n).mean().to_numpy()


def ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().to_numpy()


def rsi(c, n):
    d = np.diff(c, prepend=np.nan)
    up = pd.Series(np.where(d > 0, d, 0.0)).ewm(alpha=1 / n, adjust=False).mean()
    dn = pd.Series(np.where(d < 0, -d, 0.0)).ewm(alpha=1 / n, adjust=False).mean()
    return (100 - 100 / (1 + up / dn.replace(0, np.nan))).to_numpy()


def adx(h, l, c, n=14):
    up, dn = np.diff(h, prepend=np.nan), -np.diff(l, prepend=np.nan)
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    c1 = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - l, np.abs(h - c1), np.abs(l - c1)]), axis=0)
    w = lambda x: pd.Series(x).ewm(alpha=1 / n, adjust=False).mean()
    atr = w(tr)
    pdi, mdi = 100 * w(pdm) / atr, 100 * w(mdm) / atr
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return w(dx.fillna(0)).to_numpy()


def media_movil_max(x, n):
    return pd.Series(x).rolling(n).max().to_numpy()


def media_movil_min(x, n):
    return pd.Series(x).rolling(n).min().to_numpy()


# ═══════════════════════ Señales y salidas ═══════════════════════

@dataclass
class Salida:
    """Como sale una operacion. Distancias en multiplos del stop (R) o en velas."""
    objetivo_r: Optional[float] = None          # objetivo a X R
    velas: Optional[int] = None                 # salida por tiempo
    salida_largo: Optional[np.ndarray] = None   # bool por vela: cerrar largo al cierre (por moneda, via dict)
    salida_corto: Optional[np.ndarray] = None


@dataclass
class Senales:
    """eventos: dt -> [(sym, i, d, entrada, dist_stop, 0.0, prioridad)];
    salidas_ind: sym -> (bool largo, bool corto) para salidas por indicador."""
    eventos: Dict = field(default_factory=lambda: defaultdict(list))
    salidas_ind: Dict = field(default_factory=dict)

    def add(self, df, sym, i, d, e, sl_d, prio=0.0, limite=False):
        """limite=True: entrada con orden limite en la vela i+1; en esa vela no se cuenta el objetivo (no se
        sabe si el precio lo toco antes o despues de llenarse la orden)."""
        if not (np.isfinite(e) and np.isfinite(sl_d)) or sl_d <= 0 or sl_d > 0.25 * e:
            return
        self.eventos[df["dt"].iloc[i]].append((sym, int(i), int(d), float(e), float(sl_d), 1.0 if limite else 0.0, float(prio)))


def simular(datos, sym, i, d, e, sl_d, salida: Salida, ind=None, sin_obj_primera=False):
    h, l, c, _ = datos.arr[sym]
    n = len(c)
    fin = min(n - 1, i + (salida.velas if salida.velas else MAX_VELAS))
    if fin <= i:
        return None, i
    stop = e - d * sl_d
    obj = e + d * salida.objetivo_r * sl_d if salida.objetivo_r else None
    px, j = None, i
    for j in range(i + 1, fin + 1):
        if (d == 1 and l[j] <= stop) or (d == -1 and h[j] >= stop):
            px = stop
            break
        if obj is not None and not (sin_obj_primera and j == i + 1) and ((d == 1 and h[j] >= obj) or (d == -1 and l[j] <= obj)):
            px = obj
            break
        if ind is not None:
            sal = ind[0] if d == 1 else ind[1]
            if sal is not None and sal[j]:
                px = c[j]
                break
    if px is None:
        px = c[j]
    # 9-oct-2026: costes por simbolo opcionales (forex: spread + comision, sin funding)
    fee = getattr(datos, "fee", {}).get(sym, FEE)
    fun = getattr(datos, "funding_h", FUNDING_H)
    r = d * (px - e) / sl_d - 2 * fee * e / sl_d - (j - i) * datos.horas * fun * e / sl_d
    return r, j


def cartera(datos, sen: Senales, salida: Salida, eventos=None, cupo=CUPO):
    ev = eventos if eventos is not None else sen.eventos
    abiertas, res = {}, []
    for t in sorted(ev):
        for s in [s for s, f in abiertas.items() if f <= t]:
            del abiertas[s]
        for (sym, i, d, e, sl_d, lim, prio) in sorted(ev[t], key=lambda x: -x[6]):
            if sym in abiertas or len(abiertas) >= cupo:
                continue
            r, j = simular(datos, sym, i, d, e, sl_d, salida, sen.salidas_ind.get(sym), sin_obj_primera=bool(lim))
            if r is None:
                continue
            abiertas[sym] = datos.df[sym]["dt"].iloc[j]
            res.append((t, sym, d, r))
    return res


def resumen(res, tr=None):
    r = np.array([x[3] for x in res if tr is None or tramo(x[0]) == tr])
    if len(r) == 0:
        return dict(n=0, r=0.0, r_op=0.0, wr=0.0, pf=None, dd=0.0, racha=0, calmar=None)
    cum = np.cumsum(r)
    dd = float((np.maximum.accumulate(cum) - cum).max())
    st = mx = 0
    for v in r:
        st = st + 1 if v <= 0 else 0
        mx = max(mx, st)
    g, p = r[r > 0].sum(), -r[r <= 0].sum()
    return dict(n=int(len(r)), r=round(float(r.sum()), 2), r_op=round(float(r.mean()), 4), wr=round(float((r > 0).mean()) * 100, 1),
                pf=round(float(g / p), 2) if p > 0 else None, dd=round(dd, 2), racha=int(mx),
                calmar=round(float(r.sum()) / dd, 2) if dd > 0 else None)


# ═══════════════════════ Sharpe deflactado (6-dic-2026) ═══════════════════════
# Bailey y López de Prado (2014). Cuantas más ideas se prueban, más fácil es que la mejor salga bonita por suerte.
# Devuelve la probabilidad de que la ventaja por operación sea real y no la mejor de N ideas sin ventaja.
# ENSAYOS_PREVIOS: ideas cuyo test ya se vio con scripts antes del probador (batería de oct ~95, inventadas 15 y
# unas 40 sueltas de oct-nov: DEMA+ST, Triple RSI, Kronos, 151 estrategias, QuantDinger, ETFs, TSMOM, Elliott,
# desbloqueos, posicionamiento, filtros de cartera, Zeiierman, LuxAlgo, Williams %R, Sinewave, RSI W...). Estimación
# redonda y a la baja; el probador suma las que revela.
ENSAYOS_PREVIOS = 150
EULER_GAMMA = 0.5772156649


def maximo_esperado_por_suerte(n_ensayos: int) -> float:
    """E[max] de n_ensayos normales estándar: el mejor resultado (en desviaciones) que da la suerte sola."""
    from statistics import NormalDist
    nd, n = NormalDist(), max(int(n_ensayos), 2)
    return (1 - EULER_GAMMA) * nd.inv_cdf(1 - 1 / n) + EULER_GAMMA * nd.inv_cdf(1 - 1 / (n * np.e))


def sharpe_deflactado(r, n_ensayos: int) -> dict:
    """r: resultado de cada operación (R) fuera de muestra. Sharpe por operación frente al listón de la suerte
    sr0 = E[max] / sqrt(T-1), corregido por asimetría y colas. Puerta: dsr >= 0,95."""
    from statistics import NormalDist
    r = np.asarray(r, dtype=float)
    T = len(r)
    if T < 10 or r.std() == 0:
        return dict(dsr=0.0, sr=0.0, sr0=None, n=T, ensayos=int(n_ensayos))
    sd = r.std()
    sr = r.mean() / sd
    z = r - r.mean()
    g3, g4 = float((z ** 3).mean() / sd ** 3), float((z ** 4).mean() / sd ** 4)
    sr0 = maximo_esperado_por_suerte(n_ensayos) / np.sqrt(T - 1)
    den = max(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2, 1e-9)
    dsr = NormalDist().cdf((sr - sr0) * np.sqrt(T - 1) / np.sqrt(den))
    return dict(dsr=round(float(dsr), 3), sr=round(float(sr), 4), sr0=round(float(sr0), 4), n=T, ensayos=int(n_ensayos))


# ═══════════════════════ Estudio completo de una estrategia ═══════════════════════

def estudiar(nombre: str, rejilla: Dict[str, tuple], generar: Callable, verbose=True):
    """rejilla: etiqueta -> (marco, params). generar(datos, params) -> (Senales, Salida)."""
    resultados = {}
    for etiqueta, (marco, params) in rejilla.items():
        datos = Datos.de(marco)
        sen, sal = generar(datos, params)
        resultados[etiqueta] = (marco, params, sen, sal, cartera(datos, sen, sal))
    orden = sorted(resultados, key=lambda k: resumen(resultados[k][4], "train")["r"], reverse=True)
    eleg = orden[0]
    marco, params, sen, sal, res = resultados[eleg]
    datos = Datos.de(marco)
    azar = [cartera(datos, sen, sal, eventos=rm.eventos_momento_azar(sen.eventos, datos, random.Random(100 + s))) for s in range(SEMILLAS)]
    out = {"estrategia": nombre, "elegido": eleg, "marco": marco, "params": params, "tramos": {}}
    for tr in ("train", "val", "test"):
        x = resumen(res, tr)
        zs = [resumen(z, tr)["r_op"] for z in azar]
        x["azar_r_op"] = round(float(np.mean(zs)), 4)
        x["gana_al_azar"] = int(sum(x["r_op"] > z for z in zs))
        out["tramos"][tr] = x
    otros = [k for k in resultados if k != eleg]
    pos = float(np.mean([resumen(resultados[k][4], "test")["r"] > 0 for k in otros])) * 100 if otros else 0.0
    v, t = out["tramos"]["val"], out["tramos"]["test"]
    out["vecinos_test_positivos_pct"] = round(pos)
    # 6.a condicion del liston (6-oct-2026): regular por años, positiva en >= la mitad de los años de entrenamiento
    anios = pd.Series([x[3] for x in res if tramo(x[0]) == "train"], index=[x[0].year for x in res if tramo(x[0]) == "train"])
    por_anio = anios.groupby(level=0).sum() if len(anios) else pd.Series(dtype=float)
    out["anios_train_positivos"] = f"{int((por_anio > 0).sum())}/{len(por_anio)}"
    regular = len(por_anio) > 0 and (por_anio > 0).mean() >= 0.5
    out["aprobada"] = bool(v["r"] > 0 and t["r"] > 0 and v["gana_al_azar"] >= 16 and t["gana_al_azar"] >= 16 and pos >= 70 and regular)
    out["rejilla"] = {k: {tr: resumen(resultados[k][4], tr) for tr in ("train", "val", "test")} for k in resultados}
    out["por_moneda"] = por_moneda(res)
    if verbose:
        print(f"\n{'=' * 96}\n{nombre}: elegido en entrenamiento -> {eleg}")
        for k in orden[:6]:
            x = resumen(resultados[k][4], "train")
            print(f"   {k:<44} train R={x['r']:+8.1f} n={x['n']}")
        for tr in ("train", "val", "test"):
            x = out["tramos"][tr]
            print(f"   {tr:<5} n={x['n']:>5} R={x['r']:+8.1f} R/op={x['r_op']:+.3f} WR={x['wr']}% PF={x['pf']} DD={x['dd']}R | "
                  f"azar {x['azar_r_op']:+.3f} (gana {x['gana_al_azar']}/20)")
        print(f"   rejilla positiva en test: {pos:.0f} % | años de entrenamiento positivos: {out['anios_train_positivos']}  =>  {'APROBADA' if out['aprobada'] else 'NO APROBADA'}")
    return out


def por_moneda(res):
    filas = {}
    for sym in sorted({x[1] for x in res}):
        sub = [x for x in res if x[1] == sym]
        filas[sym] = {"is": resumen(sub, "train"), "oos": resumen(sub, "test")}
    return filas


# ═══════════════════════ Ficheros estandar de la carpeta ═══════════════════════

def veredicto_moneda(is_, oos):
    """Arbol de decision de la guia de auditoria (Risk Filter v2.1), solo informativo por moneda."""
    if oos["n"] < 20 or is_["n"] < 30:
        return "MUESTRA INSUFICIENTE (Sin Confianza)"
    if (is_["pf"] or 0) < 1.05 or is_["r"] <= 0:
        return "DESCARTADA (Falso Positivo IS / Sobreajuste Inverso)"
    if oos["r"] <= 0 or (oos["pf"] or 0) < 1.0:
        return "DESCARTADA (Alto Riesgo OOS)"
    if oos["dd"] > 8:
        return "DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R)"
    if oos["racha"] > 6:
        return "DESCARTADA (Racha de Pérdidas > 6)"
    if oos["wr"] < 38:
        return "DESCARTADA (Win Rate Bajo < 38%)"
    if (oos["pf"] or 0) < 1.10 or (oos["calmar"] or 0) < 1.5:
        return "BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5)"
    return "VALIDADA (Robusta — Risk Filter v2.1)"


def escribir_carpeta(carpeta: str, titulo: str, descripcion: str, reglas: List[str], out: dict, notas: List[str] = ()):
    d = ROOT / "estrategias" / carpeta
    d.mkdir(parents=True, exist_ok=True)
    tr = out["tramos"]
    estado = "✅ APROBADA (pasa a papel)" if out["aprobada"] else "🔴 DESCARTADA"
    # CSV por moneda
    cab = ["Moneda", "Estado", "Timeframe", "Config", "IS Trades", "IS WR (%)", "IS PF", "IS PnL (R)", "IS MaxDD (R)", "IS MaxStreak",
           "IS Calmar", "OOS Trades", "OOS WR (%)", "OOS PF", "OOS PnL(R)", "OOS MaxDD(R)", "OOS MaxStreak", "OOS Calmar", "Veredicto"]
    filas = []
    for sym, m in out["por_moneda"].items():
        i, o = m["is"], m["oos"]
        filas.append([sym, veredicto_moneda(i, o), out["marco"], out["elegido"], i["n"], i["wr"], i["pf"], i["r"], i["dd"], i["racha"],
                      i["calmar"], o["n"], o["wr"], o["pf"], o["r"], o["dd"], o["racha"], o["calmar"],
                      "Solo informativo: el veredicto es de cartera (ver README)"])
    pd.DataFrame(filas, columns=cab).to_csv(d / "monedas_validadas_y_descartadas.csv", index=False, encoding="utf-8-sig")
    # bot_config
    json.dump({"strategy_name": titulo, "timeframe": out["marco"], "estado": estado, "auditoria": "bateria_pendientes_2026_10",
               # el bot antiguo de señales emite de cualquier carpeta con monedas "VALIDADA" salvo status DISABLED
               "status": "ACTIVE" if out["aprobada"] else "DISABLED",
               "metodologia": "Parametros comunes a 32 monedas elegidos solo con entrenamiento (< 2024-10-02); cartera cupo 4; "
                              "validacion y test con control de momento al azar (20 semillas) y rejilla de vecinos.",
               "parametros": out["params"], "configuracion_elegida": out["elegido"], "resultados": tr,
               "vecinos_test_positivos_pct": out["vecinos_test_positivos_pct"], "aprobada": out["aprobada"],
               "coins": [{"symbol": s, "estado_oos": veredicto_moneda(m["is"], m["oos"])} for s, m in out["por_moneda"].items()]},
              open(d / "bot_config.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False, default=str)
    # README
    fila = lambda t, x: (f"| {t} | {x['n']} | {x['r']:+.1f} | {x['r_op']:+.3f} | {x['wr']} % | {x['pf']} | {x['dd']} | "
                         f"{x['gana_al_azar']}/20 |")
    lineas = [f"# {titulo}", "", f"> **Veredicto ({pd.Timestamp.now():%d-%m-%Y}): {estado}**", "",
              descripcion, "", "## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)", ""]
    lineas += [f"- {r}" for r in reglas]
    lineas += ["", "## Método", "",
               "- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).",
               "- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.",
               "- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).",
               f"- Configuración elegida en entrenamiento: **{out['elegido']}** ({out['marco']}).", "",
               "## Resultados (cartera)", "",
               "| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |",
               "|---|---|---|---|---|---|---|---|",
               fila("Entrenamiento", tr["train"]), fila("Validación", tr["val"]), fila("Test", tr["test"]), "",
               f"Rejilla positiva en test: **{out['vecinos_test_positivos_pct']} %** (el listón pide ≥ 70 %).", ""]
    if notas:
        lineas += ["## Notas", ""] + [f"- {n}" for n in notas] + [""]
    lineas += ["## Ficheros", "",
               "- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.",
               "- `bot_config.json`: parámetros, resultados y veredicto.",
               "- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).", "",
               "Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia)."]
    (d / "README.md").write_text("\n".join(lineas), encoding="utf-8")
    escribir_guion(d, titulo, descripcion, reglas, out, estado)


def escribir_guion(d, titulo, descripcion, reglas, out, estado):
    tr = out["tramos"]
    txt = f"""# 🎬 Guión de Vídeo: {titulo}

## 📌 Ficha técnica
- **Estrategia:** `{d.name}`
- **Marco temporal:** {out['marco']}
- **Universo:** 32 criptomonedas de Hyperliquid, mismas reglas para todas.
- **Costes:** comisiones de 0,05 % por lado + funding.
- **Veredicto:** {estado}

---

## 🎥 Guión (~6 minutos)

### [00:00 - 00:45] El gancho
> *"{titulo}: una estrategia que circula en libros y redes como una ventaja probada. Hoy la sometemos a la prueba que casi nadie hace: mismas reglas para 32 criptomonedas, parámetros elegidos solo con datos antiguos y un examen final en el último año, que el sistema no había visto nunca."*

### [00:45 - 02:00] Cómo funciona
> *"{descripcion}"*
{chr(10).join(f'> - {r}' for r in reglas)}

### [02:00 - 03:30] El método (por qué este test es distinto)
> *"Elegimos los parámetros solo con los datos hasta octubre de 2024. Después lo miramos en dos años que no había visto, con 4 posiciones como máximo, comisiones y funding. Y lo comparamos con lo mismo pero entrando en momentos al azar: si no le gana al azar, no hay ventaja."*

### [03:30 - 05:00] Los resultados
> *"En el periodo de entrenamiento: {tr['train']['n']} operaciones y {tr['train']['r']:+.1f} R.*
> *En validación: {tr['val']['r']:+.1f} R ({tr['val']['r_op']:+.3f} R por operación), gana al azar en {tr['val']['gana_al_azar']} de 20 sorteos.*
> *En el test final: {tr['test']['r']:+.1f} R ({tr['test']['r_op']:+.3f} R por operación), gana al azar en {tr['test']['gana_al_azar']} de 20.*
> *Y de todas las variantes probadas, el {out['vecinos_test_positivos_pct']} % fueron positivas en el test."*

### [05:00 - 06:00] Conclusión
> *"{'Pasa todos los filtros: la llevamos a una prueba en papel de 2-3 meses antes de arriesgar un euro.' if out['aprobada'] else 'No pasa. Lo que funciona en un gráfico escogido a mano no aguanta cuando se prueba en serio, en muchas monedas y en datos que no ha visto.'}"*
"""


def guardar_resultado(carpeta, out):
    p = ROOT / "analisis" / "bateria_2026_10"
    p.mkdir(parents=True, exist_ok=True)
    (p / f"{carpeta}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
