# Forex: lo probado en cripto después de octubre (8-dic-2026)

Objetivo: «busca algo que funcione en forex con lo que ya tenemos testado; la mayoría solo lo hemos probado en
cripto». Mismo método y listón que `FOREX_POR_PAR_2026_10.md` (configuración por par elegida solo con entrenamiento,
10 pares + oro y plata, Dukascopy desde 2016, costes ECN + 5 $/lote, sin swaps).

Scripts: `scripts/auditoria/bateria/forex_nuevas.py`, `fx_ranking.py`, `forex_retos_fundednext.py`. Resultados:
`analisis/forex_nuevas/*.json`, `analisis/fx_ranking.json`.

## 1. Las 18 estrategias nuevas: pasan 2

| Estrategia | Pares | Train | Validación (azar) | Test (azar) | 2.ª mejor | Lectura |
|---|---|---|---|---|---|---|
| **UT Bot TradeIQ (1H)** | 10 | +423 R (+0,068/op) | +48,7 R (18/20) | +44,0 R (19/20) | +49,4 R | **La más sólida.** +0,07 R/op en los tres tramos; gana en 7 de 10 pares en test. Acierto 30 %, rachas de hasta 32 pérdidas, caída de 58 R en validación |
| SuperTrend AI LuxAlgo (4H) | 11 | +201 R | +10,7 R (17/20) | +42,6 R (20/20) | +27,1 R | Floja: el test lo hacen plata (+22) y USDCAD (+16); GBPJPY, su mejor par en train, pierde en val y test |
| UT Bot (4H) | 11 | +319 R | −53,5 R | +32,6 R | | no |
| DaviddTech 1-7, EMA 8/21 retest, LRL Map, Golden Cross, SuperTrend AI 1H/1D, Donchian 55+ADX | | | | | | no (fallan en validación o frente al azar) |

Con ~140 pruebas de forex en total se esperan ~4 aprobadas por azar: SuperTrend AI 4H puede ser una de ellas.

## 2. Ranking semanal de las 8 divisas del G8 (con swap real por tipos de FRED): no pasa

- El momentum pierde en todas las variantes y tramos: en forex las divisas fuertes no siguen fuertes.
- Lo positivo es la reversión, pero diminuta: la elegida (reversión 52 semanas, K=2) da +2 %/año, Sharpe 0,2, test 14/20.
- La reversión de 1 semana sale bien en val/test (Sharpe 1,4-2,2) pero no en entrenamiento: elegirla sería mirar el test.

## 3. UT Bot 1H en los retos de FundedNext (retos empezando cada lunes, val+test, sin contar lo flotante)

| Riesgo por operación | 2-Step pasa / quema | Lite pasa / quema | 1-Step pasa / quema | Días hasta pasar (2-Step) |
|---|---|---|---|---|
| 0,15 % | 60 % / 0 % | 60 % / 2 % | 60 % / 7 % | ~270 |
| 0,20 % | 56 % / 11 % | 52 % / 15 % | 59 % / 15 % | ~215 |
| 0,30 % | 49 % / 24 % | 54 % / 27 % | 57 % / 31 % | ~115 |
| 0,40 % | 50 % / 38 % | 45 % / 46 % | 54 % / 38 % | ~60 |

Con todo el histórico (incluye el entrenamiento, optimista) quema bastante más a cualquier riesgo: 27 % al 0,15 % en 2-Step.
Lectura: puede pasar, pero despacio (meses) o con mucho riesgo de quemar. Siguiente paso propuesto: papel.
