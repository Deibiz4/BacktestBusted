> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# 🚀 Altcoin Season Index Timing (D1)

> **Veredicto:** 🟢 **VALIDADA (1/35 monedas — XRP)** — El timing de Altcoin Season Index en D1 genera una ventaja estadística robusta exclusivamente sobre **XRP**, superando el Filtro de Riesgo Institucional v2.

---

## 🎯 1. Tesis de la Estrategia

Mide el porcentaje de altcoins que superan el rendimiento móvil de Bitcoin:
* **ASI $\ge 65\%$ (Altcoin Season / Momentum):** Expansión de altcoins $\rightarrow$ Señal **LONG**.
* **ASI $\le 35\%$ (Bitcoin Season / Fuga de liquidez):** Fuerza relativa de Bitcoin $\rightarrow$ Señal **SHORT**.

---

## 📊 2. Resultados de la Cartera Validada (Test Ciego OOS — 12 Meses Móviles)

| Moneda | Dirección | Ventana ASI | SL Multiplicador | TP Multiplicador | Timeout (Días) | Trades OOS | Win Rate OOS | Profit Factor OOS | PnL OOS (R) | MaxDD OOS (R) | Calmar OOS |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **XRP** | Ambos | 60d | 1.5x ATR | 2.5x ATR | 5d | 74 | 60.8% | **1.51** | **+10.88 R** | 5.17 R | **2.11** |

* **PnL Validada (OOS):** **+10.88 R Netos**
* **Win Rate OOS:** **60.8%**
* **Max Drawdown:** **5.17 R**
* **Calmar Ratio:** **2.11**

---

## 📁 3. Archivos y Configuración
* [`monedas_validadas_y_descartadas.csv`](../../../estrategias/metodo_antiguo/altcoin_season_index_d1/monedas_validadas_y_descartadas.csv) — Auditoría completa de las 35 monedas.
* [`bot_config.json`](../../../estrategias/metodo_antiguo/altcoin_season_index_d1/bot_config.json) — Configuración para el bot.
* [`altcoin_season_index_strategy_completa_1.pine`](../../../estrategias/metodo_antiguo/altcoin_season_index_d1/altcoin_season_index_strategy_completa_1.pine) — Pine Script v6 verificado.
