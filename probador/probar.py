# -*- coding: utf-8 -*-
"""
Probador de estrategias desde la línea de comandos (2-nov-2026). Lo mismo que la página, sin navegador.

  python probador/probar.py probador/fichas/mi_idea.yaml             fase 1: solo entrenamiento
  python probador/probar.py probador/fichas/mi_idea.yaml --revelar   fase 2: validación, test y veredicto
  python probador/probar.py probador/fichas/mi_idea.yaml --comprobar solo revisa que la ficha esté bien escrita
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nucleo as N  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def linea(nombre, t):
    return (f"  {nombre:<14} {t['n']:>5} ops  R {t['r']:+8.1f}  R/op {t['r_op']:+.3f}  aciertos {t['wr']:>5} %  PF {t['pf']}  "
            f"caída {t['dd']} R  | azar {t['azar_r_op']:+.3f} R/op, gana {t['gana_al_azar']}/20")


def main(args):
    if not args or args[0].startswith("-"):
        print(__doc__)
        return 1
    ficha = N.leer_texto(Path(args[0]).read_text(encoding="utf-8"))
    try:
        if "--comprobar" in args:
            r = N.comprobar(ficha)
            print(f"Ficha correcta: {r['variantes']} variante(s).")
            return 0
        o = N.estudiar(ficha, revelar="--revelar" in args, aviso=lambda m: print("  ·", m, flush=True))
    except N.ErrorFicha as e:
        print("Hay que corregir la ficha:")
        for x in e.errores:
            print("  -", x)
        return 2
    print(f"\n{o['nombre']} — {o['monedas']} monedas, datos hasta {o['datos_hasta']}")
    print(f"Mejor variante en entrenamiento: {o['elegido']} (de {o['n_variantes']})")
    for k in o["tramos"]:
        print(linea(N.NOMBRE_TRAMO[k], o["tramos"][k]))
    print(f"  Años del entrenamiento: {o['anios_train']} -> positivos {o['anios_train_positivos']}")
    if o["fase"] == "entreno":
        print("\n" + o["mensaje"] + f"\nPara verlos: python probador/probar.py {args[0]} --revelar")
        return 0
    print()
    for p in o["puertas"]:
        print(f"  {'OK ' if p['ok'] else ('...' if p['ok'] is None else 'NO ')} {p['n']}. {p['texto']}: {p['detalle']}")
    for a in o["avisos"]:
        print("  AVISO:", a)
    print(f"\nVeredicto: {'PASA EL LISTÓN (siguiente paso: papel)' if o['aprobada'] else 'NO PASA'}")
    print(f"Informe: {o['carpeta']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
