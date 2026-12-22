# TRIX + Ulcer Index

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Estrategia inventada (batería del 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- TRIX(15) cruza 0 con el Ulcer Index(14) bajo su mediana de 200 velas.
- Stop SL × ATR, objetivo TP × ATR, salida a 48 velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **4H SL2.0/TP4.0** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 1484 | +186.6 | +0.126 | 40.6 % | 1.21 | 33.95 | 20/20 |
| Validación | 263 | +61.4 | +0.234 | 44.9 % | 1.42 | 21.94 | 20/20 |
| Test | 300 | -29.6 | -0.099 | 33.7 % | 0.85 | 49.68 | 5/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Estrategia inventada (no existe en el catálogo). Reglas fijadas antes de probar en `estrategias/BATERIA_INVENTADAS_2026_10.md`.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).