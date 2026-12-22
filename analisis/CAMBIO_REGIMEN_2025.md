# Qué cambió en el mercado desde octubre de 2025 (7-oct-2026)

Script: `scripts/auditoria/cambio_regimen_2025.py` (resultados en `analisis/cambio_regimen_2025.json`).
Filtro de tendencia: `scripts/auditoria/bateria/filtro_tendencia_posthoc.py`.

## La pregunta

En las baterías de octubre, muchas estrategias ganan en entrenamiento (< oct-2024) y en validación (oct-2024 a oct-2025),
a menudo 20/20 frente al azar, y se hunden en el test (oct-2025 en adelante). Keltner 4H, Ichimoku 4H y CCI aguantan.
¿Qué tiene de distinto este último año?

## Lo que dice el mercado (32 monedas, por semestre)

| Semestre | ATR % 4 h | Seguimiento de rupturas (ATR a 12 velas) | Correlación con BTC | Dispersión 30 d |
|---|---|---|---|---|
| 2021-S1 | 5,4 % | +0,07 | 0,56 | 0,42 |
| 2022-S1 | 3,6 % | +0,24 | 0,75 | 0,16 |
| 2023-S2 | 2,1 % | +0,15 | 0,51 | 0,15 |
| 2024-S2 | 2,8 % | +0,66 | 0,66 | 0,14 |
| 2025-S1 | 2,9 % | −0,02 | 0,75 | 0,13 |
| **2025-S2** | **2,5 %** | **−0,10** | 0,74 | **0,13** |
| **2026-S1** | **2,3 %** | **+0,02** | 0,70 | 0,14 |
| 2026-S2 (jul-oct, incompleto) | **2,0 %** | +0,67 | 0,60 | 0,15 |

1. **La volatilidad está en mínimos históricos:** un ATR del 2,0-2,5 % por vela de 4 h, frente al 3-5 % de 2018-2022.
   Con menos movimiento, las comisiones y el funding pesan más en cada operación.
2. **Las rupturas dejaron de seguir de 2025-S1 a 2026-S1.** Romper un máximo de 20 velas no daba ventaja a 12 velas vista
   (−0,10 a +0,02 ATR), cuando en 2024-S2 daba +0,66. En el verano de 2026 vuelve a funcionar.
3. **Las alts van todas a una:** correlación con BTC de 0,70-0,75 y la dispersión entre monedas más baja de la serie
   (0,13). Hay poco movimiento propio que aprovechar.

## Lo que dicen las estrategias: casi todo se pierde por el lado LARGO

| Estrategia (test, oct-2025 en adelante) | Largos | Cortos |
|---|---|---|
| Keltner 4H (aguanta) | +27,0 R | +37,1 R |
| Ichimoku 4H (aguanta) | +31,2 R | +42,7 R |
| STC + Elder Force (cae) | **−45,8 R** | −0,1 R |
| DHVD (cae) | **−53,4 R** | −19,1 R |
| MomST (cae) | **−29,3 R** | +8,5 R |
| TRIX + Ulcer (cae) | −5,7 R | −23,8 R |

Desde el desplome del 10-oct-2025, las alts caen o van de lado con poca volatilidad. Las estrategias que compran
rupturas o impulsos **sin filtro de tendencia de fondo** se meten una y otra vez en rebotes que no siguen. Keltner (EMA200)
e Ichimoku (la nube) tienen ese filtro: en un mercado bajista apenas compran y ganan con los cortos.

## La comprobación: añadir la EMA200 a las que caen

| Estrategia | Entrenamiento R/op (sin → con) | Validación R (sin → con) | Test R (sin → con) |
|---|---|---|---|
| MomST | +0,073 → +0,095 | +28,0 → +60,8 | −20,8 → **+23,4** |
| Vortex + Laguerre | +0,048 → +0,074 | +18,9 → +57,9 | −11,4 → **+27,5** |
| Aroon + CMF | +0,063 → +0,078 | +32,3 → +16,2 | −3,0 → **+31,5** |
| STC + Elder Force | +0,055 → +0,105 | +40,1 → +6,9 | −45,9 → **+22,2** |
| TRIX + Ulcer | +0,126 → +0,162 | +61,4 → +28,9 | −29,6 → +2,2 |
| Entropía de permutación | +0,043 → +0,026 | +50,3 → +32,1 | −13,4 → −6,0 |
| Triple compresión | +0,033 → +0,069 | +54,3 → +61,8 | −54,2 → −43,6 |
| DHVD | +0,131 → +0,178 | +62,6 → +66,6 | −72,6 → −52,4 |

- **El filtro mejora el R por operación en 7 de 8 incluso en entrenamiento.** No es un truco hecho a medida del test:
  es una regla que ya se justificaba con los datos antiguos.
- Con el listón completo, las 4 que pasan a positivas en test siguen sin aprobar. Ganan al azar en validación y test
  (18-20/20 en casi todas), pero solo el 33-50 % de su rejilla es positiva en test. Como la hipótesis salió de mirar el
  test, aunque pasaran necesitarían papel. Además se solapan con Keltner/Ichimoku, que ya hacen lo mismo con mejores
  números.
- Las que dependen de compresión o de impulso corto (DHVD, triple compresión, entropía) no se arreglan con el filtro.
  Necesitan volatilidad que se expanda, y en 2025-26 la volatilidad no se expandió.

## Reglas que salen de aquí

1. **Toda estrategia de tendencia o ruptura nueva lleva filtro de tendencia de fondo** (EMA200 o equivalente). Queda
   como requisito de diseño en las próximas baterías.
2. **Conviene vigilar la volatilidad de la cartera.** Con un ATR de 4 h por debajo del 2 %, las estrategias de ruptura
   corta pierden por costes. Si sigue bajando, una idea a probar más adelante es dimensionar o pausar según la
   volatilidad del mercado (se probó *vol targeting* el 5-oct y no pasó, pero era otra cosa: escalar el tamaño, no pausar).
3. Keltner e Ichimoku ya cumplen la regla 1, y CCI y RAMP aguantan el test tal como están.

---

# Parte 2 — Terreno nuevo: mercados no cripto del dex xyz de Hyperliquid

Script: `scripts/auditoria/bateria/estrategias_no_cripto.py` (datos: `scripts/auditoria/bateria/datos_no_cripto.py`,
velas de 1 h de Dukascopy desde 2016). Son las reglas aprobadas en cripto **sin tocar**; la rejilla solo recoge vecinos
de su configuración. Mismos tramos y listón.

| Grupo | Estrategia | Entrenamiento | Validación (gana al azar) | Test (gana al azar) | Veredicto |
|---|---|---|---|---|---|
| Índices (S&P 500, Nasdaq 100) | Keltner 4H | −37,8 R | −13,7 R (3/20) | −21,2 R (0/20) | 🔴 |
| | Ichimoku 4H | −7,6 R | −6,0 R (13/20) | −27,2 R (1/20) | 🔴 |
| | Keltner 1H | −77,0 R | −41,6 R (3/20) | −20,6 R (16/20) | 🔴 |
| | MomST + EMA200 | −91,8 R | −21,1 R (3/20) | −39,3 R (0/20) | 🔴 |
| Materias primas (WTI, Brent, oro, plata) | Keltner 4H | −9,9 R | +8,5 R (14/20) | +2,7 R (11/20) | 🔴 |
| | Ichimoku 4H | +39,4 R | −1,8 R (14/20) | +15,9 R (14/20) | 🔴 |
| | Keltner 1H | −224,3 R | −17,7 R (15/20) | +41,0 R (18/20) | 🔴 |
| | MomST + EMA200 | −173,0 R | −14,5 R (5/20) | +16,1 R (11/20) | 🔴 |

- **La ventaja de tendencia es propia de las criptos.** En los índices bursátiles las rupturas se dan la vuelta: el
  mercado de acciones intradía revierte a la media, y los cortos pierden en una tendencia alcista de fondo.
- **Materias primas:** Ichimoku 4H es positiva en entrenamiento y test, pero la validación es plana y no gana al azar lo
  suficiente. No pasa.
- **Acciones sueltas** (NVDA, MU, AMD, INTC, TSLA, META, GOOGL, AAPL y MSFT, desde 2017; AMZN no llegó a bajar):

| Estrategia | Entrenamiento | Validación (gana al azar) | Test (gana al azar) | Veredicto |
|---|---|---|---|---|
| Keltner 4H | +91,4 R | +14,2 R (7/20) | +0,7 R (0/20) | 🔴 |
| Ichimoku 4H | +77,8 R | +9,2 R (10/20) | −11,1 R (3/20) | 🔴 |
| Keltner 1H | +251,7 R | +6,6 R (3/20) | +6,7 R (5/20) | 🔴 |
| MomST + EMA200 | +36,5 R | +16,4 R (16/20) | +4,7 R (3/20) | 🔴 |

  Ganan en positivo, pero **no ganan al azar**: entrar en cualquier momento también ganaba, porque las grandes
  tecnológicas solo han subido desde 2017. No hay ventaja de la señal, solo la subida de fondo del mercado.

## Conclusión de la parte 2

Las reglas de tendencia que funcionan en cripto **no se trasladan** a índices, materias primas ni acciones del dex xyz.
El terreno no cripto de Hyperliquid queda descartado para estas estrategias.
