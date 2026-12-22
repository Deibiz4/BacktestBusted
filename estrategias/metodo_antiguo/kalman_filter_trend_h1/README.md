> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_1h/kalman](../../bateria_1h/kalman/).

# #63: Kalman Filter Trend Estimation (H1)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Estadístico / Señales y Estimación de Estado
- **Timeframe:** H1 (1 Hora)
- **Pares Validados (Double Gate):** `0/10` (Ninguno)

---

## 📊 Tabla de Resultados Detallada

| Moneda | Estado | Direccion | Timeframe | Config | SL Multiplier | TP Multiplier | Timeout | IS Trades | IS WR (%) | IS PF | IS PnL (R) | IS MaxDD (R) | IS MaxStreak | IS Calmar | OOS Trades | OOS WR (%) | OOS PF | OOS PnL(R) | OOS MaxDD(R) | OOS MaxStreak | OOS Calmar | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EURUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | Kalman 1D (q=1e-4, r=1e-2) | 1.5 | 3.0 | 30 barras H1 | 582 | 32.3 | 0.9 | -40.21 | 60.49 | 12 | -0.66 | 311 | 34.41 | 0.98 | -5.05 | 29.53 | 11 | -0.17 | FALLO (IS Deficitario) |
| GBPUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | Kalman 1D (q=1e-4, r=1e-2) | 1.5 | 3.0 | 30 barras H1 | 587 | 34.41 | 0.97 | -10.65 | 45.19 | 12 | -0.24 | 307 | 35.5 | 1.03 | 6.2 | 20.89 | 9 | 0.3 | FALLO (IS Deficitario) |
| USDJPY | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 1H | Kalman 1D (q=1e-4, r=1e-2) | 1.5 | 3.0 | 30 barras H1 | 511 | 40.31 | 1.26 | 77.1 | 15.06 | 10 | 5.12 | 281 | 33.81 | 0.98 | -4.16 | 25.24 | 13 | -0.16 | FALLO (MaxDD > 8R) |
| USDCHF | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | Kalman 1D (q=1e-4, r=1e-2) | 1.5 | 3.0 | 30 barras H1 | 536 | 36.19 | 1.01 | 4.87 | 30.24 | 11 | 0.16 | 292 | 33.22 | 0.88 | -22.75 | 38.49 | 13 | -0.59 | FALLO (IS Deficitario) |
| AUDUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | Kalman 1D (q=1e-4, r=1e-2) | 1.5 | 3.0 | 30 barras H1 | 533 | 32.46 | 0.87 | -46.88 | 64.82 | 13 | -0.72 | 306 | 36.93 | 1.09 | 16.4 | 13.85 | 9 | 1.18 | FALLO (IS Deficitario) |
| USDCAD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | Kalman 1D (q=1e-4, r=1e-2) | 1.5 | 3.0 | 30 barras H1 | 476 | 34.45 | 0.84 | -49.59 | 54.8 | 17 | -0.9 | 248 | 37.5 | 1.05 | 7.42 | 24.48 | 11 | 0.3 | FALLO (IS Deficitario) |
| XAUUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | Kalman 1D (q=1e-4, r=1e-2) | 1.5 | 3.0 | 30 barras H1 | 409 | 35.7 | 0.98 | -4.76 | 22.89 | 10 | -0.21 | 284 | 38.73 | 1.19 | 31.54 | 20.69 | 11 | 1.52 | FALLO (IS Deficitario) |
| BTCUSDT | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 1H | Kalman 1D (q=1e-4, r=1e-2) | 1.5 | 3.0 | 30 barras H1 | 445 | 36.85 | 1.09 | 25.91 | 22.04 | 9 | 1.18 | 406 | 37.68 | 1.08 | 20.64 | 16.03 | 8 | 1.29 | FALLO (MaxDD > 8R) |
| ETHUSDT | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 1H | Kalman 1D (q=1e-4, r=1e-2) | 1.5 | 3.0 | 30 barras H1 | 456 | 34.43 | 0.99 | -3.67 | 37.05 | 12 | -0.1 | 426 | 38.03 | 1.13 | 34.03 | 14.81 | 9 | 2.3 | FALLO (IS Deficitario) |
| SOLUSDT | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 1H | Kalman 1D (q=1e-4, r=1e-2) | 1.5 | 3.0 | 30 barras H1 | 440 | 37.95 | 1.13 | 34.85 | 23.1 | 9 | 1.51 | 428 | 37.62 | 1.15 | 38.63 | 15.37 | 12 | 2.51 | FALLO (MaxDD > 8R) |
