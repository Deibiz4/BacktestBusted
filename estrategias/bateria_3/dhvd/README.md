# DHVD — compresión de Parkinson + impulso (4H, 32 monedas)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica (batería 3, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Volatilidad de Parkinson de la vela anterior en el percentil ≤ q de 100 velas, cuerpo ≥ 1,3 ATR y volumen ≥ 1,19 × media de 24.
- Entrada en la dirección del cuerpo; stop SL × ATR, objetivo TP × ATR, salida a 12 velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **4H q=0.4 SL1.5/TP3.0** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 2930 | +384.3 | +0.131 | 44.4 % | 1.25 | 40.1 | 20/20 |
| Validación | 454 | +62.6 | +0.138 | 43.4 % | 1.26 | 19.56 | 20/20 |
| Test | 512 | -72.6 | -0.142 | 34.2 % | 0.78 | 88.28 | 0/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/dhvd_volatility_dispersion_btc_4h/` (método antiguo).
- Reglas fijadas antes de probar en `estrategias/BATERIA_3_2026_10.md`.
- El original se probó solo en BTC (sep-2026). Aquí, mismas reglas en 32 monedas.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).