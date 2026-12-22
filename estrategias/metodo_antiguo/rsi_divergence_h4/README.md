> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_1h/div_rsi](../../bateria_1h/div_rsi/).

# Estrategia: RSI Divergencia (H4)

## 📌 Descripción General
Estrategia algorítmica de **momentum/reversión** en velas **H4**, basada en la divergencia clásica (regular)
entre precio y **RSI(14)**. Fila #27 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`, categoría
Momentum. Veredicto Notion histórico: **❌ Descartada** -- sin script Python recuperado, ningún rastro
cuantitativo previo, solo el nombre de la idea en el export. Se construye desde cero, adaptada obligatoriamente
al universo de 35 monedas de `estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa").

---

## ⚙️ Reglas de Operación
1. **RSI(14)** estándar RMA/Wilder (`ewm(alpha=1/14, adjust=False)` sobre ganancias/pérdidas) -- idéntico método
   que `ta.rsi()` de Pine Script, nunca SMA de ganancias/pérdidas.
2. **Detección de pivotes:** lookback `L` barras a cada lado (grid por moneda: `[3, 5, 7]`). Un
   pivote en la barra `p` es el mínimo (o máximo) de la ventana `[p-L, p+L]`.
3. **No-lookahead real:** un pivote solo se **confirma** `L` barras DESPUÉS de formarse (se necesitan las `L`
   barras posteriores para saber que `p` fue un mínimo/máximo local). La señal de entrada se marca en la barra
   de **confirmación** `j = p + L`, nunca en la barra del pivote "en formación" -- la entrada usa exclusivamente
   pivotes ya confirmados al cierre de la barra actual.
4. **Divergencia alcista (bullish, LONG):** el pivote-low actual (confirmado) es más bajo que el pivote-low
   inmediatamente anterior del mismo tipo (`low[p] < low[prev_p]`), pero el RSI en ese pivote es más alto
   (`rsi[p] > rsi[prev_p]`) -- divergencia de impulso, agotamiento bajista.
5. **Divergencia bajista (bearish, SHORT):** simétrico -- pivote-high más alto (`high[p] > high[prev_p]`) con
   RSI más bajo (`rsi[p] < rsi[prev_p]`).
6. **Ventana de comparación:** el pivote anterior del mismo tipo debe estar a **≤ 60 barras**
   (fija para todas las monedas, no se optimiza por activo -- evita un grado de libertad extra de sobreajuste,
   mismo criterio que los combos fijos de EMA en EMA Stack Trend).
7. **Filtro de Tendencia EMA200 (`use_trend`, parametrizado por moneda en el grid):** decisión de diseño
   documentada -- la divergencia busca **agotamiento** de la tendencia vigente, así que cuando está activo el
   filtro se aplica **invertido** respecto al uso habitual en trend-following: exige que el precio esté del
   lado OPUESTO a la EMA200 en la barra de confirmación (`bullish` solo si `close < EMA200`, `bearish` solo si
   `close > EMA200`), reforzando el contexto de contra-tendencia que es la premisa de esta estrategia. El grid
   prueba ambos modos (`False`/`True`) y la selección IS decide cuál rinde mejor por moneda.
8. **Entrada:** al **open de la barra siguiente** al cierre de la señal de confirmación.
9. **Gestión de Salida y Doble Guarda de Riesgo (SL/TP fijo por ATR, sin trailing -- ver nota abajo):**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), estándar del repo.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H4, se cierra a mercado.

> **Nota sobre Trailing Stop:** No se implementó. `simulate_cvd` (motor de gestión genérico reutilizado, idéntico
> patrón que EMA Stack/MACD/CVD/Aggressor Ratio) usa SL/TP fijo por ATR + timeout, sin trailing, en todas las
> estrategias de este motor -- añadir trailing solo para esta auditoría rompería la comparabilidad de metodología
> dentro de la cartera. Queda documentado como posible extensión futura, no como limitación oculta.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{OOS} \ge 20$** y **$N_{IS} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

> **Empalme de Histórico:** `RENDERUSDT` y `POLUSDT` truncan su histórico REST de Binance a la fecha del rename de ticker (RNDR->RENDER y MATIC->POL, ambos en 2024). Se empalmó el histórico bajo el ticker legado (`RNDRUSDT`, `MATICUSDT`) antes de calcular indicadores y optimizar, para que el In-Sample de RENDER, POL use el histórico completo real disponible.

* **Timeframe auditado:** H4.
* **Histórico:** Binance/Bybit H4 (caché compartido de Squeeze/Keltner/EMA Stack en `scratch/data_4h/`,
  empalmado donde aplica).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** 3 lookbacks de pivote x 2 filtro-tendencia x `sl_mult x tp_mult x dirección x
  timeout` = 6 x 24 = **144 combinaciones por moneda** (recorte deliberado por presupuesto de tiempo: cada
  combo de pivote/tendencia obliga a recalcular pivotes y divergencias completas, más costoso por combinación
  que un booleano de señal precalculado como en CVD/MACD/Aggressor Ratio).
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **2 de 35**
  * **Monedas en Breakeven / Observación:** **1**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **3** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **29**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **+23.18 R**
  * **WR Medio Validadas:** **56.6%** | **MaxDD Medio:** **5.29 R** | **Calmar Medio:** **2.18**

---

## ✅ Replicabilidad 1:1 en Pine Script (Sin Aproximación)
A diferencia de CVD Divergence, Aggressor Ratio y OI+CVD Confluencia (que dependen de
`taker_buy_base_asset_volume`, no expuesto por vela en Pine Script y por tanto aproximado), **RSI Divergencia
solo usa RSI, pivotes y ATR sobre precio (close/high/low)**, todos nativos en Pine vía `ta.rsi()`,
`ta.pivotlow()`/`ta.pivothigh()` y `ta.atr()`. `ta.pivotlow(low, L, L)`/`ta.pivothigh(high, L, L)` devuelven el
valor del pivote exactamente en la barra de confirmación (`L` barras después del pivote real), idéntico al
`j = p + L` usado en el backtest de Python -- no hay limitación de aproximación en esta estrategia, y cualquier
resultado de TradingView sobre este script es directamente comparable al backtest.

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
La auditoría de laboratorio de arriba usa el motor de simulación de `audit_strategy_engine.py` (SL/TP fijo
por ATR, sin trailing/cooldowns/filtro de régimen). Si esta estrategia pasa a estado candidato a producción,
debe repetirse con el motor honesto real (cooldowns, filtro de régimen BTC EMA200 D1 para LONGs, comisiones
reales) antes de darla por buena para dinero real -- mismo precedente que EMA Stack/Aggressor Ratio/MACD/CVD/
Asian Range en esta cartera.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `rsi_divergence_strategy_completa_2.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
