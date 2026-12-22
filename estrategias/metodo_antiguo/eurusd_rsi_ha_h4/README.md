> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_3/rsi_ha](../../bateria_3/rsi_ha/).

# #56: EURUSD — RSI Heikin-Ashi (H4)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Mean Reversion / Tendencia Heikin-Ashi
- **Timeframe:** H4 (4 Horas)
- **Pares Validados (Double Gate):** `0/10` (Ninguno)

---

## 📊 Tabla de Resultados Detallada

| Moneda | Estado | Direccion | Timeframe | HA Setup | RSI Range | SL Multiplier | TP Multiplier | Timeout | IS Trades | IS WR (%) | IS PF | IS PnL (R) | IS MaxDD (R) | IS MaxStreak | IS Calmar | OOS Trades | OOS WR (%) | OOS PF | OOS PnL(R) | OOS MaxDD(R) | OOS MaxStreak | OOS Calmar | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EURUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | 3 Velas Heikin-Ashi | 35-65 | 1.0 | 2.5 | 50 barras H4 | 215 | 28.84 | 1.01 | 2.0 | 21.5 | 10 | 0.09 | 120 | 28.33 | 0.99 | -1.0 | 26.0 | 13 | -0.04 | FALLO (IS Deficitario) |
| GBPUSD | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | 3 Velas Heikin-Ashi | 35-65 | 1.0 | 2.5 | 50 barras H4 | 230 | 36.09 | 1.41 | 60.5 | 14.5 | 12 | 4.17 | 134 | 33.58 | 1.26 | 23.5 | 15.0 | 11 | 1.57 | FALLO (MaxDD > 8R) |
| USDJPY | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | 3 Velas Heikin-Ashi | 35-65 | 1.0 | 2.5 | 50 barras H4 | 205 | 34.15 | 1.29 | 38.55 | 9.0 | 8 | 4.28 | 108 | 24.07 | 0.79 | -17.0 | 20.5 | 11 | -0.83 | FALLO (MaxDD > 8R) |
| USDCHF | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | 3 Velas Heikin-Ashi | 35-65 | 1.0 | 2.5 | 50 barras H4 | 198 | 27.27 | 0.93 | -10.52 | 25.52 | 13 | -0.41 | 121 | 30.58 | 1.1 | 8.5 | 11.0 | 8 | 0.77 | FALLO (IS Deficitario) |
| AUDUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | 3 Velas Heikin-Ashi | 35-65 | 1.0 | 2.5 | 50 barras H4 | 212 | 28.77 | 1.0 | 0.42 | 28.5 | 10 | 0.01 | 135 | 34.07 | 1.29 | 26.0 | 13.0 | 13 | 2.0 | FALLO (IS Deficitario) |
| USDCAD | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | 3 Velas Heikin-Ashi | 35-65 | 1.0 | 2.5 | 50 barras H4 | 189 | 30.16 | 1.05 | 7.23 | 18.61 | 8 | 0.39 | 99 | 35.35 | 1.37 | 23.5 | 9.5 | 7 | 2.47 | FALLO (MaxDD > 8R) |
| NZDUSD | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | 3 Velas Heikin-Ashi | 35-65 | 1.0 | 2.5 | 50 barras H4 | 242 | 32.64 | 1.21 | 34.5 | 17.5 | 13 | 1.97 | 130 | 24.62 | 0.82 | -18.0 | 35.5 | 16 | -0.51 | FALLO (MaxDD > 8R) |
| EURJPY | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | 3 Velas Heikin-Ashi | 35-65 | 1.0 | 2.5 | 50 barras H4 | 205 | 31.22 | 1.11 | 15.3 | 22.92 | 16 | 0.67 | 104 | 31.73 | 1.14 | 9.68 | 10.5 | 8 | 0.92 | FALLO (MaxDD > 8R) |
| GBPJPY | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | 3 Velas Heikin-Ashi | 35-65 | 1.0 | 2.5 | 50 barras H4 | 217 | 32.26 | 1.19 | 28.0 | 19.0 | 12 | 1.47 | 112 | 29.46 | 1.04 | 3.5 | 15.0 | 13 | 0.23 | FALLO (MaxDD > 8R) |
| AUDJPY | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | 3 Velas Heikin-Ashi | 35-65 | 1.0 | 2.5 | 50 barras H4 | 217 | 29.49 | 1.03 | 4.4 | 22.5 | 12 | 0.2 | 111 | 33.33 | 1.25 | 18.5 | 12.5 | 11 | 1.48 | FALLO (IS Deficitario) |
