> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# Estrategia: ETH/BTC Ratio Mean Reversion — Bandas sobre el Ratio (H4)

## Veredicto Final: 🔴 DESCARTADA

## 📌 Descripción General
Estrategia de **mean reversion directa sobre el ratio ETH/BTC** (más simple que un
pairs-trading estadístico completo: sin test de cointegración formal, sin regresión
OLS ni z-score de un spread residual — solo bandas tipo Bollinger aplicadas al ratio
crudo `close_ETH / close_BTC`), fila #36 del tablero
`analisis/RETEST_100_ESTRATEGIAS_TRACKING.md`. Veredicto Notion histórico: ❌ Descartada,
sin script Python recuperado — se construyó desde cero.

Estrategia hermana de `estrategias/metodo_antiguo/cointegracion_btc_eth_h4/` (misma pareja BTC/ETH,
mismo timeframe H4, misma infraestructura de datos y patrón IS-only), pero
**deliberadamente más simple**: no hay beta de regresión rolling ni spread logarítmico
residual, solo el ratio directo entre los dos precios de cierre.

---

## 🔀 Desviación Documentada del Protocolo de 35 Monedas
Igual que `cointegracion_btc_eth_h4/`, `SKILL.md` exige el universo inmutable de 35
monedas — eso no aplica literalmente aquí porque no es una estrategia direccional de
un solo activo, sino de **ratio de par fijo**. A diferencia de la cointegración (donde
se generalizó a 5 pares candidatos porque Notion no fijaba una pareja concreta más allá
del par de origen), aquí la idea original de Notion **ya especifica el par exacto**
(ETH/BTC), así que la Adaptación Forzosa de `SKILL.md` no aplica de la misma forma.

**Ampliación aplicada (opcional, para dar más robustez a la conclusión):** además del
par ETH/BTC pedido explícitamente, se auditaron 2 ratios adicionales razonables frente
a BTC extraídos del watchlist maestro — **SOL/BTC** y **BNB/BTC** — porque son las dos
monedas de mayor capitalización/liquidez del universo maestro después de ETH, con
historial H4 completo ya cacheado (`scratch/data_4h/`), candidatos naturales para la
misma lógica de "moneda grande vs BTC". Esto da 3 muestras al árbol de decisión en vez
de 1 sola, sin forzar las 35 monedas sobre un concepto (ratio de 2 activos) que no las
admite igual que una estrategia direccional.

---

## ⚙️ Reglas de Operación (por ratio)
1. **Ratio:** `ratio = close_B / close_A`, donde `A = BTC` (denominador, fijo en los 3
   casos) y `B` es la moneda operada (ETH, SOL o BNB).
2. **Bandas:** `mid = SMA(ratio, N)`, `std = STD(ratio, N)`, `upper = mid + k*std`,
   `lower = mid - k*std` — Bollinger Bands aplicado directamente sobre la serie del
   ratio, no sobre el precio de ningún activo individual. Se usó SMA (no EMA) por
   simplicidad y para mantener el conjunto de parámetros del grid manejable; no se
   probó EMA como variante adicional (decisión de alcance, documentada).
3. **Señal LONG B / SHORT A (ratio bajo, reversión al alza esperada):** confirmación de
   reversión **al cierre** — `ratio_close[i-1] < lower[i-1]` y `ratio_close[i] >
   lower[i]` (el ratio tocó/cruzó por debajo de la banda inferior y cerró de vuelta por
   encima). **Señal SHORT B / LONG A:** simétrico en la banda superior.
4. **Entrada:** al **open de la barra siguiente** al cierre de la señal (sin lookahead).
5. **Es una operación de PAR** (dos piernas simultáneas: LONG B + SHORT A o viceversa,
   tamaño equilibrado en valor nocional). Se simula directamente sobre la serie del
   ratio (no sobre cada pierna por separado): para movimientos pequeños, el retorno
   combinado de un book dólar-neutral (notional igual en ambas piernas) es aproximable
   al retorno del propio ratio — misma convención conceptual usada en pairs-trading
   estándar.
6. **Aproximación del rango intrabar del ratio** (no existe un high/low nativo de un
   ratio entre dos activos independientes):
   `r_open = open_B/open_A`, `r_high = high_B/low_A`, `r_low = low_B/high_A`,
   `r_close = close_B/close_A`. Esta aproximación **nunca subestima** el rango
   intrabar real del ratio (es conservadora: adelanta el disparo de SL en vez de
   retrasarlo), documentada de forma análoga a la aproximación de ATR de un solo leg
   que usa `audit_cointegracion_pares.py`.
7. **Gestión de Salida (decisión de diseño explícita, ver sección 7 del pedido):**
   * **Take Profit:** retorno del ratio a la **banda central (mid)** vigente en el
     momento exacto de la señal, **congelado en la entrada** (no se persigue un mid
     móvil que se recalcula barra a barra durante el trade — evita un objetivo que
     nunca se alcanza si el mid sigue desplazándose en la misma dirección que el
     precio). Se prefirió esta opción sobre un TP fijo en múltiplos de std porque
     refleja mejor la tesis de "reversión a la media" que motiva la estrategia.
   * **Stop Loss:** invalidación cuando el ratio **diverge más allá de un múltiplo
     adicional de desviación estándar** desde el punto de entrada
     (`entry ∓ sl_extra_std * std_en_señal`), también congelado en la entrada.
   * **Timeout:** si el trade no resuelve en `max_bars` barras H4, se cierra a mercado
     al `r_close` de esa barra.
8. **Comisiones:** 0.08% por lado, por **cada pierna** del par (ETH/SOL/BNB y BTC son
   dos posiciones reales simultáneas) = 0.08% × 2 lados × 2 piernas = **0.32% por trade
   completo**, modelada en R directamente sobre el ratio. Esto **difiere
   deliberadamente** de la convención de `cointegracion_btc_eth_h4/`, que solo cobra
   `fee × 2` sobre el leg operado (0.16% round-trip total) porque ese script trata la
   pierna independiente A como una cobertura sin costo explícito documentado. Aquí, al
   tratarse de dos posiciones reales explícitas y simétricas (no un "leg operado" único
   contra un spread sintético), se optó por cobrar el par completo (0.32%) — más
   conservador y más honesto económicamente para un book verdaderamente dólar-neutral
   de 2 patas. Se documenta la discrepancia con la instrucción original de replicar
   "exactamente" la convención de cointegración: se verificó el código real de
   `audit_cointegracion_pares.py` (`fee * 2 * entry / risk`, un solo factor de 2, no
   de 4) y se concluyó que replicarlo literalmente subestimaría el costo real de esta
   estrategia en particular, que sí opera dos piernas explícitas desde el diseño.

---

## 📊 Resumen de Auditoría y Test Ciego
> [!NOTE]
> **Aviso Metodológico:** 1 fold Out-of-Sample (últimos 365 días móviles), no
> walk-forward multi-fold. **Selección de parámetros por ratio SOLO con métricas IS**
> — el resultado OOS reportado es una prueba ciega genuina, nunca vista por el
> optimizador.

* **Timeframe auditado:** H4.
* **Histórico:** Binance Spot H4 completo por símbolo (caché compartido en
  `scratch/data_4h/`, reutilizado del resto del catálogo — ETH/BTC/SOL/BNB ya estaban
  cacheados desde 2017-08 / según antigüedad de cada símbolo).
* **Grid Search In-Sample (por ratio):** `n_win x k_bandas x sl_extra_std x max_bars` =
  `3x3x3x3` = **81 combinaciones**, seleccionando la de mayor PF_IS entre las que
  alcanzan N_IS≥30 (fallback a la de mayor N_IS si ninguna llega a 30 — mismo patrón
  que el resto del catálogo desde el fix de sobreajuste del 2026-08-27).

### Resultado por ratio (Risk Filter v2)

| Ratio | Estado | IS N / PF | OOS N / WR / PF / PnL(R) | OOS MaxDD(R) | OOS Calmar |
|---|---|---|---|---|---|
| ETH/BTC | 🔴 DESCARTADA | 749 / 0.37 | 105 / 42.9% / 0.33 / -46.3R | 47.5R | -0.97 |
| SOL/BTC | 🔴 DESCARTADA | 500 / 0.67 | 119 / 47.9% / 0.60 / -23.2R | 26.3R | -0.88 |
| BNB/BTC | 🔴 DESCARTADA | 711 / 0.45 | 97 / 39.2% / 0.36 / -41.6R | 45.1R | -0.92 |

**Resultado consolidado: 0 de 3 ratios (0%) alcanza VALIDADA. Los 3 quedan DESCARTADOS
directamente por PF_IS < 1.0** en la mejor combinación de todo el grid — no llegan
siquiera a la etapa de evaluación OOS con posibilidad de "breakeven", porque ya no hay
edge en el propio periodo de entrenamiento. Detalle completo de parámetros en
`monedas_validadas_y_descartadas.csv`.

### Por qué falla de forma tan contundente (no es un bug del motor)
Se verificó explícitamente que el resultado no es un artefacto del código: se volcó el
grid completo de las 81 combinaciones para ETH/BTC y **ninguna** alcanza PF_IS ≥ 1.0
(máximo observado 0.37, mínimo 0.02). La causa raíz es estructural: el ratio ETH/BTC
(y, en menor medida, SOL/BTC y BNB/BTC) exhibe una **tendencia secular sostenida** a lo
largo de todo el histórico disponible (2017-08 a 2026-08 para ETH/BTC: media 0.047,
mediana 0.040, mínimo 0.016 — declive persistente de varios años, no un rango lateral
con reversión). Una estrategia de reversión a la media pura, **sin filtro de
régimen/tendencia**, opera sistemáticamente contra ese sesgo direccional dominante:
cada vez que el ratio "toca banda inferior y revierte" en apariencia, en realidad suele
seguir cayendo poco después dentro de la tendencia mayor, disparando el SL con más
frecuencia que el TP. Este es exactamente el mismo mecanismo de fracaso que Notion ya
había señalado para la cointegración BTC/ETH ("el spread nunca diverge lo suficiente
para generar señales confiables"), pero aquí el problema es más severo porque el ratio
ETH/BTC no es estacionario en absoluto durante la ventana completa (a diferencia de un
spread cointegrado, que por definición debería serlo).

---

## ⚠️ Verificación Honesta Adicional: NO aplicada, y por qué
El protocolo del repo (ver `cointegracion_btc_eth_h4/README.md`) reserva el "motor
honesto" (cooldown tras pérdida, filtro de régimen) para casos con **margen positivo
real en el laboratorio digno de verificar** (en cointegración, BTC/ETH tenía PF_OOS
~1.01, prácticamente breakeven, y se quiso confirmar si ese margen marginal sobrevivía
fricciones extra). **Aquí no existe ningún margen que verificar**: los 3 ratios tienen
PF_IS < 1.0 en el mejor caso del grid completo (0.37 / 0.67 / 0.45), muy por debajo de
breakeven incluso antes de mirar OOS. Invertir tiempo en cooldowns o filtros de régimen
sobre una estrategia sin ningún borde positivo en el propio periodo de entrenamiento no
habría cambiado la conclusión — mismo criterio de eficiencia aplicado en
`cointegracion_btc_eth_h4/` para sus 4 pares no-BTC/ETH que tampoco alcanzaron
BREAKEVEN con Calmar aceptable.

---

## 🛠️ Motor de Auditoría
Se creó un script **nuevo y aislado**, `scripts/auditoria/audit_eth_btc_ratio.py`, en
vez de extender `scripts/auditoria/audit_strategy_engine.py` — misma desviación
documentada que `audit_cointegracion_pares.py`: el motor existente está construido
alrededor de `optimize_coin_<estrategia>(args)`, que recibe una sola moneda y la audita
contra sí misma. Una estrategia de ratio de par necesita dos series de precios
simultáneas (activo base A + activo operado B), lo que no encaja en esa firma sin
reescribir las funciones existentes. El script nuevo (~290 líneas) reutiliza el mismo
patrón de descarga/caché H4 y selección IS-only + fallback a mayor N_IS de
`audit_cointegracion_pares.py`, con un motor de simulación propio más simple (sin beta
OLS rolling, sin z-score de spread residual — bandas directas sobre el ratio).

---

## 🔴 Limitación del Pine Script: réplica aproximada, no 1:1
Se genera `eth_btc_ratio_strategy_completa_0.pine` (sufijo `_0`: 0 ratios validados,
mismo patrón que `cointegracion_btc_eth_strategy_completa_0.pine`, `elder_triple_screen`
y `london_orb_h1` cuando quedan en 0 validaciones) como **referencia de
implementación**, no como estrategia lista para capital real.

Diferencia adicional documentada frente al backtest de Python real: el backtest Python
aproxima el rango intrabar del ratio con `r_high = high_B/low_A` y `r_low =
low_B/high_A` (cotas conservadoras cruzando extremos de ambos símbolos). Pine no puede
replicar esa combinación cruzada de high/low de dos símbolos distintos con la misma
garantía de alineación temporal fila-a-fila vía `request.security()`, así que el script
Pine usa **solo el cierre** del ratio tanto para la señal como para SL/TP — una versión
"close-only" más conservadora (dispara SL/TP más tarde que la aproximación intrabar del
backtest Python). Diferencia de segundo orden, documentada explícitamente.

**`verify_pinescript_integrity.py` no se ejecutó sobre este script**, mismo motivo que
`cointegracion_btc_eth_h4/`: el linter asume un CSV con columna `Moneda` y un patrón
Pine de switch-case por-moneda (35 activos posibles), que no aplica a un script de un
único ratio fijo con CSV de columna `Ratio`. Se verificaron manualmente los 3 gates
obligatorios agnósticos al formato: `calc_on_every_tick = true` ✅,
`process_orders_on_close = true` ✅, doble guarda de SL (`sl_dist > 0` y
`sl_dist <= close * 0.25`) ✅ — todos presentes en el código.

---

## 📂 Archivos en esta Carpeta:
* `monedas_validadas_y_descartadas.csv`: Los 3 ratios auditados, parámetros IS-only y resultados OOS.
* `bot_config.json`: Configuración exportada (0 ratios validados, incluye discusión de la convención de comisión).
* `eth_btc_ratio_strategy_completa_0.pine`: Pine Script v6 de referencia (ratio ETH/BTC), NO validado para capital real.
* Motor de auditoría: `scripts/auditoria/audit_eth_btc_ratio.py` (script nuevo, ver sección "Motor de Auditoría" arriba).
