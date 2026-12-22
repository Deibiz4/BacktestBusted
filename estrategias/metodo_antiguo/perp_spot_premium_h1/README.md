> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_3/prima_perp_spot](../../bateria_3/prima_perp_spot/).

# Estrategia: Perp vs Spot Premium (Mark Price Divergence) — H1

## 📌 Descripción General
Estrategia estadística/quant de **mean-reversion sobre el basis perp-spot** en velas **H1**. Fila #12 del
tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`. Veredicto Notion histórico: "Descartada" -- sin script
Python recuperado, ningún rastro cuantitativo previo. Se construyó desde cero, adaptada obligatoriamente al
universo de 35 monedas de `estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa"), con la
excepción documentada de HYPE (ver abajo).

`premium = (precio_perp_futures - precio_spot) / precio_spot`. Se usa directamente el endpoint
`fapi.binance.com/fapi/v1/premiumIndexKlines` de Binance Futures, que da klines OHLC reales del premium
index (mark price vs index price) por vela H1 -- fuente oficial de Binance, no un cálculo manual restando
dos descargas independientes de Spot y Futures.

---

## ✅ Verificación de Retención de Datos (paso obligatorio antes de auditar)
Antes de correr cualquier número, se verificó si `premiumIndexKlines` sufre la misma limitación de ~30 días
que **Open Interest**. Se probó `startTime` con 2019-09-01, 2020-01-01, 2020-06-01 y
2021-01-01 en BTCUSDT:

* `2019-09-01` -> `[]` (vacío, contrato aún no listado).
* `2020-01-01` -> velas reales devueltas (`premium_open/high/low/close` con valores no nulos).
* `2020-06-01` y `2021-01-01` -> igualmente velas reales.

**Conclusión: `premiumIndexKlines` retiene histórico completo desde el lanzamiento del contrato, NO ~30
días.** No es la misma limitación que Open Interest -- el protocolo estándar de `SKILL.md` (IS = todo el
histórico previo, OOS = últimos 365 días móviles) **sí aplica sin adaptación** a esta estrategia. Se
descargó el histórico completo de premium para las 35 monedas del watchlist (script ad-hoc
`scratch/download_premium_index.py`, mismo patrón de descarga masiva fuera del motor que usan
CVD/OI+CVD), cacheado en `scratch/data_1h_futures_premium/`.

---

## 🟡 Adaptación de Universo: 34/35 monedas (excluida HYPE)
`watchlist_maestro.json` declara HYPE con `exchange: "bybit"`. Se confirmó vía
`GET /api/v3/exchangeInfo` de Binance que **HYPE no tiene mercado Spot en Binance** (sí tiene contrato
perpetuo en Binance Futures -- por eso existe su caché en `scratch/data_1h_futures_cvd/`, reutilizado por
CVD/Aggressor/OI+CVD). El premium exige un par Spot+Futures simultáneo en el **mismo exchange** para ser
comparable (el `premiumIndexKlines` de Binance ya usa un index price multi-exchange como referencia, pero
sin Spot de Binance no hay forma de validar ni operar el par en la práctica del bot). **HYPE queda excluida
del universo de esta auditoría**, documentado explícitamente, no descartada en silencio.

---

## ⚙️ Reglas de Operación
1. **Premium/Basis:** `premium = (precio_perp - precio_spot) / precio_spot`, tomado directamente de
   `premiumIndexKlines` (OHLC real por vela H1, no derivado).
2. **Bandas:** `SMA(premium, ma_len) ± k * STD(premium, ma_len)` (`ma_len` y `k` parametrizables en el
   grid).
3. **Traducción de la señal (la parte menos obvia de la estrategia):** el premium es una señal de
   mean-reversion sobre el SPREAD perp-spot, **NO** una señal direccional sobre el precio del activo en sí.
   * **Premium anormalmente NEGATIVO** (el perp cotiza barato respecto al spot -- típicamente exceso de
     posicionamiento corto/liquidaciones en el perp) -> se espera que el premium **suba** de vuelta hacia
     la normalidad -> en la práctica esto requiere que el precio del **perp suba relativo al spot** ->
     se traduce en **LONG del contrato perp**.
   * **Premium anormalmente POSITIVO** (el perp cotiza caro respecto al spot -- exceso de apalancamiento
     largo) -> se espera que el premium **baje** -> se traduce en **SHORT del contrato perp**.
   * Señal de entrada (al cierre de la barra N, sin lookahead): la vela de premium TOCA la banda
     (`premium_low <= lower` / `premium_high >= upper`) y CIERRA de vuelta dentro de ella
     (`premium_close > lower` / `premium_close < upper`) -- reversión del basis ya confirmada al cierre,
     no un simple toque intrabar (mismo criterio de confirmación que VWAP Institucional).
4. **Filtro de Tendencia EMA200 (opcional, `use_trend`, sobre el PRECIO del activo, no sobre el premium):**
   LONG solo si `close >= EMA200`, SHORT solo si `close <= EMA200` -- a favor de tendencia, mismo criterio
   que VWAP Institucional (evita comprar una reversión de premium en medio de una tendencia bajista fuerte
   del activo, y viceversa).
5. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
6. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)` -- ATR sobre el **precio** del activo, no
     sobre el premium.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), NO media simple.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H1, se cierra a mercado.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{OOS} \ge 20$** y **$N_{IS} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** -- el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

* **Timeframe auditado:** H1.
* **Histórico:** premium real de Binance Futures (`scratch/data_1h_futures_premium/`, histórico completo
  desde listado por par) + precio Futures H1 (`scratch/data_1h_futures_cvd/`, caché compartido con
  CVD/Aggressor/OI+CVD).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `ma_len x k_band x use_trend` = 2x3x2 = 12 señales precalculadas
  (vectorizadas); `sl_mult x tp_mult x dirección x timeout` = 2x2x3x2 = 24 combinaciones de gestión por
  señal -> **288 combinaciones por moneda**.
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **0 de 34**
  * **Monedas en Breakeven / Observación:** **0**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **0** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **34**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **+0.00 R**
  * **WR Medio Validadas:** **0.0%** | **MaxDD Medio:** **0.0 R** | **Calmar Medio:** **0.0**

---

## 🔴 Limitación Conocida del Pine Script
Pine Script v6 **SÍ** puede acceder al precio de otro símbolo vía `request.security()`, así que el premium
ES técnicamente replicable en tiempo real (a diferencia de CVD/Aggressor Ratio, donde el campo fuente ni
siquiera existe en Pine). El `.pine` generado aplica el script sobre el gráfico del contrato **perpetuo**
(p.ej. `BINANCE:BTCUSDT.P`) y trae el Spot de Binance vía `request.security("BINANCE:" + syminfo.basecurrency
+ "USDT", timeframe.period, close, ignore_invalid_symbol = true)`, calculando `premium = (close - spot_close)
/ spot_close`. Dos diferencias documentadas frente al backtest de Python:

1. **Fuente del premium:** el backtest usa el premium OFICIAL de Binance (`premiumIndexKlines`, mark price
   vs index price -- el index price es un promedio ponderado **multi-exchange**, no solo Binance Spot). El
   Pine aproxima con la diferencia simple entre el close del perp de este gráfico y el close del par Spot
   de Binance únicamente. Altamente correlacionado, pero **no idéntico** al premium oficial.
2. **OHLC del premium:** el backtest de Python tiene OHLC real del premium por vela (`premiumIndexKlines`)
   y confirma la señal con el rango intrabar real (`premium_low`/`premium_high`). En Pine, `premium` es una
   única serie derivada de `close` -- no hay un high/low real de esa serie derivada -- así que la
   confirmación de "toca la banda y cierra de vuelta dentro" se aproxima comparando el premium de la barra
   anterior contra la actual, en vez del rango intrabar real.

Cualquier resultado de TradingView sobre este `.pine` debe tratarse como orientativo, no como validación
adicional. La ejecución real en vivo (vía `crypto_commands.py`, si se llega a activar) debe seguir usando el
premium oficial calculado en Python desde `premiumIndexKlines`, no la aproximación de Pine.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas (34 auditadas + HYPE
  excluida), parámetros y resultados IS vs OOS.
* `perp_spot_premium_strategy_completa_0.pine`: Código Pine Script v6 (switch de detección por
  ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
