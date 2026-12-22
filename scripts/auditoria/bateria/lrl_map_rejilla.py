#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LRL Map [Herman]: rejilla ampliada (7-nov-2026 «por si acaso»). Mismas reglas que lrl_map.py;
cambian el marco y los parámetros. Cada marco se estudia por separado (elección solo con entrenamiento, 20 sorteos al
azar y vecinas = el resto de la rejilla de ese marco), con las 32 monedas y solo con BTC.
  - 1H con marcos superiores 4H/8H/12H · 4H con 8H/12H/1D · 1D con 3D/7D (bloques fijos de 7 días).
  - Pivotes 3/5/8 · tolerancia 0,1/0,25/0,5 ATR · objetivo 1/2/3 R  -> 27 variantes por marco y universo.

    python scripts/auditoria/bateria/lrl_map_rejilla.py [1H 4H 1D]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor as M  # noqa: E402
import lrl_map as L  # noqa: E402

HTF = {"1H": [("4h", 2), ("8h", 3), ("12h", 4)], "4H": [("8h", 2), ("12h", 3), ("1D", 6)], "1D": [("3D", 2), ("7D", 3)]}


def rejilla(tf, solo=None):
    out = {}
    for piv in (3, 5, 8):
        for tol in (0.1, 0.25, 0.5):
            for tp in (1.0, 2.0, 3.0):
                p = dict(piv=piv, tol=tol, tp=tp, htf=HTF[tf])
                if solo:
                    p["solo"] = solo
                out[f"{tf} piv={piv} tol={tol} TP{tp:g}R"] = (tf, p)
    return out


if __name__ == "__main__":
    resumen = []
    for tf in sys.argv[1:] or ["4H", "1D", "1H"]:
        for nombre, solo in (("32", None), ("btc", ["BTC"])):
            clave = f"lrl_map_{tf.lower()}_{nombre}"
            titulo = f"LRL Map [Herman] ({tf}, {'solo BTC' if solo else '32 monedas'}, rejilla ampliada)"
            out = M.estudiar(titulo, rejilla(tf, solo), L.generar)
            M.escribir_carpeta(f"lrl_map/{clave}", titulo, "Rejilla ampliada de la reconstrucción del LRL Map [Herman].", L.REGLAS, out,
                               ["Rejilla ampliada probada el 7-nov-2026 (27 variantes por marco)."])
            M.guardar_resultado(clave, out)
            t = out["tramos"]
            pos_train = sum(x["train"]["r"] > 0 for x in out["rejilla"].values())
            pos_test = sum(x["test"]["r"] > 0 for x in out["rejilla"].values())
            linea = (f"{clave:<20} elegida {out['elegido']:<28} train {t['train']['r']:+8.1f} ({t['train']['n']}) | val {t['val']['r']:+7.1f} "
                     f"({t['val']['n']}, {t['val']['gana_al_azar']}/20) | test {t['test']['r']:+7.1f} ({t['test']['n']}, {t['test']['gana_al_azar']}/20) | "
                     f"variantes + en train {pos_train}/27, en test {pos_test}/27 => {'APROBADA' if out['aprobada'] else 'no'}")
            print(">>", linea, flush=True)
            resumen.append(linea)
    print("\nRESUMEN\n" + "\n".join(resumen))
