# COT real del CME — futuros de bitcoin (1D)

> **Veredicto (06-10-2026): 🔴 DESCARTADA**

Versión canónica (batería 3, 06-10-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Informe COT de la CFTC (Traders in Financial Futures), futuros de bitcoin del CME desde abr-2018.
- Posición neta / interés abierto → índice 0-100 de 52 semanas; se usa desde el sábado siguiente al informe.
- 'lev': contra los fondos apalancados (índice cruza ≤ u → largo, ≥ 100 − u → corto). 'am': a favor de los gestores de activos.
- Stop 2 ATR, objetivo 3 ATR, salida a K días.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1D am u=20 K=10** (1D).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 157 | +12.1 | +0.077 | 49.7 % | 1.21 | 14.8 | 17/20 |
| Validación | 0 | +0.0 | +0.000 | 0.0 % | None | 0.0 | 9/20 |
| Test | 32 | -2.6 | -0.083 | 37.5 % | 0.79 | 4.93 | 4/20 |

Rejilla positiva en test: **0 %** (el listón pide ≥ 70 %).

## Notas

- Origen: `estrategias/metodo_antiguo/cot_report_d1/` (método antiguo).
- Reglas fijadas antes de probar en `estrategias/BATERIA_3_2026_10.md`.
- La versión antigua llamaba 'COT' a un índice de la rentabilidad de 5 días; esta usa el informe real.
- Señal de mercado para las 32 monedas.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).