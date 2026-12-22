> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_4h/supertrend](../../bateria_4h/supertrend/), [bateria_1h/supertrend](../../bateria_1h/supertrend/).

# Estrategia: Supertrend Adaptativo (H4)

## 📌 Descripción General
Estrategia algorítmica de **trend-following clásico** en velas **H4**, basada en el indicador **Supertrend**
(bandas hl2 ± multiplicador*ATR con ratchet y flip de dirección estándar), con un componente **"adaptativo"**:
el multiplicador ATR no es fijo, se ajusta dinámicamente según el régimen de volatilidad relativa reciente.
Fila #40 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`, categoría Trend Following. Veredicto Notion
histórico: **❌ Descartada** -- sin script Python recuperado, ningún rastro cuantitativo previo, solo el nombre
de la idea en el export. Se construye desde cero, adaptada obligatoriamente al universo de 35 monedas de
`estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa").

---

## ⚙️ Reglas de Operación
1. **Supertrend clásico:** bandas superior/inferior = `hl2 ± multiplicador_efectivo * ATR(N)`, con ratchet
   estándar (la banda activa solo se estrecha en la dirección de la tendencia hasta que el precio la cruza,
   entonces flip de dirección). `N` (periodo ATR del Supertrend) y `multiplicador_base` parametrizados por
   moneda en el grid, combos: `(N=10, base=2.0)`, `(N=10, base=3.0)`, `(N=14, base=3.0)`.
2. **Componente adaptativo (multiplicador ATR dinámico):**
   `mult_efectivo = mult_base * (1 + clip((ATR(N) / SMA(ATR(N), 50) - 1), -0.5, 0.5))`.
   En régimen de alta volatilidad relativa (ATR muy por encima de su media de 50 barras) el multiplicador
   crece hasta +50% (bandas más anchas, menos whipsaw); en baja volatilidad relativa se reduce hasta -50%
   (bandas más ajustadas, reacciona antes). El clip simétrico evita que un solo pico de volatilidad distorsione
   el indicador de forma desproporcionada.
3. **Señal de Entrada (al cierre de la barra N, sin lookahead):** el **FLIP** de dirección del Supertrend --
   la línea pasa de resistencia a soporte (**LONG**) o de soporte a resistencia (**SHORT**). Es la interpretación
   estándar y única razonable de "señal Supertrend": no hay ambigüedad de diseño aquí, a diferencia de EMA Stack
   Trend (cruce vs. "estar en stack").
4. **Filtro de tendencia EMA(200), opcional y parametrizado por perfil (`use_trend`):** si está activo, solo se
   admiten señales LONG con `close > EMA200` y señales SHORT con `close < EMA200`.
5. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
6. **Gestión de Salida y Doble Guarda de Riesgo (SL/TP fijo por ATR(14) RMA, sin trailing -- ver nota abajo):**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14) de riesgo:** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), estándar del repo --
     **independiente** del `ATR(N)` interno del propio Supertrend (que puede usar N=10 o N=14 según el combo).
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H4, se cierra a mercado.

> **Nota sobre Salida -- Decisión de Diseño No Trivial:** Conceptualmente, la línea Supertrend ES el stop
> dinámico natural (trailing) del indicador -- normalmente "el stop es la línea". Sin embargo, `simulate_cvd`
> (motor de gestión genérico reutilizado por todas las estrategias de este engine, idéntico patrón que EMA
> Stack/MACD/CVD/Aggressor Ratio) usa SL/TP fijo por ATR + timeout, **sin soporte de trailing**. Añadir
> trailing solo para esta auditoría rompería la comparabilidad de metodología dentro de la cartera -- mismo
> precedente que EMA Stack Trend. Se documenta como posible extensión futura (Supertrend con stop trailing
> real vía la propia línea) que debería aplicarse de forma consistente a toda la cartera si se decide adoptar,
> no como limitación oculta de esta estrategia en particular.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{OOS} \ge 20$** y **$N_{IS} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

> **Empalme de Histórico:** `RENDERUSDT` y `POLUSDT` truncan su histórico REST de Binance a la fecha del rename de ticker (RNDR->RENDER y MATIC->POL, ambos en 2024). Se empalmó el histórico bajo el ticker legado (`RNDRUSDT`, `MATICUSDT`) antes de calcular indicadores y optimizar, para que el In-Sample de RENDER, POL use el histórico completo real disponible.

* **Timeframe auditado:** H4.
* **Histórico:** Binance/Bybit H4 (caché compartido de Squeeze/Keltner/EMA Stack en `scratch/data_4h/`, empalmado donde aplica).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** 3 combos de Supertrend `(N, mult_base)` x 2 `use_trend` x `sl_mult x tp_mult x
  dirección x timeout` (2x2x3x2 = 24) -> **144 combinaciones por moneda**. La señal (flip Supertrend, con o
  sin filtro EMA200) solo depende de los 6 pares (combo ST x use_trend); el resto de la gestión reutiliza esa
  señal ya calculada.
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **3 de 35**
  * **Monedas en Breakeven / Observación:** **1**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **0** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **31**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **+39.53 R**
  * **WR Medio Validadas:** **50.9%** | **MaxDD Medio:** **5.37 R** | **Calmar Medio:** **2.39**

---

## ✅ Replicabilidad 1:1 en Pine Script (Sin Aproximación)
A diferencia de CVD Divergence, Aggressor Ratio y OI+CVD Confluencia (que dependen de
`taker_buy_base_asset_volume`, no expuesto por vela en Pine Script y por tanto aproximado), **Supertrend
Adaptativo solo usa ATR y precio (high/low/close)**, ambos nativos en Pine vía `ta.atr()`. La lógica de bandas,
ratchet y flip se replica manualmente en Pine (idéntica a la de Python, incluido el multiplicador adaptativo
con `ta.sma()` sobre el ATR y `math.max`/`math.min` como clip), ya que Pine no expone un `ta.supertrend()` con
multiplicador dinámico nativo. El `.pine` generado calcula exactamente la misma señal que el backtest de
Python: no hay limitación de aproximación en esta estrategia, y cualquier resultado de TradingView sobre este
script es directamente comparable al backtest.

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
La auditoría de laboratorio de arriba usa el motor de simulación de `audit_strategy_engine.py` (SL/TP fijo
por ATR, sin trailing/cooldowns/filtro de régimen). Si esta estrategia pasa a estado candidato a producción,
debe repetirse con el motor honesto real (cooldowns, filtro de régimen BTC EMA200 D1 para LONGs, comisiones
reales) antes de darla por buena para dinero real -- mismo precedente que Aggressor Ratio/MACD/CVD/Asian Range/
EMA Stack Trend en esta cartera.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `supertrend_adaptativo_strategy_completa_3.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
