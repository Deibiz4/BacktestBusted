> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_1h/chop](../../bateria_1h/chop/).

# #62: Choppiness Index como Filtro de Régimen (H1)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Estadístico / Volatilidad Fractal
- **Timeframe:** H1 (1 Hora)
- **Pares Validados (Double Gate):** `0/10` (Ninguno)

---

## 📊 Tabla de Resultados Detallada

| Moneda | Estado | Direccion | Timeframe | Config | SL Multiplier | TP Multiplier | Timeout | IS Trades | IS WR (%) | IS PF | IS PnL (R) | IS MaxDD (R) | IS MaxStreak | IS Calmar | OOS Trades | OOS WR (%) | OOS PF | OOS PnL(R) | OOS MaxDD(R) | OOS MaxStreak | OOS Calmar | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EURUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | CHOP(14)<38.2 + EMA(50,200) | 1.5 | 3.0 | 24 barras H1 | 232 | 32.76 | 0.96 | -6.18 | 29.21 | 9 | -0.21 | 98 | 39.8 | 1.26 | 15.07 | 9.0 | 7 | 1.67 | FALLO (IS Deficitario) |
| GBPUSD | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 1H | CHOP(14)<38.2 + EMA(50,200) | 1.5 | 3.0 | 24 barras H1 | 229 | 36.24 | 1.1 | 14.53 | 12.39 | 10 | 1.17 | 106 | 32.08 | 0.92 | -5.8 | 13.8 | 8 | -0.42 | FALLO (MaxDD > 8R) |
| USDJPY | BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5) | Ambos (Longs + Shorts) | 1H | CHOP(14)<38.2 + EMA(50,200) | 1.5 | 3.0 | 24 barras H1 | 165 | 41.82 | 1.35 | 32.65 | 12.0 | 9 | 2.72 | 65 | 41.54 | 1.29 | 10.06 | 8.0 | 6 | 1.26 | BREAKEVEN (Calmar Bajo) |
| USDCHF | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 1H | CHOP(14)<38.2 + EMA(50,200) | 1.5 | 3.0 | 24 barras H1 | 124 | 36.29 | 1.08 | 6.54 | 15.0 | 9 | 0.44 | 51 | 33.33 | 0.95 | -1.71 | 11.26 | 10 | -0.15 | FALLO (MaxDD > 8R) |
| AUDUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | CHOP(14)<38.2 + EMA(50,200) | 1.5 | 3.0 | 24 barras H1 | 145 | 30.34 | 0.73 | -26.14 | 39.33 | 8 | -0.66 | 127 | 34.65 | 0.96 | -2.82 | 16.89 | 6 | -0.17 | FALLO (IS Deficitario) |
| USDCAD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | CHOP(14)<38.2 + EMA(50,200) | 1.5 | 3.0 | 24 barras H1 | 44 | 18.18 | 0.5 | -14.52 | 20.52 | 21 | -0.71 | 24 | 50.0 | 1.38 | 4.23 | 3.36 | 4 | 1.26 | FALLO (IS Deficitario) |
| XAUUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | CHOP(14)<38.2 + EMA(50,200) | 1.5 | 3.0 | 24 barras H1 | 126 | 35.71 | 1.03 | 2.72 | 18.93 | 9 | 0.14 | 80 | 43.75 | 1.47 | 20.25 | 8.0 | 8 | 2.53 | FALLO (IS Deficitario) |
| BTCUSDT | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | CHOP(14)<38.2 + EMA(50,200) | 1.5 | 3.0 | 24 barras H1 | 164 | 34.15 | 1.0 | -0.34 | 16.72 | 13 | -0.02 | 140 | 35.71 | 1.07 | 6.17 | 16.95 | 8 | 0.36 | FALLO (IS Deficitario) |
| ETHUSDT | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 1H | CHOP(14)<38.2 + EMA(50,200) | 1.5 | 3.0 | 24 barras H1 | 156 | 38.46 | 1.17 | 15.79 | 15.24 | 9 | 1.04 | 150 | 38.67 | 1.2 | 17.44 | 12.41 | 8 | 1.4 | FALLO (MaxDD > 8R) |
| SOLUSDT | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | CHOP(14)<38.2 + EMA(50,200) | 1.5 | 3.0 | 24 barras H1 | 210 | 34.29 | 1.02 | 2.53 | 19.08 | 10 | 0.13 | 182 | 34.07 | 0.95 | -6.28 | 20.38 | 9 | -0.31 | FALLO (IS Deficitario) |
