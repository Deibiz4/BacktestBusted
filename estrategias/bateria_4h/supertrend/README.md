# Supertrend (4H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica en velas de 4H (batería 4H, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Supertrend(10, m) cambia de dirección.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H m=2 SL2.0/TP6.0** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 2154 | +256.7 | +0.119 | 36.6 % | 1.19 | 54.34 | 20/20 |
| Validación | 355 | -9.2 | -0.026 | 30.7 % | 0.96 | 42.87 | 14/20 |
| Test | 346 | +41.2 | +0.119 | 39.3 % | 1.2 | 25.16 | 19/20 |

Rejilla positiva en test: **40 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/supertrend_adaptativo_h4/` (agosto, método antiguo).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).