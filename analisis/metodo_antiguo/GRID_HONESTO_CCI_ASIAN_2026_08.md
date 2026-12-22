# GRID SEARCH HONESTO POR MONEDA — CCI + EMA Momentum 4H y Asian Range Breakout 1H
**Fecha:** 2026-08-27

**Objetivo:** los parámetros actuales de cada moneda en `bot_config.json` se optimizaron con un proceso previo que casi seguro no aplicaba de forma consistente el ATR RMA/Wilder (bug de fidelidad Pine ya corregido en `scratch/lab_pine_entry_honest_retest.py`) ni, sobre todo, los cooldowns 12h/24h y el filtro de régimen BTC (exclusivos del bot, ningún backtest de TradingView los simula). Este informe corre un grid search por moneda, con el motor honesto **corregido**, para ver si existen combinaciones mejores que las actuales y si las monedas hoy "VALIDADA" siguen siendo las mejores opciones.

**Universo:** las 35 monedas de `estrategias/watchlist_maestro.json` (no solo las ya VALIDADA). Todas tenían histórico 4h y 1h cacheado en `scratch/data_4h` / `scratch/data_1h`.

**Motor:** `scratch/lab_pine_entry_honest_retest.py` (RMA/Wilder ATR en CCI, rango de sesión-calendario en Asian, cooldown 12h tras TRAIL_SL-equivalente / 24h tras SL, filtro de régimen BTC EMA200 D1 para LONGs, comisiones 0.08%/lado, **sin trailing** — variante Pine nativa SL/TP fijo).

## Tamaño del grid y tiempo real

| Familia | Parámetros barridos | Combos/moneda | Combos totales (35 monedas) | Tiempo real |
|---|---|---|---|---|
| CCI + EMA Momentum 4H | `cci_length`∈{14,20,30,40}, `cci_threshold`∈{100,125,150,175}, `ema_period`∈{0,50,100,200}, `sl_mult`∈{1.5,2.0,2.5,3.0}, `tp_mult`∈{2.0,2.5,3.0,3.5,4.0}, dirección∈{Long,Short,Ambos} | 3.840 | 134.400 | 916.7 s |
| Asian Range 1H | ventana asiática∈{(22-2),(0-6),(0-8)}, ventana entrada∈{(7-20),(8-18),(8-20),(7-18)}, `tp_mult`∈{2.0,2.5,3.0,3.5,4.0}, `ema_period`∈{0,50,100,200}, dirección∈{Long,Short,Ambos} | 720 | 25.200 | 342.1 s |
| **Total** | | | **159.600 combos** | **1.260,5 s (~21 min)**, paralelizado con `multiprocessing.Pool(8)` sobre 10 CPUs disponibles |

**Recortes de alcance por tiempo:**
- **Squeeze Momentum 4H NO se corrió** (era opcional en el encargo "si da tiempo"). El grid de CCI+Asian ya representa 159.600 simulaciones bar-a-bar; añadir Squeeze con un grid comparable habría añadido ~15-20 min adicionales, y el hallazgo metodológico de abajo (ver "Problema encontrado y corregido") hizo prioritario invertir el tiempo en corregir y re-analizar en vez de expandir el barrido a una tercera familia.
- `asia_start_utc`/`asia_end_utc` se limitaron a las 3 ventanas ya usadas en producción (no se exploraron desplazamientos arbitrarios de sesión).

## ⚠️ Problema metodológico encontrado y corregido (importante)

La primera pasada de este análisis seleccionaba, por moneda, la combinación con mejor "score" calculado **directamente sobre las métricas OOS** (los últimos 365 días). Eso dio resultados que parecían espectaculares — 34/35 monedas "robustas" en CCI y 28/35 en Asian, con PF OOS de 2-7 — pero es **sobreajuste al propio holdout**: al elegir la mejor de 3.840 combinaciones mirando su propio desempeño en la ventana ciega, la ventana deja de ser ciega. No es una prueba OOS válida.

**Corrección aplicada:** la selección de la combinación ganadora por moneda se rehizo usando **solo métricas IS** (histórico previo a los últimos 365 días; filtro `N_IS≥30` y `PF_IS≥1.10`, score `PF_IS·√N_IS`), igual que el protocolo real del repo (`SKILL.md`: "optimización sobre IS, validado en OOS 365 días"). El desempeño OOS reportado abajo es entonces una prueba ciega genuina de la combinación elegida — no algo que se optimizó directamente. Todos los números de este informe usan la selección corregida. Los CSV crudos (`scratch/grid_honest_cci_raw.csv`, `scratch/grid_honest_asian_raw.csv`) conservan las métricas IS y OOS de **todas** las 159.600 combinaciones para poder auditar ambas versiones a mano.

**Limitación reconocida:** el score de selección IS usado (`PF_IS·√N_IS`) es más simple que la fórmula completa del repo (`Calmar·√N·(WR/38)²·penalización_streak`), porque el grid crudo no guardó MaxDD/streak/Calmar de la ventana IS (solo N, PF, R, WR) — guardar esas 4 métricas adicionales por combinación habría sido trivial de calcular pero el grid ya estaba corrido cuando se detectó el problema, y re-correr las 159.600 simulaciones solo para añadir esas columnas no era proporcional al tiempo disponible. Esto significa que la selección honesta pudo preferir combos más "ruidosos" (buen PF pero con rachas o drawdown que el score no penaliza en IS); el filtro de robustez segundoempleado sobre el resultado OOS (`oos_robust_v2`, que sí exige MaxDD≤8R, Streak≤6, Calmar≥1.5, WR≥38%, PF≥1.10) corrige esto a posteriori.

## Resultado agregado (selección honesta IS → validación ciega OOS)

| Familia | Monedas con combo robusto en OOS ciego | R OOS (solo robustas) | N OOS (solo robustas) | R OOS (todas, 34/35 con datos) | PF OOS medio (todas) | Baseline actual (config real, mismo motor honesto): monedas robustas | Baseline R OOS | Baseline N OOS |
|---|---|---|---|---|---|---|---|---|
| **CCI + EMA Momentum 4H** | **6 / 34** | +76.8 R | 323 | +107.4 R | 1.20 | 6 / 34 | +50.1 R | 179 |
| **Asian Range 1H** | **1 / 34** | +16.4 R | 72 | +68.9 R | 1.06 | 7 / 34 | +126.0 R | 561 |

*(34 en vez de 35 en ambas familias: **HYPE** queda fuera de la selección honesta porque su histórico completo, ~1,1 años, cae entero dentro de la ventana OOS de 365 días — tiene N_IS=0 en las 3.840/720 combinaciones probadas, por lo que no hay ningún IS con el que elegir una combinación sin mirar directamente el holdout. HYPE sigue en el CSV crudo con sus métricas OOS-si-se-usara-todo-el-histórico, pero no entra en la tabla de "selección honesta" por la misma razón que se corrigió arriba.)*

**Lectura honesta:** bajo el motor corregido, ni el grid ni la configuración actual producen una cartera ampliamente "VALIDADA" según el filtro institucional v2 (N_OOS≥20, N_IS≥30, WR≥38%, MaxDD≤8R, Streak≤6, Calmar≥1.5, PF≥1.10) — la mayoría de combinaciones, elegidas honestamente, no sobreviven la ventana ciega. El grid en CCI mejora modestamente el PF/R OOS agregado sobre el baseline actual (PF medio 1.20 vs. implícito ~1.0 del baseline, R total mayor con más monedas participando), pero en Asian el baseline actual (con sus parámetros ya elegidos) supera al grid en ambos frentes: más R absoluto (+126.0R vs +68.9R) **y** más monedas robustas bajo el filtro estricto (7 vs 1). Esto es consistente con la hipótesis del autor en el caso de CCI (el proceso anterior sí dejaba edge sobre la mesa), pero no en Asian — ahí las elecciones previas ya capturaban buena parte del edge disponible bajo el motor honesto, y el grid nuevo no las mejora en conjunto (aunque SAND sí es una mejora puntual robusta, ver tabla abajo).

## CCI: monedas donde el grid (selección honesta IS) supera al baseline actual en OOS

Filtro: PF_OOS y R_OOS del grid ambos mayores que el baseline, con N_OOS≥15 en la comparación.

| Moneda | PF OOS grid | R OOS grid | N OOS grid | PF OOS actual | R OOS actual | N OOS actual | ¿Robusta v2? | Parámetros grid |
|---|---|---|---|---|---|---|---|---|
| ADA | 1.67 | +7.0 | 28 | 1.45 | +5.1 | 25 | ✅ | len=40, thr=175, ema=100, sl=2.0, tp=2.0, Ambos |
| ALGO | 1.52 | +14.6 | 71 | 1.22 | +3.5 | 33 | ✅ | len=14, thr=125, ema=0, sl=2.0, tp=2.0, Ambos |
| ARB | 1.34 | +9.9 | 52 | 1.31 | +4.5 | 30 | ✅ | len=30, thr=100, ema=100, sl=1.5, tp=2.5, Ambos |
| AVAX | 1.47 | +14.8 | 66 | 1.22 | +3.1 | 29 | ✅ | len=14, thr=125, ema=0, sl=1.5, tp=2.0, Ambos |
| DYDX | 1.51 | +12.7 | 47 | 1.01 | +0.2 | 30 | ✅ | len=20, thr=150, ema=0, sl=1.5, tp=2.5, Ambos |
| BNB | 1.17 | +5.0 | 56 | 0.85 | -2.5 | 28 | ❌ (streak/DD) | len=20, thr=150, ema=0, sl=1.5, tp=2.0, Ambos |
| MANA | 1.17 | +6.4 | 57 | 1.04 | +0.9 | 47 | ❌ | len=20, thr=125, ema=50, sl=1.5, tp=3.0, Ambos |
| STX | 1.53 | +18.3 | 60 | 1.24 | +2.9 | 25 | ❌ | len=14, thr=100, ema=50, sl=1.5, tp=3.0, Ambos |
| TAO | 1.36 | +6.0 | 39 | 0.88 | -3.7 | 54 | ❌ | len=30, thr=125, ema=50, sl=2.0, tp=2.0, Solo SHORTS |

Las 5 marcadas ✅ pasan el filtro institucional v2 completo (N≥20, WR≥38%, MaxDD≤8R, Streak≤6, Calmar≥1.5, PF≥1.10) en la ventana OOS ciega — son las candidatas más creíbles a re-optimizar. Las demás mejoran PF/R sobre el baseline pero no alcanzan el listón completo (normalmente por MaxDD o racha perdedora) y deben tratarse como observación, no como reemplazo directo.

## Asian: monedas donde el grid (selección honesta IS) supera al baseline actual en OOS

| Moneda | PF OOS grid | R OOS grid | N OOS grid | PF OOS actual | R OOS actual | N OOS actual | ¿Robusta v2? | Parámetros grid |
|---|---|---|---|---|---|---|---|---|
| SAND | 1.45 | +16.4 | 72 | 1.24 | +13.9 | 129 | ✅ | asia=(22-2), entrada=(7-18), tp=2.5, ema=200, Ambos |
| ADA | 1.53 | +33.3 | 118 | 1.03 | +1.7 | 106 | ❌ (MaxDD) | asia=(0-6), entrada=(8-20), tp=2.0, ema=0, Ambos |
| AVAX | 1.27 | +26.4 | 157 | 0.93 | -5.7 | 133 | ❌ (MaxDD/streak) | asia=(22-2), entrada=(7-18), tp=2.5, ema=0, Ambos |
| BTC | 1.06 | +3.6 | 92 | 0.87 | -5.5 | 48 | ❌ | asia=(0-8), entrada=(7-20), tp=2.5, ema=100, Ambos |

Solo **SAND** es una mejora robusta y verificada bajo el filtro completo en Asian. El resto de coincidencias (ADA, AVAX, BTC) mejoran el signo/PF pero con MaxDD OOS por encima de 8R o rachas perdedoras >6, así que no califican como reemplazo bajo el mismo estándar que usa el repo para marcar "VALIDADA".

## Conclusión operativa

1. **No hay una reescritura masiva que valga la pena**: bajo el motor honesto, la mayoría de combinaciones (nuevas o actuales) no cumplen el filtro institucional v2 en la ventana ciega. Esto confirma que el filtro de riesgo v2 es exigente incluso frente a un grid amplio — no es que el proceso de optimización anterior estuviera groseramente equivocado, es que el motor honesto (cooldowns + régimen BTC) reduce mucho el edge disponible frente a lo que ve un backtest de TradingView sin esas defensas.
2. **CCI**: 5 monedas (ADA, ALGO, ARB, AVAX, DYDX) tienen una combinación alternativa que es una mejora robusta y verificada — candidatas concretas a re-optimizar si se decide tocar `bot_config.json` (decisión del autor, no aplicada aquí).
3. **Asian**: solo SAND. El resto de la cartera actual de Asian ya captura razonablemente bien el edge disponible bajo el motor honesto (el baseline agregado +126.0R > grid agregado +68.9R), aunque con pocas monedas "robustas" en ambos casos.
4. Los números "espectaculares" de la primera pasada (34/35 y 28/35 "robustas", PF 2-7) están descartados explícitamente por sobreajuste al holdout — no deben citarse como resultado válido.

## Archivos generados

- `scratch/grid_honest_cci_raw.csv` — 134.400 filas, TODAS las combinaciones × moneda de CCI (IS y OOS completos).
- `scratch/grid_honest_asian_raw.csv` — 25.200 filas, TODAS las combinaciones × moneda de Asian.
- `scratch/grid_honest_cci_summary.csv` / `scratch/grid_honest_asian_summary.csv` — mejor combo por moneda (selección honesta IS) vs. baseline actual.
- `scratch/grid_honest_cci_asian.py` — script del grid (reutiliza `lab_pine_entry_honest_retest.py` y `lab_cci_asian_squeeze_honest_retest.py`).
- `scratch/analyze_grid_honest.py` — script de análisis/selección honesta y comparación contra baseline.

No se modificó ningún `bot_config.json`, `crypto_commands.py` ni archivo fuera de `analisis/` y `scratch/`.
