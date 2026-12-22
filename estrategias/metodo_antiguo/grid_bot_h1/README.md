> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# 🔴 Grid Trading Bot (Volatilidad Neutral) — H1 — DESCARTADA

> **⚠️ 13-nov-2026: esta auditoría NO es válida.** La simulación que usa (`scripts/divisas/backtest_grid_bot.py`) «compra» niveles por encima del precio y «vende» por debajo aunque el precio no los toque (con el precio plano abre y pierde 4 operaciones). La prueba buena, con un grid correcto y el método de la batería, está en `analisis/bateria_2026_10/grid_bot_1h_LEEME.md` (`scripts/auditoria/bateria/grid_bot.py`): sigue DESCARTADA (test −19,58 % del capital, 0/15 vecinas positivas).


> **Veredicto: DESCARTADA. 0 / 35 monedas validadas.** No se activa en el bot de ejecución en vivo.
> No se genera Pine Script (ver sección "Por qué no hay `.pine`" más abajo).

---

## 🎯 Origen

Fila **#14** de `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`. Nota de Notion: *"Grid de ordenes buy/sell
equidistantes alrededor del precio. Gana con oscilacion, pierde en trending fuerte."* Auditoría previa
(2026-04-23, `scripts/divisas/backtest_grid_bot.py`, resultados en
`scripts/divisas/results/backtest_grid_bot.csv`): solo BTC/ETH/SOL, corte fijo IS 2023-2024 / OOS
2025-hoy, grid `spacing x n_levels x window_days` = 4×2×2 = 16 combinaciones. **Ninguna configuración
alcanzó PF≥1.0 en BTC** (mejor caso PF=0.51, PnL=-735.8%). Razón dada entonces: *"crypto 2023-2026 fue muy
tendencial (BTC 16k→100k+), el grid neutral acumula inventario en la dirección equivocada"*.

Esta auditoría reutiliza el motor original tal cual (misma lógica de simulación, sin tocarla) y lo extiende
al **universo completo de 35 monedas** de `estrategias/watchlist_maestro.json`, con la partición temporal
dinámica estándar del protocolo (IS = todo el histórico previo, OOS = últimos 365 días móviles) en vez del
corte fijo 2023/2025 del script original.

---

## 🧭 Decisión metodológica: por qué NO se forzó el framework estándar `simulate_<x>`

El resto del catálogo (Donchian, CCI, Squeeze, CVD, Aggressor Ratio, etc.) modela una **entrada única con
SL/TP**: se abre una posición, se gestiona con un multiplicador de ATR, se cierra, y el resultado se mide en
"R" (1R = la distancia al stop). Un **grid trading bot** es estructuralmente distinto: no hay una entrada ni
un stop — son **N órdenes límite persistentes** (compra y venta) que se rellenan y reponen continuamente, y
la "posición" es en realidad un **inventario acumulado** que cambia de tamaño y dirección con el precio.

Forzar esto al patrón `simulate_<x>` (una entrada, un R-múltiplo) habría requerido inventar una definición
de "trade" y de "R" que no reflejara la mecánica real del grid. En su lugar, esta auditoría:

1. **Reutiliza la simulación nativa del grid** (`simulate_grid_window` / `run_grid_backtest` de
   `scripts/divisas/backtest_grid_bot.py`, sin modificar su lógica) — cada "trade" es un *round trip*
   completo (compra en un nivel + venta en el nivel superior, o el short equivalente), con PnL nativo en
   **% del capital desplegado en ese nivel** (`+spacing_pct - 2×comisión` si se completa; PnL flotante al
   precio de cierre de la ventana si queda abierto).
2. **Selecciona el mejor combo (`spacing × n_levels × window_days`) por moneda SOLO con métricas IS**
   (nunca mirando OOS), misma disciplina anti-sobreajuste que el resto del catálogo — corregido hoy mismo
   en `optimize_coin_cvd`/`optimize_coin_aggressor_ratio` tras el bug de "coin sin combo IS viable"
   (`estrategias/CHANGELOG.md`, entrada del 2026-08-27); aquí no se manifestó ese bug porque el grid genera
   miles de round trips por moneda (nunca "0 combos con N_IS≥30").
3. **Para poder aplicar el Filtro de Riesgo Institucional v2** (expresado nativamente en unidades "R"), se
   define **R := spacing_pct del combo elegido** — la ganancia bruta aproximada de UN round trip exitoso es
   ~1 spacing, exactamente el rol que juega "1R" en una estrategia de SL/TP (unidad nativa de
   riesgo/recompensa del sistema). `pnl_R` de cada round trip = `pnl_fraccional / spacing`. `MaxDD_R` y
   `Calmar` se calculan sobre la curva de equity acumulada en esas unidades R. WR, PF y N de trades se
   mantienen nativos (no requieren conversión).

Esta adaptación se implementó en `scripts/auditoria/audit_grid_bot_h1.py` (script **standalone**, no se
extendió `audit_strategy_engine.py`, porque el grid no comparte ninguna función reutilizable del patrón
`fetch_binance_h1` / `compute_<x>_indicators` / `simulate_<x>` salvo la carga de datos — se documenta aquí
la desviación explícita del punto 5 del protocolo de la skill).

---

## ⚙️ Motor de auditoría

- **Datos:** caché H1 ya existente en `scratch/data_1h/` (reutilizado, sin descarga nueva), 35 monedas del
  watchlist maestro.
- **Partición:** IS = histórico completo previo a los últimos 365 días. OOS = últimos 365 días móviles
  (ciego, nunca visto por el optimizador).
- **Grid de parámetros:** `spacing_pct` ∈ {0.5%, 1.0%, 1.5%, 2.0%} × `n_levels` ∈ {5, 10} (por lado, total
  2×n_levels niveles) × `window_days` ∈ {15, 30} (ventana de reset del grid) = **16 combinaciones por
  moneda**.
- **Comisión:** 0.04% por lado (0.08% round trip), Binance Futures taker.
- **Selección de parámetros:** por moneda, se elige el combo que maximiza PF_IS (desempate por PnL%_IS),
  **sin mirar nunca las métricas OOS**.
- **Filtro de Riesgo Institucional v2 (adaptado a R = spacing):** N_OOS≥20, N_IS≥30, WR_OOS≥38%,
  MaxDD_OOS≤8R, MaxStreak_OOS≤6, Calmar_OOS≥1.50, PF_OOS≥1.10, PnL_OOS>0.
- **Árbol de decisión de 4 estados:** idéntico al resto del catálogo (DESCARTADA / MUESTRA INSUFICIENTE /
  BREAKEVEN-OBSERVACIÓN / VALIDADA), aplicado sobre las métricas OOS en unidades R adaptadas.

Comando: `python scripts/auditoria/audit_grid_bot_h1.py`

---

## 📊 Resultados — Auditoría de Laboratorio (35 monedas)

| | Valor |
|---|---:|
| Monedas auditadas | 35 |
| Monedas con datos H1 suficientes | 34 (HYPE excluida, ver limitación abajo) |
| **VALIDADA** | **0 (0%)** |
| Breakeven / Observación | 0 |
| Muestra Insuficiente | 0 |
| DESCARTADA | 34 (100% de las procesadas) |
| Sin datos / histórico insuficiente | 1 (HYPE) |
| Mejor PF_OOS de toda la cartera | **0.94 (FIL)** — ninguna moneda llegó a PF_OOS ≥ 1.00 |
| Peor PF_OOS | 0.35 (STX, RUNE) |
| PF_OOS medio (34 monedas) | **0.52** |
| WR_OOS medio | 77.5% (engañoso — ver "por qué WR alto y PF bajo" abajo) |
| PnL_OOS medio por moneda | **-1.262,1%** |
| PnL_OOS agregado (34 monedas) | **-42.909,9%** |

**Resultado homogéneo y contundente en las 35 monedas del universo**, no solo en BTC: la mejor moneda de
toda la cartera (FIL) se queda en PF_OOS=0.94, todavía por debajo del umbral de rentabilidad (1.00). El
peor caso pierde -2.716% en el año OOS (TAO). Confirma y generaliza el hallazgo de la auditoría previa
(BTC-only, PF máximo 0.51).

### 🔍 Por qué WR alto (~77%) coexiste con PF bajo (~0.5)

No es una contradicción: el grid genera muchísimos round trips ganadores pequeños (cada uno vale
exactamente `+spacing - 2×comisión`, típicamente 0.4%-2.0%) mientras el precio oscila dentro del rango del
grid, pero en mercados tendenciales (todo el universo cripto 2023-2026 tuvo tramos de tendencia fuerte) el
precio termina saliéndose persistentemente del grid en una dirección. Eso deja **inventario acumulado sin
cerrar** (compras hechas en niveles por encima del precio final, o ventas por debajo) que se liquida al
precio de cierre de cada ventana con pérdidas grandes — pocas pérdidas, pero cada una mucho mayor que la
ganancia típica de un round trip. Es exactamente el mecanismo que predecía la nota de Notion ("pierde en
trending fuerte") y el hallazgo original de BTC, ahora confirmado de forma sistemática en las 35 monedas.

### 📁 Limitación de datos: HYPE

HYPE solo tiene ~41 días de histórico H1 cacheado (`scratch/data_1h/HYPE_1h.csv`, 1000 velas,
2026-07-15→2026-08-26) — todo ese rango cae dentro de la ventana OOS de 365 días, por lo que **no hay
histórico IS** con el que seleccionar parámetros. Se excluye del cómputo por falta de datos, no por
descarte de rendimiento (documentado en `monedas_validadas_y_descartadas.csv` como "SIN DATOS/HISTÓRICO
INSUFICIENTE", no como "DESCARTADA").

---

## 🚫 Motor honesto: no aplica

Regla del protocolo (punto 9 del encargo): el motor honesto (cooldowns / filtro de régimen BTC / comisiones
reales) solo se ejecuta si el laboratorio encuentra **alguna** configuración con edge positivo en algún
subconjunto de monedas. Aquí el laboratorio da un **fallo contundente y homogéneo en las 35 monedas** (0
validadas, 0 en breakeven, mejor PF_OOS de toda la cartera = 0.94), exactamente el mismo patrón que llevó a
descartar London Session Breakout sin motor honesto. No hay ningún candidato razonable sobre el que
ejecutarlo — correrlo sería, con estos números, gastar presupuesto de cómputo sin ninguna expectativa
metodológica de cambiar el veredicto.

---

## 🚫 Por qué no hay `.pine`

Un Pine Script `strategy()` de TradingView modela **una posición neta** gestionada con SL/TP — no un
conjunto de N órdenes límite de compra/venta simultáneas y persistentes con reposición automática, que es lo
que requiere un grid trading real. Simularlo de forma honesta en Pine v6 exigiría re-crear manualmente la
lógica de niveles/inventario (arrays de niveles, seguimiento de qué niveles están "llenos", recolocación al
cerrarse un round trip) — técnicamente posible pero **inusual y fuera del patrón estándar** que usa el resto
del catálogo (`strategy.entry`/`strategy.exit` sobre una señal puntual). Sumado a que **0 monedas están
validadas** (no hay ningún parámetro que publicar ni switch de activo que generar), se decide **no generar
un `.pine`** en vez de forzar uno que no serviría para nada real. Mismo tratamiento que
`oi_cvd_confluence_h1` (0 validadas → sin Pine útil), pero aquí además la razón estructural (grid ≠
`strategy()` de entrada única) hace que ni siquiera tuviera sentido generar una plantilla vacía.

---

## 🧭 Veredicto final

🔴 **DESCARTADA.** El grid trading neutral no tiene edge positivo en ninguna de las 35 monedas del universo
auditado, en H1, bajo ninguna de las 16 combinaciones de `spacing/n_levels/window_days` probadas. La causa
es estructural (mercados tendenciales, no de rango, en el período 2023-2026) y generaliza el hallazgo previo
de BTC-only a la cartera completa. No se activa en `crypto_commands.py` ni en `FINANCED_FAMILIES`. No se
recomienda reintentar esta estrategia salvo que se acote explícitamente a regímenes de baja volatilidad /
rango lateral detectado por un filtro externo (fuera del alcance de esta auditoría, que evaluó el grid
"siempre encendido" tal como especifica la nota de Notion original).

---

## 📚 Archivos de esta auditoría

- `README.md` (este archivo).
- `monedas_validadas_y_descartadas.csv`: las 35 monedas con config elegida (spacing/niveles/ventana),
  métricas IS/OOS nativas y en R adaptada, y veredicto.
- `bot_config.json`: exportación con `status: DISABLED`, metodología documentada, y las 35 monedas con sus
  métricas (no se activa ningún switch en el bot).
- `raw_audit_results.json`: salida cruda del script de auditoría (una fila por moneda).
- `scripts/auditoria/audit_grid_bot_h1.py` (nuevo, standalone): motor de auditoría, con la adaptación
  metodológica documentada en el docstring del propio archivo.
- Sin `.pine` (ver sección dedicada arriba).
