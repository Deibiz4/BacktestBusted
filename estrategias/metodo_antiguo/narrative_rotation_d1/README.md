> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# #19: Narrative Rotation — Sector Momentum Cripto (D1)

## Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Cross-Asset
- **Timeframe:** D1
- **Adaptación de diseño:** sin fuente de datos de narrativa/sentimiento sectorial externa disponible, se usa el campo `tipo` de `watchlist_maestro.json` (L1, DeFi, L2, Gaming, AI, etc.) como proxy de sector. Momentum de sector = media del ROC(20) D1 de sus miembros (sectores con >=2 monedas). LONG cuando el sector de una moneda entra al Top-3 de momentum (mejora de ranking) y la moneda tiene momentum propio positivo.
- **Pares Validados (Double Gate):** `0/26` (Ninguno)

---

## Tabla de Resultados Detallada

| Moneda | Sector | Estado | Direccion | Config | SL Multiplier | TP Multiplier | Timeout | IS Trades | IS WR (%) | IS PF | IS PnL (R) | IS MaxDD (R) | IS MaxStreak | IS Calmar | OOS Trades | OOS WR (%) | OOS PF | OOS PnL(R) | OOS MaxDD(R) | OOS MaxStreak | OOS Calmar | Veredicto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BTC | L1 | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=L1 rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 33 | 42.42 | 1.33 | 5.47 | 5.0 | 6 | 1.09 | 3 | 33.33 | 0.78 | -0.26 | 1.2 | 2 | -0.22 | SIN CONFIANZA (N Bajo) |
| ETH | L1 | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=L1 rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 33 | 45.45 | 1.49 | 8.38 | 5.84 | 5 | 1.44 | 6 | 16.67 | 0.22 | -2.99 | 2.37 | 3 | -1.26 | SIN CONFIANZA (N Bajo) |
| SOL | L1 | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=L1 rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 27 | 48.15 | 1.74 | 9.09 | 4.0 | 4 | 2.27 | 4 | 50.0 | 2.0 | 2.0 | 1.0 | 1 | 2.0 | SIN CONFIANZA (N Bajo) |
| BNB | L1 | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=L1 rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 36 | 44.44 | 1.19 | 3.73 | 5.66 | 5 | 0.66 | 2 | 100.0 | 99.0 | 3.57 | 0.0 | 0 | 3.57 | SIN CONFIANZA (N Bajo) |
| XRP | L1 | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=L1 rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 25 | 32.0 | 0.89 | -1.77 | 9.07 | 7 | -0.2 | 4 | 25.0 | 0.17 | -2.49 | 2.0 | 3 | -1.24 | SIN CONFIANZA (N Bajo) |
| ADA | L1 | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=L1 rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 24 | 41.67 | 1.61 | 6.84 | 3.02 | 4 | 2.26 | 2 | 50.0 | 2.0 | 1.0 | 0.0 | 1 | 1.0 | SIN CONFIANZA (N Bajo) |
| AVAX | L1 | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=L1 rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 24 | 37.5 | 0.86 | -2.08 | 4.98 | 3 | -0.42 | 3 | 66.67 | 2.95 | 1.95 | 1.0 | 1 | 1.95 | SIN CONFIANZA (N Bajo) |
| SUI | L1 | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=L1 rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 9 | 44.44 | 1.43 | 1.91 | 1.0 | 2 | 1.91 | 2 | 100.0 | 99.0 | 4.0 | 0.0 | 0 | 4.0 | SIN CONFIANZA (N Bajo) |
| DOT | L1 | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=L1 rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 25 | 28.0 | 0.55 | -7.37 | 12.64 | 10 | -0.58 | 3 | 66.67 | 3.04 | 2.04 | 1.0 | 1 | 2.04 | SIN CONFIANZA (N Bajo) |
| NEAR | L1 | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=L1 rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 22 | 36.36 | 1.18 | 2.28 | 4.0 | 4 | 0.57 | 4 | 50.0 | 2.0 | 2.0 | 2.0 | 2 | 1.0 | SIN CONFIANZA (N Bajo) |
| APT | L1 | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=L1 rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 20 | 20.0 | 0.28 | -10.64 | 11.64 | 8 | -0.91 | 2 | 50.0 | 3.28 | 1.39 | 0.0 | 1 | 1.39 | SIN CONFIANZA (N Bajo) |
| LTC | PoW | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=PoW rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 36 | 47.22 | 1.5 | 8.31 | 6.81 | 5 | 1.22 | 5 | 20.0 | 0.5 | -2.0 | 2.0 | 3 | -1.0 | SIN CONFIANZA (N Bajo) |
| UNI | DeFi | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=DeFi rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 25 | 36.0 | 1.16 | 2.15 | 5.0 | 6 | 0.43 | 6 | 33.33 | 1.16 | 0.51 | 2.17 | 4 | 0.24 | SIN CONFIANZA (N Bajo) |
| ATOM | L1 | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=L1 rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 24 | 37.5 | 1.04 | 0.59 | 7.63 | 7 | 0.08 | 3 | 33.33 | 1.0 | 0.0 | 1.0 | 2 | 0.0 | SIN CONFIANZA (N Bajo) |
| HBAR | L1 | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=L1 rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 22 | 36.36 | 1.12 | 1.56 | 4.0 | 4 | 0.39 | 3 | 33.33 | 1.0 | 0.0 | 1.0 | 2 | 0.0 | SIN CONFIANZA (N Bajo) |
| ARB | L2 | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=L2 rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 22 | 31.82 | 0.56 | -6.61 | 8.53 | 4 | -0.78 | 4 | 25.0 | 0.67 | -1.0 | 1.0 | 2 | -1.0 | SIN CONFIANZA (N Bajo) |
| OP | L2 | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=L2 rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 18 | 38.89 | 0.73 | -2.97 | 4.0 | 4 | -0.74 | 4 | 0.0 | 0.0 | -4.0 | 3.0 | 4 | -1.33 | SIN CONFIANZA (N Bajo) |
| INJ | DeFi | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=DeFi rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 23 | 34.78 | 0.96 | -0.49 | 9.92 | 11 | -0.05 | 3 | 33.33 | 1.0 | 0.0 | 1.0 | 1 | 0.0 | SIN CONFIANZA (N Bajo) |
| AAVE | DeFi | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=DeFi rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 24 | 41.67 | 1.22 | 2.96 | 5.0 | 5 | 0.59 | 2 | 0.0 | 0.0 | -2.0 | 1.0 | 2 | -2.0 | SIN CONFIANZA (N Bajo) |
| SAND | Gaming | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=Gaming rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 38 | 47.37 | 1.47 | 8.75 | 6.27 | 5 | 1.4 | 6 | 16.67 | 0.49 | -2.09 | 3.09 | 4 | -0.68 | SIN CONFIANZA (N Bajo) |
| MANA | Gaming | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=Gaming rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 38 | 50.0 | 1.5 | 9.51 | 5.0 | 5 | 1.9 | 6 | 16.67 | 0.35 | -1.86 | 1.25 | 3 | -1.48 | SIN CONFIANZA (N Bajo) |
| SNX | DeFi | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=DeFi rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 29 | 27.59 | 0.7 | -6.08 | 12.08 | 11 | -0.5 | 5 | 40.0 | 1.33 | 1.0 | 2.0 | 2 | 0.5 | SIN CONFIANZA (N Bajo) |
| ALGO | L1 | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=L1 rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 21 | 42.86 | 1.1 | 1.08 | 4.82 | 4 | 0.22 | 3 | 33.33 | 1.0 | 0.0 | 1.0 | 1 | 0.0 | SIN CONFIANZA (N Bajo) |
| BCH | PoW | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=PoW rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 32 | 37.5 | 0.91 | -1.63 | 6.35 | 4 | -0.26 | 4 | 25.0 | 0.67 | -1.0 | 1.0 | 2 | -1.0 | SIN CONFIANZA (N Bajo) |
| POL | L2 | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=L2 rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 6 | 50.0 | 2.64 | 3.73 | 2.0 | 2 | 1.86 | 1 | 0.0 | 0.0 | -1.0 | 0.0 | 1 | 0.0 | SIN CONFIANZA (N Bajo) |
| RUNE | DeFi | MUESTRA INSUFICIENTE (Sin Confianza) | Solo LONGS | Sector=DeFi rota a Top3 + ROC20 propio > 0 | 1.5 | 3.0 | 15 barras D1 | 25 | 36.0 | 1.09 | 1.3 | 5.79 | 4 | 0.22 | 6 | 33.33 | 1.28 | 0.88 | 2.0 | 2 | 0.44 | SIN CONFIANZA (N Bajo) |
