# Pánico en opciones — DVOL (1D)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica (batería 3, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- DVOL de BTC en Deribit (volatilidad implícita a 30 días, desde mar-2021), z-score de 60 días.
- z ≥ z0 (pánico) → largo; con 'ambos', z ≤ −z0 (complacencia) → corto.
- Stop 2 ATR, objetivo 3,5 ATR, salida a K días.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1D z0=1.5 K=5 ambos** (1D).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 341 | +52.0 | +0.152 | 58.9 % | 1.67 | 7.68 | 20/20 |
| Validación | 121 | +1.8 | +0.015 | 51.2 % | 1.05 | 8.11 | 15/20 |
| Test | 123 | -8.9 | -0.072 | 44.7 % | 0.79 | 14.12 | 0/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/options_iv_skew_d1/` (método antiguo).
- Reglas fijadas antes de probar en `estrategias/BATERIA_3_2026_10.md`.
- Señal de mercado para las 32 monedas. Entrenamiento más corto: desde mar-2021.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).