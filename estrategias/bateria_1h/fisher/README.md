# Fisher Transform — John Ehlers (1H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica en velas de 1 hora (batería 1H, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Fisher(n) gira al alza desde < −z → largo; gira a la baja desde > +z → corto.
- Salida en la señal contraria o a 20 velas; stop 2 ATR.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H z=2.0 n=20** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 10727 | -723.5 | -0.067 | 42.5 % | 0.87 | 773.72 | 0/20 |
| Validación | 2287 | -117.0 | -0.051 | 42.2 % | 0.9 | 129.07 | 10/20 |
| Test | 2035 | -52.6 | -0.026 | 41.8 % | 0.95 | 142.95 | 15/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Misma regla que `estrategias/ehlers_fisher/` (batería del 5-oct), en velas de 1 h.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).