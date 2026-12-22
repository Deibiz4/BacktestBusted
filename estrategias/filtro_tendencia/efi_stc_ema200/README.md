# Schaff Trend Cycle + Elder Force Index + EMA200 (post-hoc)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Hipótesis post-hoc: la misma estrategia con filtro de tendencia EMA200. Salió de mirar el test, así que necesita papel aunque pase.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- STC(10, 23, 50) cruza al alza 25 con EFI(13) > 0 → largo; cruza a la baja 75 con EFI < 0 → corto.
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
| Entrenamiento | 3140 | +330.0 | +0.105 | 38.9 % | 1.17 | 56.83 | 20/20 |
| Validación | 502 | +6.9 | +0.014 | 35.9 % | 1.02 | 23.29 | 20/20 |
| Test | 580 | +22.2 | +0.038 | 37.6 % | 1.06 | 54.61 | 12/20 |

Rejilla positiva en test: **33 %** (el listón pide ≥ 70 %).

## Notas

- POST-HOC (analisis/CAMBIO_REGIMEN_2025.md): no cuenta como validada sin papel.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).