# MomST — ROC + Supertrend + ADX + RSI (4H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica (batería 3, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Largo: ROC(7) > 0, Supertrend(10, 3) alcista, ADX(14) > 25 y RSI(14) > 50 (corto simétrico).
- Stop SL × ATR, objetivo TP × ATR, salida a 50 velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **4H SL1.5/TP3.0** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 4516 | +331.4 | +0.073 | 37.9 % | 1.12 | 82.14 | 20/20 |
| Validación | 692 | +28.0 | +0.041 | 37.3 % | 1.06 | 41.53 | 19/20 |
| Test | 700 | -20.8 | -0.030 | 34.7 % | 0.96 | 43.25 | 11/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/eurusd_mom_st_h4/` (método antiguo).
- Reglas fijadas antes de probar en `estrategias/BATERIA_3_2026_10.md`.
- Se quita el filtro 'no los lunes' del original (sesiones de forex).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).