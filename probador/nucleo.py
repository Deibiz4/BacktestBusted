# -*- coding: utf-8 -*-
"""
Núcleo del probador de estrategias (2-nov-2026).

Lee una ficha (YAML con las reglas en palabras), genera las señales con reglas.py y las pasa por el MISMO motor de
la batería (scripts/auditoria/bateria/motor.py): 32 monedas de Hyperliquid, cupo 4, una posición por moneda,
comisión 0,05 % por lado y funding, tramos train < 2024-10-02 <= val < 2025-10-02 <= test, control con las mismas
señales en momentos al azar (20 sorteos) y rejilla de vecinos.

Dos fases, para no hacerse trampas:
  1. entrenar: elige la variante SOLO con el entrenamiento y enseña solo el entrenamiento.
  2. revelar: enseña validación y test con el veredicto del listón. Exige haber entrenado antes esas mismas reglas.
     Cada revelado queda en registro.jsonl; si la misma idea ya se reveló antes con otras reglas, se avisa.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import os
import random
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

AQUI = Path(__file__).resolve().parent
ROOT = AQUI.parent
sys.path.insert(0, str(ROOT / "scripts" / "auditoria"))
sys.path.insert(0, str(ROOT / "scripts" / "auditoria" / "bateria"))
sys.path.insert(0, str(AQUI))
import motor as M  # noqa: E402
import reglas as R  # noqa: E402

FICHAS = AQUI / "fichas"
# PROBADOR_RESULTADOS / PROBADOR_REGISTRO: solo para pruebas del propio probador (no ensuciar el historial real)
RESULTADOS = Path(os.environ.get("PROBADOR_RESULTADOS", AQUI / "resultados"))
REGISTRO = Path(os.environ.get("PROBADOR_REGISTRO", AQUI / "registro.jsonl"))
MARCOS = ["1D", "4H", "1H", "15M"]
LADOS = {"largos": [1], "cortos": [-1], "ambos": [1, -1]}
MAX_VARIANTES = 60
CALENTAMIENTO = 200
NOMBRE_TRAMO = {"train": "Entrenamiento", "val": "Validación", "test": "Test"}


class ErrorFicha(ValueError):
    def __init__(self, errores):
        self.errores = errores if isinstance(errores, list) else [errores]
        super().__init__("\n".join(self.errores))


# ───────────────────────────── ficha ─────────────────────────────
def slug(texto):
    s = re.sub(r"[^a-z0-9]+", "_", R.quitar_tildes(str(texto)).lower()).strip("_")
    return s[:60] or "sin_nombre"


def leer_texto(texto):
    try:
        f = yaml.safe_load(texto)
    except yaml.YAMLError as e:
        raise ErrorFicha(f"El texto de la ficha no es válido: {str(e).splitlines()[0]}") from None
    if not isinstance(f, dict):
        raise ErrorFicha("La ficha tiene que tener campos del tipo «nombre: ...».")
    return f


def a_texto(f):
    return yaml.safe_dump(f, allow_unicode=True, sort_keys=False, width=120)


def _lista(x):
    if x is None or x == "":
        return []
    return [str(v) for v in x] if isinstance(x, list) else [str(x)]


def normalizar(f):
    """Comprueba la ficha y la deja en una forma fija. Lanza ErrorFicha con todos los fallos juntos."""
    err = []
    nombre = str(f.get("nombre") or "").strip()
    if not nombre:
        err.append("Falta el nombre.")
    marcos = [str(m).upper() for m in (f.get("marco") if isinstance(f.get("marco"), list) else [f.get("marco") or "4H"])]
    for m in marcos:
        if m not in MARCOS:
            err.append(f"Marco «{m}» no válido: usa 1D, 4H, 1H o 15M.")
    variables = {}
    for k, v in (f.get("variables") or {}).items():
        k2 = R.quitar_tildes(str(k)).lower().strip()
        vals = v if isinstance(v, list) else [v]
        if not re.fullmatch(r"[a-z_][a-z0-9_]*", k2):
            err.append(f"Variable «{k}»: el nombre solo puede tener letras, números y _ (sin espacios).")
        elif k2 in R.SERIES or k2 in R.FUNCIONES or k2 in ("btc", "y", "o", "no", "and", "or", "not"):
            err.append(f"Variable «{k}»: ese nombre ya lo usa una serie o función; elige otro.")
        try:
            vals = [float(x) if isinstance(x, float) or (isinstance(x, str) and "." in x) else int(x) for x in vals]
        except (TypeError, ValueError):
            err.append(f"Variable «{k}»: los valores tienen que ser números.")
            continue
        if not vals:
            err.append(f"Variable «{k}»: no tiene valores.")
        variables[k2] = vals
    bloques = {}
    for clave, d in (("largos", 1), ("cortos", -1)):
        b = f.get(clave)
        if not b:
            continue
        if not isinstance(b, dict):
            b = {"entrada": b}
        if not _lista(b.get("entrada")):
            err.append(f"{clave.capitalize()}: falta la condición de entrada.")
        bloques[d] = dict(entrada=_lista(b.get("entrada")), salida=_lista(b.get("salida")),
                          stop=b.get("stop"), stop_nivel=b.get("stop_nivel"), prioridad=b.get("prioridad"))
    if not bloques:
        err.append("Pon al menos un bloque «largos» o «cortos» con su entrada.")
    lados = f.get("lados")
    if lados is None:
        lados = ["ambos" if len(bloques) == 2 else ("largos" if 1 in bloques else "cortos")]
    lados = [str(x).lower() for x in (lados if isinstance(lados, list) else [lados])]
    for x in lados:
        if x not in LADOS:
            err.append(f"Lados «{x}» no válido: usa largos, cortos o ambos.")
        elif any(d not in bloques for d in LADOS[x]):
            err.append(f"Lados «{x}» necesita el bloque {'«cortos»' if -1 not in bloques else '«largos»'}.")
    for d, b in bloques.items():
        if b["stop"] is None and b["stop_nivel"] is None and f.get("stop") is None:
            err.append("Falta el stop (p. ej. «stop: 2 * atr(14)»).")
            break
    try:
        calentamiento = max(0, int(float(f.get("calentamiento", CALENTAMIENTO) or 0)))
    except (TypeError, ValueError):
        err.append("El calentamiento tiene que ser un número de velas.")
        calentamiento = CALENTAMIENTO
    out = dict(nombre=nombre, descripcion=str(f.get("descripcion") or "").strip(), marcos=marcos, lados=lados,
               bloques=bloques, stop=f.get("stop"), objetivo_r=f.get("objetivo_r"), velas=f.get("velas"),
               prioridad=f.get("prioridad"), variables=variables, calentamiento=calentamiento)
    # Compilar todas las reglas para detectar errores antes de cargar datos (y enseñarlos todos juntos)
    vs = set(variables)
    for d, b in bloques.items():
        lado = "Largos" if d == 1 else "Cortos"
        for campo in ("entrada", "salida"):
            arboles = []
            for t in b[campo]:
                try:
                    arboles.append(R.compilar(t, vs))
                except R.ErrorRegla as e:
                    err.append(f"{lado}, {campo}: {e}")
            b[campo + "_ast"] = arboles
        for campo in ("stop", "stop_nivel", "prioridad"):
            t = b[campo] if b[campo] is not None else (out[campo] if campo != "stop_nivel" else None)
            b[campo + "_ast"] = None
            if t is not None:
                try:
                    b[campo + "_ast"] = R.compilar(t, vs)
                except R.ErrorRegla as e:
                    err.append(f"{lado}, {campo}: {e}")
    for campo in ("objetivo_r", "velas"):
        v = out[campo]
        if v is None or v == "":
            out[campo] = None
        elif isinstance(v, (int, float)):
            pass
        elif str(v).strip() in variables:
            out[campo] = str(v).strip()
        else:
            try:
                out[campo] = float(str(v).replace(",", "."))
            except ValueError:
                err.append(f"«{campo}» tiene que ser un número o el nombre de una variable.")
    usadas = set()
    for b in bloques.values():
        for k, a in b.items():
            if k.endswith("_ast") and a is not None:
                for x in (a if isinstance(a, list) else [a]):
                    usadas |= R.variables_usadas(x)
    usadas |= {out[c] for c in ("objetivo_r", "velas") if isinstance(out[c], str)}
    sobran = [v for v in variables if v not in usadas]
    if sobran:
        err.append(f"Variables que no se usan en ninguna regla: {', '.join(sobran)}.")
    n = len(marcos) * len(lados) * int(np.prod([len(v) for v in variables.values()] or [1]))
    if n > MAX_VARIANTES:
        err.append(f"Salen {n} variantes y el máximo es {MAX_VARIANTES}: quita valores a las variables.")
    out["n_variantes"] = n
    if err:
        raise ErrorFicha(err)
    return out


def huella(f):
    """Identifica las reglas (sin nombre ni descripción): si cambian, cambia la huella."""
    g = {k: v for k, v in f.items() if k not in ("nombre", "descripcion")}
    return hashlib.sha1(json.dumps(g, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:12]


def variantes(fn):
    claves = list(fn["variables"])
    out = []
    for marco in fn["marcos"]:
        for lados in fn["lados"]:
            for combo in itertools.product(*[fn["variables"][k] for k in claves]):
                p = dict(zip(claves, combo))
                partes = ([marco] if len(fn["marcos"]) > 1 else []) + ([lados] if len(fn["lados"]) > 1 else []) + \
                         [f"{k}={v}" for k, v in p.items()]
                out.append((" ".join(partes) or "única", marco, lados, p))
    return out


# ───────────────────────────── señales ─────────────────────────────
class Evaluadores:
    """Un evaluador por moneda y marco, compartido entre variantes (así los indicadores se calculan una vez)."""

    def __init__(self):
        self.por_marco = {}

    def de(self, datos, sym):
        d = self.por_marco.setdefault(datos.marco, {})
        if sym not in d:
            btc = None
            if sym != "BTC" and "BTC" in datos.df:
                btc = self.de(datos, "BTC")
            d[sym] = R.Evaluador(datos.df[sym], btc=btc)
        return d[sym]


def _resolver(v, p):
    return p[v] if isinstance(v, str) else v


def generar(datos, fn, lados, p, evs):
    sen = M.Senales()
    calent = fn["calentamiento"]
    for sym in datos.df:
        E = evs.de(datos, sym)
        dts = list(datos.df[sym]["dt"])
        c = E.base["close"]
        salidas = {1: None, -1: None}
        for d in LADOS[lados]:
            b = fn["bloques"][d]
            cond = np.ones(E.n, dtype=bool)
            for a in b["entrada_ast"]:
                cond &= E.booleano(E.evaluar(R.concretar(a, p)))
            cond[:calent] = False
            cond[-1] = False
            if b["salida_ast"]:
                s = np.zeros(E.n, dtype=bool)
                for a in b["salida_ast"]:
                    s |= E.booleano(E.evaluar(R.concretar(a, p)))
                salidas[d] = s
            if b["stop_nivel_ast"] is not None:
                nivel = np.broadcast_to(np.asarray(E.evaluar(R.concretar(b["stop_nivel_ast"], p)), float), (E.n,))
                dist = d * (c - nivel)
            else:
                dist = np.broadcast_to(np.asarray(E.evaluar(R.concretar(b["stop_ast"], p)), float), (E.n,))
            prio = np.zeros(E.n)
            if b["prioridad_ast"] is not None:
                prio = np.nan_to_num(np.broadcast_to(np.asarray(E.evaluar(R.concretar(b["prioridad_ast"], p)), float), (E.n,)))
            for i in np.flatnonzero(cond):
                e, sl = c[i], dist[i]
                # mismas comprobaciones que motor.Senales.add (stop > 0 y como mucho el 25 % del precio)
                if np.isfinite(e) and np.isfinite(sl) and 0 < sl <= 0.25 * e:
                    sen.eventos[dts[i]].append((sym, int(i), int(d), float(e), float(sl), 0.0, float(prio[i])))
        if salidas[1] is not None or salidas[-1] is not None:
            sen.salidas_ind[sym] = (salidas[1], salidas[-1])
    obj, velas = _resolver(fn["objetivo_r"], p), _resolver(fn["velas"], p)
    return sen, M.Salida(objetivo_r=float(obj) if obj else None, velas=int(velas) if velas else None)


# ───────────────────────────── control al azar (igual que retest_multi.eventos_momento_azar) ─────────────────────────────
def _bolsas(datos):
    out = {}
    for s, d in datos.df.items():
        a = datos.arr[s][3]
        anios = d["dt"].dt.year.to_numpy()
        ks = np.arange(300, len(d) - 2)
        ks = ks[np.isfinite(a[ks]) & (a[ks] > 0)]
        out[s] = {int(y): ks[anios[ks] == y].tolist() for y in np.unique(anios[ks])}
    return out


def eventos_azar(eventos, datos, rng, bolsas, dts):
    out = defaultdict(list)
    for t, lst in eventos.items():
        for (sym, i, d, e, sl_d, tp_d, prio) in lst:
            pool = bolsas[sym].get(t.year)
            a0 = datos.arr[sym][3][i]
            if not pool or not (np.isfinite(a0) and a0 > 0):
                continue
            k = rng.choice(pool)
            a, c = datos.arr[sym][3][k], datos.arr[sym][2][k]
            out[dts[sym][k]].append((sym, k, d, c, sl_d / a0 * a, tp_d / a0 * a, prio))
    return out


# ───────────────────────────── estudio ─────────────────────────────
def _curva(res, tramos=("train", "val", "test"), puntos=600):
    x = [(t, r) for t, _, _, r in res if M.tramo(t) in tramos]
    if not x:
        return []
    s = pd.Series([r for _, r in x], index=[t for t, _ in x]).cumsum()
    paso = max(1, len(s) // puntos)
    s = pd.concat([s.iloc[::paso], s.iloc[-1:]])
    return [[t.strftime("%Y-%m-%d"), round(float(v), 2)] for t, v in s.items()]


def _por_anio(res, tr="train"):
    a = pd.Series([r for t, _, _, r in res if M.tramo(t) == tr], index=[t.year for t, _, _, r in res if M.tramo(t) == tr])
    return {int(k): round(float(v), 1) for k, v in a.groupby(level=0).sum().items()} if len(a) else {}


def _registro(entrada):
    REGISTRO.parent.mkdir(parents=True, exist_ok=True)
    with open(REGISTRO, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entrada, ensure_ascii=False, default=str) + "\n")


def leer_registro():
    if not REGISTRO.exists():
        return []
    out = []
    for linea in REGISTRO.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(linea))
        except json.JSONDecodeError:
            pass
    return out


def ensayos_vistos(huella_actual=None):
    """6-dic-2026: ideas distintas cuyo test ya se ha visto (previas a mano + reveladas en el probador + la actual)."""
    hs = {x["huella"] for x in leer_registro() if x.get("fase") == "revelado"}
    if huella_actual:
        hs.add(huella_actual)
    return M.ENSAYOS_PREVIOS + len(hs)


def revelados_recientes(dias=30):
    lim = pd.Timestamp.now() - pd.Timedelta(days=dias)
    return sum(1 for x in leer_registro() if x.get("fase") == "revelado" and pd.Timestamp(x["fecha"]) >= lim)


def estudiar(ficha, revelar=False, aviso=print):
    """ficha: dict leído del YAML. Devuelve un dict listo para enseñar (sin val/test si revelar=False)."""
    fn = normalizar(ficha)
    hu = huella(ficha)
    reg = leer_registro()
    if revelar and not any(x.get("huella") == hu and x.get("fase") == "entreno" for x in reg):
        raise ErrorFicha("Primero pulsa «Entrenar» con estas mismas reglas: así la elección se hace sin ver el test.")
    evs = Evaluadores()
    resultados = {}
    vs = variantes(fn)
    for k, (etq, marco, lados, p) in enumerate(vs, 1):
        aviso(f"Variante {k}/{len(vs)}: {etq}")
        datos = M.Datos.de(marco)
        try:
            sen, sal = generar(datos, fn, lados, p, evs)
        except R.ErrorRegla as e:
            raise ErrorFicha(str(e)) from None
        resultados[etq] = dict(marco=marco, lados=lados, params=p, sen=sen, sal=sal, res=M.cartera(datos, sen, sal))
    orden = sorted(resultados, key=lambda k: M.resumen(resultados[k]["res"], "train")["r"], reverse=True)
    eleg = orden[0]
    E = resultados[eleg]
    datos = M.Datos.de(E["marco"])
    aviso("Control: las mismas señales en momentos al azar (20 sorteos)")
    bolsas = _bolsas(datos)
    dts = {s: list(d["dt"]) for s, d in datos.df.items()}
    azar = [M.cartera(datos, E["sen"], E["sal"], eventos=eventos_azar(E["sen"].eventos, datos, random.Random(100 + s), bolsas, dts))
            for s in range(M.SEMILLAS)]
    fin = max(d["dt"].iloc[-1] for d in datos.df.values())
    tramos_vis = ("train", "val", "test") if revelar else ("train",)
    out = dict(nombre=fn["nombre"], descripcion=fn["descripcion"], huella=hu, fase="revelado" if revelar else "entreno",
               fecha=datetime.now().isoformat(timespec="seconds"), elegido=eleg, marco=E["marco"], lados=E["lados"],
               params=E["params"], n_variantes=len(vs), monedas=len(datos.df), datos_hasta=fin.strftime("%Y-%m-%d"),
               tramos={}, rejilla=[])
    for tr in tramos_vis:
        x = M.resumen(E["res"], tr)
        zs = [M.resumen(z, tr)["r_op"] for z in azar]
        x["azar_r_op"] = round(float(np.mean(zs)), 4)
        x["gana_al_azar"] = int(sum(x["r_op"] > z for z in zs))
        out["tramos"][tr] = x
    anios = _por_anio(E["res"])
    out["anios_train"] = anios
    out["anios_train_positivos"] = f"{sum(v > 0 for v in anios.values())}/{len(anios)}"
    for k in orden:
        fila = dict(variante=k, elegida=(k == eleg))
        for tr in tramos_vis:
            x = M.resumen(resultados[k]["res"], tr)
            fila[tr] = dict(n=x["n"], r=x["r"], r_op=x["r_op"])
        out["rejilla"].append(fila)
    out["curva"] = _curva(E["res"], tramos_vis)
    out["cortes"] = [str(M.VAL_INI.date()), str(M.TEST_INI.date())]
    if not revelar:
        out["mensaje"] = ("La validación y el test siguen ocultos. Si te convence el entrenamiento, pulsa «Ver validación y "
                          "test». Si cambias las reglas después de verlos, quedará anotado.")
        _registro(dict(fecha=out["fecha"], fase="entreno", nombre=fn["nombre"], huella=hu, marco=E["marco"],
                       variantes=len(vs), elegido=eleg, train=out["tramos"]["train"]))
        return out
    # ── Revelado: veredicto del listón ──
    v, t, tr0 = out["tramos"]["val"], out["tramos"]["test"], out["tramos"]["train"]
    otros = [k for k in resultados if k != eleg]
    pos = float(np.mean([M.resumen(resultados[k]["res"], "test")["r"] > 0 for k in otros])) * 100 if otros else 0.0
    regular = len(anios) > 0 and np.mean([x > 0 for x in anios.values()]) >= 0.5
    # 6-dic-2026: puerta 7, Sharpe deflactado sobre validación + test, contando todas las ideas cuyo test se ha visto
    ds = M.sharpe_deflactado([r for t0, _, _, r in E["res"] if M.tramo(t0) in ("val", "test")], ensayos_vistos(hu))
    puertas = [
        dict(n=1, texto="Parámetros elegidos solo con el entrenamiento", ok=True,
             detalle=f"{len(vs)} variantes; la mejor en entrenamiento es «{eleg}»."),
        dict(n=2, texto="Gana en validación y en test", ok=bool(v["r"] > 0 and t["r"] > 0),
             detalle=f"Validación {v['r']:+.1f} R, test {t['r']:+.1f} R."),
        dict(n=3, texto="Gana al azar en ≥ 16 de 20 sorteos, en validación y en test",
             ok=bool(v["gana_al_azar"] >= 16 and t["gana_al_azar"] >= 16),
             detalle=f"Validación {v['gana_al_azar']}/20, test {t['gana_al_azar']}/20."),
        dict(n=4, texto="≥ 70 % de las otras variantes ganan en test", ok=bool(len(otros) >= 2 and pos >= 70),
             detalle=(f"{pos:.0f} % de {len(otros)} variantes." if len(otros) >= 2 else
                      "No hay vecinos: pon al menos una variable con 3 valores para poder comprobarlo.")),
        dict(n=5, texto="Papel 2-3 meses", ok=None, detalle="Se hace después, con el bot en papel."),
        dict(n=6, texto="Gana en al menos la mitad de los años de entrenamiento", ok=bool(regular),
             detalle=f"{out['anios_train_positivos']} años positivos."),
        dict(n=7, texto="La ventaja no se explica por haber probado muchas ideas (Sharpe deflactado ≥ 0,95)",
             ok=bool(ds["dsr"] >= 0.95),
             detalle=(f"{ds['dsr']:.2f}. Sharpe por operación en validación + test {ds['sr']:+.3f}; con {ds['ensayos']} ideas "
                      f"vistas, la mejor sin ventaja llegaría por suerte a ~{ds['sr0']:.3f}." if ds["sr0"] is not None
                      else "Muy pocas operaciones para medirlo.")),
    ]
    out["sharpe_deflactado"] = ds
    out["puertas"] = puertas
    out["vecinos_test_positivos_pct"] = round(pos)
    out["aprobada"] = all(p["ok"] for p in puertas if p["ok"] is not None)
    avisos = []
    previas = sorted({x["huella"] for x in reg if x.get("fase") == "revelado" and x.get("nombre") == fn["nombre"] and x.get("huella") != hu})
    out["vistas_previas"] = len(previas)
    if previas:
        avisos.append(f"Ya viste el test de esta idea {len(previas)} {'vez' if len(previas) == 1 else 'veces'} con otras reglas. Cuanto más se retoca mirando "
                      "el test, más fácil es que pase por suerte: este resultado vale menos.")
    if t["n"] < 30:
        avisos.append(f"Solo {t['n']} operaciones en test: muestra pequeña, el resultado es poco fiable.")
    if tr0["n"] < 50:
        avisos.append(f"Solo {tr0['n']} operaciones en entrenamiento: la elección de variante es poco fiable.")
    out["avisos"] = avisos
    out["por_moneda"] = {}
    for sym in sorted({x[1] for x in E["res"]}):
        sub = [x for x in E["res"] if x[1] == sym]
        out["por_moneda"][sym] = {tr: M.resumen(sub, tr)["r"] for tr in ("train", "val", "test")}
    out["operaciones"] = [dict(fecha=t0.strftime("%Y-%m-%d %H:%M"), moneda=s, lado="largo" if d == 1 else "corto",
                               r=round(float(r), 3), tramo=M.tramo(t0)) for t0, s, d, r in E["res"]]
    carpeta = guardar(ficha, out)
    out["carpeta"] = str(carpeta.relative_to(ROOT) if carpeta.is_relative_to(ROOT) else carpeta).replace("\\", "/")
    _registro(dict(fecha=out["fecha"], fase="revelado", nombre=fn["nombre"], huella=hu, marco=E["marco"], variantes=len(vs),
                   elegido=eleg, train=tr0, val=v, test=t, vecinos=round(pos), aprobada=out["aprobada"],
                   vistas_previas=len(previas), dsr=ds["dsr"], ensayos=ds["ensayos"]))
    return out


# ───────────────────────────── informe ─────────────────────────────
def guardar(ficha, out):
    d = RESULTADOS / slug(out["nombre"])
    d.mkdir(parents=True, exist_ok=True)
    (d / "ficha.yaml").write_text(a_texto(ficha), encoding="utf-8")
    pd.DataFrame(out["operaciones"]).to_csv(d / "operaciones.csv", index=False, encoding="utf-8-sig")
    (d / "resultado.json").write_text(json.dumps({k: v for k, v in out.items() if k != "operaciones"}, indent=1,
                                                 ensure_ascii=False, default=str), encoding="utf-8")
    tr = out["tramos"]
    estado = "✅ PASA EL LISTÓN (siguiente paso: papel)" if out["aprobada"] else "🔴 NO PASA"
    fila = lambda n, x: (f"| {n} | {x['n']} | {x['r']:+.1f} | {x['r_op']:+.3f} | {x['wr']} % | {x['pf']} | {x['dd']} | "
                         f"{x['azar_r_op']:+.3f} | {x['gana_al_azar']}/20 |")
    L = [f"# {out['nombre']}", "", f"> **Veredicto ({out['fecha'][:10]}): {estado}**", ""]
    if out["descripcion"]:
        L += [out["descripcion"], ""]
    L += ["## Reglas", "", "```yaml", a_texto(ficha).rstrip(), "```", "",
          "## Método", "",
          f"- Probador estándar (`probador/`), con el motor de la batería: {out['monedas']} monedas de Hyperliquid, "
          "cupo 4, una posición por moneda, comisión 0,05 % por lado y funding.",
          f"- Variante elegida solo con el entrenamiento (< {out['cortes'][0]}): **{out['elegido']}** ({out['marco']}), "
          f"de {out['n_variantes']}.",
          f"- Validación hasta {out['cortes'][1]}; test hasta {out['datos_hasta']} (últimos datos disponibles).",
          "- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).", "",
          "## Resultados", "",
          "| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Azar R/op | Gana al azar |",
          "|---|---|---|---|---|---|---|---|---|"]
    L += [fila(NOMBRE_TRAMO[k], tr[k]) for k in ("train", "val", "test")]
    L += ["", "## Listón", ""]
    L += [f"{p['n']}. {'✅' if p['ok'] else ('⏳' if p['ok'] is None else '❌')} {p['texto']}: {p['detalle']}" for p in out["puertas"]]
    if out["avisos"]:
        L += ["", "## Avisos", ""] + [f"- {a}" for a in out["avisos"]]
    L += ["", "## Variantes", "", "| Variante | Entrenamiento (R) | Validación (R) | Test (R) |", "|---|---|---|---|"]
    L += [f"| {'**' + f['variante'] + '**' if f['elegida'] else f['variante']} | {f['train']['r']:+.1f} | {f['val']['r']:+.1f} | "
          f"{f['test']['r']:+.1f} |" for f in out["rejilla"]]
    L += ["", "Ficheros: `ficha.yaml` (las reglas), `operaciones.csv` (cada operación de la variante elegida) y `resultado.json`."]
    (d / "README.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    return d


def comprobar(ficha):
    """Comprueba la ficha sin probarla: reglas, variables y que se puedan evaluar (con velas de prueba)."""
    fn = normalizar(ficha)
    rng = np.random.default_rng(0)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.02, 400)))
    df = pd.DataFrame(dict(dt=pd.date_range("2024-01-01", periods=400, freq="4h"), open=c, high=c * 1.01, low=c * 0.99,
                           close=c, volume=rng.uniform(1, 2, 400)))
    E = R.Evaluador(df)
    _, _, _, p = variantes(fn)[0]
    for d, b in fn["bloques"].items():
        for k, a in b.items():
            if k.endswith("_ast") and a is not None:
                for x in (a if isinstance(a, list) else [a]):
                    try:
                        E.evaluar(R.concretar(x, p))
                    except R.ErrorRegla as e:
                        raise ErrorFicha(f"{'Largos' if d == 1 else 'Cortos'}: {e}") from None
    return dict(variantes=fn["n_variantes"], lados=fn["lados"], marcos=fn["marcos"])
