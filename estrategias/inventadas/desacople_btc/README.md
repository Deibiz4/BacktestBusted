# Desacople de BTC (momentum del residuo)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Estrategia inventada (batería del 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Correlación de 72 h con BTC < 0,3 y z del residuo de 24 h > 2 → a favor del residuo (primera vela).
- Stop 2 ATR, objetivo opcional 4 ATR, salida a K velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H K=24 TP-** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 422 | +9.0 | +0.021 | 33.9 % | 1.03 | 36.54 | 10/20 |
| Validación | 38 | +9.0 | +0.236 | 39.5 % | 1.42 | 8.59 | 17/20 |
| Test | 69 | -12.1 | -0.176 | 29.0 % | 0.73 | 24.27 | 3/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Estrategia inventada (no existe en el catálogo). Reglas fijadas antes de probar en `estrategias/BATERIA_INVENTADAS_2026_10.md`.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).