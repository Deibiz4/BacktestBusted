# Las «7 estrategias de la IA para 2027» de @DaviddTech: NO PASA NINGUNA (4-nov-2026)

**Origen.** Tuit de @DaviddTech del 3-nov-2026 (https://x.com/DaviddDotTech/status/2117535201186246853).
- Dice que una IA probó 1.307 configuraciones en 60.845 pruebas estrategia×moneda y que se quedó con 7 (el 0,54 %).
- Cada una va en una sola moneda y en un marco raro: MNT 37m, SEI 45m, ETH 51m, XRP 30m, GALA 2h, AVAX 1h y BTC 76m.
- Da rentabilidades «en vivo» de +115 % a +352 %.
- Todas tienen la misma estructura: un indicador de tendencia, dos confirmaciones, un filtro de volatilidad, un stop en una banda ATR y un riesgo/beneficio fijo.

**Qué se ha probado.**
- Sus scripts de TradingView son de pago (invite-only), así que las reglas exactas no son públicas.
- Se reconstruyeron con las fórmulas públicas de cada indicador, que se han añadido al probador:
  - T3, Jurik, ALMA, Super Smoother;
  - Trendilo, Stiffness, Waddah Attar Explosion, Range Filter;
  - STC, Choppiness, MACD de retraso cero, TDFI y JP Oscillator.
- Las fichas están en `probador/fichas/dt*.yaml` y los informes en `probador/resultados/daviddtech_*`.
- **Cómo se probó:**
  - con el motor y el listón de siempre;
  - en las 32 monedas, no en una sola elegida a posteriori;
  - en 1H, que es lo más parecido a sus marcos, y en 4H;
  - con 9 variantes por marco: periodo × objetivo en R.

## Resultado (variante elegida solo con el entrenamiento)

| | Elegida | Entreno | Validación (vs azar) | Test (vs azar) | Vecinos + en test | Veredicto |
|---|---|---|---|---|---|---|
| 1 Trendilo | 4H n=30, 2 R | +376 R | +30 R (18/20) | −7 R (14/20) | 18 % | 🔴 |
| 2 Stiff Surge (JMA + Range Filter + ADX) | 4H n=28, 3 R | +76 R | −37 R (8/20) | +49 R (19/20) | 35 % | 🔴 |
| 3 Ergo-Flex (Supertrend + WAE) | 1H k=3, 3,5 R | +134 R | −5 R (9/20) | +62 R (20/20) | 82 % | 🔴 |
| 4 StiffTrend (T3 + ADX + Stiffness) | 4H n=5, 3 R | +132 R | −32 R (4/20) | +52 R (19/20) | 35 % | 🔴 |
| 5 JP TrendForce (Trendilo + JP) | 4H n=30, 2 R | +354 R | +63 R (20/20) | −11 R (9/20) | 35 % | 🔴 |
| 6 Supercycle Surge (Super Smoother + STC + CHOP + ADX) | 4H n=80, 2 R | +87 R | +19 R (18/20) | −15 R (5/20) | 12 % | 🔴 |
| 7 AI vs Ninja Turtle (ruptura + T3 + Keltner + MACD 0 + TDFI) | 4H 40 velas, 3 R | +477 R | +52 R (19/20) | +51 R (18/20) | 47 % | 🔴 |

**Por marco:**
- **En 1H pierden seis de las siete.** De sus 54 variantes, 1 es positiva en test. La media del test va de −75 R a −158 R por estrategia: en marcos cortos, comisiones y ruido se comen la señal. Sus marcos (30-76 min) son todavía más cortos.
- **La excepción es Ergo-Flex.** Lleva un stop ancho, de 3,6 ATR, y opera menos. Gana en test con 7 de 9 variantes, pero pierde en validación (−5 R, 9/20 frente al azar).
- **En 4H hay algo de vida**, pero se apaga o no aguanta en validación.

**Lo que más se acerca: n.º 7, AI vs Ninja Turtle, en 4H.**
- Si se mirara solo el 4H, pasaría las puertas 1-4 y la 6: 8 de 9 variantes positivas en test.
- Aun así no es una candidata:
  1. es 1 resultado de 14 pruebas (7 ideas × 2 marcos), y que alguna salga bien ya era de esperar;
  2. es, en el fondo, otra ruptura de tendencia de 4H: se mueve casi igual que las demás de su tipo.

**En sus monedas** (de las que tenemos):
- ETH: −12 R en validación y +6 R en test.
- XRP: −18 R y −2 R.
- AVAX: +1 R y −7 R.
- BTC: −10 R y +8 R.
- MNT, SEI y GALA no están en nuestras 32.

## Por qué no extraña
- **Elegir 7 de 60.845 pruebas garantiza ganadoras por suerte.** Cada una es «la mejor moneda con el mejor marco» de miles de intentos. Con una moneda y un marco hechos a medida (37m, 51m, 76m), no hay vecinos con los que comprobarla.
- **Las cifras «en vivo» no se pueden comprobar.** Además, son las 7 mejores de las que tiene funcionando, que es el mismo sesgo de supervivencia.
- **La estructura es la misma tendencia de siempre** (NNFX), y la batería ya vio que en cripto se apaga desde oct-2025. Los indicadores no cambian eso.

Las reconstrucciones no son sus scripts exactos: un script de pago puede tener retoques que no se ven. Pero si la ventaja depende de esos retoques y de la moneda y el marco exactos, no es una ventaja fiable.
