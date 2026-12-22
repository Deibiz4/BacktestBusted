# Golden Cross 50/200 (diario)

> **Veredicto (07-11-2026): 🔴 DESCARTADA**

Cruce de la SMA50 y la SMA200 en velas diarias, probado con el método de la batería (7-nov-2026).

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Largo cuando la SMA50 cruza por encima de la SMA200 al cierre diario; corto en el cruce contrario (variantes «ambos»).
- Stop SL × ATR14; salida en el cruce contrario o con objetivo TP × ATR14; tope de 500 velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1D largos SL3.0/cruce** (1D).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 46 | +350.4 | +7.617 | 32.6 % | 12.79 | 23.15 | 16/20 |
| Validación | 11 | -2.6 | -0.237 | 27.3 % | 0.69 | 4.27 | 14/20 |
| Test | 12 | +2.3 | +0.194 | 33.3 % | 1.35 | 5.66 | 4/20 |

Rejilla positiva en test: **100 %** (el listón pide ≥ 70 %).

**Caída máxima — cómo se cuenta (aclarado el 23-nov-2026):** la tabla usa la cifra del motor (`motor.py`), que mide desde el primer punto de la curva y no cuenta la pérdida de la primera operación. Contando desde cero (incluida esa primera pérdida, −1,02 R en validación y −1,09 R en test) sale **5,29 R en validación y 6,75 R en test**. El vídeo y los textos públicos usan la cifra desde cero, que es la más prudente. Entrenamiento: 23,15 R en ambos casos.

## Notas

- Prueba nueva probada el 7-nov-2026; reglas fijadas antes de ejecutar (ver el script). Código: commit `a3b2eae` (7-nov-2026 17:56). No hubo ningún estudio anterior de octubre.

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).