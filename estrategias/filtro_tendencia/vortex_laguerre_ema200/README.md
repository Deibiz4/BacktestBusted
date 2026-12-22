# Vortex + RSI de Laguerre + EMA200 (post-hoc)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Hipótesis post-hoc: la misma estrategia con filtro de tendencia EMA200. Salió de mirar el test, así que necesita papel aunque pase.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- VI+ cruza VI− (Vortex 14) con RSI de Laguerre (γ 0,5) > 0,5 → largo; simétrico.
- Stop SL × ATR, objetivo TP × ATR, salida a 48 velas.
- Solo largos con cierre > EMA200 y cortos con cierre < EMA200.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **4H SL1.5/TP3.0** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 3056 | +226.5 | +0.074 | 38.2 % | 1.12 | 51.24 | 20/20 |
| Validación | 513 | +57.9 | +0.113 | 39.2 % | 1.18 | 29.94 | 20/20 |
| Test | 524 | +27.5 | +0.052 | 38.2 % | 1.08 | 37.74 | 18/20 |

Rejilla positiva en test: **33 %** (el listón pide ≥ 70 %).

## Notas

- POST-HOC (analisis/CAMBIO_REGIMEN_2025.md): no cuenta como validada sin papel.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).