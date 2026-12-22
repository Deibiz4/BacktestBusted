# Grid bot neutral 1H: backtest

Prueba del 13-nov-2026, hecha con ayuda de Claude.

**Es una prueba nueva**, porque no existía ninguna con el método común. Las reglas se fijaron en el script antes de ejecutarlo.

**Veredicto: NO APROBADA (BUSTED).**

## 1. Aviso importante: la simulación de agosto tenía un fallo

La idea inicial era usar la simulación nativa (`scripts/divisas/backtest_grid_bot.py` → `simulate_grid_window`) sin cambiar su lógica. **No se ha podido**, porque esa lógica está mal:

- En cada vela «compra» todos los niveles que están **por encima** del cierre anterior, con la condición `lo <= lv and lv > prev_close`, que se cumple siempre.
- Del mismo modo, «vende en corto» todos los niveles que están por debajo.
- Lo hace aunque el precio no llegue a tocarlos.

Para comprobarlo: con el precio plano en 100 y una rejilla del 1 %, sin tocar ningún nivel, abre 4 operaciones fantasma y las cierra todas en pérdida (−1,07 %, −2,04 %, −2,12 % y −1,09 %). Un grid real hace lo contrario: compra por debajo y vende por encima.

**Consecuencia:** las cifras de agosto (0 de 34 monedas validadas, PF medio 0,52) salen de esa simulación errónea y **no deben usarse**, ni siquiera como antecedente.

Aquí se ha escrito un grid correcto. Antes de ejecutarlo se probó con casos de juguete:
- precio plano: 0 operaciones;
- 100 → 99 → 100: un ciclo de +1 escalón;
- caída sin vuelta: cierres forzados;
- mecha dentro de la vela: se procesa en el orden indicado más abajo.

## 2. Comando, versión y datos

- **Comando:** `python scripts/auditoria/bateria/grid_bot.py`. Las reglas completas están en la cabecera del script.
- **Código:**
  - script `grid_bot.py`, SHA-256 `ef4bc4a867ab18756cd613720771c14cb05d188a8d2ade8b981697546acee183`;
  - motor común `motor.py` (solo datos y tramos);
- **Datos:** velas de 1 h de Binance (`scratch/data_1h`, las mismas de la batería de octubre), 32 monedas de la watchlist de Hyperliquid.
  - **Última vela: 2026-08-26 06:00 UTC.** El test va del 2-oct-2025 al 26-ago-2026, unos 11 meses.
  - La primera y la última vela de cada moneda, y el SHA-256 de cada fichero, están en `grid_bot_bateria.json → datos`.
- **Tramos:** entrenamiento < 2024-10-02 ≤ validación < 2025-10-02 ≤ test. En cada corte la rejilla se reinicia, así que ninguna ventana mezcla tramos.

## 3. Reglas del grid

**La rejilla**
- Al empezar cada ventana, el centro P0 es la apertura de su primera vela.
- Hay N niveles por encima y N por debajo de P0, separados un porcentaje fijo de P0.

**Las órdenes**
- Por debajo de P0, una compra límite en cada nivel. Al llenarse, se pone una venta en el nivel de arriba (ciclo largo).
- Por encima de P0, una venta en corto en cada nivel. Al llenarse, se pone una recompra en el nivel de abajo (ciclo corto).
- Al cerrar un ciclo, la orden se repone.
- Fuera de la rejilla no hay órdenes.
- Las órdenes se llenan al precio del nivel cuando el precio lo toca.

**Dentro de cada vela** se supone este recorrido: cierre anterior → apertura → mínimo → máximo → cierre si la vela es verde, o con el máximo antes que el mínimo si es roja.

**Reinicio cada W días:** lo que quede abierto se cierra al cierre de la última vela de la ventana (es un «cierre forzado») y la rejilla se vuelve a centrar.

**Capital**
- Cada moneda tiene una bolsa igual y cada orden mueve 1/N de su bolsa.
- La exposición máxima por moneda es 1 vez su bolsa, con todas las órdenes de un lado llenas.
- La exposición máxima de la cartera es 1 vez el capital total (32 bolsas).

**Costes**
- Comisión del 0,05 % por lado sobre el nominal de cada llenado.
- Funding del 0,01 % cada 8 h, **siempre en contra**, sobre el nominal de cada orden llena mientras sigue abierta. Se cobra en cada cierre horario.
- Un grid neutral nunca tiene a la vez largos y cortos abiertos, así que esto equivale a cobrar sobre el inventario neto. Con esto queda contestado el «[PENDIENTE: confirmar modelo de funding]» del guion.

**Unidad**
- La principal es el **% del capital total de la cartera**, y con ella se elige la combinación.
- Los resultados se **suman sin componer**: cada ventana arranca con su bolsa entera. Un −361 % significa que se habría perdido el capital más de 3 veces; en una cuenta real, se habría quebrado.
- También se da «R» como unidad secundaria. 1 R es el beneficio bruto de un ciclo (separación × tamaño de orden, como en agosto). Ojo: da cifras enormes (−57.800 R) y no es comparable con las R del resto del canal. **Recomiendo no usar R en pantalla.**

**Elección:** las 16 combinaciones de la petición (separación de 0,5, 1, 1,5 o 2 %, con 5 o 10 niveles y reinicio cada 15 o 30 días), comunes a las 32 monedas. Gana la de **mejor resultado neto de la cartera en entrenamiento**.

**Control al azar:** 20 sorteos (semillas 100–119) con la misma combinación. En cada sorteo, el calendario de reinicios se desplaza un desfase al azar (de 1 hora a W días) por moneda y tramo.
- Hay que tenerlo en cuenta al leerlo: un grid no elige momentos de entrada, así que este control solo mide si el calendario importa.
- «Gana al control» compara el neto de la cartera en el tramo.

## 4. Resultados (combinación elegida: separación 2 %, 10 niveles por lado, reinicio cada 15 días)

| Tramo | Operaciones | Ciclos | Cierres forzados | Neto (% capital) | PF | Acierto | Caída máx. (% capital) | Racha máx. de pérdidas | Gana al control | Media del control |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Entrenamiento | 134.254 | 117.093 | 17.161 | **−361,25 %** | 0,654 | 87,9 % | 363,14 % | 127 | 2/20 | −334,43 % |
| Validación | 31.761 | 27.470 | 4.291 | **+4,04 %** | 1,026 | 87,3 % | 47,52 % | 144 | 20/20 | −24,34 % |
| Test | 20.863 | 17.055 | 3.808 | **−19,58 %** | 0,839 | 82,9 % | 25,45 % | 117 | 3/20 | −16,25 % |

- **Por operación (en % de la bolsa de su moneda):** −0,086 % en entrenamiento, +0,004 % en validación y −0,030 % en test.
- **En R** (solo informativo): −0,430, +0,020 y −0,150 R por operación; en total, −57.800,5, +646,0 y −3.132,9 R.
- **Caída máxima:** se mide sobre la curva realizada (resultado acumulado cerrando por orden de hora de salida), en % del capital total. Una operación = un ciclo cerrado o un cierre forzado.
- **Años de entrenamiento positivos: 0 de 5.** Por año: 2020 −100,8 %, 2021 −121,6 %, 2022 −39,6 %, 2023 −82,5 % y 2024 (hasta el 1-oct) −16,8 %.

**¿Por qué acierta tanto y pierde?** (cifras del test)

- Ganancia media de un ciclo cerrado: **+0,191 % de la bolsa**, es decir, +0,95 R: casi un escalón entero menos comisiones.
- Pérdida media de un cierre forzado: **−1,019 % de la bolsa**, unos −5,1 R, más de 5 ciclos. El 93,6 % de los cierres forzados son negativos.
- En total (cifras ya netas de costes): los 17.055 ciclos ganan **+32,5 bolsas** y los 3.808 cierres forzados pierden **−38,8 bolsas**. El saldo es −6,3 bolsas, que sobre 32 bolsas da el −19,58 % del capital.
- Ventanas del test: 417 de 704 (59 %) acaban en positivo. Aun así, el total es negativo, porque las que pierden pierden mucho más.

**¿Dónde se va el dinero?** (en % del capital total)

| Tramo | Antes de costes | Comisiones | Funding | Neto |
|---|---:|---:|---:|---:|
| Entrenamiento | −300,49 % | 42,15 % | 18,61 % | −361,25 % |
| Validación | +18,25 % | 9,95 % | 4,26 % | +4,04 % |
| Test | −9,57 % | 6,51 % | 3,50 % | −19,58 % |

Prueba de sensibilidad, solo informativa (no forma parte del listón): con comisión de maker de 0,015 % por lado en lugar de 0,05 %, el test seguiría en **−15,02 %** y el entrenamiento en −331,75 %. **Ya pierde antes de costes** en entrenamiento y en test; la comisión no es la causa.

## 5. Rejilla completa (neto en % del capital total)

Ordenada por resultado en entrenamiento.

| Combinación | Entrenamiento | Validación | Test | Operaciones test | Acierto test | PF test |
|---|---:|---:|---:|---:|---:|---:|
| **2,0 % · 10 niveles · 15 d (elegida)** | −361,25 % | +4,04 % | −19,58 % | 20.863 | 82,9 % | 0,839 |
| 2,0 % · 10 niveles · 30 d | −408,09 % | −38,41 % | −9,99 % | 17.251 | 87,7 % | 0,899 |
| 2,0 % · 5 niveles · 15 d | −445,69 % | −8,43 % | −40,21 % | 14.216 | 82,8 % | 0,773 |
| 1,5 % · 10 niveles · 15 d | −458,84 % | −12,73 % | −35,64 % | 30.555 | 86,1 % | 0,762 |
| 2,0 % · 5 niveles · 30 d | −477,14 % | −50,35 % | −25,55 % | 10.604 | 87,5 % | 0,807 |
| 1,5 % · 10 niveles · 30 d | −486,59 % | −54,81 % | −23,45 % | 24.076 | 90,0 % | 0,798 |
| 1,5 % · 5 niveles · 15 d | −536,24 % | −23,85 % | −50,41 % | 20.022 | 86,7 % | 0,747 |
| 1,5 % · 5 niveles · 30 d | −547,24 % | −61,47 % | −34,24 % | 14.373 | 90,2 % | 0,762 |
| 1,0 % · 10 niveles · 30 d | −615,81 % | −79,02 % | −41,95 % | 37.314 | 92,7 % | 0,692 |
| 1,0 % · 10 niveles · 15 d | −627,75 % | −44,42 % | −60,75 % | 49.866 | 89,9 % | 0,671 |
| 1,0 % · 5 niveles · 30 d | −672,12 % | −84,68 % | −44,60 % | 22.091 | 93,1 % | 0,715 |
| 1,0 % · 5 niveles · 15 d | −699,90 % | −54,12 % | −66,78 % | 31.421 | 90,7 % | 0,702 |
| 0,5 % · 10 niveles · 30 d | −888,97 % | −140,03 % | −77,81 % | 70.767 | 94,8 % | 0,51 |
| 0,5 % · 5 niveles · 30 d | −928,29 % | −145,44 % | −79,72 % | 39.503 | 95,0 % | 0,532 |
| 0,5 % · 10 niveles · 15 d | −1.002,28 % | −130,00 % | −114,62 % | 99.347 | 93,9 % | 0,498 |
| 0,5 % · 5 niveles · 15 d | −1.061,91 % | −141,53 % | −123,31 % | 55.970 | 94,1 % | 0,51 |

**Vecinas positivas en test: 0 de 15 = 0 %** (la elegida no cuenta). Las 16 combinaciones pierden en entrenamiento y en test. Cuanto más estrecha es la rejilla, más acierta y más pierde.

**Listón: 1 de 3.**
- ① Positiva en validación y test: ✘. Validación +4,04 % ✔, pero test −19,58 % ✘.
- ② Al menos 16/20 frente al control en los dos: ✘. Validación 20/20, test 3/20.
- ③ Al menos el 70 % de las vecinas positivas en test: ✘ (0 %).
- Además, 0 de 5 años de entrenamiento positivos.

Lo único bueno, la validación (+4,04 %), no se repite en test, y ninguna vecina gana en validación salvo esta.

## 6. Por moneda

Están en `grid_bot_bateria.json → por_moneda`: número de operaciones y resultado en entrenamiento y test, en % del capital total.

En test, 8 de 32 monedas acaban en positivo:
- **Mejores:** LTC +0,81 %, SNX +0,78 %, SAND +0,66 %, ALGO +0,53 % y ATOM +0,22 %.
- **Peores:** STX −4,06 %, POL −2,21 %, DYDX −1,89 %, SUI −1,74 % y ARB −1,24 %.

## 7. Ejemplos del test (para el Short 2)

Detalle de todas las ventanas en `grid_bot_1h_ventanas.csv`.

- **Peor ventana (tendencia):** STX, del 13-ago-2026 00:00 al 26-ago-2026 06:00 UTC. Esta ventana se corta en la última vela de los datos, así que dura 13 días y no 15.
  - Arranca en 0,1231 y acaba en 0,2762 (+124 %), con una subida gradual. He revisado las velas y no hay saltos raros; el mayor movimiento en una hora es del 10,4 %.
  - Hace 9 ciclos. Las 10 ventas en corto quedan abiertas y se cierran a la fuerza.
  - Resultado: **−101,5 % de la bolsa de STX** en una sola ventana.
- **Mejor ventana (rango):** DYDX, del 1 al 15-nov-2025. Acaba casi donde empezó (+0,27 %), con 116 ciclos y ningún cierre forzado: **+21,1 % de su bolsa**.
- **Ventana con más ciclos:** NEAR, del 30-may al 13-jun-2026. Baja un −10,5 %, con 119 ciclos y 5 cierres forzados: +21,0 %.

## 8. Ficheros

| Fichero | Qué es | SHA-256 |
|---|---|---|
| `grid_bot_bateria.json` | Todo lo anterior: tramos, controles con sus semillas, rejilla, por moneda, ejemplos y datos | `da33eb74faba67dee2ea1ff54283725ea1aa8b60dcd5923e12a60307c90e199a` |
| `operaciones.csv` | Una fila por ciclo o cierre forzado de la combinación elegida (los tres tramos, 186.878 filas): moneda, tramo, ventana, tipo, dirección, entrada y salida (UTC), precios, nominal, bruto, comisión, funding y neto (en fracción de la bolsa), neto en R, neto y acumulado en % del capital total | `e4ce01af641957273fb0a1ba66ff8e986fafb71d6ed09a17f1b34a5bfc1031d7` |
| `ventanas.csv` | Una fila por ventana: inicio, fin, P0, cierre, cambio %, ciclos, forzados, inventario máximo y neto de la bolsa | `87e19c55f48ea4bc3049d3e88dcd96fe51e635c2b3aeb2bc5aa3a16c08061ca4` |

**Cómo cuadrar:** la suma de `neto_cartera_pct` del CSV por tramo da el neto de la tabla (tolerancia ±0,01 %). Además, en cada tramo, bruto − comisiones − funding = neto.

**Sin Pine:** un grid de órdenes que se reponen no se representa con una estrategia de una sola posición.

No es asesoramiento financiero.
