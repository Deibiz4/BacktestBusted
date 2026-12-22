# Turn of the Month (D1)

> **Veredicto (05-10-2026): 🔴 DESCARTADA**

Efecto cambio de mes: los flujos de nóminas y fondos al empezar el mes empujan el precio.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Largo desde el cierre del penúltimo día del mes hasta el cierre del día D del mes siguiente.

## Método

- Se mide la rentabilidad de cada ventana sobre **BTC** y sobre la **cesta equiponderada** de las 32 monedas de la watchlist, con comisiones (0,05 % por lado) y funding.
- Control: 500 sorteos de ventanas de la misma duración con inicio al azar en el mismo año → percentil.
- Variante elegida solo con entrenamiento (< 2024-10-02): **D=4**.

## Resultados

| Activo | Tramo | Ventanas | Media por ventana | Ganadoras | Total | Media al azar | Percentil |
|---|---|---|---|---|---|---|---|
| BTC | Entrenamiento | 81 | +0.488 % | 54.3 % | +39.5 % | +0.416 % | 55.0 |
| BTC | Validación | 12 | +0.236 % | 58.3 % | +2.8 % | +0.167 % | 53.0 |
| BTC | Test | 12 | -0.669 % | 66.7 % | -8.0 % | -0.179 % | 34.0 |
| CESTA | Entrenamiento | 81 | +1.788 % | 66.7 % | +144.8 % | +0.900 % | 78.2 |
| CESTA | Validación | 12 | -1.591 % | 33.3 % | -19.1 % | -0.528 % | 32.4 |
| CESTA | Test | 12 | -0.217 % | 66.7 % | -2.6 % | -0.244 % | 50.4 |

Otras variantes positivas en test (cesta): **100 %**.

Listón: media positiva y percentil ≥ 90 en validación y test, en BTC y en la cesta, y ≥ 70 % de las demás variantes positivas.

Script: `scripts/auditoria/bateria/estrategias_calendario.py`.