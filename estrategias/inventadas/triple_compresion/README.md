# Triple compresión 1H + 4H + diario

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Estrategia inventada (batería del 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- ATR % en percentil ≤ q a la vez en 1 h, 4 h y diario (marcos cerrados) y ruptura de 24 h → a favor.
- Stop SL × ATR, objetivo TP × ATR, salida a 48 velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H q=0.2 SL2.0/TP4.0** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 1922 | +63.8 | +0.033 | 38.1 % | 1.05 | 66.02 | 20/20 |
| Validación | 429 | +54.3 | +0.127 | 41.5 % | 1.2 | 30.23 | 20/20 |
| Test | 520 | -54.2 | -0.104 | 33.5 % | 0.85 | 122.82 | 2/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Estrategia inventada (no existe en el catálogo). Reglas fijadas antes de probar en `estrategias/BATERIA_INVENTADAS_2026_10.md`.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).