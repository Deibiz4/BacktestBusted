# Bulto del Mass Index + KST

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Estrategia inventada (batería del 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Mass Index(25) supera 27 y vuelve bajo 26,5 (en 25 velas): giro contra la tendencia de 25 velas con KST a favor.
- Stop SL × ATR, objetivo TP × ATR, salida a 24 velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **4H SL2.0/TP4.0** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 805 | -24.8 | -0.031 | 45.2 % | 0.94 | 65.92 | 18/20 |
| Validación | 103 | +5.2 | +0.051 | 41.7 % | 1.11 | 12.33 | 15/20 |
| Test | 142 | -1.8 | -0.013 | 43.0 % | 0.97 | 25.65 | 11/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Estrategia inventada (no existe en el catálogo). Reglas fijadas antes de probar en `estrategias/BATERIA_INVENTADAS_2026_10.md`.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).