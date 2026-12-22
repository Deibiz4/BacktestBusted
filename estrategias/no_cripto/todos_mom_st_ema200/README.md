# MomST + EMA200 4H — todos (dex xyz de Hyperliquid)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Reglas aprobadas en cripto aplicadas sin cambios a todos (CL, GOLD, SILVER, SP500, XYZ100).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Mismas reglas que en cripto; la rejilla son vecinos de su configuración.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **NC4H SL2.0/TP4.0** (NC4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 1934 | -166.9 | -0.086 | 36.7 % | 0.88 | 175.68 | 7/20 |
| Validación | 234 | -20.3 | -0.087 | 35.5 % | 0.88 | 36.71 | 4/20 |
| Test | 225 | -20.6 | -0.092 | 33.8 % | 0.87 | 28.19 | 8/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Datos: velas de 1 h de Dukascopy desde 2016 (CFD), agrupadas a 4 h cuando toca.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).