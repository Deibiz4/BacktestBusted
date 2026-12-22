# Divergencia RSI (1H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica en velas de 1 hora (batería 1H, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Mínimo de giro más bajo con RSI más alto (5-40 velas) y RSI < u (corto simétrico).

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H u=40 SL2.0/TP4.0** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 4790 | -187.4 | -0.039 | 38.1 % | 0.94 | 191.47 | 16/20 |
| Validación | 1162 | -55.7 | -0.048 | 36.5 % | 0.93 | 78.08 | 12/20 |
| Test | 998 | -52.7 | -0.053 | 37.5 % | 0.92 | 89.99 | 18/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/rsi_divergence_h4/` (agosto, método antiguo).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).