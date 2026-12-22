# RE-TEST HONESTO — Squeeze Momentum 4H (9 monedas VALIDADAS)
**Fecha:** 2026-08-26

**Protocolo:** identico al usado en `analisis/RETEST_HONESTO_KELTNER_2026_08.md` y en `analisis/MEJORAS_ESTRATEGIAS_2026_07.md` ("Re-validacion crypto con motor honesto"). Config fijada a priori (parametros de cada moneda VALIDADA en su bot_config.json, SIN grid ni re-seleccion). Historico completo cacheado. Motor real de `scripts/divisas/crypto_commands.py`: trailing stop 3%, cooldown 12h tras TRAIL_SL / 24h tras SL duro, filtro de regimen BTC (EMA200 D1) para LONGs, comisiones 0.08%/lado. Comparacion **sin defensas** (solo trailing) vs **con defensas** (trailing + cooldowns + regimen). 

## Resultado agregado

| Familia/Test | Sin defensas | Con defensas | Veredicto |
|---|---|---|---|
| **Squeeze Momentum 4H** | PF=1.06, +47.6R, n=1868 | PF=1.07, +44.1R, n=1533 | 🚨 **DESCARTADA (bajo umbral 1.2)** |

## Desglose por moneda (ordenado por PF con defensas)

| Moneda | Dirección | Histórico (años) | N sin def | PF sin def | R sin def | N con def | PF con def | R con def |
|---|---|---|---|---|---|---|---|---|
| ARB | Solo LONGS | 3.4 | 103 | 1.35 | +8.5 | 79 | 1.41 | +7.7 |
| DOT | Ambos (Longs + Shorts) | 6.0 | 318 | 1.10 | +11.0 | 272 | 1.24 | +21.2 |
| ATOM | Ambos (Longs + Shorts) | 7.3 | 182 | 1.12 | +11.6 | 163 | 1.17 | +13.6 |
| DYDX | Ambos (Longs + Shorts) | 5.0 | 313 | 1.29 | +20.8 | 252 | 1.14 | +8.7 |
| XRP | Solo LONGS | 8.3 | 220 | 1.02 | +1.6 | 130 | 1.10 | +5.1 |
| NEAR | Ambos (Longs + Shorts) | 5.9 | 154 | 1.05 | +4.5 | 137 | 1.01 | +0.8 |
| BNB | Ambos (Longs + Shorts) | 8.6 | 279 | 0.99 | -1.4 | 235 | 1.00 | +0.6 |
| THETA | Solo SHORTS | 7.4 | 150 | 0.92 | -5.2 | 148 | 0.91 | -5.3 |
| RENDER | Ambos (Longs + Shorts) | 4.7 | 149 | 0.95 | -3.9 | 117 | 0.88 | -8.3 |

## Candidatas individuales sólidas (PF≥1.3 con defensas, N≥30)

- **ARB**: PF=1.41, n=79, +7.7R (3.4 años de histórico)

Script reproducible: `scratch/lab_cci_asian_squeeze_honest_retest.py`. Desglose completo en `scratch/squeeze_honest_retest_percoin.csv`.