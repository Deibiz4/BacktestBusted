# Volume Climax Reversal (4H y 1H)

> **Veredicto (05-10-2026): 🔴 DESCARTADA**

Vela de volumen extremo con mecha larga tras un movimiento: agotamiento y giro.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Volumen > media + k·σ (50 velas), mecha en contra ≥ 50 % del rango y movimiento previo de 5 velas en esa dirección.
- Entrada en la reversión; stop en el extremo de la mecha (mínimo 0,5 ATR); salida a 2 R o a K velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **4H k=3.0 K=5** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 1707 | -210.3 | -0.123 | 42.2 % | 0.74 | 221.4 | 0/20 |
| Validación | 326 | -33.3 | -0.102 | 44.5 % | 0.79 | 46.62 | 3/20 |
| Test | 360 | -30.8 | -0.086 | 42.5 % | 0.82 | 56.33 | 4/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Stop mínimo de 0,5 ATR cuando el stop va en el extremo de una vela (si no, la comisión medida en R se dispara).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).