# BOS + Fibonacci / OTE (1H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica en velas de 1 hora (batería 1H, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Impulso confirmado; orden límite en la zona de retroceso; stop en el origen del impulso; objetivo 2 R.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H zona=(0.62, 0.79)** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 12798 | +566.0 | +0.044 | 39.1 % | 1.07 | 119.29 | 20/20 |
| Validación | 2814 | +63.6 | +0.023 | 38.4 % | 1.03 | 51.22 | 20/20 |
| Test | 2588 | +152.4 | +0.059 | 40.1 % | 1.09 | 39.7 | 20/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/bos_fibonacci_h4/` (agosto, método antiguo).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).