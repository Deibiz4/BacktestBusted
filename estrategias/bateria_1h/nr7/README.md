# NR7 — Toby Crabel (1H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica en velas de 1 hora (batería 1H, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Vela NR7 (menor rango de 7). En la siguiente: largo si rompe su máximo, corto si rompe su mínimo (si rompe los dos, no se opera).
- Stop en el extremo contrario de la NR7; salida a K velas.
- Variante con filtro EMA200.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H K=10 filtro=False** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 29093 | -264.2 | -0.009 | 22.7 % | 0.99 | 2386.24 | 20/20 |
| Validación | 5783 | -539.4 | -0.093 | 25.3 % | 0.89 | 586.43 | 19/20 |
| Test | 5686 | -1134.5 | -0.200 | 21.6 % | 0.79 | 1261.08 | 6/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Misma regla que `estrategias/nr7_breakout/` (batería del 5-oct), en velas de 1 h.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).