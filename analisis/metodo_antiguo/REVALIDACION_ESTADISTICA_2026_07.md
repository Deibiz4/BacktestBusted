# RE-VALIDACIÓN ESTADÍSTICA DE ESTRATEGIAS DESPLEGADAS
**Fecha:** 2026-07-16
**Motivo:** Varias estrategias en producción declaran métricas con N<50 trades OOS o PF>5, valores estadísticamente sospechosos. Auditoría sobre los CSV de resultados originales en `scripts/divisas/results/`.

## Metodología

1. **Intervalo de confianza de Wilson (95%)** sobre el win rate declarado, con el N declarado.
2. **Win rate de breakeven** derivado del ratio TP/SL configurado en `forex_signals.py` (ignora spread/comisión → es *optimista*).
3. **Corrección por selección múltiple**: cuando la config desplegada salió de un grid search, se calcula la probabilidad de que "el mejor del grid" alcanzara ese resultado por puro azar (moneda al aire).
4. **Test de meseta**: un edge real suele ser robusto a parámetros vecinos; un pico aislado en el grid es sobreajuste.

## Resultados por grupo

### 🚨 PAIRS TRADING (EURGBP, AUDNZD) — **RETIRAR DE PRODUCCIÓN**

- El grid probó **216 configuraciones** (108 por par). De ellas, **75-87 por par dan PF≥99** — es decir, *cero pérdidas* en muestras con mediana de **5-6 trades OOS**. Los PF=42.23 y PF=116.6 desplegados son artefactos de división por pérdidas ≈ 0.
- IC95 Wilson del WR: EURGBP 64% → [49.5%, 76.0%]; AUDNZD 72% → [54.3%, 85.3%]. Ambos **incluyen el breakeven** (~60% con TP=1.0/SL=1.5 ATR).
- Corrección por selección: probabilidad de que la mejor de 108 configs mostrara ese WR **por puro azar**: **73% (AUDNZD)** y **98.7% (EURGBP)**. El resultado es indistinguible de ruido minado.
- Agravante ya señalado en la ficha: "solo funciona SHORT", coincidiendo con el downtrend estructural 2023-2026 de ambos cruces → el "edge" probablemente es la tendencia del período, no reversión del spread.

### 🚨 BOS + FIBONACCI (EURUSD_BOS, XAUUSD_BOS, USDJPY_BOS) — **RETIRAR DE PRODUCCIÓN**

- El propio proyecto los re-testó: `scripts/divisas/results/bos_fib_v2_summary.csv` marca **los 7 símbolos como "FRAGIL"**, con PF OOS de **0.90 (EURUSD)**, 1.004 (USDJPY), 0.69-1.20 (resto). **El re-test contradice frontalmente el WR=84-86% citado en producción** (que viene del walk-forward v1).
- El per-trade original (`eurusd_h4_bos_outcomes.csv`) solo tiene N=25 en TEST (WR 76%, IC [57%, 89%]) — la cifra de producción no es reproducible desde los datos guardados.
- Cuando dos backtests de la misma estrategia discrepan tanto, manda el peor hasta demostrar lo contrario.

### ⚠️ CARRY TRADE (AUDJPY, USDJPY) — **MANTENER SOLO CON TAMAÑO MÍNIMO**

- Del grid de 48 configs, solo **1 por par** es consistente IS+OOS (las desplegadas — elección correcta, no se eligió la mejor OOS). Pero 11/16 configs de AUDJPY pierden en IS.
- IC95 del WR queda **por debajo del breakeven aparente**; la rentabilidad depende del swap diario y del régimen de tipos (que en 2026 puede haber cambiado desde el backtest 2023-2025).
- Aceptable como apuesta macro consciente con filtro VIX, no como edge estadístico demostrado.

### ✅ ORB INTRADÍA (US500, GER40, XAUUSD, GBPUSD) — **VALIDADA, la más sana del sistema**

- **18/18 configuraciones** por instrumento tienen PF OOS > 1.2 (mediana 1.41-1.94). Es una **meseta robusta**, no un pico minado: el edge sobrevive a cualquier combinación de parámetros vecinos.
- El N real del grid es mayor que el declarado (155-177 trades OOS en US500).

### ✅ REGLAS H4 CORE (EURUSD×2, USDCHF, GBPUSD, USDJPY, BTCUSD) + GER40 + XAUUSD — **VALIDADAS**

- Todos los IC95 del WR quedan **completamente por encima del breakeven** con su TP/SL configurado.
- USDCHF (N=35) es la más débil del grupo: IC muy ancho [49%, 79%]. Mantener, pero es la primera candidata a revisión si el WR real decepciona.

## Tabla resumen

| Estrategia | WR (N) | IC95 Wilson | BE-WR | Veredicto |
|---|---|---|---|---|
| EURUSD MomST | 50% (100) | [40%, 60%] | 29% | ✅ Mantener |
| EURUSD RSI-HA | 51% (100) | [41%, 61%] | 29% | ✅ Mantener |
| USDCHF Ichimoku | 66% (35) | [49%, 79%] | 38% | ✅ Mantener (vigilar, N bajo) |
| GBPUSD CCI+OBV | 61% (80) | [50%, 71%] | 38% | ✅ Mantener |
| USDJPY DEMA+ST | 59% (73) | [47%, 70%] | 38% | ✅ Mantener |
| BTCUSD CCI | 61% (61) | [48%, 72%] | 38% | ✅ Mantener |
| GER40 Camarilla | 59% (202) | [52%, 66%] | 50% | ✅ Mantener |
| ORB ×4 | 50-54% (42-65) | — | 43% | ✅ Mantener (meseta 18/18 en grid) |
| CARRY_AUDJPY | 58% (45) | [43%, 71%] | 67%* | ⚠️ Solo tamaño mínimo (edge = swap+régimen) |
| CARRY_USDJPY | 54% (52) | [41%, 67%] | 67%* | ⚠️ Solo tamaño mínimo |
| EURUSD_BOS | 86% (87) | — | — | 🚨 Retirar (re-test v2: PF=0.90) |
| XAUUSD_BOS | 84% (60) | — | — | 🚨 Retirar (re-test v2: FRAGIL) |
| USDJPY_BOS | 70% (75) | — | — | 🚨 Retirar (re-test v2: PF=1.00) |
| PAIRS_EURGBP | 64% (47) | [49%, 76%] | 60% | 🚨 Retirar (data mining, p=99% azar) |
| PAIRS_AUDNZD | 72% (29) | [54%, 85%] | 60% | 🚨 Retirar (data mining, p=73% azar) |
| EURUSD_GBPUSD_ARB | 64% (?) | sin datos | — | ⚠️ Sin CSV de backtest localizable — re-testear antes de operar |

\* El breakeven del carry ignora el swap positivo diario, que es la fuente real de rentabilidad.

## Acciones recomendadas

1. **Comentar en `PAIRS_CONFIG`** (forex_signals.py): `PAIRS_EURGBP`, `PAIRS_AUDNZD`, `EURUSD_BOS`, `XAUUSD_BOS`, `USDJPY_BOS` — 5 de las 20 claves. Documentar el motivo en el comentario como se hizo con NZDUSD.
2. **Re-testear `EURUSD_GBPUSD_ARB`** (declara +56% PnL pero no hay CSV de respaldo en results/).
3. Si se quiere rescatar pairs trading: repetir el backtest con **una sola config fijada a priori**, en un período nuevo (2026), y exigir N≥50 con PF>1.3 — no elegir la mejor del grid.
4. Regla general a adoptar: **ninguna estrategia pasa a producción si su config salió de un grid sin test posterior fuera del grid** (el flag `IS+OOS` no basta cuando el grid tiene >100 celdas).

## Reproducibilidad

Script del análisis: ejecutado el 2026-07-16 sobre
`results/backtest_pairs_trading.csv` (216 filas), `results/backtest_carry_trade.csv` (48),
`results/backtest_orb_intraday.csv` (72), `results/bos_fib_v2_summary.csv` (7),
`results/eurusd_h4_bos_outcomes.csv` (106 trades).
