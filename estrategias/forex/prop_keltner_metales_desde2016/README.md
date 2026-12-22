# Prop: Keltner 2 ATR en oro y plata (4H) — forex

> **Veredicto (09-10-2026): 🔴 DESCARTADA**

Batería de forex (09-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Cruce del canal EMA20 ± 2 ATR(SMA14).

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **FX4H SL1.5/TP3.0** (FX4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 808 | +47.1 | +0.058 | 37.6 % | 1.09 | 35.96 | 20/20 |
| Validación | 105 | +5.8 | +0.055 | 37.1 % | 1.08 | 13.18 | 5/20 |
| Test | 95 | +32.6 | +0.343 | 47.4 % | 1.63 | 14.78 | 19/20 |

Rejilla positiva en test: **100 %** (el listón pide ≥ 70 %).

## Notas

- Velas de 1 h de Dukascopy desde 2007; costes: spread ECN + 5 $/lote ida y vuelta, sin swaps.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).