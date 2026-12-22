# Ichimoku + MomST (4H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica (batería 3, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Largo: (ROC(7) > 0 con Supertrend alcista y sin Ichimoku bajista) o (cierre sobre las dos líneas del kumo con Tenkan > Kijun y sin momentum bajista). Corto simétrico.
- Stop SL × ATR, objetivo TP × ATR, salida a 60 velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **4H SL1.5/TP3.0** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 4678 | +459.6 | +0.098 | 38.8 % | 1.15 | 65.48 | 20/20 |
| Validación | 717 | +33.1 | +0.046 | 37.4 % | 1.07 | 32.35 | 16/20 |
| Test | 704 | -21.3 | -0.030 | 35.1 % | 0.96 | 65.14 | 15/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/usdchf_ichimoku_momst_h4/` (método antiguo).
- Reglas fijadas antes de probar en `estrategias/BATERIA_3_2026_10.md`.
- Se quita el filtro 'solo martes a jueves' del original.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).