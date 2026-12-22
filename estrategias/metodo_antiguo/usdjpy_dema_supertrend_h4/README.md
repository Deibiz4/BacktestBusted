> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_3/dema_st](../../bateria_3/dema_st/).

# #55: USDJPY — DEMA + Supertrend (H4)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Trend Following / Momentum
- **Timeframe:** H4 (4 Horas)
- **Universo Auditado:** 10 pares Forex mayores (`USDJPY`, `EURUSD`, `GBPUSD`, etc.)
- **Pares Validados (Double Gate):** `1/10` (USDJPY)

---

## 📊 Tabla de Resultados Detallada

| Moneda | Estado | Direccion | Timeframe | DEMA Config | Supertrend | SL Multiplier | TP Multiplier | Timeout | IS Trades | IS WR (%) | IS PF | IS PnL (R) | IS MaxDD (R) | IS MaxStreak | IS Calmar | OOS Trades | OOS WR (%) | OOS PF | OOS PnL(R) | OOS MaxDD(R) | OOS MaxStreak | OOS Calmar | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| USDJPY | VALIDADA (Robusta — Risk Filter v2.1) | Ambos (Longs + Shorts) | 4H | DEMA(5, 15) | ST(10, 3.0) | 1.5 | 2.5 | 40 barras H4 | 99 | 45.45 | 1.39 | 21.0 | 9.67 | 7 | 2.17 | 46 | 47.83 | 1.51 | 12.26 | 5.33 | 4 | 2.3 | PASADO (Robusta) |
| EURUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | DEMA(5, 15) | ST(10, 3.0) | 1.5 | 2.5 | 40 barras H4 | 97 | 38.14 | 1.03 | 1.67 | 8.67 | 7 | 0.19 | 39 | 43.59 | 1.34 | 7.18 | 6.15 | 4 | 1.17 | FALLO (IS Deficitario) |
| GBPUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | DEMA(5, 15) | ST(10, 3.0) | 1.5 | 2.5 | 40 barras H4 | 92 | 30.43 | 0.71 | -18.48 | 28.48 | 12 | -0.65 | 45 | 33.33 | 0.83 | -5.0 | 14.33 | 7 | -0.35 | FALLO (IS Deficitario) |
| AUDUSD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | DEMA(5, 15) | ST(10, 3.0) | 1.5 | 2.5 | 40 barras H4 | 99 | 36.36 | 0.95 | -3.0 | 15.33 | 8 | -0.2 | 55 | 34.55 | 0.88 | -4.33 | 11.33 | 7 | -0.38 | FALLO (IS Deficitario) |
| USDCHF | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | DEMA(5, 15) | ST(10, 3.0) | 1.5 | 2.5 | 40 barras H4 | 89 | 43.82 | 1.24 | 12.2 | 7.0 | 7 | 1.74 | 46 | 32.61 | 0.81 | -6.0 | 10.67 | 9 | -0.56 | FALLO (MaxDD > 8R) |
| USDCAD | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Longs + Shorts) | 4H | DEMA(5, 15) | ST(10, 3.0) | 1.5 | 2.5 | 40 barras H4 | 80 | 36.25 | 0.94 | -3.03 | 11.67 | 7 | -0.26 | 42 | 54.76 | 1.85 | 16.16 | 2.33 | 2 | 6.93 | FALLO (IS Deficitario) |
| NZDUSD | BREAKEVEN / EN OBSERVACIÓN (Calmar < 1.5) | Ambos (Longs + Shorts) | 4H | DEMA(5, 15) | ST(10, 3.0) | 1.5 | 2.5 | 40 barras H4 | 91 | 38.46 | 1.06 | 3.22 | 11.78 | 6 | 0.27 | 49 | 40.82 | 1.15 | 4.33 | 5.0 | 5 | 0.87 | BREAKEVEN (Calmar Bajo) |
| EURJPY | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | DEMA(5, 15) | ST(10, 3.0) | 1.5 | 2.5 | 40 barras H4 | 84 | 40.48 | 1.15 | 7.2 | 9.0 | 9 | 0.8 | 47 | 29.79 | 0.66 | -11.17 | 14.51 | 6 | -0.77 | FALLO (MaxDD > 8R) |
| GBPJPY | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | DEMA(5, 15) | ST(10, 3.0) | 1.5 | 2.5 | 40 barras H4 | 88 | 43.18 | 1.25 | 12.69 | 6.0 | 6 | 2.12 | 52 | 25.0 | 0.53 | -18.25 | 20.0 | 8 | -0.91 | FALLO (MaxDD > 8R) |
| AUDJPY | DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R) | Ambos (Longs + Shorts) | 4H | DEMA(5, 15) | ST(10, 3.0) | 1.5 | 2.5 | 40 barras H4 | 86 | 47.67 | 1.48 | 21.46 | 8.0 | 7 | 2.68 | 43 | 37.21 | 0.99 | -0.33 | 8.33 | 8 | -0.04 | FALLO (MaxDD > 8R) |

---

## 🔬 Observaciones Metodológicas
- **USDJPY:** Supera con solidez el **Filtro de Riesgo Institucional v2.1**:
  - $IS\ PF = 1.39$ ($N=99$)
  - $OOS\ PF = 1.51$, $WR = 47.83\%$, $MaxDD = 5.33	ext{ R}$, $Streak = 4$, $Calmar = 2.30$ ($N=46$).
- El resto de cruces no supera la doble puerta (evidenciando que el comportamiento de tendencia suave de DEMA es específico a la dinámica de tipos de USDJPY).
