# RESULTADOS (fase 3)

**Cómo leer la tabla**
- Todo con costes (0,07 % por lado más funding).
- La configuración se elige SOLO con entrenamiento (2020-08 → 2024-03). Validación: 2024-03 → 2025-06.
- **El test final (2025-06 → 2026-08) no se ha mirado.**
- R/op = beneficio medio por operación en unidades de riesgo. DD = caída máxima en R.
- «Azar» = cuántos de 20 sorteos con las mismas señales en velas al azar quedan por debajo.
- «Rejilla» = % de configuraciones positivas en validación.

Probadas: **90** · candidatas: **21** · prometedoras: **25** · raras: 64

| Hipótesis | Activo | Config. | Train n · R/op · PF | Val n · R/op · PF · DD | Azar | Rejilla | Veredicto | Por qué |
|---|---|---|---|---|---|---|---|---|
| H29_btc_adelantado ★ | SOL | {"n": 40} | 133 · +0.249 · 1.58 | 42 · +0.344 · 1.86 · 3.2 | 20/20 | 100% | CANDIDATA | pasa todas las puertas |
| H53_keltner3h_parcial | SOL | {"x": 1.5, "tr": 4.0} | 163 · +0.272 · 1.53 | 51 · +0.342 · 1.78 · 4.1 | 20/20 | 100% | CANDIDATA | pasa todas las puertas |
| H25_rango_del_lunes ★ | SOL | {"b": 0.0} | 174 · +0.018 · 1.03 | 54 · +0.283 · 1.5 · 5.5 | 20/20 | 100% | CANDIDATA | pasa todas las puertas |
| H06_keltner_3h_adx | SOL | {"m": 2.0, "a": 100} | 198 · +0.102 · 1.22 | 61 · +0.269 · 1.59 · 6.7 | 19/20 | 100% | CANDIDATA | pasa todas las puertas |
| H44_lunes_con_trailing ★ | SOL | {"b": 0.0} | 161 · +0.007 · 1.01 | 48 · +0.229 · 1.47 · 6.3 | 20/20 | 100% | CANDIDATA | pasa todas las puertas |
| H23_rupturas_sesion_asiatica_4h | SOL | {"n": 20} | 142 · +0.201 · 1.48 | 46 · +0.192 · 1.55 · 3.7 | 19/20 | 50% | CANDIDATA | pasa todas las puertas |
| H43_zcont_3h | SOL | {"n": 50, "k": 1.5} | 308 · +0.122 · 1.27 | 99 · +0.184 · 1.43 · 6.2 | 19/20 | 75% | CANDIDATA | pasa todas las puertas |
| H50_area_valor_barras_rango ★ | SOL | {"pct": 3.0, "W": 84} | 317 · +0.090 · 1.18 | 46 · +0.179 · 1.44 · 4.4 | 20/20 | 75% | CANDIDATA | pasa todas las puertas |
| H54_zcont_sesion_asiatica ★ | SOL | {"n": 50, "k": 1.5} | 116 · +0.166 · 1.37 | 38 · +0.146 · 1.37 · 4.6 | 16/20 | 75% | CANDIDATA | pasa todas las puertas |
| H18_aceptacion_fuera_area_valor ★ | SOL | {"W": 84, "k": 1} | 202 · +0.334 · 1.76 | 67 · +0.145 · 1.38 · 5.1 | 20/20 | 100% | CANDIDATA | pasa todas las puertas |
| H20_fuerza_relativa_sol_eth ★ | SOL | {"n": 50} | 213 · +0.210 · 1.48 | 74 · +0.135 · 1.38 · 7.9 | 17/20 | 100% | CANDIDATA | pasa todas las puertas |
| H26_keltner_entrada_salida_ema20 | SOL | {"m": 2.0} | 139 · +0.382 · 1.81 | 49 · +0.130 · 1.3 · 7.1 | 20/20 | 100% | CANDIDATA | pasa todas las puertas |
| H34_parcial_1R_trailing_ancho | SOL | {"x": 1.5, "tr": 4.0} | 184 · +0.305 · 1.65 | 68 · +0.127 · 1.25 · 4.3 | 18/20 | 100% | CANDIDATA | pasa todas las puertas |
| H01_continuacion_zscore_4h | SOL | {"n": 50, "k": 1.5} | 231 · +0.228 · 1.52 | 80 · +0.126 · 1.31 · 7.7 | 18/20 | 100% | CANDIDATA | pasa todas las puertas |
| H61_eficiencia_intravela_6h ★ | SOL | {"e": 0.75, "m": 0.75} | 162 · +0.445 · 2.05 | 58 · +0.114 · 1.28 · 7.6 | 19/20 | 100% | CANDIDATA | pasa todas las puertas |
| H37_hora_del_extremo_diario ★ | SOL | {"K": 5, "q": 0.2} | 147 · +0.028 · 1.09 | 56 · +0.111 · 1.59 · 3.4 | 19/20 | 67% | CANDIDATA | pasa todas las puertas |
| H42_area_valor_salida_ema20 | SOL | {"W": 84} | 219 · +0.379 · 2.04 | 75 · +0.107 · 1.32 · 5.4 | 20/20 | 100% | CANDIDATA | pasa todas las puertas |
| H46_votacion_tendencia | SOL | {"min_votos": 2, "v": 1} | 205 · +0.243 · 1.56 | 73 · +0.088 · 1.2 · 6.5 | 16/20 | 100% | CANDIDATA | pasa todas las puertas |
| H57_poste_punto_figura_3h ★ | SOL | {"caja": 2.0, "L": 5} | 474 · +0.009 · 1.04 | 93 · +0.084 · 1.26 · 9.1 | 16/20 | 100% | CANDIDATA | pasa todas las puertas |
| H51_apertura_semanal_y_ruptura ★ | SOL | {"n": 20} | 240 · +0.152 · 1.34 | 82 · +0.075 · 1.17 · 9.4 | 16/20 | 100% | CANDIDATA | pasa todas las puertas |
| H33_tamano_por_regimen | SOL | {"a_bajo": 20, "peso_alto": 0.5} | 247 · +0.067 · 1.19 | 85 · +0.071 · 1.2 · 7.5 | 16/20 | 100% | CANDIDATA | pasa todas las puertas |
| H66_subida_pagada_por_cortos ★ | SOL | {"n": 14, "K": 10} | 26 · +0.178 · 1.47 | 6 · +0.873 · 68.4 · 0.1 | — | 100% | prometedora | <100 ops train; <30 ops val |
| H55_solo_largos_tendencia | SOL | {"base": "va"} | 113 · +0.465 · 2.05 | 29 · +0.367 · 2.19 · 2.7 | — | 100% | prometedora | <30 ops val |
| H76_tras_vencimiento_mensual ★ | SOL | {"m": 1.0} | 22 · +0.148 · 1.37 | 9 · +0.322 · 3.19 · 1.0 | — | 100% | prometedora | <100 ops train; <30 ops val |
| H85_residuo_sol_btc_vuelve ★ | SOL | {"n": 10, "z": 1.5} | 36 · +0.592 · 2.03 | 8 · +0.284 · 1.62 · 1.2 | — | 100% | prometedora | <100 ops train; rejilla train 25%; <30 ops val |
| H59_ruptura_prima_en_contra_6h ★ | SOL | {"n": 20, "q": 0.5} | 87 · +0.406 · 1.92 | 29 · +0.186 · 1.43 · 5.4 | — | 75% | prometedora | <100 ops train; <30 ops val |
| H08_barras_volatilidad_donchian ★ | SOL | {"pct": 8.0, "n": 20} | 202 · +0.108 · 1.24 | 49 · +0.162 · 1.4 · 4.2 | 19/20 | 33% | prometedora | rejilla 33% |
| H75_salto_de_dvol ★ | SOL | {"x": 0.1, "lado": 1} | 26 · +0.140 · 1.56 | 4 · +0.159 · 2.03 · 0.6 | — | 25% | prometedora | <100 ops train; <30 ops val; rejilla 25% |
| H22_donchian_8h_12h | SOL | {"marco": "8h", "n": 20} | 122 · +0.312 · 1.67 | 41 · +0.148 · 1.35 · 3.9 | 14/20 | 75% | prometedora | azar 14/20 |
| H05_donchian_desde_quietud | SOL | {"n": 20, "p": 0.5} | 156 · +0.271 · 1.63 | 59 · +0.141 · 1.3 · 6.9 | 18/20 | 25% | prometedora | rejilla 25% |
| H30_keltner_salida_tiempo | SOL | {"K": 48, "base": "donchian"} | 186 · +0.479 · 1.83 | 65 · +0.091 · 1.14 · 9.1 | 14/20 | 100% | prometedora | PF val 1.14; azar 14/20 |
| H48_btc_rompe_sol_retrocede ★ | SOL | {"n": 40, "k": 1.0} | 189 · +0.180 · 1.4 | 59 · +0.091 · 1.21 · 4.7 | 16/20 | 25% | prometedora | rejilla 25% |
| H11_barras_rango ★ | SOL | {"pct": 3.0, "n": 20} | 380 · +0.027 · 1.06 | 66 · +0.082 · 1.17 · 7.9 | 13/20 | 33% | prometedora | azar 13/20; rejilla 33% |
| H80_fin_de_semana_sin_bolsa ★ | SOL | {"x": 1.5} | 47 · +0.068 · 1.18 | 21 · +0.079 · 1.19 · 3.1 | — | 50% | prometedora | <100 ops train; <30 ops val |
| H32_trailing_segun_regimen | SOL | {"baja": 2.0, "alta": 4.0} | 253 · +0.153 · 1.41 | 94 · +0.065 · 1.16 · 5.7 | 15/20 | 100% | prometedora | azar 15/20 |
| H27_conmutador_regimen ★ | SOL | {"p": 0.5, "k": 1.5} | 262 · +0.150 · 1.34 | 91 · +0.056 · 1.12 · 9.3 | 16/20 | 50% | prometedora | PF val 1.12 |
| H36_autocorrelacion_interruptor ★ | SOL | {"u": 0.0, "n": 20} | 128 · +0.010 · 1.02 | 33 · +0.051 · 1.14 · 4.3 | 14/20 | 75% | prometedora | PF val 1.14; azar 14/20 |
| H38_prima_futuros_continuacion ★ | SOL | {"z": 1.5, "n": 40} | 51 · +0.157 · 1.37 | 22 · +0.037 · 1.09 · 3.8 | — | 75% | prometedora | <100 ops train; <30 ops val; PF val 1.09 |
| H63_entropia_volumen_12h ★ | SOL | {"q": 0.3, "K": 12} | 172 · +0.093 · 1.22 | 58 · +0.026 · 1.06 · 8.7 | 10/20 | 50% | prometedora | PF val 1.06; azar 10/20 |
| H62_barra_volumen_rapida ★ | SOL | {"h": 4.0, "q": 0.2} | 194 · +0.146 · 1.32 | 73 · +0.018 · 1.04 · 8.5 | 13/20 | 50% | prometedora | PF val 1.04; azar 13/20 |
| H69_masa_extrema ★ | SOL | {"z": 1.5, "K": 3} | 45 · +0.083 · 1.4 | 22 · +0.018 · 1.1 · 1.3 | — | 50% | prometedora | <100 ops train; <30 ops val; PF val 1.1 |
| H83_volumen_arriba_contra_abajo ★ | SOL | {"n": 72, "u": 0.6} | 119 · +0.079 · 1.37 | 41 · +0.018 · 1.1 · 2.3 | 11/20 | 75% | prometedora | PF val 1.1; azar 11/20 |
| H79_rotacion_tecnologia_defensivos ★ | SOL | {"n": 20, "K": 10} | 68 · +0.152 · 1.44 | 22 · +0.017 · 1.04 · 4.4 | — | 25% | prometedora | <100 ops train; <30 ops val; PF val 1.04; rejilla 25% |
| H28_reentrada_tras_stop | SOL | {"n": 40, "v": 3} | 188 · +0.154 · 1.35 | 59 · +0.009 · 1.02 · 7.8 | 12/20 | 75% | prometedora | PF val 1.02; azar 12/20 |
| H60_empuje_amplitud_cesta_6h ★ | SOL | {"banda": [0.35, 0.65], "K": 12} | 117 · +0.402 · 1.83 | 41 · +0.004 · 1.01 · 5.8 | 12/20 | 100% | prometedora | PF val 1.01; azar 12/20 |
| H12_barras_volumen_ema ★ | SOL | {"h": 4.0, "par": [10, 30]} | 170 · +0.041 · 1.09 | 56 · +0.003 · 1.01 · 7.9 | 10/20 | 100% | prometedora | PF val 1.01; azar 10/20 |
| H09_heikin_ashi_4h ★ | SOL | {"n": 3} | 418 · -0.056 · 0.77 | 141 · +0.070 · 1.31 · 6.7 | 20/20 | 100% | descartada | train ≤ 0 |
| H52_vacio_de_liquidez ★ | SOL | {"v": 0.5, "x": 1.5} | 0 · +0.000 · 0.0 | 0 · +0.000 · 0.0 · 0.0 | — | 0% | descartada | <100 ops train; train ≤ 0; val ≤ 0; <30 ops val; PF val 0.0; rejilla 0% |
| H73_estallido_agresor_1h ★ | SOL | {"share": 0.62, "v": 3.0} | 5 · +0.936 · 4.21 | 0 · +0.000 · 0.0 · 0.0 | — | 0% | descartada | <100 ops train; val ≤ 0; <30 ops val; PF val 0.0; rejilla 0% |
| H24_donchian_sin_finde | SOL | {"n": 20} | 220 · +0.134 · 1.29 | 78 · -0.006 · 0.99 · 10.1 | — | 0% | descartada | val ≤ 0; PF val 0.99; rejilla 0% |
| H89_bloque_horario_aprendido ★ | SOL | {"ventana": 365} | 1241 · -0.007 · 0.94 | 442 · -0.006 · 0.95 · 7.2 | — | 50% | descartada | train ≤ 0; rejilla train 0%; val ≤ 0; PF val 0.95 |
| H72_divergencia_flujo_12h ★ | SOL | {"n": 5} | 181 · -0.004 · 0.99 | 70 · -0.008 · 0.97 · 6.0 | — | 0% | descartada | train ≤ 0; rejilla train 0%; val ≤ 0; PF val 0.97; rejilla 0% |
| H88_arboles_reentrenados ★ | SOL | {"umbral": 0.55} | 538 · +0.039 · 1.14 | 235 · -0.009 · 0.97 · 13.3 | — | 50% | descartada | val ≤ 0; PF val 0.97 |
| H82_salto_bipotencia ★ | SOL | {"k": 4.0, "K": 12} | 212 · +0.130 · 1.48 | 69 · -0.011 · 0.97 · 4.0 | — | 50% | descartada | val ≤ 0; PF val 0.97 |
| H14_punto_figura ★ | SOL | {"caja": 2.0} | 100 · +0.605 · 2.17 | 26 · -0.014 · 0.97 · 5.6 | — | 0% | descartada | val ≤ 0; <30 ops val; PF val 0.97; rejilla 0% |
| H10_renko ★ | SOL | {"k": 0.5} | 198 · +0.022 · 1.07 | 57 · -0.020 · 0.93 · 5.2 | — | 33% | descartada | val ≤ 0; PF val 0.93; rejilla 33% |
| H04_inversa_nr7 | SOL | {"tp": 1.5, "K": 12} | 447 · +0.044 · 1.13 | 147 · -0.029 · 0.92 · 14.8 | — | 0% | descartada | val ≤ 0; PF val 0.92; rejilla 0% |
| H41_lider_btc_y_rotacion | SOL | {"n": 20, "v": 3} | 67 · +0.338 · 1.84 | 33 · -0.029 · 0.94 · 7.0 | — | 50% | descartada | <100 ops train; val ≤ 0; PF val 0.94 |
| H39_dimension_fractal ★ | SOL | {"f": 1.5, "n": 40} | 156 · +0.189 · 1.43 | 49 · -0.031 · 0.94 · 7.3 | — | 75% | descartada | val ≤ 0; PF val 0.94 |
| H49_extremo_diario_trailing ★ | SOL | {"q": 0.3} | 67 · +0.495 · 2.05 | 24 · -0.032 · 0.92 · 3.3 | — | 0% | descartada | <100 ops train; val ≤ 0; <30 ops val; PF val 0.92; rejilla 0% |
| H13_kagi ★ | SOL | {"pct": 3.0} | 165 · -0.016 · 0.96 | 38 · -0.033 · 0.92 · 5.6 | — | 33% | descartada | train ≤ 0; val ≤ 0; PF val 0.92; rejilla 33% |
| H17_vwap_anclado_volumen_max ★ | SOL | {"L": 90} | 218 · -0.054 · 0.89 | 82 · -0.036 · 0.93 · 10.3 | — | 50% | descartada | train ≤ 0; val ≤ 0; PF val 0.93 |
| H87_modelo_lineal_reentrenado ★ | SOL | {"umbral": 0.55} | 359 · -0.007 · 0.98 | 100 · -0.037 · 0.89 · 8.4 | — | 50% | descartada | train ≤ 0; rejilla train 0%; val ≤ 0; PF val 0.89 |
| H21_confluencia_diario_4h | SOL | {"n": 20, "D": 50} | 157 · +0.303 · 1.73 | 56 · -0.041 · 0.91 · 7.0 | — | 75% | descartada | val ≤ 0; PF val 0.91 |
| H40_eeuu_contra_asia ★ | SOL | {"K": 3, "D": 50} | 211 · +0.072 · 1.36 | 70 · -0.050 · 0.79 · 7.7 | — | 0% | descartada | val ≤ 0; PF val 0.79; rejilla 0% |
| H02_continuacion_rsi2_tiempo | SOL | {"t": 80, "K": 24} | 373 · +0.172 · 1.36 | 133 · -0.050 · 0.92 · 14.5 | — | 67% | descartada | val ≤ 0; PF val 0.92 |
| H58_rachas_barras_volatilidad ★ | SOL | {"pct": 6.0, "N": 4} | 256 · +0.199 · 1.46 | 69 · -0.051 · 0.9 · 13.5 | — | 17% | descartada | val ≤ 0; PF val 0.9; rejilla 17% |
| H67_hora_previa_a_liquidacion ★ | SOL | {"q": 0.0005} | 443 · -0.041 · 0.77 | 9 · -0.054 · 0.71 · 1.6 | — | 0% | descartada | train ≤ 0; rejilla train 0%; val ≤ 0; <30 ops val; PF val 0.71; rejilla 0% |
| H35_mechas_acumuladas ★ | SOL | {"n": 20, "u": 0.1} | 193 · -0.121 · 0.77 | 61 · -0.055 · 0.89 · 7.8 | — | 50% | descartada | train ≤ 0; val ≤ 0; PF val 0.89 |
| H45_area_valor_barras_volumen ★ | SOL | {"W": 42, "h": 8.0} | 128 · +0.311 · 1.73 | 45 · -0.059 · 0.88 · 5.7 | — | 50% | descartada | val ≤ 0; PF val 0.88 |
| H70_cuadrante_oi_precio ★ | SOL | {"u": 0.03, "K": 3} | 157 · +0.044 · 1.21 | 78 · -0.064 · 0.78 · 7.5 | — | 25% | descartada | val ≤ 0; PF val 0.78; rejilla 25% |
| H31_stop_por_tiempo | SOL | {"K": 48} | 136 · +0.157 · 1.57 | 48 · -0.065 · 0.81 · 5.4 | — | 33% | descartada | val ≤ 0; PF val 0.81; rejilla 33% |
| H84_volumen_raro_para_la_hora ★ | SOL | {"z": 3.0, "K": 12} | 162 · -0.041 · 0.87 | 52 · -0.065 · 0.79 · 6.6 | — | 0% | descartada | train ≤ 0; val ≤ 0; PF val 0.79; rejilla 0% |
| H68_grandes_contra_masa ★ | SOL | {"z": 1.0, "K": 3} | 26 · +0.233 · 3.14 | 32 · -0.079 · 0.64 · 4.8 | — | 50% | descartada | <100 ops train; val ≤ 0; PF val 0.64 |
| H56_absorcion_taker_6h ★ | SOL | {"k": 0.75, "K": 12} | 132 · -0.078 · 0.83 | 50 · -0.089 · 0.81 · 7.8 | — | 33% | descartada | train ≤ 0; val ≤ 0; PF val 0.81; rejilla 33% |
| H81_asimetria_realizada ★ | SOL | {"q": 0.5, "K": 3} | 115 · -0.082 · 0.68 | 42 · -0.094 · 0.66 · 4.9 | — | 0% | descartada | train ≤ 0; rejilla train 0%; val ≤ 0; PF val 0.66; rejilla 0% |
| H03_barrido_que_no_vuelve | SOL | {"n": 50} | 134 · +0.131 · 1.27 | 50 · -0.103 · 0.8 · 6.7 | — | 50% | descartada | val ≤ 0; PF val 0.8 |
| H77_dia_de_panico_en_bolsa ★ | SOL | {"x": 0.025, "lado": -1} | 15 · +0.058 · 1.36 | 5 · -0.105 · 0.72 · 1.0 | — | 25% | descartada | <100 ops train; val ≤ 0; <30 ops val; PF val 0.72; rejilla 25% |
| H16_hull_6h | SOL | {"n": 20} | 153 · +0.420 · 1.97 | 56 · -0.105 · 0.77 · 8.9 | — | 33% | descartada | val ≤ 0; PF val 0.77; rejilla 33% |
| H07_velas_de_silencio ★ | SOL | {"n": 2, "x": 0.8} | 57 · +0.028 · 1.06 | 18 · -0.172 · 0.62 · 5.7 | — | 17% | descartada | <100 ops train; val ≤ 0; <30 ops val; PF val 0.62; rejilla 17% |
| H65_funding_gira_tras_racha ★ | SOL | {"n": 10, "K": 7} | 24 · +0.299 · 2.25 | 8 · -0.173 · 0.44 · 2.3 | — | 0% | descartada | <100 ops train; val ≤ 0; <30 ops val; PF val 0.44; rejilla 0% |
| H15_kama_eficiencia | SOL | {"e": 0.2, "n": 10} | 202 · -0.001 · 1.0 | 69 · -0.194 · 0.66 · 18.3 | — | 17% | descartada | train ≤ 0; val ≤ 0; PF val 0.66; rejilla 17% |
| H71_agresor_persistente ★ | SOL | {"n": 5, "K": 7} | 17 · +0.088 · 1.39 | 11 · -0.201 · 0.61 · 4.0 | — | 0% | descartada | <100 ops train; val ≤ 0; <30 ops val; PF val 0.61; rejilla 0% |
| H86_residuo_sol_btc_sigue ★ | SOL | {"n": 20, "z": 1.0} | 37 · +1.483 · 3.79 | 13 · -0.216 · 0.72 · 7.6 | — | 0% | descartada | <100 ops train; val ≤ 0; <30 ops val; PF val 0.72; rejilla 0% |
| H47_rotacion_diaria_entrada_4h ★ | SOL | {"n": 10} | 101 · +0.115 · 1.23 | 38 · -0.243 · 0.55 · 12.8 | — | 0% | descartada | val ≤ 0; PF val 0.55; rejilla 0% |
| H64_funding_alto_sin_avance ★ | SOL | {"q": 2.0, "K": 7} | 12 · +0.251 · 1.98 | 4 · -0.310 · 0.39 · 1.2 | — | 25% | descartada | <100 ops train; val ≤ 0; <30 ops val; PF val 0.39; rejilla 25% |
| H90_cambio_de_mes ★ | SOL | {"pre": 2, "post": 3} | 43 · +0.343 · 3.53 | 15 · -0.317 · 0.25 · 4.9 | — | 0% | descartada | <100 ops train; val ≤ 0; <30 ops val; PF val 0.25; rejilla 0% |
| H19_pullback_regresion | SOL | {"n": 50, "r2": 0.6} | 101 · +0.389 · 1.88 | 37 · -0.376 · 0.3 · 14.1 | — | 25% | descartada | val ≤ 0; PF val 0.3; rejilla 25% |
| H74_prima_de_varianza ★ | SOL | {"u": 10.0, "K": 10} | 40 · +0.110 · 1.32 | 13 · -0.484 · 0.21 · 6.9 | — | 25% | descartada | <100 ops train; val ≤ 0; <30 ops val; PF val 0.21; rejilla 25% |
| H78_curva_vix ★ | SOL | {"u": 1.0, "K": 10} | 43 · +0.043 · 1.09 | 11 · -0.493 · 0.22 · 7.0 | — | 0% | descartada | <100 ops train; train débil (PF 1.09); val ≤ 0; <30 ops val; PF val 0.22; rejilla 0% |
