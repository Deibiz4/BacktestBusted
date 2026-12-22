# Pre-FOMC drift (1H)

> **Veredicto (05-10-2026): 🔴 DESCARTADA**

El mercado tiende a subir en las horas previas al comunicado de la Reserva Federal.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Largo desde 24 o 48 h antes del comunicado de la Fed (14:00 de Nueva York) hasta el comunicado.
- Calendario oficial de reuniones programadas (federalreserve.gov).

## Método

- Se mide la rentabilidad de cada ventana sobre **BTC** y sobre la **cesta equiponderada** de las 32 monedas de la watchlist, con comisiones (0,05 % por lado) y funding.
- Control: 500 sorteos de ventanas de la misma duración con inicio al azar en el mismo año → percentil.
- Variante elegida solo con entrenamiento (< 2024-10-02): **48h**.

## Resultados

| Activo | Tramo | Ventanas | Media por ventana | Ganadoras | Total | Media al azar | Percentil |
|---|---|---|---|---|---|---|---|
| BTC | Entrenamiento | 37 | +1.622 % | 75.7 % | +60.0 % | +0.214 % | 97.6 |
| BTC | Validación | 8 | +0.985 % | 50.0 % | +7.9 % | -0.002 % | 81.4 |
| BTC | Test | 7 | -1.187 % | 28.6 % | -8.3 % | -0.216 % | 17.0 |
| CESTA | Entrenamiento | 37 | +2.270 % | 75.7 % | +84.0 % | +0.429 % | 97.2 |
| CESTA | Validación | 8 | -0.770 % | 50.0 % | -6.2 % | -0.306 % | 41.6 |
| CESTA | Test | 7 | -1.338 % | 28.6 % | -9.4 % | -0.407 % | 28.4 |

Otras variantes positivas en test (cesta): **0 %**.

Listón: media positiva y percentil ≥ 90 en validación y test, en BTC y en la cesta, y ≥ 70 % de las demás variantes positivas.

Script: `scripts/auditoria/bateria/estrategias_calendario.py`.