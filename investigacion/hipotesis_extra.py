from hipotesis import hip, C, V, s_, donch, cruce_arriba, TEND, vol_pct, R
import motor_sol as M, barras as B, numpy as np, pandas as pd

"""
Ronda del subagente (H56–H63): hipótesis «raras». Ver HIPOTESIS.md, sección «Ronda del subagente».
Reglas: ≤ 3 parámetros optimizables y ≤ ~9 combinaciones; nada a partir de M.VAL_FIN; sin mirar al futuro
(todo lo de un marco mayor o de otra fuente se agrega con la etiqueta de APERTURA de la vela y solo se usa al cierre
de esa misma vela, o desplazado si viene de un marco más largo).
"""


# ─────────────── utilidades ───────────────

def _csv_fut(carpeta, fichero):
    d = pd.read_csv(M.DATOS / carpeta / fichero)
    d.index = pd.to_datetime(d.pop("timestamp"), unit="ms")
    d = d[~d.index.duplicated()].sort_index()
    return d[d.index < M.VAL_FIN]


def _agregar(serie, marco, como):
    """Agrega una serie de 1 h a `marco` con la misma rejilla que M.cargar (origin='epoch', etiqueta = apertura)."""
    return getattr(serie.resample(marco, origin="epoch"), como)()


# ═══════════════ H56 · absorción de agresores en 6 h ═══════════════

@hip("H56_absorcion_taker_6h", {"k": [0.75, 1.0, 1.5], "K": [6, 12]}, rara=True)
def h56(p, sym="SOL"):
    d = C(sym, "6h")
    f = _csv_fut("data_1h_futures_cvd", f"{sym}USDT_1h_cvd.csv")
    vol = _agregar(f["volume"], "6h", "sum").reindex(d.index)
    tb = _agregar(f["taker_buy_base"], "6h", "sum").reindex(d.index)
    imb = (2 * tb - vol) / vol.replace(0, np.nan)            # +1 = todo compra agresiva, −1 = todo venta agresiva
    z = (imb - imb.rolling(120, min_periods=60).mean()) / imb.rolling(120, min_periods=60).std()
    rg = (d["high"] - d["low"]).replace(0, np.nan)
    clv = (d["close"] - d["low"]) / rg                         # dónde cierra la vela dentro de su rango
    larg = (z < -p["k"]) & (clv > 0.7)                         # venden a mercado con fuerza... y cierra arriba
    cort = (z > p["k"]) & (clv < 0.3)                          # compran a mercado con fuerza... y cierra abajo
    return dict(d=d, senal=s_(larg, cort), reglas=R(sl_atr=2.0, max_velas=p["K"]), hv=6)


# ═══════════════ H57 · poste de punto y figura en 3 h ═══════════════

def _pf_columnas(c: pd.Series, caja_pct, L, giro=3):
    """Punto y figura con cajas logarítmicas sobre cierres. Devuelve (señal, dirección de la columna).
    Señal ±1 en la vela en la que la columna actual alcanza L cajas de largo (un «poste»)."""
    lc = np.log(c.to_numpy())
    niv = np.floor(lc / np.log(1 + caja_pct / 100))
    n = len(lc)
    sen, col = np.zeros(n), np.zeros(n)
    direc, tope, fondo = 1, niv[0], niv[0]
    inicio = niv[0]
    for i in range(1, n):
        x = niv[i]
        if direc == 1:
            if x > tope:
                antes = tope - inicio
                tope = x
                if antes < L <= tope - inicio:
                    sen[i] = 1
            elif x <= tope - giro:
                direc, inicio, fondo = -1, tope, x
                if inicio - fondo >= L:
                    sen[i] = -1
        else:
            if x < fondo:
                antes = inicio - fondo
                fondo = x
                if antes < L <= inicio - fondo:
                    sen[i] = -1
            elif x >= fondo + giro:
                direc, inicio, tope = 1, fondo, x
                if tope - inicio >= L:
                    sen[i] = 1
        col[i] = direc
    return sen, col


@hip("H57_poste_punto_figura_3h", {"caja": [1.0, 1.5, 2.0], "L": [5, 8]}, rara=True)
def h57(p, sym="SOL"):
    d = C(sym, "3h")
    sen, col = _pf_columnas(d["close"], p["caja"], p["L"])
    # salida: la columna gira (3 cajas en contra) o stop de 3 ATR
    return dict(d=d, senal=sen.astype(int), reglas=R(sl_atr=3.0, max_velas=200, salida_senal=True),
                salida_lado=col, hv=3)


# ═══════════════ H58 · rachas en barras de volatilidad ═══════════════

@hip("H58_rachas_barras_volatilidad", {"pct": [6.0, 8.0], "N": [3, 4, 5]}, rara=True)
def h58(p, sym="SOL"):
    d = V(B.barras_volatilidad(M.cargar(sym, "15m"), p["pct"]))
    sube = (d["close"] > d["open"]).astype(int)
    baja = (d["close"] < d["open"]).astype(int)
    rs = sube.rolling(p["N"]).sum() == p["N"]
    rb = baja.rolling(p["N"]).sum() == p["N"]
    larg = rs & ~rs.shift(1).fillna(False).astype(bool)
    cort = rb & ~rb.shift(1).fillna(False).astype(bool)
    return dict(d=d, senal=s_(larg, cort), reglas=TEND(), hv=B.horas_media(d))


# ═══════════════ H59 · ruptura con la prima en contra (6 h) ═══════════════

@hip("H59_ruptura_prima_en_contra_6h", {"n": [20, 40], "q": [0.3, 0.5]}, rara=True)
def h59(p, sym="SOL"):
    d = C(sym, "6h")
    f = _csv_fut("data_1h_futures_premium", f"{sym}USDT_1h_premium.csv")
    pr = _agregar(f["premium_close"], "6h", "mean").reindex(d.index)
    rk = pr.rolling(120, min_periods=60).rank(pct=True)       # percentil de la prima en 30 días
    l, s = donch(d, p["n"])
    # largo: nuevo máximo mientras el perpetuo va BARATO frente al spot (sube el contado, los cortos pagan)
    return dict(d=d, senal=s_(l & (rk < p["q"]), s & (rk > 1 - p["q"])), reglas=TEND(), hv=6)


# ═══════════════ H60 · empuje de amplitud de las altcoins ═══════════════

CESTA = ["ETH", "BTC", "BNB", "ADA", "XRP", "DOGE", "LINK", "LTC", "DOT", "AVAX", "ATOM", "BCH"]


@hip("H60_empuje_amplitud_cesta_6h", {"banda": [(0.35, 0.65), (0.25, 0.75)], "K": [4, 8, 12]}, rara=True)
def h60(p, sym="SOL"):
    d = C(sym, "6h")
    encima = []
    for s in CESTA:
        if s == sym:
            continue
        try:
            x = C(s, "6h")["close"]
        except FileNotFoundError:
            continue
        e = M.ema(x, 50)
        ok = (x > e).astype(float).where(x.notna() & (np.arange(len(x)) >= 50))
        encima.append(ok.reindex(d.index))
    m = pd.concat(encima, axis=1)
    amp = m.mean(axis=1).where(m.notna().sum(axis=1) >= 6)
    lo, hi = p["banda"]
    larg = cruce_arriba(amp, pd.Series(hi, d.index)) & (amp.rolling(p["K"]).min() <= lo)
    cort = cruce_arriba(pd.Series(lo, d.index), amp) & (amp.rolling(p["K"]).max() >= hi)
    return dict(d=d, senal=s_(larg, cort), reglas=TEND(), hv=6)


# ═══════════════ H61 · eficiencia dentro de la vela de 6 h ═══════════════

@hip("H61_eficiencia_intravela_6h", {"e": [0.6, 0.75], "m": [0.75, 1.25]}, rara=True)
def h61(p, sym="SOL"):
    d = C(sym, "6h")
    h1 = C(sym, "1h")
    paso = h1["close"].diff().abs()
    paso.iloc[0] = abs(h1["close"].iloc[0] - h1["open"].iloc[0])
    camino = _agregar(paso, "6h", "sum").reindex(d.index)
    cuerpo = d["close"] - d["open"]
    ef = cuerpo.abs() / camino.replace(0, np.nan)              # 1 = la vela fue en línea recta
    a = M.atr(d).shift(1)
    larg = (ef > p["e"]) & (cuerpo > p["m"] * a)
    cort = (ef > p["e"]) & (cuerpo < -p["m"] * a)
    return dict(d=d, senal=s_(larg, cort), reglas=TEND(), hv=6)


# ═══════════════ H62 · barra de volumen que se llena deprisa ═══════════════

@hip("H62_barra_volumen_rapida", {"h": [4.0, 6.0], "q": [0.1, 0.2]}, rara=True)
def h62(p, sym="SOL"):
    d = V(B.barras_volumen(M.cargar(sym, "15m"), p["h"]))
    dur = pd.Series(d.index, d.index).diff().dt.total_seconds() / 3600     # horas que tardó en llenarse
    umbral = dur.rolling(300, min_periods=100).quantile(p["q"]).shift(1)
    rapida = dur <= umbral
    cuerpo = d["close"] - d["open"]
    a = M.atr(d).shift(1)
    larg = rapida & (cuerpo > 0.5 * a)
    cort = rapida & (cuerpo < -0.5 * a)
    return dict(d=d, senal=s_(larg, cort), reglas=TEND(), hv=B.horas_media(d))


# ═══════════════ H63 · entropía del volumen horario en 12 h ═══════════════

@hip("H63_entropia_volumen_12h", {"q": [0.1, 0.2, 0.3], "K": [6, 12]}, rara=True)
def h63(p, sym="SOL"):
    d = C(sym, "12h")
    h1 = C(sym, "1h")
    g = h1.index.floor("12h")
    tot = h1["volume"].groupby(g).transform("sum")
    pv = (h1["volume"] / tot.replace(0, np.nan)).clip(lower=1e-12)
    ent = (-(pv * np.log(pv))).groupby(g).sum() / np.log(12)
    ent = ent.reindex(d.index)
    # dirección: la hora de más volumen de la vela de 12 h (su rendimiento)
    ret_h = h1["close"] - h1["open"]
    i_max = h1["volume"].groupby(g).idxmax()
    dir_max = np.sign(ret_h.reindex(i_max.to_numpy()).to_numpy())
    dir_max = pd.Series(dir_max, i_max.index).reindex(d.index)
    umbral = ent.rolling(120, min_periods=60).quantile(p["q"]).shift(1)
    concentrada = ent < umbral
    mismo = np.sign(d["close"] - d["open"]) == dir_max       # la vela entera acaba del lado de la hora clave
    larg = concentrada & mismo & (dir_max > 0)
    cort = concentrada & mismo & (dir_max < 0)
    return dict(d=d, senal=s_(larg, cort), reglas=R(sl_atr=2.0, max_velas=p["K"]), hv=12)
