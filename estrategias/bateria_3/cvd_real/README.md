# Divergencia de CVD real (1H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica (batería 3, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- CVD real = suma de (compras agresoras − ventas agresoras).
- Precio +mm en 10 velas con el CVD bajando → corto (precio sobre la EMA200); simétrico en largo.
- Stop SL × ATR, objetivo TP × ATR, salida a 48 velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H mm=0.02 SL2.0/TP4.0** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 6645 | -377.3 | -0.057 | 36.4 % | 0.91 | 395.22 | 4/20 |
| Validación | 1648 | -161.7 | -0.098 | 35.1 % | 0.85 | 176.07 | 0/20 |
| Test | 1371 | -6.5 | -0.005 | 38.4 % | 0.99 | 89.52 | 8/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/cvd_divergence_h1/` (método antiguo).
- Reglas fijadas antes de probar en `estrategias/BATERIA_3_2026_10.md`.
- La versión antigua usaba el signo de la vela × volumen; esta usa las compras agresoras reales.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).