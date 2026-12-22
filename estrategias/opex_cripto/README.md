# Vencimiento de opciones cripto — opex (4H)

> **Veredicto (05-10-2026): 🔴 DESCARTADA**

Sesgo alcista la semana del vencimiento mensual de opciones de Deribit y debilidad la siguiente.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Vencimiento mensual de Deribit: último viernes del mes, 08:00 UTC.
- Largo de lunes a viernes de la semana del vencimiento.
- Variante: corto la semana siguiente.

## Método

- Se mide la rentabilidad de cada ventana sobre **BTC** y sobre la **cesta equiponderada** de las 32 monedas de la watchlist, con comisiones (0,05 % por lado) y funding.
- Control: 500 sorteos de ventanas de la misma duración con inicio al azar en el mismo año → percentil.
- Variante elegida solo con entrenamiento (< 2024-10-02): **solo largo**.

## Resultados

| Activo | Tramo | Ventanas | Media por ventana | Ganadoras | Total | Media al azar | Percentil |
|---|---|---|---|---|---|---|---|
| BTC | Entrenamiento | 69 | -0.280 % | 46.4 % | -19.3 % | +0.560 % | 16.8 |
| BTC | Validación | 12 | -1.292 % | 33.3 % | -15.5 % | +0.089 % | 16.6 |
| BTC | Test | 12 | -0.763 % | 41.7 % | -9.2 % | -0.300 % | 34.2 |
| CESTA | Entrenamiento | 69 | -0.652 % | 44.9 % | -45.0 % | +0.944 % | 7.4 |
| CESTA | Validación | 12 | -1.671 % | 41.7 % | -20.1 % | -0.464 % | 31.6 |
| CESTA | Test | 12 | -1.058 % | 33.3 % | -12.7 % | -0.314 % | 33.8 |

Otras variantes positivas en test (cesta): **100 %**.

Listón: media positiva y percentil ≥ 90 en validación y test, en BTC y en la cesta, y ≥ 70 % de las demás variantes positivas.

Script: `scripts/auditoria/bateria/estrategias_calendario.py`.