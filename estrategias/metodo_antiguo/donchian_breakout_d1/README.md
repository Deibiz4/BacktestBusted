> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [donchian_retest_2026_10_07](../../donchian_retest_2026_10_07/), [donchian_adx](../../donchian_adx/).

# Estrategia: Donchian Channel Breakout (D1)

## 📌 Descripción General
Estrategia algorítmica cuantitativa de seguimiento de tendencia macro en velas **Diarias (D1)** basada en el principio clásico de las Tortugas (*Turtle Trading*).
Entra en ruptura del canal Donchian (máximo o mínimo de N velas diarias) cuando confirma la dirección de la media móvil exponencial de largo plazo.

---

## ⚙️ Reglas de Operación
1. **Canal Donchian (N días):**
   * **Donchian High:** Máximo de las últimas $N$ velas diarias cerradas (`ta.highest(high[1], N)`).
   * **Donchian Low:** Mínimo de las últimas $N$ velas diarias cerradas (`ta.lowest(low[1], N)`).
2. **Gatillos de Entrada (Breakout):**
   * **LONG:** `High > Donchian_High` (con `Close > EMA` si aplica filtro de tendencia).
   * **SHORT:** `Low < Donchian_Low` (con `Close < EMA` si aplica filtro de tendencia).
3. **Gestión de Salida y Doble Guarda de Riesgo:**
   * **Stop Loss:** `Entrada ± (Multiplicador_SL * ATR_14)`.
   * **Take Profit:** `Entrada ∓ (Multiplicador_TP * ATR_14)`.
   * **Guardas de Ejecución:** `0 < Distancia_SL <= Precio * 0.25` (protección contra escalas distorsionadas).
   * **Timeout:** Si el trade no resuelve en $N$ días, se cierra a mercado.

---

## 📊 Resumen de Auditoría y Test Ciego

> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**.
> Se exige **$N_{OOS} \ge 20$ operaciones obligatorias** y **$N_{IS} \ge 30$** para admitir un activo como validado.

* **Histórico Completo:** Binance/Bybit 2017–2026 en velas D1.
* **Comisiones Modeladas:** 0.08% por lado (0.16% por trade) + slippage.
* **Grid Search In-Sample:** Recorre `periodo_donchian x EMA x dirección x SL x TP x timeout` = 6x5x3x4x6x5 = **10.800 combinaciones por moneda**.

### 🛡️ Análisis de Riesgo Institucional — v2 (2026-08-26)

> [!IMPORTANT]
> **Risk Filter v2:** Con periodos de canal Donchian dinámicos (5 a 20 días), Take Profits equilibrados ($2.0	imes - 3.5	imes$ ATR)
> y timeouts de tendencia (5 a 20 días), Donchian D1 alcanza el mejor control de riesgo de toda la cartera:
> **Max Drawdown medio de solo 3.02 R y racha máxima media de 3.9 trades.**

* **Monedas Validadas (superan filtros de riesgo v2):** **34 de 35**
* **Beneficio Total Cartera OOS Validadas:** **+401.20 R**
* **Win Rate Medio OOS Validadas:** **51.4%**
* **Max Drawdown Medio OOS Validadas:** **3.02 R**
* **Racha Máxima Media OOS Validadas:** **3.9 trades**
* **Calmar Ratio Medio OOS Validadas:** **4.72**

| Top Activos Validados | Dirección | Donchian | EMA | SL / TP | Timeout | WR OOS | MaxDD | Streak | Calmar | PnL OOS |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **THETA** | Ambos | 12d | Sin EMA | 2.0x / 2.5x | 20d | 76.2% | 1.01 R | 2 | 22.82 | **+23.13 R** |
| **NEAR** | Ambos | 12d | Sin EMA | 2.0x / 2.5x | 15d | 61.3% | 5.59 R | 6 | 4.07 | **+22.74 R** |
| **ATOM** | Ambos | 12d | Sin EMA | 2.0x / 2.5x | 15d | 61.3% | 2.02 R | 2 | 10.61 | **+21.46 R** |
| **POL** | Ambos | 5d | Sin EMA | 2.0x / 3.0x | 10d | 52.5% | 3.82 R | 4 | 5.54 | **+21.15 R** |
| **DOGE** | Ambos | 20d | EMA(50) | 2.5x / 3.0x | 15d | 59.1% | 2.32 R | 3 | 8.65 | **+20.08 R** |
| **SOL** | Ambos | 5d | EMA(20) | 2.0x / 2.5x | 10d | 51.2% | 3.96 R | 5 | 4.54 | **+18.01 R** |
| **BTC** | Ambos | 5d | EMA(100) | 2.5x / 3.0x | 20d | 52.2% | 3.00 R | 4 | 5.46 | **+16.41 R** |
| **STX** | Ambos | 10d | EMA(50) | 2.5x / 4.0x | 15d | 60.0% | 1.41 R | 3 | 10.83 | **+15.24 R** |
| **SUI** | Ambos | 10d | EMA(50) | 2.5x / 3.5x | 15d | 52.4% | 1.83 R | 2 | 8.29 | **+15.20 R** |
| **ETH** | Ambos | 10d | EMA(20) | 2.5x / 3.0x | 20d | 59.1% | 2.03 R | 3 | 7.14 | **+14.51 R** |

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado completo con las 35 monedas clasificadas con parámetros y métricas IS vs OOS.
* `donchian_strategy_completa_35.pine`: Código Pine Script v6 sincronizado con auto-detección por ticker.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
