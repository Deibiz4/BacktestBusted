# Onda 3 de Elliott (1H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica en velas de 1 hora (batería 1H, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Onda 1, retroceso del 50-78 % (onda 2) y orden stop sobre el techo de la onda 1; stop bajo la onda 2.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H R=3.0** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 5573 | +13.8 | +0.003 | 34.3 % | 1.0 | 251.94 | 20/20 |
| Validación | 1208 | -61.5 | -0.051 | 32.5 % | 0.92 | 97.92 | 9/20 |
| Test | 1082 | +29.6 | +0.027 | 37.4 % | 1.04 | 68.3 | 19/20 |

Rejilla positiva en test: **100 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/elliott_wave_3_h4/` (agosto, método antiguo).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).