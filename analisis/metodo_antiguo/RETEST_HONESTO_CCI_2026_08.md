# RE-TEST HONESTO — CCI + EMA Momentum 4H (36 monedas VALIDADAS)
**Fecha:** 2026-08-26

**Protocolo:** identico al usado en `analisis/RETEST_HONESTO_KELTNER_2026_08.md` y en `analisis/MEJORAS_ESTRATEGIAS_2026_07.md` ("Re-validacion crypto con motor honesto"). Config fijada a priori (parametros de cada moneda VALIDADA en su bot_config.json, SIN grid ni re-seleccion). Historico completo cacheado. Motor real de `scripts/divisas/crypto_commands.py`: trailing stop 3%, cooldown 12h tras TRAIL_SL / 24h tras SL duro, filtro de regimen BTC (EMA200 D1) para LONGs, comisiones 0.08%/lado. Comparacion **sin defensas** (solo trailing) vs **con defensas** (trailing + cooldowns + regimen). 

## Resultado agregado

| Familia/Test | Sin defensas | Con defensas | Veredicto |
|---|---|---|---|
| **CCI + EMA Momentum 4H** | PF=1.24, +1212.8R, n=11291 | PF=1.28, +1160.0R, n=9525 | ✅ **PASA umbral 1.2** |

## Desglose por moneda (ordenado por PF con defensas)

| Moneda | Dirección | Histórico (años) | N sin def | PF sin def | R sin def | N con def | PF con def | R con def |
|---|---|---|---|---|---|---|---|---|
| ADA | Ambos (Longs + Shorts) | 8.4 | 383 | 1.63 | +90.7 | 310 | 1.83 | +90.2 |
| INJ | Solo LONGS | 5.8 | 190 | 1.61 | +53.6 | 128 | 1.59 | +35.3 |
| FIL | Solo SHORTS | 5.9 | 260 | 1.56 | +50.1 | 255 | 1.55 | +48.6 |
| MANA | Solo SHORTS | 6.0 | 297 | 1.53 | +49.5 | 292 | 1.54 | +49.6 |
| SOL | Ambos (Longs + Shorts) | 6.0 | 241 | 1.57 | +59.5 | 211 | 1.52 | +48.3 |
| BTC | Solo LONGS | 9.0 | 290 | 1.32 | +44.5 | 202 | 1.49 | +44.4 |
| ARB | Ambos (Longs + Shorts) | 3.4 | 249 | 1.36 | +50.1 | 214 | 1.48 | +54.6 |
| DOT | Ambos (Longs + Shorts) | 6.0 | 312 | 1.48 | +48.6 | 286 | 1.48 | +43.6 |
| BCH | Solo LONGS | 6.7 | 209 | 1.29 | +23.3 | 159 | 1.43 | +25.2 |
| NEAR | Ambos (Longs + Shorts) | 5.9 | 204 | 1.28 | +27.4 | 172 | 1.36 | +29.2 |
| DOGE | Ambos (Longs + Shorts) | 7.1 | 517 | 1.38 | +62.6 | 443 | 1.36 | +50.7 |
| AAVE | Ambos (Longs + Shorts) | 5.9 | 233 | 1.27 | +20.9 | 197 | 1.36 | +22.7 |
| SUI | Ambos (Longs + Shorts) | 3.3 | 201 | 1.27 | +22.1 | 180 | 1.35 | +24.7 |
| ETH | Ambos (Longs + Shorts) | 9.0 | 413 | 1.28 | +61.3 | 362 | 1.33 | +61.4 |
| POL | Ambos (Longs + Shorts) | 7.3 | 543 | 1.36 | +62.5 | 451 | 1.32 | +47.4 |
| UNI | Ambos (Longs + Shorts) | 5.9 | 268 | 1.36 | +46.2 | 227 | 1.31 | +34.5 |
| SHIB | Ambos (Longs + Shorts) | 5.3 | 235 | 1.19 | +22.8 | 197 | 1.31 | +28.8 |
| AVAX | Ambos (Longs + Shorts) | 5.9 | 679 | 1.09 | +32.5 | 528 | 1.29 | +77.6 |
| SAND | Ambos (Longs + Shorts) | 6.0 | 226 | 1.30 | +35.5 | 202 | 1.27 | +28.8 |
| TAO | Ambos (Longs + Shorts) | 2.4 | 260 | 1.33 | +29.9 | 205 | 1.27 | +19.3 |
| HBAR | Solo LONGS | 6.9 | 314 | 1.12 | +17.0 | 214 | 1.26 | +24.0 |
| NEO | Ambos (Longs + Shorts) | 8.6 | 301 | 1.22 | +32.8 | 256 | 1.24 | +30.6 |
| XRP | Ambos (Longs + Shorts) | 8.3 | 344 | 1.25 | +32.4 | 297 | 1.23 | +26.3 |
| BNB | Solo SHORTS | 8.6 | 191 | 1.24 | +23.3 | 190 | 1.23 | +22.1 |
| APT | Solo SHORTS | 3.8 | 100 | 1.25 | +12.2 | 99 | 1.22 | +11.0 |
| LINK | Ambos (Longs + Shorts) | 7.6 | 454 | 1.33 | +46.9 | 386 | 1.22 | +27.5 |
| DYDX | Ambos (Longs + Shorts) | 5.0 | 415 | 1.09 | +22.0 | 321 | 1.21 | +38.9 |
| THETA | Ambos (Longs + Shorts) | 7.4 | 318 | 1.24 | +40.1 | 255 | 1.18 | +25.3 |
| ALGO | Ambos (Longs + Shorts) | 7.2 | 691 | 1.08 | +28.1 | 568 | 1.16 | +42.6 |
| ATOM | Ambos (Longs + Shorts) | 7.3 | 311 | 1.10 | +15.9 | 249 | 1.16 | +20.1 |
| RENDER | Solo SHORTS | 4.7 | 241 | 1.15 | +10.8 | 241 | 1.13 | +9.9 |
| RUNE | Ambos (Longs + Shorts) | 6.0 | 326 | 1.17 | +28.0 | 291 | 1.10 | +15.5 |
| STX | Ambos (Longs + Shorts) | 6.8 | 266 | 0.95 | -7.1 | 237 | 1.04 | +4.9 |
| SNX | Solo SHORTS | 6.1 | 166 | 1.03 | +2.5 | 166 | 1.00 | +0.3 |
| OP | Ambos (Longs + Shorts) | 4.2 | 188 | 0.86 | -15.8 | 156 | 0.99 | -0.7 |
| LTC | Ambos (Longs + Shorts) | 8.6 | 455 | 1.13 | +29.9 | 378 | 0.99 | -3.0 |

## Candidatas individuales sólidas (PF≥1.3 con defensas, N≥30)

- **ADA**: PF=1.83, n=310, +90.2R (8.4 años de histórico)
- **INJ**: PF=1.59, n=128, +35.3R (5.8 años de histórico)
- **FIL**: PF=1.55, n=255, +48.6R (5.9 años de histórico)
- **MANA**: PF=1.54, n=292, +49.6R (6.0 años de histórico)
- **SOL**: PF=1.52, n=211, +48.3R (6.0 años de histórico)
- **BTC**: PF=1.49, n=202, +44.4R (9.0 años de histórico)
- **ARB**: PF=1.48, n=214, +54.6R (3.4 años de histórico)
- **DOT**: PF=1.48, n=286, +43.6R (6.0 años de histórico)
- **BCH**: PF=1.43, n=159, +25.2R (6.7 años de histórico)
- **NEAR**: PF=1.36, n=172, +29.2R (5.9 años de histórico)
- **DOGE**: PF=1.36, n=443, +50.7R (7.1 años de histórico)
- **AAVE**: PF=1.36, n=197, +22.7R (5.9 años de histórico)
- **SUI**: PF=1.35, n=180, +24.7R (3.3 años de histórico)
- **ETH**: PF=1.33, n=362, +61.4R (9.0 años de histórico)
- **POL**: PF=1.32, n=451, +47.4R (7.3 años de histórico)
- **UNI**: PF=1.31, n=227, +34.5R (5.9 años de histórico)
- **SHIB**: PF=1.31, n=197, +28.8R (5.3 años de histórico)

Script reproducible: `scratch/lab_cci_asian_squeeze_honest_retest.py`. Desglose completo en `scratch/cci_honest_retest_percoin.csv`.