> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# 💱 EURUSD / GBPUSD Statistical Arbitrage (H4)

> **Veredicto:** 🔴 **DESCARTADA** — El arbitraje estadístico de reversión a la media del spread EUR/GBP no alcanza el umbral de confianza estadística institucional en OOS.

---

## 🎯 1. Tesis de la Estrategia
Calcula el Z-Score del ratio de precios entre EURUSD y GBPUSD:
* $Z \le -2.0$: EUR infravalorado frente a GBP $
ightarrow$ Long EURUSD / Short GBPUSD.
* $Z \ge +2.0$: EUR sobrevalorado frente a GBP $
ightarrow$ Short EURUSD / Long GBPUSD.

---

## 📊 2. Resultados de la Auditoría OOS (12 Meses Ciegos)

Ver detalles en [`monedas_validadas_y_descartadas.csv`](../../../estrategias/metodo_antiguo/forex_stat_arb_eur_gbp_h4/monedas_validadas_y_descartadas.csv).
