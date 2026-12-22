# Keltner 4H (reglas de cripto) — forex

> **Veredicto (09-10-2026): 🔴 DESCARTADA**

Batería de forex (09-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- EMA20 ± 2,5 ATR10 a favor de la EMA200; stop 2,5 ATR, objetivo 6 ATR.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **FX4H SL2.0/TP6.0** (FX4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 1343 | +15.6 | +0.012 | 25.7 % | 1.02 | 62.03 | 2/20 |
| Validación | 148 | -30.4 | -0.205 | 20.3 % | 0.75 | 54.14 | 1/20 |
| Test | 136 | -32.5 | -0.239 | 19.9 % | 0.71 | 47.04 | 1/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Velas de 1 h de Dukascopy desde 2007; costes: spread ECN + 5 $/lote ida y vuelta, sin swaps.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).