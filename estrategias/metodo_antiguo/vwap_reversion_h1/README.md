> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_1h/vwap](../../bateria_1h/vwap/).

# Estrategia: VWAP Institucional — Mean Reversion (H1)

## 📌 Descripción General
Estrategia algorítmica de **reversión a la media sobre VWAP** en velas **H1**: bandas VWAP ± k*desviación
estándar ponderada por volumen (análoga a Bollinger, pero centrada en el precio medio ponderado por volumen
en vez de una SMA). Fila #33 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`, categoría *Mean
Reversion*, veredicto Notion histórico: ❌ *Descartada* (sin script recuperado, sin ninguna nota adicional de
contexto). No hay script Python recuperado: se construyó desde cero siguiendo la interpretación estándar de
mean-reversion sobre VWAP, adaptada obligatoriamente al universo de 35 monedas de
`estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa"). Usa el caché H1 estándar del repo
(`scratch/data_1h/`, ya incluye volumen), sin necesidad del caché H1-Futures de `taker_buy_base` que usan
CVD Divergence/Aggressor Ratio/OI+CVD.

---

## ⚙️ Reglas de Operación
1. **VWAP:** de **sesión diaria** (ancla 00:00 UTC, reset cada día), `typical_price=(H+L+C)/3`,
   `VWAP = cumsum(tp*volume)/cumsum(volume)` reiniciado en cada frontera de día -- ver "Decisión de Ancla
   VWAP" más abajo.
2. **Bandas VWAP:** `VWAP ± k * stdev`, con `stdev = sqrt(E[tp²] - E[tp]²)` ponderada por volumen y
   acumulada intra-sesión (misma fórmula del indicador "VWAP con bandas de desviación estándar" estándar de
   TradingView). `k` parametrizable en el grid: {1.5, 2.0, 2.5}.
3. **Señal LONG (al cierre de la barra N, sin lookahead):** el precio toca/cruza por debajo de la banda
   inferior (`low <= banda_inferior`) y **cierra de vuelta por encima de ella** (`close > banda_inferior`)
   -- reversión confirmada al cierre, no un simple toque intrabar.
4. **Señal SHORT:** simétrico en la banda superior (`high >= banda_superior` y `close < banda_superior`).
5. **Filtro de Tendencia EMA(200) (opcional por moneda, `use_trend`):** LONG solo si `close >= EMA200`,
   SHORT solo si `close <= EMA200` -- en mean-reversion institucional se usa para evitar comprar el dip en
   una tendencia bajista muy fuerte o vender el rally en una alcista muy fuerte (operar a favor del régimen
   macro, reversión solo táctica dentro de él).
6. **Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** siempre `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit — dos variantes probadas en el grid por moneda (`tp_mode`):**
     * `'atr'`: nivel fijo `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`, igual que el resto de estrategias del repo.
     * `'vwap'`: dinámico -- se cierra cuando el precio vuelve a tocar el VWAP de la barra actual (la propia
       tesis de la estrategia: "el precio revierte a la media"). Solo se activa si el VWAP se movió a favor
       de la posición desde la entrada (evita cerrar en pérdida contra un VWAP que se alejó).
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), NO media simple.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H1, se cierra a mercado.

### Decisión de Ancla VWAP (Sesión Diaria UTC vs. Rolling N Barras)
Se eligió **VWAP de sesión diaria con ancla a las 00:00 UTC**, reiniciado cada día, en vez de un VWAP
"rolling" sobre una ventana fija de N barras. Motivo: (1) es la interpretación institucional estándar de
"VWAP" -- el rolling de N barras es en realidad una media móvil ponderada por volumen, un indicador distinto
con otro nombre habitual (VWMA); (2) Pine Script v6 tiene `ta.vwap()` nativo con reset de sesión diario por
defecto, lo que permite una réplica de alta fidelidad en TradingView (ver nota Pine más abajo) -- un rolling
de N barras habría exigido una aproximación manual en ambos lados sin ganar nada a cambio; (3) el enunciado
del encargo ofrecía ambas opciones explícitamente y pedía justificar la elegida.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{OOS} \ge 20$** y **$N_{IS} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

* **Timeframe auditado:** H1.
* **Histórico:** Binance spot H1 completo por par (`scratch/data_1h/`, caché estándar del repo).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `k_band x trend_filter` = 3x2 = 6 señales precalculadas (vectorizadas);
  `sl_mult x [tp_mode/tp_mult] x dirección x timeout` = 2 x 3 x 3 x 2 = 36 combinaciones de gestión por
  señal -> **216 combinaciones por moneda** (banda ligeramente ampliada vs. las 192 de otras estrategias del
  repo para poder probar las dos variantes de TP -- ATR fijo y VWAP dinámico -- pedidas en el encargo).
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **0 de 35**
  * **Monedas en Breakeven / Observación:** **0**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **1** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **34**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **+0.00 R**
  * **WR Medio Validadas:** **0.0%** | **MaxDD Medio:** **0.0 R** | **Calmar Medio:** **0.0**

---

## 🟠 Nota sobre Paridad Pine Script: VWAP Nativo vs. Bandas Manuales
Pine Script v6 **sí** expone `ta.vwap()` nativo (a diferencia de CVD/Aggressor Ratio, que necesitan
aproximar `taker_buy_base_asset_volume`), con reset de sesión diario por defecto -- comportamiento que
debería coincidir con el ancla 00:00 UTC del backtest de Python siempre que la sesión/huso horario del
gráfico en TradingView esté en UTC (el caso habitual para pares de cripto 24/7 en Binance). El `.pine`
generado usa `ta.vwap(hlc3)` como línea de referencia (paridad de fuente 1:1, ya que Pine tiene acceso al
mismo `volume` real por vela que Python), pero **las bandas de desviación estándar se recalculan a mano**
con acumuladores reseteados por sesión (`var` + `time("D")`), replicando exactamente la fórmula ponderada
por volumen del backtest (`var = E[tp²]-E[tp]²`) en vez de apoyarse en el overload de bandas de `ta.vwap()`,
cuya fórmula interna exacta no está documentada públicamente con certeza -- se prefirió una implementación
manual verificable a una aproximación no auditable. Si el huso horario del gráfico en TradingView se cambia
de UTC, el reset diario de `ta.vwap()`/`time("D")` se desplazaría respecto al ancla 00:00 UTC de Python,
una diferencia conocida y documentada, no un bug.

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
La auditoría de laboratorio de arriba usa el motor de simulación de `audit_strategy_engine.py` (SL/TP por
ATR o VWAP dinámico, sin trailing/cooldowns/filtro de régimen adicional). Si la estrategia alcanza monedas
VALIDADAS, el resultado con el **motor honesto** real de producción (cooldowns, filtro de régimen BTC
EMA200 D1, comisiones reales) debería verificarse aparte antes de activarla en `crypto_commands.py` --
precedente: en sesiones previas de auditoría, varias estrategias que pasaron el laboratorio no sobrevivieron
el motor honesto (Asian Range Breakout marginal, CVD Divergence y MACD Histograma no sobrevivieron).

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `vwap_reversion_strategy_completa_0.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
