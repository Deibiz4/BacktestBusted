# Camarilla H4/L4 (4H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica en velas de 4H (batería 4H, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Cierre que rompe el nivel H4 (L4) de Camarilla del día anterior.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H SL2.0/TP6.0** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 2486 | +296.7 | +0.119 | 35.4 % | 1.19 | 39.05 | 20/20 |
| Validación | 386 | +4.5 | +0.011 | 33.9 % | 1.02 | 40.13 | 14/20 |
| Test | 368 | +34.7 | +0.094 | 37.5 % | 1.15 | 27.79 | 16/20 |

Rejilla positiva en test: **100 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/cpr_camarilla_h1/` (agosto, método antiguo).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).