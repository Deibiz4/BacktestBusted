# Williams %R + EMA + VWAP en QQQ diario (7-nov-2026): NO PASA

Origen: @QuantifiedStrat, «Williams %R + EMA + VWAP: A Surprisingly Strong QQQ Trading Strategy». Publican un PF de 4,12 en QQQ desde 1999, con un 0,10 % ida y vuelta. Las reglas exactas son de pago.

**Reconstrucción** (`scripts/auditoria/bateria/wr_ema_vwap.py`):
- Solo largos, con señal al cierre y entrada en la apertura siguiente.
- Condiciones de entrada:
  - %R(2/5/10) < −90/−80;
  - EMA 50/200 subiendo;
  - cierre por debajo del VWAP de 10 sesiones en un 0/1/2 %.
- Salida al cierre: %R > −50, %R > −20 o cierre por encima del máximo de ayer, con un tope de 20 sesiones.
- 108 variantes.
- Panel de QQQ + 21 ETFs. Entrenamiento hasta 2012, validación 2013-2019 y test 2020-2026. Comparación con 20 tandas al azar con la misma duración.

**Resultados:**
- **Se parece a lo publicado:** la mejor variante en QQQ entre 1999 y 2026 da un PF de 3,26 con 155 operaciones. Se elige mirando todo el periodo, igual que hace el artículo.
- **Variante elegida en entrenamiento** (%R(10) < −90, EMA 50, VWAP −2 %, salida con %R > −20):

| | Entrenamiento | Validación | Test |
|---|---|---|---|
| QQQ | +1,50 %/op, gana al azar 20/20 | +2,41 %, 20/20 | **−0,17 %, 2/20** |
| Panel | +1,11 %/op, 20/20 | +1,41 %, 20/20 | **+0,35 % frente a +0,52 % del azar, 4/20** |

- **Toda la rejilla:**
  - En validación, el 100 % de las variantes gana al azar.
  - En el test, solo el 66 % lo hace, y la media es de +0,24 %/op frente a +0,20 % del azar.
- **El VWAP no aporta en el test:** con VWAP, +0,24 frente a +0,20 del azar; sin VWAP, +0,20 frente a +0,17.
- **S&P 500 de 1962 a 1992** (datos que nadie ha mirado): −0,02 %/op frente a +0,14 % del azar. Solo el 26 % de las variantes gana al azar.

**Conclusión:** es la reversión a corto plazo de los índices de EE. UU. Funcionó entre 1993 y 2019 y no existía antes. En el test ya apenas se distingue del azar. Es el mismo patrón que Triple RSI (28-oct). No pasa el listón.

## En cripto diario (`scripts/auditoria/bateria/wr_ema_vwap_cripto.py`): NO PASA

Misma rejilla. Costes: 0,05 % por lado más funding del 0,03 % al día. Tramos de cripto: hasta 2-oct-2024, hasta 2-oct-2025 y después.

- **32 monedas:**
  - La elegida (%R(10) < −90, EMA 200, VWAP −2 %, salida con %R > −50) gana bien en entrenamiento (+4,68 %/op, 18/20) y en validación (+4,06 %/op, 20/20).
  - **En el test, −7,69 %/op con 16 operaciones y 0/20 frente al azar.**
  - En el test no hay ninguna variante positiva (0 %); la media de la rejilla es −5,6 %/op frente a −1,1 % del azar.
- **Universo histórico** (191 monedas, incluidas las muertas):
  - Test −5,02 %/op, con 0/20 frente al azar y 0 % de variantes positivas.
  - La comparación con el azar en entrenamiento no vale aquí: las velas de salida a cotización disparan la media del azar.

**Conclusión:** comprar caídas cuando la EMA larga sube funcionó en cripto mientras hubo tendencia alcista (2020-2025). Desde octubre de 2025 cada caída siguió cayendo. Encaja con lo visto en `analisis/CAMBIO_REGIMEN_2025.md`.
