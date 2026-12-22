# Efecto pre-festivo (D1)

> **Veredicto (05-10-2026): 🔴 DESCARTADA**

Rendimientos anormalmente altos antes de los festivos de la bolsa de EE. UU.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Largo los 1 o 2 días previos a cada festivo de la NYSE (cierre a cierre).

## Método

- Se mide la rentabilidad de cada ventana sobre **BTC** y sobre la **cesta equiponderada** de las 32 monedas de la watchlist, con comisiones (0,05 % por lado) y funding.
- Control: 500 sorteos de ventanas de la misma duración con inicio al azar en el mismo año → percentil.
- Variante elegida solo con entrenamiento (< 2024-10-02): **1 dia**.

## Resultados

| Activo | Tramo | Ventanas | Media por ventana | Ganadoras | Total | Media al azar | Percentil |
|---|---|---|---|---|---|---|---|
| BTC | Entrenamiento | 64 | +0.236 % | 50.0 % | +15.1 % | -0.013 % | 71.0 |
| BTC | Validación | 10 | +0.591 % | 70.0 % | +5.9 % | -0.042 % | 79.6 |
| BTC | Test | 10 | -0.202 % | 50.0 % | -2.0 % | -0.119 % | 48.0 |
| CESTA | Entrenamiento | 64 | +0.430 % | 54.7 % | +27.5 % | +0.047 % | 74.2 |
| CESTA | Validación | 10 | -0.059 % | 60.0 % | -0.6 % | -0.141 % | 53.8 |
| CESTA | Test | 10 | -1.118 % | 30.0 % | -11.2 % | -0.131 % | 15.6 |

Otras variantes positivas en test (cesta): **100 %**.

Listón: media positiva y percentil ≥ 90 en validación y test, en BTC y en la cesta, y ≥ 70 % de las demás variantes positivas.

Script: `scripts/auditoria/bateria/estrategias_calendario.py`.