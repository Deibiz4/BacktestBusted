# Squeeze Momentum (4H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica en velas de 4H (batería 4H, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Las Bollinger(20,2) salen del Keltner(20, 1,5 ATR) con momentum de 12 velas a favor.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H SL2.0/TP6.0** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 2148 | +222.1 | +0.103 | 34.7 % | 1.16 | 64.21 | 20/20 |
| Validación | 340 | -5.8 | -0.017 | 32.6 % | 0.97 | 38.72 | 14/20 |
| Test | 345 | -21.5 | -0.062 | 30.4 % | 0.91 | 54.53 | 0/20 |

Rejilla positiva en test: **50 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/squeeze_momentum_h4/` (agosto, método antiguo).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).