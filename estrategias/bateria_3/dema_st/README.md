# DEMA 5/15 + Supertrend (4H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica (batería 3, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Largo: DEMA(5) cruza al alza DEMA(15) con Supertrend(10, 3) alcista (corto simétrico).
- Sale cuando gira el Supertrend; stop SL × ATR; objetivo TP × ATR (o sin objetivo); sin salida por tiempo.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **4H SL1.5/TP-** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 1772 | +794.3 | +0.448 | 28.0 % | 1.64 | 57.28 | 20/20 |
| Validación | 279 | +116.9 | +0.419 | 29.4 % | 1.63 | 34.47 | 20/20 |
| Test | 301 | +3.9 | +0.013 | 24.3 % | 1.02 | 49.34 | 8/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/usdjpy_dema_supertrend_h4/` (método antiguo).
- Reglas fijadas antes de probar en `estrategias/BATERIA_3_2026_10.md`.
- Se quita el filtro 'no los viernes' del original.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).