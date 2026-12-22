# Aroon + Chaikin Money Flow + EMA200 (post-hoc)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Hipótesis post-hoc: la misma estrategia con filtro de tendencia EMA200. Salió de mirar el test, así que necesita papel aunque pase.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Oscilador Aroon(25) cruza +50 con CMF(20) > 0,05 → largo; simétrico.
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
| Entrenamiento | 2666 | +208.0 | +0.078 | 37.9 % | 1.12 | 51.65 | 20/20 |
| Validación | 489 | +16.2 | +0.033 | 36.2 % | 1.05 | 39.31 | 18/20 |
| Test | 452 | +31.5 | +0.070 | 38.5 % | 1.11 | 58.36 | 18/20 |

Rejilla positiva en test: **33 %** (el listón pide ≥ 70 %).

## Notas

- POST-HOC (analisis/CAMBIO_REGIMEN_2025.md): no cuenta como validada sin papel.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).