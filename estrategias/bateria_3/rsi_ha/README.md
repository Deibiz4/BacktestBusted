# RSI + Heikin-Ashi (4H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica (batería 3, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Largo: 3 velas Heikin-Ashi alcistas seguidas y RSI(14) entre 35 y 65 (corto simétrico).
- Stop SL × ATR, objetivo TP × ATR, salida a 50 velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **4H SL1.5/TP3.0** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 4088 | +150.5 | +0.037 | 37.2 % | 1.06 | 60.37 | 20/20 |
| Validación | 701 | +34.7 | +0.050 | 37.8 % | 1.08 | 25.12 | 19/20 |
| Test | 668 | -9.5 | -0.014 | 35.6 % | 0.98 | 78.75 | 15/20 |

Rejilla positiva en test: **50 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/eurusd_rsi_ha_h4/` (método antiguo).
- Reglas fijadas antes de probar en `estrategias/BATERIA_3_2026_10.md`.
- Se quita el filtro 'no los lunes' del original.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).