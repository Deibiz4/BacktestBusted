# Índice de estrategias

Cada carpeta tiene su ficha (`README.md`), los parámetros y resultados (`bot_config.json`) y el detalle por moneda en CSV.
R = lo que se arriesga en una operación. «Gana al azar» = en cuántos de 20 sorteos mejora a las mismas señales puestas en momentos al azar.
El listón completo está en [docs/METODO.md](../docs/METODO.md).

**Pasar el listón no significa que gane dinero.** De 139 fichas pasan 4, y con tantas pruebas alguna pasa por suerte.

Reparos de las que pasan:
- **Donchian 55 + ADX (1H)** y **Renko (1H)**: ganan en el conjunto, pero pierden en varios años de entrenamiento.
- **LRL Map (4H, solo BTC)**: pierde en entrenamiento con sus 8 variantes y solo tiene 17 operaciones en el test.
- **Ichimoku (4H)**: la más regular, gana en 8 de 10 años. La misma regla en 1 h no pasa.

## Pruebas con el método nuevo

### Batería 1 h (cripto)

| Estrategia | Marco | Ops. test | Validación (gana al azar) | Test (gana al azar) | Rejilla + en test | Listón |
|---|---|---|---|---|---|---|
| [Patrón AB=CD (1H)](bateria_1h/abcd/) | 1H | 750 | +40 R (19/20) | -85 R (5/20) | 0 % | 🔴 |
| [ADX + DI (1H)](bateria_1h/adx_di/) | 1H | 1315 | -75 R (7/20) | -100 R (8/20) | 0 % | 🔴 |
| [ICT Power of 3 — AMD (1H)](bateria_1h/amd/) | 1H | 1926 | -431 R (0/20) | -257 R (10/20) | 0 % | 🔴 |
| [Ruptura de volatilidad ATR (1H)](bateria_1h/atr_breakout/) | 1H | 1043 | +97 R (20/20) | +47 R (20/20) | 40 % | 🔴 |
| [Anchored VWAP desde un giro (1H)](bateria_1h/avwap/) | 1H | 1727 | -98 R (20/20) | -232 R (4/20) | 0 % | 🔴 |
| [Bollinger reversión + RSI (1H)](bateria_1h/bollinger/) | 1H | 1914 | -198 R (0/20) | -167 R (0/20) | 0 % | 🔴 |
| [BOS + Fibonacci / OTE (1H)](bateria_1h/bos_fib/) | 1H | 2588 | +64 R (20/20) | +152 R (20/20) | 0 % | 🔴 |
| [Camarilla H4/L4 (1H)](bateria_1h/camarilla/) | 1H | 1338 | +54 R (17/20) | -24 R (17/20) | 0 % | 🔴 |
| [CCI(125) + volumen (1H)](bateria_1h/cci125_vol/) | 1H | 866 | +94 R (20/20) | -1 R (19/20) | 0 % | 🔴 |
| [Chandelier exit (1H)](bateria_1h/chandelier/) | 1H | 1628 | +136 R (20/20) | -52 R (19/20) | 0 % | 🔴 |
| [Régimen Choppiness (1H)](bateria_1h/chop/) | 1H | 1303 | +42 R (20/20) | -56 R (9/20) | 0 % | 🔴 |
| [Sistema de confluencia EMA200 + ADX + MACD (1H)](bateria_1h/confluencia/) | 1H | 1191 | -3 R (19/20) | -106 R (1/20) | 0 % | 🔴 |
| [Divergencia RSI (1H)](bateria_1h/div_rsi/) | 1H | 998 | -56 R (12/20) | -53 R (18/20) | 0 % | 🔴 |
| [Donchian 55 con filtro ADX (1H)](bateria_1h/donchian_adx/) | 1H | 629 | +132 R (20/20) | +70 R (19/20) | 100 % | ✅ |
| [Triple pantalla de Elder (1H)](bateria_1h/elder/) | 1H | 1041 | -172 R (0/20) | -87 R (2/20) | 0 % | 🔴 |
| [Onda 3 de Elliott (1H)](bateria_1h/elliott/) | 1H | 1082 | -62 R (9/20) | +30 R (19/20) | 100 % | 🔴 |
| [Cruce de EMAs 20/50 con filtro 200 (1H)](bateria_1h/ema_cruce/) | 1H | 1063 | +38 R (20/20) | +12 R (20/20) | 0 % | 🔴 |
| [EMA stack 8/21/55/200 (1H)](bateria_1h/ema_stack/) | 1H | 1231 | +87 R (20/20) | -24 R (15/20) | 0 % | 🔴 |
| [Fisher Transform — John Ehlers (1H)](bateria_1h/fisher/) | 1H | 2035 | -117 R (10/20) | -53 R (15/20) | 0 % | 🔴 |
| [Fair Value Gap (1H)](bateria_1h/fvg/) | 1H | 5185 | -393 R (20/20) | -525 R (20/20) | 0 % | 🔴 |
| [Cruce de HMA 16/48 (1H)](bateria_1h/hma/) | 1H | 1512 | -74 R (7/20) | -72 R (15/20) | 0 % | 🔴 |
| [Régimen de Hurst (1H)](bateria_1h/hurst/) | 1H | 1200 | -48 R (9/20) | -90 R (2/20) | 0 % | 🔴 |
| [Ichimoku (1H)](bateria_1h/ichimoku/) | 1H | 1154 | +36 R (18/20) | -28 R (13/20) | 0 % | 🔴 |
| [Filtro de Kalman (1H)](bateria_1h/kalman/) | 1H | 1555 | -63 R (10/20) | -78 R (13/20) | 0 % | 🔴 |
| [KDJ + RSI (1H)](bateria_1h/kdj/) | 1H | 1143 | -117 R (1/20) | -78 R (12/20) | 0 % | 🔴 |
| [Canal de regresión (1H)](bateria_1h/linreg/) | 1H | 1853 | -256 R (0/20) | -189 R (0/20) | 0 % | 🔴 |
| [MACD histograma (1H)](bateria_1h/macd_hist/) | 1H | 1228 | -63 R (4/20) | -69 R (9/20) | 0 % | 🔴 |
| [MAMA / FAMA — John Ehlers (1H)](bateria_1h/mama/) | 1H | 907 | +42 R (16/20) | +23 R (14/20) | 0 % | 🔴 |
| [NR7 — Toby Crabel (1H)](bateria_1h/nr7/) | 1H | 5686 | -539 R (19/20) | -1134 R (6/20) | 0 % | 🔴 |
| [Zonas de oferta y demanda (1H)](bateria_1h/oferta_demanda/) | 1H | 318 | -38 R (13/20) | -82 R (13/20) | 0 % | 🔴 |
| [Order Blocks tras BOS (1H)](bateria_1h/order_blocks/) | 1H | 3486 | -194 R (20/20) | -139 R (20/20) | 0 % | 🔴 |
| [Order Blocks + CCI(125) / MACD (1H)](bateria_1h/order_blocks_osc/) | 1H | 3942 | -296 R (19/20) | -251 R (20/20) | 0 % | 🔴 |
| [Patrón 1-2-3 / Ross Hook (1H)](bateria_1h/p123/) | 1H | 1200 | -71 R (3/20) | -7 R (19/20) | 0 % | 🔴 |
| [Reversión al POC del día anterior (1H)](bateria_1h/poc/) | 1H | 2118 | -221 R (0/20) | -176 R (0/20) | 0 % | 🔴 |
| [Renko (1H)](bateria_1h/renko/) | 1H | 708 | +81 R (20/20) | +4 R (20/20) | 100 % | ✅ |
| [ROC multiperiodo 3/8/24 (1H)](bateria_1h/roc_multi/) | 1H | 1644 | -19 R (14/20) | -97 R (13/20) | 0 % | 🔴 |
| [RSI(2) de Connors (1H)](bateria_1h/rsi2/) | 1H | 1357 | -21 R (19/20) | -29 R (20/20) | 0 % | 🔴 |
| [Ruptura de sesión (1H)](bateria_1h/sesion/) | 1H | 1488 | +3 R (18/20) | -116 R (1/20) | 0 % | 🔴 |
| [Even Better Sinewave — John Ehlers (1H)](bateria_1h/sinewave/) | 1H | 2873 | -187 R (5/20) | -137 R (14/20) | 0 % | 🔴 |
| [Squeeze Momentum (1H)](bateria_1h/squeeze/) | 1H | 1218 | -130 R (1/20) | +43 R (20/20) | 50 % | 🔴 |
| [Stoch RSI (1H)](bateria_1h/stochrsi/) | 1H | 1226 | -60 R (1/20) | -38 R (15/20) | 0 % | 🔴 |
| [Supertrend (1H)](bateria_1h/supertrend/) | 1H | 1284 | -29 R (7/20) | +24 R (20/20) | 0 % | 🔴 |
| [Turtle Soup — Linda Raschke (1H)](bateria_1h/turtle_soup/) | 1H | 3840 | -839 R (0/20) | -585 R (12/20) | 0 % | 🔴 |
| [Patrones de velas en extremos (1H)](bateria_1h/velas/) | 1H | 932 | -185 R (0/20) | -31 R (11/20) | 0 % | 🔴 |
| [Reversión al VWAP diario (1H)](bateria_1h/vwap/) | 1H | 2919 | -66 R (20/20) | -116 R (4/20) | 0 % | 🔴 |
| [Wyckoff spring / UTAD (1H)](bateria_1h/wyckoff/) | 1H | 2247 | -477 R (0/20) | -236 R (15/20) | 0 % | 🔴 |
| [Z-score (1H)](bateria_1h/zscore/) | 1H | 1562 | -174 R (0/20) | -157 R (0/20) | 0 % | 🔴 |

### Batería 4 h (cripto)

| Estrategia | Marco | Ops. test | Validación (gana al azar) | Test (gana al azar) | Rejilla + en test | Listón |
|---|---|---|---|---|---|---|
| [BOS + Fibonacci / OTE (1H)](bateria_4h/bos_fib/) | 4H | 701 | -11 R (15/20) | +76 R (20/20) | 0 % | 🔴 |
| [Camarilla H4/L4 (1H)](bateria_4h/camarilla/) | 4H | 368 | +4 R (14/20) | +35 R (16/20) | 100 % | 🔴 |
| [Ichimoku (4H)](bateria_4h/ichimoku/) | 4H | 358 | +45 R (20/20) | +74 R (20/20) | 100 % | ✅ |
| [Order Blocks tras BOS (1H)](bateria_4h/order_blocks/) | 4H | 1006 | -68 R (12/20) | +61 R (20/20) | 100 % | 🔴 |
| [Squeeze Momentum (1H)](bateria_4h/squeeze/) | 4H | 345 | -6 R (14/20) | -22 R (0/20) | 50 % | 🔴 |
| [Supertrend (1H)](bateria_4h/supertrend/) | 4H | 346 | -9 R (14/20) | +41 R (19/20) | 40 % | 🔴 |

### Batería 3: volumen, sentimiento, multi-marco (cripto)

| Estrategia | Marco | Ops. test | Validación (gana al azar) | Test (gana al azar) | Rejilla + en test | Listón |
|---|---|---|---|---|---|---|
| [Compras agresoras reales (1H)](bateria_3/agresor_real/) | 1H | 1320 | +8 R (18/20) | -40 R (6/20) | 0 % | 🔴 |
| [CCI + OBV (4H)](bateria_3/cci_obv/) | 4H | 507 | +3 R (9/20) | +40 R (20/20) | 50 % | 🔴 |
| [COT real del CME — futuros de bitcoin (1D)](bateria_3/cot_real/) | 1D | 32 | +0 R (9/20) | -3 R (4/20) | 0 % | 🔴 |
| [Divergencia de CVD real (1H)](bateria_3/cvd_real/) | 1H | 1371 | -162 R (0/20) | -6 R (8/20) | 0 % | 🔴 |
| [DEMA 5/15 + Supertrend (4H)](bateria_3/dema_st/) | 4H | 301 | +117 R (20/20) | +4 R (8/20) | 0 % | 🔴 |
| [DHVD — compresión de Parkinson + impulso (4H, 32 monedas)](bateria_3/dhvd/) | 4H | 512 | +63 R (20/20) | -73 R (0/20) | 0 % | 🔴 |
| [Pánico en opciones — DVOL (1D)](bateria_3/dvol_panico/) | 1D | 123 | +2 R (15/20) | -9 R (0/20) | 0 % | 🔴 |
| [Régimen por eficiencia de Kaufman (4H)](bateria_3/eficiencia_kaufman/) | 4H | 114 | -3 R (11/20) | -7 R (10/20) | 0 % | 🔴 |
| [Triple pantalla de Elder con 3 marcos reales (1D + 4H + 1H)](bateria_3/elder_3marcos/) | 1H | 802 | -26 R (9/20) | -13 R (20/20) | 0 % | 🔴 |
| [Fear & Greed real, contrario (1D)](bateria_3/fear_greed_real/) | 1D | 224 | -1 R (0/20) | -25 R (0/20) | 0 % | 🔴 |
| [Ichimoku + MomST (4H)](bateria_3/ichimoku_momst/) | 4H | 704 | +33 R (16/20) | -21 R (15/20) | 0 % | 🔴 |
| [MomST — ROC + Supertrend + ADX + RSI (4H)](bateria_3/mom_st/) | 4H | 700 | +28 R (19/20) | -21 R (11/20) | 0 % | 🔴 |
| [Prima perpetuo / spot (1H)](bateria_3/prima_perp_spot/) | 1H | 1428 | +0 R (20/20) | -163 R (2/20) | 0 % | 🔴 |
| [RSI + Heikin-Ashi (4H)](bateria_3/rsi_ha/) | 4H | 668 | +35 R (19/20) | -9 R (15/20) | 50 % | 🔴 |
| [ICT Silver Bullet (15M)](bateria_3/silver_bullet/) | 15M | 4906 | -541 R (7/20) | -709 R (7/20) | 0 % | 🔴 |

### Batería de octubre: clásicas y de calendario (cripto)

| Estrategia | Marco | Ops. test | Validación (gana al azar) | Test (gana al azar) | Rejilla + en test | Listón |
|---|---|---|---|---|---|---|
| [Anchored VWAP desde un giro (4H y D1)](anchored_vwap/) | 4H | 1052 | -46 R (8/20) | -5 R (14/20) | 43 % | 🔴 |
| [Donchian 55 con filtro ADX (D1)](donchian_adx/) | 1D | 38 | +17 R (8/20) | +1 R (5/20) | 50 % | 🔴 |
| [Donchian D1 — retest con las reglas del bot](donchian_retest_2026_10_07/) | 1D | 140 | +3 R (12/20) | +3 R (10/20) | 93 % | 🔴 |
| [Fisher Transform — John Ehlers (4H y D1)](ehlers_fisher/) | 1D | 94 | -2 R (15/20) | -1 R (9/20) | 71 % | 🔴 |
| [MAMA / FAMA — John Ehlers (4H y D1)](ehlers_mama/) | 1D | 38 | +11 R (13/20) | +8 R (14/20) | 67 % | 🔴 |
| [Even Better Sinewave — John Ehlers (4H y D1)](ehlers_sinewave/) | 4H | 771 | -18 R (5/20) | -21 R (8/20) | 67 % | 🔴 |
| [Golden Cross 50/200 (diario)](golden_cross_50_200_d1/) | 1D | 12 | -3 R (14/20) | +2 R (4/20) | 100 % | 🔴 |
| [IBS — Internal Bar Strength (D1)](ibs_reversion_d1/) | 1D | 297 | -14 R (0/20) | -17 R (3/20) | 0 % | 🔴 |
| [Cascada de liquidaciones — proxy (1H y 4H)](liquidation_cascade_proxy/) | 4H | 81 | -5 R (3/20) | -23 R (0/20) | 43 % | 🔴 |
| [NR7 — Toby Crabel (D1 y 4H)](nr7_breakout/) | 1D | 241 | +60 R (19/20) | +63 R (19/20) | 18 % | 🔴 |
| [Vencimiento de opciones cripto — opex (4H)](opex_cripto/) | 4H | ver ficha | ver ficha | ver ficha | – % | 🔴 |
| [Efecto pre-festivo (D1)](pre_festivo/) | 1D | ver ficha | ver ficha | ver ficha | – % | 🔴 |
| [Pre-FOMC drift (1H)](pre_fomc/) | 1H | ver ficha | ver ficha | ver ficha | – % | 🔴 |
| [RSI(2) de Connors (D1 y 4H)](rsi2_connors/) | 1D | 16 | +3 R (20/20) | +1 R (20/20) | 0 % | 🔴 |
| [Turn of the Month (D1)](turn_of_month_d1/) | 1D | ver ficha | ver ficha | ver ficha | – % | 🔴 |
| [Turtle Soup — Linda Raschke (D1 y 4H)](turtle_soup/) | 1D | 167 | -31 R (4/20) | -28 R (3/20) | 0 % | 🔴 |
| [Variance Ratio como selector de régimen (D1)](variance_ratio_regimen/) | 1D | 114 | +3 R (5/20) | +4 R (17/20) | 0 % | 🔴 |
| [Volume Climax Reversal (4H y 1H)](volume_climax_reversal/) | 4H | 360 | -33 R (3/20) | -31 R (4/20) | 0 % | 🔴 |

### Inventadas (cripto)

| Estrategia | Marco | Ops. test | Validación (gana al azar) | Test (gana al azar) | Rejilla + en test | Listón |
|---|---|---|---|---|---|---|
| [Absorción por mechas en lateral](inventadas/absorcion_mechas/) | 4H | 43 | -8 R (3/20) | -1 R (16/20) | 67 % | 🔴 |
| [Aroon + Chaikin Money Flow](inventadas/aroon_cmf/) | 4H | 570 | +32 R (20/20) | -3 R (12/20) | 0 % | 🔴 |
| [Asimetría de retornos — ranking semanal](inventadas/asimetria/) | 1D | 162 | +22 R (20/20) | +1 R (12/20) | 0 % | 🔴 |
| [Connors RSI + Klinger](inventadas/connors_klinger/) | 1H | 913 | -0 R (19/20) | -10 R (20/20) | 33 % | 🔴 |
| [Contagio del flujo comprador de BTC](inventadas/contagio_flujo_btc/) | 1H | 1533 | -51 R (16/20) | -156 R (1/20) | 0 % | 🔴 |
| [Desacople de BTC (momentum del residuo)](inventadas/desacople_btc/) | 1H | 69 | +9 R (17/20) | -12 R (3/20) | 0 % | 🔴 |
| [Schaff Trend Cycle + Elder Force Index](inventadas/efi_stc/) | 4H | 621 | +40 R (20/20) | -46 R (5/20) | 0 % | 🔴 |
| [Entropía de permutación + ruptura](inventadas/entropia_permutacion/) | 4H | 273 | +50 R (20/20) | -13 R (6/20) | 0 % | 🔴 |
| [Choque de iliquidez de Amihud — ranking semanal](inventadas/iliquidez_amihud/) | 1D | 75 | -4 R (7/20) | -3 R (3/20) | 67 % | 🔴 |
| [Efecto lotería (MAX) — ranking semanal](inventadas/loteria_max/) | 1D | 100 | +15 R (15/20) | -3 R (8/20) | 0 % | 🔴 |
| [Bulto del Mass Index + KST](inventadas/mass_kst/) | 4H | 142 | +5 R (15/20) | -2 R (11/20) | 0 % | 🔴 |
| [Momentum de la sesión asiática — ranking semanal](inventadas/momento_asiatico/) | 1D | 45 | -4 R (1/20) | +5 R (19/20) | 100 % | 🔴 |
| [Triple compresión 1H + 4H + diario](inventadas/triple_compresion/) | 1H | 520 | +54 R (20/20) | -54 R (2/20) | 0 % | 🔴 |
| [TRIX + Ulcer Index](inventadas/trix_ulcer/) | 4H | 300 | +61 R (20/20) | -30 R (5/20) | 0 % | 🔴 |
| [Vortex + RSI de Laguerre](inventadas/vortex_laguerre/) | 4H | 621 | +19 R (19/20) | -11 R (12/20) | 33 % | 🔴 |

### Filtro de tendencia, hecho a posteriori (cripto)

| Estrategia | Marco | Ops. test | Validación (gana al azar) | Test (gana al azar) | Rejilla + en test | Listón |
|---|---|---|---|---|---|---|
| [Aroon + Chaikin Money Flow + EMA200 (post-hoc)](filtro_tendencia/aroon_cmf_ema200/) | 4H | 452 | +16 R (18/20) | +32 R (18/20) | 33 % | 🔴 |
| [Schaff Trend Cycle + Elder Force Index + EMA200 (post-hoc)](filtro_tendencia/efi_stc_ema200/) | 4H | 580 | +7 R (20/20) | +22 R (12/20) | 33 % | 🔴 |
| [MomST — ROC + Supertrend + ADX + RSI (4H) + EMA200 (post-hoc)](filtro_tendencia/mom_st_ema200/) | 4H | 655 | +61 R (20/20) | +23 R (19/20) | 50 % | 🔴 |
| [Vortex + RSI de Laguerre + EMA200 (post-hoc)](filtro_tendencia/vortex_laguerre_ema200/) | 4H | 524 | +58 R (20/20) | +27 R (18/20) | 33 % | 🔴 |

### LRL Map (cripto)

| Estrategia | Marco | Ops. test | Validación (gana al azar) | Test (gana al azar) | Rejilla + en test | Listón |
|---|---|---|---|---|---|---|
| [LRL Map [Herman] (4H, 32 monedas)](lrl_map/lrl_map/) | 4H | 332 | -18 R (8/20) | -81 R (0/20) | 0 % | 🔴 |
| [LRL Map [Herman] (1D, 32 monedas, rejilla ampliada)](lrl_map/lrl_map_1d_32/) | 1D | 25 | -9 R (4/20) | +6 R (16/20) | 73 % | 🔴 |
| [LRL Map [Herman] (1D, solo BTC, rejilla ampliada)](lrl_map/lrl_map_1d_btc/) | 1D | 0 | +2 R (17/20) | +0 R (2/20) | 54 % | 🔴 |
| [LRL Map [Herman] (1H, 32 monedas, rejilla ampliada)](lrl_map/lrl_map_1h_32/) | 1H | 424 | -44 R (4/20) | -25 R (10/20) | 0 % | 🔴 |
| [LRL Map [Herman] (1H, solo BTC, rejilla ampliada)](lrl_map/lrl_map_1h_btc/) | 1H | 25 | -2 R (11/20) | -8 R (3/20) | 73 % | 🔴 |
| [LRL Map [Herman] (4H, 32 monedas, rejilla ampliada)](lrl_map/lrl_map_4h_32/) | 4H | 534 | +0 R (16/20) | -62 R (3/20) | 0 % | 🔴 |
| [LRL Map [Herman] (4H, solo BTC, rejilla ampliada)](lrl_map/lrl_map_4h_btc/) | 4H | 22 | +12 R (20/20) | -6 R (6/20) | 58 % | 🔴 |
| [LRL Map [Herman] (4H, solo BTC)](lrl_map/lrl_map_btc/) | 4H | 17 | +3 R (18/20) | +9 R (19/20) | 100 % | ✅ |

### Mercados no cripto

| Estrategia | Marco | Ops. test | Validación (gana al azar) | Test (gana al azar) | Rejilla + en test | Listón |
|---|---|---|---|---|---|---|
| [Ichimoku 4H (reglas de cripto) — todos (dex xyz de Hyperliquid)](no_cripto/todos_ichimoku_4h/) | NC4H | 111 | -2 R (12/20) | -11 R (10/20) | 0 % | 🔴 |
| [Keltner 1H (reglas de cripto) — todos (dex xyz de Hyperliquid)](no_cripto/todos_keltner_1h/) | NC1H | 338 | -49 R (2/20) | +4 R (20/20) | 67 % | 🔴 |
| [Keltner 4H (reglas de cripto) — todos (dex xyz de Hyperliquid)](no_cripto/todos_keltner_4h/) | NC4H | 136 | -4 R (8/20) | -3 R (10/20) | 100 % | 🔴 |
| [MomST + EMA200 4H — todos (dex xyz de Hyperliquid)](no_cripto/todos_mom_st_ema200/) | NC4H | 225 | -20 R (4/20) | -21 R (8/20) | 0 % | 🔴 |

### Forex y metales

| Estrategia | Marco | Ops. test | Validación (gana al azar) | Test (gana al azar) | Rejilla + en test | Listón |
|---|---|---|---|---|---|---|
| [Donchian D1 + EMA50 — forex](forex/donchian_ema50/) | FX1D | 91 | -40 R (0/20) | -0 R (5/20) | 0 % | 🔴 |
| [Donchian D1 + EMA50 — forex](forex/donchian_ema50_desde2016/) | FX1D | 106 | -26 R (0/20) | -14 R (0/20) | 0 % | 🔴 |
| [Ichimoku 4H (reglas de cripto) — forex](forex/ichimoku_4h/) | FX4H | 193 | +9 R (8/20) | -5 R (5/20) | 0 % | 🔴 |
| [Ichimoku 4H (reglas de cripto) — forex](forex/ichimoku_4h_desde2016/) | FX4H | 181 | +1 R (13/20) | -10 R (8/20) | 0 % | 🔴 |
| [Keltner 1H (reglas de cripto) — forex](forex/keltner_1h/) | FX1H | 500 | -21 R (9/20) | -32 R (10/20) | 0 % | 🔴 |
| [Keltner 1H (reglas de cripto) — forex](forex/keltner_1h_desde2016/) | FX1H | 500 | -21 R (10/20) | -32 R (8/20) | 0 % | 🔴 |
| [Keltner 4H (reglas de cripto) — forex](forex/keltner_4h/) | FX4H | 155 | -25 R (0/20) | -17 R (0/20) | 0 % | 🔴 |
| [Keltner 4H (reglas de cripto) — forex](forex/keltner_4h_desde2016/) | FX4H | 136 | -30 R (1/20) | -32 R (1/20) | 0 % | 🔴 |
| [MomST + EMA200 4H — forex](forex/mom_st_ema200/) | FX4H | 233 | -51 R (0/20) | -17 R (6/20) | 0 % | 🔴 |
| [MomST + EMA200 4H — forex](forex/mom_st_ema200_desde2016/) | FX4H | 233 | -51 R (0/20) | -17 R (4/20) | 0 % | 🔴 |
| [Prop: Ruptura de 15 velas con ADX>25 (4H) — forex](forex/prop_adx_ruptura/) | FX4H | 246 | -16 R (4/20) | -16 R (4/20) | 0 % | 🔴 |
| [Prop: Ruptura de 15 velas con ADX>25 (4H) — forex](forex/prop_adx_ruptura_desde2016/) | FX4H | 246 | -16 R (3/20) | -16 R (1/20) | 0 % | 🔴 |
| [Prop: Asian Range Breakout (1H) — forex](forex/prop_asian/) | FX1H | 1015 | -44 R (12/20) | -161 R (0/20) | 0 % | 🔴 |
| [Prop: Asian Range Breakout (1H) — forex](forex/prop_asian_desde2016/) | FX1H | 1015 | -45 R (16/20) | -162 R (0/20) | 0 % | 🔴 |
| [Prop: CCI(40) > 175 sobre EMA150 en oro y plata, solo largos (4H) — forex](forex/prop_cci_metales/) | FX4H | 50 | -4 R (2/20) | +27 R (20/20) | 100 % | 🔴 |
| [Prop: CCI(40) > 175 sobre EMA150 en oro y plata, solo largos (4H) — forex](forex/prop_cci_metales_desde2016/) | FX4H | 50 | -3 R (6/20) | +28 R (19/20) | 100 % | 🔴 |
| [Prop: Keltner 2 ATR en oro y plata (4H) — forex](forex/prop_keltner_metales/) | FX4H | 95 | +5 R (8/20) | +32 R (18/20) | 100 % | 🔴 |
| [Prop: Keltner 2 ATR en oro y plata (4H) — forex](forex/prop_keltner_metales_desde2016/) | FX4H | 95 | +6 R (5/20) | +33 R (19/20) | 100 % | 🔴 |
| [Prop: Momentum ROC + ST + ADX (4H) — forex](forex/prop_mom_roc/) | FX4H | 237 | -7 R (5/20) | -28 R (2/20) | 33 % | 🔴 |
| [Prop: Momentum ROC + ST + ADX (4H) — forex](forex/prop_mom_roc_desde2016/) | FX4H | 389 | -5 R (9/20) | +0 R (12/20) | 0 % | 🔴 |
| [Prop: Pullback a EMA20 en tendencia EMA50/200 (4H) — forex](forex/prop_pullback/) | FX4H | 270 | -5 R (3/20) | -15 R (2/20) | 0 % | 🔴 |
| [Prop: Pullback a EMA20 en tendencia EMA50/200 (4H) — forex](forex/prop_pullback_desde2016/) | FX4H | 270 | -5 R (2/20) | -15 R (2/20) | 0 % | 🔴 |

### Forex con configuración por par

121 pruebas en [FOREX_POR_PAR_2026_10.md](FOREX_POR_PAR_2026_10.md) (pasan 7) y 17 más en [FOREX_NUEVAS_2026_12.md](FOREX_NUEVAS_2026_12.md) (pasan 2). Los datos están en `analisis/forex_por_par/` y `analisis/forex_nuevas/`.

### Estudios sueltos

| Estudio | Veredicto |
|---|---|
| [CCI + EMA (4H)](cci_ema_4h/) | 🔴 DESCARTADA |
| [Contrario con volumen e interés abierto](contrario_actividad/) | NO PASA |
| [Las «7 estrategias de la IA para 2027» de @DaviddTech](daviddtech_2027/) | NO PASA NINGUNA |
| [DEMA 200 + SuperTrend](dema200_supertrend/) | 🔴 DESCARTADA tal como se vende |
| [Desbloqueos de tokens (equipo e inversores)](desbloqueos_tokens/) | NO PASA, por poco |
| [Factores de QuantDinger en el ranking semanal](factores_quantdinger/) | NO CAMBIA NADA |
| [Kronos en el ranking semanal](kronos_ranking/) | NO PASA |
| [Momentum residual](momentum_residual/) | NO PASA |
| [Pauta plana de Elliott (David Trullàs)](pauta_plana_elliott/) | NO PASA |
| [Rolling Candle Profile (Zeiierman)](perfil_velas_zeiierman/) | NO PASA |
| [Posicionamiento de Binance: la masa frente a las cuentas grandes](posicionamiento_binance/) | NO PASA ninguna de las tres hipótesis |
| [Rotación mensual de ETFs por momentum (datos largos)](rotacion_etfs_largo/) | NO PASA ninguna de las 4 |
| [SuperTrend AI (Clustering) de LuxAlgo](supertrend_ai_luxalgo/) | PASA el listón en 4H, solo largos |
| [Tendencia multimercado (time-series momentum)](tendencia_multimercado/) | NO PASA |
| [Triple RSI (QuantifiedStrategies), diario, solo largos](triple_rsi/) | 🔴 DESCARTADA |
| [Universal Signal Backtester (LuxAlgo)](universal_backtester_luxalgo/) | NO PASA |
| [Williams %R + EMA + VWAP en QQQ diario](wr_ema_vwap_qqq/) | NO PASA |

## Método antiguo

96 carpetas en [metodo_antiguo/](metodo_antiguo/). **Sus resultados no son fiables**; se conservan por transparencia.
