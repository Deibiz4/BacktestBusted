# RE-TEST HONESTO — MACD Histograma Momentum H1 (1 moneda VALIDADA: SUI)
**Fecha:** 2026-08-27

**Protocolo:** idéntico al usado en `analisis/metodo_antiguo/RETEST_HONESTO_AGGRESSOR_RATIO_2026_08.md` /
`RETEST_HONESTO_CVD_DIVERGENCE_2026_08.md`. Config fijada a priori (signal_mode, hist_ma_len, use_trend,
sl_mult, tp_mult, dirección, timeout_bars de la única moneda VALIDADA en
`estrategias/metodo_antiguo/macd_histograma_h1/bot_config.json`, SIN grid ni re-selección). Histórico H1 completo cacheado
en `scratch/data_1h/` (caché OHLCV estándar del repo -- el MACD solo necesita el cierre, no
`taker_buy_base`). Motor real de `scripts/divisas/crypto_commands.py`: trailing stop 3%, cooldown 12h tras
TRAIL_SL / 24h tras SL duro, filtro de régimen BTC (EMA200 D1) para LONGs, comisiones 0.08%/lado. Se
comparan tres variantes:

1. **Sin defensas** (solo trailing 3%, sin cooldowns ni filtro de régimen).
2. **Con defensas** (trailing + cooldowns + régimen BTC).
3. **Con defensas, sin trailing** (SL/TP fijo nativo, como el backtest de laboratorio original + cooldowns
   + régimen).

## Resultado agregado

| Variante | N | PF | R total | Veredicto |
|---|---:|---:|---:|---|
| Sin defensas (solo trailing) | 586 | 0.91 | -22.4 | 🚨 Pérdida |
| Con defensas (trailing + cooldowns + régimen) | 477 | 0.92 | -15.6 | 🚨 Pérdida |
| Con defensas, sin trailing | 422 | 1.12 | +28.5 | ✅ Rentable (marginal, único caso positivo) |

**Dos de las tres variantes son perdedoras.** Solo la variante "con defensas, sin trailing" (PF=1.12,
+28.5R sobre 422 trades) es rentable — y solo levemente por encima del umbral institucional de
PF_OOS>=1.10. El trailing (variantes 1 y 2) claramente perjudica a esta estrategia, igual que en CVD
Divergence: activar el trailing 3% convierte una configuración marginalmente rentable en perdedora.

## Contraste laboratorio vs. motor honesto (SUI, única moneda VALIDADA)

| | Laboratorio (audit_strategy_engine.py, OOS 365d) | Honesto — con defensas, sin trailing |
|---|---:|---:|
| N trades | 150 | 422 |
| PF | 1.23 | 1.12 |
| WR | 48.0% | — |
| PnL (R) | +18.47 | +28.5 |
| Ventana | Solo últimos 365 días (fold OOS) | Histórico H1 completo disponible (~2.3 años de SUI, no solo la ventana OOS) |

La diferencia de N (150 vs 422) se explica porque el motor honesto corre sobre el histórico H1 completo
cacheado de SUI (no solo el fold OOS de 365 días), como en todas las auditorías honestas previas de este
repo. A diferencia de CVD Divergence (donde el motor honesto desmontaba por completo el resultado), aquí la
variante sin trailing sobrevive con PF similar (1.12 vs 1.23 de laboratorio) — pero el trailing (las otras
dos variantes) la vuelve perdedora, así que el resultado depende críticamente de desactivar el trailing.

## Contraste con la nota de Notion (BTC, no se sometió al retest honesto)

La nota de Notion original ("FAIL: MACD hist cross + zero line filter H1. BTC OOS N=133 WR=41.4% PF=1.18")
se refería a **BTC**, no a SUI. En esta re-auditoría, BTC quedó **DESCARTADA** en el laboratorio propio de
este repo (PF_OOS=0.92, N_OOS=73, WR_OOS=31.5% con la mejor combinación IS encontrada por el grid de 192
combinaciones) — un resultado distinto y peor que el PF=1.18/N=133/WR=41.4% de la nota, porque el grid de
selección de parámetros, el universo de gestión de riesgo (ATR RMA/Wilder + doble guarda de SL) y la
partición temporal exacta de esta auditoría difieren del test exploratorio original (no se puede reproducir
esa cifra exacta sin el script/parámetros originales, que no se recuperaron). BTC no se sometió al motor
honesto porque no llegó a VALIDADA en laboratorio.

## Veredicto final

🔴 **MACD Histograma Momentum H1 queda DESCARTADA para el bot en producción.** De las 35 monedas auditadas,
solo 1 (SUI) superó el Filtro de Riesgo Institucional v2 de laboratorio (2.9%, la tasa de validación más
baja del catálogo junto con CVD Divergence), y esa única moneda solo sobrevive el motor honesto en 1 de las
3 variantes probadas (con defensas, sin trailing) — con el trailing activado (las otras dos variantes,
incluida la que más se parece a la configuración real de producción) el resultado es negativo. No hay
ninguna moneda que se pueda recomendar para operar en vivo con esta estrategia tal como está calibrada en
este pase de auditoría: la señal depende de una sola moneda y de desactivar una defensa estándar del motor
de producción.

Precedente directo: en la sesión de auditorías de 2026-08-27, CVD Divergence (1/35, no sobrevivió ninguna
variante honesta) y Open Interest + CVD Confluencia (0/35, limitación de datos) también quedaron
descartadas; Aggressor Ratio (3/35) fue la única de las estrategias de order-flow/momentum de esa sesión que
sobrevivió las tres variantes del motor honesto. MACD Histograma Momentum queda en una posición intermedia:
mejor que CVD Divergence (sí hay una variante rentable) pero sin la robustez de Aggressor Ratio (solo 1
moneda y solo 1 de 3 variantes).

## Notas metodológicas relevantes

- **Grid recortado por presupuesto de tiempo:** 192 combinaciones por moneda (8 señales precalculadas
  `signal_mode x hist_ma_len x trend_filter` = 2x2x2, x 24 combinaciones de gestión `sl_mult x tp_mult x
  dirección x timeout` = 2x2x3x2), mismo orden de magnitud que el resto del catálogo de esta sesión.
- **Filtro de línea cero:** aplicado de forma OBLIGATORIA (no parametrizado) en ambos motores (laboratorio y
  honesto), tal como especifica la nota de Notion original ("zero line filter").
- **Selección de parámetros:** se hizo exclusivamente sobre métricas IS (histórico previo a los últimos 365
  días), nunca mirando OOS -- no se repitió el bug de sobreajuste corregido el mismo día en el grid de
  CCI/Asian (`analisis/metodo_antiguo/GRID_HONESTO_CCI_ASIAN_2026_08.md`).
- **ATR:** RMA/Wilder (`tr.ewm(alpha=1/14, adjust=False).mean()`) desde el inicio, no media simple.

Scripts reproducibles: `scripts/auditoria/audit_strategy_engine.py --strategy macd_histograma_h1`
(laboratorio) y `scratch/lab_macd_honest_retest.py` (motor honesto). Desgloses completos en
`scratch/macd_honest_retest_{sin_defensas,con_defensas,con_defensas_sin_trailing}_{trades,percoin}.csv`.
