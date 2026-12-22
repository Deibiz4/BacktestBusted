# HIPÓTESIS (fase 2) – Solana

Formato de cada hipótesis: **idea** · *por qué podría funcionar* · **fallo de la autopsia que ataca** (F1–F7).

**Fallos de la autopsia:**

| Código | Fallo |
|---|---|
| F1 | En 1 h los costes ≈ ventaja |
| F2 | La reversión pierde siempre (el precio sigue tras un extremo) |
| F3 | Las salidas de tendencia capturan solo el 35 % del recorrido |
| F4 | Los stops de tendencia aciertan la mitad de las veces |
| F5 | Entrar tarde con volatilidad o ADX altos |
| F6 | Los fines de semana son peores |
| F7 | Los cortos son peores que los largos |

Las marcadas con ★ son «raras»: alrededor del 40 % del total.

## A. Darle la vuelta a lo que pierde (F2)

- **H01 · Continuación tras z-score extremo (4 h).** Si el cierre está a más de k desviaciones de su media de 20, se entra A FAVOR. Salida por trailing de ATR. · *En cripto, los extremos son flujos forzados (liquidaciones, FOMO) que se alimentan solos. La autopsia lo mide: −0,38 ATR a 24 velas para el que se gira.* · F2
- **H02 · Continuación tras RSI2 extremo con salida por tiempo.** RSI2 > 90 → largo; RSI2 < 10 → corto. Cierre a las K velas, sin objetivo. · *Igual que H01, pero con un oscilador muy corto, que es justo lo que más pierde.* · F2
- **H03 · Barrido que no vuelve (inversa de Turtle Soup).** Si la vela barre el mínimo de 20 y cierra por debajo, corto a favor de la ruptura. Se exige que la vela siguiente NO recupere el nivel. · *La trampa que espera la Turtle Soup falla más de lo que acierta. Exigir confirmación separa la ruptura real de la falsa.* · F2
- **H04 · Inversa de NR7.** Tras la vela más estrecha de 7, si rompe hacia un lado, se opera hacia el lado CONTRARIO. Objetivo corto. · *La autopsia ve −0,13 ATR para la ruptura de NR7 en 4 h: la primera ruptura tras compresión es la falsa.* · F2

## B. Tendencia que sale del silencio (F5)

- **H05 · Donchian desde la quietud.** Donchian 20 en 4 h solo si el percentil de volatilidad de los últimos 6 meses está por debajo de p. · *Las rupturas desde la calma tienen recorrido; las de volatilidad alta llegan tarde.* · F5
- **H06 · Keltner en 3 h con ADX bajo.** Marco poco habitual: más ventaja bruta que 1 h y más operaciones que 4 h. · *Equilibrio entre F1 y el número de operaciones.* · F1 F5
- **H07 · Velas de silencio ★.** Tras N velas de 4 h seguidas con rango < 0,6 ATR, se entra en la dirección del cierre de la primera vela que supere 1 ATR. · *La micro-compresión antes de que el mercado elija lado.* · F5
- **H08 · Barras por volatilidad ★.** Barras que cierran al acumular X % de movimiento absoluto (suma de |rendimientos| de 15 m), con un Donchian 20 encima. · *El reloj no importa en cripto: la barra se adapta a la actividad y quita las horas muertas, así que las señales son más limpias.* · F1 F5

## C. Barras no temporales ★

- **H09 · Heikin Ashi 4 h ★.** Entrada tras 3 velas HA del mismo color sin mecha contraria; salida en la primera vela HA de color contrario. · *HA filtra el ruido de cierre a cierre; la salida por color captura más tramo que un trailing fijo.* · F3
- **H10 · Renko desde velas de 15 m ★.** Ladrillo de k × ATR diario. Entrada tras 2 ladrillos en una dirección después de uno contrario; salida al girar 2 ladrillos. · *Renko solo dibuja cuando hay movimiento: menos operaciones y menos costes.* · F1 F3
- **H11 · Barras de rango ★.** Cada barra recorre X % de máximo a mínimo; ruptura del máximo o mínimo de 20 barras. · *Normaliza la volatilidad: el mismo patrón vale lo mismo en 2021 y en 2025.* · F5
- **H12 · Barras de volumen ★.** Cada barra = V unidades de volumen (≈ 4 h de media); cruce de EMA 10/30. · *El volumen marca el paso de la información; cerca de las noticias se ven más barras.* · F1
- **H13 · Kagi ★.** Reversión del 3 %; largo cuando la línea Kagi rompe el hombro anterior (pasa a yang), corto al pasar a yin. · *Kagi solo cambia con giros significativos, y su salida va pegada al precio.* · F3 F4
- **H14 · Punto y figura ★.** Caja del 1,5 %, giro de 3 cajas; señal de doble techo (compra) o doble suelo (venta). · *Método centenario de rupturas sin tiempo; nunca se ha probado en este proyecto.* · F1 F5

## D. Líneas y niveles

- **H15 · Cambio de pendiente de KAMA con eficiencia alta.** KAMA(10) en 4 h gira y el ratio de eficiencia es > e. · *KAMA se aplana en el ruido y acelera en tendencia: sus giros con eficiencia alta son tendencia limpia.* · F5
- **H16 · Hull MA en 6 h.** Giro de pendiente de la HMA 6 h, solo a favor de la EMA200 de 6 h. · *Hull tiene poco retraso; el 6 h está entre el 4 h y el diario.* · F1
- **H17 · VWAP anclado al día de máximo volumen ★.** Anclar el VWAP a la vela de 1 h de mayor volumen de los últimos 30 días. Cruce del precio sobre ese VWAP → largo. · *El precio medio de quien entró en el pico de actividad es un nivel de dolor o de alivio.* · F2
- **H18 · Aceptación fuera del área de valor ★.** Perfil de volumen de 7 días. Dos cierres de 4 h por encima del VAH → largo; por debajo del VAL → corto. · *La autopsia dice que volver al POC pierde, así que es mejor apostar por que el precio acepta el nuevo nivel.* · F2
- **H19 · Pullback al canal de regresión.** Regresión de 50 velas de 4 h con R² > r. Si el precio toca la línea central desde arriba y la pendiente es positiva → largo. · *En tendencia limpia, el retroceso a la regresión es un buen precio de entrada.* · F4 F5
- **H20 · Ruptura de la fuerza relativa SOL/ETH ★.** Donchian 20 sobre el cociente SOL/ETH en 4 h → largo o corto en SOL. · *El flujo de rotación entre L1 empieza en el cociente antes que en el precio en dólares.* · F5

## E. Temporalidad

- **H21 · Confluencia diario + 4 h.** Donchian 20 en 4 h solo si el diario va en la misma dirección (cierre sobre EMA20 diaria y pendiente positiva). · *Se opera con la marea, no contra ella.* · F5 F7
- **H22 · Donchian en 8 h / 12 h.** Los marcos no estándar mantienen la ventaja con la mitad de costes que en 4 h. · F1
- **H23 · Sesión asiática en 4 h.** Las señales de ruptura solo al cierre de las velas de 00 y 04 UTC. · *El flujo asiático marca la dirección del día en SOL (la autopsia lo ve en Keltner 4 h; ojo, es una idea post-hoc).* · F5
- **H24 · Sin fines de semana.** Familia de tendencia 4 h sin entradas de viernes 20 h a domingo 20 h. · *El fin de semana tiene poca liquidez y rupturas falsas.* · F6
- **H25 · Ruptura del rango del lunes ★.** El rango del lunes (UTC); ruptura de martes a jueves en esa dirección y cierre el domingo. · *Los institucionales colocan posición el lunes y la semana la extiende.* · F1

## F. Combinaciones

- **H26 · Entrada Keltner y salida tipo squeeze.** Entrada Keltner 4 h y salida al cerrar al otro lado de la EMA20. · *La salida del squeeze es la que mejor captura (0,57); se le pone la mejor entrada.* · F3
- **H27 · Conmutador por régimen ★.** Volatilidad baja → ruptura a favor; volatilidad alta → continuación tras extremo (H01). Una sola estrategia que cambia de modo. · *Cada lógica en el régimen donde la autopsia la ve ganar.* · F2 F5
- **H28 · Volver a entrar tras el stop.** Si una operación de tendencia salta por stop y en 6 velas el precio marca un nuevo extremo a favor de la dirección original, se vuelve a entrar. · *El 55 % de los stops tenían razón: es mejor una segunda oportunidad que un stop más ancho.* · F4
- **H29 · BTC adelantado ★.** BTC rompe su Donchian 4 h y SOL todavía no; se entra en SOL en la dirección de BTC. · *SOL tiene beta > 1 con BTC y a veces reacciona tarde.* · F5

## G. Gestión

- **H30 · Salida por tiempo pura.** Entrada Keltner/Donchian 4 h con stop de 2 ATR y cierre a las K velas. · *Si la ventaja de la entrada dura 24–48 velas, el trailing sobra.* · F3
- **H31 · Stop por tiempo en lugar de por precio.** Sin stop normal (solo uno de emergencia de 6 ATR); cierre a las K velas. · *Si la mitad de los stops eran ruido, mejor no tenerlos (con menos tamaño).* · F4
- **H32 · Trailing según régimen.** Multiplicador de trailing = 2 ATR en volatilidad baja y 4 ATR en alta. · *Un trailing fijo es demasiado ancho en calma y demasiado estrecho en tormenta.* · F3
- **H33 · Tamaño por régimen.** Tamaño completo con ADX < 20 y medio con ADX > 25 (R ponderado). · *Se usa la diferencia de régimen de la autopsia sin quitar operaciones.* · F5
- **H34 · Salida parcial en +1 R con el resto en trailing ancho.** · *El 14–18 % de las operaciones llega a +1 R y acaba en pérdida.* · F3

## H. Ideas raras ★

- **H35 · Mechas acumuladas ★.** Suma de mechas inferiores menos superiores en 20 velas de 4 h, normalizada; si es > u, largo. · *Muchas mechas inferiores = alguien absorbe las ventas.* · F2
- **H36 · Autocorrelación como interruptor ★.** La autocorrelación de los rendimientos de 1 h en 7 días > 0 activa las señales de tendencia; si es < 0, no se opera. · *Mide directamente si el mercado está en modo «sigue» o en modo «vuelve».* · F5
- **H37 · Hora del extremo diario ★.** Si el máximo del día se marcó en las últimas 4 h del día y el cierre está en el 20 % alto del rango, largo al día siguiente (y al revés). · *Cerrar fuerte en el extremo es demanda sin agotar.* · F2
- **H38 · Prima de futuros como dirección ★.** Prima perp-spot o funding extremos a favor de la tendencia del precio → continuación (no contraria). · *Por lo visto en F2, el apalancamiento extremo empuja más antes de girar.* · F2
- **H39 · Dimensión fractal ★.** Dimensión fractal de 30 velas < 1,4 (suave) + ruptura → entrada; > 1,6 (ruido) → nada. · *Otra medida de régimen, independiente del ADX.* · F5
- **H40 · Rendimiento nocturno contra diurno ★.** La parte del movimiento de 24 h hecha en la sesión de EE. UU. frente a la asiática; si EE. UU. empuja en la dirección de la tendencia diaria, continuación. · *Separa el flujo institucional del minorista.* · F5

## Ronda del subagente (H56–H63)

Código en `hipotesis_extra.py` (lo importa `bucle.py`). Todas ★. Como mucho 3 parámetros optimizables y ≤ 6 combinaciones. Los datos de futuros (CVD y prima) se recortan en `VAL_FIN` y se agregan con la misma rejilla que las velas (etiqueta = apertura, origen epoch). El CSV de interés abierto (`data_1h_futures_oi`) solo cubre jul-ago 2026 (todo dentro del test), así que no se ha usado.

- **H56 · Absorción de agresores en 6 h ★.** El desequilibrio de compras/ventas agresivas del perpetuo (`taker_buy_base` de `data_1h_futures_cvd`) en z-score de 30 días está por debajo de −k, pero la vela cierra en su 30 % alto → largo (y al revés). Salida a las K velas o stop de 2 ATR. · *Si los agresores venden con fuerza y el precio no cae, hay un comprador pasivo grande que lo absorbe: el lado agresivo queda atrapado.* · F2 F1
- **H57 · Poste de punto y figura en 3 h ★.** Cajas logarítmicas de X % sobre cierres de 3 h, giro de 3 cajas. Se entra a favor cuando la columna en curso llega a L cajas (un «poste» de movimiento vertical). Salida cuando la columna gira, o stop de 3 ATR. · *Es la continuación tras un extremo (F2 al revés) medida sin reloj, y con una salida pegada a la estructura en lugar de un trailing en ATR.* · F2 F3
- **H58 · Rachas en barras de volatilidad ★.** Barras que cierran al acumular X % de movimiento absoluto; N barras seguidas del mismo color → a favor. · *En barras de «misma cantidad de movimiento», una racha es flujo direccional puro, sin el ruido de las horas muertas.* · F1 F2
- **H59 · Ruptura con la prima en contra (6 h) ★.** Donchian n en 6 h solo si la prima perp-spot media de la vela está en el percentil < q de 30 días (para largos; > 1−q para cortos). · *Un máximo nuevo con el perpetuo barato lo empuja el contado y no el apalancamiento: los cortos pagan y quedan atrapados. Es la cara opuesta de H38.* · F5 F2
- **H60 · Empuje de amplitud de la cesta (6 h) ★.** El % de 12 criptos grandes (sin SOL) por encima de su EMA50 de 6 h pasa de ≤ bajo a ≥ alto en K velas (el «breadth thrust» de Zweig, en cripto) → largo en SOL; el empuje bajista → corto. · *Un giro de casi todo el mercado a la vez es flujo de riesgo general, y SOL tiene beta alta.* · F5
- **H61 · Eficiencia dentro de la vela de 6 h ★.** Eficiencia = |cierre − apertura| / suma de |cambios de 1 h| dentro de la vela. Si es > e y el cuerpo > m ATR → a favor. · *Una vela grande hecha en línea recta (sin idas y venidas) es un flujo de un solo lado que no ha terminado; una del mismo tamaño con mucho camino es ruido.* · F2 F1
- **H62 · Barra de volumen que se llena deprisa ★.** Barras de volumen (≈ 4–6 h de media); si una barra se llena en menos tiempo que el percentil q de las 300 anteriores y su cuerpo es > 0,5 ATR → a favor. · *Mide un choque de información por el reloj: el mercado hace en 1 h lo que suele hacer en 4.* · F1 F2
- **H63 · Entropía del volumen horario en 12 h ★.** Entropía de Shannon del reparto del volumen entre las 12 horas de la vela. Si está por debajo del percentil q de 60 días (volumen concentrado en pocas horas), se opera en la dirección de la hora de más volumen, siempre que la vela de 12 h cierre del mismo lado. Salida a las K velas. · *El volumen concentrado es una noticia o una liquidación; la hora clave dice quién ganó.* · F1 F2
