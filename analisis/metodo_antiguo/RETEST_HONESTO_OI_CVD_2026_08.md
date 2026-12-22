# Retest Honesto — Open Interest + CVD Confluencia H1 (2026-08-27)

## Resultado: no aplica motor honesto — 0 monedas alcanzaron VALIDADA en laboratorio

El motor honesto de producción (cooldowns 12h/24h, filtro de régimen BTC EMA200 D1 para LONGs,
comisiones reales 0.08%/lado, sobre histórico completo) se ejecuta habitualmente **solo sobre las monedas
que superaron el laboratorio** (Filtro de Riesgo Institucional v2, SKILL.md sección 3), siguiendo el
mismo patrón usado en CVD Divergence (`scratch/lab_cvd_divergence_honest_retest.py`).

En esta auditoría, **0 de las 35 monedas alcanzaron el estado `VALIDADA`** en el laboratorio
(`estrategias/metodo_antiguo/oi_cvd_confluence_h1/monedas_validadas_y_descartadas.csv`): 28 quedaron `DESCARTADA` y 7 en
`MUESTRA INSUFICIENTE`. No existe ningún candidato sobre el que ejecutar el motor honesto — correrlo
sobre monedas que ni siquiera pasaron el filtro de laboratorio sería una prueba sin sentido metodológico
(y peor, sobre datos de OI con solo ~15 días de ventana OOS ciega, el motor honesto -con cooldowns que
reducen aún más la frecuencia de operaciones- tendría muestras todavía más pequeñas y no aportaría
información adicional).

## Por qué no hay candidatos: la causa raíz es de datos, no de lógica de la estrategia

El endpoint de Open Interest histórico de Binance Futures (`fapi.binance.com/futures/data/openInterestHist`)
**solo retiene ~30 días de historia**, verificado empíricamente antes de auditar:

* Un `startTime` anterior a esa ventana devuelve `HTTP 400 {"code":-1130,"msg":"parameter 'startTime' is
  invalid"}` — rechazo explícito de la API, no un vacío silencioso.
* Las 35 monedas del watchlist maestro devolvieron exactamente el mismo rango real:
  `2026-07-27 11:00 UTC -> 2026-08-27 10:00 UTC` (31.0 días, 744 velas H1).

Esto obligó a partir esa única ventana en dos mitades contiguas (~15.5 días IS / ~15.5 días OOS) en vez
del protocolo estándar (IS = histórico completo previo, OOS = últimos 365 días móviles). Con ventanas de
~360 velas H1 por lado, el número de señales de confluencia OI+CVD por moneda fue de apenas 6 a 35 trades
en IS (mediana ~18) y similar en OOS — muy por debajo del mínimo institucional `N_IS>=30` y `N_OOS>=20`
para la inmensa mayoría de los 35 activos.

## Datos observados (ilustrativos, del CSV de laboratorio)

Ninguno alcanzó ambos mínimos de muestra simultáneamente con métricas de riesgo aceptables. Los 7 casos de
"Muestra Insuficiente" con PF_OOS > 1 más destacados (todos con N_OOS o N_IS por debajo del mínimo, por lo
que **no se pueden dar por buenos**):

| Moneda | IS Trades | OOS Trades | OOS WR | OOS PF | OOS PnL (R) | Motivo exacto de exclusión |
|---|---:|---:|---:|---:|---:|---|
| TAO | 24 | 19 | 52.6% | 1.91 | +5.85 | N_OOS=19 < 20 |
| ATOM | 11 | 21 | 42.9% | 1.63 | +7.91 | N_IS=11 < 30 |
| AAVE | 29 | 31 | 51.6% | 1.49 | +6.82 | N_IS=29 < 30 (por 1 trade) |
| ADA | 27 | 16 | 50.0% | 1.53 | +4.45 | N_IS=27 < 30 y N_OOS=16 < 20 |
| LINK | 8 | 7 | 85.7% | 8.01 | +7.20 | N_IS=8, N_OOS=7 — muestra trivial, PF no significativo |
| THETA | 11 | 15 | 40.0% | 1.43 | +4.12 | N_IS=11, N_OOS=15 — ambos insuficientes |
| RUNE | 11 | 13 | 53.8% | 1.08 | +0.50 | N_IS=11, N_OOS=13 — ambos insuficientes, además PF marginal |

Los 28 casos `DESCARTADA` restantes tuvieron PF_OOS < 1.00 o WR_OOS < 38% sobre muestras igualmente
pequeñas (rango típico 7-40 trades OOS) — no hay evidencia de una edge real en ninguna de las 35 monedas
con los datos disponibles.

## Veredicto

**No hay retest honesto que reportar porque no hay ninguna moneda validada en laboratorio.** La causa no
es que la lógica de confluencia OI+CVD sea mala (algunos casos con PF>1.4 sobre docenas de trades son
consistentes con la intuición de la nota de Notion), sino que **Binance no expone suficiente historia de
Open Interest vía API pública** para validar la estrategia con la confianza estadística exigida por el
protocolo institucional. Ver conclusión completa y decisión de portafolio en
`estrategias/CHANGELOG.md` (entrada `[2026-08-27] — Alta y auditoría de Open Interest + CVD Confluencia`).
