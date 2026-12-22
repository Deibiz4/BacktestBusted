> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_3/cvd_real](../../bateria_3/cvd_real/).

# Estrategia: CVD Divergence — H1

## 📌 Descripción General
Estrategia algorítmica de divergencia entre precio y **Cumulative Volume Delta (CVD)** en velas **H1**.
CVD = `cumsum(2*taker_buy_base_asset_volume - volume)`, calculado directamente desde el campo
`taker_buy_base_asset_volume` de los klines de **Binance Futures** (`fapi.binance.com`) -- no requiere
descargar aggTrades. Recuperada de `scripts/divisas/backtest_cvd_divergence.py` (prototipo perdido y
reencontrado, probado originalmente solo en BTC/ETH/SOL) y adaptada obligatoriamente al universo de
35 monedas de `estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa").

---

## ⚙️ Reglas de Operación
1. **CVD:** `delta = 2*taker_buy_base - volume`; `CVD = cumsum(delta)` desde el inicio del histórico cacheado.
2. **Señal de Entrada (al cierre de la barra N, sin lookahead):**
   * **Divergencia bajista -> SHORT:** precio sube `> min_move` en `lookback` barras, pero CVD baja.
   * **Divergencia alcista -> LONG:** precio baja `> min_move` en `lookback` barras, pero CVD sube.
   * **Filtro de Tendencia EMA(200) (por moneda, `use_trend`):** SHORT solo si `close >= EMA200`
     (distribución en zona alta); LONG solo si `close <= EMA200` (acumulación en zona baja).
3. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
4. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), NO media simple.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H1, se cierra a mercado.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{OOS} \ge 20$** y **$N_{IS} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador (ver incidente de sobreajuste documentado más abajo).

* **Timeframe auditado:** solo **H1** (no H4). El prototipo original probó ambos sobre BTC/ETH/SOL; H1
  tuvo mejor PF_OOS medio (1.157 vs 1.109) en esa muestra reducida. Decisión documentada para no duplicar
  el grid de 35 monedas en dos timeframes por presupuesto de tiempo.
* **Histórico:** Binance Futures (fapi) H1 completo disponible por par (caché separado en
  `scratch/data_1h_futures_cvd/`, para no pisar los CSV OHLCV-only de `scratch/data_1h/` usados por
  Asian Range Breakout).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `lookback x min_move x trend_filter` = 2x2x2 = 8 señales precalculadas
  (vectorizadas); `sl_mult x tp_mult x dirección x timeout` = 2x2x3x2 = 24 combinaciones de gestión por
  señal -> **192 combinaciones por moneda** (mismo orden de magnitud que Keltner H4, recorte deliberado
  por presupuesto de tiempo, documentado igual que en esa auditoría).
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **1 de 35**
  * **Monedas en Breakeven / Observación:** **3**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **0** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **31**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **+10.44 R**
  * **WR Medio Validadas:** **58.8%** | **MaxDD Medio:** **4.41 R** | **Calmar Medio:** **2.36**

---

## 🔴 Limitación Conocida del Pine Script: CVD es una Aproximación
Pine Script v6 **no expone** `taker_buy_base_asset_volume` por vela (ese campo solo existe en la respuesta
REST de klines de Binance, usada en el backtest de Python real). El `.pine` generado aproxima el signo del
delta con la dirección de la vela (`close >= open -> compra dominante`), que es la aproximación estándar de
CVD intravela cuando no hay datos reales de order flow. **Esto significa que el Pine Script en TradingView
no es una réplica exacta del backtest de Python** que respalda las métricas de esta memoria (el backtest
usa el CVD real de Binance Futures). Cualquier resultado de TradingView sobre este `.pine` debe tratarse
como orientativo, no como validación adicional. La ejecución real en vivo (vía `crypto_commands.py`, si se
llega a activar) debe seguir usando el CVD real calculado en Python, no la aproximación de Pine.

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
La auditoría de laboratorio de arriba usa el motor de simulación de `audit_strategy_engine.py` (SL/TP
fijo por ATR, sin trailing/cooldowns/filtro de régimen). El resultado con el **motor honesto** real de
producción (cooldowns 12h/24h, filtro de régimen BTC EMA200 D1 para LONGs, comisiones reales) está en
`analisis/metodo_antiguo/RETEST_HONESTO_CVD_DIVERGENCE_2026_08.md` -- no se da por buena esta estrategia solo con el
resultado de laboratorio (precedente: en la sesión de auditorías de 2026-08-27, Asian Range Breakout no
sobrevivió el motor honesto y Squeeze quedó marginal).

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `cvd_divergence_strategy_completa_1.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
