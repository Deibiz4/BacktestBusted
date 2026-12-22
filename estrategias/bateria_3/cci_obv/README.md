# CCI + OBV (4H)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica (batería 3, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Largo: CCI(30) > 125 y EMA8 del OBV ≥ EMA26 del OBV (corto simétrico).
- Sale cuando el CCI cruza 0; stop SL × ATR; objetivo TP × ATR (o sin objetivo); salida a 50 velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **4H SL1.5/TP-** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 2997 | +789.7 | +0.264 | 31.1 % | 1.44 | 54.9 | 20/20 |
| Validación | 508 | +3.0 | +0.006 | 28.7 % | 1.01 | 63.15 | 9/20 |
| Test | 507 | +39.7 | +0.078 | 28.2 % | 1.12 | 69.9 | 20/20 |

Rejilla positiva en test: **50 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/gbpusd_cci_obv_h4/` (método antiguo).
- Reglas fijadas antes de probar en `estrategias/BATERIA_3_2026_10.md`.
- Se quita el filtro 'no los lunes' del original.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).