> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_1h/hma](../../bateria_1h/hma/).

# #65: Hull Moving Average (HMA) Crossover (H4)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Trend Following
- **Timeframe:** H4 (4 Horas)
- **Pares Validados (Double Gate):** `0/10` (Ninguno)

---

## 📊 Tabla de Resultados Detallada

| Moneda | Estado | Direccion | Timeframe | Config | SL Multiplier | TP Multiplier | Timeout | IS Trades | IS WR (%) | IS PF | IS PnL (R) | IS MaxDD (R) | IS MaxStreak | IS Calmar | OOS Trades | OOS WR (%) | OOS PF | OOS PnL(R) | OOS MaxDD(R) | OOS MaxStreak | OOS Calmar | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EURUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | HMA(12) x HMA(36) | 1.5 | 3.0 | 40 barras H4 | 158 | 34.81 | 1.01 | 0.92 | 9.34 | 6 | 0.1 | 83 | 32.53 | 0.94 | -3.54 | 21.92 | 14 | -0.16 | FALLO (IS Deficitario) |
| GBPUSD | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | HMA(12) x HMA(36) | 1.5 | 3.0 | 40 barras H4 | 150 | 39.33 | 1.22 | 19.74 | 10.19 | 6 | 1.94 | 86 | 27.91 | 0.77 | -14.12 | 21.12 | 12 | -0.67 | FALLO (MaxDD > 8R) |
| USDJPY | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | HMA(12) x HMA(36) | 1.5 | 3.0 | 40 barras H4 | 160 | 38.12 | 1.22 | 21.47 | 7.79 | 6 | 2.76 | 67 | 40.3 | 1.27 | 10.41 | 10.7 | 6 | 0.97 | FALLO (MaxDD > 8R) |
| USDCHF | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | HMA(12) x HMA(36) | 1.5 | 3.0 | 40 barras H4 | 139 | 37.41 | 1.07 | 6.25 | 15.63 | 8 | 0.4 | 73 | 38.36 | 1.04 | 1.95 | 14.95 | 8 | 0.13 | FALLO (MaxDD > 8R) |
| AUDUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | HMA(12) x HMA(36) | 1.5 | 3.0 | 40 barras H4 | 159 | 32.7 | 0.92 | -8.69 | 24.47 | 7 | -0.36 | 99 | 29.29 | 0.79 | -14.77 | 23.22 | 9 | -0.64 | FALLO (IS Deficitario) |
| USDCAD | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | HMA(12) x HMA(36) | 1.5 | 3.0 | 40 barras H4 | 130 | 37.69 | 1.08 | 6.23 | 9.89 | 9 | 0.63 | 83 | 31.33 | 0.88 | -6.87 | 13.87 | 8 | -0.5 | FALLO (MaxDD > 8R) |
| NZDUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | HMA(12) x HMA(36) | 1.5 | 3.0 | 40 barras H4 | 168 | 33.33 | 0.97 | -3.75 | 20.36 | 9 | -0.18 | 82 | 42.68 | 1.45 | 20.54 | 8.0 | 5 | 2.57 | FALLO (IS Deficitario) |
| EURJPY | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | HMA(12) x HMA(36) | 1.5 | 3.0 | 40 barras H4 | 157 | 35.03 | 1.0 | -0.23 | 16.0 | 11 | -0.01 | 73 | 28.77 | 0.78 | -11.26 | 17.98 | 9 | -0.63 | FALLO (IS Deficitario) |
| GBPJPY | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | HMA(12) x HMA(36) | 1.5 | 3.0 | 40 barras H4 | 144 | 33.33 | 0.98 | -2.2 | 25.86 | 8 | -0.09 | 72 | 36.11 | 1.04 | 1.62 | 10.49 | 6 | 0.15 | FALLO (IS Deficitario) |
| AUDJPY | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | HMA(12) x HMA(36) | 1.5 | 3.0 | 40 barras H4 | 156 | 35.9 | 1.02 | 1.77 | 19.13 | 7 | 0.09 | 81 | 35.8 | 1.06 | 3.09 | 15.53 | 12 | 0.2 | FALLO (IS Deficitario) |
