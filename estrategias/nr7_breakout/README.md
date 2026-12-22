# NR7 — Toby Crabel (D1 y 4H)

> **Veredicto (05-10-2026): 🔴 DESCARTADA**

Compresión y expansión: la vela de menor rango de las últimas 7 anticipa un movimiento fuerte.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Vela NR7 (menor rango de 7). En la siguiente: largo si rompe su máximo, corto si rompe su mínimo (si rompe los dos, no se opera).
- Stop en el extremo contrario de la NR7; salida a K velas.
- Variante con filtro EMA200.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1D K=10 filtro=False** (1D).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 1432 | +243.4 | +0.170 | 24.7 % | 1.22 | 83.34 | 10/20 |
| Validación | 241 | +59.5 | +0.247 | 27.4 % | 1.32 | 86.06 | 19/20 |
| Test | 241 | +62.9 | +0.261 | 29.9 % | 1.36 | 35.18 | 19/20 |

Rejilla positiva en test: **18 %** (el listón pide ≥ 70 %).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).