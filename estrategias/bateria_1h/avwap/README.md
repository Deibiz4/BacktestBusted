# Anchored VWAP desde un giro (1H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica en velas de 1 hora (batería 1H, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Ancla en el último mínimo de giro confirmado (pivote de 10 velas a cada lado).
- Con cierre > EMA200: largo cuando el mínimo toca el AVWAP y el cierre queda por encima, viniendo de arriba.
- Stop 1 ATR bajo el AVWAP; salida a 2 R o a K velas.
- Corto simétrico desde máximos de giro.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H K=20 ambos=False** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 9465 | -114.2 | -0.012 | 39.2 % | 0.98 | 385.74 | 20/20 |
| Validación | 1955 | -98.3 | -0.050 | 36.9 % | 0.92 | 162.7 | 20/20 |
| Test | 1727 | -232.0 | -0.134 | 34.4 % | 0.79 | 262.53 | 4/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Misma regla que `estrategias/anchored_vwap/` (batería del 5-oct), en velas de 1 h.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).