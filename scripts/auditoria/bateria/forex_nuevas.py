#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Forex con configuracion por par: las estrategias probadas en cripto DESPUES del 9-oct-2026 (8-dic-2026, peticion del
"busca algo que funcione en forex con lo que ya tenemos testado").

Mismo metodo y mismo liston que forex_por_par.py (estrategias/FOREX_POR_PAR_2026_10.md), fijados antes de ejecutar:
  - 10 pares + oro y plata, Dukascopy desde 2016, costes ECN + 5 $/lote, sin swaps.
  - Por par: la variante de mayor R en ENTRENAMIENTO (< 2024-10-02) con >= 30 operaciones y R > 0; si no hay, fuera.
  - Cartera de los pares elegidos, cupo 4. Liston: val y test > 0; gana al azar >= 16/20 en los dos; la cartera con la
    segunda mejor variante de cada par positiva en test; >= 3 pares; >= mitad de años de entrenamiento positivos.
Ensayos: los 121 de octubre + los de aqui. Con ~140 pruebas y este liston se esperan ~4 aprobadas por azar.

Estrategias nuevas (las que usan el motor de la bateria; las de motor propio -DEMA200+SuperTrend, Triple RSI,
%R+EMA+VWAP, MKB UT Bot- y las de minutos quedan fuera):
  EMA 8/21 + ruptura + retest (1H, 4H) · Golden Cross 50/200 (1D) · LRL Map (4H) · UT Bot TradeIQ (1H, 4H)
  · SuperTrend AI de LuxAlgo (1H, 4H, 1D) · fichas del probador: DaviddTech 1-7, Donchian 55 + ADX.

Uso: python scripts/auditoria/bateria/forex_nuevas.py [clave ...]   (FX_PROCESOS=n procesos, por defecto 3)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("FX_PROCESOS", "3")
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI.parents[2] / "probador"))
import forex_por_par as FP  # noqa: E402
import motor as M  # noqa: E402

FP.SALIDA = M.ROOT / "analisis" / "forex_nuevas"
FICHAS = M.ROOT / "probador" / "fichas"
_EVS = {}


def _fichas():
    import nucleo as N
    out = {}
    for f in sorted(FICHAS.glob("*.yaml")):
        if f.stem == "rsi2_connors":            # ya estaba en el catalogo de octubre (RSI(2) de Connors)
            continue
        fn = N.normalizar(N.leer_texto(f.read_text(encoding="utf-8")))
        rej = {}
        for etq, marco, lados, p in N.variantes(fn):
            if marco not in ("1H", "4H", "1D"):
                continue
            rej[f"{marco} {etq}" if marco not in etq else etq] = (marco, dict(p, _ficha=f.stem, _lados=lados))
        if rej:
            out[f"pr_{f.stem}"] = (f"Probador: {fn.get('nombre', f.stem)}", _gen_ficha, rej)
    return out


def _gen_ficha(datos, p):
    import nucleo as N
    fn = N.normalizar(N.leer_texto((FICHAS / f"{p['_ficha']}.yaml").read_text(encoding="utf-8")))
    evs = _EVS.setdefault(p["_ficha"], N.Evaluadores())
    q = {k: v for k, v in p.items() if not k.startswith("_")}
    return N.generar(datos, fn, p["_lados"], q, evs)


def _gen_ut(datos, p):
    import ut_bot as U
    return U.generar(datos, p), M.Salida()


def nuevas():
    import ema821_retest as EM
    import golden_cross as GC
    import lrl_map as LR
    import supertrend_ai as ST
    c = {}
    for m in ("1H", "4H"):
        c[f"ema821_{m}"] = (f"EMA 8/21 + ruptura + retest ({m})", EM.generar, EM.rejilla(m))
        c[f"utbot_{m}"] = (f"UT Bot TradeIQ ({m})", _gen_ut,
                           {f"{m} key{k} atr{a} vol{v} sl{s}": (m, dict(key=k, atr=a, vol=v, sl=s))
                            for k in (2.0, 3.0, 4.0) for a in (10, 14) for v in (0, 1.2) for s in (1.5, 2.0, 3.0)})
    for m in ("1H", "4H", "1D"):
        c[f"stai_{m}"] = (f"SuperTrend AI LuxAlgo ({m})", ST.generar,
                          {f"{m} memoria{me} nota>={no} {la}": (m, dict(memoria=me, nota=no, lados=la))
                           for me in (10, 20) for no in (0, 3, 5) for la in ("ambos", "largos")})
    f = GC.FAMILIAS["golden_cross"]
    c["golden_cross"] = (f["titulo"], f["gen"], f["rejilla"])
    f = LR.FAMILIAS["lrl_map"]
    c["lrl_map"] = ("LRL Map [Herman] (4H)", f["gen"], f["rejilla"])
    c.update(_fichas())
    return c


FP.catalogo = nuevas

if __name__ == "__main__":
    FP.main(sys.argv[1:])
