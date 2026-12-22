# Backtest Busted: estrategias de trading puestas a prueba

**Español** · [English](README.en.md)

**¿Funcionan de verdad las estrategias de trading que se ven en YouTube y en X?** Aquí están los backtests completos: Bollinger, Golden Cross, MACD, RSI, Ichimoku, SuperTrend, ICT, Order Blocks, Donchian y muchas más, sobre todo en criptomonedas y también en forex.

Todas se prueban igual: reglas escritas de antemano, comisiones incluidas, datos que no se usaron para ajustarlas y comparación con el azar. Se publica todo, **también lo que no funciona, que es casi todo**.

**[▶ YouTube](https://www.youtube.com/@backtestbusted)** · **[Web](https://backtestbusted.com/)** · **[X](https://x.com/backtestbusted)** · **[Instagram](https://www.instagram.com/backtestbusted/)**

## Qué puedes hacer aquí

| Quiero… | Dónde | ¿Hay que programar? |
|---|---|---|
| Saber si una estrategia funciona | [Índice de estrategias](estrategias/README.md) | No |
| Entender cómo se prueban | [El método](docs/METODO.md) | No |
| Probar mi propia idea | [El probador](#probar-tu-propia-idea) | No, pero hay que instalar Python |
| Repetir una prueba y comprobar las cifras | [Repetir una prueba](#repetir-una-prueba) | No, son tres comandos |
| No caer en los mismos errores | [Errores que cometí](docs/ERRORES.md) | No |

## Los resultados, en corto

| Bloque | Pruebas | Pasan el listón |
|---|---:|---:|
| Fichas del método actual (cripto, forex, oro, acciones) | 139 | 4 |
| Forex con configuración por par | 138 | 9 |
| Estudios sueltos | 17 | 1 |
| Investigación propia: Solana y 35 monedas | 108 | 0 |

Una misma estrategia puede contar varias veces si se probó en distintos mercados o velas.

**Las 5 que pasan fuera del estudio de forex por par, y sus peros:**

| Estrategia | Validación | Test | Ojo con… |
|---|---:|---:|---|
| [Ichimoku, 4 h](estrategias/bateria_4h/ichimoku/) | +45 R | +74 R | La misma regla en velas de 1 h no pasa |
| [Donchian 55 + ADX, 1 h](estrategias/bateria_1h/donchian_adx/) | +132 R | +70 R | Pierde en varios años de entrenamiento |
| [SuperTrend AI, 4 h](estrategias/supertrend_ai_luxalgo/) | +37 R | +28 R | En el test llegó a caer 64 R |
| [LRL Map, 4 h, solo BTC](estrategias/lrl_map/lrl_map_btc/) | +3 R | +9 R | Solo 17 operaciones en el test, y pierde en entrenamiento |
| [Renko, 1 h](estrategias/bateria_1h/renko/) | +81 R | +4 R | Pierde en entrenamiento y en el test casi no gana |

Pasar el listón **no quiere decir que vaya a ganar dinero**. Con cientos de pruebas, unas cuantas pasan por suerte.

## Cómo leer una ficha

Cada estrategia tiene su carpeta, con las reglas, los parámetros y los resultados.

- **R:** lo que se arriesga en una operación. Si arriesgas 10 € por operación, +5 R son 50 € ganados y −5 R, 50 € perdidos.
- **Entrenamiento:** los años con los que se eligen los parámetros. Que gane ahí no demuestra nada.
- **Validación y test:** datos posteriores que no se usaron para elegir. Son los que cuentan.
- **Gana al azar (18/20):** en cuántos de 20 sorteos gana la estrategia a operar en momentos al azar. Se piden al menos 16.
- **Rejilla + en test:** qué parte de las otras combinaciones de parámetros también gana. Si solo gana una, es suerte.
- **PF (factor de beneficio):** lo ganado dividido entre lo perdido. Por debajo de 1, pierde.
- **✅ / 🔴:** pasa o no pasa [el listón](docs/METODO.md#el-listón).

## Instalación

Hace falta [Python](https://www.python.org/downloads/) 3.11 o posterior y [Git](https://git-scm.com/downloads). Sin Git también vale: botón verde **Code → Download ZIP**.

```bash
git clone https://github.com/Deibiz4/BacktestBusted.git
cd BacktestBusted
pip install -r requirements.txt
python scripts/descargar_datos.py --publicado
```

El último comando descarga las velas de Binance: 32 monedas, unos 130 MB y unos minutos. No hace falta cuenta ni clave.

## Probar tu propia idea

El probador es una página que se abre en tu ordenador. Escribes cuándo entra, dónde va el stop y cuándo sale, y prueba la idea en las 32 monedas con el mismo listón que las demás.

```bash
python probador/app.py
```

Se abre en `http://127.0.0.1:8765`. Se apaga con `Ctrl + C`.

![Página del probador de estrategias](docs/probador.png)

*Un ejemplo recién entrenado. Esa ganancia es solo del entrenamiento: no demuestra nada hasta ver la validación y el test.*

Puedes rellenar el formulario o pegar la idea en la pestaña **Texto** y pulsar **Aplicar a la ficha**:

```yaml
nombre: Cruce de medias con RSI
marco: 4H
lados: largos
largos:
  entrada:
    - ema(rapida) cruza_arriba ema(50)
    - rsi(14) > 50
  salida: ema(rapida) cruza_abajo ema(50)
stop: 2 * atr(14)
variables:
  rapida: [10, 20, 30]
```

Después pulsa **1 · Entrenar**, que enseña solo el entrenamiento. La validación y el test se ven con el segundo botón, para no ajustar la idea mirando el resultado. Todas las opciones están en la [guía del probador](probador/README.md).

## Repetir una prueba

```bash
python scripts/auditoria/bateria/estrategias_1h.py bollinger
```

- Tarda uno o dos minutos y reescribe la ficha de la estrategia y sus datos en `analisis/`.
- El nombre es el de la carpeta de `estrategias/bateria_1h/`: `macd_hist`, `rsi2`, `supertrend`… Sin nombre, las repite todas.
- `--publicado`, en la descarga, baja las velas hasta la fecha de las pruebas. Sin esa opción llegan hasta hoy y las cifras cambian.
- Las cifras salen casi idénticas a las publicadas. Pueden variar un poco por la última vela, que entonces no había terminado, y por los sorteos al azar.
- Para velas de 4 h, define antes la variable de entorno `BATERIA_MARCO=4H`.
- Forex, acciones y sentimiento usan otras fuentes (Dukascopy, Yahoo…): ver los `datos_*.py` y `descargar_*.py` de `scripts/auditoria/bateria/`.

## Estrategias con vídeo

| Estrategia | Resultado | Datos y reglas | Vídeo | Web |
|---|---|---|---|---|
| ICT Silver Bullet | 🔴 No pasa | [ficha](estrategias/bateria_3/silver_bullet/) | [ver](https://youtu.be/YwhW3VJ59NM) | [página](https://backtestbusted.com/estrategias/ict-silver-bullet/) |
| Asian Range Breakout | 🔴 No pasa | [ficha](estrategias/bateria_1h/sesion/) | [ver](https://youtu.be/bu7IwyZbuhU) | [página](https://backtestbusted.com/estrategias/asian-range-breakout/) |
| Donchian diario (las Tortugas) | 🔴 No pasa | [ficha](estrategias/donchian_retest_2026_10_07/) | [ver](https://youtu.be/hStJBNkEqT0) | [página](https://backtestbusted.com/estrategias/donchian-d1/) |
| Golden Cross 50/200 | 🔴 No pasa | [ficha](estrategias/golden_cross_50_200_d1/) | [ver](https://youtu.be/JykQLBsQTs0) | [página](https://backtestbusted.com/estrategias/golden-cross-50-200/) |
| Bollinger + RSI | 🔴 No pasa | [ficha](estrategias/bateria_1h/bollinger/) | [ver](https://youtu.be/5F0WzAm43uY) | [página](https://backtestbusted.com/estrategias/bollinger-rsi-1h/) |
| CCI + EMA | 🔴 No pasa | [ficha](estrategias/cci_ema_4h/) | [ver](https://youtu.be/VPjfK9Dv6YE) | [página](https://backtestbusted.com/estrategias/cci-ema-4h/) |

## Carpetas

| Carpeta | Qué hay |
|---|---|
| [`estrategias/`](estrategias/README.md) | Una carpeta por estrategia: reglas, parámetros y resultados |
| [`estrategias/metodo_antiguo/`](estrategias/metodo_antiguo/README.md) | 96 estrategias probadas antes de octubre de 2026, muchas con Pine Script para TradingView. **Sus resultados no son fiables**; se guardan por transparencia |
| `analisis/` | Resultados completos en JSON: cada variante y cada moneda |
| `scripts/auditoria/bateria/` | El motor (`motor.py`) y el código de las estrategias |
| [`probador/`](probador/README.md) | La página para probar ideas sin programar |
| [`investigacion/`](investigacion/FINAL.md) | 108 ideas propias en Solana y otras monedas, de la hipótesis al test final |
| [`docs/`](docs/METODO.md) | El método y los errores |

## Qué no está

- Los parámetros y el código de mis bots.
- Las velas, que se descargan con el script.
- Algunos scripts que dependen de lo anterior. Sus fichas tienen los resultados, pero esas pruebas no se pueden repetir solo con este repositorio: Kronos, factores de QuantDinger, momentum residual, contrario con volumen y la parte de monedas ya retiradas de Triple RSI y Williams %R.
- Mantenimiento de `scripts/metodo_antiguo/`: se conserva como archivo y puede no funcionar.

## ¿Has visto un error o quieres proponer una estrategia?

Abre una [issue](https://github.com/Deibiz4/BacktestBusted/issues). Si es un error, di qué ficha o qué script es. Si es una estrategia, cuenta cuándo entra, dónde va el stop y cuándo sale: cuanto más concreta, más fácil de probar.

## Aviso y licencia

Contenido educativo, sin garantía de ningún tipo. Los resultados pasados no aseguran los futuros.

Licencia [MIT](LICENSE): puedes usarlo, cambiarlo y compartirlo manteniendo el aviso de autoría. La excepción son los archivos de [LICENCIAS_TERCEROS.md](LICENCIAS_TERCEROS.md), que no permiten uso comercial.
