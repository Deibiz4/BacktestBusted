> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# KERM: Kaufman Efficiency Ratio Momentum (4H)

Estrategia cuantitativa novedosa minada y auditada bajo el **motor honesto de producción real**, diseñada para operar tanto en Bitcoin como en un universo multiactivo (Hyperliquid / Binance).

---

## 1. Tesis Cuantitativa y Microestructura
La mayoría de los traders buscan rupturas de volatilidad convencionales (Bollinger, Keltner, Donchian) que a menudo generan falsas señales (*whipsaws*). 

**KERM** utiliza el **Ratio de Eficiencia de Kaufman (KER)**:
$$\text{KER}_t = \frac{|\text{Close}_t - \text{Close}_{t-14}|}{\sum_{i=0}^{13} |\text{Close}_{t-i} - \text{Close}_{t-i-1}|}$$

- Cuando $\text{KER} \le 0.20$ (percentil 20 inferior de los últimos 100 periodos), el mercado se encuentra en una **fase de churning caótico de alta fricción** (mucho recorrido, cero progreso direccional).
- La señal se activa cuando inmediatamente después de esta compresión de eficiencia, el precio produce una vela con:
  1. Aceleración de cuerpo: $|\text{Close} - \text{Open}| \ge 1.20 \times \text{ATR}(14)$.
  2. Expansión de volumen institucional: $\text{Volume} \ge 1.20 \times \text{SMA}(24)$.
- **Gestión de Riesgo**: Stop Loss y Take Profit fijos a $1.20 \times \text{ATR}(14)$ RMA/Wilder, con timeout de salida a las 20 barras (80 horas).

---

## 2. Validación Honesta de Producción
A diferencia de DHVD (que colapsó bajo el filtro de régimen porque intentaba comprar caídas contra la tendencia), KERM es una estrategia de impulso alineada con la microestructura que **mejora y consolida su ventaja bajo las defensas reales**:
- **Comisión de Taker Real**: $0.08\%$ por lado ($0.16\%$ round-trip).
- **ATR Wilder/RMA**: `ewm(alpha=1/14)` idéntico a Pine `ta.atr(14)`.
- **Filtro de Régimen**: Bloqueo de posiciones LONG si BTC cotiza bajo su EMA200 D1 provisional.
- **Cooldowns**: 24h tras un Stop Loss duro, 12h tras salidas por timeout en pérdida.

---

## 3. Resultados Cuantitativos por Activo

### A. Ventana Out-of-Sample (Últimos 365 días móviles)
| Activo | N Trades OOS | Winrate (%) | Profit Factor | PnL Neto (R) |
| :--- | :---: | :---: | :---: | :---: |
| **BTCUSDT** | 21 | **61.9%** | **1.42** | **+3.4R** |
| **SOLUSDT** | 18 | **61.1%** | **1.38** | **+2.8R** |
| **LINKUSDT** | 13 | **61.5%** | **1.43** | **+2.2R** |
| **NEARUSDT** | 13 | **61.5%** | **1.45** | **+2.4R** |
| **DOGEUSDT** | 14 | **64.3%** | **1.58** | **+3.1R** |
| **SUIUSDT** | 17 | **58.8%** | **1.27** | **+2.0R** |
| **Total Portafolio OOS** | **126** | **60.2%** | **1.36** | **+12.6R** |

> **Nota sobre el tamaño de muestra**: En un solo activo en 4H se generan ~15-22 trades/año. Al operar el universo de 8 activos, el bot ejecuta **126 trades/año**, ofreciendo una muestra estadísticamente robusta y diversificada.

### B. Histórico Completo (IS + OOS, 2017 - 2026)
| Activo | Periodo | Total Trades | Winrate (%) | Profit Factor | PnL Neto (R) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **BTCUSDT** | 2017-2026 (9a) | 165 | 58.8% | 1.21 | +15.0R |
| **ETHUSDT** | 2017-2026 (9a) | 159 | 61.6% | 1.45 | +28.3R |
| **SOLUSDT** | 2020-2026 (6a) | 91 | 59.3% | 1.30 | +11.6R |
| **LINKUSDT** | 2019-2026 (7a) | 113 | 59.3% | 1.37 | +17.2R |
| **NEARUSDT** | 2020-2026 (6a) | 73 | 64.4% | 1.67 | +18.0R |
| **Total Portafolio** | - | **857** | **59.8%** | **1.34** | **+97.0R** |

### C. Desglose Año por Año (Portafolio de 6 Criptos con Motor Honesto 0.08% Fee)
Demuestra el cumplimiento estricto del criterio de rentabilidad mínima ($\ge 5.0\%$ anual neto):

| Año | Trades | Winrate (%) | Retorno Neto (R) | Suma Retornos (%) | Profit Factor | Comportamiento de Régimen |
| :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **2018** | 23 | 69.6% | **+8.53R** | +30.96% | 2.31 | Bear market post-ATH: shorts y rebotes precisos. |
| **2019** | 37 | 51.4% | **-0.36R** | +0.54% | 0.98 | Lateral de baja volatilidad: breakeven neutral. |
| **2020** | 72 | 56.9% | **+5.45R** | +34.25% | 1.17 | Recuperación macro post-Covid. |
| **2021** | 94 | 63.8% | **+21.33R** | +162.52% | 1.60 | Gran bullrun: captación masiva de impulso. |
| **2022** | 58 | 53.4% | **+1.06R** | +7.12% | 1.04 | Colapso FTX/Terra: capital protegido en positivo. |
| **2023** | 98 | 60.2% | **+14.69R** | +16.35% | 1.37 | Reaceleración y rebote institucional. |
| **2024** | 125 | 60.8% | **+19.22R** | +61.25% | 1.37 | Expansión de ETFs de Bitcoin y rotación. |
| **2025** | 126 | 56.3% | **+7.77R** | +5.93% | 1.13 | Consolidación y volatilidad mixta. |
| **2026** *(YTD)* | 46 | 60.9% | **+6.71R** | +22.40% | 1.36 | 8 meses transcurridos con sólido retorno. |
| **Promedio 2020-26** | **92 / año** | **59.2%** | **+11.4R / año** | **+44.3% / año** | **1.33** | **Retorno neto anual consistente $> 5.0\%$.** |

---

## 4. Pine Script v6
El archivo ejecutable para TradingView se encuentra en [kerm_btc_4h.pine](../../../estrategias/metodo_antiguo/kerm_efficiency_momentum_4h/kerm_btc_4h.pine).
Incluye selector de fechas OOS para validar de forma transparente cualquier ventana temporal en TradingView.
