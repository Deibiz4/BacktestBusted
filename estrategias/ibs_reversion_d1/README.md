# IBS — Internal Bar Strength (D1)

> **Veredicto (05-10-2026): 🔴 DESCARTADA**

Reversión a la media de un día: compra cuando el cierre queda muy cerca del mínimo del día.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- IBS = (cierre − mínimo) / (máximo − mínimo).
- Largo si IBS < u; sale cuando IBS > 0,7 o tras N velas.
- Variante con corto simétrico (IBS > 1 − u; sale con IBS < 0,3).
- Stop 2 ATR.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1D u=0.1 N=3 ambos=False** (1D).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 1081 | -6.1 | -0.006 | 57.9 % | 0.97 | 29.27 | 10/20 |
| Validación | 227 | -14.1 | -0.062 | 51.5 % | 0.7 | 19.76 | 0/20 |
| Test | 297 | -16.6 | -0.056 | 50.5 % | 0.72 | 20.85 | 3/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).