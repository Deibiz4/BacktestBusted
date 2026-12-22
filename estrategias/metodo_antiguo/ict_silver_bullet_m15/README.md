> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_3/silver_bullet](../../bateria_3/silver_bullet/).

# #70: ICT Silver Bullet (M15)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Smart Money Concepts / Ventanas Horarias
- **Timeframe:** M15 (15 Minutos)
- **Pares Validados (Double Gate):** `0/10` (Ninguno)

---

## 📊 Tabla de Resultados Detallada

| Moneda | Estado | Direccion | Timeframe | Config | TP Multiplier | Timeout | IS Trades | IS WR (%) | IS PF | IS PnL (R) | IS MaxDD (R) | IS MaxStreak | IS Calmar | OOS Trades | OOS WR (%) | OOS PF | OOS PnL(R) | OOS MaxDD(R) | OOS MaxStreak | OOS Calmar | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EURUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | M15 | Silver Bullet Windows 7h,14h,18h UTC + FVG | 2.0 | 16 barras M15 (4h) | 88 | 38.64 | 0.93 | -3.01 | 10.03 | 8 | -0.3 | 27 | 48.15 | 1.31 | 3.87 | 3.6 | 4 | 1.08 | FALLO (IS Deficitario) |
| GBPUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | M15 | Silver Bullet Windows 7h,14h,18h UTC + FVG | 2.0 | 16 barras M15 (4h) | 106 | 41.51 | 1.0 | 0.01 | 8.41 | 8 | 0.0 | 35 | 20.0 | 0.34 | -15.58 | 16.56 | 9 | -0.94 | FALLO (IS Deficitario) |
| USDJPY | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | M15 | Silver Bullet Windows 7h,14h,18h UTC + FVG | 2.0 | 16 barras M15 (4h) | 64 | 40.62 | 0.75 | -7.54 | 9.88 | 5 | -0.76 | 21 | 28.57 | 0.54 | -6.48 | 10.13 | 6 | -0.64 | FALLO (IS Deficitario) |
| USDCHF | MUESTRA INSUFICIENTE (Sin Confianza) | Ambos (Longs + Shorts) | M15 | Silver Bullet Windows 7h,14h,18h UTC + FVG | 2.0 | 16 barras M15 (4h) | 65 | 44.62 | 1.01 | 0.31 | 12.16 | 7 | 0.03 | 17 | 29.41 | 0.46 | -6.3 | 5.3 | 4 | -1.19 | SIN CONFIANZA (N Bajo) |
| AUDUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | M15 | Silver Bullet Windows 7h,14h,18h UTC + FVG | 2.0 | 16 barras M15 (4h) | 114 | 42.98 | 0.99 | -0.75 | 10.25 | 9 | -0.07 | 31 | 35.48 | 0.91 | -1.71 | 4.65 | 5 | -0.37 | FALLO (IS Deficitario) |
| USDCAD | MUESTRA INSUFICIENTE (Sin Confianza) | Ambos (Longs + Shorts) | M15 | Silver Bullet Windows 7h,14h,18h UTC + FVG | 2.0 | 16 barras M15 (4h) | 17 | 52.94 | 1.11 | 0.72 | 2.35 | 3 | 0.31 | 3 | 0.0 | 0.0 | -1.31 | 0.31 | 3 | -4.18 | SIN CONFIANZA (N Bajo) |
| XAUUSD | BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5) | Ambos (Longs + Shorts) | M15 | Silver Bullet Windows 7h,14h,18h UTC + FVG | 2.0 | 16 barras M15 (4h) | 59 | 50.85 | 1.65 | 14.76 | 4.53 | 4 | 3.26 | 25 | 44.0 | 1.12 | 1.24 | 4.13 | 3 | 0.3 | BREAKEVEN (Calmar Bajo) |
| BTCUSDT | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | M15 | Silver Bullet Windows 7h,14h,18h UTC + FVG | 2.0 | 16 barras M15 (4h) | 83 | 33.73 | 0.65 | -15.35 | 15.17 | 7 | -1.01 | 38 | 42.11 | 1.3 | 5.56 | 6.96 | 8 | 0.8 | FALLO (IS Deficitario) |
| ETHUSDT | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | M15 | Silver Bullet Windows 7h,14h,18h UTC + FVG | 2.0 | 16 barras M15 (4h) | 72 | 40.28 | 1.04 | 1.42 | 6.86 | 6 | 0.21 | 36 | 47.22 | 1.42 | 6.38 | 7.95 | 6 | 0.8 | FALLO (IS Deficitario) |
| SOLUSDT | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | M15 | Silver Bullet Windows 7h,14h,18h UTC + FVG | 2.0 | 16 barras M15 (4h) | 75 | 37.33 | 0.68 | -12.89 | 20.46 | 5 | -0.63 | 38 | 47.37 | 1.31 | 5.18 | 5.23 | 4 | 0.99 | FALLO (IS Deficitario) |
