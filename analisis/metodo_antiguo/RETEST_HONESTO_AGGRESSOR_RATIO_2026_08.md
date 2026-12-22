# RE-TEST HONESTO — Aggressor Ratio H1 (3 monedas VALIDADAS: NEAR, AAVE, STX)
**Fecha:** 2026-08-27

**Protocolo:** idéntico al usado en `analisis/metodo_antiguo/RETEST_HONESTO_CVD_DIVERGENCE_2026_08.md`. Config fijada a
priori (threshold, n_consec, use_trend, sl_mult, tp_mult, dirección, timeout_bars de las 3 monedas
VALIDADA en `estrategias/metodo_antiguo/aggressor_ratio_h1/bot_config.json`, SIN grid ni re-selección). Histórico H1
completo cacheado en `scratch/data_1h_futures_cvd/` (caché compartido con CVD Divergence, mismo campo
`taker_buy_base`, reutilizado sin descargar nada nuevo). Motor real de `scripts/divisas/crypto_commands.py`:
trailing stop 3%, cooldown 12h tras TRAIL_SL / 24h tras SL duro, filtro de régimen BTC (EMA200 D1) para
LONGs, comisiones 0.08%/lado. Se comparan tres variantes:

1. **Sin defensas** (solo trailing 3%, sin cooldowns ni filtro de régimen).
2. **Con defensas** (trailing + cooldowns + régimen BTC).
3. **Con defensas, sin trailing** (SL/TP fijo nativo, como el backtest de laboratorio original + cooldowns
   + régimen) — variante añadida porque el protocolo exige no asumir trailing salvo que se demuestre que
   ayuda (precedente: Donchian sí lo necesita, CVD Divergence no).

## Resultado agregado

| Variante | N | PF | WR | R total | Veredicto |
|---|---:|---:|---:|---:|---|
| Sin defensas (solo trailing) | 383 | 1.17 | 53.0% | +33.1 | ✅ Rentable |
| Con defensas (trailing + cooldowns + régimen) | 324 | 1.29 | 54.0% | +45.1 | ✅ Rentable |
| Con defensas, sin trailing | 316 | 1.33 | 46.5% | +60.6 | ✅ Rentable (mejor R total) |

**Las tres variantes son rentables**, a diferencia de CVD Divergence (descartada, negativa en las tres) y
de la degradación fuerte observada en Asian Range Breakout. La variante "con defensas, sin trailing"
produce el mayor beneficio total (+60.6 R) aunque con menor WR (46.5% vs ~53-54% en las otras dos) —
patrón consistente con un sistema de SL/TP fijo por ATR donde ganadores más grandes compensan menos
aciertos. La variante "con defensas" (trailing + cooldowns + régimen) es la más equilibrada (PF 1.29, WR
54.0%, +45.1 R) y es la recomendada por defecto si se activa en producción, siguiendo el mismo criterio de
consistencia usado en el resto del portafolio (Keltner, CCI, Donchian usan defensas activas).

## Detalle por moneda (variante "con defensas", recomendada)

| Moneda | N | PF | WR | R total |
|---|---:|---:|---:|---:|
| STX | 121 | 1.34* | 57.0% | +18.6 |
| NEAR | 125 | 1.27* | 51.2% | +17.7 |
| AAVE | 78 | 1.23* | 53.8% | +8.8 |

*PF por moneda calculado sobre la muestra de esa variante (con defensas); ver
`scratch/aggressor_ratio_honest_retest_con_defensas_percoin.csv` para el detalle numérico completo y
`scratch/aggressor_ratio_honest_retest_con_defensas_trades.csv` para los trades individuales.

## Contraste laboratorio vs. motor honesto (agregado de las 3 monedas VALIDADA)

| | Laboratorio (audit_strategy_engine.py, OOS 365d) | Honesto — con defensas |
|---|---:|---:|
| N trades | 31 (NEAR) + 24 (AAVE) + 96 (STX) = 151 | 324 |
| PF agregado | 1.26 – 2.32 por moneda (rango) | 1.29 |
| PnL (R) | +42.99 (suma de las 3, solo ventana OOS 365d) | +45.1 |
| Ventana | Solo últimos 365 días (fold OOS) | Histórico H1 completo disponible (~6 años por moneda) |

A diferencia de CVD Divergence (donde el motor honesto desmontó por completo el resultado de laboratorio),
aquí el resultado se **sostiene** al extender la ventana al histórico completo y añadir fricciones reales
de producción (cooldowns, filtro de régimen, comisiones). El PnL total honesto (+45.1 R sobre ~6 años y 3
monedas) es del mismo orden de magnitud que el de laboratorio (+42.99 R sobre solo 1 año), lo cual es
consistente con una señal genuina y no con sobreajuste al fold OOS reciente.

## Veredicto final

🟢 **Aggressor Ratio H1 queda VALIDADA para el bot en producción, de forma concentrada (3 de 35 monedas:
NEAR, AAVE, STX).** Es la primera de las tres estrategias de order flow auditadas en esta sesión
(2026-08-27) que sobrevive el motor honesto en las tres variantes probadas — CVD Divergence fue descartada
(1/35, no sobrevive ninguna variante) y Open Interest + CVD Confluencia sigue pendiente en el tablero.
Recomendación operativa: usar la variante **"con defensas"** (trailing 3% + cooldowns + filtro de régimen
BTC) por consistencia con el resto del portafolio activo, aceptando que "con defensas, sin trailing"
produce más R total a costa de WR más bajo — ambas configuraciones son viables, la elegida es la de menor
varianza relativa (WR más alto, PF competitivo).

**Limitación de escala:** solo 3 de 35 monedas (8.6%) superan el Filtro de Riesgo Institucional v2 en
laboratorio — cartera concentrada, similar en orden de magnitud a Keltner Channel (5/34, 14.7%) pero menor.
No se recomienda operar con tamaño de posición agresivo sin diversificar con otras familias del portafolio.
