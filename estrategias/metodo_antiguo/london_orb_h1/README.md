> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# Estrategia: London Session Breakout — H1

## 📌 Descripción General
Estrategia algorítmica de ruptura del rango de apertura de la sesión de Londres en velas **H1**.
Recuperada de `scripts/divisas/backtest_london_orb_keltner.py` (fila #1 de
`analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`, notas de Notion) y adaptada obligatoriamente al universo de
35 monedas de `estrategias/watchlist_maestro.json` (SKILL.md, "Adaptación Forzosa"). El backtest original
solo probó 22 monedas.

---

## ⚙️ Reglas de Operación
1. **Rango de Londres:** high/low de las **2 primeras velas H1** de la sesión de Londres (**07:00-08:59 UTC**).
2. **Señal de Entrada (al cierre de la barra, sin lookahead):**
   * **LONG:** cierre H1 > límite superior del rango.
   * **SHORT:** cierre H1 < límite inferior del rango.
   * **Filtro de Tendencia EMA(200) (por moneda, `use_trend`):** LONG solo si `close > EMA200`, SHORT
     solo si `close < EMA200`.
3. **Entrada:** al **open de la barra siguiente** al cierre de la señal.
4. **Ventana Operativa:** solo se abren posiciones nuevas entre **09:00 y 15:59 UTC**. **Máx 1 trade/día.**
5. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** límite opuesto del rango de Londres.
   * **Take Profit:** `Entrada +/- (Multiplicador_TP * Rango)`.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** si el trade no resuelve en `max_bars` barras H1, se cierra a mercado.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no
> walk-forward multi-fold. Se exige **$N_{OOS} \ge 20$** y **$N_{IS} \ge 30$** para admitir un activo.
> **Selección de parámetros por moneda SOLO con métricas IS** — el resultado OOS reportado es una prueba
> ciega genuina, nunca vista por el optimizador.

* **Universo:** 35 monedas oficiales (el prototipo original solo probó 22).
* **Histórico:** Binance Spot H1 (caché compartido `scratch/data_1h/`, el mismo que usa Asian Range Breakout).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade).
* **Grid Search In-Sample:** `use_trend` = 2 señales precalculadas (vectorizadas); `tp_mult x max_bars x
  dirección` = 3x3x3 = 27 combinaciones de gestión por señal -> **54 combinaciones por moneda**.
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Filtro de Riesgo Institucional v2 completo):** **0 de 34**
  * **Monedas en Breakeven / Observación:** **0**
  * **Monedas con Muestra Insuficiente (N < 20 o N_IS < 30):** **0** (excluidas de operativa real)
  * **Monedas Descartadas (Riesgo v2):** **34**
  * **Beneficio Total Cartera OOS (Solo Validadas):** **+0.00 R**
  * **WR Medio Validadas:** **0.0%** | **MaxDD Medio:** **0.0 R** | **Calmar Medio:** **0.0**

---

## ⚠️ Verificación Honesta Adicional (motor de producción)
La auditoría de laboratorio de arriba usa el motor de simulación de `audit_strategy_engine.py` (SL/TP fijo
por rango, sin trailing/cooldowns/filtro de régimen). El resultado con el **motor honesto** real de
producción (cooldowns 12h/24h, filtro de régimen BTC EMA200 D1 para LONGs, comisiones reales) está en
`analisis/metodo_antiguo/RETEST_HONESTO_LONDON_ORB_2026_08.md` -- no se da por buena esta estrategia solo con el resultado
de laboratorio.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas, parámetros y resultados IS vs OOS.
* `london_orb_strategy_completa_0.pine`: Código Pine Script v6 (switch de detección por ticker) sincronizado con las monedas VALIDADAS.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
