# Re-test honesto — Asian Range Breakout H1 en Forex y Metales (2026-09-02)

## Resumen

La estrategia **funciona**, con 19,7 años de datos de broker y 20/20 años en positivo — pero
**la implementación que corre hoy en producción es la variante que pierde dinero**.

Toda la ventaja está en el precio de entrada. Con una orden stop en reposo en el extremo del
rango: PF OOS 1,14–1,19. Persiguiendo el precio a mercado una vez ya ha roto, que es lo que hace
`mt5_executor_ftmo.py`: PF 0,96 y solo 7 de 20 años en positivo.

## Qué se arregló primero: los datos

Todo el intradía de forex del repo venía de yfinance, que tapa el H1 a 730 días. Cuatro veces nos
ha engañado ya una ventana corta (RAMP, Donchian, Asian Range en cripto, el límite de 1H de
TradingView), y el propio docstring de producción avisaba de que la criba de esta estrategia era
Yahoo 730d y que había que confirmarla con H1 de broker antes de subir tamaño.

Se montó `scratch/descargar_dukascopy_h1.py`: el datafeed público de Dukascopy publica velas
horarias agregadas en ficheros mensuales desde 2003, así que con ~236 peticiones por instrumento
se consiguen 19,7 años de velas BID reales, con mechas fieles (las de Yahoo truncan mechas, lo
que **infravalora los toques de SL** — sesgo optimista justo en una estrategia que entra y sale
por toque de niveles).

Resultado: 12 instrumentos, 2007-01 → 2026-08, ~122.000 velas H1 cada uno.

> Detalle técnico que costó dos intentos: abrir un socket nuevo por petición hace que el host
> corte la conexión cada pocas descargas. Con una sesión `requests` con keep-alive — y tirando el
> pool entero cuando una conexión se envenena — pasa de ~2 meses/minuto a ~100.

## El hallazgo: la ventaja es el fill, no la señal

Se probaron tres formas de entrar, idéntica señal en las tres:

| Modo de entrada | PF IS | PF OOS | Años en positivo |
|---|---|---|---|
| Extremo del rango, filtro EMA sobre la vela **en curso** | 1,21 | 1,20 | 20/20 |
| **Orden stop en el extremo, filtro EMA sobre la vela anterior** | **1,20** | **1,19** | **20/20** |
| A mercado al cierre de la vela que confirma | 0,96 | 0,97 | 7/20 |

La primera fila no es válida: exige que la vela cierre al lado correcto de la EMA200, información
que no existe cuando el precio toca el extremo. Es lo que hace el código de producción al escanear
con la vela en curso.

Lo relevante es que **quitar ese look-ahead no cambia nada** (1,20 → 1,19). La ventaja no era
mirar el futuro. Lo que la destruye es pagar el precio de mercado en vez del nivel: 1,19 → 0,96.

Con 1R = tamaño del rango, entrar a mercado tras la ruptura significa entrar ya dentro del
recorrido, con el SL igual de lejos y el TP igual de cerca. La estrategia deja de tener sentido
geométrico.

## Cómo ejecuta producción hoy

`mt5_executor_ftmo.py:542` — `price = tick.ask if order_type == ORDER_TYPE_BUY else tick.bid`,
enviado con `TRADE_ACTION_DEAL`. Es una **orden a mercado en el momento de la señal**, y el
`entry_price` que calcula `get_signal_asian_range` (el extremo del rango) se descarta.

Es decir: los 5 pares activos (`AR_EURUSD`, `AR_USDJPY`, `AR_NZDUSD`, `AR_GBPUSD`, `AR_AUDUSD`)
están operando la fila de PF 0,96.

**Arreglo**: colocar órdenes pendientes `ORDER_TYPE_BUY_STOP` / `SELL_STOP` en el extremo del
rango a las 07:00 UTC, con el filtro EMA200 leído de la última vela cerrada, y caducidad al final
del día. No es un ajuste de parámetros: es cambiar el tipo de orden.

## Resultados por instrumento (modo ejecutable, OOS 2019-2026)

| Par | | PF IS | n OOS | PF OOS | WR OOS | R OOS | DD OOS | spread/R |
|---|---|---|---|---|---|---|---|---|
| USDJPY | LIVE | 1,41 | 1583 | **1,55** | 51,9% | +310,3 | −8,9R | 3,1% |
| EURJPY | | 1,43 | 1663 | **1,32** | 50,8% | +211,2 | −13,2R | 3,9% |
| XAUUSD | | 1,25 | 1667 | **1,25** | 47,2% | +182,7 | −31,0R | 2,8% |
| GBPJPY | | 1,26 | 1687 | **1,22** | 47,3% | +164,8 | −17,5R | 4,1% |
| EURUSD | LIVE | 1,19 | 1751 | 1,19 | 44,7% | +170,6 | −33,8R | 3,9% |
| AUDUSD | LIVE | 1,29 | 1640 | 1,16 | 48,4% | +102,4 | −19,8R | 3,7% |
| GBPUSD | LIVE | 1,17 | 1753 | 1,14 | 44,0% | +129,2 | −17,8R | 4,2% |
| NZDUSD | LIVE | 1,22 | 1644 | 1,11 | 47,4% | +78,7 | −23,2R | 6,1% |
| USDCHF | | 1,11 | 1802 | 1,08 | 42,1% | +77,8 | −62,5R | 6,7% |
| USDCAD | | 0,99 | 1819 | 1,02 | 42,7% | +23,4 | −50,8R | 6,4% |
| EURGBP | | 1,15 | 1818 | 0,96 | 40,5% | −48,5 | −94,3R | 10,6% |
| XAGUSD | | 0,76 | 1638 | 0,95 | 41,6% | −38,6 | −81,5R | 9,3% |
| **Cartera (12)** | | **1,16** | **20465** | **1,14** | 45,6% | **+1364,0** | −99,2R | |

**20 de 20 años en positivo** en la cartera agregada.

Los cuatro que fallan son exactamente los cuatro de mayor ratio spread/rango (EURGBP 10,6%,
XAGUSD 9,3%, USDCHF 6,7%, USDCAD 6,4%). No hay que ajustar nada para saber cuáles descartar: el
coste relativo lo predice de antemano, que es una razón mecánica y no un filtro sobreajustado a
posteriori.

Dos observaciones sobre el universo actual:

- **EURJPY y GBPJPY no están en producción** y son de los mejores (PF OOS 1,32 y 1,22).
- **XAUUSD estaba retirado** por no existir ningún backtest reproducible que sustentara sus
  cifras. Ahora existe: PF OOS 1,25 sobre 1.667 operaciones, con el mejor ratio spread/rango de
  los doce.

## El límite real: el deslizamiento

Como toda la ventaja es el fill, se probó cuánto coste aguanta (múltiplos del spread base sobre
EURUSD+GBPUSD+XAUUSD):

| Coste | PF OOS | R OOS | Años + |
|---|---|---|---|
| ×1 | 1,19 | +482,5 | 20/20 |
| ×2 | 1,11 | +293,6 | 16/20 |
| ×3 | 1,04 | +104,8 | 14/20 |
| ×4 | 0,97 | −84,0 | 9/20 |

Muere hacia ×4 (≈3,2 pips en EURUSD, ≈1,00 $ en oro). Con cuenta ECN decente estamos en ×1–1,5,
o sea PF 1,15–1,19. Pero **el fill ocurre en la apertura de Londres, que es justo cuando peor
desliza una orden stop**, así que el margen real es más estrecho que el nominal. Este es el número
a vigilar en real, no el PF.

## Metodología

- IS 2007-01 → 2018-12 (12 años) · OOS 2019-01 → 2026-08 (7,7 años). Sin optimización de
  parámetros en ninguno de los dos: se usan los de producción tal cual (rango 00:00-06:59 UTC,
  EMA200, TP 2× rango, hold 16h, máx. 1 operación/día).
- Spread completo de ida y vuelta cobrado en cada operación.
- Dentro de la vela de entrada se comprueba **primero el SL**: si esa misma hora recorre el rango
  entero en contra, se da por perdida. Producción no lo vería hasta el siguiente escaneo.
- Si la vela de confirmación ya cerró más allá del SL, la operación se descarta (nace muerta).

Scripts: `scratch/descargar_dukascopy_h1.py`, `scratch/asian_range_forex_dukascopy.py`.
Operaciones: `scratch/asian_range_forex_dukascopy_{stop,stop_prev,cierre}.csv`.

## Pendiente

1. Cambiar el executor a órdenes stop pendientes. Sin eso, no activar nada.
2. Volver a medir con datos ASK para los cortos (aquí se usa BID para ambos lados; el spread
   cobrado lo compensa de forma aproximada, no exacta).
3. Decidir si se añaden EURJPY, GBPJPY y XAUUSD, y si se retiran NZDUSD (PF 1,11, el más flojo
   de los activos) y los cuatro de spread alto.
