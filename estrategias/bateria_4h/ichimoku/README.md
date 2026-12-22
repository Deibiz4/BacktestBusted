# Ichimoku (4H)

> **Veredicto (06-10-2026): ✅ APROBADA (pasa a papel)**

Versión canónica en velas de 4H (batería 4H, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Tenkan cruza Kijun con el cierre fuera de la nube a favor.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H SL2.0/TP4.0** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 2038 | +263.7 | +0.129 | 41.4 % | 1.22 | 46.51 | 20/20 |
| Validación | 357 | +44.5 | +0.125 | 42.0 % | 1.21 | 21.94 | 20/20 |
| Test | 358 | +73.9 | +0.206 | 45.0 % | 1.37 | 18.41 | 20/20 |

Rejilla positiva en test: **100 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/ichimoku_trend_h4/` (agosto, método antiguo).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).