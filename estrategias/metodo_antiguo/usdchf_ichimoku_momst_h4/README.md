> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_3/ichimoku_momst](../../bateria_3/ichimoku_momst/).

# #58: USDCHF — MomST + Ichimoku OR_NE (H4)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Trend Following / Confluencia
- **Timeframe:** H4 (4 Horas)
- **Pares Validados (Double Gate):** `0/10` (Ninguno)

---

## 📊 Tabla de Resultados Detallada

| Moneda | Estado | Direccion | Timeframe | Config | SL Multiplier | TP Multiplier | Timeout | IS Trades | IS WR (%) | IS PF | IS PnL (R) | IS MaxDD (R) | IS MaxStreak | IS Calmar | OOS Trades | OOS WR (%) | OOS PF | OOS PnL(R) | OOS MaxDD(R) | OOS MaxStreak | OOS Calmar | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| USDCHF | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | MomST + Ichimoku OR_NE | 1.5 | 2.5 | 60 barras H4 | 195 | 44.1 | 1.32 | 34.54 | 7.67 | 7 | 4.51 | 120 | 34.17 | 0.86 | -10.67 | 18.67 | 7 | -0.57 | FALLO (MaxDD > 8R) |
| EURUSD | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | MomST + Ichimoku OR_NE | 1.5 | 2.5 | 60 barras H4 | 240 | 40.83 | 1.15 | 21.33 | 20.33 | 8 | 1.05 | 121 | 35.54 | 0.92 | -6.33 | 18.67 | 11 | -0.34 | FALLO (MaxDD > 8R) |
| GBPUSD | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | MomST + Ichimoku OR_NE | 1.5 | 2.5 | 60 barras H4 | 253 | 38.74 | 1.05 | 8.33 | 30.0 | 20 | 0.28 | 132 | 37.12 | 0.97 | -2.59 | 21.0 | 14 | -0.12 | FALLO (MaxDD > 8R) |
| USDJPY | BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5) | Ambos (Longs + Shorts) | 4H | MomST + Ichimoku OR_NE | 1.5 | 2.5 | 60 barras H4 | 222 | 42.79 | 1.25 | 31.72 | 7.33 | 7 | 4.33 | 102 | 41.18 | 1.17 | 10.0 | 7.67 | 6 | 1.3 | BREAKEVEN (Calmar Bajo) |
| AUDUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | MomST + Ichimoku OR_NE | 1.5 | 2.5 | 60 barras H4 | 201 | 37.81 | 1.02 | 2.19 | 19.08 | 12 | 0.11 | 121 | 39.67 | 1.1 | 7.0 | 15.67 | 8 | 0.45 | FALLO (IS Deficitario) |
| USDCAD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | MomST + Ichimoku OR_NE | 1.5 | 2.5 | 60 barras H4 | 174 | 36.78 | 0.96 | -4.07 | 23.0 | 7 | -0.18 | 87 | 52.87 | 1.9 | 36.29 | 5.33 | 4 | 6.8 | FALLO (IS Deficitario) |
| NZDUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | MomST + Ichimoku OR_NE | 1.5 | 2.5 | 60 barras H4 | 236 | 37.29 | 0.99 | -1.33 | 18.0 | 8 | -0.07 | 128 | 39.06 | 1.07 | 5.33 | 13.67 | 7 | 0.39 | FALLO (IS Deficitario) |
| EURJPY | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | MomST + Ichimoku OR_NE | 1.5 | 2.5 | 60 barras H4 | 221 | 40.72 | 1.12 | 16.37 | 17.67 | 13 | 0.93 | 105 | 28.57 | 0.67 | -25.0 | 31.67 | 14 | -0.79 | FALLO (MaxDD > 8R) |
| GBPJPY | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | MomST + Ichimoku OR_NE | 1.5 | 2.5 | 60 barras H4 | 212 | 40.09 | 1.11 | 13.97 | 17.7 | 11 | 0.79 | 105 | 29.52 | 0.7 | -22.33 | 26.67 | 7 | -0.84 | FALLO (MaxDD > 8R) |
| AUDJPY | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | MomST + Ichimoku OR_NE | 1.5 | 2.5 | 60 barras H4 | 206 | 40.29 | 1.11 | 13.01 | 26.75 | 13 | 0.49 | 114 | 34.21 | 0.87 | -10.0 | 16.0 | 8 | -0.62 | FALLO (MaxDD > 8R) |
