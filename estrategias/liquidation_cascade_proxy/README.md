# Cascada de liquidaciones — proxy (1H y 4H)

> **Veredicto (05-10-2026): 🔴 DESCARTADA**

Compra el rebote tras una caída brusca con pico de volumen y mecha (aproximación a una cascada de liquidaciones).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Caída de las últimas 3 velas > c·ATR, volumen > media + 2,5σ y mecha inferior ≥ 40 % → largo.
- Stop bajo el mínimo (mínimo 0,5 ATR); salida a K velas.
- Simétrico en subidas bruscas (corto).

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **4H c=4 K=6** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 366 | -81.4 | -0.222 | 38.3 % | 0.59 | 93.25 | 0/20 |
| Validación | 59 | -5.4 | -0.091 | 50.8 % | 0.82 | 12.68 | 3/20 |
| Test | 81 | -23.3 | -0.287 | 35.8 % | 0.48 | 27.57 | 0/20 |

Rejilla positiva en test: **43 %** (el listón pide ≥ 70 %).

## Notas

- Stop mínimo de 0,5 ATR cuando el stop va en el extremo de una vela (si no, la comisión medida en R se dispara).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).