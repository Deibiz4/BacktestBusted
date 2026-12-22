> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_3/cci_obv](../../bateria_3/cci_obv/).

# #59: GBPUSD — CCI + OBV (H4)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Momentum / Volumen
- **Timeframe:** H4 (4 Horas)
- **Pares Validados (Double Gate):** `0/10` (Ninguno)

---

## 📊 Tabla de Resultados Detallada

| Moneda | Estado | Direccion | Timeframe | Config | SL Multiplier | TP Multiplier | Timeout | IS Trades | IS WR (%) | IS PF | IS PnL (R) | IS MaxDD (R) | IS MaxStreak | IS Calmar | OOS Trades | OOS WR (%) | OOS PF | OOS PnL(R) | OOS MaxDD(R) | OOS MaxStreak | OOS Calmar | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GBPUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | CCI(30) ±125 + OBV EMA(8,26) | 1.5 | 2.5 | 50 barras H4 | 162 | 35.8 | 0.93 | -7.33 | 25.33 | 10 | -0.29 | 75 | 37.33 | 0.99 | -0.33 | 10.0 | 8 | -0.03 | FALLO (IS Deficitario) |
| EURUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | CCI(30) ±125 + OBV EMA(8,26) | 1.5 | 2.5 | 50 barras H4 | 161 | 36.02 | 0.94 | -6.33 | 14.67 | 10 | -0.43 | 81 | 35.8 | 0.93 | -3.67 | 15.33 | 8 | -0.24 | FALLO (IS Deficitario) |
| USDJPY | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | CCI(30) ±125 + OBV EMA(8,26) | 1.5 | 2.5 | 50 barras H4 | 173 | 36.99 | 0.98 | -2.33 | 20.67 | 7 | -0.11 | 79 | 32.91 | 0.82 | -9.67 | 17.67 | 13 | -0.55 | FALLO (IS Deficitario) |
| USDCHF | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | CCI(30) ±125 + OBV EMA(8,26) | 1.5 | 2.5 | 50 barras H4 | 146 | 37.67 | 1.01 | 0.67 | 8.67 | 7 | 0.08 | 82 | 32.93 | 0.82 | -10.0 | 11.33 | 8 | -0.88 | FALLO (IS Deficitario) |
| AUDUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | CCI(30) ±125 + OBV EMA(8,26) | 1.5 | 2.5 | 50 barras H4 | 151 | 33.77 | 0.85 | -15.0 | 16.67 | 7 | -0.9 | 88 | 39.77 | 1.1 | 5.33 | 10.67 | 7 | 0.5 | FALLO (IS Deficitario) |
| USDCAD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | CCI(30) ±125 + OBV EMA(8,26) | 1.5 | 2.5 | 50 barras H4 | 133 | 36.84 | 0.97 | -2.33 | 16.67 | 8 | -0.14 | 81 | 37.04 | 0.98 | -1.0 | 10.0 | 10 | -0.1 | FALLO (IS Deficitario) |
| NZDUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | CCI(30) ±125 + OBV EMA(8,26) | 1.5 | 2.5 | 50 barras H4 | 157 | 36.31 | 0.95 | -5.0 | 15.67 | 9 | -0.32 | 94 | 43.62 | 1.29 | 15.33 | 4.67 | 4 | 3.29 | FALLO (IS Deficitario) |
| EURJPY | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | CCI(30) ±125 + OBV EMA(8,26) | 1.5 | 2.5 | 50 barras H4 | 145 | 37.93 | 1.02 | 1.67 | 22.67 | 14 | 0.07 | 78 | 33.33 | 0.83 | -8.67 | 16.33 | 10 | -0.53 | FALLO (IS Deficitario) |
| GBPJPY | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | CCI(30) ±125 + OBV EMA(8,26) | 1.5 | 2.5 | 50 barras H4 | 159 | 37.74 | 1.01 | 1.0 | 23.67 | 8 | 0.04 | 76 | 27.63 | 0.64 | -20.0 | 19.0 | 11 | -1.05 | FALLO (IS Deficitario) |
| AUDJPY | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | CCI(30) ±125 + OBV EMA(8,26) | 1.5 | 2.5 | 50 barras H4 | 143 | 38.46 | 1.04 | 3.67 | 19.0 | 10 | 0.19 | 85 | 36.47 | 0.96 | -2.33 | 10.33 | 7 | -0.23 | FALLO (IS Deficitario) |
