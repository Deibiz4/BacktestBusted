"""Retest de Even Better Sinewave (Ehlers) en velas diarias (16-nov-2026).

En la bateria de octubre (estrategias_senal.py, clave "sinewave") se eligio 4H duracion=40 por R total de
entrenamiento y salio descartada. La variante 1D duracion=40 iba positiva en los tres tramos, pero se rescata
despues de ver val/test, asi que aqui se rehace la prueba completa SOLO en 1D con una rejilla propia
(duracion x stop), eligiendo otra vez con el entrenamiento y con todas las puertas del liston:
val y test > 0, gana al azar >= 16/20 en los dos, >= 70 % de variantes vecinas positivas en test, años regulares.

Uso: python scripts/auditoria/bateria/sinewave_1d.py
Salida: analisis/bateria_2026_10/sinewave_1d_retest.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor as M  # noqa: E402
from motor import Salida, Senales  # noqa: E402
import estrategias_senal as ES  # noqa: E402

RAIZ = Path(__file__).resolve().parents[3]
# Desde un worktree (wt_etf) las velas no estan: se usan las del checkout principal (..\bot_acciones\scratch)
_ALT = RAIZ.parent / "bot_acciones" / "scratch"
if not (RAIZ / "scratch" / "data_4h").exists() and (_ALT / "data_4h").exists():
    M.bh.D4, M.bh.D1 = _ALT / "data_4h", _ALT / "data_1d"


def g_sinewave_sl(datos, p):
    """La misma señal que ES.g_sinewave, con el stop (en ATR) y las velas de salida como parametros."""
    sen = Senales()
    for s in datos.df:
        df, o, h, l, c, atr, v = ES._base(datos, s)
        w = ES.ebsw(c, p["duracion"])
        largo, corto = ES._cruce_arriba(w, -0.9), ES._cruce_abajo(w, 0.9)
        sen.salidas_ind[s] = (corto, largo)
        for i in np.where(largo)[0]:
            if i > 250:
                sen.add(df, s, i, 1, c[i], p["sl"] * atr[i])
        for i in np.where(corto)[0]:
            if i > 250:
                sen.add(df, s, i, -1, c[i], p["sl"] * atr[i])
    return sen, Salida(velas=p["velas"])


def main():
    rejilla = {}
    for dur in (20, 30, 35, 40, 45, 50, 60):
        for sl in (1.5, 2.0, 3.0):
            rejilla[f"1D duracion={dur} SL{sl}"] = ("1D", dict(duracion=dur, sl=sl, velas=20))
    out = M.estudiar("Even Better Sinewave — John Ehlers (1D, retest)", rejilla, g_sinewave_sl)

    # detalle de la elegida: por años y por lado, y la variante original (duracion=40, SL 2)
    datos = M.Datos.de("1D")
    extra = {}
    for etiqueta in (out["elegido"], "1D duracion=40 SL2.0"):
        marco, p = rejilla[etiqueta]
        sen, sal = g_sinewave_sl(datos, p)
        res = M.cartera(datos, sen, sal)
        anios = {}
        for t, sym, d, r in res:
            anios.setdefault(t.year, []).append(r)
        extra[etiqueta] = {
            "por_anio": {a: dict(n=len(v), r=round(float(np.sum(v)), 2)) for a, v in sorted(anios.items())},
            "largos": {tr: M.resumen([x for x in res if x[2] == 1], tr) for tr in ("train", "val", "test")},
            "cortos": {tr: M.resumen([x for x in res if x[2] == -1], tr) for tr in ("train", "val", "test")},
        }
    out["detalle"] = extra
    destino = RAIZ / "analisis" / "bateria_2026_10" / "sinewave_1d_retest.json"
    destino.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    for etiqueta, e in extra.items():
        print(f"\n{etiqueta}")
        print("  por año:", "  ".join(f"{a}: {v['r']:+.1f} ({v['n']})" for a, v in e["por_anio"].items()))
        for lado in ("largos", "cortos"):
            print(f"  {lado}:", "  ".join(f"{tr} {e[lado][tr]['r']:+.1f} R ({e[lado][tr]['n']})" for tr in ("train", "val", "test")))
    print(f"\nGuardado en {destino}")


if __name__ == "__main__":
    main()
