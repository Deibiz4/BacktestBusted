#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Filtro de tendencia de fondo (EMA200 del mismo marco) sobre las estrategias de tendencia que caen en el test
(analisis/CAMBIO_REGIMEN_2025.md). HIPOTESIS POST-HOC: salio de mirar el test (7-oct-2026), asi que aunque pasen
el liston NO cuentan como validadas hasta un periodo en papel. Mismas rejillas que en sus baterias.
"""
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor as M  # noqa: E402
import indicadores_1h as I  # noqa: E402
import estrategias_bateria3 as B3  # noqa: E402
import estrategias_inventadas as INV  # noqa: E402


def con_ema200(gen):
    def g(datos, p):
        sen, sal = gen(datos, p)
        e = {s: I.ema(datos.arr[s][2], 200) for s in datos.df}
        ev = defaultdict(list)
        for t, lst in sen.eventos.items():
            for x in lst:
                s, i, d = x[0], x[1], x[2]
                c = datos.arr[s][2][i]
                if (d == 1 and c > e[s][i]) or (d == -1 and c < e[s][i]):
                    ev[t].append(x)
        sen.eventos = ev
        return sen, sal
    return g


CASOS = {"mom_st": B3.FAMILIAS["mom_st"], "vortex_laguerre": INV.FAMILIAS["vortex_laguerre"],
         "aroon_cmf": INV.FAMILIAS["aroon_cmf"], "efi_stc": INV.FAMILIAS["efi_stc"]}

if __name__ == "__main__":
    for k in sys.argv[1:] or list(CASOS):
        f = CASOS[k]
        out = M.estudiar(f["titulo"] + " + EMA200", f["rejilla"], con_ema200(f["gen"]))
        M.escribir_carpeta(f"filtro_tendencia/{k}_ema200", f["titulo"] + " + EMA200 (post-hoc)",
                           "Hipótesis post-hoc: la misma estrategia con filtro de tendencia EMA200. Salió de mirar el test, así que necesita papel aunque pase.",
                           f["reglas"] + ["Solo largos con cierre > EMA200 y cortos con cierre < EMA200."], out,
                           ["POST-HOC (analisis/CAMBIO_REGIMEN_2025.md): no cuenta como validada sin papel."])
        M.guardar_resultado(f"posthoc_{k}_ema200", out)
        t = out["tramos"]
        print(f"  >> {k:<16} {out['elegido']:<24} val {t['val']['r']:+7.1f} R ({t['val']['gana_al_azar']}/20) | test {t['test']['r']:+7.1f} R "
              f"({t['test']['gana_al_azar']}/20) | rejilla+ {out['vecinos_test_positivos_pct']}% | años {out['anios_train_positivos']} "
              f"=> {'PASA' if out['aprobada'] else 'no'}", flush=True)
