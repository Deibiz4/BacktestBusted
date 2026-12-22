> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_1h/renko](../../bateria_1h/renko/).

# #66: Renko Breakout (H1)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Breakout / Sin Ruido Temporal
- **Timeframe:** H1 (1 Hora)
- **Pares Validados (Double Gate):** `0/10` (Ninguno)

---

## 📊 Tabla de Resultados Detallada

| Moneda | Estado | Direccion | Timeframe | Config | SL Multiplier | TP Multiplier | Timeout | IS Trades | IS WR (%) | IS PF | IS PnL (R) | IS MaxDD (R) | IS MaxStreak | IS Calmar | OOS Trades | OOS WR (%) | OOS PF | OOS PnL(R) | OOS MaxDD(R) | OOS MaxStreak | OOS Calmar | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EURUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | Renko ATR(14) 2-Box Continuation | 1.5 | 3.0 | 24 barras H1 | 521 | 34.17 | 0.98 | -7.76 | 35.25 | 11 | -0.22 | 260 | 33.85 | 0.94 | -10.48 | 42.13 | 13 | -0.25 | FALLO (IS Deficitario) |
| GBPUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | Renko ATR(14) 2-Box Continuation | 1.5 | 3.0 | 24 barras H1 | 524 | 33.02 | 0.92 | -28.24 | 38.99 | 14 | -0.72 | 280 | 37.5 | 1.12 | 20.85 | 15.87 | 8 | 1.31 | FALLO (IS Deficitario) |
| USDJPY | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 1H | Renko ATR(14) 2-Box Continuation | 1.5 | 3.0 | 24 barras H1 | 382 | 39.79 | 1.2 | 43.45 | 20.84 | 8 | 2.08 | 164 | 39.02 | 1.13 | 12.92 | 11.65 | 11 | 1.11 | FALLO (MaxDD > 8R) |
| USDCHF | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 1H | Renko ATR(14) 2-Box Continuation | 1.5 | 3.0 | 24 barras H1 | 333 | 37.84 | 1.11 | 22.37 | 19.61 | 15 | 1.14 | 190 | 37.37 | 1.0 | 0.45 | 12.3 | 11 | 0.04 | FALLO (MaxDD > 8R) |
| AUDUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | Renko ATR(14) 2-Box Continuation | 1.5 | 3.0 | 24 barras H1 | 367 | 34.88 | 0.91 | -21.63 | 32.6 | 11 | -0.66 | 263 | 37.26 | 1.09 | 13.76 | 20.32 | 14 | 0.68 | FALLO (IS Deficitario) |
| USDCAD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | Renko ATR(14) 2-Box Continuation | 1.5 | 3.0 | 24 barras H1 | 217 | 35.02 | 0.74 | -34.84 | 45.08 | 7 | -0.77 | 87 | 47.13 | 1.69 | 27.34 | 8.09 | 6 | 3.38 | FALLO (IS Deficitario) |
| XAUUSD | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 1H | Renko ATR(14) 2-Box Continuation | 1.5 | 3.0 | 24 barras H1 | 270 | 38.89 | 1.15 | 24.93 | 13.26 | 9 | 1.88 | 184 | 33.15 | 0.93 | -8.08 | 22.61 | 10 | -0.36 | FALLO (MaxDD > 8R) |
| BTCUSDT | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | Renko ATR(14) 2-Box Continuation | 1.5 | 3.0 | 24 barras H1 | 399 | 36.34 | 1.02 | 5.63 | 16.77 | 11 | 0.34 | 377 | 36.6 | 1.09 | 21.08 | 22.81 | 12 | 0.92 | FALLO (IS Deficitario) |
| ETHUSDT | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 1H | Renko ATR(14) 2-Box Continuation | 1.5 | 3.0 | 24 barras H1 | 378 | 38.62 | 1.18 | 40.54 | 17.0 | 14 | 2.38 | 367 | 35.97 | 1.05 | 10.11 | 19.2 | 9 | 0.53 | FALLO (MaxDD > 8R) |
| SOLUSDT | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 1H | Renko ATR(14) 2-Box Continuation | 1.5 | 3.0 | 24 barras H1 | 458 | 36.46 | 1.08 | 23.13 | 19.18 | 11 | 1.21 | 428 | 35.28 | 1.01 | 2.87 | 32.98 | 11 | 0.09 | FALLO (MaxDD > 8R) |
