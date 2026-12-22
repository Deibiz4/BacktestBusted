> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# Estrategia: Funding Rate Negativo Long (Squeeze Contrarian) — H4

## 📌 Descripción General
Estrategia contrarian de order flow/derivados basada en el **Funding Rate real** de Binance Futures en velas
**H4**. Fila #24 del tablero `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`, categoría On-Chain/Funding.
Veredicto Notion histórico: "Descartada" -- sin script Python recuperado, ningún rastro cuantitativo previo.
Se construyó desde cero, adaptada obligatoriamente al universo de 35 monedas de
`estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa"), **sin exclusiones** (a diferencia de
Perp vs Spot Premium H1, HYPEUSDT SÍ está listado en Binance Futures -- verificado vía `fapi/v1/exchangeInfo`).

El **Funding Rate** es la tasa que se paga cada 8h entre longs y shorts en los contratos perpetuos: si es
positivo, los longs pagan a los shorts (exceso de apalancamiento largo); si es negativo, los shorts pagan a
los longs (exceso de apalancamiento corto). La idea de Notion apuesta a que un funding anormalmente NEGATIVO
sostenido (shorts sobrecargados pagando caro por mantener su posición) precede a un "short squeeze" -- un
rally que fuerza el cierre de esas posiciones cortas. Espíritu similar a Fear & Greed Contrarian (fila #23,
aún no auditada) pero con una fuente de datos objetiva de mercado (funding real pagado), no un índice de
sentimiento externo agregado.

---

## ✅ Verificación de Retención de Datos (paso obligatorio antes de auditar)
Antes de correr cualquier número, se verificó si `fapi/v1/fundingRate` sufre la misma limitación de ~30 días
que **Open Interest** (`estrategias/metodo_antiguo/oi_cvd_confluence_h1/README.md` -- esa estrategia quedó descartada por
falta de histórico, no por falta de edge). Se probó `startTime` con 2019-09-01, 2020-01-01, 2020-06-01 y
2021-01-01 en BTCUSDT, ETHUSDT, ADAUSDT, SOLUSDT y DOGEUSDT:

* Todas las combinaciones devolvieron eventos de funding REALES con `fundingRate` no nulo -- por ejemplo
  BTCUSDT con `startTime=2020-01-01` devuelve el primer evento en `fundingTime=2020-01-01 00:00 UTC`,
  `fundingRate=-0.00012359`; ADAUSDT (listado más tarde) devuelve su primer evento real disponible
  (`2020-01-19`) sin importar que el `startTime` solicitado sea anterior al listado -- nunca `HTTP 400`, y
  nunca un rechazo tipo Open Interest.
* Confirmado también que un `startTime` muy anterior al listado (`1500000000000`, año 2017) simplemente
  devuelve el primer evento real de cada símbolo, sin error -- comportamiento consistente con histórico
  completo desde el lanzamiento del contrato, igual que `premiumIndexKlines` (Perp vs Spot Premium H1).

**Conclusión: `fapi/v1/fundingRate` retiene histórico completo desde el lanzamiento de cada contrato, NO
~30 días.** No es la misma limitación que Open Interest -- el protocolo estándar de `SKILL.md` (IS = todo
el histórico previo, OOS = últimos 365 días móviles) **sí aplica sin adaptación** a esta estrategia. Se
descargó el histórico completo de funding (eventos de 8h) + precio H4 del contrato PERPETUO para las 35
monedas del watchlist (script ad-hoc `scratch/download_funding_rate_h4.py`, mismo patrón de descarga masiva
fuera del motor que usan CVD/OI+CVD/Premium), cacheado en `scratch/data_funding_rate/` (eventos de funding)
y `scratch/data_4h_futures_funding/` (precio H4 del perpetuo, descargado de fapi/v1/klines -- no del caché
Spot que usan Squeeze/Keltner/EMA Stack, para que precio y funding provengan del MISMO instrumento).

También se confirmó que **HYPEUSDT SÍ está listado en Binance Futures** (`fapi/v1/exchangeInfo`, a diferencia
de su ausencia en Binance Spot que obligó a excluirlo de Perp vs Spot Premium H1) -- el universo de esta
auditoría es **35/35 monedas, sin exclusiones**.

---

## ⚙️ Reglas de Operación
1. **Funding Rate:** evento real cada 8h de `fapi/v1/fundingRate` (contrato perpetuo). Forward-fill SIN
   LOOKAHEAD hacia las velas de precio H4: cada vela usa el último evento con `fundingTime <= timestamp de
   la vela` (`pd.merge_asof(direction='backward')`), nunca un evento futuro.
2. **Detección de extremo:** percentil rodante (ventana FIJA de 90 eventos de funding, ~30 días -- no forma
   parte del grid, ver "Decisiones de Diseño" abajo) sobre el propio histórico del funding rate del activo.
   `pctl` (parametrizable en el grid, 10% o 20%) define qué tan extremo debe ser el funding para contar como
   "anormal".
3. **Señal de Entrada (al cierre del evento de funding N, sin lookahead):**
   * **LONG (squeeze contrarian):** el funding cae en el percentil `pctl` más bajo durante `n_consec`
     periodos de 8h consecutivos (parametrizable 1-3 en el grid) -- shorts sobrecargados, se apuesta a un
     rally de cierre de cortos.
   * **SHORT (simétrico):** el funding cae en el percentil `pctl` más alto durante `n_consec` periodos
     consecutivos -- longs sobrecargados, se apuesta a una caída.
   * La señal solo puede "nacer" en la vela H4 donde se conoce un evento de funding NUEVO -- nunca se
     re-dispara en la segunda vela H4 del mismo periodo de 8h (evitando duplicar la misma señal).
4. **Entrada:** al **open de la barra H4 siguiente** al cierre de la señal.
5. **Filtro de Tendencia EMA200 (opcional, `use_trend`, sobre el PRECIO del perp):** LONG solo si
   `close >= EMA200`, SHORT solo si `close <= EMA200`. Como esta es una señal **CONTRARIAN** (apuesta contra
   el consenso extremo de posicionamiento, no a favor de un movimiento ya en marcha), exigir alineación de
   tendencia podría ser contraproducente -- mismo aviso documentado en RSI Divergencia. Se deja
   parametrizable y el grid decide sin asumir la respuesta de antemano.
6. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14_RMA)` -- ATR sobre el precio del perp.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14_RMA)`.
   * **ATR(14):** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`), NO media simple.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H4, se cierra a mercado.

---

## 🧩 Decisiones de Diseño No Triviales
* **Ventana de percentil FIJA (90 eventos, ~30 días), fuera del grid:** meter la ventana como parámetro
  adicional del grid (junto a `pctl` y `n_consec`) habría triplicado el espacio de búsqueda IS sin evidencia
  de que aporte robustez -- se fijó a un valor razonable (mismo orden de magnitud que el ciclo de
  funding/liquidación típico en cripto) para no añadir otro grado de libertad de sobreajuste.
* **Rachas calculadas a nivel de EVENTO de funding, no de vela H4:** el funding se actualiza cada 8h pero el
  precio se mueve en H4 (2 velas por evento). Calcular la racha de "N periodos consecutivos" directamente
  sobre las velas H4 ya forward-filled duplicaría el conteo (cada evento contaría 2 veces). Se calcula la
  racha sobre la serie de eventos de funding (granularidad real de 8h) y luego se mapea el resultado a la
  vela H4 correspondiente.
* **Señal simétrica LONG+SHORT (no solo LONG):** el nombre de la fila #24 en Notion es "Funding Rate
  Negativo Long", pero se implementó también el caso simétrico (funding anormalmente positivo -> SHORT)
  como en Perp vs Spot Premium H1, dejando que el grid de `dir_mode` (Solo LONGS / Solo SHORTS / Ambos)
  decida por moneda con métricas IS -- mismo criterio metodológico que el resto del catálogo mean-reversion.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{OOS} \ge 20$** y **$N_{IS} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** -- el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

* **Timeframe auditado:** H4.
* **Histórico:** funding real de Binance Futures (`scratch/data_funding_rate/`, histórico completo desde
  listado por par) + precio H4 del contrato perpetuo (`scratch/data_4h_futures_funding/`, caché nuevo y
  separado, no reutiliza el caché Spot H4 de Squeeze/Keltner/EMA Stack/RSI Divergencia/Supertrend/KDJ+RSI).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `pctl x n_consec x use_trend` = 2x3x2 = 12 señales precalculadas
  (vectorizadas sobre rachas de eventos de funding); `sl_mult x tp_mult x dirección x timeout` =
  2x2x3x2 = 24 combinaciones de gestión por señal -> **288 combinaciones por moneda**.
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **1 de 35**
  * **Monedas en Breakeven / Observación:** **4**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **3** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **27**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **+10.73 R**
  * **WR Medio Validadas:** **47.5%** | **MaxDD Medio:** **5.59 R** | **Calmar Medio:** **1.92**

---

## 🔴 Limitación Conocida del Pine Script
Pine Script v6 **NO** tiene acceso nativo al Funding Rate real de Binance Futures -- es un dato EXCLUSIVO de
la API REST (`fapi/v1/fundingRate`), no un símbolo de mercado ni una serie nativa (a diferencia del premium
index de Perp vs Spot Premium H1, que SÍ es replicable vía `request.security()` del precio Spot). Misma
categoría de limitación que CVD/Aggressor Ratio (campo fuente inexistente en Pine).

El `.pine` generado **aproxima** el funding con el **premium perp-vs-spot** (mismo cálculo que Perp vs Spot
Premium H1: `(close_perp - close_spot) / close_spot` vía `request.security()`), promediado sobre 2 velas H4
(~8h) para emular el periodo de funding real. Esta aproximación está **correlacionada** con el funding real
(el funding de Binance se calcula, en esencia, como el promedio del premium index a lo largo del periodo más
un componente de tasa de interés fijo) pero **NO es idéntica**: ignora el componente de interés y el clamp
regulatorio que Binance aplica al funding publicado. Cualquier resultado de TradingView sobre este `.pine`
debe tratarse como orientativo, no como validación adicional. La ejecución real en vivo (vía
`crypto_commands.py`, si se llega a activar) debe seguir usando el funding real calculado en Python desde
`fapi/v1/fundingRate`, no la aproximación de Pine.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las 35 monedas clasificadas, parámetros y
  resultados IS vs OOS.
* `funding_rate_negativo_strategy_completa_1.pine`: Código Pine Script v6 (switch de
  detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
