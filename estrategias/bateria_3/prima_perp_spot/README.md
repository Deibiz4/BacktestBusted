# Prima perpetuo / spot (1H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica (batería 3, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Índice de prima de Binance (perpetuo frente a índice spot), bandas = media de 20 ± 2σ.
- Largo cuando la prima vuelve a entrar por la banda inferior; corto por la superior; opcional a favor de la EMA200.
- Stop SL × ATR, objetivo TP × ATR, salida a 48 velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H tendencia=True SL2.0/TP4.0** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 6619 | +9.9 | +0.002 | 38.0 % | 1.0 | 117.51 | 20/20 |
| Validación | 1547 | +0.3 | +0.000 | 37.3 % | 1.0 | 76.09 | 20/20 |
| Test | 1428 | -162.9 | -0.114 | 33.7 % | 0.83 | 200.13 | 2/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/perp_spot_premium_h1/` (método antiguo).
- Reglas fijadas antes de probar en `estrategias/BATERIA_3_2026_10.md`.
- Datos: índice de prima de los futuros de Binance desde oct-2020.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).