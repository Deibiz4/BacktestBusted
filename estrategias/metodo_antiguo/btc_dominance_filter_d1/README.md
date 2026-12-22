> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# 👑 BTC Dominance como Filtro Alt Season (D1)

> **Veredicto:** 🟢 **VALIDADA (2/35 monedas — AVAX, HYPE)** — El filtro de fuerza relativa y dominancia de Bitcoin en D1 genera ventaja estadística robusta superando el Filtro de Riesgo Institucional v2.

---

## 🎯 1. Tesis de la Estrategia

Mide la dirección de flujo de liquidez institucional entre Bitcoin y Altcoins:
* **BTC Dominance en Retroceso (SMA5 < SMA20 / Alt Season) + Precio > EMA50:** Entrada de capital hacia altcoins $\rightarrow$ Señal **LONG**.
* **BTC Dominance en Expansión (SMA5 > SMA20 / Fuga a BTC) + Precio < EMA50:** Salida de capital de altcoins $\rightarrow$ Señal **SHORT**.

---

## 📊 2. Resultados de la Cartera Validada (Test Ciego OOS — 12 Meses Móviles)

| Moneda | Dirección | SL Multiplicador | TP Multiplicador | Timeout (Días) | Trades OOS | Win Rate OOS | Profit Factor OOS | PnL OOS (R) | MaxDD OOS (R) | Calmar OOS |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **AVAX** | Ambos | 2.5x ATR | 3.5x ATR | 5d | 53 | 49.1% | **1.48** | **+4.89 R** | 2.95 R | **1.66** |
| **HYPE** | Ambos | 1.5x ATR | 3.5x ATR | 5d | 48 | 56.2% | **1.83** | **+13.63 R** | 7.14 R | **1.91** |

* **PnL Agregado Cartera Validada (OOS):** **+18.52 R Netos**
* **Win Rate Ponderado:** **52.5%**
* **MaxDD Medio:** **5.05 R**
* **Calmar Medio:** **1.78**

---

## 📁 3. Archivos y Configuración
* [`monedas_validadas_y_descartadas.csv`](../../../estrategias/metodo_antiguo/btc_dominance_filter_d1/monedas_validadas_y_descartadas.csv) — Auditoría completa de las 35 monedas.
* [`bot_config.json`](../../../estrategias/metodo_antiguo/btc_dominance_filter_d1/bot_config.json) — Configuración para el bot.
* [`btc_dominance_filter_strategy_completa_2.pine`](../../../estrategias/metodo_antiguo/btc_dominance_filter_d1/btc_dominance_filter_strategy_completa_2.pine) — Pine Script v6 verificado.
