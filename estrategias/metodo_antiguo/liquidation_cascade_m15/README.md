> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [liquidation_cascade_proxy](../../liquidation_cascade_proxy/).

# 🌊 Liquidation Cascade Detection (M15)

> **Veredicto:** 🔴 **DESCARTADA (Limitación de Retención de Datos de Plataforma)** — La API pública de Binance Futures no ofrece series históricas a largo plazo de órdenes de liquidación forzada (`forceOrder` solo emite flujo en tiempo real o los últimos 1.000 eventos). No existe histórico público para realizar una validación fuera de muestra (OOS) de 365 días móviles con rigor estadístico institucional.

---

## 🎯 1. Tesis Teórica de la Estrategia

Busca capturar rebotes agresivos tras eventos de capitulación y liquidaciones forzadas en cascada:
* **Cascada de Liquidación Long:** Ventas masivas forzadas por margin call que barren el libro de órdenes $\rightarrow$ Entrada contrarian LONG al agotarse el volumen de liquidación.
* **Cascada de Liquidación Short:** Compras forzadas de shorts liquidados que crean un pico vertical de euforia $\rightarrow$ Entrada contrarian SHORT en el clímax.

---

## ⚠️ 2. Motivo Técnico de Descarte Institucional

1. **Ausencia de Histórico Público:** A diferencia de las velas OHLCV o el Funding Rate, el historial de liquidaciones granular no se almacena en los endpoints REST públicos de los exchanges principales (requiere suscripciones institucionales a proveedores de pago como Glassnode, Kaiko o CoinAPI, o una base de datos propia recolectada en tiempo real durante años).
2. **Criterio de Confianza Risk Filter v2:** No es admisible poner en producción algoritmos basados en supuestos teóricos sin backtest ciego exhaustivo en todas las fases de mercado.

---

## 📁 3. Archivos del Registro
* [`monedas_validadas_y_descartadas.csv`](../../../estrategias/metodo_antiguo/liquidation_cascade_m15/monedas_validadas_y_descartadas.csv)
* [`bot_config.json`](../../../estrategias/metodo_antiguo/liquidation_cascade_m15/bot_config.json)
