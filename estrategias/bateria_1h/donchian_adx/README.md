# Donchian 55 con filtro ADX (1H)

> **Veredicto (06-10-2026): ✅ APROBADA (pasa a papel)**

Versión canónica en velas de 1 hora (batería 1H, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Ruptura del máximo (mínimo) de 55 días con ADX(14) > a.
- Salida en la ruptura contraria de 20 días o con stop de 2 ATR.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H a=30** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 3450 | -40.5 | -0.012 | 25.0 % | 0.98 | 249.47 | 1/20 |
| Validación | 677 | +131.7 | +0.195 | 29.8 % | 1.3 | 49.3 | 20/20 |
| Test | 629 | +69.8 | +0.111 | 28.9 % | 1.17 | 69.98 | 19/20 |

Rejilla positiva en test: **100 %** (el listón pide ≥ 70 %).

## Notas

- Misma regla que `estrategias/donchian_adx/` (batería del 5-oct), en velas de 1 h.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).