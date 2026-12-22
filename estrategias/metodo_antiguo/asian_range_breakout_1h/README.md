> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_1h/sesion](../../bateria_1h/sesion/).

# Estrategia: Asian Range Breakout (1H)

## 📌 Descripción General
Estrategia algorítmica cuantitativa de ruptura de volatilidad intradiaria en velas de **1 Hora (H1)**.
Aprovecha la acumulación de liquidez en la sesión asiática (periodo de menor volumen en divisas/altcoins) para entrar en la dirección de la ruptura expansiva durante la apertura de **Londres y Nueva York**.

---

## ⚙️ Reglas de Operación
1. **Definición del Rango Asiático:**
   * Se registra el **Máximo (Asian High)** y **Mínimo (Asian Low)** dentro de la franja horaria asiática optimizada de cada activo (`22:00-02:00 UTC`, `00:00-06:00 UTC` o `00:00-08:00 UTC`).
2. **Ventana de Entrada (Filtro Horario de Liquidez):**
   * Las entradas solo están permitidas dentro de la ventana de alta liquidez (`07:00-20:00 UTC` u `08:00-18:00 UTC`). Máximo 1 trade al día.
3. **Gatillos de Entrada (Breakout):**
   * **LONG:** `High > Asian_High` (con `Precio > EMA` si aplica filtro de tendencia).
   * **SHORT:** `Low < Asian_Low` (con `Precio < EMA` si aplica filtro de tendencia).
4. **Gestión de Salida:**
   * **Stop Loss:** Extremo opuesto del rango asiático (en LONG: `Asian_Low`, en SHORT: `Asian_High`).
   * **Take Profit:** Múltiplo de la amplitud del rango asiático (`TP = Entrada ± Multiplicador * Rango_Asiático`).

---

## 📊 Resumen de Auditoría y Test Ciego

> [!NOTE]
> **Aviso Metodológico:** Estrategia auditada con **1 fold Out-of-Sample (últimos 12 meses móviles)**.
> Se exige **$N_{OOS} \ge 20$ operaciones obligatorias** y **$N_{IS} \ge 30$** para admitir un activo como validado.

* **Histórico Completo:** Binance 2018–2026 en velas 1H (~50k a 75k velas por activo).
* **Comisiones:** 0.08% por lado (0.16% por trade) + slippage.
* **Grid Search In-Sample:** Recorre `sesión_asiática x ventana_entrada x dirección x EMA x TP_mult x timeout` = 3x2x3x4x6x5 = **2.160 combinaciones por moneda**.

### 🛡️ Análisis de Riesgo Institucional — v2 (2026-08-26)

> [!IMPORTANT]
> **Risk Filter v2:** Con el ajuste fino de Take Profits realistas ($1.5\times - 3.5\times$), filtros EMA y control de rachas
> ($Score = Calmar \times \sqrt{N} \times (WR/38)^2 \times Penalizaci\acute{o}n(Racha)$), la estrategia alcanza una robustez
> excepcional en el universo cripto intradiario.

* **Monedas Validadas (superan filtros de riesgo v2):** **35 de 37**
* **Monedas Descartadas:** **2 de 37** (SOL y HYPE no alcanzan los filtros OOS)
* **Beneficio Total Cartera OOS Validadas:** **+575.50 R**
* **Win Rate Medio OOS Validadas:** **46.3%**
* **Max Drawdown Medio OOS Validadas:** **6.23 R**
* **Racha Máxima Media OOS Validadas:** **5.0 trades**
* **Calmar Ratio Medio OOS Validadas:** **2.71**

| Top Activos Validados | Dirección | Sesión Asiática | Ventana Entrada | EMA | TP Multiplier | WR OOS | MaxDD | Racha | Calmar | PnL OOS |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **DYDX** | Solo SHORTS | 00:00-06:00 | 07:00-20:00 | EMA(200) | 2.5x | 45.7% | 7.35 R | 5 | 4.04 | **+29.72 R** |
| **DOT** | Solo SHORTS | 22:00-02:00 | 08:00-18:00 | EMA(100) | 3.5x | 42.4% | 7.88 R | 6 | 3.35 | **+26.38 R** |
| **BNB** | Ambos | 00:00-06:00 | 07:00-20:00 | EMA(100) | 4.0x | 47.4% | 5.29 R | 5 | 4.83 | **+25.55 R** |
| **NEAR** | Ambos | 22:00-02:00 | 08:00-18:00 | EMA(100) | 4.0x | 40.6% | 7.33 R | 5 | 3.35 | **+24.54 R** |
| **UNI** | Ambos | 00:00-08:00 | 07:00-20:00 | EMA(50) | 3.5x | 52.4% | 5.13 R | 5 | 4.72 | **+24.20 R** |
| **LINK** | Ambos | 00:00-06:00 | 08:00-18:00 | EMA(100) | 4.0x | 38.0% | 6.41 R | 6 | 3.69 | **+23.63 R** |
| **SHIB** | Solo SHORTS | 22:00-02:00 | 08:00-18:00 | EMA(50) | 4.0x | 41.7% | 4.21 R | 4 | 4.88 | **+20.58 R** |
| **HBAR** | Ambos | 00:00-06:00 | 07:00-20:00 | EMA(50) | 2.5x | 47.0% | 5.49 R | 4 | 3.46 | **+19.00 R** |
| **ETH** | Ambos | 22:00-02:00 | 08:00-18:00 | EMA(50) | 4.0x | 42.2% | 6.91 R | 5 | 2.66 | **+18.40 R** |
| **INJ** | Solo LONGS | 00:00-08:00 | 07:00-20:00 | EMA(200) | 2.0x | 47.3% | 7.82 R | 6 | 2.30 | **+18.01 R** |

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Listado exhaustivo de las 37 monedas con parámetros y métricas IS vs OOS.
* `asian_range_strategy_completa_36.pine`: Código fuente en **Pine Script v6** con auto-detección por ticker.
* `bot_config.json`: Configuración exportada lista para el bot de señales y ejecutores automáticos.
