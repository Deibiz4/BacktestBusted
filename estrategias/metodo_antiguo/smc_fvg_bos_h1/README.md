> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# Estrategia: SMC — Fair Value Gap + Break of Structure en Altcoins Mid-Cap (H1)

## 📌 Descripción General
Estrategia algorítmica de **Smart Money Concepts (SMC)** en velas **H1**, basada en dos primitivas
clásicas de análisis de estructura de precio: **Break of Structure (BOS)** y **Fair Value Gap (FVG)**.
Fila #25 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md` ("SMC FVG + BOS en Altcoins
Mid-Cap"), veredicto Notion histórico: ❌ Descartada -- **sin script Python recuperado** (solo el
nombre en el export de Notion, sin rastro de implementación ni resultados previos). Se construyó
desde cero siguiendo la interpretación estándar de SMC sobre velas OHLCV puras (sin datos de order
flow), adaptada obligatoriamente al universo de 35 monedas de `estrategias/watchlist_maestro.json`
(SKILL.md, "Adaptación Forzosa") -- el nombre original ("Altcoins Mid-Cap") sugiere un subconjunto,
pero se audita sobre las 35 monedas maestras completas, igual que el resto de estrategias del repo.

A diferencia de CVD Divergence y Aggressor Ratio (que dependen de `taker_buy_base_asset_volume`,
un campo que Pine Script no expone), FVG+BOS es **100% price-action** (solo OHLC) -- esto significa
que el `.pine` generado **sí es una réplica exacta 1:1** del backtest de Python, sin aproximaciones.

---

## ⚙️ Reglas de Operación
1. **Break of Structure (BOS):** ruptura del swing high/low de las últimas `bos_lookback` barras
   previas (parametrizable, grid `10`/`20`) -- `close > max(high, bos_lookback barras)` confirma
   BOS alcista; `close < min(low, bos_lookback barras)` confirma BOS bajista.
2. **Fair Value Gap (FVG):** gap de ineficiencia de 3 velas -- `high[i-2] < low[i]` -> FVG alcista
   (`top=low[i]`, `bottom=high[i-2]`); `low[i-2] > high[i]` -> FVG bajista (`top=low[i-2]`,
   `bottom=high[i]`).
3. **Señal de Entrada (al cierre de la barra N, sin lookahead):**
   * **LONG:** hubo un BOS alcista dentro de las últimas `fvg_window` barras (grid `20`/`40`) **y**
     el precio retrocede y toca (`low<=top` y `high>=bottom`) un FVG alcista no mitigado, formado
     también dentro de esas últimas `fvg_window` barras.
   * **SHORT:** simétrico (BOS bajista + FVG bajista).
   * Un FVG se consume (deja de estar disponible) tras el primer toque, o se descarta si expira
     (más de `fvg_window` barras desde que se formó) o si el precio lo atraviesa por completo sin
     tocarlo primero (estructura invalidada).
   * **Filtro de Tendencia EMA(200) (por moneda, `use_trend`):** LONG solo si `close >= EMA200`,
     SHORT solo si `close <= EMA200`.
4. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
5. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), estándar del repo.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H1, se cierra a mercado.

### Decisiones de Implementación No Triviales (documentadas explícitamente)
* **Detección de FVG/BOS vía bucle con estado, no vectorizado puro:** a diferencia de otras
  estrategias del repo (CVD, Aggressor Ratio) cuya señal es una condición instantánea vectorizable,
  aquí la señal depende de **estado persistente** (qué FVGs siguen activos/no mitigados, cuándo fue
  el último BOS) -- se implementó como un único bucle `O(n)` por combinación de grid, manteniendo
  listas de FVGs activos, igual de determinista y sin lookahead que el resto del motor (todas las
  variables usadas en la barra `i` provienen de datos hasta el cierre de `i`).
* **Regla de "un solo toque" por FVG:** el primer contacto de precio con la zona del FVG lo consume
  (se elimina de la lista de activos), sea o no que dispare una señal (si el BOS asociado ya había
  expirado). Esto evita que un mismo FVG genere señales repetidas en toques sucesivos, coherente con
  la interpretación estándar de SMC ("el mercado rellena parcialmente el hueco y continúa").
* **Universo "Altcoins Mid-Cap" ignorado, se usa el universo maestro completo:** el nombre de Notion
  sugiere un subconjunto de altcoins de capitalización media, pero no hay lista explícita recuperada
  -- se aplica la Adaptación Forzosa del SKILL.md y se audita sobre las 35 monedas completas
  (incluyendo BTC/ETH, que no son "mid-cap", pero el protocolo exige universo inmutable).

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{OOS} \ge 20$** y **$N_{IS} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

* **Timeframe auditado:** H1.
* **Histórico:** Binance Futures (fapi) H1 completo disponible por par (caché compartido con
  CVD Divergence / Aggressor Ratio en `scratch/data_1h_futures_cvd/`, solo columnas OHLCV).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `bos_lookback x fvg_window x trend_filter` = 2x2x2 = 8 señales
  precalculadas; `sl_mult x tp_mult x dirección x timeout` = 2x2x3x2 = 24 combinaciones de gestión
  por señal -> **192 combinaciones por moneda** (mismo presupuesto que CVD/Aggressor Ratio, recorte
  deliberado por presupuesto de tiempo, documentado igual que esas auditorías).
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **0 de 35**
  * **Monedas en Breakeven / Observación:** **0**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **0** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **35**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **+0.00 R**
  * **WR Medio Validadas:** **0.0%** | **MaxDD Medio:** **0.0 R** | **Calmar Medio:** **0.0**

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `smc_fvg_bos_strategy_completa_0.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS -- réplica exacta del backtest de Python (sin aproximaciones, estrategia 100% price-action).
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
