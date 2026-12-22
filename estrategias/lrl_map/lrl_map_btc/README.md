# LRL Map [Herman] (4H, solo BTC)

> **Veredicto (07-11-2026): ✅ APROBADA (pasa a papel)**

Reconstrucción del indicador LRL Map [Herman] (código cerrado) desde la descripción del autor.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Línea de liquidez (LRL): >= 3 swings en una recta sin que el precio la cruce; marca el sesgo (debajo: cortos; encima: largos).
- Zona: FVG invertido del marco superior más alto (8H/12H/1D) en la dirección del sesgo; entrada en el primer retest de su punto medio.
- Stop más allá del extremo entre el gap y su inversión (0,3–3 ATR); objetivo 1 o 2 R; la LRL debe quedar más allá del objetivo.
- Cada zona se usa una vez; en la vela de entrada solo cuenta el stop; tope de 120 velas.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **4H piv=5 tol=0.25 TP2R** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 105 | -0.9 | -0.008 | 36.2 % | 0.99 | 26.88 | 19/20 |
| Validación | 18 | +2.9 | +0.162 | 44.4 % | 1.27 | 5.27 | 18/20 |
| Test | 17 | +8.8 | +0.515 | 52.9 % | 2.03 | 4.29 | 19/20 |

Rejilla positiva en test: **100 %** (el listón pide ≥ 70 %).

## Notas

- Prueba nueva probada el 7-nov-2026; adaptación a cripto fijada antes de ejecutar (ver el script).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).