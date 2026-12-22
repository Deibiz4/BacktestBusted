> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# 🌪️ Altcoin Rotation Strategy (Momentum) (D1)

> **Veredicto:** 🟢 **VALIDADA (3/35 monedas — ETH, LINK, ARB)** — La rotación sistemática de fuerza relativa y momentum cross-sectional en D1 supera el Filtro de Riesgo Institucional v2.

---

## 🎯 1. Tesis de la Estrategia

Mide el momentum relativo de cada criptomoneda en comparación con el universo completo de 35 activos:
* **Top Momentum (Percentil $\ge 80\%$):** Activos líderes con mayor aceleración relativa $\rightarrow$ Señal **LONG**.
* **Bottom Momentum (Percentil $\le 20\%$):** Activos rezagados con debilidad relativa $\rightarrow$ Señal **SHORT**.

---

## 📊 2. Resultados de la Cartera Validada (Test Ciego OOS — 12 Meses Móviles)

| Moneda | Dirección | Lookback | SL Multiplicador | TP Multiplicador | Timeout (Días) | Trades OOS | Win Rate OOS | Profit Factor OOS | PnL OOS (R) | MaxDD OOS (R) | Calmar OOS |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **ETH** | Ambos | 14d | 2.5x ATR | 3.5x ATR | 5d | 54 | 59.3% | **1.76** | **+6.32 R** | 2.26 R | **2.79** |
| **LINK** | Ambos | 30d | 2.5x ATR | 2.5x ATR | 5d | 27 | 59.3% | **3.96** | **+7.78 R** | 1.49 R | **5.24** |
| **ARB** | Ambos | 7d | 2.5x ATR | 2.5x ATR | 5d | 46 | 63.0% | **2.11** | **+9.07 R** | 2.27 R | **4.00** |

* **PnL Agregado Cartera Validada (OOS):** **+23.17 R Netos**
* **Win Rate Ponderado:** **60.6%**
* **MaxDD Medio:** **2.01 R**
* **Calmar Medio:** **4.01**

---

## 📁 3. Archivos y Configuración
* [`monedas_validadas_y_descartadas.csv`](../../../estrategias/metodo_antiguo/altcoin_rotation_momentum_d1/monedas_validadas_y_descartadas.csv) — Auditoría completa de las 35 monedas.
* [`bot_config.json`](../../../estrategias/metodo_antiguo/altcoin_rotation_momentum_d1/bot_config.json) — Configuración para el bot.
* [`altcoin_rotation_strategy_completa_3.pine`](../../../estrategias/metodo_antiguo/altcoin_rotation_momentum_d1/altcoin_rotation_strategy_completa_3.pine) — Pine Script v6 verificado.
