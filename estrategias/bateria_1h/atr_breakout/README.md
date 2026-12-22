# Ruptura de volatilidad ATR (1H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica en velas de 1 hora (batería 1H, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Cierre > cierre anterior + k × ATR (corto simétrico).

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H k=2.0 SL2.0/TP6.0** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 5697 | +130.0 | +0.023 | 33.0 % | 1.03 | 195.95 | 20/20 |
| Validación | 1093 | +96.9 | +0.089 | 33.4 % | 1.13 | 45.94 | 20/20 |
| Test | 1043 | +47.4 | +0.045 | 34.1 % | 1.07 | 39.58 | 20/20 |

Rejilla positiva en test: **40 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/atr_volatility_breakout_h1/` (agosto, método antiguo).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).