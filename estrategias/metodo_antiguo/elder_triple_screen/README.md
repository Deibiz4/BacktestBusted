> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_3/elder_3marcos](../../bateria_3/elder_3marcos/).

# Estrategia: Triple Screen de Alexander Elder (D1 + H4 + H1) — [DESCARTADA]

## 🔴 ESTADO: DESCARTADA GLOBALMENTE
> [!CAUTION]
> **Veredicto:** **ESTRATEGIA DESCARTADA DE OPERATIVA REAL.**
> Tras la auditoría sistemática sobre las 35 monedas maestras, la estrategia generó un número de operaciones extremadamente bajo en Out-of-Sample (la gran mayoría $N < 25$ o negativas tras comisiones), lo que no ofrece significancia estadística suficiente ni robustez para arriesgar capital real.

---

## 📌 Resumen de la Auditoría
* **Universo:** 35 activos de `watchlist_maestro.json`.
* **Horizonte:** 2020–2026 (58.000+ velas H1 por activo).
* **Partición:** 1 Fold Out-of-Sample (últimos 365 días móviles).
* **Resultado:** 26 monedas descartadas por pérdidas directas en el ciego (incluyendo BTC, ETH, SOL, AVAX) y el resto con muestras marginales insuficientes para garantizar una ventaja cuantitativa real frente a comisiones (0.08%/lado).

---

## 📂 Archivos Archivados:
* `monedas_validadas_y_descartadas.csv`: Registro histórico de la auditoría.
* `elder_strategy_completa_35.pine`: Código Pine Script v6 archivado.
* `bot_config.json`: Configuración desactivada.

* **Histórico Completo:** Binance/Bybit 2020–2026 en velas H1 (50.000+ velas por activo).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade) + slippage.
* **Resultados Test Ciego Out-of-Sample (12 meses):**
  * **Monedas Validadas (Rentables y Estadísticamente Significativas, N>=20):** **6 de 35**
  * **Monedas en Breakeven / Observación (PF 1.00-1.10):** **2**
  * **Monedas con Muestra Insuficiente (N < 20):** **1** (excluidas de operativa real)
  * **Beneficio Total Cartera OOS (Solo Validadas):** **+43.41 R**

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las 35 monedas clasificadas con parámetros y resultados IS vs OOS.
* `elder_strategy_completa_35.pine`: Código Pine Script v6 sincronizado con auto-detección por ticker y anclaje a `position_avg_price`.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
