# Keltner 1H (reglas de cripto) — todos (dex xyz de Hyperliquid)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Reglas aprobadas en cripto aplicadas sin cambios a todos (CL, GOLD, SILVER, SP500, XYZ100).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Mismas reglas que en cripto; la rejilla son vecinos de su configuración.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **NC1H SL3.0/TP6.0** (NC1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 3055 | -154.6 | -0.051 | 37.1 % | 0.93 | 171.66 | 20/20 |
| Validación | 351 | -49.1 | -0.140 | 34.5 % | 0.82 | 53.35 | 2/20 |
| Test | 338 | +3.9 | +0.012 | 38.5 % | 1.02 | 19.54 | 20/20 |

Rejilla positiva en test: **67 %** (el listón pide ≥ 70 %).

## Notas

- Datos: velas de 1 h de Dukascopy desde 2016 (CFD), agrupadas a 4 h cuando toca.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).