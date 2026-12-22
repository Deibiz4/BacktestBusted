# Batería en velas de 1 hora (octubre 2026)

Todas las estrategias del catálogo que tiene sentido operar en **1 hora**, probadas con el método honesto. En agosto la mayoría se probó moneda a moneda (el método antiguo, que se engañaba), y muchas solo en 4 h o en diario. Aquí se usa la **versión canónica** de cada una, la de manual, con reglas fijadas **antes** de ver ningún resultado. Si una regla se queda corta o es ambigua, no se reajusta después de mirar el test.

## Método

- El mismo de `estrategias/BATERIA_PENDIENTES_2026_10.md`, con el motor común de `scripts/auditoria/bateria/motor.py`.
- **Datos:** 32 monedas de la watchlist en Hyperliquid, velas de 1 h de Binance (`scratch/data_1h`, desde 2020 hasta ~25-ago-2026).
- **Tramos:** entrenamiento < 2024-10-02 ≤ validación < 2025-10-02 ≤ test.
- **Parámetros:** comunes a todas las monedas, elegidos solo con entrenamiento en una rejilla pequeña.
- **Cartera:** 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- **Control:** las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- **Listón:**
  1. positiva en validación y test;
  2. gana al azar en ≥ 16 de 20 sorteos en los dos tramos;
  3. ≥ 70 % de la rejilla positiva en test.
  Si pasa, 2-3 meses en papel.
- **Salida común** salvo que se diga otra cosa: stop a SL × ATR14, objetivo a TP × ATR14, tope de 48 velas. Rejilla común: (SL, TP) ∈ {(1,5; 3), (2; 4), (2; 6)}.

## Listado

| # | Familia | Origen (agosto) | Reglas canónicas (largo; el corto es simétrico salvo que se diga) | Variantes de la rejilla |
|---|---|---|---|---|
| 1 | ADX + DI | `adx_di_trend_filter_h1` | DI+ cruza por encima de DI− con ADX(14) > a | a ∈ {20; 25} |
| 2 | Cruce de EMAs | `ema_crossover_clasico_h4` | EMA20 cruza por encima de EMA50 con cierre > EMA200 | — |
| 3 | EMA stack | `ema_stack_trend_h4` | Primera vela con EMA8 > EMA21 > EMA55 > EMA200 | — |
| 4 | Cruce de HMA | `hma_crossover_h4` | HMA(16) cruza por encima de HMA(48) | — |
| 5 | Supertrend | `supertrend_adaptativo_h4` | Supertrend(10, m) pasa a alcista | m ∈ {2; 3} |
| 6 | Ichimoku | `ichimoku_trend_h4` | Tenkan cruza por encima de Kijun con cierre sobre la nube | — |
| 7 | Filtro de Kalman | `kalman_filter_trend_h1` | La pendiente del filtro de Kalman (nivel + tendencia) pasa a positiva | — |
| 8 | MACD histograma | `macd_histograma_h1` | Histograma MACD(12,26,9) cruza 0 al alza con cierre > EMA200 | — |
| 9 | ROC multiperiodo | `roc_multi_periodo_h1` | ROC de 3, 8 y 24 velas positivos a la vez por primera vez | — |
| 10 | Chandelier | `chandelier_exit_h4` | Ruptura del máximo de 22 velas; salida con stop que sigue al máximo − 3 ATR (sin objetivo) | — |
| 11 | Squeeze Momentum | `squeeze_momentum_h4` | Las Bollinger(20,2) salen del Keltner(20,1,5) con momentum (cierre − cierre de hace 12) > 0 | — |
| 12 | Ruptura de volatilidad ATR | `atr_volatility_breakout_h1` | Cierre > cierre anterior + k × ATR | k ∈ {1,5; 2} |
| 13 | Renko | `renko_breakout_h1` | Ladrillos de 1 ATR(14) diario; 2 ladrillos alcistas seguidos tras uno bajista | — |
| 14 | Sistema de confluencia | `confluence_trend_system_h4` | Cierre > EMA200, ADX > 20 y MACD cruza su señal al alza | — |
| 15 | Triple pantalla de Elder | `elder_triple_screen_h4` | EMA65 subiendo (marco ×5) y estocástico(14) cruza 20 al alza | — |
| 16 | Ruptura de sesión | `asian_range_breakout_1h`, `london_orb_h1`, `london_session_breakout_h1`, `orb_intraday_h1` | Rango de la sesión de referencia; largo en la primera ruptura del máximo dentro de las 8 h siguientes; stop en el otro extremo; objetivo 2 R; cierre a las 23:00 UTC | sesión ∈ {Asia 00-08 UTC; primera hora 00-01; Londres 07-08} |
| 17 | Camarilla | `cpr_camarilla_h1` | Niveles Camarilla del día anterior: ruptura de H4 (largo) o de L4 (corto) | — |
| 18 | ICT Power of 3 (AMD) | `ict_power_of_3_amd_h1` | Entre 07 y 12 UTC el precio barre el mínimo del rango asiático y cierra dentro → largo; objetivo el máximo asiático; stop bajo el barrido | — |
| 19 | Reversión al POC | `volume_profile_poc_h1` | Perfil de volumen del día anterior (24 h). Cierre a más de k ATR del POC → posición hacia el POC; objetivo el POC | k ∈ {2; 3} |
| 20 | Reversión al VWAP | `vwap_reversion_h1`, `vwap_stdev_h1` | VWAP diario desde las 00 UTC. Cierre a < −z desviaciones → largo; objetivo el VWAP | z ∈ {2; 2,5} |
| 21 | Bollinger reversión | `bollinger_mean_reversion_h1` | Cierre < Bollinger inferior (20,2) con RSI(14) < 30; sale en la media | — |
| 22 | Z-score | `zscore_mean_reversion_h1` | z (cierre frente a SMA50, 50 velas) < −z0; sale con z > 0 | z0 ∈ {2; 2,5} |
| 23 | Stoch RSI | `stoch_rsi_ob_os_h1` | %K de Stoch RSI(14,14,3) cruza 20 al alza con cierre > EMA200 | — |
| 24 | Divergencia RSI | `rsi_divergence_h4`, `rsi_extremos_divergencia_h4` | Mínimo de giro más bajo que el anterior (5-40 velas) con RSI más alto, y RSI < u | u ∈ {40; 30} |
| 25 | KDJ + RSI | `kdj_rsi_combo_h4` | J < 0 y RSI(14) < 30 → largo | — |
| 26 | Canal de regresión | `linreg_channel_reversion_h4` | Cierre bajo la regresión lineal de 100 velas − 2σ; sale en la línea | — |
| 27 | Patrones de velas | `price_action_patterns_h4` | Envolvente alcista o pin bar en el mínimo de 20 velas, con cierre > EMA200 | — |
| 28 | Patrón 1-2-3 / Ross Hook | `123_pattern_ross_hook_h1` | Mínimo de giro (1), máximo (2), mínimo más alto (3); largo al romper (2); stop bajo (3) | — |
| 29 | BOS + Fibonacci / OTE | `bos_fibonacci_h4`, `ict_ote_fib_h4` | Ruptura del último máximo de giro (BOS); largo cuando el precio retrocede a la zona 0,62-0,79 del impulso; stop bajo su origen | zona ∈ {0,5-0,618; 0,62-0,79} |
| 30 | Onda 3 de Elliott | `elliott_wave_3_h4` | Impulso (onda 1), retroceso de 50-78 % (onda 2) y largo al superar el techo de la onda 1 | — |
| 31 | Fair Value Gap | `smc_fvg_h1`, `smc_fvg_bos_h1` | Hueco alcista (mínimo[i] > máximo[i−2]); largo cuando el precio vuelve al hueco; stop bajo el hueco | con / sin BOS en el impulso |
| 32 | Order Blocks | `smc_order_blocks_bos_h1`, `smc_order_blocks_liquidez_h1`, `multitf_bias_smc_h4` | Última vela bajista antes de un BOS alcista; largo al volver a ella; stop bajo ella | sin filtro / con EMA200 diaria |
| 33 | Order Blocks + oscilador | `cci125_smc_order_blocks_h1`, `macd_smc_order_blocks_h1` | Como el 32, solo con CCI(125) > 0 o con MACD > 0 | CCI / MACD |
| 34 | CCI(125) + volumen | `cci125_volume_surge_h1` | CCI(125) cruza 0 al alza con volumen > 2 × media de 20 | — |
| 35 | Oferta y demanda | `supply_demand_zones_h4` | Base de 1-3 velas pequeñas seguida de una vela de > 2 ATR; largo al volver a la base; stop bajo la base | — |
| 36 | Wyckoff spring / UTAD | `wyckoff_spring_utad_h4`, `wyckoff_accum_dist_h4` | Barre el mínimo de 100 velas y cierra dentro del rango con volumen > 1,5 × media → largo (UTAD: corto) | — |
| 37 | Patrón AB=CD | `harmonic_patterns_h4` | Zigzag de 3 tramos con CD ≈ AB (±15 %) y C en el 0,618-0,786 de AB; entrada en D | — |
| 38 | Régimen de Hurst | `hurst_exponent_regime_h4` | Hurst (R/S, 100 velas) > 0,55: ruptura de 20 velas; < 0,45: reversión con Bollinger | — |
| 39 | Régimen Choppiness | `choppiness_index_regime_h1` | CHOP(14) < 38: ruptura de 20 velas; > 61: reversión con Bollinger | — |
| 40 | Batería del 5-oct en 1 h | RSI(2), Turtle Soup, NR7, Anchored VWAP, Fisher, Sinewave, MAMA, Donchian + ADX, variance ratio | Mismas reglas que en `BATERIA_PENDIENTES_2026_10.md`, en velas de 1 h | las mismas |

Fuera de este listado, por no aplicar a 1 h o a cripto, por falta de datos o por estar ya descartadas con el método honesto en todas sus versiones:
- forex y oro: `eurusd_*`, `gbpusd_*`, `usdchf_*`, `usdjpy_*`, `forex_*`, `xauusd_*`;
- datos externos: COT, opciones, Fear & Greed, dominancias, índice de altseason;
- carry y funding: carry, cash & carry, funding;
- interés abierto antiguo, flujo de órdenes y CVD (esperan a los datos del grabador);
- rotaciones diarias y pares (ya probados);
- plantillas del minero y calendario;
- grid y ML de cartera.

## Resultados (6-oct-2026)

**Pasan el listón formal en 1 h: Donchian 55 + ADX y Renko**, pero ninguna se lleva a papel. Por años son irregulares:
- Donchian + ADX pierde en 2022-23, y su correlación semanal con Keltner 1 h es +0,62 con menos ventaja por operación;
- Renko pierde 2020-23 y vive de 2024 (+150 R).

Son versiones peores de Keltner 1 h, que ya está en papel.

**Repetidas en 4 h** las que eran de 4 h y estaban en el bot antiguo: **Ichimoku 4 h pasa y se lleva a papel**.
- Configuración: Tenkan/Kijun + nube, SL 2 / TP 4, 32 monedas, cupo 4.
- Resultados: val +44,5 R, test +73,9 R, 20/20 en los dos, rejilla 100 %.
- Gana 8 de 10 años, con +0,14 R por operación; correlación +0,36 con Keltner 4 h y +0,50 con CCI MULTI.

Casi aprobadas pero frágiles: BOS + Fibonacci en zona OTE (la otra zona pierde) y ruptura ATR (40 % de la rejilla).

**Lección:** el listón no exigía regularidad por años. Se propone una 5.ª condición: positiva en al menos la mitad de los años de entrenamiento.

| Marco | Familia | Elegida | Validación | Test | Rejilla + test | Veredicto |
|---|---|---|---|---|---|---|
| 1H | abcd | SL2.0/TP6.0 | +40 R (19/20) | -85 R (5/20) | 0 % | 🔴 |
| 1H | adx_di | a=20 SL2.0/TP4.0 | -75 R (7/20) | -100 R (8/20) | 0 % | 🔴 |
| 1H | amd | 1H | -431 R (0/20) | -257 R (10/20) | 0 % | 🔴 |
| 1H | atr_breakout | k=2.0 SL2.0/TP6.0 | +97 R (20/20) | +47 R (20/20) | 40 % | 🔴 |
| 1H | avwap | K=20 ambos=False | -98 R (20/20) | -232 R (4/20) | 0 % | 🔴 |
| 1H | bollinger | SL2.5 | -198 R (0/20) | -167 R (0/20) | 0 % | 🔴 |
| 1H | bos_fib | zona=(0.62, 0.79) | +64 R (20/20) | +152 R (20/20) | 0 % | 🔴 |
| 1H | camarilla | SL2.0/TP6.0 | +54 R (17/20) | -24 R (17/20) | 0 % | 🔴 |
| 1H | cci125_vol | SL2.0/TP6.0 | +94 R (20/20) | -1 R (19/20) | 0 % | 🔴 |
| 1H | chandelier | SL1.5 | +136 R (20/20) | -52 R (19/20) | 0 % | 🔴 |
| 1H | chop | SL2.0/TP4.0 | +42 R (20/20) | -56 R (9/20) | 0 % | 🔴 |
| 1H | confluencia | SL2.0/TP6.0 | -3 R (19/20) | -106 R (1/20) | 0 % | 🔴 |
| 1H | div_rsi | u=40 SL2.0/TP4.0 | -56 R (12/20) | -53 R (18/20) | 0 % | 🔴 |
| 1H | donchian_adx | a=30 | +132 R (20/20) | +70 R (19/20) | 100 % | ✅ |
| 1H | elder | SL2.0/TP6.0 | -172 R (0/20) | -87 R (2/20) | 0 % | 🔴 |
| 1H | elliott | R=3.0 | -62 R (9/20) | +30 R (19/20) | 100 % | 🔴 |
| 1H | ema_cruce | SL2.0/TP6.0 | +38 R (20/20) | +12 R (20/20) | 0 % | 🔴 |
| 1H | ema_stack | SL2.0/TP6.0 | +87 R (20/20) | -24 R (15/20) | 0 % | 🔴 |
| 1H | fisher | z=2.0 n=20 | -117 R (10/20) | -53 R (15/20) | 0 % | 🔴 |
| 1H | fvg | bos=True | -393 R (20/20) | -525 R (20/20) | 0 % | 🔴 |
| 1H | hma | SL2.0/TP4.0 | -74 R (7/20) | -72 R (15/20) | 0 % | 🔴 |
| 1H | hurst | SL2.0/TP6.0 | -48 R (9/20) | -90 R (2/20) | 0 % | 🔴 |
| 1H | ichimoku | SL2.0/TP6.0 | +36 R (18/20) | -28 R (13/20) | 0 % | 🔴 |
| 1H | kalman | SL2.0/TP4.0 | -63 R (10/20) | -78 R (13/20) | 0 % | 🔴 |
| 1H | kdj | SL2.0/TP4.0 | -117 R (1/20) | -78 R (12/20) | 0 % | 🔴 |
| 1H | linreg | SL2.5 | -256 R (0/20) | -189 R (0/20) | 0 % | 🔴 |
| 1H | macd_hist | SL2.0/TP6.0 | -63 R (4/20) | -69 R (9/20) | 0 % | 🔴 |
| 1H | mama | rapido=0.3 | +42 R (16/20) | +23 R (14/20) | 0 % | 🔴 |
| 1H | nr7 | K=10 filtro=False | -539 R (19/20) | -1134 R (6/20) | 0 % | 🔴 |
| 1H | oferta_demanda | 1H | -38 R (13/20) | -82 R (13/20) | 0 % | 🔴 |
| 1H | order_blocks | filtro=ema_diaria | -194 R (20/20) | -139 R (20/20) | 0 % | 🔴 |
| 1H | order_blocks_osc | filtro=cci | -296 R (19/20) | -251 R (20/20) | 0 % | 🔴 |
| 1H | p123 | R=3.0 | -71 R (3/20) | -7 R (19/20) | 0 % | 🔴 |
| 1H | poc | k=3 SL2.5 | -221 R (0/20) | -176 R (0/20) | 0 % | 🔴 |
| 1H | renko | SL1.5/TP3.0 | +81 R (20/20) | +4 R (20/20) | 100 % | ✅ |
| 1H | roc_multi | SL2.0/TP4.0 | -19 R (14/20) | -97 R (13/20) | 0 % | 🔴 |
| 1H | rsi2 | u=5 ambos=False | -21 R (19/20) | -29 R (20/20) | 0 % | 🔴 |
| 1H | sesion | sesion=asia | +3 R (18/20) | -116 R (1/20) | 0 % | 🔴 |
| 1H | sinewave | duracion=40 | -187 R (5/20) | -137 R (14/20) | 0 % | 🔴 |
| 1H | squeeze | SL2.0/TP6.0 | -130 R (1/20) | +43 R (20/20) | 50 % | 🔴 |
| 1H | stochrsi | SL2.0/TP6.0 | -60 R (1/20) | -38 R (15/20) | 0 % | 🔴 |
| 1H | supertrend | m=2 SL2.0/TP6.0 | -29 R (7/20) | +24 R (20/20) | 0 % | 🔴 |
| 1H | turtle_soup | L=55 K=5 | -839 R (0/20) | -585 R (12/20) | 0 % | 🔴 |
| 1H | velas | SL2.0/TP6.0 | -185 R (0/20) | -31 R (11/20) | 0 % | 🔴 |
| 1H | vwap | z=2.5 SL2.5 | -66 R (20/20) | -116 R (4/20) | 0 % | 🔴 |
| 1H | wyckoff | R=3.0 | -477 R (0/20) | -236 R (15/20) | 0 % | 🔴 |
| 1H | zscore | z0=2.5 SL2.5 | -174 R (0/20) | -157 R (0/20) | 0 % | 🔴 |
| 4H | bos_fib | zona=(0.62, 0.79) | -11 R (15/20) | +76 R (20/20) | 0 % | 🔴 |
| 4H | camarilla | SL2.0/TP6.0 | +4 R (14/20) | +35 R (16/20) | 100 % | 🔴 |
| 4H | ichimoku | SL2.0/TP4.0 | +45 R (20/20) | +74 R (20/20) | 100 % | ✅ |
| 4H | order_blocks | filtro=ema_diaria | -68 R (12/20) | +61 R (20/20) | 100 % | 🔴 |
| 4H | squeeze | SL2.0/TP6.0 | -6 R (14/20) | -22 R (0/20) | 50 % | 🔴 |
| 4H | supertrend | m=2 SL2.0/TP6.0 | -9 R (14/20) | +41 R (19/20) | 40 % | 🔴 |
