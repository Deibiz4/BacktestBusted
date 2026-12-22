# Rotación mensual de ETFs con datos largos

Coste por lado 0,1 %; coste de los cortos 3.0 %/año. Tramos: entrenamiento hasta 2008, validación 2009-2016, test 2017-oct 2026. Referencia LO: cartera equiponderada del universo rebalanceada cada mes. Azar: misma estructura (K, huecos en liquidez) con activos al azar.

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
| train | 139 | 6.5 | 0.34 | -24.8 | — | — | — | sí |  |
| val | 96 | -4.6 | -0.43 | -42.6 | — | — | — | no | 10/20 |
| test | 119 | -0.1 | -0.37 | -13.4 | — | — | — | no | 20/20 |

Vecinos que cumplen en test: 2/5 (40 %). Rejilla entera que cumple en test: 25 %. Años de entrenamiento que cumple: 9/12 (75 %).

Puertas: 2 val ✘, 2 test ✘, 3 val ✘, 3 test ✔, 4 vecinos ✘, 6 años ✔ → **NO PASA**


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
| train | 255 | 3.9 | 0.04 | -33.2 | — | — | — | sí |  |
| val | 96 | -0.2 | 0.03 | -30.6 | — | — | — | no | 15/20 |
| test | 119 | -0.7 | -0.20 | -27.1 | — | — | — | no | 19/20 |

Vecinos que cumplen en test: 1/4 (25 %). Rejilla entera que cumple en test: 17 %. Años de entrenamiento que cumple: 11/21 (52 %).

Puertas: 2 val ✘, 2 test ✘, 3 val ✘, 3 test ✔, 4 vecinos ✘, 6 años ✔ → **NO PASA**


## Comprobación con los ETFs reales (SPDR XL*, la variante elegida en SECTORES)

- LO K=2 val: CAGR 10.6 %, Sharpe 0.85, caída -15.7 % (equiponderada: CAGR 14.5 %, Sharpe 1.03, caída -15.9 %)
- LO K=2 test: CAGR 9.8 %, Sharpe 0.52, caída -17.2 % (equiponderada: CAGR 13.2 %, Sharpe 0.74, caída -23.6 %)
- LS K=2 val: CAGR -5.1 %, Sharpe -0.68, caída -39.1 % (equiponderada: CAGR 14.5 %, Sharpe 1.03, caída -15.9 %)
- LS K=2 test: CAGR -0.5 %, Sharpe -0.29, caída -17.5 % (equiponderada: CAGR 13.2 %, Sharpe 0.74, caída -23.6 %)

## Resumen

- MULTI LO: **NO PASA** ({'look': 'mix', 'skip': 0, 'k': 4, 'filtro': 'abs'})
- MULTI LS: **NO PASA** ({'look': '12', 'skip': 0, 'k': 3, 'filtro': 'no'})
- SECTORES LO: **NO PASA** ({'look': '9', 'skip': 0, 'k': 2, 'filtro': 'abs'})
- SECTORES LS: **NO PASA** ({'look': '12', 'skip': 0, 'k': 2, 'filtro': 'no'})