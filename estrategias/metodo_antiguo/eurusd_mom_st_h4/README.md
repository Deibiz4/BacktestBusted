> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_3/mom_st](../../bateria_3/mom_st/).

# #57: EURUSD — MomST (ROC + Supertrend + ADX + RSI) (H4)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Trend Following / Momentum
- **Timeframe:** H4 (4 Horas)
- **Pares Validados (Double Gate):** `0/10` (Ninguno)

---

## 📊 Tabla de Resultados Detallada

| Moneda | Estado | Direccion | Timeframe | Config | SL Multiplier | TP Multiplier | Timeout | IS Trades | IS WR (%) | IS PF | IS PnL (R) | IS MaxDD (R) | IS MaxStreak | IS Calmar | OOS Trades | OOS WR (%) | OOS PF | OOS PnL(R) | OOS MaxDD(R) | OOS MaxStreak | OOS Calmar | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EURUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | ROC(7)+ST(10,3)+ADX(14)>25+RSI(14) | 1.0 | 2.5 | 50 barras H4 | 174 | 29.31 | 1.04 | 4.5 | 14.0 | 9 | 0.32 | 93 | 29.03 | 1.0 | -0.27 | 13.0 | 8 | -0.02 | FALLO (IS Deficitario) |
| GBPUSD | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | ROC(7)+ST(10,3)+ADX(14)>25+RSI(14) | 1.0 | 2.5 | 50 barras H4 | 169 | 31.95 | 1.17 | 20.0 | 16.0 | 12 | 1.25 | 79 | 32.91 | 1.23 | 12.0 | 10.0 | 7 | 1.2 | FALLO (MaxDD > 8R) |
| USDJPY | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | ROC(7)+ST(10,3)+ADX(14)>25+RSI(14) | 1.0 | 2.5 | 50 barras H4 | 181 | 28.18 | 0.96 | -4.68 | 16.5 | 9 | -0.28 | 65 | 26.15 | 0.89 | -5.5 | 12.5 | 11 | -0.44 | FALLO (IS Deficitario) |
| USDCHF | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | ROC(7)+ST(10,3)+ADX(14)>25+RSI(14) | 1.0 | 2.5 | 50 barras H4 | 140 | 27.14 | 0.91 | -8.67 | 32.0 | 17 | -0.27 | 69 | 24.64 | 0.82 | -9.5 | 25.0 | 12 | -0.38 | FALLO (IS Deficitario) |
| AUDUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | ROC(7)+ST(10,3)+ADX(14)>25+RSI(14) | 1.0 | 2.5 | 50 barras H4 | 142 | 21.13 | 0.66 | -38.51 | 40.01 | 17 | -0.96 | 98 | 33.67 | 1.27 | 17.5 | 19.0 | 12 | 0.92 | FALLO (IS Deficitario) |
| USDCAD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | ROC(7)+ST(10,3)+ADX(14)>25+RSI(14) | 1.0 | 2.5 | 50 barras H4 | 132 | 25.76 | 0.85 | -14.61 | 30.5 | 16 | -0.48 | 89 | 31.46 | 1.15 | 9.0 | 8.0 | 7 | 1.12 | FALLO (IS Deficitario) |
| NZDUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | ROC(7)+ST(10,3)+ADX(14)>25+RSI(14) | 1.0 | 2.5 | 50 barras H4 | 163 | 25.15 | 0.84 | -19.77 | 22.27 | 15 | -0.89 | 109 | 29.36 | 1.04 | 3.0 | 19.5 | 14 | 0.15 | FALLO (IS Deficitario) |
| EURJPY | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | ROC(7)+ST(10,3)+ADX(14)>25+RSI(14) | 1.0 | 2.5 | 50 barras H4 | 163 | 28.22 | 0.98 | -2.0 | 23.0 | 12 | -0.09 | 57 | 28.07 | 0.98 | -1.0 | 12.0 | 9 | -0.08 | FALLO (IS Deficitario) |
| GBPJPY | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | ROC(7)+ST(10,3)+ADX(14)>25+RSI(14) | 1.0 | 2.5 | 50 barras H4 | 158 | 32.28 | 1.19 | 20.5 | 10.5 | 7 | 1.95 | 58 | 29.31 | 0.99 | -0.23 | 9.73 | 6 | -0.02 | FALLO (MaxDD > 8R) |
| AUDJPY | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | ROC(7)+ST(10,3)+ADX(14)>25+RSI(14) | 1.0 | 2.5 | 50 barras H4 | 147 | 31.97 | 1.16 | 15.51 | 16.5 | 12 | 0.94 | 86 | 24.42 | 0.81 | -12.5 | 19.0 | 10 | -0.66 | FALLO (MaxDD > 8R) |
