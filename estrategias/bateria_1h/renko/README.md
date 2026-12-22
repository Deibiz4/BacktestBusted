# Renko (1H)

> **Veredicto (06-10-2026): ✅ APROBADA (pasa a papel)**

Versión canónica en velas de 1 hora (batería 1H, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Ladrillos de ~1 ATR diario; 2 ladrillos a favor tras uno en contra.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H SL1.5/TP3.0** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 3307 | -47.0 | -0.014 | 35.3 % | 0.98 | 186.42 | 19/20 |
| Validación | 789 | +81.0 | +0.103 | 39.4 % | 1.16 | 38.82 | 20/20 |
| Test | 708 | +4.5 | +0.006 | 36.6 % | 1.01 | 55.81 | 20/20 |

Rejilla positiva en test: **100 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/renko_breakout_h1/` (agosto, método antiguo).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).