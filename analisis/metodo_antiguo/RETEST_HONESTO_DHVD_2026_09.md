# RE-TEST HONESTO — DHVD (Dual-Horizon Volatility Dispersion) BTCUSDT 4H
**Fecha:** 2026-09-16

**Contexto:** estrategia 100% nueva, minada por `scripts/auditoria/miner_nueva_estrategia_btc.py`
(`generar_senales_dhvd`, familia 5). Nunca ha llegado a `crypto_commands.py` ni a producción real —
solo existe su auto-reporte de laboratorio en `estrategias/metodo_antiguo/dhvd_volatility_dispersion_btc_4h/`
(`params.json`, `README.md`, `dhvd_btc_4h.pine`). No tiene `bot_config.json` estándar ni

**Protocolo:** config fijada a priori (`park_quant_low=0.26, mom_accel=1.3, vol_mult=1.19,
trend_filter=false, sl_mult=1.18, tp_mult=1.06, max_bars=12, be_mult=0.0` de `params.json`, SIN grid
ni re-optimización). Histórico 4H completo de BTCUSDT cacheado en `scratch/data_4h/BTCUSDT_4h.csv`
(~8.9 años, 2017-08 a 2026-09). Motor honesto `simulate_h4` (el mismo que usan CCI/Squeeze —
`scratch/lab_cci_asian_squeeze_honest_retest.py`), con `use_trailing=False` porque en producción
solo Donchian usa trailing (`crypto_commands.py:633`) y DHVD, de llegar a producción, entraría por
la misma vía SL/TP fijo que CCI/Squeeze. Se comparan dos variantes:

1. **Sin defensas** (SL/TP fijo nativo, sin cooldowns ni filtro de régimen — el más parecido al
   backtest de laboratorio original).
2. **Con defensas** (SL/TP fijo + cooldown 12h tras TRAIL_SL / 24h tras SL duro + filtro de régimen
   BTC EMA200 D1 para LONGs).

**Correcciones de fidelidad aplicadas** (bugs ya conocidos en este repo, ver
`GRID_HONESTO_CCI_ASIAN_2026_08.md` y notas en `lab_cci_asian_squeeze_honest_retest.py`):
- **ATR RMA/Wilder** (`tr.ewm(alpha=1/14, adjust=False).mean()`) en vez del ATR-SMA
  (`tr.rolling(14).mean()`) que usa el laboratorio del minero — el mismo bug de fidelidad que
  invalidó una poda completa de CCI el 2026-08-31. Cambia la escala de `body_dir` (umbral de
  aceleración `mom_accel`) y del propio SL/TP.
- **Comisión 0.08%/lado** (producción real) en vez del 0.05%/lado (taker) que descuenta el README
  del minero.
- **Entrada al close de la propia barra de señal** (igual que CCI/Squeeze/Keltner en este repo), no
  al open de la barra siguiente como hace el simulador del minero (`simular_trades`,
  `entries_long[i-1] -> opens[i]`) — discrepancia documentada, no reconciliada, porque así operan
  ya todas las estrategias H4 honestas de este repo.

## Resultado agregado

| Variante | Ventana | N | WR | PF | R total | Veredicto |
|---|---|---:|---:|---:|---:|---|
| Sin defensas | IS (>365d atrás) | 192 | 57.3% | 1.07 | +5.5 | 🟡 Apenas positivo |
| Sin defensas | OOS (últimos 365d) | 23 | 65.2% | 1.57 | +4.1 | 🟢 Positivo, muestra pequeña |
| Sin defensas | Total | 215 | 58.1% | 1.11 | +9.6 | 🟡 Apenas positivo |
| Con defensas | IS (>365d atrás) | 147 | 56.5% | 1.06 | +3.6 | 🟡 Apenas positivo |
| Con defensas | OOS (últimos 365d) | 20 | 50.0% | 0.77 | -2.2 | 🚨 Pérdida |
| Con defensas | Total | 167 | 55.7% | 1.02 | +1.4 | 🟡 Breakeven |

## Contraste laboratorio vs. motor honesto (OOS 365d)

| | Laboratorio (`params.json`, OOS 365d) | Honesto — sin defensas | Honesto — con defensas |
|---|---:|---:|---:|
| N trades | 24 | 23 | 20 |
| WR | 70.83% | 65.2% | 50.0% |
| PF | 1.847 | 1.57 | 0.77 |
| PnL (R equivalente) | +7.78% neto (PnL%, no R) | +4.1 | -2.2 |

El N de OOS coincide casi exactamente (23-24), lo que confirma que la ventana y la señal base están
bien replicadas. Pero el PF cae de 1.847 a 1.57 sin defensas en cuanto se corrige el ATR y la
comisión real — y se hunde a 0.77 (pérdida) en cuanto se añaden las fricciones de producción
(cooldowns + filtro de régimen BTC) que toda estrategia nueva tendría que asumir para convivir con
las demás en la misma cuenta.

## Veredicto final

🟡 **DHVD queda EN OBSERVACIÓN, no VALIDADA.** No es un descarte tan claro como CVD Divergence u
OI+CVD, pero tampoco sostiene las cifras de laboratorio:

- El caso "sin defensas" (el más cercano al backtest original) sobrevive con PF>1 tanto en IS como
  en OOS, pero con margen escaso (1.07-1.57) y una muestra OOS pequeña (23 trades) — exactamente el
  tamaño de muestra que en auditorías previas de este repo (CVD, OI+CVD) no ha demostrado ser
  robusto al añadir fricciones reales.
- El caso "con defensas" (el que reflejaría cómo operaría realmente si conviviera con CCI/Squeeze/
  Donchian/RAMP en la misma cuenta, con cooldowns y filtro de régimen) es breakeven en total (PF
  1.02, +1.4R en 167 trades) y **pierde dinero en la ventana OOS** (PF 0.77, -2.2R). El filtro de
  régimen BTC penaliza especialmente a DHVD porque es una estrategia de ruptura por compresión de
  volatilidad — no direccional — que genera señales LONG en fases donde BTC puede seguir por debajo
  de su EMA200 D1.
- IS global (192-147 trades, ~8 años) nunca supera PF 1.11 en ninguna variante: el "edge" que
  reporta el laboratorio (PF 1.207 IS / 1.847 OOS) se apoya en gran parte en la simplificación de
  costes (comisión más baja, ATR-SMA) y en la ausencia de fricciones de cartera.

**Recomendación:** no llevar DHVD a real con la calibración actual. Antes de reconsiderarla:
(a) ampliar el histórico OOS más allá de 365 días para tener una muestra fuera-de-muestra creíble
(23-24 trades es insuficiente para diferenciar edge real de ruido), (b) revisar si el filtro de
régimen BTC debería aplicarse a esta estrategia dado que no es puramente direccional, o si necesita
uno propio, y (c) si se reoptimiza, hacerlo con el motor honesto (ATR RMA/Wilder + comisión 0.08%)
desde el principio, no sobre el motor de laboratorio del minero.

## Notas metodológicas relevantes

- **Selección de parámetros:** ninguna en este pase — se usó tal cual la config de `params.json`
  reportada por el minero genético, sin grid ni ajuste adicional.
- **ATR:** RMA/Wilder desde el motor honesto, corrigiendo el ATR-SMA del laboratorio del minero
  (mismo bug de fidelidad ya documentado para CCI/Squeeze/Donchian).
- **Régimen BTC aplicado a BTC mismo:** a diferencia de CCI/Squeeze/CVD (aplicado a altcoins usando
  BTC como proxy de mercado), aquí la estrategia opera sobre el propio BTCUSDT — el filtro de
  régimen compara el precio de BTC contra su propia EMA200 D1, lo cual es coherente pero distinto
  conceptualmente de "confirmar con el mercado" en las otras estrategias.
- **No hay poda por moneda:** DHVD es mono-activo (solo BTCUSDT), a diferencia de las demás
  estrategias auditadas en este repo que filtran un universo de 20-35 monedas.

Script reproducible: `scratch/lab_dhvd_honest_retest.py`. Desgloses completos en
`scratch/dhvd_honest_retest_{sin_defensas,con_defensas}_trades.csv`.
