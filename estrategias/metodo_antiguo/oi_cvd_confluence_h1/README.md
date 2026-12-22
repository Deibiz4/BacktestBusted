> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# Estrategia: Open Interest + CVD Confluencia — H1

## 📌 Descripción General
Estrategia de order flow que combina **Open Interest (OI) real** de Binance Futures con **CVD
(Cumulative Volume Delta)**. Nota de Notion (fila #2 del tablero de 100 estrategias): "La combinación
OI + CVD es el setup de order flow más robusto en crypto. Cuando ambos se alinean, la probabilidad de
continuación es alta. Cuando divergen, es señal de trampa." Recuperada de
`scripts/divisas/backtest_oi_cvd_confluence.py` (el prototipo original no tenía acceso a OI real -- usaba
"volumen acumulado" como proxy declarado explícitamente en su propio código como "Simplificado", y solo
probó BTC/ETH/SOL) y adaptada obligatoriamente al universo de 35 monedas de
`estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa").

---

## 🔴 LIMITACIÓN CRÍTICA DE DATOS — LÉASE ANTES QUE CUALQUIER MÉTRICA DE ESTA MEMORIA
El endpoint de Open Interest histórico de Binance Futures
(`fapi.binance.com/futures/data/openInterestHist`) **solo retiene ~30 días de historia**, para
**cualquier símbolo y cualquier periodo** de agregación. Se verificó empíricamente antes de auditar:

* Un `startTime` anterior a la ventana disponible devuelve `HTTP 400 {"code":-1130,"msg":"parameter
  'startTime' is invalid"}` -- no es un vacío silencioso, es un rechazo explícito de la API.
* Se descargó OI H1 para las 35 monedas del watchlist maestro: **las 35 devolvieron exactamente el mismo
  rango**, `2026-07-27 11:00 UTC -> 2026-08-27 10:00 UTC` (**31.0 días, 744 velas H1**). No es un problema
  de una moneda puntual sin datos -- es un límite duro de la plataforma para todo el universo.

**Consecuencia metodológica:** el protocolo estándar de `SKILL.md` (IS = todo el histórico previo, OOS =
últimos 365 días móviles) **es imposible de ejecutar** para el componente de OI -- no existen 365 días de
OI real que descargar. Se adaptó la partición temporal de la única forma honesta posible: la ventana real
de ~31 días se parte en dos mitades contiguas (**~15.5 días IS, ~15.5 días OOS**), seleccionando parámetros
por moneda SOLO con las métricas IS (misma disciplina anti-sobreajuste que el resto del catálogo). El CVD
(que sí tiene histórico completo, vía `scratch/data_1h_futures_cvd/`) se recorta al mismo rango que el OI
porque la señal exige ambos simultáneamente -- no aporta nada tener CVD de 7 años si el OI solo cubre 31
días.

Con ventanas de ~360 velas H1 por lado, se anticipó (y se confirma más abajo) que la gran mayoría de las
35 monedas caería en **MUESTRA INSUFICIENTE** (N_IS<30 o N_OOS<20) del Filtro de Riesgo Institucional v2
-- no es un fallo del motor de auditoría, es la consecuencia directa y honesta de la limitación de datos.
**No se fabricó ningún número para compensar esta limitación.**

---

## ⚙️ Reglas de Operación
1. **OI:** `sumOpenInterest` real por vela H1, directamente del endpoint de OI histórico de Binance Futures.
2. **CVD:** `delta = 2*taker_buy_base - volume`; `CVD = cumsum(delta)` (recortado al rango de OI disponible).
3. **Señal de Entrada (al cierre de la barra N, sin lookahead):**
   * **LONG (confluencia alcista):** OI creciente en `oi_window` barras (posiciones acumulando) Y CVD
     creciente en `cvd_window` barras (presión compradora).
   * **SHORT (confluencia bajista):** OI creciente en `oi_window` barras Y CVD decreciente en `cvd_window`
     barras (presión vendedora).
   * **Sin señal:** OI decreciente (posiciones cerrando = debilidad, según la lógica original de Notion).
4. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
5. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), NO media simple.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H1, se cierra a mercado.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico (adaptado por limitación de datos, ver sección roja arriba):** partición IS/OOS =
> mitad de la única ventana de ~31 días de OI real disponible, **no** los 365 días estándar del resto del
> catálogo. Se exige igualmente **$N_{OOS} \ge 20$** y **$N_{IS} \ge 30$** para admitir un activo --
> el listón de calidad NO se rebajó, solo la ventana temporal disponible es mucho más corta.
> **Selección de parámetros por moneda SOLO con métricas IS.**

* **Timeframe auditado:** H1 (impuesto por la granularidad del endpoint de OI).
* **Histórico:** OI real ~31 días (`scratch/data_1h_futures_oi/`, caché nuevo y separado, no pisa
  `scratch/data_1h_futures_cvd/` de CVD Divergence ni las cachés OHLCV de las otras 5 estrategias) + CVD
  recortado al mismo rango.
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `oi_window x cvd_window` = 3x3 = 9 señales precalculadas (vectorizadas);
  `sl_mult x tp_mult x dirección x timeout` = 2x2x3x2 = 24 combinaciones de gestión por señal ->
  **216 combinaciones por moneda**. Gate de optimización rebajado a `N_IS >= 5` (en vez de 30) SOLO para
  poder reportar el mejor intento real por moneda pese a la muestra pequeña -- el veredicto final sigue
  exigiendo el listón completo de N_IS>=30/N_OOS>=20 del Filtro de Riesgo Institucional v2.
* **Resultados Test Ciego Out-of-Sample (~15.5 días, ventana única disponible):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **0 de 35**
  * **Monedas en Breakeven / Observación:** **0**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **7** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **28**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **+0.00 R**
  * **WR Medio Validadas:** **0.0%** | **MaxDD Medio:** **0.0 R** | **Calmar Medio:** **0.0**

---

## 🔴 Limitación Conocida del Pine Script
* **CVD:** Pine Script v6 no expone `taker_buy_base_asset_volume` por vela; el `.pine` generado aproxima
  el signo del delta con la dirección de la vela (`close>=open -> compra dominante`), misma aproximación
  que el Pine de CVD Divergence.
* **Open Interest:** TradingView expone históricos de OI para pares líquidos de Binance Futures vía el
  ticker sufijo `_OI` (p.ej. `BINANCE:BTCUSDT.P_OI`), usado en el `.pine` generado con
  `request.security(..., ignore_invalid_symbol = true)`. **No todas las 35 monedas del universo tienen
  necesariamente ese feed disponible en TradingView** -- si no existe, `open_interest` queda `na` y el
  activo simplemente no genera señales en ese gráfico. El backtest de Python (respaldo real de todas las
  métricas de esta memoria) usa el OI real de la API REST de Binance para las 35 monedas, confirmado
  disponible. Cualquier resultado de TradingView sobre este `.pine` debe tratarse como orientativo.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `oi_cvd_confluence_strategy_completa_0.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
