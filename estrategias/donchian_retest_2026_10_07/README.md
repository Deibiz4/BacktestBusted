# Donchian D1 — retest con las reglas del bot

> **Veredicto (07-10-2026): 🔴 DESCARTADA**

Ruptura del canal de Donchian diario con las reglas exactas de un bot propio.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Largo: cierre > máximo de N días anteriores (corto: < mínimo), con filtro EMA opcional.
- Stop SL × ATR14, objetivo TP × ATR14, salida a 20 días.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1D N=10 ema=0 SL1.5/TP3.0** (1D).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 1011 | +192.1 | +0.190 | 44.8 % | 1.35 | 26.7 | 20/20 |
| Validación | 142 | +2.8 | +0.019 | 40.8 % | 1.03 | 15.01 | 12/20 |
| Test | 140 | +2.5 | +0.018 | 42.1 % | 1.03 | 14.48 | 10/20 |

Rejilla positiva en test: **93 %** (el listón pide ≥ 70 %).

## Notas


## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).