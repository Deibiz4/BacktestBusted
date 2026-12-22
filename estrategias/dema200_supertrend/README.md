# DEMA 200 + SuperTrend (12, 3), solo largos

> **Veredicto (28-10-2026): 🔴 DESCARTADA tal como se vende.** En acciones gana dinero, pero casi lo mismo que entrar al azar con la misma duración. En cripto pierde en el test.

Probada el 28-oct-2026. El anuncio: Ebix (Nasdaq) en velas de 45 min, «100 operaciones en 3 meses y +130 %», sin comisiones ni comparación con el azar.

## Reglas (las del anuncio)

- **Filtro:** solo largos, y solo si el cierre está por encima de la DEMA de 200.
- **Entrada:** al cierre de la vela en que el SuperTrend de KivancOzbilgic (ATR 12 de Wilder, multiplicador 3, sobre hl2) pasa a alcista («Buy»).
- **Stop:** fijo, en la línea del SuperTrend de la vela de la señal. Si la vela abre por debajo (hueco de la noche), sale a la apertura.
- **Salida:** al cierre de la vela en que el SuperTrend pasa a bajista («Sell»). No hay objetivo.

## Método

- **Tramos** del motor de la batería: entrenamiento < 2024-10-02 ≤ validación < 2025-10-02 ≤ test.
- **Costes:** 0,05 % por lado. En cripto, además, funding de 0,01 % cada 8 h. Stop mínimo del 0,3 % del precio.
- **Cartera:** como mucho 4 posiciones a la vez y una por valor («cupo 4»). También se da «todas» (sin tope), que con 100 valores depende menos de qué señal llega antes.
- **Control:** cada operación se mueve a una vela al azar del mismo valor, año y tramo. Mantiene el stop medido en ATR y **la misma duración**, así que el azar también cobra la subida de fondo de las acciones. Se hacen 20 sorteos.
- **Rejilla:** ATR 10/12/14 × multiplicador 2,5/3/3,5 × DEMA 150/200/250, y en cripto también el marco de 30/45/60 min. Se da la configuración exacta del anuncio y la mejor en entrenamiento.

## Datos

| Mercado | Valores | Velas | Periodo |
|---|---|---|---|
| `acciones_1h` | NVDA, MU, AMD, INTC, TSLA, META, GOOGL, AAPL, MSFT (Dukascopy) | 1 h | 2017-01 → 2026-09 |
| `acciones_yf` | 108 acciones de EE. UU.: Nasdaq-100 y 12 del S&P 500 de otros sectores (Yahoo) | 1 h | 2023-11 → 2026-10 |
| `cripto` | las 32 monedas de la watchlist (Binance, 15 min agrupadas) | 30/45/60 min | 2020-10 → 2026-09 |

- **Acciones en 45 min:** no hay velas de 45 min de acciones con años de historia. Yahoo solo da 60 días por debajo de 1 h. De Dukascopy habría que bajar un fichero de 1 minuto por día y acción, unos 25.400, y el 28-oct limitó la velocidad a 10-35 s por fichero. El script `scripts/auditoria/bateria/datos_acciones_1m.py` queda listo para bajarlo otro día. Se usa 1 h, el marco vecino.
- **Splits:** Dukascopy **no ajusta los splits**: NVDA 4:1 y 10:1, TSLA 5:1 y 3:1, GOOGL 20:1 y AAPL 4:1 salen como caídas del 75-95 % en un día. Aquí se corrigen (`ajustar_splits`). Ojo: `estrategias_no_cripto.py` (7-oct) usó esos datos sin ajustar.

## Resultados

### Acciones, 9 tecnológicas grandes, 1 h

| Configuración | Tramo | Ops (cupo 4) | R | R/op | Gana al azar (cupo 4 / todas) |
|---|---|---|---|---|---|
| **Exacta** (ATR 12, ×3, DEMA 200) | Entrenamiento | 772 | +113,9 | +0,148 | 18/20 · 20/20 |
| | Validación | 118 | +46,4 | +0,393 | 17/20 · 17/20 |
| | Test | 127 | +17,0 | +0,134 | **14/20** · 16/20 |
| Elegida en entrenamiento (ATR 14, ×2,5, DEMA 150) | Entrenamiento | 969 | +187,3 | +0,193 | 20/20 · 20/20 |
| | Validación | 142 | +56,2 | +0,396 | 19/20 · 19/20 |
| | Test | 153 | +25,7 | +0,168 | **15/20** · 19/20 |

- Rejilla positiva en test: 100 %. Años de entrenamiento positivos: 7/8 la exacta y 6/8 la elegida.
- **Concentración:** el test de la exacta (+27 R sin tope) sale de AMD, MU y MSFT. Sin esas tres queda en +1,4 R; la elegida, en −3,2 R.

### Acciones, 108 valores, 1 h (Yahoo)

Con 108 valores, el «cupo 4» depende de qué señal llega primero: la exacta da −20,8 R en validación (0/20) y +31,1 R en test (20/20). Por eso aquí se mira «todas».

| Configuración | Tramo | Ops | R | %/op | R/op | Azar R/op | Gana al azar |
|---|---|---|---|---|---|---|---|
| **Exacta** | Validación | 1.637 | +138,0 | +0,45 % | +0,084 | +0,065 | 15/20 |
| | Test | 1.919 | +52,2 | +0,17 % | +0,027 | +0,023 | **11/20** |
| Elegida en las 9 de Dukascopy | Validación | 2.045 | +111,1 | +0,28 % | +0,054 | +0,028 | 18/20 |
| | Test | 2.392 | +93,5 | +0,10 % | +0,039 | −0,003 | 20/20 |

- La exacta, con 108 valores, **no se distingue del azar**: 11/20 en el test.
- La elegida sí le gana al azar, pero por unos +0,03-0,04 R por operación: una décima de punto por operación ya con costes. Con su cupo 4 pierde −26,8 R en validación (0/20). La operación mediana pierde un 1,0-1,3 %, y lo bueno sale de unas pocas que suben mucho.

### Cripto, 32 monedas, 30/45/60 min

| Configuración | Tramo | Ops (cupo 4) | R | R/op | Azar R/op | Gana al azar | Todas: R |
|---|---|---|---|---|---|---|---|
| **Exacta** (45 min, ATR 12, ×3, DEMA 200) | Entrenamiento | 2.820 | +10,8 | +0,004 | −0,023 | 20/20 | +499,8 |
| | Validación | 698 | +98,0 | +0,141 | −0,015 | 20/20 | +391,6 |
| | Test | 786 | **−17,6** | −0,022 | −0,059 | 19/20 | **−179,9** |
| Elegida en entrenamiento (45 min, ATR 10, ×3,5, DEMA 250) | Entrenamiento | 2.190 | +170,1 | +0,078 | −0,020 | 20/20 | +677,8 |
| | Validación | 541 | +46,2 | +0,085 | −0,004 | 20/20 | +318,7 |
| | Test | 618 | **−20,6** | −0,033 | −0,061 | 17/20 | **−57,4** |

- **Rejilla positiva en test: solo el 12 %.** Años de entrenamiento positivos: 2/5 la exacta (2022 da −90 R) y 3/5 la elegida.
- Le gana al azar porque el azar, con comisiones y funding, pierde todavía más. Pero el listón pide además ganar dinero, y en el test (desde oct-2025) pierde.

### El anuncio frente a los datos

- **«100 operaciones en 3 meses»:** con estas reglas, una acción da de mediana **4 operaciones en 3 meses** en 1 h, y como mucho 10. En cripto a 45 min salen 24 de mediana y como mucho 40. Las 100 del anuncio no cuadran con las reglas.
- **«+130 % en 3 meses»:** metiendo todo el capital en cada operación de una sola acción, la mejor de 2.865 ventanas de 3 meses fue +153 % (ARM, desde mar-2026). La mediana fue −0,3 % y solo el 48 % de las ventanas terminó en positivo. En las 9 de Dukascopy, en 10 años, la mejor fue +72,7 % (TSLA, dic-2019). Un +130 % es la ventana de la suerte, no lo normal.
- **Ebix:** quebró en diciembre de 2023 y no está en Dukascopy ni en Yahoo intradía, así que no se puede repetir su gráfico.

## Ficheros

- `scripts/auditoria/bateria/dema200_supertrend.py`: la prueba (`acciones_1h`, `acciones_yf`, `acciones_min`, `cripto`).
- `scripts/auditoria/bateria/datos_acciones_1m.py`: descarga de las velas de 1 min de Dukascopy, que se agrupan en 30, 45 y 60 min alineadas a las 09:30 de Nueva York.
- `analisis/bateria_2026_10/dema200_supertrend_<mercado>.json`: resultados completos, con la rejilla.
