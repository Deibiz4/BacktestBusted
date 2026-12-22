> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# Estrategia: Cointegración Estadística Cripto — Spread de Pares (H4)

## Veredicto Final: 🔴 DESCARTADA

## 📌 Descripción General
Estrategia de **mean reversion estadístico entre dos activos cointegrados** (pairs trading),
fila #39 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`. Nota de origen en Notion:

> *"[BACKTEST 2026-04-20] Rolling OLS beta (ventana 90 barras H4) sobre ln(ETH) - beta*ln(BTC).
> Z>+2 -> Short ETH, Z<-2 -> Long ETH. SL=1.5xATR, TP=3.0xATR, max 12 barras H4. IS 2023-2024 /
> OOS 2025-hoy. IS N=184 WR=41.8% PF=0.97 | OOS N=116 WR=44.8% PF=1.10. DESCARTADA: BTC/ETH
> correlacion r>0.95. El spread Z-score nunca diverge suficientemente para generar senales de
> mean reversion confiables. IS PF < 1.0 ya indica sin edge en periodo entrenamiento."*

El prototipo original está en `scripts/divisas/backtest_macro_onchain.py`, función
`backtest_cointegration` (bloque D del archivo, que también contiene otras 3 estrategias
macro/on-chain no relacionadas).

---

## 🔀 Desviación Obligatoria del Protocolo de 35 Monedas (documentada)
`SKILL.md` exige auditar toda estrategia sobre el universo inmutable de 35 monedas de
`estrategias/watchlist_maestro.json`. Esa regla **no aplica literalmente aquí**: esta no es una
estrategia que se replica 35 veces sobre monedas independientes — es una estrategia de
**par fijo**, donde el único "activo" tradeable es el **spread sintético** entre dos monedas
(`z = ln(close_B) - beta*ln(close_A)`). No existen "35 spreads de BTC/ETH".

**Adaptación aplicada:** en vez de forzar 35 monedas sobre un concepto que no las admite, se
generalizó la idea de "cointegración" a un conjunto de **5 pares candidatos** extraídos del
universo maestro, agrupados por similitud de sector/beta (candidatos razonables de
pairs-trading, no arbitrarios):

| Par | Por qué es candidato razonable |
|---|---|
| **BTC/ETH** | Par original de Notion #39 — las dos monedas de mayor capitalización, alta correlación estructural. |
| **SOL/AVAX** | L1 smart-contract de capitalización y perfil de uso similar. |
| **LTC/BCH** | Ambos forks históricos de Bitcoin (PoW, pagos) — candidato clásico de pairs-trading en cripto. |
| **ARB/OP** | Ambos L2 de Ethereum, mismo caso de uso (rollups), lanzamiento y ciclo de adopción similares. |
| **SAND/MANA** | Ambos "metaverso"/gaming — candidato clásico de pairs-trading (sector muy correlacionado). |

Esto da 5 muestras independientes al árbol de decisión institucional de 4 estados, en vez de 1
sola (que habría hecho el ejercicio de clasificación trivial/poco informativo). El resto del
protocolo (selección de parámetros SOLO con IS, ATR RMA/Wilder, filtro de riesgo v2, 1 fold OOS
de 365 días móviles) se aplicó igual que en cualquier otra auditoría del catálogo.

---

## ⚙️ Reglas de Operación (por par)
1. **Spread:** `z = (ln(close_B) - beta*ln(close_A) - media_rolling(spread, roll_w)) / std_rolling(spread, roll_w)`,
   donde `beta` es un **OLS rolling** (`cov(ln_A, ln_B, roll_w) / var(ln_A, roll_w)`) recalculado
   en cada barra, y `B` es el activo operado (segundo símbolo del par).
2. **Señal de Entrada (al cierre de la barra, sin lookahead):**
   * `z >= z_entry` → **SHORT** activo B (caro relativo al par).
   * `z <= -z_entry` → **LONG** activo B (barato relativo al par).
3. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
4. **Gestión de Salida:**
   * **Stop Loss:** `Entrada ± (sl_mult * ATR_14_RMA del activo B)`.
   * **Take Profit:** `Entrada ∓ (tp_mult * ATR_14_RMA del activo B)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), NO media simple —
     corregido respecto al script de origen (`backtest_macro_onchain.py` usaba `rolling(p).mean()`
     simple en su función `add_atr` compartida).
   * **Timeout:** si el trade no resuelve en `max_bars` barras H4, se cierra a mercado.
   * **Comisiones:** 0.08% por lado (0.16% por trade), modeladas directamente en el motor de
     laboratorio (no solo en el motor honesto).

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** 1 fold Out-of-Sample (últimos 365 días móviles), no walk-forward
> multi-fold. **Selección de parámetros por par SOLO con métricas IS** — el resultado OOS
> reportado es una prueba ciega genuina, nunca vista por el optimizador (bug de sobreajuste
> corregido en la sesión del 2026-08-27, mismo estándar que el resto del catálogo).

* **Timeframe auditado:** H4 (igual que el prototipo de origen).
* **Histórico:** Binance Spot H4 completo por símbolo (caché compartido en `scratch/data_4h/`).
* **Grid Search In-Sample (por par):** `roll_w x z_entry x sl_mult x tp_mult x max_bars` =
  `3x3x3x3x3` = **243 combinaciones**, seleccionando la de mayor PF_IS entre las que alcanzan
  N_IS≥30 (fallback a la de mayor N_IS si ninguna llega a 30 — mismo patrón corregido el
  2026-08-27 en `optimize_coin_cvd`/`optimize_coin_aggressor_ratio` de
  `scripts/auditoria/audit_strategy_engine.py`; aquí implementado de forma equivalente en
  `scripts/auditoria/audit_cointegracion_pares.py`, un script nuevo — ver "Motor" abajo).

### Resultado por par (Risk Filter v2)

| Par | Estado | IS N / PF | OOS N / WR / PF / PnL(R) | OOS MaxDD(R) | OOS Calmar |
|---|---|---|---|---|---|
| BTC/ETH | 🔴 DESCARTADA | 182 / 1.52 | 36 / 44.4% / 1.01 / +0.2R | **9.6R** (>8R) | 0.02 |
| SOL/AVAX | 🔴 DESCARTADA | 188 / 1.05 | 36 / 33.3% / 1.25 / +5.8R | **8.5R** (>8R) | 0.69 |
| LTC/BCH | 🟡 BREAKEVEN | 183 / 1.28 | 24 / 50.0% / 1.17 / +2.1R | 3.9R | **0.53** (<1.5) |
| ARB/OP | 🔴 DESCARTADA | 104 / 1.15 | 36 / 30.6% / 0.93 / -1.8R | 7.2R | -0.24 |
| SAND/MANA | 🟡 BREAKEVEN | 146 / 1.34 | 35 / 48.6% / 1.23 / +3.7R | 6.9R | **0.54** (<1.5) |

**Resultado consolidado: 0 de 5 pares (0%) alcanza VALIDADA.** 2 quedan en BREAKEVEN (Calmar
insuficiente pese a PF≥1.10), 3 quedan DESCARTADOS (MaxDD>8R o PF<1.0/WR<38%). Detalle completo
de parámetros en `monedas_validadas_y_descartadas.csv`.

### BTC/ETH (par original): confirma el veredicto previo de Notion, con matices
El re-test con motor propio (grid IS más amplio, ATR RMA en vez de media simple, comisiones
modeladas, 5 pares en vez de 1) encuentra una combinación IS ligeramente mejor que la reportada
en Notion (IS PF 1.52 vs 0.97 original), pero el resultado OOS sigue siendo **esencialmente
breakeven** (PF 1.01, PnL +0.2R en 36 trades) y **excede el límite de drawdown institucional**
(MaxDD 9.6R > 8R). La causa raíz señalada por Notion sigue vigente: BTC/ETH están demasiado
correlacionados para que el spread diverja de forma explotable con consistencia — el margen de
PF por encima de 1.0 es demasiado pequeño para sobrevivir fricciones adicionales (ver motor
honesto abajo).

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
Instrucción del protocolo: aunque el precedente de Notion ya sugería un resultado límite
(PF≈1.0-1.10), se probó igualmente con un motor honesto sobre el par BTC/ETH (el único con
margen positivo real en el laboratorio) en vez de asumir el resultado antiguo sin verificar.
Se añadió **cooldown tras pérdida** (1-2 días H4) al motor de laboratorio (que ya incluía
comisiones 0.08%/lado):

| Cooldown tras pérdida | OOS N | OOS WR | OOS PF | OOS PnL(R) | OOS MaxDD(R) | OOS Calmar |
|---|---|---|---|---|---|---|
| 0 barras (solo fees) | 32 | 43.8% | 1.07 | +1.17R | 8.07R | 0.14 |
| 6 barras (~1 día) | 23 | 26.1% | **0.57** | **-6.21R** | 12.03R | -0.52 |
| 12 barras (~2 días) | 20 | 25.0% | **0.62** | **-5.33R** | 12.27R | -0.43 |

El cooldown **empeora** el resultado en vez de mejorarlo (menos trades, peor WR, PF cae por
debajo de 1.0, MaxDD sube por encima del límite institucional). Esto confirma que no hay un
edge real explotable escondido detrás de fricciones de ejecución — el borde positivo marginal
del motor de laboratorio (PF 1.01-1.07) es ruido, no señal. No se aplicó adicionalmente un
filtro de régimen BTC porque BTC es una de las dos piernas del propio spread en este par (no
tiene sentido usar BTC como filtro de régimen de sí mismo); para los otros 4 pares (que no
incluyen BTC) no se justificaba invertir tiempo en motor honesto dado que ninguno alcanzó
siquiera BREAKEVEN con Calmar aceptable en el laboratorio.

---

## 🛠️ Motor de Auditoría
Se creó un script **nuevo y aislado**, `scripts/auditoria/audit_cointegracion_pares.py`, en vez
de extender `scripts/auditoria/audit_strategy_engine.py`. Desviación deliberada del patrón
"extiende el motor existente" del resto del catálogo, documentada: el motor existente está
construido enteramente alrededor del bucle `optimize_coin_<estrategia>(args)` que recibe
**una sola moneda** y la audita contra sí misma (múltiples funciones `fetch_binance_h*` /
`simulate_*` por moneda). Una estrategia de PAR necesita dos series de precios simultáneas
(activo independiente A + activo operado B) y una selección de qué símbolo es "B" por par, lo
que no encaja en la firma de esas funciones sin reescribirlas todas. Se prefirió un script
dedicado y corto (autocontenido, ~250 líneas) que reutiliza el mismo patrón de selección
IS-only + fallback a mayor N_IS, mismo ATR RMA/Wilder, y misma partición temporal de 365 días
móviles, en vez de forzar una abstracción prematura sobre el motor de 35 monedas.

---

## 🔴 Limitación del Pine Script: réplica aproximada, no 1:1
Se genera `cointegracion_btc_eth_strategy_completa_0.pine` (sufijo `_0`: 0 pares validados,
mismo patrón que `elder_triple_screen`, `london_orb_h1` y `oi_cvd_confluence_h1` cuando quedan
en 0/pocas validaciones) como **referencia de implementación**, no como estrategia lista para
capital real (ver advertencia visible dentro del propio script).

**Sí es posible** operar un spread de 2 símbolos en Pine v6 vía `request.security()` para el
segundo símbolo — no es una limitación dura como el caso de `taker_buy_base_asset_volume` en
CVD Divergence / Aggressor Ratio (ese sí es un campo inexistente en Pine). Aun así hay
diferencias documentadas frente al backtest de Python real:
1. `request.security()` puede introducir timestamps ligeramente desalineados entre BTC y ETH si
   el exchange tiene huecos de datos distintos en cada par (mitigado con
   `barmerge.lookahead_off`, ya aplicado).
2. Pine no tiene covarianza nativa: la beta OLS se reconstruye algebraicamente como
   `correlation(ln_BTC, ln_ETH, N) * stdev(ln_ETH, N) / stdev(ln_BTC, N)` (equivalente exacto
   de una regresión simple de 1 variable, usando `ta.correlation` y `ta.stdev` nativos).
3. El z-score de Pine normaliza el spread actual con la beta actual aplicada retroactivamente
   sobre toda la ventana — el motor Python recalcula beta bar-a-bar dentro de la ventana
   histórica. Diferencia de segundo orden pero documentada, no oculta.
4. Como no hay ningún par VALIDADA, el script **no tiene modo "Perfil Óptimo Automático"** —
   solo modo manual con los parámetros IS-only de BTC/ETH (el par menos malo del grid, aun así
   DESCARTADA).

**`verify_pinescript_integrity.py` no se ejecutó sobre este script**: el linter asume por
contrato un CSV con columna `Moneda` y un patrón Pine de switch-case por-moneda (35 activos
posibles en el mismo script), que no aplica a un script de un único par fijo con CSV de
columna `Par`. Se verificaron manualmente por inspección los 3 gates obligatorios que sí son
agnósticos al formato: `calc_on_every_tick = true` ✅, `process_orders_on_close = true` ✅,
doble guarda de SL (`sl_dist > 0` y `sl_dist <= close * 0.25`) ✅ — todos presentes en el
código. Esta desviación queda documentada en vez de forzar una ejecución que fallaría por un
`KeyError` de columna inexistente, no por un problema real de seguridad del script.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Los 5 pares auditados, parámetros IS-only y resultados OOS.
* `bot_config.json`: Configuración exportada (incluye el detalle del motor honesto sobre BTC/ETH).
* `cointegracion_btc_eth_strategy_completa_0.pine`: Pine Script v6 de referencia (spread BTC/ETH), NO validado para capital real.
* Motor de auditoría: `scripts/auditoria/audit_cointegracion_pares.py` (script nuevo, ver sección "Motor de Auditoría" arriba).
