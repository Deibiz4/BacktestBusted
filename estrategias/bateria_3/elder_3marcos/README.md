# Triple pantalla de Elder con 3 marcos reales (1D + 4H + 1H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica (batería 3, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Largo: pendiente del histograma MACD diario > 0 (último día cerrado), estocástico(14, 3) de 4 h < os (última vela de 4 h cerrada) y cierre de 1 h > EMA20. Corto simétrico.
- Stop SL × ATR de 1 h, objetivo TP × ATR, salida a 48 velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1H os=30 SL2.0/TP4.0** (1H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 3521 | +159.5 | +0.045 | 39.6 % | 1.07 | 151.25 | 20/20 |
| Validación | 757 | -25.6 | -0.034 | 36.6 % | 0.95 | 90.33 | 9/20 |
| Test | 802 | -13.0 | -0.016 | 37.2 % | 0.97 | 52.82 | 20/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/elder_triple_screen/` (método antiguo).
- Reglas fijadas antes de probar en `estrategias/BATERIA_3_2026_10.md`.
- La versión de la batería de 1 h usaba una EMA65 como 'marco mayor'; esta usa los tres marcos de verdad.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).