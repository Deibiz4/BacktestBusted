# RSI(2) de Connors (D1 y 4H)

> **Veredicto (05-10-2026): 🔴 DESCARTADA**

Reversión a la media de Larry Connors: compra retrocesos fuertes dentro de una tendencia alcista.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Largo si RSI(2) < u y cierre > SMA200; sale al cerrar por encima de la SMA5.
- Corto simétrico: RSI(2) > 100 − u bajo la SMA200; sale al cerrar bajo la SMA5.
- Stop 3 ATR; tope de 20 velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1D u=5 ambos=False** (1D).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 136 | +2.9 | +0.021 | 67.6 % | 1.19 | 3.57 | 13/20 |
| Validación | 40 | +2.8 | +0.069 | 70.0 % | 1.73 | 2.26 | 20/20 |
| Test | 16 | +1.1 | +0.071 | 68.8 % | 1.89 | 0.66 | 20/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).