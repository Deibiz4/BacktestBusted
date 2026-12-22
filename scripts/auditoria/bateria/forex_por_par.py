#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Todo el catalogo en forex CON CONFIGURACION INDEPENDIENTE POR PAR (9-oct-2026).
Reglas fijadas antes de ejecutar (estrategias/FOREX_POR_PAR_2026_10.md):

  - Universo: 10 pares + oro y plata (Dukascopy, desde 2016-01-01). Costes ECN + 5 $/lote, sin swaps.
  - Para cada estrategia y cada par: se simula cada variante de su rejilla con el par SOLO (una posicion a la vez).
    El par se queda con la variante de mayor R en ENTRENAMIENTO (< 2024-10-02), si tiene >= 30 operaciones y R > 0
    en entrenamiento; si ninguna lo cumple, el par no se opera. Nada de validacion ni test se usa para elegir.
  - Cartera: los pares elegidos con su configuracion, 4 posiciones como maximo, una por par.
  - Liston: val y test positivos; gana al azar >= 16/20 en los dos; la cartera con la SEGUNDA mejor variante de cada
    par tambien positiva en test (robustez); >= 3 pares elegidos; regular (>= mitad de años de train positivos).
Excluidas: las que necesitan datos solo de cripto (funding, prima, agresor, CVD, F&G, DVOL, COT, relacion con BTC),
los rankings entre monedas, la de 15 min y las de calendario/regimen con motor propio.

Uso: python scripts/auditoria/bateria/forex_por_par.py [clave ...]   (sin claves: todo, en paralelo)
"""
from __future__ import annotations

import json
import os
import random
import sys
import traceback
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

os.environ.setdefault("FX_DESDE", "2016-01-01")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor as M  # noqa: E402
import estrategias_forex as F  # noqa: E402
import estrategias_senal as E  # noqa: E402
import estrategias_1h as E1  # noqa: E402
import estrategias_bateria3 as B3  # noqa: E402
import estrategias_inventadas as INV  # noqa: E402

SALIDA = M.ROOT / "analisis" / "forex_por_par"
INSTR = F.PARES + F.METALES
MIN_OPS = 30
_LISTO = False


def preparar():
    global _LISTO
    if _LISTO:
        return
    for fx, alias in (("FX1H", "1H"), ("FX4H", "4H"), ("FX1D", "1D")):
        d = F.DatosFX(fx, INSTR)
        M.Datos._cache[fx] = d
        M.Datos._cache[alias] = d          # las rejillas del catalogo usan "1H"/"4H"/"1D"
    _LISTO = True


def catalogo():
    c = {}
    for k, e in E.ESTRATEGIAS.items():
        c[f"s5_{k}"] = (e["titulo"], e["gen"], e["rejilla"])
    for k, f in E1.FAMILIAS.items():
        c[f"h1_{k}"] = (f["titulo"], f["gen"], f["rejilla"])
        c[f"h4_{k}"] = (f["titulo"].replace("(1H)", "(4H)"), f["gen"], {et.replace("1H", "4H", 1): ("4H", p) for et, (m, p) in f["rejilla"].items()})
    for k, rej in E1.BATERIA_1H.items():
        c[f"s5h1_{k}"] = (E.ESTRATEGIAS[k]["titulo"] + " en 1H", E.ESTRATEGIAS[k]["gen"], rej)
    for k in ("mom_st", "rsi_ha", "cci_obv", "dema_st", "ichimoku_momst", "eficiencia_kaufman", "dhvd", "elder_3marcos"):
        f = B3.FAMILIAS[k]
        c[f"b3_{k}"] = (f["titulo"], f["gen"], f["rejilla"])
    for k in ("vortex_laguerre", "aroon_cmf", "mass_kst", "trix_ulcer", "efi_stc", "connors_klinger", "entropia_permutacion",
              "triple_compresion", "absorcion_mechas"):
        f = INV.FAMILIAS[k]
        c[f"inv_{k}"] = (f["titulo"], f["gen"], f["rejilla"])
    for k, f in F.FAMILIAS.items():
        c[f"fx_{k}"] = (f["titulo"], f["gen"], f["rejilla"])
    return c


def _por_simbolo(eventos):
    out = defaultdict(lambda: defaultdict(list))
    for t, lst in eventos.items():
        for x in lst:
            out[x[0]][t].append(x)
    return out


def cartera_mixta(grupos, cupo=M.CUPO):
    """grupos: [(datos, sen, sal, eventos)] con simbolos distintos. Cartera comun por orden de tiempo."""
    todos = []
    for gi, (datos, sen, sal, ev) in enumerate(grupos):
        for t, lst in ev.items():
            for x in lst:
                todos.append((t, gi, x))
    todos.sort(key=lambda z: (z[0], -z[2][6]))
    abiertas, res = {}, []
    for t, gi, (sym, i, d, e, sl_d, lim, prio) in todos:
        for s in [s for s, f in abiertas.items() if f <= t]:
            del abiertas[s]
        if sym in abiertas or len(abiertas) >= cupo:
            continue
        datos, sen, sal, _ = grupos[gi]
        r, j = M.simular(datos, sym, i, d, e, sl_d, sal, sen.salidas_ind.get(sym), sin_obj_primera=bool(lim))
        if r is None:
            continue
        abiertas[sym] = datos.df[sym]["dt"].iloc[j]
        res.append((t, sym, d, r))
    return res


def estudiar(clave):
    preparar()
    titulo, gen, rejilla = catalogo()[clave]
    var = {}
    por_par = defaultdict(dict)                    # sym -> etiqueta -> resumen train
    for et, (marco, p) in rejilla.items():
        datos = M.Datos.de(marco)
        sen, sal = gen(datos, p)
        evs = _por_simbolo(sen.eventos)
        var[et] = (datos, sen, sal, evs)
        for sym, ev in evs.items():
            res = M.cartera(datos, sen, sal, eventos=ev, cupo=1)
            por_par[sym][et] = M.resumen(res, "train")
    eleccion, segunda = {}, {}
    for sym, d in por_par.items():
        validas = sorted([et for et, x in d.items() if x["n"] >= MIN_OPS and x["r"] > 0], key=lambda et: d[et]["r"], reverse=True)
        if validas:
            eleccion[sym] = validas[0]
            segunda[sym] = validas[1] if len(validas) > 1 else validas[0]
    out = {"clave": clave, "estrategia": titulo, "pares_elegidos": eleccion, "n_pares": len(eleccion)}
    if len(eleccion) == 0:
        out.update(aprobada=False, motivo="ningún par gana en entrenamiento")
        return out

    def grupos_de(sel):
        g = defaultdict(lambda: defaultdict(list))
        for sym, et in sel.items():
            for t, lst in var[et][3][sym].items():
                g[et][t] += lst
        return [(var[et][0], var[et][1], var[et][2], ev) for et, ev in g.items()]

    res = cartera_mixta(grupos_de(eleccion))
    res2 = cartera_mixta(grupos_de(segunda))
    azar = []
    for s in range(M.SEMILLAS):
        rng = random.Random(100 + s)
        gs = [(dt, sn, sl, M.rm.eventos_momento_azar(ev, dt, rng)) for dt, sn, sl, ev in grupos_de(eleccion)]
        azar.append(cartera_mixta(gs))
    out["tramos"] = {}
    for tr in ("train", "val", "test"):
        x = M.resumen(res, tr)
        zs = [M.resumen(z, tr)["r_op"] for z in azar]
        x["azar_r_op"] = round(float(np.mean(zs)), 4)
        x["gana_al_azar"] = int(sum(x["r_op"] > z for z in zs))
        out["tramos"][tr] = x
    out["segunda_test_r"] = M.resumen(res2, "test")["r"]
    anios = pd.Series([x[3] for x in res if M.tramo(x[0]) == "train"], index=[x[0].year for x in res if M.tramo(x[0]) == "train"])
    pa = anios.groupby(level=0).sum() if len(anios) else pd.Series(dtype=float)
    out["anios_train_positivos"] = f"{int((pa > 0).sum())}/{len(pa)}"
    v, t = out["tramos"]["val"], out["tramos"]["test"]
    out["aprobada"] = bool(v["r"] > 0 and t["r"] > 0 and v["gana_al_azar"] >= 16 and t["gana_al_azar"] >= 16
                           and out["segunda_test_r"] > 0 and len(eleccion) >= 3 and len(pa) and (pa > 0).mean() >= 0.5)
    out["por_par"] = {sym: {tr: M.resumen([x for x in res if x[1] == sym], tr) for tr in ("train", "val", "test")} for sym in eleccion}
    return out


def _seguro(clave):
    try:
        return estudiar(clave)
    except Exception as e:
        return {"clave": clave, "error": f"{type(e).__name__}: {e}", "traza": traceback.format_exc()[-600:]}


def linea(o):
    if "error" in o:
        return f"  {o['clave']:<28} ERROR {o['error'][:90]}"
    if "tramos" not in o:
        return f"  {o['clave']:<28} {o.get('motivo')}"
    t = o["tramos"]
    return (f"  {o['clave']:<28} pares {o['n_pares']:>2} | train {t['train']['r']:+7.1f} | val {t['val']['r']:+7.1f} ({t['val']['gana_al_azar']}/20) | "
            f"test {t['test']['r']:+7.1f} ({t['test']['gana_al_azar']}/20) | 2.a {o['segunda_test_r']:+6.1f} | años {o['anios_train_positivos']} "
            f"=> {'APROBADA' if o['aprobada'] else 'no'}")


def main(claves):
    SALIDA.mkdir(parents=True, exist_ok=True)
    claves = claves or list(catalogo())
    hechas = []
    with ProcessPoolExecutor(int(os.environ.get("FX_PROCESOS", "6"))) as ex:
        fut = {ex.submit(_seguro, k): k for k in claves}
        for f in as_completed(fut):
            o = f.result()
            (SALIDA / f"{o['clave']}.json").write_text(json.dumps(o, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
            print(linea(o), flush=True)
            hechas.append(o)
    print("\nRESUMEN (aprobadas primero)")
    for o in sorted(hechas, key=lambda o: (not o.get("aprobada"), -(o.get("tramos", {}).get("test", {}).get("r", -1e9)))):
        print(linea(o))


if __name__ == "__main__":
    main(sys.argv[1:])
