# Errores que hacían parecer buenas a estrategias malas

Hasta septiembre de 2026 usé otro método, y muchas estrategias salían «validadas». Casi todas dejaron de serlo al corregir estos fallos. Por eso las fichas de `estrategias/metodo_antiguo/` llevan un aviso.

## 1. Contar los aciertos más grandes de lo que eran

El objetivo se apuntaba como `tp` R en lugar de `tp / sl` R. Con un stop de 2,5 ATR, cada ganadora contaba 2,5 veces de más, mientras que las pérdidas se contaban bien. Estaba en 4 de los 5 optimizadores: CCI, Donchian, Keltner y Squeeze.

- CCI + EMA salía con +1.281 R y 36 de 36 monedas validadas. En la misma ventana, con el motor corregido, el factor de beneficio era 0,88: perdía.
- Detalle: [BUG_R_LABORATORIO_2026_08.md](../analisis/metodo_antiguo/BUG_R_LABORATORIO_2026_08.md).

## 2. Elegir mirando el examen

Los datos «fuera de muestra» se usaban para decidir qué combinación se quedaba. Asian Range probaba 2.160 combinaciones por moneda y solo el 1,0 % pasaba el filtro: eran justo las que se publicaban como validadas. El factor de beneficio mediano de toda su rejilla era 0,78.

## 3. Parámetros distintos para cada moneda

Con 15 o 30 operaciones por moneda, la «mejor» combinación es ruido. En una búsqueda automática por moneda, lo elegido rindió después peor que unos parámetros al azar: percentil 17 de mediana.

- Detalle: [PLANTILLAS_COMUNES_2026_10_02.md](../analisis/PLANTILLAS_COMUNES_2026_10_02.md).

## 4. Un simulador de grid que operaba al revés

Compraba los niveles que estaban por encima del precio y vendía los de debajo, aunque no se hubieran tocado. Con el precio totalmente plano perdía dinero. Se reescribió y se repitió la prueba. Con el simulador correcto tampoco pasa.

- Detalle: [grid_bot_1h_LEEME.md](../analisis/bateria_2026_10/grid_bot_1h_LEEME.md).

## 5. Mirar el futuro sin querer

- **NR7** dio cifras imposibles porque se descartaban las velas que rompían por los dos lados, algo que no se sabe hasta que la vela termina. Corregido, pierde en 4 h.
- **Una idea de volumen en Solana (H94)** parecía la mejor de todas por un desfase de una vela al unir series. Al corregirlo pasó de +0,19 a +0,06 R por operación.

## 6. Precios de salida demasiado optimistas

Una idea sobre la diferencia entre SOL y BTC (H85) superó el test final con un factor de beneficio de 1,69. La serie solo tenía cierres y el stop se daba por ejecutado a un precio que no era realista. Con una ejecución prudente pierde en todos los tramos.

- Detalle: [investigacion/FINAL.md](../investigacion/FINAL.md).

## 7. Contar una operación que sigue abierta

Otra idea de Solana (H26) cumplía el listón gracias a una operación de +7,1 R que aún no se había cerrado cuando acababan los datos. Solo con operaciones cerradas, el factor de beneficio bajaba de 1,49 a 1,17.
