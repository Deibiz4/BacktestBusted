# ICT Silver Bullet (15M)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica (batería 3, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Velas de 15 m. En las horas 07, 14 y 18 UTC, hueco alcista de 3 velas (mínimo > máximo de hace 2) → largo al cierre.
- Stop en el mínimo de hace 2 velas; objetivo a R × riesgo; salida a 16 velas (4 h). Corto simétrico.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **15M R=2.0** (15M).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 19163 | -1944.8 | -0.102 | 39.2 % | 0.82 | 1962.25 | 20/20 |
| Validación | 4766 | -541.0 | -0.114 | 39.8 % | 0.8 | 559.28 | 7/20 |
| Test | 4906 | -709.5 | -0.145 | 38.0 % | 0.76 | 774.0 | 7/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/ict_silver_bullet_m15/` (método antiguo).
- Reglas fijadas antes de probar en `estrategias/BATERIA_3_2026_10.md`.
- Velas de 15 m de los futuros de Binance (data.binance.vision) desde oct-2020.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).