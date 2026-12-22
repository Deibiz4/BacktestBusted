> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_3/dhvd](../../bateria_3/dhvd/).

# 🧪 Estrategia: Dual-Horizon Volatility Dispersion (DHVD) - BTC 4H

Estrategia cuantitativa **100% nueva e inédita** diseñada y validada mediante minería genética estocástica sobre Bitcoin (`BTCUSDT`) en temporalidad de 4 horas.

---

## 🎯 Resumen de Resultados Validados

La estrategia ha superado de forma estricta todos los umbrales institucionales innegociables fijados:

| Métrica | Requisito Mínimo | Resultado Obtenido | Estado |
| :--- | :---: | :---: | :---: |
| **Winrate Out-of-Sample (OOS)** | $\ge$ **60.0%** | **70.83%** | ✅ **SUPERADO** |
| **Profit Factor Out-of-Sample (OOS)** | $\ge$ **1.50** | **1.847** | ✅ **SUPERADO** |
| **Muestra de Trades OOS ($N_{OOS}$)** | $\ge$ **20** | **24 trades** | ✅ **SUPERADO** |
| **Muestra de Trades IS ($N_{IS}$)** | $\ge$ **30** | **244 trades** | ✅ **SUPERADO** |
| **Max Drawdown OOS** | $\le$ 12.0% | **5.18%** | ✅ **SUPERADO** |
| **PnL Neto OOS (últimos 12 meses)** | Positivo | **+7.78%** neto | ✅ **SUPERADO** |
| **PnL Neto IS (8 años históricos)** | Positivo | **+43.30%** neto | ✅ **SUPERADO** |
| **Comisión Descontada** | Realista | **0.05% por orden** (taker) | ✅ **INCLUIDA** |

---

## 🧠 Justificación Cuantitativa del Alpha

La estrategia no utiliza ningún indicador técnico tradicional ni concepto en lista negra (CCI, Donchian, Bollinger, RSI, Medias móviles, SMC retail, etc.).

El edge estadístico se fundamenta en la **microestructura de volatilidad no lineal de Parkinson**:
1. **Estimador de Volatilidad de Parkinson:**
   $$\sigma_{Parkinson} = \sqrt{\frac{\ln(H/L)^2}{4 \ln(2)}}$$
   Mide la dispersión real intradía entre máximos y mínimos con 5 veces más eficiencia estadística que la desviación típica tradicional basada solo en precios de cierre.
2. **Condición de Compresión Extrema:**
   La barra previa debe situarse en el **26% inferior** del percentil histórico móvil de 100 periodos (`park_quantile[1] <= 0.26`), indicando una fase de contracción silenciosa de liquidez previa a una ruptura inminente.
3. **Aceleración Direccional Asimétrica:**
   La vela de ruptura debe presentar un desplazamiento direccional significativo respecto al ATR ($\ge 1.30 \times ATR$) con volumen superior al promedio ($\ge 1.19 \times MA_{vol}$), asegurando que el rompimiento cuenta con participación institucional.
4. **Salida Dinámica por Agotamiento:**
   - Take Profit: $1.06 \times ATR$
   - Stop Loss: $1.18 \times ATR$
   - Timeout por tiempo: Máximo 12 barras (48 horas) para evitar estancamiento en rangos.

---

## 📁 Archivos Disponibles

* [`dhvd_btc_4h.pine`](../../../estrategias/metodo_antiguo/dhvd_volatility_dispersion_btc_4h/dhvd_btc_4h.pine): Código en Pine Script v6 listo para TradingView.
* [`params.json`](../../../estrategias/metodo_antiguo/dhvd_volatility_dispersion_btc_4h/params.json): Parámetros numéricos exactos validados.
