# Compras agresoras reales (1H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica (batería 3, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Proporción real de compras agresoras (taker buy / volumen de los futuros de Binance) > th durante nc velas seguidas → largo a favor de la EMA200 (corto simétrico con < 1 − th).
- Stop SL × ATR, objetivo TP × ATR, salida a 48 velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H th=0.58 nc=2 SL2.0/TP3.0** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 3436 | +82.4 | +0.024 | 43.9 % | 1.04 | 96.33 | 20/20 |
| Validación | 1094 | +7.6 | +0.007 | 43.4 % | 1.01 | 58.57 | 18/20 |
| Test | 1320 | -40.2 | -0.030 | 42.1 % | 0.95 | 65.8 | 6/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/aggressor_ratio_h1/` (método antiguo).
- Reglas fijadas antes de probar en `estrategias/BATERIA_3_2026_10.md`.
- La versión antigua usaba la posición del cierre en la vela como aproximación; esta usa el dato real.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).