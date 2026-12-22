# RSI(2) de Connors (1H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica en velas de 1 hora (batería 1H, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Largo si RSI(2) < u y cierre > SMA200; sale al cerrar por encima de la SMA5.
- Corto simétrico: RSI(2) > 100 − u bajo la SMA200; sale al cerrar bajo la SMA5.
- Stop 3 ATR; tope de 20 velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H u=5 ambos=False** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 7131 | +41.8 | +0.006 | 65.4 % | 1.04 | 79.73 | 20/20 |
| Validación | 1425 | -21.1 | -0.015 | 60.8 % | 0.9 | 38.62 | 19/20 |
| Test | 1357 | -28.6 | -0.021 | 60.4 % | 0.85 | 43.61 | 20/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Misma regla que `estrategias/rsi2_connors/` (batería del 5-oct), en velas de 1 h.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).