# Ichimoku 4H (reglas de cripto) — todos (dex xyz de Hyperliquid)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Reglas aprobadas en cripto aplicadas sin cambios a todos (CL, GOLD, SILVER, SP500, XYZ100).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Mismas reglas que en cripto; la rejilla son vecinos de su configuración.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **NC4H SL2.0/TP6.0** (NC4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 1052 | +16.2 | +0.015 | 35.2 % | 1.02 | 36.93 | 20/20 |
| Validación | 113 | -2.5 | -0.022 | 32.7 % | 0.97 | 19.35 | 12/20 |
| Test | 111 | -10.7 | -0.097 | 27.9 % | 0.87 | 17.91 | 10/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Datos: velas de 1 h de Dukascopy desde 2016 (CFD), agrupadas a 4 h cuando toca.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).