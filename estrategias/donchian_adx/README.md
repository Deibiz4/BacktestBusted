# Donchian 55 con filtro ADX (D1)

> **Veredicto (05-10-2026): 🔴 DESCARTADA**

Sistema tortuga con filtro de régimen: solo rompe cuando el ADX dice que hay tendencia.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Ruptura del máximo (mínimo) de 55 días con ADX(14) > a.
- Salida en la ruptura contraria de 20 días o con stop de 2 ATR.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1D a=25** (1D).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 210 | +162.6 | +0.774 | 31.4 % | 2.21 | 31.6 | 0/20 |
| Validación | 29 | +17.3 | +0.596 | 27.6 % | 1.92 | 8.95 | 8/20 |
| Test | 38 | +1.4 | +0.038 | 39.5 % | 1.07 | 13.46 | 5/20 |

Rejilla positiva en test: **50 %** (el listón pide ≥ 70 %).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).