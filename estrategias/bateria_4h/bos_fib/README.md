# BOS + Fibonacci / OTE (4H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica en velas de 4H (batería 4H, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Impulso confirmado; orden límite en la zona de retroceso; stop en el origen del impulso; objetivo 2 R.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H zona=(0.62, 0.79)** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 4129 | +263.6 | +0.064 | 38.8 % | 1.1 | 95.91 | 20/20 |
| Validación | 723 | -11.0 | -0.015 | 36.1 % | 0.98 | 55.97 | 15/20 |
| Test | 701 | +75.8 | +0.108 | 40.2 % | 1.17 | 23.77 | 20/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/bos_fibonacci_h4/` (agosto, método antiguo).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).