# RE-TEST HONESTO — CVD Divergence H1 (1 moneda VALIDADA: ATOM)
**Fecha:** 2026-08-27

**Protocolo:** idéntico al usado en `analisis/RETEST_HONESTO_KELTNER_2026_08.md`. Config fijada a priori
(lookback, min_move, use_trend, sl_mult, tp_mult, dirección, timeout_bars de la única moneda VALIDADA en
`estrategias/metodo_antiguo/cvd_divergence_h1/bot_config.json`, SIN grid ni re-selección). Histórico H1 completo cacheado
en `scratch/data_1h_futures_cvd/` (caché propio de CVD con `taker_buy_base`, distinto del caché OHLCV-only
de `scratch/data_1h/` que usan las otras estrategias). Motor real de `scripts/divisas/crypto_commands.py`:
trailing stop 3%, cooldown 12h tras TRAIL_SL / 24h tras SL duro, filtro de régimen BTC (EMA200 D1) para
LONGs, comisiones 0.08%/lado. Se comparan tres variantes:

1. **Sin defensas** (solo trailing 3%, sin cooldowns ni filtro de régimen).
2. **Con defensas** (trailing + cooldowns + régimen BTC).
3. **Con defensas, sin trailing** (SL/TP fijo nativo, como el backtest de laboratorio original + cooldowns
   + régimen) — variante añadida porque el protocolo exige no asumir trailing salvo que se demuestre que
   ayuda (precedente: Donchian). Aquí el trailing claramente perjudica (ver tabla).

## Resultado agregado

| Variante | N | PF | R total | Veredicto |
|---|---:|---:|---:|---|
| Sin defensas (solo trailing) | 413 | 0.83 | -22.5 | 🚨 Pérdida |
| Con defensas (trailing + cooldowns + régimen) | 125 | 0.68 | -15.6 | 🚨 Pérdida |
| Con defensas, sin trailing | 124 | 0.97 | -1.4 | 🚨 Pérdida (marginal, breakeven negativo) |

**Ninguna de las tres variantes es rentable.** La mejor combinación (defensas + sin trailing, PF=0.97,
-1.4R sobre 124 trades) queda por debajo de breakeven, y muy lejos del PF=1.40 / +10.44R que reportó la
auditoría de laboratorio (SL/TP fijo por ATR, sin cooldowns ni filtro de régimen, sobre solo 80 trades OOS).

## Contraste laboratorio vs. motor honesto (ATOM, única moneda VALIDADA)

| | Laboratorio (audit_strategy_engine.py, OOS 365d) | Honesto — con defensas, sin trailing |
|---|---:|---:|
| N trades | 80 | 124 |
| PF | 1.40 | 0.97 |
| WR | 58.8% | — |
| PnL (R) | +10.44 | -1.4 |
| Ventana | Solo últimos 365 días (fold OOS) | Histórico H1 completo disponible (~6.5 años, no solo la ventana OOS) |

La diferencia de N (80 vs 124) se explica porque el motor honesto corre sobre el histórico completo
cacheado de ATOM (no solo el fold OOS de 365 días), como en todas las auditorías honestas previas de este
repo. El resultado de laboratorio, con solo 80 trades OOS en una única moneda, es exactamente el tipo de
muestra pequeña que el motor honesto (con más historia e integrando fricciones reales de producción:
cooldowns y filtro de régimen) suele desmontar — y aquí lo desmonta por completo: pasa de rentable a
levemente perdedor.

## Veredicto final

🔴 **CVD Divergence H1 queda DESCARTADA para el bot en producción.** De las 35 monedas auditadas, solo 1
(ATOM) superó el Filtro de Riesgo Institucional v2 de laboratorio, y esa única moneda no sobrevive el motor
honesto bajo ninguna de las tres variantes probadas (con o sin trailing, con o sin cooldowns/régimen). No
hay ninguna moneda que se pueda recomendar para operar en vivo con esta estrategia tal como está calibrada
en este pase de auditoría.

Precedente directo: en la sesión de auditorías de 2026-08-27, Asian Range Breakout tampoco sobrevivió el
motor honesto (quedó DESCARTADA) y Squeeze Momentum quedó marginal. CVD Divergence es el tercer caso de
"laboratorio prometedor / motor honesto lo tira abajo" -- salvo que aquí el problema es más severo, porque
el laboratorio ya solo validó 1 de 35 monedas (2.9%), muy por debajo del ~15-100% de validación de las
otras 5 familias del catálogo.

## Notas metodológicas relevantes

- **Grid recortado por presupuesto de tiempo:** 192 combinaciones por moneda (8 señales precalculadas
  `lookback x min_move x trend_filter` = 2x2x2, x 24 combinaciones de gestión `sl_mult x tp_mult x
  dirección x timeout` = 2x2x3x2), mismo orden de magnitud que Keltner H4. Es posible que un grid más
  amplio (más valores de lookback/min_move, o SL/TP más ajustados) mejore el resultado de laboratorio, pero
  dado que la única moneda que pasó el filtro de laboratorio de por sí no sobrevive el motor honesto, no se
  considera prioritario ampliar el grid sin antes revisar si la lógica de divergencia CVD tiene, en
  general, una ventaja estadística real en H1 sobre este universo de 35 monedas.
- **Selección de parámetros:** se hizo exclusivamente sobre métricas IS (histórico previo a los últimos 365
  días), nunca mirando OOS -- no se repitió el bug de sobreajuste que se corrigió hoy mismo en el grid de
  CCI/Asian de 159.600 combinaciones (`analisis/metodo_antiguo/GRID_HONESTO_CCI_ASIAN_2026_08.md`).
- **ATR:** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`) desde el inicio, no media simple -- ya
  corregido en el motor de laboratorio y en el motor honesto, sin necesidad de parchear después (bug ya
  conocido de CCI/Donchian/Squeeze de esta misma sesión).

Scripts reproducibles: `scripts/auditoria/audit_strategy_engine.py --strategy cvd_divergence_h1` (laboratorio)
y `scratch/lab_cvd_divergence_honest_retest.py` (motor honesto). Desgloses completos en
`scratch/cvd_honest_retest_{sin_defensas,con_defensas,con_defensas_sin_trailing}_{trades,percoin}.csv`.
