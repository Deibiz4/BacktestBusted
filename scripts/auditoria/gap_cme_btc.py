#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""¿BTC 'rellena' el hueco del fin de semana del CME? (2-oct-2026)
El futuro de BTC del CME cierra el viernes ~21:00 UTC y reabre el domingo ~22:00 UTC (una hora mas
en invierno). Hueco = precio spot al reabrir - precio al cerrar. Operacion: al reabrir, apostar a
que vuelve al cierre del viernes: objetivo = cierre del viernes, stop a la misma distancia al otro
lado, maximo 7 dias. Sin efecto, acertaria el 50 % (paseo aleatorio, objetivo y stop simetricos).
Costes 0,13 % ida y vuelta. Huecos minimos de 0,5 % / 1 % / 2 %."""
import numpy as np
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
d = pd.read_csv(ROOT / "scratch/data_1h/BTC_1h.csv")
d["open_time"] = pd.to_datetime(d["timestamp"], unit="ms")
d["dt"] = pd.to_datetime(d[d.columns[0]])
d = d.set_index("dt").sort_index()
VAL_INI, TEST_INI = pd.Timestamp("2024-10-02"), pd.Timestamp("2025-10-02")
COSTE = 0.0013


def verano(t):  # horario de verano de EE. UU. aproximado: segundo domingo de marzo - primer domingo de noviembre
    return 3 < t.month < 11 or (t.month == 3 and t.day >= 8) or (t.month == 11 and t.day < 7)


ops = []
for t in d.index[(d.index.dayofweek == 4)]:
    cierre_h = 20 if verano(t) else 21
    if t.hour != cierre_h:
        continue
    viernes = d["close"].get(t)
    reabre = t + pd.Timedelta(hours=49)            # domingo 21:00/22:00 UTC
    if reabre not in d.index or viernes is None:
        continue
    e = d.at[reabre, "open"]
    g = (e - viernes) / viernes
    sub = d.loc[reabre:reabre + pd.Timedelta(days=7)]
    if len(sub) < 24:
        continue
    lado = -np.sign(g)                              # hueco arriba -> corto hacia el cierre del viernes
    obj, stop = viernes, e + (e - viernes)
    r = None
    for _, f in sub.iterrows():
        toca_stop = f["high"] >= stop if lado < 0 else f["low"] <= stop
        toca_obj = f["low"] <= obj if lado < 0 else f["high"] >= obj
        if toca_stop:                                # conservador: si tocan ambos en la misma hora, cuenta el stop
            r = -abs(g); break
        if toca_obj:
            r = abs(g); break
    if r is None:
        r = lado * (sub["close"].iloc[-1] - e) / e
    ops.append((reabre, abs(g), r - COSTE, r > 0))
df = pd.DataFrame(ops, columns=["t", "hueco", "r", "acierto"])
df["tramo"] = np.where(df.t < VAL_INI, "train", np.where(df.t < TEST_INI, "val", "test"))
for gmin in (0.005, 0.01, 0.02):
    s = df[df.hueco >= gmin]
    print(f"Huecos >= {gmin * 100:.1f}%: " + " | ".join(
        f"{t} n={len(x)} acierto {x.acierto.mean() * 100:.0f}% media {x.r.mean() * 100:+.2f}%"
        for t, x in ((t, s[s.tramo == t]) for t in ("train", "val", "test"))))
