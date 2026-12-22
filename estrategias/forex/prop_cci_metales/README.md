# Prop: CCI(40) > 175 sobre EMA150 en oro y plata, solo largos (4H) — forex

> **Veredicto (09-10-2026): 🔴 DESCARTADA**

Batería de forex (09-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- CCI(40) cruza +175 con cierre sobre la EMA150.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **FX4H SL1.0/TP2.5** (FX4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 654 | +101.8 | +0.156 | 36.1 % | 1.22 | 35.52 | 20/20 |
| Validación | 48 | -4.1 | -0.085 | 29.2 % | 0.89 | 20.21 | 2/20 |
| Test | 50 | +27.1 | +0.543 | 46.0 % | 1.94 | 5.32 | 20/20 |

Rejilla positiva en test: **100 %** (el listón pide ≥ 70 %).

## Notas

- Velas de 1 h de Dukascopy desde 2007; costes: spread ECN + 5 $/lote ida y vuelta, sin swaps.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).