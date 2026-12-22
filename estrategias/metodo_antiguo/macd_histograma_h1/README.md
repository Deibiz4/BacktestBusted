> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_1h/macd_hist](../../bateria_1h/macd_hist/).

# Estrategia: MACD Histograma Momentum (H1)

> [!CAUTION]
> **Veredicto final: 🔴 DESCARTADA.** Solo 1 de 35 monedas (SUI) validó en laboratorio (2.9%), y esa única
> moneda no sobrevive de forma robusta el motor honesto (rentable en 1 de 3 variantes, ver sección de abajo
> y `analisis/metodo_antiguo/RETEST_HONESTO_MACD_2026_08.md`). No se activa en el bot de producción.

## 📌 Descripción General
Estrategia algorítmica de **momentum de tendencia** en velas **H1**, basada en el indicador clásico MACD
(Moving Average Convergence Divergence, EMA12/EMA26/señal EMA9) con **filtro de línea cero** obligatorio.
Fila #37 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`. Nota de Notion (único rastro previo):
*"FAIL: MACD hist cross + zero line filter H1. BTC OOS N=133 WR=41.4% PF=1.18. Mejor de los tecnicos crypto
pero no llega a 1.4"* -- es decir, en un test exploratorio previo (solo BTC, umbral de aceptación antiguo
PF>=1.4, distinto al de este repo) fue el mejor de varios indicadores técnicos clásicos probados, aunque no
llegó a ese umbral. Bajo el Filtro de Riesgo Institucional v2 de este repo el umbral es **PF_OOS>=1.10**, así
que ese PF=1.18 lo habría superado si N/WR/MaxDD/Calmar también cumplían -- por eso se re-audita con
seriedad sobre las 35 monedas del universo estándar, sin descartarla de entrada. No hay script Python
recuperado: se construyó desde cero, adaptada obligatoriamente al universo de 35 monedas de
`estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa").

---

## ⚙️ Reglas de Operación
1. **MACD estándar:** `EMA12(close) - EMA26(close) = macd_line`; `signal_line = EMA9(macd_line)`;
   `hist = macd_line - signal_line`.
2. **Señal de Entrada (al cierre de la barra N, sin lookahead), parametrizada por moneda (`signal_mode`):**
   * **`zero_cross`:** el histograma cruza sobre/bajo su propio cero (equivalente exacto al cruce
     `macd_line`/`signal_line`).
   * **`ma_cross`:** el histograma cruza sobre/bajo su propia SMA corta (`hist_ma_len` en {5, 9}).
3. **Filtro de Línea Cero (OBLIGATORIO, no es parámetro de grid -- coincide con la nota de Notion "zero line
   filter"):** solo se admite **LONG si `macd_line > 0`** (momentum alcista confirmado); solo se admite
   **SHORT si `macd_line < 0`** (momentum bajista confirmado).
4. **Filtro de Tendencia EMA(200) (opcional por moneda, `use_trend`):** LONG solo si `close >= EMA200`,
   SHORT solo si `close <= EMA200`.
5. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
6. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), estándar del repo.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H1, se cierra a mercado.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{OOS} \ge 20$** y **$N_{IS} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

* **Timeframe auditado:** H1.
* **Histórico:** Binance spot H1 completo por par (`scratch/data_1h/`, caché estándar del repo, sin
  necesidad de `taker_buy_base_asset_volume` -- el MACD solo usa el precio de cierre).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `signal_mode x hist_ma_len x trend_filter` = 2x2x2 = 8 señales precalculadas
  (vectorizadas; `hist_ma_len` es irrelevante para `zero_cross`, solo aplica a `ma_cross`); `sl_mult x
  tp_mult x dirección x timeout` = 2x2x3x2 = 24 combinaciones de gestión por señal -> **192 combinaciones
  por moneda** (mismo presupuesto que CVD Divergence / Aggressor Ratio).
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **1 de 35**
  * **Monedas en Breakeven / Observación:** **1**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **0** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **33**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **+18.47 R**
  * **WR Medio Validadas:** **48.0%** | **MaxDD Medio:** **6.78 R** | **Calmar Medio:** **2.72**

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
La auditoría de laboratorio de arriba usa el motor de simulación de `audit_strategy_engine.py` (SL/TP fijo
por ATR, sin trailing/cooldowns/filtro de régimen). El resultado con el **motor honesto** real de producción
(cooldowns 12h/24h, filtro de régimen BTC EMA200 D1 para LONGs, comisiones reales) está en
`analisis/metodo_antiguo/RETEST_HONESTO_MACD_2026_08.md` -- no se da por buena esta estrategia solo con el resultado de
laboratorio.

**Resultado del motor honesto (SUI, única moneda VALIDADA), 3 variantes:**

| Variante | N | PF | R total |
|---|---:|---:|---:|
| Sin defensas (solo trailing 3%) | 586 | 0.91 | -22.4 |
| Con defensas (trailing + cooldowns + régimen BTC) | 477 | 0.92 | -15.6 |
| Con defensas, sin trailing | 422 | 1.12 | +28.5 |

Solo la variante sin trailing es rentable, y solo levemente por encima del umbral institucional
(PF_OOS>=1.10). El trailing de 3% (parte estándar del motor de producción) convierte el resultado en
perdedor. Con una sola moneda dependiente de desactivar una defensa estándar, no hay base suficiente para
recomendar esta estrategia en vivo.

---

## 🧭 Veredicto: DESCARTADA, no se activa en el bot
De las 35 monedas del universo estándar, solo **SUI** superó el Filtro de Riesgo Institucional v2 de
laboratorio (2.9% de validación, la tasa más baja del catálogo junto con CVD Divergence), y esa única moneda
no sobrevive el motor honesto de forma robusta (rentable en 1 de 3 variantes). No se toca `crypto_commands.py`
ni `FINANCED_FAMILIES`. Detalle completo, contraste con la nota de Notion original (BTC, que en esta
re-auditoría quedó descartada en laboratorio con PF_OOS=0.92) y desgloses por variante en
`analisis/metodo_antiguo/RETEST_HONESTO_MACD_2026_08.md`.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `macd_histograma_strategy_completa_1.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
