# Fear & Greed real, contrario (1D)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica (batería 3, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Índice Fear & Greed de alternative.me (desde feb-2018).
- Largo los días con F&G ≤ u; con 'ambos', corto los días con F&G ≥ 100 − u.
- Stop 1,5 ATR, objetivo 2,5 ATR, salida a K días.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1D u=25 K=5 largos** (1D).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 612 | +0.4 | +0.001 | 48.0 % | 1.0 | 42.56 | 3/20 |
| Validación | 24 | -1.1 | -0.044 | 45.8 % | 0.91 | 4.69 | 0/20 |
| Test | 224 | -25.0 | -0.112 | 44.2 % | 0.71 | 32.21 | 0/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/fear_and_greed_contrarian_d1/` (método antiguo).
- Reglas fijadas antes de probar en `estrategias/BATERIA_3_2026_10.md`.
- La versión antigua usaba el RSI de BTC como aproximación; esta usa el índice real.
- Señal de mercado: la misma para las 32 monedas; el cupo de 4 deja entrar primero a las de más capitalización.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).