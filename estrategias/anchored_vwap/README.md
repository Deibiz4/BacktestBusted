# Anchored VWAP desde un giro (4H y D1)

> **Veredicto (05-10-2026): 🔴 DESCARTADA**

Rebote en el VWAP anclado al último giro del precio.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Ancla en el último mínimo de giro confirmado (pivote de 10 velas a cada lado).
- Con cierre > EMA200: largo cuando el mínimo toca el AVWAP y el cierre queda por encima, viniendo de arriba.
- Stop 1 ATR bajo el AVWAP; salida a 2 R o a K velas.
- Corto simétrico desde máximos de giro.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **4H K=10 ambos=True** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 5866 | +306.4 | +0.052 | 44.9 % | 1.11 | 46.95 | 20/20 |
| Validación | 995 | -45.7 | -0.046 | 41.1 % | 0.91 | 53.65 | 8/20 |
| Test | 1052 | -5.4 | -0.005 | 42.7 % | 0.99 | 48.74 | 14/20 |

Rejilla positiva en test: **43 %** (el listón pide ≥ 70 %).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).