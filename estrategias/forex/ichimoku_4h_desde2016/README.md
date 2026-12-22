# Ichimoku 4H (reglas de cripto) — forex

> **Veredicto (09-10-2026): 🔴 DESCARTADA**

Batería de forex (09-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Tenkan cruza Kijun con el cierre fuera de la nube; stop 2 ATR, objetivo 4 ATR, 48 velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **FX4H SL2.0/TP6.0** (FX4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 1698 | -22.0 | -0.013 | 32.2 % | 0.98 | 95.39 | 7/20 |
| Validación | 188 | +0.9 | +0.005 | 33.5 % | 1.01 | 27.21 | 13/20 |
| Test | 181 | -10.0 | -0.055 | 32.0 % | 0.92 | 36.22 | 8/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Velas de 1 h de Dukascopy desde 2007; costes: spread ECN + 5 $/lote ida y vuelta, sin swaps.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).