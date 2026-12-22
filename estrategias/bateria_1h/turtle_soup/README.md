# Turtle Soup — Linda Raschke (1H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica en velas de 1 hora (batería 1H, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Nuevo mínimo de L velas (el anterior con ≥ 4 velas de antigüedad) y cierre de nuevo por encima → largo.
- Stop bajo el mínimo de la vela (mínimo 0,5 ATR); salida a 2 R o a K velas.
- Corto simétrico en máximos.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H L=55 K=5** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 16767 | -2292.2 | -0.137 | 38.5 % | 0.78 | 2299.55 | 0/20 |
| Validación | 4398 | -839.3 | -0.191 | 35.6 % | 0.72 | 840.48 | 0/20 |
| Test | 3840 | -585.3 | -0.152 | 38.0 % | 0.77 | 601.28 | 12/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Misma regla que `estrategias/turtle_soup/` (batería del 5-oct), en velas de 1 h.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).