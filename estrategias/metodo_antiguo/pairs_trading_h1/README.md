> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# #84: Pairs Trading Estadístico (H1)

## Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Estadístico / Quant
- **Timeframe:** H1
- **Adaptación forzosa:** el par original de Notion (EUR/GBP) no está disponible en el universo del bot (solo cripto). Se prueba la misma lógica de pairs trading estadístico -- hedge ratio OLS rodante (240 barras) + z-score del spread (240 barras), entrada en |z| >= 2.0 -- sobre 12 pares de altcoins correlacionados del watchlist. Distinta de #36 (ratio directo A/B) y #39 (cointegración BTC/ETH, precio bruto) por usar beta dinámico.
- **Pares Validados (Double Gate):** `0/12` (Ninguno)

---

## Tabla de Resultados Detallada

| Par | Estado | Direccion | Timeframe | Config | SL Multiplier | TP Multiplier | Timeout | IS Trades | IS WR (%) | IS PF | IS PnL (R) | IS MaxDD (R) | IS MaxStreak | IS Calmar | OOS Trades | OOS WR (%) | OOS PF | OOS PnL(R) | OOS MaxDD(R) | OOS MaxStreak | OOS Calmar | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ETH/BTC | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Spread Long/Short) | 1H | Hedge ratio OLS rodante 240b, z-score 240b, entrada |z|>=2.0 | 1.5 | 2.0 | 30 barras H1 | 3132 | 11.11 | 0.17 | -2322.41 | 2324.07 | 68 | -1.0 | 472 | 13.56 | 0.21 | -323.14 | 323.38 | 44 | -1.0 | FALLO (IS Deficitario) |
| SOL/BNB | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Spread Long/Short) | 1H | Hedge ratio OLS rodante 240b, z-score 240b, entrada |z|>=2.0 | 1.5 | 2.0 | 30 barras H1 | 2748 | 12.37 | 0.19 | -1953.46 | 1959.13 | 100 | -1.0 | 524 | 11.45 | 0.17 | -383.45 | 387.15 | 48 | -0.99 | FALLO (IS Deficitario) |
| LINK/UNI | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Spread Long/Short) | 1H | Hedge ratio OLS rodante 240b, z-score 240b, entrada |z|>=2.0 | 1.5 | 2.0 | 30 barras H1 | 2527 | 14.8 | 0.23 | -1656.1 | 1655.1 | 47 | -1.0 | 581 | 11.7 | 0.18 | -421.7 | 422.04 | 54 | -1.0 | FALLO (IS Deficitario) |
| AVAX/DOT | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Spread Long/Short) | 1H | Hedge ratio OLS rodante 240b, z-score 240b, entrada |z|>=2.0 | 1.5 | 2.0 | 30 barras H1 | 2502 | 15.31 | 0.24 | -1610.64 | 1609.97 | 53 | -1.0 | 522 | 15.71 | 0.24 | -332.55 | 334.22 | 48 | -1.0 | FALLO (IS Deficitario) |
| ADA/XRP | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Spread Long/Short) | 1H | Hedge ratio OLS rodante 240b, z-score 240b, entrada |z|>=2.0 | 1.5 | 2.0 | 30 barras H1 | 3292 | 12.94 | 0.2 | -2298.41 | 2304.41 | 83 | -1.0 | 475 | 13.89 | 0.22 | -319.36 | 318.36 | 41 | -1.0 | FALLO (IS Deficitario) |
| ATOM/DOT | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Spread Long/Short) | 1H | Hedge ratio OLS rodante 240b, z-score 240b, entrada |z|>=2.0 | 1.5 | 2.0 | 30 barras H1 | 2345 | 16.5 | 0.26 | -1441.68 | 1444.68 | 65 | -1.0 | 526 | 14.64 | 0.23 | -347.78 | 349.44 | 57 | -1.0 | FALLO (IS Deficitario) |
| AAVE/SNX | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Spread Long/Short) | 1H | Hedge ratio OLS rodante 240b, z-score 240b, entrada |z|>=2.0 | 1.5 | 2.0 | 30 barras H1 | 2569 | 15.76 | 0.25 | -1624.18 | 1628.52 | 45 | -1.0 | 567 | 12.35 | 0.19 | -404.34 | 408.34 | 76 | -0.99 | FALLO (IS Deficitario) |
| MANA/SAND | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Spread Long/Short) | 1H | Hedge ratio OLS rodante 240b, z-score 240b, entrada |z|>=2.0 | 1.5 | 2.0 | 30 barras H1 | 2155 | 18.84 | 0.31 | -1210.79 | 1215.12 | 39 | -1.0 | 533 | 14.63 | 0.23 | -351.0 | 353.67 | 34 | -0.99 | FALLO (IS Deficitario) |
| NEAR/SOL | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Spread Long/Short) | 1H | Hedge ratio OLS rodante 240b, z-score 240b, entrada |z|>=2.0 | 1.5 | 2.0 | 30 barras H1 | 2478 | 15.74 | 0.25 | -1566.57 | 1569.9 | 98 | -1.0 | 504 | 13.49 | 0.21 | -345.06 | 345.4 | 35 | -1.0 | FALLO (IS Deficitario) |
| OP/ARB | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Spread Long/Short) | 1H | Hedge ratio OLS rodante 240b, z-score 240b, entrada |z|>=2.0 | 1.5 | 2.0 | 30 barras H1 | 1289 | 13.96 | 0.22 | -870.06 | 872.72 | 44 | -1.0 | 579 | 9.84 | 0.15 | -446.0 | 448.67 | 89 | -0.99 | FALLO (IS Deficitario) |
| LTC/BCH | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Spread Long/Short) | 1H | Hedge ratio OLS rodante 240b, z-score 240b, entrada |z|>=2.0 | 1.5 | 2.0 | 30 barras H1 | 2925 | 14.36 | 0.22 | -1944.48 | 1946.48 | 92 | -1.0 | 527 | 14.8 | 0.23 | -344.65 | 346.31 | 42 | -1.0 | FALLO (IS Deficitario) |
| ALGO/HBAR | DESCARTADA (Falso Positivo IS / Sobreajuste Inverso) | Ambos (Spread Long/Short) | 1H | Hedge ratio OLS rodante 240b, z-score 240b, entrada |z|>=2.0 | 1.5 | 2.0 | 30 barras H1 | 2766 | 16.16 | 0.26 | -1723.41 | 1723.74 | 67 | -1.0 | 595 | 13.45 | 0.21 | -408.33 | 411.0 | 62 | -0.99 | FALLO (IS Deficitario) |
