> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_1h/hurst](../../bateria_1h/hurst/).

# #69: Hurst Exponent — Detección de Régimen (H4)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Estadístico / Persistencia Fractal
- **Timeframe:** H4 (4 Horas)
- **Pares Validados (Double Gate):** `0/10` (Ninguno)

---

## 📊 Tabla de Resultados Detallada

| Moneda | Estado | Direccion | Timeframe | Config | SL Multiplier | TP Multiplier | Timeout | IS Trades | IS WR (%) | IS PF | IS PnL (R) | IS MaxDD (R) | IS MaxStreak | IS Calmar | OOS Trades | OOS WR (%) | OOS PF | OOS PnL(R) | OOS MaxDD(R) | OOS MaxStreak | OOS Calmar | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EURUSD | DESCARTADA (Win Rate Bajo < 38%) | Ambos (Longs + Shorts) | 4H | Hurst R/S > 0.52 + EMA(20,50) | 1.5 | 3.0 | 40 barras H4 | 41 | 43.9 | 1.57 | 13.0 | 6.0 | 6 | 2.17 | 28 | 35.71 | 1.11 | 2.0 | 6.0 | 4 | 0.33 | FALLO (WR < 38%) |
| GBPUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | Hurst R/S > 0.52 + EMA(20,50) | 1.5 | 3.0 | 40 barras H4 | 51 | 33.33 | 1.01 | 0.35 | 11.0 | 7 | 0.03 | 31 | 35.48 | 1.1 | 2.0 | 5.0 | 3 | 0.4 | FALLO (IS Deficitario) |
| USDJPY | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | Hurst R/S > 0.52 + EMA(20,50) | 1.5 | 3.0 | 40 barras H4 | 46 | 36.96 | 1.11 | 3.15 | 8.0 | 8 | 0.39 | 26 | 23.08 | 0.6 | -8.0 | 12.0 | 7 | -0.67 | FALLO (MaxDD > 8R) |
| USDCHF | DESCARTADA (Win Rate Bajo < 38%) | Ambos (Longs + Shorts) | 4H | Hurst R/S > 0.52 + EMA(20,50) | 1.5 | 3.0 | 40 barras H4 | 54 | 38.89 | 1.21 | 7.02 | 7.0 | 6 | 1.0 | 25 | 32.0 | 0.88 | -2.06 | 5.0 | 4 | -0.41 | FALLO (WR < 38%) |
| AUDUSD | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | Hurst R/S > 0.52 + EMA(20,50) | 1.5 | 3.0 | 40 barras H4 | 50 | 40.0 | 1.19 | 5.58 | 8.0 | 8 | 0.7 | 23 | 21.74 | 0.56 | -8.0 | 9.0 | 8 | -0.89 | FALLO (MaxDD > 8R) |
| USDCAD | MUESTRA INSUFICIENTE (Sin Confianza) | Ambos (Longs + Shorts) | 4H | Hurst R/S > 0.52 + EMA(20,50) | 1.5 | 3.0 | 40 barras H4 | 51 | 33.33 | 0.86 | -4.91 | 11.0 | 7 | -0.45 | 19 | 47.37 | 1.8 | 8.0 | 3.0 | 3 | 2.67 | SIN CONFIANZA (N Bajo) |
| XAUUSD | DESCARTADA (Racha de Pérdidas > 6) | Ambos (Longs + Shorts) | 4H | Hurst R/S > 0.52 + EMA(20,50) | 1.5 | 3.0 | 40 barras H4 | 38 | 36.84 | 1.12 | 2.81 | 7.0 | 7 | 0.4 | 24 | 29.17 | 0.75 | -4.24 | 8.0 | 7 | -0.53 | FALLO (MaxStreak > 6) |
| BTCUSDT | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | Hurst R/S > 0.52 + EMA(20,50) | 1.5 | 3.0 | 40 barras H4 | 34 | 47.06 | 1.58 | 10.09 | 6.51 | 7 | 1.55 | 34 | 29.41 | 0.81 | -4.62 | 10.0 | 6 | -0.46 | FALLO (MaxDD > 8R) |
| ETHUSDT | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | Hurst R/S > 0.52 + EMA(20,50) | 1.5 | 3.0 | 40 barras H4 | 40 | 40.0 | 1.27 | 6.45 | 6.0 | 6 | 1.07 | 41 | 31.71 | 0.93 | -2.0 | 12.0 | 6 | -0.17 | FALLO (MaxDD > 8R) |
| SOLUSDT | DESCARTADA (Racha de Pérdidas > 6) | Ambos (Longs + Shorts) | 4H | Hurst R/S > 0.52 + EMA(20,50) | 1.5 | 3.0 | 40 barras H4 | 33 | 54.55 | 2.37 | 20.55 | 3.0 | 3 | 6.85 | 36 | 47.22 | 1.79 | 15.0 | 8.0 | 8 | 1.88 | FALLO (MaxStreak > 6) |
