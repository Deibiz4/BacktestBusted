# Re-test Honesto — London Session Breakout H1 (2026-08-27)

## Resultado de la auditoría de laboratorio: 0 de 34 monedas VALIDADA

La auditoría de laboratorio (`scripts/auditoria/audit_strategy_engine.py --strategy london_orb_h1`,
protocolo completo de `.agents/skills/quant-strategy-audit/SKILL.md`, universo de 35 monedas oficiales de
`estrategias/watchlist_maestro.json`, grid IS-only de 54 combinaciones por moneda `use_trend x tp_mult x
max_bars x dirección`, Filtro de Riesgo Institucional v2) clasificó las **34 monedas con histórico
suficiente** (HYPE excluida — solo 1.000 velas H1 disponibles, ninguna combinación de gestión alcanzó
`N_IS >= 30`) de la siguiente forma:

| Estado | Monedas |
|---|---:|
| VALIDADA | **0** |
| BREAKEVEN / En Observación | 0 |
| Muestra Insuficiente | 0 |
| DESCARTADA (Risk Filter v2) | 34 |

El PF_OOS de la mejor moneda seleccionada por el optimizador (POL, PF_OOS=1.05, WR_OOS=45.2%,
Calmar_OOS=0.26) ya no llega al listón institucional (`Calmar_OOS >= 1.50`), y a partir de ahí la cola
completa de las 34 monedas se degrada monótonamente hasta PF_OOS=0.60 (LTC, -80.37 R). No hay ninguna
moneda con PF_OOS >= 1.10, y solo 5 de 34 tienen PF_OOS >= 1.00 (todas con Calmar_OOS muy por debajo de
1.5). El detalle completo por moneda está en
`estrategias/metodo_antiguo/london_orb_h1/monedas_validadas_y_descartadas.csv`.

## Por qué no hay motor honesto que ejecutar

El protocolo pide correr el motor honesto (cooldowns 12h/24h tras SL, filtro de régimen BTC EMA200 D1 para
LONGs, comisiones reales 0.08%/lado, sobre el histórico completo) **sobre las monedas VALIDADA** del
laboratorio, como se hizo con CVD Divergence (`scratch/lab_cvd_divergence_honest_retest.py`) y con Keltner.
Como el laboratorio no validó ninguna moneda (0/34), **no existe ningún conjunto de parámetros "vigente"
que ejecutar en el motor honesto** — a diferencia de CVD Divergence, donde 1 moneda (ATOM) sí pasó el
filtro de laboratorio y se pudo re-testear con defensas para confirmar (y descartar) el resultado.

Ejecutar el motor honesto sobre una moneda que ya fue descartada en laboratorio (por ejemplo POL, la mejor
de las 34) solo empeoraría el resultado — el motor honesto añade comisiones/cooldowns que reducen N y PF
frente al motor de laboratorio, nunca lo mejoran (patrón observado en las 3 auditorías anteriores de esta
sesión: CVD, Asian Range, Squeeze). No se fabricó una ejecución de motor honesto para no simular un número
sin sustento metodológico: el árbol de decisión de 4 estados (SKILL.md sección 4) ya deja a esta estrategia
en **DESCARTADA** en la primera etapa (laboratorio), sin necesidad de una segunda etapa de confirmación.

## Veredicto final

**London Session Breakout H1 queda DESCARTADA para producción**, con el nivel de confianza más bajo posible
de descarte: ni siquiera alcanzó la fase de "laboratorio prometedor" que otras estrategias descartadas de
esta sesión sí alcanzaron (CVD Divergence validó 1/35 antes de caer en el motor honesto; Asian Range validó
35/37 en laboratorio y cayó después). Aquí el filtro de laboratorio por sí solo ya descarta el 100% del
universo. No se toca `crypto_commands.py` ni `FINANCED_FAMILIES`.

## Archivos relacionados
- `scripts/auditoria/audit_strategy_engine.py` — bloque `london_orb_h1` (funciones `fetch_binance_h1`
  reutilizada + `compute_london_indicators` / `compute_london_signals` / `simulate_london` /
  `optimize_coin_london` / `generate_london_pinescript` / `run_london_orb_audit`).
- `estrategias/metodo_antiguo/london_orb_h1/` — `README.md`, `monedas_validadas_y_descartadas.csv`, `bot_config.json`,
  `london_orb_strategy_completa_0.pine` (verificado por `verify_pinescript_integrity.py`, puerta bloqueante
  superada; switch vacío porque no hay monedas VALIDADAS, `=> na` como único caso).
- `estrategias/README.md` — fila añadida al catálogo maestro, marcada 🔴 Descartada.
- `analisis/RETEST_100_ESTRATEGIAS_TRACKING.md` — fila #1 actualizada.
