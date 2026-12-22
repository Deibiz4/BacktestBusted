> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# 🧊 Orderbook Depth Heatmap (Iceberg Detection) — M5

> 🔴 **Veredicto:** **DESCARTADA (Limitación de Datos de Plataforma)** — No existen snapshots históricos L2 en APIs públicas gratuitas de Binance para realizar backtest cuantitativo sistemático de largo plazo.

---

## 🎯 1. Tesis de la Estrategia

La estrategia busca identificar muros y órdenes iceberg de gran volumen en el libro de órdenes (Orderbook L2, `/api/v3/depth`) de Binance:
* **Hipótesis:** Niveles de precio donde el volumen en el bid o ask es $>3\times$ la media de los primeros 20 niveles del libro actúan como soportes/resistencias de absorción institucional.
* **Entrada:**
  * **LONG:** Rebote en iceberg comprador (Bid con volumen anómalo en soporte).
  * **SHORT:** Rechazo en iceberg vendedor (Ask con volumen anómalo en resistencia).

---

## 🔴 2. Limitación Metodológica y Datos

* **Ausencia de Histórico L2 Público:** La API REST de Binance solo entrega el snapshot del libro en tiempo real (`GET /api/v3/depth`); no almacena ni expone series temporales históricas de profundidad L2 vela a vela de años anteriores.
* **Pruebas en Vivo (Forward-Testing):** En `scripts/experimentos/test_crypto_orderbook.py` se implementó un validador en tiempo real. Aunque permite monitorear el libro en vivo, no cumple el criterio institucional de validación histórica OOS sobre 365 días móviles en el universo de 35 monedas.
* **Conclusión:** Descartada para producción hasta disponer de un proveedor de datos de microestructura de pago (tales como Kaiko, CoinAPI o Tardis) con datos L2 completos.

---

## 📊 3. Tabla de Clasificación

Ver [`monedas_validadas_y_descartadas.csv`](../../../estrategias/metodo_antiguo/orderbook_depth_heatmap_m5/monedas_validadas_y_descartadas.csv).
