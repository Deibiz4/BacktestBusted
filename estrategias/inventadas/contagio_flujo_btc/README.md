# Contagio del flujo comprador de BTC

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Estrategia inventada (batería del 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Compras agresoras de BTC > th en la última hora con BTC al alza y la alt subiendo < 30 % de BTC → largo en la alt; simétrico.
- Stop 1,5 ATR, sin objetivo, salida a K velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H th=0.58 K=12** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 3748 | +6.0 | +0.002 | 40.3 % | 1.0 | 139.12 | 20/20 |
| Validación | 1443 | -50.6 | -0.035 | 39.9 % | 0.94 | 144.8 | 16/20 |
| Test | 1533 | -155.8 | -0.102 | 38.9 % | 0.82 | 210.12 | 1/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Estrategia inventada (no existe en el catálogo). Reglas fijadas antes de probar en `estrategias/BATERIA_INVENTADAS_2026_10.md`.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).