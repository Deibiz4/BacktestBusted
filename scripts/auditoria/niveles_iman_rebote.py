#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""(2-dic-2026) ¿Los números redondos y las zonas de mucho volumen atraen el precio o lo hacen rebotar?

Idea del autor (mapas de calor de Trading Different): los "puntos calientes" son imán y zona de rebote.
El libro histórico no existe (lo grabamos desde hoy), así que aquí se prueba la parte medible con
años de datos de 15 min (32 monedas de Binance, 2020-2026):

  Niveles probados
    - REDONDO: múltiplos de un paso "bonito" (1-2-5 × 10^k) de ~1 % del precio (BTC a 60.000 -> 500 $).
    - REDONDO_MAYOR: los redondos que además son múltiplo de 2 o 5 pasos (60.000, 61.000...).
    - POC: el precio con más volumen negociado de los 3 días anteriores (perfil de volumen), fijo para el día.
  Controles (mismo procedimiento, niveles "feos")
    - para redondos: la misma rejilla desplazada 0,37 y 0,63 pasos (BTC: 60.185, 60.315...).
    - para POC: un precio al azar del mismo rango de 3 días fuera de las zonas de mucho volumen.

  Medidas
    1) REBOTE: el precio toca el nivel viniendo de al menos 1 % de distancia (sin tocarlo en 12 h).
       ¿Qué llega antes: alejarse un 0,75 % hacia donde venía (rebote) o atravesarlo un 0,75 % (rotura)?
    2) IMÁN: el precio se acerca a menos del 0,6 % del nivel viniendo de más del 1,5 % (sin tocarlo en 12 h).
       ¿Lo toca en las 4 h siguientes?
  Si los niveles son especiales, la tasa de rebote / de toque debe superar claramente la de los controles.
Se ejecuta desde la raíz bot_acciones/.
"""
import math, sys
import numpy as np, pandas as pd
from pathlib import Path

DATOS = Path("scratch/data_15m")
R = 0.0075          # 0,75 % para rebote / rotura
LEJOS = 0.01        # venir de al menos 1 % (rebote)
VENTANA = 48        # 12 h sin tocar el nivel
MAX_FWD = 96        # 24 h para decidir rebote/rotura
CERCA, LEJOS_IMAN, FWD_IMAN = 0.006, 0.015, 16


def paso_bonito(p):
    obj = p * 0.01
    e = 10 ** math.floor(math.log10(obj))
    return min((m * e for m in (1, 2, 5, 10)), key=lambda x: abs(math.log(x / obj)))


def niveles_cerca(lo, hi, paso, desfase):
    k0 = math.ceil((lo / paso) - desfase); k1 = math.floor((hi / paso) - desfase)
    return [(k + desfase) * paso for k in range(k0, k1 + 1)]


def eventos(h, l, c, nivel_de_barra, tipo, moneda, t):
    """nivel_de_barra(i, lo, hi) -> niveles candidatos tocados/cercanos en la barra i."""
    n = len(c)
    ultimo_toque = {}
    reb, ima = [], []
    for i in range(VENTANA + 1, n - MAX_FWD):
        # --- rebote: niveles dentro de la vela i
        for L in nivel_de_barra(i, l[i], h[i]):
            clave = round(L, 10)
            ult = ultimo_toque.get(clave, -10**9)
            ultimo_toque[clave] = i
            if i - ult <= VENTANA:
                continue
            desde_abajo = c[i - 1] < L
            dist = (L - l[i - VENTANA:i].min()) / L if desde_abajo else (h[i - VENTANA:i].max() - L) / L
            if dist < LEJOS:
                continue
            up, dn = L * (1 + R), L * (1 - R)
            if h[i] >= up or l[i] <= dn:
                continue
            res = None
            for j in range(i + 1, i + 1 + MAX_FWD):
                a, b = h[j] >= up, l[j] <= dn
                if a and b:
                    break
                if a or b:
                    res = (b if desde_abajo else a)   # rebote = vuelve hacia donde venía
                    break
            if res is not None:
                reb.append((moneda, t[i], tipo, int(res)))
        # --- imán: niveles a menos del 0,6 % del cierre
        for L in nivel_de_barra(i, c[i] * (1 - CERCA), c[i] * (1 + CERCA)):
            if l[i] <= L <= h[i]:
                continue
            ult = ultimo_toque.get(round(L, 10), -10**9)
            if i - ult <= VENTANA:
                continue
            # acaba de entrar en la zona (la vela anterior estaba fuera del 0,6 %) y en las 12 h previas
            # estuvo a más del 1,5 %
            if abs(c[i - 1] - L) / L <= CERCA:
                continue
            if np.abs(c[i - VENTANA:i] - L).max() / L < LEJOS_IMAN:
                continue
            toca = bool(((l[i + 1:i + 1 + FWD_IMAN] <= L) & (h[i + 1:i + 1 + FWD_IMAN] >= L)).any())
            ima.append((moneda, t[i], tipo, int(toca), abs(c[i] - L) / L))
    return reb, ima


def main():
    REB, IMA = [], []
    archivos = sorted(DATOS.glob("*_15m.csv"))
    for f in archivos:
        moneda = f.stem.replace("_15m", "")
        d = pd.read_csv(f)
        t = pd.to_datetime(d.timestamp, unit="ms").to_numpy()
        o, h, l, c, v = (d[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))
        dia = pd.to_datetime(d.timestamp, unit="ms").dt.floor("D").to_numpy()
        # paso del día (con el cierre del día anterior, sin mirar el futuro)
        cierre_dia = pd.Series(c, index=dia).groupby(level=0).last().shift(1)
        paso_dia = cierre_dia.map(lambda p: paso_bonito(p) if p == p and p > 0 else np.nan)
        paso = pd.Series(dia).map(paso_dia).to_numpy()

        def rejilla(desfase, mayor=False):
            def fn(i, lo, hi):
                s = paso[i]
                if not s == s:
                    return []
                ls = niveles_cerca(lo, hi, s, desfase)
                if mayor:
                    ls = [x for x in ls if round(x / s) % (2 if str(int(round(s / 10 ** math.floor(math.log10(s))))) == "5" else 5) == 0]
                return ls
            return fn

        # POC de los 3 días anteriores y un control al azar fuera de las zonas de mucho volumen
        rng = np.random.default_rng(7)
        dias_u = pd.unique(dia)
        idx_dia = {dd: k for k, dd in enumerate(dias_u)}
        poc, ctrl = np.full(len(dias_u), np.nan), np.full(len(dias_u), np.nan)
        ini = pd.Series(np.arange(len(c)), index=dia).groupby(level=0).first()
        fin = pd.Series(np.arange(len(c)), index=dia).groupby(level=0).last()
        for k in range(3, len(dias_u)):
            a, b = ini[dias_u[k - 3]], fin[dias_u[k - 1]] + 1
            pc, vv = (h[a:b] + l[a:b] + c[a:b]) / 3, v[a:b]
            if len(pc) < 200:
                continue
            ancho = pc.mean() * 0.002
            bins = np.floor(pc / ancho)
            s = pd.Series(vv).groupby(bins).sum()
            poc[k] = (s.idxmax() + 0.5) * ancho
            bajos = s[s < s.quantile(0.7)]
            if len(bajos):
                ctrl[k] = (rng.choice(bajos.index.to_numpy()) + 0.5) * ancho
        kd = np.array([idx_dia[x] for x in dia])

        def fijo(arr):
            def fn(i, lo, hi):
                L = arr[kd[i]]
                return [L] if L == L and lo <= L <= hi else []
            return fn

        for tipo, fn in (("REDONDO", rejilla(0.0)), ("REDONDO_MAYOR", rejilla(0.0, True)),
                         ("CONTROL_0.37", rejilla(0.37)), ("CONTROL_0.63", rejilla(0.63)),
                         ("POC", fijo(poc)), ("CONTROL_POC", fijo(ctrl))):
            r, m = eventos(h, l, c, fn, tipo, moneda, t)
            REB += r; IMA += m
        print(f"{moneda}: {len(REB)} rebotes, {len(IMA)} imanes acumulados", flush=True)

    rb = pd.DataFrame(REB, columns=["moneda", "t", "tipo", "rebote"])
    im = pd.DataFrame(IMA, columns=["moneda", "t", "tipo", "toca", "dist"])
    rb["periodo"] = np.where(rb.t < pd.Timestamp("2024-01-01"), "2020-23", "2024-26")
    im["periodo"] = np.where(im.t < pd.Timestamp("2024-01-01"), "2020-23", "2024-26")
    rb.to_csv("scratch/niveles_rebote_eventos.csv.gz", index=False)
    im.to_csv("scratch/niveles_iman_eventos.csv.gz", index=False)

    def tabla(df, col):
        g = df.groupby(["tipo", "periodo"])[col].agg(["mean", "count"]).unstack()
        g2 = df.groupby("tipo")[col].agg(["mean", "count"])
        # error estándar por bloques de día-moneda (eventos del mismo día no son independientes)
        df = df.assign(dia=pd.to_datetime(df.t).dt.floor("D"))
        se = df.groupby(["tipo", "moneda", "dia"])[col].mean().groupby("tipo").agg(lambda x: x.std(ddof=1) / np.sqrt(len(x)))
        g2["ee"] = se
        return g, g2

    for nombre, df, col in (("REBOTE (0,75 % hacia atrás antes que 0,75 % a través)", rb, "rebote"),
                            ("IMÁN (lo toca en 4 h estando a < 0,6 %)", im, "toca")):
        g, g2 = tabla(df, col)
        print(f"\n=== {nombre}")
        print((g2.assign(pct=g2["mean"] * 100, ee_pct=g2["ee"] * 100)[["pct", "ee_pct", "count"]]).round(2).to_string())
        print((g["mean"] * 100).round(2).to_string())
    print("\nDistancia media al nivel en IMÁN por tipo (debe ser parecida):")
    print((im.groupby("tipo").dist.mean() * 100).round(3).to_string())


if __name__ == "__main__":
    main()
