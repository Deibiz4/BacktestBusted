> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_1h/stochrsi](../../bateria_1h/stochrsi/).

# #68: Stochastic RSI Overbought/Oversold (H1)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Mean Reversion
- **Timeframe:** H1 (1 Hora)
- **Pares Validados (Double Gate):** `0/10` (Ninguno)

---

## 📊 Tabla de Resultados Detallada

| Moneda | Estado | Direccion | Timeframe | Config | SL Multiplier | TP Multiplier | Timeout | IS Trades | IS WR (%) | IS PF | IS PnL (R) | IS MaxDD (R) | IS MaxStreak | IS Calmar | OOS Trades | OOS WR (%) | OOS PF | OOS PnL(R) | OOS MaxDD(R) | OOS MaxStreak | OOS Calmar | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EURUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | StochRSI(14,14,3,3) OS<25 / OB>75 | 1.5 | 2.5 | 24 barras H1 | 691 | 37.92 | 0.98 | -9.55 | 33.12 | 14 | -0.29 | 377 | 37.14 | 0.92 | -17.44 | 32.13 | 8 | -0.54 | FALLO (IS Deficitario) |
| GBPUSD | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 1H | StochRSI(14,14,3,3) OS<25 / OB>75 | 1.5 | 2.5 | 24 barras H1 | 699 | 41.34 | 1.12 | 49.77 | 23.52 | 8 | 2.12 | 365 | 41.37 | 1.07 | 13.64 | 25.64 | 8 | 0.53 | FALLO (MaxDD > 8R) |
| USDJPY | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | StochRSI(14,14,3,3) OS<25 / OB>75 | 1.5 | 2.5 | 24 barras H1 | 733 | 39.29 | 1.0 | 2.12 | 36.11 | 11 | 0.06 | 378 | 33.33 | 0.76 | -56.18 | 70.24 | 13 | -0.8 | FALLO (IS Deficitario) |
| USDCHF | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | StochRSI(14,14,3,3) OS<25 / OB>75 | 1.5 | 2.5 | 24 barras H1 | 661 | 37.07 | 0.86 | -57.27 | 66.22 | 13 | -0.86 | 365 | 41.64 | 1.07 | 13.87 | 18.11 | 15 | 0.77 | FALLO (IS Deficitario) |
| AUDUSD | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 1H | StochRSI(14,14,3,3) OS<25 / OB>75 | 1.5 | 2.5 | 24 barras H1 | 700 | 41.29 | 1.1 | 41.53 | 30.05 | 13 | 1.38 | 447 | 37.81 | 0.95 | -14.38 | 25.65 | 11 | -0.56 | FALLO (MaxDD > 8R) |
| USDCAD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | StochRSI(14,14,3,3) OS<25 / OB>75 | 1.5 | 2.5 | 24 barras H1 | 576 | 40.8 | 1.04 | 12.41 | 29.52 | 10 | 0.42 | 314 | 39.81 | 0.88 | -21.42 | 22.42 | 10 | -0.96 | FALLO (IS Deficitario) |
| XAUUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | StochRSI(14,14,3,3) OS<25 / OB>75 | 1.5 | 2.5 | 24 barras H1 | 511 | 36.79 | 0.88 | -37.94 | 58.11 | 10 | -0.65 | 375 | 37.6 | 0.9 | -22.96 | 33.2 | 12 | -0.69 | FALLO (IS Deficitario) |
| BTCUSDT | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | StochRSI(14,14,3,3) OS<25 / OB>75 | 1.5 | 2.5 | 24 barras H1 | 580 | 37.76 | 0.94 | -21.44 | 43.07 | 15 | -0.5 | 575 | 41.39 | 1.09 | 30.61 | 18.73 | 9 | 1.63 | FALLO (IS Deficitario) |
| ETHUSDT | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | StochRSI(14,14,3,3) OS<25 / OB>75 | 1.5 | 2.5 | 24 barras H1 | 600 | 39.83 | 0.97 | -9.19 | 32.72 | 10 | -0.28 | 555 | 42.52 | 1.1 | 30.41 | 15.95 | 8 | 1.91 | FALLO (IS Deficitario) |
| SOLUSDT | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | StochRSI(14,14,3,3) OS<25 / OB>75 | 1.5 | 2.5 | 24 barras H1 | 659 | 38.09 | 0.99 | -4.88 | 67.66 | 13 | -0.07 | 591 | 40.27 | 1.08 | 25.95 | 17.78 | 9 | 1.46 | FALLO (IS Deficitario) |
