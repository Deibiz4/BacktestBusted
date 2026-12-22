# VALIDACIÓN FRESH-OOS: 15-MAR → 16-JUL 2026
**Fecha:** 2026-07-16
**Qué es:** las estrategias rule-based supervivientes tienen los parámetros congelados desde marzo/mayo, así que los últimos 4 meses son **out-of-sample puro** (nadie ajustó nada con estos datos). En vez de "reentrenar", se re-ejecutó la **lógica de señales real de producción** (`forex_signals.py`, sin reimplementar) sobre datos nuevos con motor realista:
- Stops intradía peor-caso (si SL y TP caen en la misma vela → cuenta SL).
- Entrada al cierre de la vela de señal, datos yfinance 1h resampleados igual que producción.
- Sin spread ni swap (sesgo optimista leve que compensa el peor-caso del SL).

## Resultados (trades desde 2026-03-15)

| Estrategia | Backtest prometía | Fresh OOS (4 meses) | Veredicto |
|---|---|---|---|
| **EURUSD_HA** RSI Heikin-Ashi | PF=1.78, WR=51% | **PF=1.61, WR=39%, +8.5R (n=23)** | ✅ **CONFIRMADA** |
| **USDCHF** MomST+Ichimoku | PF=2.45, WR=66% | **PF=2.08, WR=56%, +4.3R (n=9)** | ✅ **CONFIRMADA** |
| GBPUSD CCI+OBV | PF=2.41, WR=61% | PF=1.19, WR=42%, +1.3R (n=12) | ⚠️ Marginal (muy por debajo de promesa) |
| EURUSD MomST | PF=1.77, WR=50% | **PF=0.56, WR=18%, -4.0R (n=11)** | ❌ Degradada (7 SL seguidos may-jul) |
| USDJPY DEMA+ST | PF=1.80, WR=59% | PF=0.83, WR=33%, -1.3R (n=12) | ❌ Bajo agua |
| BTCUSD CCI | PF=2.37, WR=61% | PF=0.76, WR=31%, -2.7R (n=16) | ❌ Bajo agua |
| GER40 Camarilla | PF=1.48, WR=59% | PF=0.82, WR=47%, -5.0R (n=60) | ❌ Bajo agua + **bug crítico** (ver abajo) |

**Portfolio agregado: ~+1.2R en 4 meses sobre 143 trades → plano.** Muy lejos del compuesto prometido.

## Bug crítico encontrado y corregido: GER40 Camarilla nunca funcionó

`get_signal_h1_ger40_camarilla` lanzaba `ValueError` en **cada llamada** (línea 1241: los pivots diarios se forzaban a UTC mientras `_date` conservaba el timezone de los datos → el `join` mezclaba tz-aware y tz-naive). El executor traga excepciones por par, así que **en producción esta estrategia jamás generó una señal** — estaba desplegada pero muerta.
**Corregido** el 2026-07-16 (`d1.index = pd.to_datetime(d1.index)` sin `utc=True`). Aún corregida, su fresh-OOS es PF=0.82 → no desplegar sin re-optimizar.

## Detalles relevantes

- **EURUSD MomST**: ganó en mar-abr (coincide con el +5R del demo) y luego encadenó 7 SL de mayo a julio. El edge parece haberse apagado con el cambio de régimen — el demo la apoyaba, el fresh-OOS la tumba. Es el mejor ejemplo de por qué N=2 del demo no era evidencia.
- **EURUSD_HA**: la única con N decente (23) y PF>1.5 en datos frescos. El 0/2 del demo era ruido.
- **BTCUSD**: el patrón LONG-en-bajista se repite (5 SL LONG seguidos abr-may); los SHORT posteriores recuperaron parte.
- **USDCHF**: consistente pero N=9 — el IC sigue siendo ancho.

## Conclusión operativa

```
DESPLEGABLES EN DEMO (única evidencia viva a día de hoy):
  ✓ EURUSD_HA   (PF 1.61 fresh, n=23)
  ✓ USDCHF      (PF 2.08 fresh, n=9 — tamaño mínimo)
  ~ GBPUSD      (PF 1.19 — tamaño mínimo, en observación)

NO DESPLEGAR sin re-optimización walk-forward + nuevo OOS:
  ✗ EURUSD MomST, USDJPY, BTCUSD, GER40 Camarilla

RECORDATORIO (informes previos):
  ✗ XAUUSD XGBoost, PAIRS ×2, BOS ×3 — refutadas
  ? ORB ×4 — pendiente (yfinance solo da 60 días de M15; validar con datos del broker)
  ? Crypto Squeeze/Donchian/Elder — validar con filtro de régimen + cooldown antes de nada
```

**Sobre "reentrenar":** estas estrategias no tienen modelo — son reglas. Lo que procede con las caídas no es reentrenar sino **re-optimizar parámetros con walk-forward** (ventanas rodantes, config elegida en IS y evaluada en OOS posterior, nunca elegir la mejor del grid) y exigir que sobrevivan a un OOS nuevo. Reproducir este análisis: el harness usa `forex_signals.py` de producción directamente; cualquier cambio de parámetros se re-valida ejecutándolo de nuevo.
