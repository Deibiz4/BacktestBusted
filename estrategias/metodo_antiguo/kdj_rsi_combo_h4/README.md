> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_1h/kdj](../../bateria_1h/kdj/).

# Estrategia: KDJ + RSI Combinado (H4)

## 📌 Descripción General
Estrategia algorítmica de **momentum/confluencia** en velas **H4**, que combina el oscilador estocástico
**KDJ** (variante china muy usada en TradingView) con **RSI(14)** como filtro de confirmación de momentum.
Fila #101 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`, categoría Momentum. **Idea NUEVA
propuesta directamente por el autor** (2026-08-28) -- sin veredicto histórico de Notion, sin backtest
previo, sin sesgo de descarte a priori. Se construye desde cero, adaptada obligatoriamente al universo de
35 monedas de `estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa").

---

## 🕐 Decisión de Timeframe: H4 (no H1)
KDJ es un oscilador estocástico rápido (RSV sobre 9 barras). En H1, con la volatilidad intradía típica
de cripto, genera cruces K/D muy frecuentes y ruidosos (whipsaws) en zonas extremas, degradando la señal a
ruido de alta frecuencia. H4 conserva sensibilidad suficiente para detectar sobrecompra/sobreventa genuina
sin ese ruido, y es el timeframe usado por el resto de estrategias de "confluencia de momentum" ya auditadas
en esta cartera (RSI Divergence, EMA Stack, CCI+EMA, Squeeze, Keltner) -- mismo caché de datos H4
(`scratch/data_4h/`), misma comparabilidad de metodología. No se probó H1 en esta pasada por presupuesto de
tiempo; queda documentado como posible extensión futura si esta auditoría resulta prometedora en H4.

---

## ⚙️ Reglas de Operación
1. **KDJ estándar TradingView, N=9/M1=3/M2=3 FIJOS** (no se optimizan por moneda -- convención
   estándar de la industria, fijarlos evita un grado de libertad extra de sobreajuste, mismo criterio que
   `RSI_DIV_WINDOW_M` en RSI Divergencia):
   * `RSV = (close - lowest_low(N)) / (highest_high(N) - lowest_low(N)) * 100`
   * `K = RSV suavizado con alpha=1/M1` (recursivo `(rsv + (M1-1)*K[1]) / M1`, idéntico a
     `pd.Series(rsv).ewm(alpha=1/M1, adjust=False).mean()` -- misma convención RMA que RSI/ATR de este repo).
   * `D = K suavizado con alpha=1/M2` (misma fórmula recursiva sobre K).
   * `J = 3*K - 2*D`.
2. **RSI(14)** estándar Wilder/RMA (`ewm(alpha=1/14, adjust=False)`), idéntico método que `ta.rsi()` de Pine
   Script y que `rsi_divergence_h4`.
3. **Umbrales de zona extrema FIJOS** (no grid, mismo criterio anti-sobreajuste): sobreventa `K<20` o
   `J<20`; sobrecompra `K>80` o `J>80`.
4. **Señal de confluencia LONG:** cruce alcista K sobre D (`K[i-1]<=D[i-1]` y `K[i]>D[i]`) ocurriendo en zona
   de sobreventa, **Y** RSI(14) confirma en la MISMA barra: `RSI[i] < 50` y `RSI[i] > RSI[i-1]` (girando al
   alza por debajo de la línea media).
5. **Señal de confluencia SHORT:** simétrico -- cruce bajista K bajo D en zona de sobrecompra, **Y**
   `RSI[i] > 50` y `RSI[i] < RSI[i-1]` (girando a la baja).
6. **Definición exacta de "confirmación" (decisión de diseño más importante de esta estrategia):** se optó
   por `RSI<50 y girando al alza` (LONG) en vez de exigir que RSI cruce literalmente el nivel 30. El cruce
   K/D ya captura el timing de sobreventa; exigir además un cruce de nivel fijo en RSI añadiría un segundo
   evento discreto que puede no coincidir nunca con el cruce KDJ (o llegar demasiado tarde si RSI nunca baja
   de 30 en pull-backs suaves), mientras que "RSI<50 y girando al alza" exige un giro de momentum genuino y
   verificable en la MISMA barra que la señal KDJ, sin ventana de espera adicional (fuente de lookahead
   implícito si no se modela con cuidado). Queda documentado explícitamente como desviación deliberada del
   punto de partida sugerido ("RSI cruza por encima de 30").
7. **Filtro de Tendencia EMA200 (`use_trend`, parametrizado por moneda en el grid):** A FAVOR de tendencia
   (estándar, no invertido como en RSI Divergencia): LONG solo si `close > EMA200`, SHORT solo si
   `close < EMA200`. Aquí la premisa es continuación de momentum tras un pull-back a zona extrema (no
   agotamiento de tendencia como en la divergencia clásica), por eso el filtro va en el sentido habitual.
8. **Entrada:** al **open de la barra siguiente** al cierre de la señal de confluencia.
9. **Gestión de Salida y Doble Guarda de Riesgo (SL/TP fijo por ATR, sin trailing -- ver nota abajo):**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), estándar del repo.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H4, se cierra a mercado.

> **Nota sobre Trailing Stop:** No se implementó. `simulate_cvd` (motor de gestión genérico reutilizado, idéntico
> patrón que RSI Divergencia/EMA Stack/MACD/CVD/Aggressor Ratio) usa SL/TP fijo por ATR + timeout, sin trailing, en
> todas las estrategias de este motor -- añadir trailing solo para esta auditoría rompería la comparabilidad de
> metodología dentro de la cartera. Queda documentado como posible extensión futura, no como limitación oculta.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{OOS} \ge 20$** y **$N_{IS} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

> **Empalme de Histórico:** `RENDERUSDT` y `POLUSDT` truncan su histórico REST de Binance a la fecha del rename de ticker (RNDR->RENDER y MATIC->POL, ambos en 2024). Se empalmó el histórico bajo el ticker legado (`RNDRUSDT`, `MATICUSDT`) antes de calcular indicadores y optimizar, para que el In-Sample de RENDER, POL use el histórico completo real disponible.

* **Timeframe auditado:** H4.
* **Histórico:** Binance/Bybit H4 (caché compartido de Squeeze/Keltner/EMA Stack/RSI Divergence en
  `scratch/data_4h/`, empalmado donde aplica).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** 2 filtro-tendencia x `sl_mult x tp_mult x dirección x timeout` = 2 x 24 =
  **48 combinaciones por moneda** (KDJ N/M1/M2 y umbrales 20/80 FIJOS, no se recorren -- ver nota de diseño
  anti-sobreajuste arriba; grid más ligero que RSI Divergencia porque KDJ/RSI no dependen de un lookback
  variable por moneda).
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **0 de 35**
  * **Monedas en Breakeven / Observación:** **1**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **19** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **15**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **+0.00 R**
  * **WR Medio Validadas:** **0.0%** | **MaxDD Medio:** **0.0 R** | **Calmar Medio:** **0.0**

---

## ✅ Replicabilidad 1:1 en Pine Script (Sin Aproximación)
KDJ no tiene función nativa en Pine Script, pero es **100% replicable** con la fórmula recursiva estándar de
la comunidad TradingView: `RSV` vía `ta.lowest(low, N)`/`ta.highest(high, N)`, y `K`/`D` vía la recursión
`K := na(K[1]) ? RSV : (RSV + (M1-1)*K[1]) / M1` (idéntica al `pd.Series(rsv).ewm(alpha=1/M1, adjust=False)`
usado en Python -- ambas son la misma recurrencia RMA). RSI(14) es `ta.rsi()` nativo, RMA/Wilder por
definición, idéntico a `compute_rsi14_wilder`. ATR(14) es `ta.atr(14)` nativo. No hay aproximación en esta
estrategia -- cualquier resultado de TradingView sobre este script es directamente comparable al backtest.

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
La auditoría de laboratorio de arriba usa el motor de simulación de `audit_strategy_engine.py` (SL/TP fijo
por ATR, sin trailing/cooldowns/filtro de régimen). Si esta estrategia pasa a estado candidato a producción,
debe repetirse con el motor honesto real (cooldowns, filtro de régimen BTC EMA200 D1 para LONGs, comisiones
reales) antes de darla por buena para dinero real -- mismo precedente que EMA Stack/Aggressor Ratio/MACD/CVD/
RSI Divergencia/Asian Range en esta cartera.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `kdj_rsi_combo_strategy_completa_0.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
