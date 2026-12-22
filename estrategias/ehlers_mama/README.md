# MAMA / FAMA — John Ehlers (4H y D1)

> **Veredicto (05-10-2026): 🔴 DESCARTADA**

Media adaptativa de Ehlers (MESA): su cruce con la seguidora da señales con poco retraso.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- MAMA cruza por encima de FAMA → largo; por debajo → corto (límite lento 0,05).
- Salida en el cruce contrario; stop 3 ATR.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1D rapido=0.3** (1D).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 193 | +1104.2 | +5.721 | 39.4 % | 16.72 | 12.26 | 15/20 |
| Validación | 53 | +11.5 | +0.216 | 22.6 % | 1.45 | 16.89 | 13/20 |
| Test | 38 | +7.6 | +0.201 | 39.5 % | 1.55 | 6.66 | 14/20 |

Rejilla positiva en test: **67 %** (el listón pide ≥ 70 %).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).