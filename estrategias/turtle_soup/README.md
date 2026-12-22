# Turtle Soup — Linda Raschke (D1 y 4H)

> **Veredicto (05-10-2026): 🔴 DESCARTADA**

Opera la ruptura falsa: el precio marca un nuevo mínimo de L velas y vuelve a cerrar por encima.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Nuevo mínimo de L velas (el anterior con ≥ 4 velas de antigüedad) y cierre de nuevo por encima → largo.
- Stop bajo el mínimo de la vela (mínimo 0,5 ATR); salida a 2 R o a K velas.
- Corto simétrico en máximos.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1D L=55 K=10** (1D).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 736 | -54.6 | -0.074 | 35.5 % | 0.88 | 69.21 | 12/20 |
| Validación | 178 | -30.6 | -0.172 | 32.0 % | 0.75 | 52.78 | 4/20 |
| Test | 167 | -28.0 | -0.168 | 31.7 % | 0.76 | 39.3 | 3/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Stop mínimo de 0,5 ATR cuando el stop va en el extremo de una vela (si no, la comisión medida en R se dispara).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).