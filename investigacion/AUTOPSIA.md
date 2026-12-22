# AUTOPSIA – por qué fallan las estrategias probadas (Solana, dic-2026)

## Fuentes y cómo se ha hecho

**1. Los 145 resultados guardados en `analisis/bateria_2026_10/`.**
Son 32 monedas con cartera de 4 posiciones, más forex y acciones.

**2. Reconstrucción en Solana de 16 familias canónicas,** en velas de 1 h y de 4 h (`autopsia.py` → `autopsia.json`).
- Solo con entrenamiento y validación: el test final no se ha mirado.
- Entrada a la apertura siguiente. Costes de 0,07 % por lado más funding.
- Cada familia usa la salida típica de su tipo:
  - **Tendencia:** stop de 2 ATR y trailing de 3 ATR.
  - **Reversión:** stop de 2 ATR, objetivo de 1,5 ATR y 24 velas de tope.
  - **Volatilidad:** stop de 2 ATR, objetivo de 4 ATR y 48 velas.

**Para cada familia se midió:**
- **La ventaja de la entrada sin salidas:** cuánto se mueve el precio a favor 4, 12, 24 y 48 velas después, en ATR.
- **Cuánto se comen los costes.**
- **Cuántas operaciones llegaron a +1 R y acabaron perdiendo.**
- **Qué parte del recorrido máximo a favor se captura.**
- **Si los stops «tenían razón»:** si 24 velas después el precio iba en contra o no.
- **El resultado por régimen:** ADX, a favor o en contra de la EMA200, volatilidad, sesión, fin de semana, largos y cortos.

Referencia: la ida y vuelta de costes vale **0,095 ATR en 1 h** y **0,045 ATR en 4 h**.

## Resumen en cinco frases

1. **En 1 h, los costes se comen casi toda la ventaja.**
   - La ventaja bruta de las mejores entradas de tendencia en 1 h es de +0,05 a +0,13 R por operación. Los costes restan unos 0,055 R.
   - En 4 h, la misma entrada deja el doble neto.
   - Es el fallo nº 1 de todo lo que se probó en 1 h (47 estrategias de la batería en 1 h; solo 2 pasaron).
2. **La reversión a la media pierde en Solana en TODOS los regímenes,** en 1 h y en 4 h, y no por los costes: ya pierde en bruto.
   - Tras un extremo (RSI2 > 90, z-score > 2, salirse de Bollinger, barrer un mínimo), el precio **sigue** en la misma dirección.
   - Sigue unos 0,04–0,10 ATR en 1 h y 0,11–0,38 ATR en 4 h a 24 velas.
   - **La inversa de estas señales es una señal de continuación.**
3. **La tendencia gana en la entrada y pierde en la salida.**
   - Las entradas de ruptura en 4 h van a favor (Keltner +0,72 ATR a 24 velas, Donchian +0,35).
   - Pero las salidas solo capturan el **35 %** del recorrido máximo a favor.
   - Un **14–18 %** de las operaciones llega a +1 R y acaba en pérdida.
4. **Los stops de las estrategias de tendencia son una moneda al aire:** el 50–57 % de las operaciones que saltan por stop iban a favor 24 velas después.
   - Es decir, el stop de 2 ATR corta operaciones buenas a la mitad de las veces.
   - En reversión pasa lo contrario: solo un 15–25 % de los stops «tenían razón». Ahí el stop acierta, y lo que falla es la idea de fondo.
5. **La tendencia funciona cuando el mercado estaba QUIETO y falla cuando ya estaba en marcha.**
   - En 1 h, las familias de tendencia ganan con ADX < 20 y volatilidad baja.
   - Pierden con ADX > 25 y volatilidad alta, porque entran tarde y se comen el retroceso.
   - En 4 h, en cambio, ADX > 25 a favor de la EMA200 también gana (Donchian, EMA 20/50).

## Por familia (Solana; R por operación neto, entrenamiento + validación)

| Familia | 1 h | 4 h | Entrada (ATR a 24 velas, bruto) 1 h / 4 h | Dónde falla | Pata buena |
|---|---|---|---|---|---|
| Keltner + EMA200 | +0,075 | **+0,213** (PF 1,46) | +0,49 / +0,72 | Volatilidad alta (−0,04 / −0,12), fines de semana, cortos | **Entrada muy buena**; mejor con ADX < 20 (+0,34 / +0,47) y en sesión asiática en 4 h (+0,81) |
| Donchian 20 | +0,012 | +0,116 | +0,02 / +0,35 | ADX > 25 en 1 h (−0,19), volatilidad alta, contra la EMA200 | La entrada en 4 h a favor de la EMA200 (+0,28) |
| Supertrend | −0,039 | −0,026 | −0,10 / +0,26 | Volatilidad alta (−0,26), ADX > 25, fines de semana (−0,52 en 4 h) | Entrada en 4 h; el giro del propio Supertrend como salida es lo que la hunde |
| EMA 20/50 | +0,055 | +0,053 | +0,03 / +0,31 | Volatilidad alta, contra la tendencia | ADX < 20 en 1 h (+0,24); ADX > 25 en 4 h (+0,33) |
| Ichimoku TK | +0,040 | +0,019 | +0,10 / +0,15 | ADX > 25 en 1 h; sesión de Europa en 4 h | Asia y Europa en 1 h (+0,11 / +0,10) |
| MACD | −0,018 | +0,092 | +0,10 / +0,13 | Volatilidad alta, ADX > 25 | En 4 h, ADX < 20 (+0,31) y volatilidad baja (+0,29) |
| ROC 24 (momentum) | −0,019 | −0,007 | +0,01 / +0,12 | Volatilidad alta, sesión de EE. UU. en 4 h | ADX < 20 |
| Squeeze (salida de compresión) | −0,000 | +0,071 | +0,04 / +0,22 | Volatilidad alta en 1 h (−0,24), contra la EMA200 | **Captura el 54–57 %** (la mejor salida); en 4 h gana en todos los regímenes menos contra la EMA |
| RSI2 | −0,065 | −0,066 | **−0,04 / −0,25** | En todos | Ninguna: la **inversa** tiene entrada positiva |
| RSI2 con EMA200 | −0,021 | +0,011 | +0,27 / +0,22 | Rango (ADX < 20) | Con tendencia la entrada sí va a favor, pero el objetivo de 1,5 ATR la corta |
| Bollinger (reentrada) | −0,105 | −0,043 | −0,03 / −0,14 | En todos | Inversa |
| Z-score > 2 (fade) | −0,085 | −0,076 | −0,10 / **−0,38** | En todos | **Inversa** (la más clara en 4 h) |
| Turtle Soup | −0,069 | −0,062 | −0,05 / −0,11 | En todos | Inversa |
| Estocástico | −0,117 | −0,090 | +0,05 / −0,11 | En todos, sobre todo de noche y en fin de semana | — |
| NR7 (ruptura) | −0,088 | −0,057 | −0,07 / −0,13 | En casi todos | Inversa (romper tras NR7 = trampa) |
| Envolvente | −0,122 | −0,137 | +0,06 / −0,06 | En todos | — |

## Según la batería de 145 (32 monedas, cartera)

**Pierden en los tres tramos (−0,05 a −0,26 R por operación).** Son candidatas a señal inversa o a filtro:
- AMD, Bollinger, FVG, KDJ, regresión lineal, oferta y demanda, order blocks (y su oscilador), POC, Turtle Soup, Wyckoff, z-score.
- Silver Bullet, «volume climax reversal», «liquidation cascade proxy», sesión 1 h, Elder 1 h, VWAP 1 h, Sinewave 1 h.

Casi todas son **de giro o de reversión**. Coincide con la reconstrucción en Solana: en cripto, girarse contra el movimiento pierde.

**Ganan en entrenamiento y se caen en el test** (sobreajuste o cambio de régimen en 2025):
- DHVD (+0,13 / +0,14 / −0,14), TRIX-Ulcer, triple compresión, entropía de permutación, «desacople BTC».
- DEMA + Supertrend (+0,45 / +0,42 / +0,01).
- Lo que tienen en común es un parámetro de régimen afinado en 2021-2023.

**Las pocas que pasaron** son de tendencia en 4 h, o en 1 h con filtro:
- Ichimoku 4 h, Donchian + ADX 1 h, Renko 1 h y NR7 breakout (cartera).
- Ninguna es de reversión.

## Qué ataca cada hipótesis (resumen para la fase 2)

| Fallo | Dónde se ve | Idea para atacarlo |
|---|---|---|
| Costes en 1 h | Ventaja bruta de 1 h ≈ costes | Menos operaciones y más largas: marcos de 3 h–12 h, barras por volatilidad o volumen, filtros que quiten el 50 % de las señales peores |
| Reversión que pierde siempre | RSI2, z-score, Bollinger, Turtle Soup | Invertirlas: continuación tras extremo |
| Salidas que regalan el 65 % del recorrido | Tendencia, captura 0,35 | Salidas por tiempo, trailing por volatilidad, salida parcial, la salida del squeeze (captura 0,57) |
| Stops que aciertan la mitad de las veces | Tendencia, stop → acierta 50–57 % | Stops más anchos con menos tamaño, stop por tiempo en vez de por precio, re-entrada tras stop |
| Entrar tarde con volatilidad alta | Tendencia en 1 h con ADX > 25 o volatilidad alta | Filtro de compresión previa; solo rupturas desde quietud |
| Fines de semana | Casi todas peor en finde | Filtro de calendario |
| Asimetría largos/cortos | Largos > cortos en tendencia | Solo largos o tamaño asimétrico (ojo: puede ser la deriva alcista de SOL; el control al azar lo comprobará) |
