# Even Better Sinewave — John Ehlers (1H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica en velas de 1 hora (batería 1H, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Onda EBSW (paso alto + super suavizador 10, normalizada).
- Largo cuando cruza al alza −0,9; corto cuando cruza a la baja +0,9.
- Salida en el cruce contrario o a 20 velas; stop 2 ATR.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H duracion=40** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 14845 | -627.5 | -0.042 | 35.1 % | 0.9 | 642.82 | 11/20 |
| Validación | 3110 | -186.6 | -0.060 | 34.9 % | 0.87 | 216.53 | 5/20 |
| Test | 2873 | -137.3 | -0.048 | 33.8 % | 0.9 | 219.55 | 14/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Misma regla que `estrategias/ehlers_sinewave/` (batería del 5-oct), en velas de 1 h.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).