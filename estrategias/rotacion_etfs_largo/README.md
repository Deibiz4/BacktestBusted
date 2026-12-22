# Rotación mensual de ETFs por momentum (datos largos)

> **Veredicto (5-nov-2026): NO PASA ninguna de las 4.** La más cercana, la multiactivo solo largos, falla en vecinos (60 %) y solo el 33 % de la rejilla gana a la cartera equiponderada en test.

Script: `scripts/auditoria/rotacion_etfs_largo.py`. Resultados: `RESULTADOS_coste3.md` (cortos al 3 %/año) y `RESULTADOS_coste0.md` (cortos gratis). Datos: Yahoo, fondos de Vanguard y Fidelity con dividendos como sustitutos de los ETFs (`scratch/data_etf_largo/diario.csv`).

## Qué se probó

Cada fin de mes se ordena el universo por momentum: 1, 3, 6, 9 o 12 meses, o la media de 1-3-6-12, con o sin saltarse el último mes.

- **Solo largos (Trade Republic):** se compran los K mejores. Con filtro, el hueco de un activo que no supera la liquidez o su media de 10 meses pasa a liquidez.
- **Largo-corto:** 50 % largo en los K mejores y 50 % corto en los K peores.

Hay dos universos:
- **MULTI:** 11 activos (bolsas, inmobiliario, bonos, high yield, mineras de oro, energía), desde 1996.
- **SECTORES:** 21 fondos Fidelity Select, desde 1986.

Tramos y comprobaciones:
- Entrenamiento hasta 2008, validación 2009-2016 y test 2017-oct 2026.
- Se comprueba además con los ETFs SPDR XL* reales.

## Resultados

| Universo | Modo | Val | Test | Por qué no pasa |
|---|---|---|---|---|
| MULTI | solo largos | Sharpe 0,77 frente a 0,74 de la referencia, 19/20 frente al azar | Sharpe 0,58 frente a 0,49, 20/20 | Vecinos 60 % y solo el 33 % de la rejilla positiva: frágil. La rentabilidad es la misma que la de la referencia; solo cae algo menos (−16 % frente a −20 % en test) |
| MULTI | largo-corto | CAGR −4,6 % | −0,1 % | Pierde. Con cortos gratis: −3,2 % y +1,5 % |
| SECTORES | solo largos | Sharpe 0,68 frente a 1,08, 2/20 | 0,44 frente a 0,74, 5/20 | Peor que comprar todos los sectores a partes iguales |
| SECTORES | largo-corto | CAGR −0,2 % | −0,7 % | No gana. Con cortos gratis: +1,3 % y +0,8 %, por debajo de la liquidez |

## Conclusión

Desde 2009, el momentum entre ETFs no aporta en ninguna de las dos versiones. La largo-corto no gana ni con cortos gratis, así que los costes del bróker no cambian el veredicto. Elegir sectores es peor que llevarlos todos.

El momentum sectorial (los XL* con ROC de 12 semanas, tercio superior) es de esta misma familia. Sale peor que la cartera equiponderada en val y test.
