# MomST — ROC + Supertrend + ADX + RSI (4H) + EMA200 (post-hoc)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Hipótesis post-hoc: la misma estrategia con filtro de tendencia EMA200. Salió de mirar el test, así que necesita papel aunque pase.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Largo: ROC(7) > 0, Supertrend(10, 3) alcista, ADX(14) > 25 y RSI(14) > 50 (corto simétrico).
- Stop SL × ATR, objetivo TP × ATR, salida a 50 velas.
- Solo largos con cierre > EMA200 y cortos con cierre < EMA200.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **4H SL1.5/TP3.0** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 4331 | +411.7 | +0.095 | 38.4 % | 1.15 | 64.61 | 20/20 |
| Validación | 668 | +60.8 | +0.091 | 38.6 % | 1.14 | 32.9 | 20/20 |
| Test | 655 | +23.4 | +0.036 | 36.8 % | 1.06 | 39.1 | 19/20 |

Rejilla positiva en test: **50 %** (el listón pide ≥ 70 %).

## Notas

- POST-HOC (analisis/CAMBIO_REGIMEN_2025.md): no cuenta como validada sin papel.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).