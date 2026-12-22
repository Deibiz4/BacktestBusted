> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_3/fear_greed_real](../../bateria_3/fear_greed_real/).

# 😨 Fear & Greed Index Contrarian (D1)

> **Veredicto:** 🟢 **VALIDADA (1/35 monedas — HYPE)** — La estrategia contrarian de sentimiento Fear & Greed en D1 genera ventaja estadística robusta exclusivamente sobre **HYPE**, superando el Filtro de Riesgo Institucional v2.

---

## 🎯 1. Tesis de la Estrategia

Mide extremos de sentimiento en el mercado cripto:
* **F&G $\le 30$ (Miedo Extremo):** Compras contrarian ante capitulación $\rightarrow$ Señal **LONG**.
* **F&G $\ge 70$ (Codicia Extrema):** Ventas contrarian ante sobrecalentamiento $\rightarrow$ Señal **SHORT**.

---

## 📊 2. Resultados de la Cartera Validada (Test Ciego OOS — 12 Meses Móviles)

| Moneda | Dirección | Umbral Fear | Umbral Greed | SL Multiplicador | TP Multiplicador | Timeout (Días) | Trades OOS | Win Rate OOS | Profit Factor OOS | PnL OOS (R) | MaxDD OOS (R) | Calmar OOS |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **HYPE** | Ambos | 30 | 70 | 1.5x ATR | 2.5x ATR | 5d | 70 | 48.6% | **1.72** | **+15.27 R** | 6.60 R | **2.32** |

* **PnL Validada (OOS):** **+15.27 R Netos**
* **Win Rate OOS:** **48.6%**
* **Max Drawdown:** **6.60 R**
* **Calmar Ratio:** **2.32**

---

## 📁 3. Archivos y Configuración
* [`monedas_validadas_y_descartadas.csv`](../../../estrategias/metodo_antiguo/fear_and_greed_contrarian_d1/monedas_validadas_y_descartadas.csv) — Auditoría completa de las 35 monedas.
* [`bot_config.json`](../../../estrategias/metodo_antiguo/fear_and_greed_contrarian_d1/bot_config.json) — Configuración para el bot.
* [`fear_and_greed_strategy_completa_1.pine`](../../../estrategias/metodo_antiguo/fear_and_greed_contrarian_d1/fear_and_greed_strategy_completa_1.pine) — Pine Script v6 verificado.
