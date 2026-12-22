# Variance Ratio como selector de régimen (D1)

> **Veredicto (05-10-2026): 🔴 DESCARTADA**

Mide si la serie se comporta como tendencia o como reversión y activa la estrategia que toca.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- VR(q = 5) en 100 días.
- Si VR > 1 + m: ruptura Donchian de 20 días (stop 2 ATR, tope de 20 velas).
- Si VR < 1 − m: RSI(2) de Connors (sale al cruzar la SMA5; stop 3 ATR).
- Cada rama con 2 posiciones como máximo.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1D m=0.1** (1D).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 547 | +39.8 | +0.073 | 60.3 % | 1.28 | 15.06 | 20/20 |
| Validación | 98 | +2.6 | +0.026 | 58.2 % | 1.09 | 8.03 | 5/20 |
| Test | 114 | +4.0 | +0.035 | 62.3 % | 1.15 | 5.27 | 17/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).