# RE-TEST HONESTO — Asian Range Breakout 1H (35 monedas VALIDADAS)
**Fecha:** 2026-08-26

**Protocolo:** identico al usado en `analisis/RETEST_HONESTO_KELTNER_2026_08.md` y en `analisis/MEJORAS_ESTRATEGIAS_2026_07.md` ("Re-validacion crypto con motor honesto"). Config fijada a priori (parametros de cada moneda VALIDADA en su bot_config.json, SIN grid ni re-seleccion). Historico completo cacheado. Motor real de `scripts/divisas/crypto_commands.py`: trailing stop 3%, cooldown 12h tras TRAIL_SL / 24h tras SL duro, filtro de regimen BTC (EMA200 D1) para LONGs, comisiones 0.08%/lado. Comparacion **sin defensas** (solo trailing) vs **con defensas** (trailing + cooldowns + regimen). SL/TP de Asian Range no son multiplos de ATR sino del tamano del rango asiatico (`sl_original` = extremo opuesto del rango, `tp` = entrada +/- tp_mult * rango) -- igual que en produccion. Se aplico ademas un guard de sl_dist valido (0 < sl_dist <= 25% del precio), analogo al usado en las otras 4 familias, para descartar un puñado de casos numericamente degenerados (sl_dist≈0) que produccion no filtra explicitamente en esta fase.

## Resultado agregado

| Familia/Test | Sin defensas | Con defensas | Veredicto |
|---|---|---|---|
| **Asian Range Breakout 1H** | PF=1.11, +1055.5R, n=16997 | PF=1.05, +510.9R, n=15751 | 🚨 **DESCARTADA (bajo umbral 1.2)** |

## Desglose por moneda (ordenado por PF con defensas)

| Moneda | Dirección | Histórico (años) | N sin def | PF sin def | R sin def | N con def | PF con def | R con def |
|---|---|---|---|---|---|---|---|---|
| HYPE | Solo LONGS | 0.1 | 24 | 1.71 | +7.1 | 2 | inf | +2.0 |
| SHIB | Solo SHORTS | 5.3 | 306 | 1.40 | +86.2 | 297 | 1.43 | +88.2 |
| RENDER | Solo SHORTS | 2.1 | 131 | 1.17 | +15.7 | 129 | 1.28 | +24.3 |
| MANA | Solo SHORTS | 6.1 | 337 | 1.18 | +40.7 | 318 | 1.25 | +52.3 |
| POL | Solo SHORTS | 1.9 | 179 | 1.38 | +34.4 | 163 | 1.25 | +20.7 |
| DOT | Solo SHORTS | 6.0 | 416 | 1.33 | +88.4 | 401 | 1.20 | +54.1 |
| DYDX | Solo SHORTS | 5.0 | 373 | 1.15 | +35.6 | 350 | 1.19 | +42.4 |
| FIL | Ambos (Longs + Shorts) | 5.9 | 685 | 1.10 | +41.2 | 575 | 1.15 | +54.5 |
| SNX | Ambos (Longs + Shorts) | 6.1 | 586 | 1.18 | +73.8 | 501 | 1.14 | +50.9 |
| RUNE | Ambos (Longs + Shorts) | 6.0 | 346 | 1.29 | +69.2 | 299 | 1.14 | +29.8 |
| ETH | Ambos (Longs + Shorts) | 6.7 | 505 | 1.10 | +34.3 | 525 | 1.13 | +49.3 |
| INJ | Solo LONGS | 5.8 | 927 | 1.20 | +70.1 | 587 | 1.12 | +26.3 |
| ATOM | Solo SHORTS | 6.7 | 766 | 1.07 | +29.1 | 713 | 1.11 | +41.9 |
| SUI | Solo SHORTS | 3.3 | 377 | 1.14 | +29.4 | 355 | 1.11 | +21.7 |
| TAO | Solo SHORTS | 2.4 | 246 | 1.24 | +34.7 | 233 | 1.09 | +13.0 |
| DOGE | Solo SHORTS | 6.7 | 514 | 1.15 | +46.4 | 478 | 1.09 | +26.1 |
| STX | Ambos (Longs + Shorts) | 6.7 | 428 | 1.10 | +25.3 | 338 | 1.08 | +18.4 |
| NEO | Ambos (Longs + Shorts) | 6.7 | 312 | 1.17 | +31.8 | 341 | 1.08 | +18.6 |
| ALGO | Solo SHORTS | 6.7 | 516 | 1.08 | +21.5 | 474 | 1.07 | +18.9 |
| BNB | Ambos (Longs + Shorts) | 6.7 | 390 | 1.18 | +50.9 | 381 | 1.07 | +21.0 |
| AVAX | Ambos (Longs + Shorts) | 5.9 | 797 | 1.06 | +21.3 | 732 | 1.07 | +24.3 |
| ARB | Solo SHORTS | 3.4 | 404 | 1.13 | +27.6 | 368 | 1.06 | +11.1 |
| SAND | Solo SHORTS | 6.0 | 777 | 1.05 | +19.1 | 722 | 1.05 | +19.3 |
| LINK | Ambos (Longs + Shorts) | 6.7 | 465 | 1.02 | +6.3 | 374 | 1.05 | +13.9 |
| UNI | Ambos (Longs + Shorts) | 5.9 | 317 | 0.93 | -15.5 | 312 | 1.03 | +6.1 |
| XRP | Ambos (Longs + Shorts) | 6.7 | 595 | 1.19 | +73.9 | 690 | 1.01 | +5.1 |
| ADA | Ambos (Longs + Shorts) | 6.7 | 931 | 1.12 | +48.9 | 759 | 0.99 | -2.9 |
| AAVE | Solo SHORTS | 5.9 | 300 | 1.00 | -0.5 | 301 | 0.98 | -4.2 |
| OP | Ambos (Longs + Shorts) | 4.2 | 568 | 1.11 | +36.6 | 463 | 0.96 | -11.5 |
| HBAR | Ambos (Longs + Shorts) | 6.7 | 592 | 1.04 | +14.7 | 561 | 0.94 | -22.2 |
| THETA | Solo SHORTS | 6.7 | 379 | 0.94 | -17.4 | 351 | 0.94 | -15.1 |
| NEAR | Ambos (Longs + Shorts) | 5.9 | 461 | 1.19 | +61.5 | 456 | 0.92 | -27.6 |
| BCH | Solo SHORTS | 6.7 | 1246 | 0.91 | -38.4 | 1215 | 0.91 | -37.7 |
| LTC | Ambos (Longs + Shorts) | 6.7 | 389 | 1.01 | +3.3 | 591 | 0.84 | -74.8 |
| SOL | Solo SHORTS | 6.0 | 412 | 0.83 | -51.7 | 396 | 0.84 | -47.0 |

## Candidatas individuales sólidas (PF≥1.3 con defensas, N≥30)

- **SHIB**: PF=1.43, n=297, +88.2R (5.3 años de histórico)

Script reproducible: `scratch/lab_cci_asian_squeeze_honest_retest.py`. Desglose completo en `scratch/asian_honest_retest_percoin.csv`.