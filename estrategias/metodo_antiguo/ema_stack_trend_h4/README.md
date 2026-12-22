> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_1h/ema_stack](../../bateria_1h/ema_stack/).

# Estrategia: EMA Stack Trend (H4)

## 📌 Descripción General
Estrategia algorítmica de **trend-following clásico** en velas **H4**, basada en el apilamiento ("stack") de
3 EMAs (rápida/media/lenta, combo base 9/21/55). Fila #41 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`,
categoría Trend Following. Veredicto Notion histórico: **❌ Descartada** -- sin script Python recuperado, ningún
rastro cuantitativo previo, solo el nombre de la idea en el export. Se construye desde cero, adaptada
obligatoriamente al universo de 35 monedas de `estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa").

---

## ⚙️ Reglas de Operación
1. **Stack de 3 EMAs (combo parametrizado por moneda en el grid, alrededor de 9/21/55):**
   * **Stack alcista:** `EMA_fast > EMA_mid > EMA_slow` (alineación ascendente -- confirma tendencia alcista).
   * **Stack bajista:** `EMA_fast < EMA_mid < EMA_slow` (alineación descendente -- confirma tendencia bajista).
2. **Señal de Entrada (al cierre de la barra N, sin lookahead) -- interpretación estándar elegida y documentada:**
   el cruce que **FORMA** el stack, no "estar en stack" (que dispararía señal continua/redundante mientras dura
   la tendencia):
   * **LONG:** `EMA_fast` cruza sobre `EMA_mid` estando ya `EMA_mid > EMA_slow`.
   * **SHORT:** `EMA_fast` cruza bajo `EMA_mid` estando ya `EMA_mid < EMA_slow`.
   * Se descartó la alternativa de "primer pullback a EMA_mid" por introducir un segundo grado de libertad
     (cuántas barras, qué tan cerca) sin necesidad -- el cruce que forma el stack es la interpretación más
     simple y estándar de este tipo de estrategia, y el encargo no señala ambigüedad grave aquí.
3. **Periodos de EMA (grid de 3 combos, incluida la combinación base):** `(8,20,50)`, `(9,21,55)`, `(10,25,60)`.
4. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
5. **Gestión de Salida y Doble Guarda de Riesgo (SL/TP fijo por ATR, sin trailing -- ver nota abajo):**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), estándar del repo.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H4, se cierra a mercado.

> **Nota sobre Trailing Stop:** No se implementó. `simulate_cvd` (motor de gestión genérico reutilizado, idéntico
> patrón que MACD/CVD/Aggressor Ratio) usa SL/TP fijo por ATR + timeout, sin trailing, en todas las estrategias
> de este motor -- añadir trailing solo para esta auditoría rompería la comparabilidad de metodología dentro de
> la cartera. Queda documentado como posible extensión futura, no como limitación oculta.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{OOS} \ge 20$** y **$N_{IS} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

> **Empalme de Histórico:** `RENDERUSDT` y `POLUSDT` truncan su histórico REST de Binance a la fecha del rename de ticker (RNDR->RENDER y MATIC->POL, ambos en 2024). Se empalmó el histórico bajo el ticker legado (`RNDRUSDT`, `MATICUSDT`) antes de calcular indicadores y optimizar, para que el In-Sample de RENDER, POL use el histórico completo real disponible.

* **Timeframe auditado:** H4.
* **Histórico:** Binance/Bybit H4 (caché compartido de Squeeze/Keltner en `scratch/data_4h/`, empalmado donde aplica).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** 3 combos de EMA x `sl_mult x tp_mult x dirección x timeout` = 2x2x3x2 = 24
  combinaciones de gestión por combo -> **72 combinaciones por moneda** (recorte deliberado por presupuesto de
  tiempo: cada combo de EMA obliga a recalcular 3 EMAs completas, más costoso por combinación que un booleano
  de señal precalculado como en CVD/MACD/Aggressor Ratio).
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **1 de 35**
  * **Monedas en Breakeven / Observación:** **5**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **3** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **26**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **+5.49 R**
  * **WR Medio Validadas:** **54.2%** | **MaxDD Medio:** **3.06 R** | **Calmar Medio:** **1.79**

---

## ✅ Replicabilidad 1:1 en Pine Script (Sin Aproximación)
A diferencia de CVD Divergence, Aggressor Ratio y OI+CVD Confluencia (que dependen de
`taker_buy_base_asset_volume`, no expuesto por vela en Pine Script y por tanto aproximado), **EMA Stack Trend
solo usa EMAs y ATR sobre precio (close/high/low)**, ambos nativos en Pine vía `ta.ema`/`ta.atr`. El `.pine`
generado calcula exactamente la misma señal que el backtest de Python: no hay limitación de aproximación en
esta estrategia, y cualquier resultado de TradingView sobre este script es directamente comparable al backtest.

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
La auditoría de laboratorio de arriba usa el motor de simulación de `audit_strategy_engine.py` (SL/TP fijo
por ATR, sin trailing/cooldowns/filtro de régimen). Si esta estrategia pasa a estado candidato a producción,
debe repetirse con el motor honesto real (cooldowns, filtro de régimen BTC EMA200 D1 para LONGs, comisiones
reales) antes de darla por buena para dinero real -- mismo precedente que Aggressor Ratio/MACD/CVD/Asian Range
en esta cartera.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `ema_stack_trend_strategy_completa_1.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
