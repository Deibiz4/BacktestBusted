# Por qué CCI y Asian "eran las mejores": un bug de escala en R y una selección sobre el OOS

Origen: objeción del autor al informe `GRID_CONFIG_OPERATIVA_2026_08.md` — "CCI y Asian eran las
que mejores resultados daban por separado". La objeción era pertinente y ha destapado un defecto
real en los scripts de auditoría.

## 1. El punto de partida: dos motores que no se pueden reconciliar

| Familia | Laboratorio (`bot_config.json`, OOS 12m) | Motor honesto, **misma ventana** |
|---|---:|---:|
| CCI + EMA 4H | PnL +1.281 R · Calmar 8,04 · 36/36 validadas | **PF 0,88** |
| Asian Range 1H | PnL +575 R · Calmar 2,71 · 35/37 validadas | **PF 0,72** |
| Donchian D1 | PnL +401 R · Calmar 4,72 | PF 1,60 |

No es un efecto de periodo: es la **misma ventana**, las mismas monedas y las mismas configs. Uno
de los dos motores está mal.

## 2. El bug: el TP se contabiliza como `tp_m` R en vez de `tp_m / sl_m` R

En `scripts/auditoria/optimize_cci_ema.py:157`:

```python
dist = sl_m * atr          # 1 R = la distancia al stop
sl_p = c - dist
tp_p = c + tp_m * atr      # el TP está a tp_m ATRs
...
elif h >= tp_p:
    pnl_r = tp_m - fee_r   # ❌ registra tp_m R
```

Si 1 R = `sl_m * atr` y el TP está a `tp_m * atr`, el beneficio real en R es **`tp_m / sl_m`**, no
`tp_m`. Con `sl_m = 2.5` (29 de las 36 monedas de CCI) **cada trade ganador se contabilizó 2,5 veces
más grande de lo que fue**. Las pérdidas sí se registran correctamente (−1,0 R), así que el error
solo infla un lado de la balanza — que es la forma más eficaz de convertir una estrategia plana en
una espectacular.

### Comprobación numérica

Corrigiendo de primer orden (`PF_real ≈ PF_lab / sl_m`, exacto cuando no hay salidas por timeout):

| Familia | PF lab (mediana) | PF corregido | PF motor honesto |
|---|---:|---:|---:|
| CCI | 2,56 | **1,04** | 0,88 |
| SQUEEZE | 3,26 | 1,09 | 0,77 |
| DONCHIAN | 2,10 | 1,00 | **1,47** |
| KELTNER | 3,65 | 1,24 | 1,94 |
| ASIAN | 1,42 | 1,42 *(sin bug)* | 0,70 |

En CCI, tras corregir, **20 de las 36 monedas caen por debajo de la puerta PF≥1,10** que supuestamente
habían superado. Y la correlación entre el PF corregido por moneda y el PF del motor honesto es
**−0,003**: el ranking por moneda del laboratorio no contiene información.

### Alcance del bug

Presente en **4 de los 5 optimizadores** y en sus `risk_analysis_*` correspondientes:

- `optimize_cci_ema.py:157,164`
- `optimize_donchian.py:146,153` · `risk_analysis_donchian.py:190,197`
- `optimize_keltner_validated.py:155,160` · `risk_analysis_keltner.py:155,164`
- `optimize_squeeze_validated.py:196,203` · `risk_analysis_squeeze.py:199,206`

**No** está en Asian Range: `optimize_asian_range.py:158` calcula `(abs(tp_p - entry_p) / dist)`,
que es la fórmula correcta. Tampoco afecta a las salidas por timeout de ningún motor (usan
`delta / dist`, correcto) ni a los stops (−1,0 R, correcto).

Consecuencia: **todas las métricas OOS publicadas en `bot_config.json`, los README de estrategia y
las tablas de los Pine Scripts "rich" de CCI, Donchian, Keltner y Squeeze están infladas** por un
factor ≈ `sl_m` en su componente de ganancias.

## 3. Asian Range: no hay bug, hay selección sobre la propia ventana OOS

El simulador de Asian está bien. Su problema es otro, y se ve en los datos brutos del grid
(`scratch/asian_optimized_results.csv`, 79.920 filas = 2.160 configs × 37 monedas):

| | CCI | ASIAN |
|---|---:|---:|
| Configs evaluadas por moneda | 3.888 | 2.160 |
| **% del grid que pasa la puerta OOS** | 42,9% | **1,0%** |
| PF OOS mediano de **todo** el grid | 1,67 *(inflado por el bug)* | **0,78** |
| PF OOS mediano de las **seleccionadas** | 2,08 | 1,61 |
| PF del motor honesto (histórico completo) | 0,96 | **0,77** |

Asian Range pierde dinero en el **99% de sus configuraciones** según el propio laboratorio. El PF
mediano de todo su grid (0,78) coincide casi exactamente con el del motor honesto (0,77) — los dos
motores están de acuerdo. Lo que la hizo parecer buena fue quedarse con el 0,6-1% de configs que
mejor salían **en la misma ventana de 12 meses que luego se usó para declararlas validadas**
(`optimize_cci_ema.py:325`:
`if sc > best_score_is and valid_oos:` — el OOS actúa de puerta de selección, no de validación).

Eso no es un out-of-sample: es escoger el ganador de 2.160 loterías y publicar su boleto.

## 4. TradingView tenía razón: el trailing del 3% es lo que mata a CCI

Segunda objeción del autor: *"he puesto las estrategias replicadas en TradingView y los datos
coincidían y eran positivos"*. Es correcto, y obliga a corregir la conclusión anterior.

Replicando las reglas del `.pine` (entrada al cierre de la barra de cruce, SL/TP fijos en múltiplos
de ATR, timeout, comisión 0,08%/lado, `qty` por riesgo del 1%) sobre el histórico completo:

| CCI + EMA 4H, 35 monedas | PF mediano | Monedas positivas | R total |
|---|---:|---:|---:|
| **Sin trailing** (lo que ejecuta el Pine en TradingView) | **1,28** | **34/35** | **+1.284 R** |
| **Con trailing 3%** (lo que ejecuta el bot) | 1,00 | 17/35 | −160 R |

Mismo código, mismos datos, mismas entradas: el número de trades por moneda coincide con el motor
honesto dentro de un 5% (ratio mediano n_honesto/n_TV = 0,95). **Lo único que cambia es la salida.**

El motivo está en `crypto_commands.py:568`: producción
sube el stop a `pico * (1 - 3%)` en cuanto la operación gana un 3%. El `.pine` **no implementa ese
trailing** — sale por SL/TP fijos. En el motor honesto, el reparto de salidas de CCI es:

| Salida | % de trades | R medio |
|---|---:|---:|
| TRAIL_SL | **69,2%** | +0,328 |
| SL | 23,6% | −1,030 |
| TIMEOUT | 5,5% | −0,239 |
| TP | **1,7%** | +1,187 |

El trailing corta el 69% de las operaciones en +0,33 R y solo deja llegar al objetivo de +1,19 R al
1,7%, mientras las pérdidas siguen costando −1 R enteros. Una estrategia cuyo edge consiste en
alcanzar un TP de `tp_m/sl_m` ≈ 1,2 R no sobrevive a que le recorten los ganadores a un cuarto.

**No son dos medidas contradictorias del mismo sistema: son dos sistemas distintos.** TradingView
mide la estrategia; el motor honesto mide la estrategia *más la capa de ejecución del bot*. Los dos
estaban bien.

### El trailing no es malo — es que se aplica a todas por igual

| Familia | PF sin trailing | PF con trailing 3% | Efecto |
|---|---:|---:|---|
| CCI + EMA 4H | 1,28 | 1,00 | **destruye** |
| SQUEEZE H4 | ~1,09 *(lab corregido)* | 0,77 | **destruye** |
| DONCHIAN D1 | ~1,00 *(lab corregido)* | **1,47** | **mejora** |
| KELTNER H4 | ~1,24 *(lab corregido)* | **1,94** | **mejora** |
| ASIAN 1H | **0,78** *(grid propio, sin trailing)* | 0,77 | indiferente |

El patrón es coherente: el trailing del 3% ayuda a las estrategias lentas de tendencia (Donchian D1,
Keltner H4), donde protege recorridos largos, y arruina a las rápidas con objetivo fijo cercano
(CCI 4H, Squeeze H4), donde el ruido normal del activo salta el stop antes de llegar al TP.
`TRAIL_PCT = 3.0` es hoy una constante global de `crypto_commands.py`, no un parámetro por familia.

## 5. Respuesta a la objeción, corregida

- **CCI NO está rota.** Con sus reglas validadas (SL/TP fijos) da PF 1,28 y 34 de 35 monedas
  positivas. Lo que la hunde es el trailing global del 3%, no la estrategia. **Se retira la
  recomendación de apagarla**: lo correcto es desactivarle el trailing, no la familia.
- **Asian Range sí sigue descartada,** y por un motivo independiente del trailing: su propio grid de
  laboratorio —que no usa trailing— da PF mediano 0,78 en 2.160 configuraciones por moneda, idéntico
  al 0,77 del motor honesto. Los dos motores coinciden en que no funciona; solo el 1% de configs
  seleccionadas sobre la propia ventana OOS la hacían parecer buena.
- **El bug de escala en R sigue siendo real** y es independiente de todo esto: el laboratorio decía
  PF 2,56 para CCI donde la medición correcta sin trailing da 1,28. Sigue invalidando las métricas
  publicadas de CCI, Donchian, Keltner y Squeeze.
- **Squeeze queda en duda**, no descartada: ~1,09 sin trailing es marginal y merece su propia réplica
  antes de decidir.

## 6. Qué hacer (pendiente de decisión, nada ejecutado)

1. **Convertir `TRAIL_PCT` en parámetro por familia** en `crypto_commands.py`: activo para Donchian
   y Keltner, desactivado para CCI (y para Squeeze, a confirmar). Es el cambio con más impacto y el
   más barato.
2. **Re-correr el test en ciego y el grid de cartera** con CCI sin trailing: puede que vuelva a la
   cartera con Kelly > 0, lo que cambiaría la recomendación de `GRID_CONFIG_OPERATIVA_2026_08.md`.
3. **Arreglar el bug de escala en R** (`pnl_r = tp_m / sl_m - fee_r`) y re-ejecutar las 4
   optimizaciones afectadas.
4. **Añadir el trailing al generador de Pine Scripts**, o dejar constancia en su cabecera de que el
   `.pine` no reproduce la ejecución del bot — hoy un backtest en TradingView valida un sistema que
   no es el que opera.
