# -*- coding: utf-8 -*-
"""
Lenguaje de reglas del probador (2-nov-2026).

Una regla es una frase como «ema(20) cruza_arriba ema(50) y rsi(14) > 50». Se traduce a sintaxis de Python, se
analiza con `ast` y se evalúa recorriendo el árbol con una lista blanca de operaciones (nunca con eval).

  - Series: cierre, apertura, maximo, minimo, volumen, hl2, hlc3, ohlc4, hora, dia_semana (también en inglés).
  - Funciones: ver AYUDA (media, ema, rsi, atr, adx, macd, bollinger, keltner, donchian, supertrend, ichimoku...).
  - Operadores: + − * /, > < >= <= =, cruza_arriba, cruza_abajo, y, o, no. «x[1]» = valor de x hace 1 vela.
  - btc(...) evalúa lo de dentro con las velas de BTC (filtro de mercado).
  - Las variables de la ficha (p. ej. «rapida») se sustituyen por su valor antes de evaluar.
"""
from __future__ import annotations

import ast
import copy
import difflib
import inspect
import re
import unicodedata

import numpy as np
import pandas as pd


class ErrorRegla(ValueError):
    pass


SERIES = {
    "cierre": "close", "close": "close", "apertura": "open", "open": "open", "maximo": "high", "high": "high",
    "minimo": "low", "low": "low", "volumen": "volume", "volume": "volume", "hl2": "hl2", "hlc3": "hlc3",
    "ohlc4": "ohlc4", "hora": "hora", "dia_semana": "dia_semana",
}
AYUDA_SERIES = [
    ("cierre", "Precio de cierre de la vela (también close)"),
    ("apertura", "Precio de apertura (open)"),
    ("maximo", "Máximo de la vela (high)"),
    ("minimo", "Mínimo de la vela (low)"),
    ("volumen", "Volumen de la vela (volume)"),
    ("hl2 / hlc3 / ohlc4", "Precio medio: (máx+mín)/2, (máx+mín+cierre)/3, (aper+máx+mín+cierre)/4"),
    ("hora", "Hora UTC de apertura de la vela, 0-23 (útil en 1H y 15M)"),
    ("dia_semana", "Día de la semana de la vela: 0 = lunes ... 6 = domingo"),
]

FUNCIONES: dict = {}
AYUDA: list = []


def funcion(nombres, uso, desc, ejemplo, insertar=None):
    def deco(fn):
        for n in nombres:
            FUNCIONES[n] = fn
        ins = insertar
        if ins is None:                                     # con los valores por defecto: atr(14), macd(12, 26)...
            pars = [p for p in inspect.signature(fn).parameters.values()][1:]
            ins = f"{nombres[0]}(" + ", ".join(f"{p.default:g}" for p in pars if p.default is not inspect._empty) + ")"
        AYUDA.append(dict(nombre=nombres[0], alias=list(nombres[1:]), uso=uso, descripcion=desc, ejemplo=ejemplo, insertar=ins))
        return fn
    return deco


# ───────────────────────────── traducción y comprobación ─────────────────────────────
def quitar_tildes(s):
    return "".join(ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch))


def traducir(texto):
    t = quitar_tildes(str(texto)).lower().strip()
    t = t.replace("≥", ">=").replace("≤", "<=").replace("≠", "!=")
    t = re.sub(r"\bcruza(?:_|\s+)(?:por(?:_|\s+))?(?:arriba|encima)(?:(?:_|\s+)de)?\b", " >> ", t)
    t = re.sub(r"\bcruza(?:_|\s+)(?:por(?:_|\s+))?(?:abajo|debajo)(?:(?:_|\s+)de)?\b", " << ", t)
    t = re.sub(r"\by\b", " and ", t)
    t = re.sub(r"\bo\b", " or ", t)
    t = re.sub(r"\bno\b", " not ", t)
    t = re.sub(r"(?<![<>=!])=(?!=)", "==", t)
    return t


_NODOS = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.USub, ast.UAdd, ast.BinOp, ast.Add,
          ast.Sub, ast.Mult, ast.Div, ast.RShift, ast.LShift, ast.Compare, ast.Gt, ast.Lt, ast.GtE, ast.LtE, ast.Eq,
          ast.NotEq, ast.Call, ast.Name, ast.Load, ast.Constant, ast.Subscript)


def _sugerir(nombre, variables):
    conocidos = list(SERIES) + list(FUNCIONES) + ["btc"] + list(variables)
    m = difflib.get_close_matches(nombre, conocidos, n=1)
    return f" ¿Querías decir «{m[0]}»?" if m else ""


def compilar(texto, variables=()):
    """Devuelve el árbol de la regla o lanza ErrorRegla con el motivo en español."""
    if texto is None or str(texto).strip() == "":
        raise ErrorRegla("La regla está vacía.")
    py = traducir(texto)
    try:
        arbol = ast.parse(py, mode="eval")
    except SyntaxError:
        raise ErrorRegla(f"«{texto}»: no la entiendo. Revisa paréntesis, comas y operadores "
                         "(los decimales van con punto: 2.5).") from None
    for nodo in ast.walk(arbol):
        if not isinstance(nodo, _NODOS):
            raise ErrorRegla(f"«{texto}»: hay algo que no está permitido ({type(nodo).__name__}).")
        if isinstance(nodo, ast.Constant) and not isinstance(nodo.value, (int, float, bool)):
            raise ErrorRegla(f"«{texto}»: solo se admiten números (no texto entre comillas).")
        if isinstance(nodo, ast.Call):
            if not isinstance(nodo.func, ast.Name) or nodo.keywords:
                raise ErrorRegla(f"«{texto}»: las funciones se escriben como nombre(parámetros), sin «=».")
            if nodo.func.id not in FUNCIONES and nodo.func.id != "btc":
                raise ErrorRegla(f"«{texto}»: no conozco la función «{nodo.func.id}».{_sugerir(nodo.func.id, variables)}")
            if nodo.func.id == "btc" and len(nodo.args) != 1:
                raise ErrorRegla(f"«{texto}»: btc(...) lleva una sola expresión dentro, p. ej. btc(cierre > ema(200)).")
        if isinstance(nodo, ast.Subscript):
            s = nodo.slice
            ok = (isinstance(s, ast.Constant) and isinstance(s.value, int) and s.value >= 0) or \
                 (isinstance(s, ast.Name) and s.id in variables)
            if not ok:
                raise ErrorRegla(f"«{texto}»: entre corchetes va cuántas velas atrás (un número entero), p. ej. cierre[1].")
        if isinstance(nodo, ast.Name):
            es_funcion = any(isinstance(p, ast.Call) and p.func is nodo for p in ast.walk(arbol))
            if not es_funcion and nodo.id not in SERIES and nodo.id not in variables:
                raise ErrorRegla(f"«{texto}»: no conozco «{nodo.id}».{_sugerir(nodo.id, variables)}")
    return arbol


class _Sustituir(ast.NodeTransformer):
    def __init__(self, params):
        self.params = params

    def visit_Name(self, nodo):
        if nodo.id in self.params:
            return ast.copy_location(ast.Constant(value=self.params[nodo.id]), nodo)
        return nodo


def concretar(arbol, params):
    """Copia del árbol con las variables sustituidas por sus valores."""
    return ast.fix_missing_locations(_Sustituir(params).visit(copy.deepcopy(arbol)))


def variables_usadas(arbol):
    return {n.id for n in ast.walk(arbol) if isinstance(n, ast.Name)}


# ───────────────────────────── evaluación ─────────────────────────────
def desplazar(x, k):
    if np.isscalar(x) or k == 0:
        return x
    x = np.asarray(x, dtype=float)
    out = np.full(len(x), np.nan)
    if k < len(x):
        out[k:] = x[:-k]
    return out


class Evaluador:
    """Evalúa reglas sobre las velas de una moneda. Guarda en caché cada indicador ya calculado."""

    def __init__(self, df, btc=None):
        self.df = df
        o, h, l, c, v = (df[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))
        self.n = len(c)
        dt = pd.to_datetime(df["dt"])
        self.dt = dt.to_numpy()
        self.base = {"open": o, "high": h, "low": l, "close": c, "volume": v, "hl2": (h + l) / 2,
                     "hlc3": (h + l + c) / 3, "ohlc4": (o + h + l + c) / 4,
                     "hora": dt.dt.hour.to_numpy(float), "dia_semana": dt.dt.dayofweek.to_numpy(float)}
        self.btc = btc
        self.cache = {}

    def booleano(self, x):
        if np.isscalar(x) or np.ndim(x) == 0:
            x = float(x)
            return np.full(self.n, bool(np.isfinite(x) and x > 0))
        x = np.asarray(x)
        return x if x.dtype == bool else np.nan_to_num(x.astype(float), nan=0.0) > 0

    def evaluar(self, nodo):
        with np.errstate(all="ignore"):
            return self._ev(nodo)

    def _ev(self, nodo):
        if isinstance(nodo, ast.Expression):
            return self._ev(nodo.body)
        if isinstance(nodo, ast.Constant):
            return float(nodo.value)
        if isinstance(nodo, ast.Name):
            if nodo.id not in SERIES:
                raise ErrorRegla(f"La variable «{nodo.id}» no tiene valor.")
            return self.base[SERIES[nodo.id]]
        if isinstance(nodo, ast.UnaryOp):
            v = self._ev(nodo.operand)
            if isinstance(nodo.op, ast.Not):
                return ~self.booleano(v)
            return -_num_o_arr(v) if isinstance(nodo.op, ast.USub) else _num_o_arr(v)
        if isinstance(nodo, ast.BoolOp):
            vals = [self.booleano(self._ev(x)) for x in nodo.values]
            out = vals[0].copy()
            for x in vals[1:]:
                out = (out & x) if isinstance(nodo.op, ast.And) else (out | x)
            return out
        if isinstance(nodo, ast.BinOp):
            a, b = _num_o_arr(self._ev(nodo.left)), _num_o_arr(self._ev(nodo.right))
            op = nodo.op
            if isinstance(op, (ast.RShift, ast.LShift)):
                return self._cruce(a, b, isinstance(op, ast.RShift))
            if isinstance(op, ast.Add):
                return a + b
            if isinstance(op, ast.Sub):
                return a - b
            if isinstance(op, ast.Mult):
                return a * b
            return a / b
        if isinstance(nodo, ast.Compare):
            izq = _num_o_arr(self._ev(nodo.left))
            out = np.ones(self.n, dtype=bool)
            for op, comp in zip(nodo.ops, nodo.comparators):
                der = _num_o_arr(self._ev(comp))
                r = {ast.Gt: np.greater, ast.Lt: np.less, ast.GtE: np.greater_equal, ast.LtE: np.less_equal,
                     ast.Eq: np.equal, ast.NotEq: np.not_equal}[type(op)](izq, der)
                out &= self.booleano(r) if np.ndim(r) else np.full(self.n, bool(r))
                izq = der
            return out
        if isinstance(nodo, ast.Subscript):
            clave = ast.unparse(nodo)
            if clave not in self.cache:
                self.cache[clave] = desplazar(self._ev(nodo.value), int(nodo.slice.value))
            return self.cache[clave]
        if isinstance(nodo, ast.Call):
            nombre = nodo.func.id
            clave = ast.unparse(nodo)
            if clave in self.cache:
                return self.cache[clave]
            if nombre == "btc":
                out = self._btc(nodo.args[0])
            else:
                args = [self._ev(a) for a in nodo.args]
                try:
                    out = FUNCIONES[nombre](self, *args)
                except ErrorRegla as e:
                    raise ErrorRegla(f"{nombre}(...): {e}") from None
                except TypeError:
                    raise ErrorRegla(f"{nombre}(...): número de parámetros incorrecto.") from None
            if not np.isscalar(out):
                out = np.asarray(out, dtype=float) if np.asarray(out).dtype != bool else np.asarray(out)
            self.cache[clave] = out
            return out
        raise ErrorRegla(f"No sé evaluar {type(nodo).__name__}.")

    def _cruce(self, a, b, arriba):
        a = np.broadcast_to(np.asarray(a, dtype=float), (self.n,))
        b = np.broadcast_to(np.asarray(b, dtype=float), (self.n,))
        a1, b1 = desplazar(a, 1), desplazar(b, 1)
        return (a1 <= b1) & (a > b) if arriba else (a1 >= b1) & (a < b)

    def _btc(self, nodo):
        if self.btc is None or self.btc is self:
            return self._ev(nodo)
        v = self.btc.evaluar(nodo)
        if np.isscalar(v):
            return v
        s = pd.Series(np.asarray(v, dtype=float), index=self.btc.dt)
        s = s[~s.index.duplicated()]
        return s.reindex(self.dt, method="ffill").to_numpy()


def _num_o_arr(v):
    if np.isscalar(v):
        return float(v)
    v = np.asarray(v)
    return v.astype(float) if v.dtype == bool else v


# ───────────────────────────── utilidades de indicadores ─────────────────────────────
def _entero(x, nombre="periodo"):
    if not np.isscalar(x):
        raise ErrorRegla(f"el {nombre} tiene que ser un número, no una serie.")
    n = int(round(float(x)))
    if n < 1:
        raise ErrorRegla(f"el {nombre} tiene que ser 1 o más.")
    return n


def _numero(x):
    if not np.isscalar(x):
        raise ErrorRegla("se esperaba un número, no una serie.")
    return float(x)


def _args(E, args, serie_def, defectos):
    """Primer argumento opcional: una serie (p. ej. volumen). El resto, números con valores por defecto."""
    args = list(args)
    serie = np.asarray(args.pop(0), dtype=float) if args and not np.isscalar(args[0]) else E.base[serie_def]
    if len(args) > len(defectos):
        raise ErrorRegla(f"sobran parámetros (admite {len(defectos)}).")
    return serie, [_numero(a) for a in args] + list(defectos[len(args):])


def _sma(x, n):
    return pd.Series(x).rolling(n).mean().to_numpy()


def _ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().to_numpy()


def _rma(x, n):
    return pd.Series(x).ewm(alpha=1 / n, adjust=False).mean().to_numpy()


def _wma(x, n):
    w = np.arange(1, n + 1, dtype=float)
    return pd.Series(x).rolling(n).apply(lambda a: a @ w / w.sum(), raw=True).to_numpy()


def _tr(E):
    h, l, c = E.base["high"], E.base["low"], E.base["close"]
    c1 = desplazar(c, 1)
    return np.nanmax(np.vstack([h - l, np.abs(h - c1), np.abs(l - c1)]), axis=0)


def _atr(E, n):
    return _rma(_tr(E), n)


def _max(x, n):
    return pd.Series(x).rolling(n).max().to_numpy()


def _min(x, n):
    return pd.Series(x).rolling(n).min().to_numpy()


def _dm(E, n):
    h, l = E.base["high"], E.base["low"]
    up, dn = np.diff(h, prepend=np.nan), -np.diff(l, prepend=np.nan)
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    atr = _atr(E, n)
    return 100 * _rma(pdm, n) / atr, 100 * _rma(mdm, n) / atr


# ───────────────────────────── funciones ─────────────────────────────
@funcion(["media", "sma"], "media(n) · media(serie, n)", "Media simple de n velas (por defecto del cierre).", "cierre > media(200)", insertar="media(20)")
def f_sma(E, *a):
    s, (n,) = _args(E, a, "close", [20])
    return _sma(s, _entero(n))


@funcion(["ema", "media_exp"], "ema(n) · ema(serie, n)", "Media exponencial de n velas.", "ema(20) cruza_arriba ema(50)", insertar="ema(20)")
def f_ema(E, *a):
    s, (n,) = _args(E, a, "close", [20])
    return _ema(s, _entero(n))


@funcion(["wma"], "wma(n) · wma(serie, n)", "Media ponderada (más peso a lo reciente).", "cierre > wma(30)", insertar="wma(20)")
def f_wma(E, *a):
    s, (n,) = _args(E, a, "close", [20])
    return _wma(s, _entero(n))


@funcion(["hma"], "hma(n) · hma(serie, n)", "Media de Hull (rápida y suave).", "hma(20) > hma(20)[1]", insertar="hma(20)")
def f_hma(E, *a):
    s, (n,) = _args(E, a, "close", [20])
    n = _entero(n)
    return _wma(2 * _wma(s, max(1, n // 2)) - _wma(s, n), max(1, int(np.sqrt(n))))


@funcion(["rma"], "rma(n) · rma(serie, n)", "Media de Wilder (la que usan RSI y ATR).", "cierre > rma(50)", insertar="rma(14)")
def f_rma(E, *a):
    s, (n,) = _args(E, a, "close", [14])
    return _rma(s, _entero(n))


@funcion(["rsi"], "rsi(n) · rsi(serie, n)", "Índice de fuerza relativa (0-100).", "rsi(14) < 30", insertar="rsi(14)")
def f_rsi(E, *a):
    s, (n,) = _args(E, a, "close", [14])
    n = _entero(n)
    d = np.diff(s, prepend=np.nan)
    up = pd.Series(np.where(d > 0, d, 0.0)).ewm(alpha=1 / n, adjust=False).mean()
    dn = pd.Series(np.where(d < 0, -d, 0.0)).ewm(alpha=1 / n, adjust=False).mean()
    return (100 - 100 / (1 + up / dn.replace(0, np.nan))).to_numpy()


@funcion(["atr"], "atr(n)", "Rango verdadero medio (volatilidad en precio). Típico para el stop.", "2 * atr(14)")
def f_atr(E, n=14):
    return _atr(E, _entero(n))


@funcion(["atr_pct"], "atr_pct(n)", "ATR en % del cierre.", "atr_pct(14) < 3")
def f_atr_pct(E, n=14):
    return 100 * _atr(E, _entero(n)) / E.base["close"]


@funcion(["adx"], "adx(n)", "Fuerza de la tendencia (0-100; > 25 suele ser tendencia).", "adx(14) > 25")
def f_adx(E, n=14):
    n = _entero(n)
    pdi, mdi = _dm(E, n)
    dx = 100 * np.abs(pdi - mdi) / np.where((pdi + mdi) == 0, np.nan, pdi + mdi)
    return _rma(np.nan_to_num(dx, nan=0.0), n)


@funcion(["di_mas"], "di_mas(n)", "Indicador direccional +DI.", "di_mas(14) > di_menos(14)")
def f_dip(E, n=14):
    return _dm(E, _entero(n))[0]


@funcion(["di_menos"], "di_menos(n)", "Indicador direccional −DI.", "di_menos(14) > di_mas(14)")
def f_dim(E, n=14):
    return _dm(E, _entero(n))[1]


@funcion(["cci"], "cci(n)", "Commodity Channel Index (precio típico frente a su media).", "cci(20) cruza_arriba -100")
def f_cci(E, n=20):
    n = _entero(n)
    tp = E.base["hlc3"]
    mad = pd.Series(tp).rolling(n).apply(lambda x: np.abs(x - x.mean()).mean(), raw=True).to_numpy()
    return (tp - _sma(tp, n)) / (0.015 * mad)


@funcion(["estocastico", "stoch"], "estocastico(n)", "Estocástico %K suavizado a 3 (0-100).", "estocastico(14) < 20")
def f_stoch(E, n=14):
    n = _entero(n)
    hh, ll = _max(E.base["high"], n), _min(E.base["low"], n)
    return _sma(100 * (E.base["close"] - ll) / (hh - ll), 3)


@funcion(["williams"], "williams(n)", "Williams %R (de −100 a 0).", "williams(14) < -80")
def f_williams(E, n=14):
    n = _entero(n)
    hh, ll = _max(E.base["high"], n), _min(E.base["low"], n)
    return -100 * (hh - E.base["close"]) / (hh - ll)


@funcion(["mfi"], "mfi(n)", "Money Flow Index: RSI con volumen (0-100).", "mfi(14) < 20")
def f_mfi(E, n=14):
    n = _entero(n)
    tp = E.base["hlc3"]
    mf = tp * E.base["volume"]
    tp1 = desplazar(tp, 1)
    pos = pd.Series(np.where(tp > tp1, mf, 0.0)).rolling(n).sum()
    neg = pd.Series(np.where(tp < tp1, mf, 0.0)).rolling(n).sum()
    return (100 - 100 / (1 + pos / neg.replace(0, np.nan))).to_numpy()


@funcion(["roc", "cambio"], "roc(n) · roc(serie, n)", "Cambio en % frente a hace n velas.", "roc(10) > 5", insertar="roc(10)")
def f_roc(E, *a):
    s, (n,) = _args(E, a, "close", [10])
    return 100 * (s / desplazar(s, _entero(n)) - 1)


@funcion(["macd"], "macd(rapida, lenta)", "Línea MACD: ema rápida − ema lenta (por defecto 12 y 26).", "macd() cruza_arriba macd_senal()")
def f_macd(E, r=12, l=26):
    c = E.base["close"]
    return _ema(c, _entero(r)) - _ema(c, _entero(l))


@funcion(["macd_senal"], "macd_senal(rapida, lenta, senal)", "Señal del MACD: ema de la línea (por defecto 9).", "macd() > macd_senal()")
def f_macd_s(E, r=12, l=26, s=9):
    return _ema(f_macd(E, r, l), _entero(s))


@funcion(["macd_hist"], "macd_hist(rapida, lenta, senal)", "Histograma del MACD: línea − señal.", "macd_hist() cruza_arriba 0")
def f_macd_h(E, r=12, l=26, s=9):
    return f_macd(E, r, l) - f_macd_s(E, r, l, s)


def _boll(E, n, k):
    n, k = _entero(n), _numero(k)
    c = E.base["close"]
    m, sd = _sma(c, n), pd.Series(c).rolling(n).std(ddof=0).to_numpy()
    return m + k * sd, m - k * sd


@funcion(["boll_alto"], "boll_alto(n, k)", "Banda alta de Bollinger (media n + k desviaciones; 20 y 2).", "cierre > boll_alto(20, 2)")
def f_boll_a(E, n=20, k=2):
    return _boll(E, n, k)[0]


@funcion(["boll_bajo"], "boll_bajo(n, k)", "Banda baja de Bollinger.", "cierre < boll_bajo(20, 2)")
def f_boll_b(E, n=20, k=2):
    return _boll(E, n, k)[1]


@funcion(["boll_pos"], "boll_pos(n, k)", "Posición dentro de las bandas: 0 = banda baja, 1 = banda alta.", "boll_pos(20, 2) < 0")
def f_boll_p(E, n=20, k=2):
    a, b = _boll(E, n, k)
    return (E.base["close"] - b) / (a - b)


@funcion(["keltner_alto"], "keltner_alto(n, k)", "Canal de Keltner alto: ema(n) + k·atr(n) (20 y 2).", "cierre cruza_arriba keltner_alto(20, 2)")
def f_kel_a(E, n=20, k=2):
    n = _entero(n)
    return _ema(E.base["close"], n) + _numero(k) * _atr(E, n)


@funcion(["keltner_bajo"], "keltner_bajo(n, k)", "Canal de Keltner bajo: ema(n) − k·atr(n).", "cierre cruza_abajo keltner_bajo(20, 2)")
def f_kel_b(E, n=20, k=2):
    n = _entero(n)
    return _ema(E.base["close"], n) - _numero(k) * _atr(E, n)


@funcion(["mas_alto", "donchian_alto"], "mas_alto(n) · mas_alto(serie, n)",
         "Lo más alto de las últimas n velas, incluida la actual (por defecto, de los máximos). "
         "Para una ruptura usa la vela anterior: mas_alto(20)[1].", "cierre > mas_alto(20)[1]", insertar="mas_alto(20)[1]")
def f_mas_alto(E, *a):
    s, (n,) = _args(E, a, "high", [20])
    return _max(s, _entero(n))


@funcion(["mas_bajo", "donchian_bajo"], "mas_bajo(n) · mas_bajo(serie, n)",
         "Lo más bajo de las últimas n velas, incluida la actual (por defecto, de los mínimos).", "cierre < mas_bajo(20)[1]", insertar="mas_bajo(20)[1]")
def f_mas_bajo(E, *a):
    s, (n,) = _args(E, a, "low", [20])
    return _min(s, _entero(n))


@funcion(["supertrend"], "supertrend(n, k)", "Dirección del Supertrend: +1 alcista, −1 bajista (10 y 3).", "supertrend(10, 3) > 0")
def f_supertrend(E, n=10, k=3):
    n, k = _entero(n), _numero(k)
    h, l, c = E.base["high"], E.base["low"], E.base["close"]
    atr = _atr(E, n)
    mid = (h + l) / 2
    ub, lb = mid + k * atr, mid - k * atr
    fu, fd, dr = np.full(E.n, np.nan), np.full(E.n, np.nan), np.full(E.n, np.nan)
    for i in range(E.n):
        if not (np.isfinite(ub[i]) and np.isfinite(c[i])):
            continue
        if i == 0 or not np.isfinite(fu[i - 1]):
            fu[i], fd[i], dr[i] = ub[i], lb[i], 1.0
            continue
        fu[i] = ub[i] if (ub[i] < fu[i - 1] or c[i - 1] > fu[i - 1]) else fu[i - 1]
        fd[i] = lb[i] if (lb[i] > fd[i - 1] or c[i - 1] < fd[i - 1]) else fd[i - 1]
        dr[i] = (-1.0 if c[i] < fd[i] else 1.0) if dr[i - 1] == 1.0 else (1.0 if c[i] > fu[i] else -1.0)
    return dr


@funcion(["zscore"], "zscore(n) · zscore(serie, n)", "Cuántas desviaciones está la serie de su media de n velas.", "zscore(20) < -2", insertar="zscore(20)")
def f_z(E, *a):
    s, (n,) = _args(E, a, "close", [20])
    n = _entero(n)
    return (s - _sma(s, n)) / pd.Series(s).rolling(n).std().to_numpy()


@funcion(["desviacion"], "desviacion(n) · desviacion(serie, n)", "Desviación típica de n velas.", "desviacion(20) > desviacion(100)", insertar="desviacion(20)")
def f_desv(E, *a):
    s, (n,) = _args(E, a, "close", [20])
    return pd.Series(s).rolling(_entero(n)).std().to_numpy()


@funcion(["vwap"], "vwap(n)", "VWAP de las últimas n velas (precio medio ponderado por volumen).", "cierre > vwap(20)")
def f_vwap(E, n=20):
    n = _entero(n)
    v = E.base["volume"]
    return pd.Series(E.base["hlc3"] * v).rolling(n).sum().to_numpy() / pd.Series(v).rolling(n).sum().to_numpy()


@funcion(["obv"], "obv()", "On-Balance Volume acumulado. Compáralo con su media: obv() > media(obv(), 20).", "obv() > media(obv(), 20)")
def f_obv(E):
    d = np.diff(E.base["close"], prepend=np.nan)
    return np.cumsum(np.nan_to_num(np.sign(d) * E.base["volume"], nan=0.0))


@funcion(["ibs"], "ibs()", "Dónde cierra la vela dentro de su rango: 0 = en el mínimo, 1 = en el máximo.", "ibs() < 0.2")
def f_ibs(E):
    h, l, c = E.base["high"], E.base["low"], E.base["close"]
    r = h - l
    return np.where(r > 0, (c - l) / np.where(r > 0, r, 1), np.nan)


@funcion(["cuerpo"], "cuerpo()", "Tamaño del cuerpo de la vela: |cierre − apertura|.", "cuerpo() > 1.5 * atr(14)")
def f_cuerpo(E):
    return np.abs(E.base["close"] - E.base["open"])


@funcion(["rango"], "rango()", "Rango de la vela: máximo − mínimo.", "rango() < 0.5 * atr(14)")
def f_rango(E):
    return E.base["high"] - E.base["low"]


@funcion(["mecha_sup"], "mecha_sup()", "Mecha superior: máximo − el mayor de apertura y cierre.", "mecha_sup() > 2 * cuerpo()")
def f_mecha_s(E):
    return E.base["high"] - np.maximum(E.base["open"], E.base["close"])


@funcion(["mecha_inf"], "mecha_inf()", "Mecha inferior: el menor de apertura y cierre − mínimo.", "mecha_inf() > 2 * cuerpo()")
def f_mecha_i(E):
    return np.minimum(E.base["open"], E.base["close"]) - E.base["low"]


def _medio(E, n):
    return (_max(E.base["high"], n) + _min(E.base["low"], n)) / 2


@funcion(["tenkan"], "tenkan(n)", "Ichimoku Tenkan-sen: punto medio de n velas (9).", "tenkan() cruza_arriba kijun()")
def f_tenkan(E, n=9):
    return _medio(E, _entero(n))


@funcion(["kijun"], "kijun(n)", "Ichimoku Kijun-sen: punto medio de n velas (26).", "cierre > kijun()")
def f_kijun(E, n=26):
    return _medio(E, _entero(n))


@funcion(["nube_a"], "nube_a(t, k, d)", "Ichimoku Senkou A en la vela actual: (tenkan+kijun)/2 de hace d velas (9, 26, 26).", "cierre > nube_a()")
def f_nube_a(E, t=9, k=26, d=26):
    return desplazar((_medio(E, _entero(t)) + _medio(E, _entero(k))) / 2, _entero(d, "desplazamiento"))


@funcion(["nube_b"], "nube_b(n, d)", "Ichimoku Senkou B en la vela actual: punto medio de n velas de hace d (52, 26).", "cierre > nube_b()")
def f_nube_b(E, n=52, d=26):
    return desplazar(_medio(E, _entero(n)), _entero(d, "desplazamiento"))


# ── indicadores de TradingView (4-nov): fórmulas de los scripts públicos, para probar estrategias de ahí ──
def _recursivo(x, paso, ini=np.nan):
    """Bucle vela a vela para los filtros con memoria. paso(i, x_i, previo) -> nuevo valor."""
    out, prev = np.full(len(x), np.nan), ini
    for i in range(len(x)):
        if np.isfinite(x[i]):
            prev = paso(i, x[i], prev)
            out[i] = prev
    return out


def _t3(s, n, v):
    e = [s]
    for _ in range(6):
        e.append(_ema(e[-1], n))
    a = v
    c1, c2 = -a ** 3, 3 * a ** 2 + 3 * a ** 3
    c3, c4 = -6 * a ** 2 - 3 * a - 3 * a ** 3, 1 + 3 * a + a ** 3 + 3 * a ** 2
    return c1 * e[6] + c2 * e[5] + c3 * e[4] + c4 * e[3]


@funcion(["t3"], "t3(n, v) · t3(serie, n, v)", "Media T3 de Tillson: seis EMA encadenadas, muy suave y con poco retraso (5 y 0,7).",
         "cierre cruza_arriba t3(8)", insertar="t3(5)")
def f_t3(E, *a):
    s, (n, v) = _args(E, a, "close", [5, 0.7])
    return _t3(s, _entero(n), v)


def _alma(s, n, off, sig):
    m, sd = off * (n - 1), n / sig
    w = np.exp(-((np.arange(n) - m) ** 2) / (2 * sd * sd))
    w /= w.sum()
    s = np.asarray(s, dtype=float)
    out = np.full(len(s), np.nan)
    if len(s) >= n:
        out[n - 1:] = np.convolve(s, w[::-1], "valid")       # w[0] va con la vela más antigua de la ventana
    return out


@funcion(["alma"], "alma(n, desfase, sigma) · alma(serie, n, ...)", "Media de Arnaud Legoux (9, 0,85 y 6).", "cierre > alma(50)", insertar="alma(9)")
def f_alma(E, *a):
    s, (n, off, sig) = _args(E, a, "close", [9, 0.85, 6])
    return _alma(s, _entero(n), off, sig)


@funcion(["jma", "jurik"], "jma(n, fase, potencia) · jma(serie, n, ...)",
         "Media de Jurik (versión pública de everget): rápida y suave (7, 50 y 2).", "cierre cruza_arriba jma(14)", insertar="jma(7)")
def f_jma(E, *a):
    s, (n, fase, pot) = _args(E, a, "close", [7, 50, 2])
    n = _entero(n)
    ratio = 0.5 if fase < -100 else (2.5 if fase > 100 else fase / 100 + 1.5)
    beta = 0.45 * (n - 1) / (0.45 * (n - 1) + 2)
    alfa = beta ** pot
    out = np.full(len(s), np.nan)
    e0 = e1 = e2 = j = None
    for i, x in enumerate(s):
        if not np.isfinite(x):
            continue
        if j is None:                                    # arranca en el precio (en Pine arranca en 0 y tarda en converger)
            e0, e1, e2, j = x, 0.0, 0.0, x
        e0 = (1 - alfa) * x + alfa * e0
        e1 = (x - e0) * (1 - beta) + beta * e1
        e2 = (e0 + ratio * e1 - j) * (1 - alfa) ** 2 + alfa ** 2 * e2
        j = e2 + j
        out[i] = j
    return out


def _trendilo(E, n, suav=1):
    c = E.base["close"]
    pch = (c - desplazar(c, _entero(suav, "suavizado"))) / c * 100
    return _alma(pch, n, 0.85, 6)


@funcion(["trendilo"], "trendilo(n, k)",
         "Dirección del Trendilo: +1 si el cambio % suavizado (ALMA de n) supera k veces su RMS, −1 si baja de −k·RMS, 0 si no (50 y 1).",
         "trendilo(50) cruza_arriba 0.5")
def f_trendilo(E, n=50, k=1):
    n = _entero(n)
    v = _trendilo(E, n)
    rms = _numero(k) * np.sqrt(pd.Series(v * v).rolling(n).sum().to_numpy() / n)
    return np.where(~np.isfinite(rms), np.nan, np.where(v > rms, 1.0, np.where(v < -rms, -1.0, 0.0)))


@funcion(["trendilo_valor"], "trendilo_valor(n)", "La línea del Trendilo: ALMA(n; 0,85; 6) del cambio % de cada vela.", "trendilo_valor(50) > 0")
def f_trendilo_v(E, n=50):
    return _trendilo(E, _entero(n))


@funcion(["trendilo_banda"], "trendilo_banda(n, k)", "Banda RMS del Trendilo: k · raíz de la media de la línea al cuadrado (50 y 1).",
         "trendilo_valor(50) > trendilo_banda(50, 1.5)")
def f_trendilo_b(E, n=50, k=1):
    n = _entero(n)
    v = _trendilo(E, n)
    return _numero(k) * np.sqrt(pd.Series(v * v).rolling(n).sum().to_numpy() / n)


def _stiff(E, ma, n, suav, abajo):
    ma, n, suav = _entero(ma), _entero(n), _entero(suav, "suavizado")
    c = E.base["close"]
    sd = pd.Series(c).rolling(ma).std(ddof=0).to_numpy()
    limite = _sma(c, ma) + (0.2 * sd if abajo else -0.2 * sd)
    dentro = np.where(np.isfinite(limite), (c < limite) if abajo else (c > limite), np.nan)
    return _ema(pd.Series(dentro).rolling(n).sum().to_numpy() * 100 / n, suav)


@funcion(["stiffness", "rigidez"], "stiffness(media, n, suav)",
         "Stiffness de Katsanos: % de las últimas n velas que cierran por encima de media(100) − 0,2 desviaciones (100, 60 y 3). > 90 = tendencia alcista firme.",
         "stiffness() > 90")
def f_stiff(E, ma=100, n=60, suav=3):
    return _stiff(E, ma, n, suav, False)


@funcion(["stiffness_baja", "rigidez_baja"], "stiffness_baja(media, n, suav)",
         "El espejo para cortos: % de velas que cierran por debajo de media(100) + 0,2 desviaciones.", "stiffness_baja() > 90")
def f_stiff_b(E, ma=100, n=60, suav=3):
    return _stiff(E, ma, n, suav, True)


@funcion(["wae_fuerza"], "wae_fuerza(sens, rapida, lenta)",
         "Waddah Attar Explosion, barras: (MACD − MACD de la vela anterior) · 150 (MACD 20/40). Positiva = empuje alcista, negativa = bajista.",
         "wae_fuerza() cruza_arriba wae_explosion()")
def f_wae_f(E, sens=150, r=20, l=40):
    m = f_macd(E, r, l)
    return (m - desplazar(m, 1)) * _numero(sens)


@funcion(["wae_explosion"], "wae_explosion(n, k)", "Waddah Attar Explosion, línea: ancho de las Bollinger (20 y 2).", "wae_explosion() > wae_zona()")
def f_wae_e(E, n=20, k=2):
    a, b = _boll(E, n, k)
    return a - b


@funcion(["wae_zona"], "wae_zona(n, k)", "Waddah Attar Explosion, zona muerta: rma(rango verdadero, 100) · 3,7.", "wae_explosion() > wae_zona()")
def f_wae_z(E, n=100, k=3.7):
    return _rma(_tr(E), _entero(n)) * _numero(k)


def _rango(E, n, k):
    n, k = _entero(n), _numero(k)
    c = E.base["close"]
    r = _ema(_ema(np.abs(c - desplazar(c, 1)), n), 2 * n - 1) * k

    def paso(i, x, f):
        if not np.isfinite(r[i]):
            return x
        if x > f:
            return f if x - r[i] < f else x - r[i]
        return f if x + r[i] > f else x + r[i]
    return _recursivo(c, paso)


@funcion(["filtro_rango"], "filtro_rango(n, k)", "Range Filter (DonovanWall): un nivel que solo se mueve cuando el precio se aleja más de k rangos medios (100 y 3).",
         "cierre > filtro_rango()")
def f_rango(E, n=100, k=3):
    return _rango(E, n, k)


@funcion(["filtro_rango_dir"], "filtro_rango_dir(n, k)", "Dirección del Range Filter: +1 si su última subida es más reciente que su última bajada, −1 al revés.",
         "filtro_rango_dir() cruza_arriba 0")
def f_rango_dir(E, n=100, k=3):
    f = _rango(E, n, k)
    d = np.sign(f - desplazar(f, 1))
    d[d == 0] = np.nan
    return pd.Series(d).ffill().to_numpy()


@funcion(["stc", "schaff"], "stc(ciclo, rapida, lenta)", "Schaff Trend Cycle (0-100), igual que en la batería: MACD pasado dos veces por un estocástico (10, 23 y 50).",
         "stc() cruza_arriba 25")
def f_stc(E, ciclo=10, r=23, l=50):
    ciclo = _entero(ciclo, "ciclo")
    c = E.base["close"]
    m = _ema(c, _entero(r)) - _ema(c, _entero(l))
    n = len(c)
    out, pfs = np.full(n, np.nan), np.full(n, np.nan)
    f1 = pf = f2 = st = 50.0
    lo1, hi1 = _min(m, ciclo), _max(m, ciclo)
    for i in range(n):
        if np.isfinite(lo1[i]) and hi1[i] - lo1[i] > 0:
            f1 = (m[i] - lo1[i]) / (hi1[i] - lo1[i]) * 100
        pf = pf + 0.5 * (f1 - pf)
        pfs[i] = pf
        if i >= ciclo:
            w = pfs[i - ciclo + 1:i + 1]
            lo, hi = w.min(), w.max()
            if hi - lo > 0:
                f2 = (pf - lo) / (hi - lo) * 100
            st = st + 0.5 * (f2 - st)
            out[i] = st
    return out


@funcion(["chop", "choppiness"], "chop(n)", "Choppiness Index (0-100): alto = mercado lateral (> 61), bajo = tendencia (< 38). Por defecto 14.",
         "chop(14) < 50")
def f_chop(E, n=14):
    n = _entero(n)
    s = pd.Series(_tr(E)).rolling(n).sum().to_numpy()
    return 100 * np.log10(s / (_max(E.base["high"], n) - _min(E.base["low"], n))) / np.log10(n)


@funcion(["super_suave", "supersmoother"], "super_suave(n) · super_suave(serie, n)", "Super Smoother de Ehlers: filtro de 2 polos, muy poco ruido (10).",
         "cierre > super_suave(20)", insertar="super_suave(10)")
def f_ss(E, *a):
    s, (n,) = _args(E, a, "close", [10])
    n = _entero(n)
    a1 = np.exp(-1.414 * np.pi / n)
    c2, c3 = 2 * a1 * np.cos(1.414 * np.pi / n), -a1 * a1
    c1 = 1 - c2 - c3
    out = np.full(len(s), np.nan)
    for i in range(len(s)):
        if not np.isfinite(s[i]):
            continue
        p1 = out[i - 1] if i >= 1 and np.isfinite(out[i - 1]) else s[i]
        p2 = out[i - 2] if i >= 2 and np.isfinite(out[i - 2]) else p1
        x1 = s[i - 1] if i >= 1 and np.isfinite(s[i - 1]) else s[i]
        out[i] = c1 * (s[i] + x1) / 2 + c2 * p1 + c3 * p2
    return out


def _zlema(x, n):
    e = _ema(x, n)
    return 2 * e - _ema(e, n)


@funcion(["macd_cero"], "macd_cero(rapida, lenta)", "MACD de retraso cero: con medias ZLEMA (2·ema − ema de la ema) en vez de ema (12 y 26).",
         "macd_cero() cruza_arriba macd_cero_senal()")
def f_macd_z(E, r=12, l=26):
    c = E.base["close"]
    return _zlema(c, _entero(r)) - _zlema(c, _entero(l))


@funcion(["macd_cero_senal"], "macd_cero_senal(rapida, lenta, senal)", "Señal del MACD de retraso cero (ZLEMA de 9 de la línea).", "macd_cero() > macd_cero_senal()")
def f_macd_zs(E, r=12, l=26, s=9):
    return _zlema(f_macd_z(E, r, l), _entero(s))


@funcion(["tdfi"], "tdfi(n, potencia)", "Trend Direction Force Index (−1 a 1): > 0,05 tendencia alcista, < −0,05 bajista (13 y 3).", "tdfi() > 0.05")
def f_tdfi(E, n=13, pot=3):
    n, pot = _entero(n), _entero(pot, "potencia")
    mma = _ema(E.base["close"] * 1000, n)
    smma = _ema(mma, n)
    impulso = ((mma - desplazar(mma, 1)) + (smma - desplazar(smma, 1))) / 2
    tdf = np.abs(mma - smma) * impulso ** pot
    return tdf / _max(np.abs(tdf), n * pot)


@funcion(["jp"], "jp(n)", "JP Oscillator: media de n del impulso 2·C − C[1]/2 − C[2]/2 − C[4] (5). Sube = alcista.", "jp(5) > jp(5)[1]")
def f_jp(E, n=5):
    c = E.base["close"]
    return _sma(2 * c - 0.5 * desplazar(c, 1) - 0.5 * desplazar(c, 2) - desplazar(c, 4), _entero(n))


@funcion(["abs"], "abs(x)", "Valor absoluto.", "abs(roc(1)) > 5", insertar="abs(roc(1))")
def f_abs(E, x):
    return np.abs(x)


@funcion(["min"], "min(a, b)", "El menor de dos valores, vela a vela.", "min(apertura, cierre) - minimo > cuerpo()", insertar="min(apertura, cierre)")
def f_min(E, a, b):
    return np.minimum(a, b)


@funcion(["max"], "max(a, b)", "El mayor de dos valores, vela a vela.", "maximo - max(apertura, cierre) > cuerpo()", insertar="max(apertura, cierre)")
def f_max(E, a, b):
    return np.maximum(a, b)


AYUDA.append(dict(nombre="btc", alias=[], uso="btc(expresión)",
                  descripcion="Evalúa lo de dentro con las velas de BTC: sirve de filtro de mercado.",
                  ejemplo="btc(cierre > ema(200))", insertar="btc(cierre > ema(200))"))
