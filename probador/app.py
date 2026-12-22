# -*- coding: utf-8 -*-
"""
Página del probador de estrategias (2-nov-2026). Se abre sola en el navegador: http://127.0.0.1:8765

Uso: doble clic en Probador.bat (raíz del repo) o «python probador/app.py». Solo escucha en este PC (127.0.0.1).
"""
from __future__ import annotations

import socket
import sys
import threading
import traceback
import webbrowser
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import nucleo as N  # noqa: E402
import reglas as R  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

app = Flask(__name__)
app.json.ensure_ascii = False
CANDADO = threading.Lock()
PROGRESO = {"mensaje": "", "activo": False}

NUEVA = {"nombre": "Mi estrategia", "descripcion": "", "marco": "4H",
         "largos": {"entrada": ["ema(20) cruza_arriba ema(50)"]},
         "stop": "2 * atr(14)", "objetivo_r": 3, "velas": 30, "variables": {}}


def _ficha():
    j = request.get_json(force=True, silent=True) or {}
    if "texto" in j:
        return N.leer_texto(j["texto"])
    f = j.get("ficha")
    if not isinstance(f, dict):
        raise N.ErrorFicha("No ha llegado ninguna ficha.")
    return f


def _error(e):
    if isinstance(e, N.ErrorFicha):
        return jsonify(errores=e.errores), 400
    if isinstance(e, R.ErrorRegla):
        return jsonify(errores=[str(e)]), 400
    traceback.print_exc()
    return jsonify(errores=[f"Error inesperado: {type(e).__name__}: {e}"]), 500


def _lista_fichas():
    N.FICHAS.mkdir(parents=True, exist_ok=True)
    out = []
    for p in sorted(N.FICHAS.glob("*.yaml")):
        try:
            f = N.leer_texto(p.read_text(encoding="utf-8"))
            out.append(dict(archivo=p.name, nombre=str(f.get("nombre") or p.stem), marco=f.get("marco")))
        except Exception:
            out.append(dict(archivo=p.name, nombre=p.stem + " (no se puede leer)", marco=None))
    return out


def _guardar(f):
    """Guarda en el fichero que se abrió (aunque se cambie el nombre); si es nueva, en <nombre>.yaml."""
    if not str(f.get("nombre") or "").strip():
        raise N.ErrorFicha("Ponle un nombre a la ficha antes de guardarla.")
    N.FICHAS.mkdir(parents=True, exist_ok=True)
    archivo = Path(str((request.get_json(force=True, silent=True) or {}).get("archivo") or "")).name
    p = N.FICHAS / archivo if archivo.endswith(".yaml") and (N.FICHAS / archivo).exists() else N.FICHAS / (N.slug(f["nombre"]) + ".yaml")
    p.write_text(N.a_texto(f), encoding="utf-8")
    return p.name


@app.get("/")
def portada():
    return send_from_directory(AQUI / "web", "index.html")


@app.get("/api/inicio")
def inicio():
    return jsonify(fichas=_lista_fichas(), ayuda=R.AYUDA, series=R.AYUDA_SERIES, marcos=N.MARCOS, nueva=NUEVA,
                   revelados_30d=N.revelados_recientes(30), max_variantes=N.MAX_VARIANTES)


@app.get("/api/ficha/<archivo>")
def ficha(archivo):
    p = N.FICHAS / Path(archivo).name
    if not p.exists():
        return jsonify(errores=["No encuentro esa ficha."]), 404
    try:
        texto = p.read_text(encoding="utf-8")
        return jsonify(texto=texto, ficha=N.leer_texto(texto), archivo=p.name)
    except Exception as e:
        return _error(e)


@app.post("/api/convertir")
def convertir():
    j = request.get_json(force=True, silent=True) or {}
    try:
        if "texto" in j:
            return jsonify(ficha=N.leer_texto(j["texto"]))
        return jsonify(texto=N.a_texto(j.get("ficha") or {}))
    except Exception as e:
        return _error(e)


@app.post("/api/guardar")
def guardar():
    try:
        f = _ficha()
        return jsonify(archivo=_guardar(f), fichas=_lista_fichas())
    except Exception as e:
        return _error(e)


@app.post("/api/comprobar")
def comprobar():
    try:
        return jsonify(ok=True, **N.comprobar(_ficha()))
    except Exception as e:
        return _error(e)


def _correr(revelar):
    try:
        f = _ficha()
    except Exception as e:
        return _error(e)
    if not CANDADO.acquire(blocking=False):
        return jsonify(errores=["Ya hay una prueba en marcha: espera a que termine."]), 409
    try:
        PROGRESO.update(activo=True, mensaje="Cargando velas...")
        archivo = _guardar(f)
        out = N.estudiar(f, revelar=revelar, aviso=lambda m: PROGRESO.update(mensaje=m))
        out["archivo"] = archivo
        out["revelados_30d"] = N.revelados_recientes(30)
        out["fichas"] = _lista_fichas()
        return jsonify(out)
    except Exception as e:
        return _error(e)
    finally:
        PROGRESO.update(activo=False, mensaje="")
        CANDADO.release()


@app.post("/api/entrenar")
def entrenar():
    return _correr(False)


@app.post("/api/revelar")
def revelar():
    return _correr(True)


@app.get("/api/progreso")
def progreso():
    return jsonify(PROGRESO)


@app.get("/api/registro")
def registro():
    return jsonify(registro=list(reversed(N.leer_registro()))[:300], revelados_30d=N.revelados_recientes(30))


def _puerto_libre(desde=8765):
    for p in range(desde, desde + 20):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", p)) != 0:
                return p
    return desde


if __name__ == "__main__":
    puerto = _puerto_libre()
    url = f"http://127.0.0.1:{puerto}"
    print(f"\n  Probador de estrategias en {url}\n  (cierra esta ventana para apagarlo)\n")
    if "--sin-navegador" not in sys.argv:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    app.run(host="127.0.0.1", port=puerto, threaded=True, debug=False)
