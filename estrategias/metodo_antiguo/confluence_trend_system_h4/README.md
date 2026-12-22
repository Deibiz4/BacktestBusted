> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_1h/confluencia](../../bateria_1h/confluencia/).

# Confluence Trend System (H4) — Estrategia nueva propuesta por el autor

## Origen
Reto planteado por el autor tras el barrido de 101 estrategias: construir una estrategia NUEVA usando
lo aprendido en todo el portafolio, rentable en al menos 5 activos, con configuraciones honestas
seleccionadas SOLO con datos In-Sample (evitando el sesgo de mirar el OOS al elegir parámetros que se
encontró y documentó en `analisis/metodo_antiguo/RETEST_HONESTO_ASIAN_2026_08.md` para Asian Range Breakout).

## Lógica: combina los 3 componentes que mejor rindieron del barrido de 101 estrategias
1. **Sesgo de tendencia D1** (EMA50 vs EMA200, día previo cerrado) — de `#94 Multi-TF Bias` (5/35 validadas).
2. **Régimen de tendencia H4 vía Ichimoku** (precio sobre/bajo la nube + Tenkan/Kijun alineados) — de
   `#83 Ichimoku Trend`, la mejor familia individual del barrido (9/35 validadas).
3. **Timing de entrada: pullback a EMA20** — de `#82 EMA Crossover Clásico` (4/35 validadas).

Solo se opera cuando los TRES factores coinciden en la misma dirección: sesgo D1 alcista + precio H4 sobre
la nube con Tenkan>Kijun + pullback a EMA20 con reentrada → LONG (simétrico para SHORT).

## Metodología de selección (honesta, sin sesgo de OOS)
Grid pequeño por moneda (4×6×4 = 96 combinaciones: SL∈[1.5, 2.0, 2.5, 3.0], TP∈[1.2, 1.5, 1.8, 2.0, 2.5, 3.0], timeout∈[15, 20, 25, 30] barras H4).
La combinación ganadora se elige **exclusivamente por su Score IS** (`Calmar_IS · √N_IS · (WR_IS/38)² · penalización_streak`,
igual fórmula que el resto del repo), exigiendo además **WR_IS >= 55%** como filtro de elegibilidad (para
sesgar la búsqueda hacia configuraciones de alto win rate, pedido explícito del autor: WR > 60%) — el OOS
nunca interviene en la elección, solo se usa después para validar en ciego. Además, el propio Risk Filter
v2.1 se endureció exigiendo **OOS WR >= 60%** (en vez del 38% estándar del resto del repo) para que
"validada" signifique de verdad WR>60% real en la ventana ciega. Split IS/OOS: últimos 365 días.

## Resultado (Risk Filter v2.1 Double Gate + WR>60% exigido)
**Pares Validados: `5/34`** — todos con WR OOS > 60% real:

| Moneda | OOS WR | OOS PF | OOS Calmar |
|---|---|---|---|
| THETA | 78.7% | 2.27 | 7.71 |
| DOT | 74.1% | 1.78 | 4.24 |
| SUI | 67.7% | 1.42 | 1.52 |
| ADA | 66.7% | 1.59 | 3.50 |
| POL | 61.2% | 1.50 | 2.24 |

Comparación honesta con el mejor resultado previo para las mismas monedas en el resto del portafolio de
101 estrategias auditadas: **ADA, SUI y DOT son victorias nuevas** (ninguna estrategia individual anterior
las había validado con buen margen). THETA y POL ya estaban validadas en Ichimoku (#83) y/o EMA Crossover
(#82) — ahí el PF/Calmar bruto era algo mejor (menos exigencia de WR), pero esta versión iguala su solidez
y además garantiza el WR>60% pedido explícitamente, algo que ninguna versión anterior cumplía para esas
monedas.

---

## Tabla de Resultados Detallada

| Moneda | Estado | Direccion | Config | SL Multiplier | TP Multiplier | Timeout | IS Trades | IS WR (%) | IS PF | IS PnL (R) | IS MaxDD (R) | IS MaxStreak | IS Calmar | OOS Trades | OOS WR (%) | OOS PF | OOS PnL(R) | OOS MaxDD(R) | OOS MaxStreak | OOS Calmar | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BTC | DESCARTADA (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.5 tp=1.5 | 2.5 | 1.5 | 30 barras H4 | 287 | 65.16 | 1.17 | 15.59 | 8.28 | 4 | 1.88 | 53 | 56.6 | 0.78 | -4.95 | 9.08 | 4 | -0.54 | FALLO (MaxDD > 8R) |
| ETH | DESCARTADA (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.0 tp=1.8 | 2.0 | 1.8 | 20 barras H4 | 277 | 55.23 | 1.18 | 19.94 | 11.16 | 5 | 1.79 | 51 | 47.06 | 0.78 | -5.5 | 8.48 | 5 | -0.65 | FALLO (MaxDD > 8R) |
| SOL | BREAKEVEN / EN OBSERVACION (Calmar < 1.5) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=3.0 tp=1.2 | 3.0 | 1.2 | 25 barras H4 | 289 | 73.01 | 1.31 | 19.85 | 4.54 | 4 | 4.37 | 52 | 63.46 | 0.79 | -3.42 | 5.07 | 3 | -0.67 | BREAKEVEN (Calmar Bajo) |
| BNB | BREAKEVEN / EN OBSERVACION (Calmar < 1.5) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.5 tp=1.5 | 2.5 | 1.5 | 25 barras H4 | 291 | 68.04 | 1.44 | 34.94 | 4.56 | 3 | 7.66 | 53 | 60.38 | 1.13 | 2.14 | 6.5 | 4 | 0.33 | BREAKEVEN (Calmar Bajo) |
| XRP | BREAKEVEN / EN OBSERVACION (Calmar < 1.5) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=3.0 tp=1.2 | 3.0 | 1.2 | 20 barras H4 | 267 | 68.54 | 1.12 | 7.69 | 6.58 | 5 | 1.17 | 78 | 74.36 | 1.2 | 3.69 | 4.9 | 3 | 0.75 | BREAKEVEN (Calmar Bajo) |
| DOGE | BREAKEVEN / EN OBSERVACION (Calmar < 1.5) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=3.0 tp=1.8 | 3.0 | 1.8 | 20 barras H4 | 217 | 56.22 | 1.1 | 6.09 | 7.42 | 4 | 0.82 | 61 | 62.3 | 1.11 | 1.91 | 3.54 | 3 | 0.54 | BREAKEVEN (Calmar Bajo) |
| ADA | VALIDADA (Robusta — Risk Filter v2.1, seleccion IS-only) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.0 tp=1.5 | 2.0 | 1.5 | 25 barras H4 | 295 | 57.63 | 1.12 | 12.71 | 8.18 | 4 | 1.55 | 63 | 66.67 | 1.59 | 11.37 | 3.25 | 3 | 3.5 | PASADO (Robusta) |
| AVAX | BREAKEVEN / EN OBSERVACION (Calmar < 1.5) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.0 tp=1.2 | 2.0 | 1.2 | 30 barras H4 | 249 | 69.48 | 1.41 | 30.0 | 4.6 | 4 | 6.52 | 71 | 64.79 | 1.14 | 3.43 | 4.6 | 4 | 0.74 | BREAKEVEN (Calmar Bajo) |
| LINK | DESCARTADA (Win Rate Bajo < 60%) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=3.0 tp=1.8 | 3.0 | 1.8 | 25 barras H4 | 246 | 60.98 | 1.15 | 11.07 | 8.27 | 7 | 1.34 | 45 | 53.33 | 0.84 | -2.58 | 5.0 | 6 | -0.52 | FALLO (WR < 60%) |
| SUI | VALIDADA (Robusta — Risk Filter v2.1, seleccion IS-only) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=3.0 tp=1.8 | 3.0 | 1.8 | 30 barras H4 | 98 | 63.27 | 1.16 | 4.73 | 6.63 | 3 | 0.71 | 62 | 67.74 | 1.42 | 7.05 | 4.63 | 4 | 1.52 | PASADO (Robusta) |
| DOT | VALIDADA (Robusta — Risk Filter v2.1, seleccion IS-only) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=3.0 tp=1.2 | 3.0 | 1.2 | 15 barras H4 | 279 | 68.1 | 1.28 | 15.82 | 7.44 | 3 | 2.13 | 81 | 74.07 | 1.78 | 10.03 | 2.37 | 4 | 4.24 | PASADO (Robusta) |
| NEAR | BREAKEVEN / EN OBSERVACION (Calmar < 1.5) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.5 tp=1.2 | 2.5 | 1.2 | 30 barras H4 | 223 | 68.16 | 1.1 | 6.53 | 5.26 | 4 | 1.24 | 58 | 68.97 | 1.11 | 1.94 | 4.87 | 3 | 0.4 | BREAKEVEN (Calmar Bajo) |
| APT | DESCARTADA (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.0 tp=1.2 | 2.0 | 1.2 | 30 barras H4 | 136 | 68.38 | 1.32 | 13.03 | 5.28 | 4 | 2.47 | 73 | 58.9 | 0.86 | -4.07 | 8.86 | 2 | -0.46 | FALLO (MaxDD > 8R) |
| LTC | DESCARTADA (IS Deficitario) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=3.0 tp=1.2 | 3.0 | 1.2 | 15 barras H4 | 320 | 65.0 | 1.04 | 3.27 | 9.26 | 4 | 0.35 | 67 | 68.66 | 1.21 | 3.15 | 3.99 | 3 | 0.79 | FALLO (IS Deficitario) |
| UNI | DESCARTADA (IS Deficitario) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=1.5 tp=1.2 | 1.5 | 1.2 | 30 barras H4 | 276 | 55.8 | 1.01 | 0.89 | 13.23 | 4 | 0.07 | 84 | 55.95 | 1.02 | 0.6 | 7.4 | 5 | 0.08 | FALLO (IS Deficitario) |
| TAO | DESCARTADA (Win Rate Bajo < 60%) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.5 tp=2.5 | 2.5 | 2.5 | 25 barras H4 | 47 | 61.7 | 1.51 | 8.57 | 3.19 | 3 | 2.69 | 46 | 50.0 | 1.05 | 0.87 | 5.06 | 4 | 0.17 | FALLO (WR < 60%) |
| RENDER | DESCARTADA (Racha de Perdidas > 6) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=3.0 tp=2.5 | 3.0 | 2.5 | 25 barras H4 | 35 | 57.14 | 1.08 | 1.08 | 2.62 | 2 | 0.41 | 62 | 58.06 | 1.37 | 6.98 | 7.41 | 7 | 0.94 | FALLO (MaxStreak > 6) |
| FIL | DESCARTADA (Racha de Perdidas > 6) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=3.0 tp=2.0 | 3.0 | 2.0 | 25 barras H4 | 184 | 62.5 | 1.29 | 15.29 | 6.7 | 4 | 2.28 | 51 | 50.98 | 0.73 | -5.32 | 7.38 | 8 | -0.72 | FALLO (MaxStreak > 6) |
| ATOM | DESCARTADA (IS Deficitario) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.5 tp=1.8 | 2.5 | 1.8 | 30 barras H4 | 218 | 57.34 | 1.04 | 3.56 | 6.95 | 4 | 0.51 | 56 | 64.29 | 1.31 | 5.85 | 2.68 | 2 | 2.18 | FALLO (IS Deficitario) |
| HBAR | DESCARTADA (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.5 tp=1.5 | 2.5 | 1.5 | 15 barras H4 | 295 | 60.0 | 1.21 | 16.46 | 5.14 | 4 | 3.2 | 61 | 55.74 | 0.74 | -6.42 | 8.55 | 6 | -0.75 | FALLO (MaxDD > 8R) |
| ARB | DESCARTADA (Win Rate Bajo < 60%) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=1.5 tp=1.2 | 1.5 | 1.2 | 20 barras H4 | 137 | 56.2 | 1.06 | 3.67 | 8.5 | 5 | 0.43 | 81 | 54.32 | 0.92 | -3.1 | 7.6 | 6 | -0.41 | FALLO (WR < 60%) |
| OP | BREAKEVEN / EN OBSERVACION (Calmar < 1.5) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.5 tp=1.2 | 2.5 | 1.2 | 20 barras H4 | 164 | 67.68 | 1.15 | 6.93 | 3.93 | 4 | 1.76 | 77 | 68.83 | 1.13 | 2.85 | 3.12 | 2 | 0.91 | BREAKEVEN (Calmar Bajo) |
| INJ | BREAKEVEN / EN OBSERVACION (Calmar < 1.5) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=3.0 tp=1.2 | 3.0 | 1.2 | 15 barras H4 | 254 | 64.57 | 1.06 | 3.57 | 8.29 | 5 | 0.43 | 70 | 70.0 | 1.15 | 2.39 | 2.2 | 2 | 1.09 | BREAKEVEN (Calmar Bajo) |
| AAVE | BREAKEVEN / EN OBSERVACION (Calmar < 1.5) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.5 tp=1.5 | 2.5 | 1.5 | 15 barras H4 | 239 | 60.67 | 1.18 | 12.09 | 9.13 | 4 | 1.32 | 65 | 61.54 | 1.17 | 3.33 | 4.14 | 3 | 0.81 | BREAKEVEN (Calmar Bajo) |
| SAND | BREAKEVEN / EN OBSERVACION (Calmar < 1.5) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.5 tp=1.8 | 2.5 | 1.8 | 30 barras H4 | 205 | 61.95 | 1.22 | 15.49 | 6.03 | 4 | 2.57 | 58 | 62.07 | 1.17 | 3.55 | 6.4 | 3 | 0.56 | BREAKEVEN (Calmar Bajo) |
| MANA | BREAKEVEN / EN OBSERVACION (Calmar < 1.5) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.5 tp=1.5 | 2.5 | 1.5 | 20 barras H4 | 238 | 63.87 | 1.3 | 19.95 | 4.67 | 4 | 4.27 | 66 | 65.15 | 1.19 | 3.69 | 4.88 | 4 | 0.76 | BREAKEVEN (Calmar Bajo) |
| THETA | VALIDADA (Robusta — Risk Filter v2.1, seleccion IS-only) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.5 tp=1.2 | 2.5 | 1.2 | 20 barras H4 | 334 | 70.96 | 1.41 | 32.25 | 6.97 | 4 | 4.62 | 75 | 78.67 | 2.27 | 15.43 | 2.0 | 2 | 7.71 | PASADO (Robusta) |
| DYDX | BREAKEVEN / EN OBSERVACION (Calmar < 1.5) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.5 tp=1.2 | 2.5 | 1.2 | 15 barras H4 | 194 | 65.98 | 1.17 | 8.59 | 4.27 | 3 | 2.01 | 74 | 68.92 | 1.09 | 1.83 | 6.47 | 4 | 0.28 | BREAKEVEN (Calmar Bajo) |
| SNX | BREAKEVEN / EN OBSERVACION (Calmar < 1.5) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=3.0 tp=1.5 | 3.0 | 1.5 | 20 barras H4 | 262 | 64.5 | 1.18 | 12.33 | 7.09 | 5 | 1.74 | 59 | 62.71 | 1.02 | 0.39 | 5.47 | 5 | 0.07 | BREAKEVEN (Calmar Bajo) |
| ALGO | DESCARTADA (Win Rate Bajo < 60%) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=3.0 tp=1.2 | 3.0 | 1.2 | 15 barras H4 | 288 | 64.58 | 1.18 | 10.83 | 6.49 | 5 | 1.67 | 59 | 55.93 | 0.72 | -4.92 | 6.9 | 3 | -0.71 | FALLO (WR < 60%) |
| STX | DESCARTADA (IS Deficitario) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=3.0 tp=2.0 | 3.0 | 2.0 | 30 barras H4 | 234 | 56.41 | 1.0 | 0.3 | 18.88 | 7 | 0.02 | 58 | 62.07 | 1.14 | 2.86 | 7.8 | 6 | 0.37 | FALLO (IS Deficitario) |
| BCH | DESCARTADA (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.5 tp=1.5 | 2.5 | 1.5 | 30 barras H4 | 260 | 66.54 | 1.4 | 28.14 | 3.99 | 4 | 7.06 | 67 | 50.75 | 0.63 | -11.74 | 17.31 | 6 | -0.68 | FALLO (MaxDD > 8R) |
| POL | VALIDADA (Robusta — Risk Filter v2.1, seleccion IS-only) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.0 tp=2.0 | 2.0 | 2.0 | 30 barras H4 | 39 | 64.1 | 1.8 | 10.49 | 3.0 | 3 | 3.5 | 49 | 61.22 | 1.5 | 8.98 | 4.0 | 4 | 2.24 | PASADO (Robusta) |
| RUNE | DESCARTADA (Win Rate Bajo < 60%) | Ambos (Longs + Shorts) | D1 bias + H4 Ichimoku + pullback EMA20, sl=2.5 tp=1.8 | 2.5 | 1.8 | 30 barras H4 | 207 | 60.39 | 1.16 | 12.36 | 7.22 | 4 | 1.71 | 57 | 57.89 | 1.12 | 2.47 | 7.35 | 5 | 0.34 | FALLO (WR < 60%) |
