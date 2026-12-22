# Batería de estrategias inventadas (octubre 2026)

> Reglas fijadas el **07-10-2026, antes de ejecutar nada**. Mismo motor, método y listón de 6 condiciones que las
> baterías anteriores (`scripts/auditoria/bateria/motor.py`). Script: `scripts/auditoria/bateria/estrategias_inventadas.py`.

## Por qué

La idea era buscar algo que **nadie opere**, mezclando indicadores poco usados o inventando ideas nuevas. Son 15
inventos: 6 mezclas de indicadores raros y 9 ideas propias, varias sacadas de anomalías académicas que casi no se operan
en cripto.

**Aviso de pruebas múltiples:** con 15 inventos y sus rejillas, alguno puede pasar por suerte. Por eso las reglas se
fijan ahora, el listón no cambia y cualquier aprobada va a papel 2-3 meses antes de un euro.

## Método

- **Universo:** 32 monedas de la watchlist de Hyperliquid.
- **Tramos:** entrenamiento < 2024-10-02; validación hasta 2025-10-02; test después.
- **Cartera:** 4 posiciones como máximo, una por moneda. Comisiones de 0,05 % por lado y funding.
- **Parámetros:** comunes a todas las monedas y elegidos solo con entrenamiento. Si la rejilla incluye el marco (4H o 1H),
  también se elige con entrenamiento.
- **Control al azar:** las mismas señales en velas al azar (20 sorteos).
- **Listón:**
  1. Mismas reglas para todas las monedas.
  2. Positiva en validación y en test.
  3. Gana al azar en ≥ 16/20 sorteos en los dos tramos.
  4. ≥ 70 % de la rejilla positiva en test.
  5. Positiva en ≥ la mitad de los años de entrenamiento.
  6. Papel antes de dinero real.
- **Stops y objetivos:** en ATR(14) del marco. Si dentro de la vela tocan los dos, cuenta como pérdida.
- **Las de ranking semanal (C):** cada lunes, largo en las 2 primeras y corto en las 2 últimas. Stop SL × ATR diario y
  salida a 7 días.

## A. Mezclas de indicadores poco usados (rejilla con marco 4H y 1H)

| # | Clave | Reglas | Rejilla |
|---|---|---|---|
| 1 | `vortex_laguerre` | Vortex(14): VI+ cruza VI−, con RSI de Laguerre (γ 0,5) > 0,5 → largo. Corto simétrico. | marco × SL/TP 1,5/3 · 2/4 |
| 2 | `aroon_cmf` | Oscilador Aroon(25) cruza +50 con Chaikin Money Flow(20) > 0,05 → largo. Simétrico con −50 y < −0,05. | igual |
| 3 | `mass_kst` | "Bulto de giro" del Mass Index(25) de Dorsey: supera 27 y vuelve bajo 26,5 dentro de 25 velas. Se opera contra la tendencia previa (signo del ROC de 25), si el KST está a favor del giro respecto a su señal. Salida a 24 velas. | igual |
| 4 | `trix_ulcer` | TRIX(15) cruza 0 con el Ulcer Index(14) por debajo de su mediana de 200 velas (mercado sin sustos). | igual |
| 5 | `efi_stc` | Schaff Trend Cycle(10, 23, 50) cruza al alza 25 con Elder Force Index(13) > 0 → largo. Cruza a la baja 75 con EFI < 0 → corto. | igual |
| 6 | `connors_klinger` | Connors RSI < 10 con el oscilador Klinger sobre su señal → largo (caída en un flujo de volumen comprador). Simétrico con > 90. Sale cuando el Connors RSI cruza 70 (30 en cortos). Salida a 24 velas. | marco × SL 1,5 · 2,5 (sin TP) |

Salida a 48 velas, salvo que se indique otra cosa.

## B. Ideas propias

| # | Clave | Marco | Reglas | Rejilla |
|---|---|---|---|---|
| 7 | `entropia_permutacion` | 4H/1H | Entropía de permutación (orden 3, 48 velas) en su percentil ≤ 10 % de 500 velas (mercado "ordenado"), y el cierre rompe el máximo (mínimo) de 20 velas → a favor. Salida a 48 velas. | marco × SL/TP 1,5/3 · 2/4 |
| 8 | `triple_compresion` | 1H | ATR % en el percentil ≤ q de su historia a la vez en 1 h (500 velas), 4 h (500) y diario (250), con solo marcos cerrados. El cierre rompe el máximo (mínimo) de 24 h → a favor. Salida a 48 velas. | q: 0,2 · 0,3 × SL/TP 1,5/3 · 2/4 |
| 9 | `contagio_flujo_btc` | 1H | En la última hora, compras agresoras de BTC > th y BTC sube, mientras la alt sube menos del 30 % de lo que sube BTC → largo en la alt (se espera que alcance). Simétrico. Stop 1,5 ATR, salida a K velas. | th: 0,55 · 0,58 × K: 4 · 12 |
| 10 | `desacople_btc` | 1H | Correlación con BTC de 72 h < 0,3 y residuo de 24 h frente a BTC (ajustado por beta) con z > 2 → a favor del residuo, en la primera vela. Lo contrario de la reversión del residuo, que ya falló. Stop 2 ATR, salida a K. | K: 24 · 48 × TP: sin · 4 ATR |
| 11 | `absorcion_mechas` | 4H | Rango de 20 velas < 4 ATR (lateral) y la suma de (mecha inferior − mecha superior) / ATR de 20 velas > w0 (compras que absorben) → largo al romper el máximo de 20. Simétrico. Salida a 48 velas. | w0: 3 · 5 × SL/TP 1,5/3 · 2/4 |

## C. Rankings semanales con anomalías de laboratorio (velas diarias; cada lunes 2 largos y 2 cortos)

| # | Clave | Puntuación | Sentido | Rejilla |
|---|---|---|---|---|
| 12 | `loteria_max` | Mayor subida diaria de los últimos L días. | Largo en las de MENOR máximo, corto en las de mayor (efecto lotería). | L: 30 · 60 × SL 2,5 · 4 |
| 13 | `asimetria` | Asimetría de los retornos de 1 h de los últimos 7 días. | Largo en la más negativa, corto en la más positiva. | SL 2,5 · 4 |
| 14 | `iliquidez_amihud` | Iliquidez de Amihud (\|retorno\| / volumen en $) de 7 días frente a la de 60. | sentido: +1 (largo en la que más se seca) · −1 | sentido × SL 2,5 · 4 |
| 15 | `momento_asiatico` | Suma de los retornos de 00 a 08 UTC de los últimos 20 días. | Largo en las de mejor sesión asiática, corto en las peores. | SL 2,5 · 4 |

## Resultados (07-10-2026): ninguna de las 15 pasa

| # | Estrategia | Elegida | Validación (R · gana al azar) | Test (R · gana al azar) | Rejilla + test | Años train + |
|---|---|---|---|---|---|---|
| 1 | Vortex + Laguerre | 4H SL1,5/TP3 | +18,9 · 19/20 | −11,4 · 12/20 | 33 % | 6/8 |
| 2 | Aroon + CMF | 4H SL1,5/TP3 | +32,3 · 20/20 | −3,0 · 12/20 | 0 % | 6/8 |
| 3 | Mass Index + KST | 4H SL2/TP4 | +5,2 · 15/20 | −1,8 · 11/20 | 0 % | 4/8 |
| 4 | TRIX + Ulcer | 4H SL2/TP4 | +61,4 · 20/20 | −29,6 · 5/20 | 0 % | 7/8 |
| 5 | STC + Elder Force | 4H SL1,5/TP3 | +40,1 · 20/20 | −45,9 · 5/20 | 0 % | 7/8 |
| 6 | Connors RSI + Klinger | 1H SL2,5 | −0,1 · 19/20 | −10,5 · 20/20 | 33 % | 2/5 |
| 7 | Entropía de permutación | 4H SL2/TP4 | +50,3 · 20/20 | −13,4 · 6/20 | 0 % | 7/8 |
| 8 | Triple compresión | 1H q=0,2 SL2/TP4 | +54,3 · 20/20 | −54,2 · 2/20 | 0 % | 3/5 |
| 9 | Contagio flujo BTC | 1H th=0,58 K=12 | −50,6 · 16/20 | −155,8 · 1/20 | 0 % | 3/5 |
| 10 | Desacople de BTC | 1H K=24 | +9,0 · 17/20 | −12,1 · 3/20 | 0 % | 3/5 |
| 11 | Absorción por mechas | 4H w0=3 | −8,0 · 3/20 | −0,6 · 16/20 | 67 % | 5/8 |
| 12 | Lotería (MAX) | 1D L=60 SL4 | +15,3 · 15/20 | −3,3 · 8/20 | 0 % | 3/6 |
| 13 | Asimetría | 1D SL2,5 | +22,4 · 20/20 | +1,4 · 12/20 | 0 % | 2/5 |
| 14 | Iliquidez de Amihud | 1D compra la que se seca | −4,2 · 7/20 | −3,4 · 3/20 | 67 % | 5/6 |
| 15 | Momentum asiático | 1D SL4 | −4,4 · 1/20 | +4,5 · 19/20 | 100 % | 2/5 |

### Lectura

- **El patrón que se repite:** 8 de las 15 ganan en entrenamiento y en validación, a menudo 20/20 frente al azar, y se
  hunden en el test (oct-2025 en adelante). Los inventos de tendencia (TRIX, STC, entropía, triple compresión) son
  versiones más ruidosas de la ruptura que ya hacen Keltner e Ichimoku, que sí aguantan el último año.
- **Lo más cercano:** la asimetría (validación +22 R 20/20, test +1,4 R 12/20). Pocas operaciones y nada robusto.
- **Las ideas de flujo y relación con BTC** (contagio, desacople) no tienen ventaja con costes.
- **Las anomalías académicas en ranking semanal** (lotería, asimetría, Amihud, sesión asiática) apenas mueven unos pocos
  R en 6 años y alternan entre validación y test. Con 32 monedas y 4 posiciones no hay ventaja estable.
