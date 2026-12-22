> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_1h/wyckoff](../../bateria_1h/wyckoff/).

# 🏛️ Wyckoff Spring / UTAD (H4)

> **Veredicto:** 🟢 **VALIDADA (5/35 monedas — DOGE, LINK, TAO, HBAR, DYDX)** — Los patrones de barrido de liquidez y trampas de acumulación/distribución de Wyckoff en velas H4 superan holgadamente el Filtro de Riesgo Institucional v2.

---

## 🎯 1. Tesis de la Estrategia

Captura trampas de liquidez en los extremos de un rango de consolidación (lookback 20 velas):
* **Wyckoff Spring (Shakeout Alcista):** El precio perfora el mínimo del rango (toma de liquidez de stops bajistas) pero cierra dentro de nuevo con vela verde $\rightarrow$ Entrada **LONG**.
* **Wyckoff UTAD (Upthrust After Distribution):** El precio perfora el máximo del rango (toma de liquidez de compradores breakout) pero cierra dentro de nuevo con vela roja $\rightarrow$ Entrada **SHORT**.

---

## 📊 2. Resultados de la Cartera Validada (Test Ciego OOS — 12 Meses Móviles)

| Moneda | Dirección | Rango (Velas) | SL Multiplicador | TP Multiplicador | Timeout (Velas) | Trades OOS | Win Rate OOS | Profit Factor OOS | PnL OOS (R) | MaxDD OOS (R) | Calmar OOS |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **DOGE** | Ambos | 20 | 1.5x ATR | 2.5x ATR | 15b (60h) | 66 | 45.5% | **1.22** | **+6.76 R** | 3.39 R | **2.00** |
| **LINK** | Ambos | 20 | 1.5x ATR | 5.0x ATR | 15b (60h) | 82 | 59.8% | **2.02** | **+33.59 R** | 4.27 R | **7.86** |
| **TAO** | Ambos | 20 | 1.5x ATR | 5.0x ATR | 15b (60h) | 90 | 44.4% | **1.28** | **+13.05 R** | 6.54 R | **1.99** |
| **HBAR** | Ambos | 20 | 1.5x ATR | 5.0x ATR | 15b (60h) | 81 | 45.7% | **1.29** | **+12.67 R** | 7.45 R | **1.70** |
| **DYDX** | Ambos | 20 | 1.5x ATR | 5.0x ATR | 30b (120h) | 53 | 43.4% | **1.45** | **+13.77 R** | 5.49 R | **2.51** |

* **PnL Agregado Cartera Validada (OOS):** **+79.84 R Netos**
* **Win Rate Ponderado:** **48.6%**
* **MaxDD Medio:** **5.43 R**
* **Calmar Medio:** **3.21**

---

## 📁 3. Archivos y Configuración
* [`monedas_validadas_y_descartadas.csv`](../../../estrategias/metodo_antiguo/wyckoff_spring_utad_h4/monedas_validadas_y_descartadas.csv) — Auditoría completa de las 35 monedas.
* [`bot_config.json`](../../../estrategias/metodo_antiguo/wyckoff_spring_utad_h4/bot_config.json) — Configuración lista para el bot de trading.
* [`wyckoff_spring_strategy_completa_5.pine`](../../../estrategias/metodo_antiguo/wyckoff_spring_utad_h4/wyckoff_spring_strategy_completa_5.pine) — Pine Script v6 verificado.
