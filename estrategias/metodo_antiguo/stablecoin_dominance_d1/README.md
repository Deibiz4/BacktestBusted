> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# 💵 Stablecoin Market Cap Dominance (D1)

> **Veredicto:** 🟢 **VALIDADA (3/35 monedas — DOT, RENDER, FIL)** — La rotación de capital entre stablecoins y altcoins en D1 genera una ventaja estadística robusta superando el Filtro de Riesgo Institucional v2.

---

## 🎯 1. Tesis de la Estrategia

Mide el flujo macro de liquidez entre stablecoins y activos de riesgo:
* **Stablecoin Dominance en Declive (Mercado en verde N días consecutivos):** Entrada masiva de liquidez hacia altcoins $\rightarrow$ Señal **LONG**.
* **Stablecoin Dominance en Aumento (Mercado en rojo N días consecutivos):** Fuga de capital hacia refugio en stablecoins $\rightarrow$ Señal **SHORT**.

---

## 📊 2. Resultados de la Cartera Validada (Test Ciego OOS — 12 Meses Móviles)

| Moneda | Dirección | Días Consec. | SL Multiplicador | TP Multiplicador | Timeout (Días) | Trades OOS | Win Rate OOS | Profit Factor OOS | PnL OOS (R) | MaxDD OOS (R) | Calmar OOS |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **DOT** | Ambos | 2 | 2.5x ATR | 5.0x ATR | 5d | 58 | 53.4% | **1.35** | **+4.53 R** | 2.74 R | **1.65** |
| **RENDER** | Ambos | 2 | 2.5x ATR | 3.5x ATR | 5d | 50 | 56.0% | **1.67** | **+7.05 R** | 1.98 R | **3.55** |
| **FIL** | Ambos | 2 | 2.5x ATR | 3.5x ATR | 5d | 50 | 58.0% | **1.58** | **+5.65 R** | 2.25 R | **2.51** |

* **PnL Agregado Cartera Validada (OOS):** **+17.23 R Netos**
* **Win Rate Ponderado:** **55.7%**
* **MaxDD Medio:** **2.32 R**
* **Calmar Medio:** **2.57**

---

## 📁 3. Archivos y Configuración
* [`monedas_validadas_y_descartadas.csv`](../../../estrategias/metodo_antiguo/stablecoin_dominance_d1/monedas_validadas_y_descartadas.csv) — Auditoría completa de las 35 monedas.
* [`bot_config.json`](../../../estrategias/metodo_antiguo/stablecoin_dominance_d1/bot_config.json) — Configuración para el bot.
* [`stablecoin_dominance_strategy_completa_3.pine`](../../../estrategias/metodo_antiguo/stablecoin_dominance_d1/stablecoin_dominance_strategy_completa_3.pine) — Pine Script v6 verificado.
