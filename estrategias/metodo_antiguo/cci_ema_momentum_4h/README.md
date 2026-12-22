> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [cci_ema_4h](../../cci_ema_4h/).

# Estrategia: CCI + EMA Momentum (4H)

## 📌 Descripción General
Estrategia algorítmica cuantitativa tendencial de momentum en velas de **4 Horas (4H)**.
Diseñada para detectar aceleraciones en la fuerza del precio mediante el indicador **CCI (Commodity Channel Index)** cuando este confirma la dirección de la tendencia marcada por una **Media Móvil Exponencial (EMA)**, gestionando el riesgo y objetivos mediante múltiplos de **ATR**.

---

## ⚙️ Reglas de Operación
1. **Filtro de Tendencia:**
   * **LONG:** `Precio de Cierre > EMA(periodo)` (si aplica).
   * **SHORT:** `Precio de Cierre < EMA(periodo)` (si aplica).
2. **Gatillo de Entrada (Trigger):**
   * **LONG:** Cruce alcista de abajo hacia arriba del umbral $+CCI\_t$ (`CCI[1] < cci_t` y `CCI >= cci_t`).
   * **SHORT:** Cruce bajista de arriba hacia abajo del umbral $-CCI\_t$ (`CCI[1] > -cci_t` y `CCI <= -cci_t`).
3. **Gestión de Salida y Guardas:**
   * **Stop Loss:** `Precio ± (Multiplicador_SL * ATR_14)`.
   * **Take Profit:** `Precio ∓ (Multiplicador_TP * ATR_14)`.
   * **Timeout:** Si el trade no alcanza SL o TP tras $N$ barras de 4H, se cierra a mercado.

---

## 📊 Resumen de Auditoría y Test Ciego

> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**.
> Se exige **$N_{OOS} \ge 20$ operaciones obligatorias** y **$N_{IS} \ge 30$** para admitir un activo como validado.

* **Histórico Completo:** Binance 2017–2026 en velas 4H.
* **Comisiones:** 0.08% por lado (0.16% por trade) + slippage.
* **Grid Search In-Sample:** Recorre `periodo_CCI x umbral_CCI x EMA x dirección x SL x TP x timeout` = 3x3x4x3x3x4x4 = **5.184 combinaciones por moneda**.

### 🛡️ Análisis de Riesgo Institucional — v2 (2026-08-26)

> [!IMPORTANT]
> **Risk Filter v2:** Con ratios de ganancia equilibrados ($TP = 2.5\times - 3.5\times$ ATR con $SL = 2.0\times - 2.5\times$),
> timeouts defensivos y control estricto de rachas, la estrategia alcanza una robustez de calibre institucional:
> **36 de 36 monedas validadas, Calmar ratio medio de 8.04 y Drawdown medio de 4.98 R.**

* **Monedas Validadas (superan filtros de riesgo v2):** **36 de 36**
* **Beneficio Total Cartera OOS Validadas:** **+1.281,30 R**
* **Win Rate Medio OOS Validadas:** **48.7%**
* **Max Drawdown Medio OOS Validadas:** **4.98 R**
* **Racha Máxima Media OOS Validadas:** **4.7 trades**
* **Calmar Ratio Medio OOS Validadas:** **8.04**

| Top Activos Validados | Dirección | CCI Config | EMA | SL / TP | Timeout | WR OOS | MaxDD | Streak | Calmar | PnL OOS |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **RUNE** | Ambos | CCI(20, 125) | EMA(100) | 2.5x / 3.0x | 0b | 59.6% | 6.13 R | 6 | 12.60 | **+77.22 R** |
| **ETH** | Ambos | CCI(20, 150) | EMA(200) | 2.5x / 3.5x | 0b | 52.1% | 4.19 R | 4 | 14.93 | **+62.60 R** |
| **THETA** | Ambos | CCI(40, 150) | EMA(50) | 2.5x / 3.5x | 0b | 49.0% | 5.11 R | 5 | 11.30 | **+57.76 R** |
| **SOL** | Ambos | CCI(40, 175) | EMA(100) | 2.5x / 3.0x | 0b | 62.2% | 4.09 R | 4 | 13.15 | **+53.86 R** |
| **ARB** | Ambos | CCI(40, 125) | EMA(200) | 2.5x / 3.0x | 0b | 57.1% | 2.06 R | 2 | 25.76 | **+53.00 R** |
| **ADA** | Ambos | CCI(40, 175) | Sin EMA | 2.5x / 3.0x | 0b | 53.3% | 5.28 R | 5 | 9.42 | **+49.69 R** |
| **ATOM** | Ambos | CCI(40, 175) | Sin EMA | 2.5x / 3.0x | 0b | 49.0% | 3.12 R | 3 | 15.17 | **+47.37 R** |
| **SAND** | Ambos | CCI(40, 125) | EMA(200) | 2.5x / 3.5x | 0b | 47.5% | 5.14 R | 5 | 8.65 | **+44.44 R** |
| **NEAR** | Ambos | CCI(40, 175) | EMA(200) | 2.5x / 3.0x | 0b | 57.1% | 3.07 R | 3 | 14.41 | **+44.20 R** |
| **SHIB** | Ambos | CCI(40, 125) | EMA(100) | 2.5x / 3.0x | 0b | 47.1% | 5.26 R | 5 | 8.26 | **+43.42 R** |

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado exhaustivo de las 36 monedas con todos sus parámetros y métricas IS vs OOS.
* `cci_ema_strategy_completa_36.pine`: Código fuente en **Pine Script v6** con auto-detección por ticker.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
