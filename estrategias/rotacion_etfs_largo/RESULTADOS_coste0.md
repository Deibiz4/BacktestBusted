# Rotación mensual de ETFs con datos largos

Coste por lado 0,1 %; coste de los cortos 0.0 %/año. Tramos: entrenamiento hasta 2008, validación 2009-2016, test 2017-oct 2026. Referencia LO: cartera equiponderada del universo rebalanceada cada mes. Azar: misma estructura (K, huecos en liquidez) con activos al azar.

## MULTI · solo largos

Desde 1996-05, 11 activos, 108 variantes. Elegida en entrenamiento: momento mix m, salto 0, K=4, filtro abs.

| Tramo | Meses | CAGR % | Sharpe | Máx. caída % | Ref. CAGR % | Ref. Sharpe | Ref. caída % | Cumple | Azar |
|---|---|---|---|---|---|---|---|---|---|
| train | 139 | 14.8 | 0.88 | -12.7 | 6.7 | 0.30 | -38.9 | sí |  |
| val | 96 | 8.9 | 0.77 | -15.7 | 9.2 | 0.74 | -14.5 | sí | 19/20 |
| test | 119 | 8.7 | 0.58 | -15.8 | 7.9 | 0.49 | -19.7 | sí | 20/20 |

Vecinos que cumplen en test: 3/5 (60 %). Rejilla entera que cumple en test: 33 %. Años de entrenamiento que cumple: 7/12 (58 %).

Puertas: 2 val ✔, 2 test ✔, 3 val ✔, 3 test ✔, 4 vecinos ✘, 6 años ✔ → **NO PASA**


## MULTI · largo-corto

Desde 1996-05, 11 activos, 36 variantes. Elegida en entrenamiento: momento 12 m, salto 0, K=3, filtro no.

| Tramo | Meses | CAGR % | Sharpe | Máx. caída % | Ref. CAGR % | Ref. Sharpe | Ref. caída % | Cumple | Azar |
|---|---|---|---|---|---|---|---|---|---|
| train | 139 | 8.1 | 0.48 | -22.0 | — | — | — | sí |  |
| val | 96 | -3.2 | -0.28 | -40.0 | — | — | — | no | 10/20 |
| test | 119 | 1.5 | -0.13 | -10.8 | — | — | — | sí | 20/20 |

Vecinos que cumplen en test: 5/5 (100 %). Rejilla entera que cumple en test: 69 %. Años de entrenamiento que cumple: 10/12 (83 %).

Puertas: 2 val ✘, 2 test ✔, 3 val ✘, 3 test ✔, 4 vecinos ✔, 6 años ✔ → **NO PASA**


## SECTORES · solo largos

Desde 1986-09, 21 activos, 108 variantes. Elegida en entrenamiento: momento 9 m, salto 0, K=2, filtro abs.

| Tramo | Meses | CAGR % | Sharpe | Máx. caída % | Ref. CAGR % | Ref. Sharpe | Ref. caída % | Cumple | Azar |
|---|---|---|---|---|---|---|---|---|---|
| train | 258 | 19.2 | 0.68 | -33.4 | 11.1 | 0.46 | -45.1 | sí |  |
| val | 96 | 11.1 | 0.68 | -21.6 | 16.5 | 1.08 | -19.1 | no | 2/20 |
| test | 119 | 9.8 | 0.44 | -23.1 | 13.9 | 0.74 | -23.8 | no | 5/20 |

Vecinos que cumplen en test: 1/6 (17 %). Rejilla entera que cumple en test: 26 %. Años de entrenamiento que cumple: 12/22 (55 %).

Puertas: 2 val ✘, 2 test ✘, 3 val ✘, 3 test ✘, 4 vecinos ✘, 6 años ✔ → **NO PASA**


## SECTORES · largo-corto

Desde 1986-09, 21 activos, 36 variantes. Elegida en entrenamiento: momento 12 m, salto 0, K=2, filtro no.

| Tramo | Meses | CAGR % | Sharpe | Máx. caída % | Ref. CAGR % | Ref. Sharpe | Ref. caída % | Cumple | Azar |
|---|---|---|---|---|---|---|---|---|---|
| train | 255 | 5.5 | 0.14 | -32.2 | — | — | — | sí |  |
| val | 96 | 1.3 | 0.16 | -27.5 | — | — | — | sí | 15/20 |
| test | 119 | 0.8 | -0.08 | -26.1 | — | — | — | sí | 19/20 |

Vecinos que cumplen en test: 1/4 (25 %). Rejilla entera que cumple en test: 53 %. Años de entrenamiento que cumple: 14/21 (67 %).

Puertas: 2 val ✔, 2 test ✔, 3 val ✘, 3 test ✔, 4 vecinos ✘, 6 años ✔ → **NO PASA**


## Comprobación con los ETFs reales (SPDR XL*, la variante elegida en SECTORES)

- LO K=2 val: CAGR 10.6 %, Sharpe 0.85, caída -15.7 % (equiponderada: CAGR 14.5 %, Sharpe 1.03, caída -15.9 %)
- LO K=2 test: CAGR 9.8 %, Sharpe 0.52, caída -17.2 % (equiponderada: CAGR 13.2 %, Sharpe 0.74, caída -23.6 %)
- LS K=2 val: CAGR -3.7 %, Sharpe -0.47, caída -32.6 % (equiponderada: CAGR 14.5 %, Sharpe 1.03, caída -15.9 %)
- LS K=2 test: CAGR 1.0 %, Sharpe -0.12, caída -14.7 % (equiponderada: CAGR 13.2 %, Sharpe 0.74, caída -23.6 %)

## Resumen

- MULTI LO: **NO PASA** ({'look': 'mix', 'skip': 0, 'k': 4, 'filtro': 'abs'})
- MULTI LS: **NO PASA** ({'look': '12', 'skip': 0, 'k': 3, 'filtro': 'no'})
- SECTORES LO: **NO PASA** ({'look': '9', 'skip': 0, 'k': 2, 'filtro': 'abs'})
- SECTORES LS: **NO PASA** ({'look': '12', 'skip': 0, 'k': 2, 'filtro': 'no'})