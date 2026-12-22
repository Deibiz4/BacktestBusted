# RESULTADOS EN PANEL (rondas 3 y 4, 35 monedas)

**Cómo leer la tabla**
- Misma idea en 35 monedas a la vez, mismos tramos por fecha y mismas puertas que en Solana.
- Última versión de cada hipótesis tras corregir dos fallos:
  - fuga de 1 vela al alinear series horarias;
  - stops optimistas en pares sintéticos.
- «Fechas» = días distintos con entrada en validación: en las macro (VIX, bolsa, DVOL) todas las monedas entran el mismo día.

| Hipótesis | Config. | Train n · R/op · PF | Val n · R/op · PF | Fechas val | Monedas + val | Azar | Veredicto | Test final |
|---|---|---|---|---|---|---|---|---|
| H64_funding_alto_sin_avance | {"q": 2.0, "K": 7} | 470 · -0.045 · 0.88 | 145 · -0.193 · 0.58 | 64 | 9/34 | None | descartada | — |
| H65_funding_gira_tras_racha | {"n": 10, "K": 3} | 659 · -0.022 · 0.89 | 319 · -0.058 · 0.73 | 141 | 13/34 | None | descartada | — |
| H66_subida_pagada_por_cortos | {"n": 14, "K": 10} | 714 · +0.017 · 1.04 | 209 · +0.311 · 2.24 | 95 | 31/33 | 20 | prometedora | — |
| H68_grandes_contra_masa | {"z": 1.0, "K": 7} | 661 · +0.140 · 1.49 | 470 · -0.021 · 0.94 | 259 | 19/32 | None | descartada | — |
| H69_masa_extrema | {"z": 1.5, "K": 7} | 1015 · +0.130 · 1.46 | 611 · +0.035 · 1.11 | 292 | 16/32 | 20 | prometedora | — |
| H70_cuadrante_oi_precio | {"u": 0.03, "K": 5} | 2912 · +0.032 · 1.12 | 1963 · -0.028 · 0.91 | 383 | 12/32 | None | descartada | — |
| H71_agresor_persistente | {"n": 5, "K": 7} | 389 · +0.056 · 1.22 | 212 · -0.057 · 0.84 | 111 | 13/30 | None | descartada | — |
| H74_prima_de_varianza | {"u": 10.0, "K": 5} | 1271 · +0.007 · 1.03 | 481 · -0.383 · 0.19 | 15 | 0/34 | None | descartada | — |
| H75_salto_de_dvol | {"x": 0.1, "lado": 1} | 720 · +0.145 · 1.63 | 133 · -0.017 · 0.94 | 4 | 11/34 | None | descartada | — |
| H76_tras_vencimiento_mensual | {"m": 0.5} | 842 · -0.028 · 0.93 | 357 · +0.034 · 1.08 | 40 | 18/34 | 14 | descartada | — |
| H77_dia_de_panico_en_bolsa | {"x": 0.025, "lado": -1} | 551 · +0.078 · 1.44 | 169 · -0.025 · 0.9 | 5 | 17/34 | None | descartada | — |
| H78_curva_vix | {"u": 1.0, "K": 10} | 1297 · -0.001 · 1.0 | 353 · -0.466 · 0.25 | 13 | 0/34 | None | descartada | — |
| H79_rotacion_tecnologia_defensivos | {"n": 50, "K": 10} | 1464 · +0.211 · 1.67 | 467 · +0.090 · 1.21 | 15 | 22/34 | 13 | prometedora | — |
| H80_fin_de_semana_sin_bolsa | {"x": 1.5} | 1490 · +0.052 · 1.12 | 652 · +0.069 · 1.16 | 58 | 18/34 | 17 | CANDIDATA | 637 · -0.395 · PF 0.35 |
| H81_asimetria_realizada | {"q": 1.0, "K": 3} | 2077 · -0.026 · 0.89 | 662 · -0.098 · 0.63 | 206 | 4/34 | None | descartada | — |
| H83_volumen_arriba_contra_abajo | {"n": 72, "u": 0.6} | 3678 · +0.030 · 1.15 | 1474 · -0.005 · 0.98 | 337 | 17/34 | None | descartada | — |
| H85_residuo_sol_btc_vuelve | {"n": 10, "z": 2.0} | 531 · -0.395 · 0.63 | 183 · -0.140 · 0.82 | 99 | 13/33 | None | descartada | (espejismo: con ejecución conservadora pierde en todos los tramos) |
| H86_residuo_sol_btc_sigue | {"n": 10, "z": 1.0} | 1752 · +0.476 · 1.88 | 731 · +0.234 · 1.41 | 282 | 27/33 | 3 | prometedora | — |
| H90_cambio_de_mes | {"pre": 2, "post": 5} | 1296 · +0.188 · 1.81 | 499 · -0.332 · 0.39 | 15 | 0/34 | None | descartada | — |
| H91_inversa_asimetria_loteria | {"q": 0.5, "K": 7} | 2821 · +0.043 · 1.13 | 1055 · +0.029 · 1.1 | 279 | 22/34 | 18 | prometedora | — |
| H92_asimetria_y_volumen_verde | {"q": 0.5, "u": 0.6} | 1695 · +0.089 · 1.47 | 669 · +0.033 · 1.17 | 191 | 21/34 | 19 | CANDIDATA | 744 · -0.015 · PF 0.94 |
| H93_asimetria_4h_30dias | {"q": 0.5, "K": 7} | 1200 · +0.118 · 1.37 | 403 · +0.185 · 1.64 | 195 | 25/34 | 20 | CANDIDATA | 417 · -0.064 · PF 0.83 |
| H94_volumen_verde_4h | {"n": 36, "u": 0.65} | 7358 · +0.060 · 1.13 | 2774 · +0.136 · 1.29 | 420 | 32/34 | 20 | CANDIDATA | 3048 · -0.007 · PF 0.99 |
| H95_masa_extrema_con_asimetria | {"z": 1.0} | 1252 · +0.135 · 1.47 | 748 · +0.028 · 1.08 | 303 | 18/32 | 16 | prometedora | — |
| H96_residuo_vuelve_par_1h | {"n": 10, "z": 2.0} | 798 · -0.178 · 0.73 | 253 · -0.113 · 0.83 | 108 | 15/33 | None | descartada | — |
