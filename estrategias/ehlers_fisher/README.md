# Fisher Transform — John Ehlers (4H y D1)

> **Veredicto (05-10-2026): 🔴 DESCARTADA**

Transforma el precio en una distribución casi gaussiana para marcar extremos y giros.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Fisher(n) gira al alza desde < −z → largo; gira a la baja desde > +z → corto.
- Salida en la señal contraria o a 20 velas; stop 2 ATR.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1D z=2.0 n=20** (1D).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 534 | -29.6 | -0.055 | 41.0 % | 0.89 | 51.73 | 8/20 |
| Validación | 96 | -2.0 | -0.021 | 36.5 % | 0.96 | 21.84 | 15/20 |
| Test | 94 | -1.1 | -0.012 | 43.6 % | 0.98 | 16.01 | 9/20 |

Rejilla positiva en test: **71 %** (el listón pide ≥ 70 %).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).