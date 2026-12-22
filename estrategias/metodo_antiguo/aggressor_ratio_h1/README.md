> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_3/agresor_real](../../bateria_3/agresor_real/).

# Estrategia: Aggressor Ratio — Buy/Sell Volume Ratio (H1)

## 📌 Descripción General
Estrategia algorítmica de **momentum de continuación de flujo de órdenes** en velas **H1**, basada en el
"Taker Buy/Sell Volume Ratio" disponible directamente en el endpoint `/api/v3/klines` (y su equivalente en
`fapi.binance.com` para Futures) de Binance vía el campo `taker_buy_base_asset_volume` -- REST puro, sin
necesidad de websocket ni aggTrades. Fila #3 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`
(único rastro previo: un test exploratorio de 60 días / top-50 monedas / TP-SL fijos 12%-6% en
`documentacion/RESULTADOS_ORDERFLOW_CRYPTO.md`, sección 1 -- no es una auditoría rigurosa, solo una pista).
No hay script Python recuperado: se construyó desde cero siguiendo el patrón de
`estrategias/metodo_antiguo/cvd_divergence_h1/` (auditada el mismo día), reutilizando su caché H1-Futures
(`scratch/data_1h_futures_cvd/`, mismo campo `taker_buy_base`) y adaptada obligatoriamente al universo de
35 monedas de `estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa").

A diferencia de CVD Divergence (que busca divergencia precio/CVD, una señal de posible reversión), Aggressor
Ratio es una estrategia de **continuación de momentum**: presión compradora (o vendedora) sostenida durante
varias velas seguidas se interpreta como señal de continuación en esa dirección, no de agotamiento.

---

## ⚙️ Reglas de Operación
1. **Ratio Agresor:** `ratio = taker_buy_base_asset_volume / volume` por vela (0.5 si volume=0).
2. **Señal de Entrada (al cierre de la barra N, sin lookahead):**
   * **`ratio > threshold` durante `n_consec` velas seguidas -> LONG** (compra agresiva sostenida).
   * **`ratio < (1 - threshold)` durante `n_consec` velas seguidas -> SHORT** (venta agresiva sostenida).
   * **Filtro de Tendencia EMA(200) (por moneda, `use_trend`):** LONG solo si `close >= EMA200`, SHORT solo
     si `close <= EMA200` (alineación con tendencia, no contra-tendencia -- coherente con ser una señal de
     continuación de momentum, no de reversión).
3. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
4. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), NO media simple -- el test
     exploratorio previo usaba TP/SL fijos en % (12%/6%); el estándar de este repo es SL/TP dinámico por
     ATR, tratado como parámetro de grid (`sl_mult`, `tp_mult`) igual que las demás estrategias del repo.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H1, se cierra a mercado.

### Decisión de Timeframe (M15 -> H1)
El tablero de 100 estrategias registra esta idea originalmente en M15. Se auditó en **H1** en su lugar,
reutilizando íntegramente el caché H1-Futures ya descargado para CVD Divergence (`taker_buy_base` por vela,
35 monedas, mismo día), evitando una descarga nueva de M15 por presupuesto de tiempo. Documentado
explícitamente como desviación deliberada, no oculta.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{OOS} \ge 20$** y **$N_{IS} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

* **Timeframe auditado:** H1 (ver decisión arriba).
* **Histórico:** Binance Futures (fapi) H1 completo disponible por par (caché compartido con CVD Divergence
  en `scratch/data_1h_futures_cvd/`).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `threshold x n_consec x trend_filter` = 2x2x2 = 8 señales precalculadas
  (vectorizadas); `sl_mult x tp_mult x dirección x timeout` = 2x2x3x2 = 24 combinaciones de gestión por
  señal -> **192 combinaciones por moneda** (mismo presupuesto que CVD Divergence, recorte deliberado por
  presupuesto de tiempo, documentado igual que esa auditoría).
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **3 de 35**
  * **Monedas en Breakeven / Observación:** **2**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **5** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **25**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **+42.99 R**
  * **WR Medio Validadas:** **51.6%** | **MaxDD Medio:** **5.28 R** | **Calmar Medio:** **3.02**

---

## 🔴 Limitación Conocida del Pine Script: Ratio Agresor es una Aproximación
Pine Script v6 **no expone** `taker_buy_base_asset_volume` por vela (ese campo solo existe en la respuesta
REST de klines de Binance, usada en el backtest de Python real -- misma limitación documentada en
`estrategias/metodo_antiguo/cvd_divergence_h1/README.md`). El `.pine` generado aproxima el ratio de agresor intravela con
la posición del cierre dentro del rango de la vela, `(close-low)/(high-low)`, una aproximación estándar de
presión compradora intrabar cuando no hay datos reales de order flow. **Esto significa que el Pine Script en
TradingView no es una réplica exacta del backtest de Python** que respalda las métricas de esta memoria.
Cualquier resultado de TradingView sobre este `.pine` debe tratarse como orientativo, no como validación
adicional. La ejecución real en vivo (vía `crypto_commands.py`, si se llega a activar) debe seguir usando el
ratio real calculado en Python desde `taker_buy_base_asset_volume`, no la aproximación de Pine.

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
La auditoría de laboratorio de arriba usa el motor de simulación de `audit_strategy_engine.py` (SL/TP
fijo por ATR, sin trailing/cooldowns/filtro de régimen). El resultado con el **motor honesto** real de
producción (cooldowns 12h/24h, filtro de régimen BTC EMA200 D1 para LONGs, comisiones reales) está en
`analisis/metodo_antiguo/RETEST_HONESTO_AGGRESSOR_RATIO_2026_08.md` -- no se da por buena esta estrategia solo con el
resultado de laboratorio (precedente: en la sesión de auditorías de 2026-08-27, Asian Range Breakout no
sobrevivió el motor honesto, Squeeze quedó marginal, y CVD Divergence tampoco sobrevivió).

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `aggressor_ratio_strategy_completa_3.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
