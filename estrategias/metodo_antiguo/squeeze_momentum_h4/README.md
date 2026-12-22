> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_4h/squeeze](../../bateria_4h/squeeze/), [bateria_1h/squeeze](../../bateria_1h/squeeze/).

# Estrategia: Squeeze Momentum (LazyBear) — H4

## 📌 Descripción General
Estrategia algorítmica cuantitativa de volatilidad/momentum en velas **H4** basada en el indicador Squeeze Momentum de John Carter / LazyBear.
Identifica fases de consolidación (Bandas de Bollinger comprimidas dentro del Canal de Keltner = squeeze ON) y opera la liberación de esa
compresión (squeeze ON -> OFF) en la dirección marcada por el momentum.

---

## ⚙️ Reglas de Operación
1. **Bandas de Bollinger (20, std=2.0):** `basis = SMA(close,20)`, `dev = 2.0 * stdev(close,20)`.
2. **Canal de Keltner (20, mult=1.5xATR(20)):** `basis = SMA(close,20)`, `rango = 1.5 * ATR(20)` (mismo período que la base, como pide el Keltner clásico).
3. **Squeeze ON:** `BB_upper < KC_upper` y `BB_lower > KC_lower` (Bandas de Bollinger dentro del Canal de Keltner).
4. **Señal de Liberación:** Squeeze ON en la vela anterior y OFF en la vela actual (transición ON->OFF).
5. **Dirección (Momentum):** `mom = close - close[12]` (aprox. ROC(12) documentada en `19_Squeeze_Momentum_LazyBear.md`).
   * **LONG:** liberación + `mom > 0` (+ `close > EMA(200)` si aplica filtro de tendencia).
   * **SHORT:** liberación + `mom < 0` (+ `close < EMA(200)` si aplica filtro de tendencia).
6. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14)`.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25`.
   * **Timeout:** Si el trade no resuelve en $N$ barras H4, se cierra a mercado.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**, no walk-forward multi-fold.
> Se exige **$N_{OOS} \ge 20$ operaciones obligatorias** y **$N_{IS} \ge 30$** para admitir un activo como validado.

* **Histórico Completo:** Binance/Bybit en velas H4 (histórico máximo disponible por par).
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade) + slippage.
* **Grid Search In-Sample:** BB/KC(20) y ROC(12) fijos; grid recorre `sl_mult x tp_mult x dirección x timeout x filtro_EMA`.

### 🛡️ Análisis de Riesgo Institucional — v2 (2026-08-26)

> [!IMPORTANT]
> **Risk Filter v2:** Aplicando filtros institucionales estrictos ($WR \ge 38\%$, $MaxDD \le 8R$, $MaxStreak \le 6$, $Calmar \ge 1.5$)
> y optimización multicriterio focalizada, la cartera se consolida en **9 monedas altamente robustas**, eliminando
> falsos positivos peligrosos (como POL con racha de 13 pérdidas o TAO).

* **Monedas Validadas (pasan filtros de riesgo v2 + parámetros optimizados):** **9 de 35**
* **Monedas Descartadas (total):** **26 de 35**
* **Beneficio Total Cartera OOS Validadas:** **+265.69 R**
* **WR Medio OOS Validadas:** **49.9%**
* **MaxDD Medio OOS Validadas:** **3.50 R**
* **Calmar Medio OOS Validadas:** **9.19**

| Moneda | Dirección | EMA(200) | SL×ATR | TP×ATR | Timeout | WR OOS | MaxDD | Streak | Calmar |
|:------:|:---------:|:--------:|:------:|:------:|:-------:|:------:|:-----:|:------:|:------:|
| RENDER | Ambos     | No       | 3.0    | 3.5    | 0b      | 57.1%  | 3.06R | 3      | 14.20  |
| DYDX   | Ambos     | No       | 3.0    | 3.5    | 10b     | 58.0%  | 1.92R | 5      | 15.74  |
| BNB    | Ambos     | No       | 3.0    | 3.5    | 0b      | 41.0%  | 6.23R | 6      | 5.05   |
| ARB    | Solo Long | No       | 3.0    | 3.5    | 10b     | 41.7%  | 2.41R | 5      | 3.56   |
| ATOM   | Ambos     | Sí       | 3.0    | 3.5    | 0b      | 51.7%  | 3.08R | 3      | 12.24  |
| DOT    | Ambos     | No       | 3.0    | 3.5    | 20b     | 52.6%  | 3.67R | 4      | 12.23  |
| NEAR   | Ambos     | Sí       | 3.0    | 4.0    | 0b      | 40.0%  | 4.06R | 4      | 7.23   |
| THETA  | Solo Short| Sí       | 3.0    | 3.5    | 30b     | 61.5%  | 4.66R | 4      | 4.29   |
| XRP    | Solo Long | No       | 3.0    | 3.5    | 20b     | 45.5%  | 2.45R | 2      | 8.13   |

---

## 🔗 Solapamiento de Cartera (Risk Filter v2)
* **Squeeze Momentum H4 validadas (v2):** 9 monedas — RENDER, DYDX, BNB, ARB, ATOM, DOT, NEAR, THETA, XRP.
* **Regla de Gestión de Riesgo:** Si dos estrategias dan señal simultánea en la misma moneda, el bot debe priorizar la de mayor Calmar Ratio OOS o limitar la exposición conjunta a 1R máximo.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las monedas clasificadas con parámetros y resultados IS vs OOS.
* `squeeze_momentum_strategy_completa_35.pine`: Código Pine Script v6 sincronizado con auto-detección por ticker.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
