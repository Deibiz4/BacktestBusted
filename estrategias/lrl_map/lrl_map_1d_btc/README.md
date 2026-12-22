# LRL Map [Herman] (1D, solo BTC, rejilla ampliada)

> **Veredicto (07-11-2026): 🔴 DESCARTADA**

Rejilla ampliada de la reconstrucción del LRL Map [Herman].

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Línea de liquidez (LRL): >= 3 swings en una recta sin que el precio la cruce; marca el sesgo (debajo: cortos; encima: largos).
- Zona: FVG invertido del marco superior más alto (8H/12H/1D) en la dirección del sesgo; entrada en el primer retest de su punto medio.
- Stop más allá del extremo entre el gap y su inversión (0,3–3 ATR); objetivo 1 o 2 R; la LRL debe quedar más allá del objetivo.
- Cada zona se usa una vez; en la vela de entrada solo cuenta el stop; tope de 120 velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **1D piv=3 tol=0.1 TP3R** (1D).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 4 | +9.1 | +2.271 | 100.0 % | None | 0.0 | 20/20 |
| Validación | 2 | +1.8 | +0.902 | 50.0 % | 2.65 | 1.1 | 17/20 |
| Test | 0 | +0.0 | +0.000 | 0.0 % | None | 0.0 | 2/20 |

Rejilla positiva en test: **54 %** (el listón pide ≥ 70 %).

## Notas

- Rejilla ampliada probada el 7-nov-2026 (27 variantes por marco).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).