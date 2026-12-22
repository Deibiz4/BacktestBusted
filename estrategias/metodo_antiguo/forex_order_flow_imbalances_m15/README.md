> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# 📊 Bloque Forex Order Flow & Footprint (#44 a #49)

> **Veredicto:** 🔴 **DESCARTADAS (#44, #45, #46, #47, #48, #49) — Limitación Estructural de Microestructura en Forex Descentralizado** — El mercado de divisas spot minorista (MetaTrader / brokers CFD) es un mercado extrabursátil (OTC) descentralizado sin libro de órdenes L2 unificado ni registro central de transacciones (Time & Sales con distinción de agresor bid/ask).

---

## 🎯 1. Estrategias del Bloque Afectadas
* **#44: Absorción en Niveles Clave (Stacked Imbalances) (M15)**
* **#45: Bid/Ask Imbalance en Libro de Órdenes (M5)**
* **#46: Footprint Chart — Delta Divergence (M15)**
* **#47: CVD Divergence en Forex (H1)**
* **#48: Volume Imbalance Vela a Vela (H1)**
* **#49: Large Print Detection (Órdenes Institucionales) (M15)**

---

## ⚠️ 2. Motivo Técnico de Descarte Institucional

1. **Volumen de Ticks vs Volumen Real:** En terminales minoristas de Forex (MT4/MT5/cTrader), el "volumen" reportado corresponde al número de cambios de precio (tick volume), no a los lotes o capital monetario real intercambiado entre participantes.
2. **Ausencia de Tape / Tape Reading Descentralizado:** A diferencia de los futuros regulados (CME FX Futures 6E/6B o Binance Futures en cripto), no existe una cinta de transacciones pública agregada que permita calcular Cumulative Volume Delta (CVD) o Footprint charts fiables para backtesting cuantitativo histórico de 12-24 meses.
3. **Criterio Risk Filter v2:** El protocolo prohíbe operar estrategias basadas en indicadores simulados de order flow sin respaldo de datos de intercambio real.

---

## 📁 3. Archivos del Registro
* [`monedas_validadas_y_descartadas.csv`](../../../estrategias/metodo_antiguo/forex_order_flow_imbalances_m15/monedas_validadas_y_descartadas.csv)
* [`bot_config.json`](../../../estrategias/metodo_antiguo/forex_order_flow_imbalances_m15/bot_config.json)
