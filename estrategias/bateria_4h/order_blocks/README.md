# Order Blocks tras BOS (4H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica en velas de 4H (batería 4H, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Última vela contraria antes del BOS; orden límite al volver a ella (48 velas); stop tras ella; objetivo 2 R.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H filtro=ema_diaria** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 5286 | -15.3 | -0.003 | 35.6 % | 1.0 | 136.47 | 20/20 |
| Validación | 977 | -67.5 | -0.069 | 33.5 % | 0.9 | 81.51 | 12/20 |
| Test | 1006 | +60.9 | +0.060 | 38.4 % | 1.09 | 49.96 | 20/20 |

Rejilla positiva en test: **100 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/smc_order_blocks_bos_h1/` (agosto, método antiguo).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).