# Universal Signal Backtester (LuxAlgo)

> **Veredicto (6-nov-2026): NO PASA.** No trae una señal propia: es un probador. Por defecto usa el cruce de EMA 9/21 y una gestión con tres objetivos.
> - **4H:** el test pierde y solo el 18 % de las variantes gana.
> - **1H:** pierde en todo.
> - **Diario:** se queda cerca. Gana +0,10 R por operación en los tres tramos y gana al azar, pero solo el 64 % de las variantes es positivo en test, y el listón pide el 70 %.

- **Réplica:** `scripts/auditoria/universal_backtester_luxalgo.py`; a partir del código público de TradingView (CC BY-NC-SA 4.0, © LuxAlgo).
- **Datos completos:** `analisis/bateria_2026_10/universal_backtester_luxalgo.json`.

## Qué hace
- **Señal por defecto:** el cruce de EMA 9 y 21, a largo y a corto. Trae también el cruce 12/26 y el de SMA 50/200.
- **Stop a 1,5 ATR(14).** Trae otros dos stops, a 2,5 y 3,5 ATR, pero nunca se usan: el primero salta antes y cierra toda la posición.
- **Tres objetivos, a 1, 2 y 3 ATR.** Cada uno cierra un tercio y el stop no se mueve.
- Lo que queda abierto se cierra con el cruce contrario.
- **Filtro opcional**, apagado por defecto: solo opera si el ATR está por encima de su media de 50 velas.
- **Costes:** el indicador no los cuenta por defecto. Aquí sí: 0,05 % por lado más funding, con cupo de 4 posiciones en 32 monedas.

## Resultado

| Marco | Elegida en entrenamiento | Train R/op | Val R/op (azar) | Test R/op (azar) | Gana al azar (val / test) | Rejilla positiva en test |
|---|---|---|---|---|---|---|
| 4H | 9/21, ambos lados | +0,051 | +0,042 (−0,037) | −0,028 (−0,046) | 20/20 · 15/20 | 18 % |
| 1D | 9/21, ambos lados | +0,096 | +0,096 (−0,055) | +0,105 (−0,050) | 18/20 · 20/20 | 64 % |
| 1H | 50/200, ambos lados, con filtro | +0,015 | +0,077 (−0,065) | −0,038 (−0,089) | 20/20 · 20/20 | 0 % |

## Lo que se ve
- **La gestión por tercios recoge beneficios pronto.** Acierta más que nuestras estrategias de tendencia (40-50 % de operaciones ganadoras), pero cada operación gana poco.
- **En diario, el cruce 9/21 a ambos lados es lo más cercano a pasar:**
  - gana un poco casi todos los años: de 2022 a 2026, entre +8 y +22 R al año;
  - gana al azar.

  No pasa por tres motivos:
  - las variantes de solo largos pierden en el test, que fue un año bajista;
  - el diario era solo información;
  - el margen es fino: +0,10 R por operación, unos 10-20 R al año.
- **Aplicada al SuperTrend AI, la gestión por tercios lo estropea.**
  - En el test da −0,054 R/op, frente a +0,098 con su gestión actual (stop en la línea y salida al girar).
  - El motivo: las estrategias de tendencia ganan con las pocas operaciones que corren mucho, y los objetivos fijos las cortan.
