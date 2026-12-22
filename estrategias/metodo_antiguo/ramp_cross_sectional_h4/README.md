> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# RAMP — Risk-Adjusted Momentum Percentile (Cross-Sectional, H4)

## ⚠️ v5 (2026-08-29): re-validación LIMPIA — v4 estaba sobreajustada, PF real ≈ 1.28-1.34

**v4 eligió su variante ganadora maximizando el Calmar de los últimos 365 días y luego presentó
ESE MISMO tramo como su "OOS"** (`build_ramp_v4_deep_search.py`, línea 302). Mismo error de
look-ahead que Asian Range. Re-validación correcta en `build_ramp_v5_clean_validation.py`: las
mismas 65 variantes, pero eligiendo **solo con el tramo IS** (2020 → ago-2025) y reportando el
OOS (ago-2025 → ago-2026) sin volver a tocar la elección.

| Variante | IS PF | IS Calmar | **OOS PF** | **OOS Calmar** | OOS p |
|---|---|---|---|---|---|
| Ganadora eligiendo por IS: **BOS pivot=8 win=5 (filter)** | 1.165 | 2.95 | **1.284** | 2.43 | 0.0143 |
| La que eligió v4: BOS pivot=8 win=15 (boost) | 1.140 | 2.58 | 1.407 | 5.81 | 0.0003 |
| **BASELINE, sin ninguna confirmación** | 1.114 | 1.87 | **1.340** | 4.03 | 0.0021 |

Tres conclusiones, ninguna cómoda:

1. **El PF de 1.42 de v4 no es real.** Eligiendo honestamente, lo que se obtiene en OOS es
   **PF 1.28**. El 1.42 era el premio por haber elegido mirando ese mismo tramo.
2. **La confirmación extra (BOS/velas/liquidez) no aporta nada estable.** El BASELINE sin
   ninguna confirmación da OOS PF 1.34 — *mejor* que la variante que gana en IS (1.284). Las
   65 variantes de v4 fueron, en el fondo, ruido: la correlación IS→OOS entre variantes es
   moderada-baja (Calmar Spearman 0.56, PF 0.41).
3. **Por parsimonia, la versión defendible es el BASELINE**: RAMP puro (percentil cruzado +
   régimen BTC + cap de concurrencia), sin capas de confirmación. Menos parámetros = menos
   superficie de sobreajuste, y rinde igual o mejor.

**Expectativa realista de RAMP: PF ≈ 1.28-1.34**, no 1.42. Sigue teniendo edge estadísticamente
significativo (p=0.002-0.014), pero modesto. Todo lo escrito debajo de esta sección sobre v4
("mejora en TODAS las métricas", Calmar 5.94) hay que leerlo sabiendo que esas cifras salen de
la ventana en la que se eligieron los parámetros.

Resultados completos de las 65 variantes con split IS/OOS honesto: `v5_clean_validation_results.csv`.

## v4b (2026-08-29): sensibilidad de la regla de SALIDA -- timeout y trailing stop (11 variantes probadas)
El autor preguntó si se había probado la v4 con timeout más largo/corto, sin timeout, o con
trailing stop -- no se había hecho: toda la búsqueda anterior (65 variantes) fue solo sobre la
CONFIRMACIÓN de entrada, con el timeout de 20 barras H4 fijo desde el principio, sin cuestionarlo.
Script: `build_ramp_v4_exit_sensitivity.py`, misma base (régimen EMA200 D1, BOS pivot=8/win=15 boost).

| Timeout (barras H4) | N | WR | PF | Calmar | MaxDD(R) |
|---|---|---|---|---|---|
| 10 | 792 | 51.6% | 1.34 | 5.49 | 16.3 |
| 15 | 611 | 50.9% | 1.29 | 3.65 | 19.6 |
| **20 (actual)** | **527** | **51.2%** | **1.42** | **5.94** | **15.6** |
| 30 | 443 | 48.5% | 1.35 | 3.66 | 19.9 |
| 40 | 399 | 47.1% | 1.29 | 3.11 | 18.3 |
| 60 | 362 | 49.2% | 1.38 | 2.82 | 24.0 |
| Sin timeout (tope 200 barras) | 280 | 45.4% | 1.24 | 1.54 | 24.0 |

Nota: "sin timeout" deja de ser estadísticamente significativo (p=0.076, por encima de 0.05).

**El timeout de 20 barras (80h) sigue siendo el mejor de los probados**, y no es un pico aislado:
10 barras también funciona razonablemente bien (Calmar 5.49). Sí hay una caída no-monótona en 15 y
30 (peor que sus vecinos 10/20 y 20/40 respectivamente) — probablemente ruido de muestra más que
señal real, pero es la honestidad que toca declarar: no es una curva perfectamente suave. **Quitar
el timeout del todo empeora claramente todo** (Calmar 1.54, deja de ser significativo, p=0.076) —
confirma que el timeout no es cosmético, cumple una función real (corta operaciones que se quedan
sin dirección antes de que floten hacia pérdida).

**Trailing stop (chandelier ATR, sin timeout): empeora sistemáticamente, en todos los multiplicadores
probados.** Con el trail más ajustado (1.5xATR) el sistema pierde dinero (Calmar -0.93, PF 0.67) —
saca de las operaciones ganadoras antes de que floten hacia el TP real (3xATR), reemplazando salidas
buenas por salidas mediocres. Con 2.5xATR mejora pero sigue sin batir al timeout fijo (Calmar 1.86
vs 5.94). **Breakeven a +1R (con el timeout de 20 conservado) también empeora** (PF 1.38 vs 1.42,
Calmar 4.42 vs 5.94) — proteger el breakeven corta de raíz operaciones que habrían retrocedido y
luego sí llegado al TP real. Conclusión: en este sistema, dejar correr hasta SL/TP/timeout fijo (sin
tocar el stop en el camino) es mejor que cualquier forma de gestión dinámica probada. Detalle completo
en `v4_exit_sensitivity_results.csv`.

## v4 (2026-08-29): búsqueda profunda -- patrones de velas, estructura de mercado y liquidez (65 variantes probadas)
El autor señaló, con razón, que la primera pasada de confirmaciones extra (v3) probó cada idea UNA
sola vez con UN solo parámetro y se quedó con lo primero que "casi se ajustaba" — lo contrario de
probarlo todo. Esta es la búsqueda seria: **65 variantes** sobre la base ya validada de v2 (régimen
BTC + cap=3), organizadas en 3 familias con rango de parámetros real, cada una probada en dos modos:

- **Modo filtro (AND estricto):** solo abre si la confirmación está presente. Descarta señales.
- **Modo desempate (boost de prioridad):** cuando hay más señales válidas que hueco en el cap de
  concurrencia, prioriza las que tienen la confirmación -- pero NO descarta las que no la tienen.

| Familia | Rango probado | Combinaciones |
|---|---|---|
| A) Patrones de velas | Engulfing, Pin Bar/Martillo, combinado | 3 × 2 modos = 6 |
| B) Estructura de mercado (BOS) | pivot_len∈{3,5,8} × ventana∈{5,10,15} barras | 9 × 2 modos = 18 |
| C) Barrido de liquidez | lookback∈{5,10,15,20} × ventana∈{2,3,5,8,10} barras | 20 × 2 modos = 40 |

Resultado completo de las 65 variantes (incluidas las que fallan) en `v4_deep_search_results.csv`.

**Patrón encontrado, consistente en las 65 pruebas:** el modo filtro empeora casi siempre (Calmar
medio 1.72 frente al 4.19 del baseline); el modo desempate mejora de forma consistente (Calmar medio
4.08, y varias variantes superan al baseline en TODAS las métricas a la vez). Tiene sentido con el
diseño: RAMP ya selecciona los extremos de todo el universo, así que exigir una confirmación ADEMÁS
descarta señales genuinas; usarla solo para decidir el ORDEN de apertura cuando hay más candidatas que
hueco no pierde señal, solo mejora la calidad de qué se prioriza en los días con muchas señales a la vez.

**Mejor variante (no es un pico aislado -- las vecinas con el mismo pivot_len puntúan igual de bien,
señal de robustez, no de sobreajuste a un parámetro suelto): Estructura de mercado (BOS), pivot_len=8,
ventana=15 barras, modo desempate.**

| | v2 (baseline) | **v4 (BOS boost, pivot=8, win=15)** |
|---|---|---|
| N OOS | 518 | 527 |
| Win Rate | 49.6% | **51.2%** |
| Profit Factor | 1.36 | **1.42** |
| Calmar | 4.19 | **5.94** |
| MaxDD (R) | 19.1R | **15.6R** |
| t-stat / p-valor | 3.21 / 0.0013 | **3.70 / 0.0002** |
| Retorno cartera a 1%/trade | +115.6% / 17.6% DD | **+145.0% / 14.6% DD** |

Mejora en TODAS las métricas simultáneamente, no solo en el drawdown.

**Honestidad sobre el riesgo de esta búsqueda:** probé 65 configuraciones y me quedé con la mejor —
eso conlleva cierto riesgo de comparaciones múltiples (parecido, a menor escala, al problema real que
encontramos en Asian Range). Lo que mitiga la preocupación aquí: (1) el efecto es consistente en el
modo "boost" across CASI TODAS las 30 combinaciones de BOS y sweep probadas (no es que solo 1 de 65
funcione, es que la familia entera de "desempate por estructura/liquidez" funciona mejor que el
filtro estricto), y (2) los parámetros vecinos a la ganadora (pivot=8 con ventana=5 o =10) puntúan
igual de bien (Calmar 5.43 y 5.49), no hay un colapso brusco al mover el parámetro -- la señal de un
resultado sobreajustado es precisamente lo contrario: un pico aislado rodeado de vecinos que fallan,
que es justo lo que se vio en Asian Range (solo 7 de 2.160 combinaciones pasaban) y NO se ve aquí.

**Lo que NO funcionó (documentado para no repetir la prueba):** confirmación de volumen (>1.2x media
20 barras) empeoró todas las métricas (PF 1.36→1.26, Calmar 4.19→2.17). Ninguna variante en modo
filtro estricto (de las 3 familias) batió al baseline.

## v2 (2026-08-29): régimen BTC + cap de concurrencia -- DD mucho menor, PF y Calmar mejores
El autor pidió menor drawdown y "una estrategia en la que tú mismo pondrías tu capital". Se
investigaron los peores días de la v1 y en TODOS pierden simultáneamente entre 8 y 24 monedas a la
vez (p.ej. 2025-12-02: 15/15 posiciones abiertas ese día, todas perdedoras) -- el problema clásico de
correlación disparada en movimientos de mercado fuertes en cripto. Dos fixes, ambos ya validados en
el resto del repo (no improvisados):
1. **Filtro de régimen BTC D1** (EMA200, igual que el motor de producción del bot): solo LONGs con
   BTC en régimen alcista D1, solo SHORTs con BTC en régimen bajista D1.
2. **Cap de concurrencia de cartera**: máximo 3 posiciones abiertas a la vez en todo el universo,
   priorizando las señales más extremas de percentil cuando hay más candidatas que hueco.

**Resultado (script `build_ramp_v2_regime_concurrency.py`, simulación event-driven sincronizada,
no per-moneda independiente):**

| | v1 (sin filtro) | v2 (régimen BTC + cap=3) |
|---|---|---|
| N OOS | 2.891 | 518 |
| Win Rate | 45.1% | 49.6% |
| Profit Factor | 1.12 | **1.36** |
| Calmar | 3.69 | **4.19** |
| t-stat / p-valor | 2.82 / 0.0048 | 3.21 / **0.0013** |
| Peor día individual | -15.0R | **-6.4R** (capado por el máximo de 3 posiciones) |
| Retorno cartera a 1.0%/trade | +344% / **37.4% DD** | +115.6% / **17.6% DD** |
| Retorno cartera a 0.5%/trade | +120.1% / 20.6% DD | +48.0% / **9.2% DD** |

El cap de concurrencia por sí solo reduce la muestra (menos trades porque se descartan señales
cuando ya hay 3 posiciones abiertas), pero el PF, el Calmar y la significancia estadística
**mejoran**, no solo el drawdown -- las señales descartadas por el cap eran, en promedio, las más
débiles del lote de cada día (al priorizar por extremo de percentil). N=518 en la ventana OOS sigue
siendo una muestra grande para el estándar de este repo (bien por encima de los 20-30 mínimos
habituales) y el p-valor de 0.0013 es incluso más significativo que en v1.

## Origen: reto del autor tras Confluence Trend System v1/v2
El autor pidió algo mejor de verdad: no le valía una estrategia validada con 40-90 trades por
moneda (IC95% del Win Rate de ±10-14 puntos). Pidió diagnosticar por qué fallan las demás, inventar
algo nuevo, y conseguir **muestra suficiente para validar de verdad** — pensando como si fuera capital
propio.

## Diagnóstico: por qué falló el resto del portafolio (101 estrategias + Confluence v1)
1. **Overtrading en H1** (#78, #81, #86, #87, #88, #89, #92, #98...): PF borderline 1.0-1.3 pero
   MaxDD 10-70R — con un edge modesto, operar demasiado seguido acumula varianza más rápido de lo
   que el edge la compensa.
2. **Señal demasiado estricta** (patrones armónicos #93, régimen ER #79): casi no genera trades →
   N insuficiente para confiar en cualquier métrica.
3. **Optimización por moneda** (Confluence v1, Asian Range original): cada moneda con su propia
   grid de parámetros da N individual de 40-90 trades — estadísticamente débil incluso sin haber
   mirado el OOS al elegir (que además fue el bug real de Asian Range).

## Diseño nuevo: indicador inventado + regla FIJA sin optimizar + agregación cross-sectional
**RAMP** (Risk-Adjusted Momentum Percentile) = `ROC(20) / ATR%(20)` de cada moneda — un "Sharpe de
momentum" por barra H4 (retorno reciente normalizado por su propia volatilidad reciente, en vez de
retorno bruto). Cada barra H4, se calcula el **percentil cruzado** de RAMP de cada moneda frente a
**las otras 34 del watchlist simultáneamente** (no frente a su propio historial). Solo se opera
cuando una moneda está en el extremo del universo completo:

- **LONG:** percentil RAMP >= 85 (top 15% de las 35 monedas) + precio > EMA(100) propia.
- **SHORT:** percentil RAMP <= 15 (bottom 15%) + precio < EMA(100) propia.
- SL = 2.0×ATR14, TP = 3.0×ATR14, timeout 20 barras H4 — **parámetros idénticos para las 35 monedas,
  cero optimización por activo**, elimina de raíz el sobreajuste.

Al operar el ranking cruzado en vez de la serie propia de cada moneda, el sistema agrega
(pool) los trades de las 35 monedas en una sola muestra estadística, resolviendo el problema de N
insuficiente sin caer en overtrading por moneda individual (cada una solo opera cuando es un extremo
real del universo).

## Resultado — muestra estadísticamente suficiente (OOS ciego, últimos 365 días)

| | Valor |
|---|---|
| **N trades OOS (pool 35 monedas)** | **2.891** |
| Win Rate | 45.1% |
| Profit Factor | 1.12 |
| PnL total (suma R cronológica) | +166.5 R |
| Media R/trade | 0.058 |
| **t-stat (H0: media=0)** | **2.82** |
| **p-valor (dos colas)** | **0.0048** |
| IC 95% de la media R/trade | [+0.018, +0.098] — **excluye el cero** |

El intervalo de confianza al 95% de la media por operación no cruza cero: con esta muestra, la
probabilidad de que el edge observado sea puro ruido es <0.5%. Es la primera estrategia de esta
sesión con significancia estadística real, no solo "pasa el filtro institucional".

### Economía de cartera (simulación de equity real, 35 posiciones concurrentes)
Arriesgando un % fijo del capital total por operación (no 1R = 100% de una sola posición, sino el
tamaño real que tendría cada trade dentro de una cartera con hasta ~8 operaciones abiertas/día):

| Riesgo/trade | Retorno neto (1 año OOS) | Max Drawdown de equity |
|---|---|---|
| 0.50% | **+120.1%** | **20.6%** |
| 0.75% | +216.0% | 29.4% |
| 1.00% | +344.0% | 37.4% |

*(Nota metodológica: el MaxDD "en R" agregado cronológicamente de las 2.891 operaciones sale a 45.2R,
una cifra que NO es comparable al límite de 8R usado en el resto del repo para sistemas de un solo
activo — ese límite asume una única posición a la vez; aquí hay hasta ~8 posiciones concurrentes de 35
activos, así que el riesgo real de cartera se mide correctamente con % de equity, no con R crudo
sumado. Con 0.5%/trade el MaxDD de equity (20.6%) es razonable para un sistema de este tipo.)*

### Cobertura individual (sin optimizar, misma regla en las 35)
**19 de 35 monedas** muestran individualmente OOS PF>=1.10 con N>=20 usando la MISMA regla fija —
evidencia de que el edge es genuinamente transversal al universo, no un ajuste fino a un puñado de
activos: THETA (PF 1.71), DOGE (1.55), RENDER (1.50), SUI (1.46), XRP (1.42), ARB (1.38), RUNE (1.35),
DYDX (1.34), TAO (1.34), ADA (1.32), BNB (1.30), SAND/SOL/POL (1.26), MANA (1.24), ATOM (1.22),
NEAR (1.20), BTC (1.16), APT (1.13).

## Limitación honesta: Win Rate
El WR (45.1%) queda por debajo del 60% pedido explícitamente en la iteración anterior. Es el
trade-off inherente de este diseño: al normalizar por percentil cruzado con SL/TP fijos (no
optimizados por activo para no reintroducir sobreajuste), el WR converge a un valor moderado típico
de sistemas de momentum de baja frecuencia relativa. Si se quiere WR>60% manteniendo esta muestra
grande, el siguiente paso sería ajustar el ratio TP/SL global (más cercano a 1:1) a costa de menor R
por trade ganador — el mismo trade-off ya observado en Confluence v1.

## Archivos
`scripts/auditoria/build_ramp_cross_sectional.py` (motor completo), `per_coin_results.csv` (desglose
IS/OOS por moneda), `oos_trades_pool.csv` (las 2.891 operaciones OOS individuales, reproducibles).
