# Batería de forex (9-oct-2026)

Script: `scripts/auditoria/bateria/estrategias_forex.py` (carpetas en `estrategias/forex/`). Mismo motor, tramos y listón
que cripto.

- **Datos:** velas de 1 h de Dukascopy desde 2007, en 10 pares (EURUSD, GBPUSD, USDJPY, USDCHF, AUDUSD, NZDUSD, USDCAD,
  EURJPY, GBPJPY, EURGBP), más oro y plata para las estrategias de metales.
- **Costes:** spread ECN típico más 5 $/lote ida y vuelta, entre 0,006 % y 0,016 % del precio por operación. No se
  cuentan swaps.

## Resultados: ninguna pasa

| Estrategia | Entrenamiento (2007-oct 2024) | Validación (gana al azar) | Test (gana al azar) | Rejilla + | Años + |
|---|---|---|---|---|---|
| Keltner 4H (reglas de cripto) | +80 R (+0,025/op) | −25 R (0/20) | −17 R (0/20) | 0 % | 9/18 |
| Ichimoku 4H (reglas de cripto) | +62 R (+0,016) | +9 R (8/20) | −5 R (5/20) | 0 % | 11/18 |
| Keltner 1H (reglas de cripto) | +310 R (+0,032) | −21 R (9/20) | −32 R (10/20) | 0 % | 12/18 |
| MomST + EMA200 | −7 R | −51 R (0/20) | −17 R (6/20) | 0 % | 7/18 |
| Donchian D1 + EMA50 | +25 R (+0,013) | −40 R (0/20) | −0 R (5/20) | 0 % | 10/18 |
| Prop: Momentum ROC + ADX | +131 R (+0,026) | −7 R (5/20) | −28 R (2/20) | 33 % | 12/18 |
| Prop: Pullback EMA20 | −85 R | −5 R (3/20) | −15 R (2/20) | 0 % | 6/18 |
| Prop: Ruptura 15 velas + ADX | +157 R (+0,029) | −16 R (4/20) | −16 R (4/20) | 0 % | 10/18 |
| **Prop: Asian Range** | **−813 R (−0,040)** | −44 R (12/20) | **−161 R (0/20)** | 0 % | 4/18 |
| Prop: Keltner en oro y plata | +71 R (+0,045) | +5 R (8/20) | +32 R (18/20) | 100 % | 9/18 |
| Prop: CCI largos en oro y plata | +102 R (+0,156) | −4 R (2/20) | +27 R (20/20) | 100 % | 15/18 |

## Lectura

- **Las estrategias de tendencia de cripto no se trasladan al forex.** En entrenamiento ganan muy poco (+0,02 a +0,03 R
  por operación) y en los dos últimos años pierden. Lo mismo pasó con índices, materias primas y acciones (7-oct): la
  ventaja de tendencia es propia de las criptos.
- **Las estrategias de estilo prop firm no tienen ventaja con parámetros comunes.** Se validaron en agosto
  eligiendo par y parámetros con todo el histórico.
  - **Asian Range pierde claramente en todos los tramos**, en 14 de los 18 años.
  - Momentum, ADX y pullback quedan en tablas o negativas.
- **Lo único con algo de vida son las de metales** (Keltner y CCI de largos en oro y plata). Son positivas en test y le
  ganan al azar (18-20/20), con toda la rejilla positiva. Pero la validación es plana o negativa (2-8/20) y el test
  coincide con la gran subida del oro de 2025-26. La CCI de largos es positiva en 15 de 18 años de entrenamiento: es la
  más interesante, aunque solo son 2 instrumentos y no pasa el listón.

## Repetición con los últimos 10 años (desde 2016)

Se repitió con datos desde 2016 (`FX_DESDE=2016-01-01`, carpetas `estrategias/forex/*_desde2016`).
**El veredicto no cambia: ninguna pasa.** Validación y test son los mismos tramos, y ahí es donde fallan. Con menos
entrenamiento, varias salen peor incluso en el pasado:

| Estrategia | Entrenamiento 2016-2024 | Validación (gana al azar) | Test (gana al azar) |
|---|---|---|---|
| Keltner 4H | +16 R | −30 R (1/20) | −33 R (1/20) |
| Ichimoku 4H | −22 R | +1 R (13/20) | −10 R (8/20) |
| Keltner 1H | +120 R | −21 R (10/20) | −32 R (8/20) |
| MomST + EMA200 | −72 R | −51 R (0/20) | −17 R (4/20) |
| Donchian D1 + EMA50 | −20 R | −26 R (0/20) | −14 R (0/20) |
| Prop: Momentum ROC | +108 R | −5 R (9/20) | +0 R (12/20) |
| Prop: Pullback | −71 R | −5 R (2/20) | −15 R (2/20) |
| Prop: Ruptura ADX | +54 R | −16 R (3/20) | −16 R (1/20) |
| Prop: Asian Range | −647 R | −45 R (16/20) | −162 R (0/20) |
| Prop: Keltner oro/plata | +47 R | +6 R (5/20) | +33 R (19/20) |
| Prop: CCI largos oro/plata | +50 R | −3 R (6/20) | +28 R (19/20) |
