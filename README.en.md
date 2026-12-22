# Backtest Busted: trading strategies put to the test

[Español](README.md) · **English**

**Do the trading strategies you see on YouTube and X actually work?** Here are the full backtests: Bollinger Bands, Golden Cross, MACD, RSI, Ichimoku, SuperTrend, ICT, Order Blocks, Donchian and many more, mostly on crypto and also on forex.

They are all tested the same way: rules written down beforehand, fees included, data that was never used to tune them, and a comparison against random entries. Everything is published, **including what doesn't work, which is almost all of it**.

**[▶ YouTube](https://www.youtube.com/@backtestbusted)** · **[Website](https://backtestbusted.com/)** · **[X](https://x.com/backtestbusted)** · **[Instagram](https://www.instagram.com/backtestbusted/)**

> The strategy sheets, the tester page and the code comments are in Spanish. The [glossary](#spanish-glossary) below is enough to read any results table.

## What you can do here

| I want to… | Where | Coding needed? |
|---|---|---|
| Check whether a strategy works | [Strategy index](estrategias/README.md) | No |
| Understand how they are tested | [How they are tested](#how-they-are-tested) | No |
| Test my own idea | [The tester](#test-your-own-idea) | No, but you need to install Python |
| Re-run a test and check the numbers | [Re-run a test](#re-run-a-test) | No, just three commands |

## Results at a glance

| Block | Tests | Pass the bar |
|---|---:|---:|
| Sheets with the current method (crypto, forex, gold, stocks) | 139 | 4 |
| Forex with per-pair settings | 138 | 9 |
| Standalone studies | 17 | 1 |
| Original research: Solana and 35 coins | 108 | 0 |

The same strategy can count several times if it was tested on different markets or timeframes.

**The 5 that pass outside the per-pair forex study, and their caveats:**

| Strategy | Validation | Test | Watch out for… |
|---|---:|---:|---|
| [Ichimoku, 4h](estrategias/bateria_4h/ichimoku/) | +45 R | +74 R | The same rule on 1h candles does not pass |
| [Donchian 55 + ADX, 1h](estrategias/bateria_1h/donchian_adx/) | +132 R | +70 R | Loses in several training years |
| [SuperTrend AI, 4h](estrategias/supertrend_ai_luxalgo/) | +37 R | +28 R | Drawdown reached 64 R during the test |
| [LRL Map, 4h, BTC only](estrategias/lrl_map/lrl_map_btc/) | +3 R | +9 R | Only 17 trades in the test, and it loses in training |
| [Renko, 1h](estrategias/bateria_1h/renko/) | +81 R | +4 R | Loses in training and barely gains in the test |

Passing the bar **does not mean it will make money**. With hundreds of tests, a few will pass by luck.

## How they are tested

- **Rules first.** Rules, parameter grid and pass criteria are written before seeing any result.
- **Three periods.** Parameters are chosen only on training data (before 2 Oct 2024). Validation (Oct 2024 – Oct 2025) and test (from Oct 2025) are what count.
- **Same parameters for all 32 coins.** Picking the best ones coin by coin mostly finds coincidences. The per-pair forex study is the exception, and it says so.
- **Costs included.** 0.05% per side plus 0.01% funding every 8 hours in crypto, always against the trade.
- **Realistic portfolio.** At most 4 open positions, one per coin.
- **Random control.** The same signals are moved to random moments 20 times. If the strategy doesn't beat almost all of them, the profit comes from the market, not from the signal.

**To pass**, a strategy has to:

1. make money in both validation and test;
2. beat at least 16 of the 20 random draws in both;
3. have at least 70% of its parameter grid profitable in the test;
4. be profitable in at least half of the training years (added on 6 Oct 2026, so the first sheets don't include it).

After that come two or three months of paper trading before any real money.

**Known limits:** the test period has been looked at by hundreds of strategies, the 32 coins are survivors, and the test covers a single market period of 11–12 months. Full details, in Spanish: [method](docs/METODO.md) and [mistakes I made](docs/ERRORES.md).

## Installation

You need [Python](https://www.python.org/downloads/) 3.11 or later and [Git](https://git-scm.com/downloads). Without Git, use the green **Code → Download ZIP** button.

```bash
git clone https://github.com/Deibiz4/BacktestBusted.git
cd BacktestBusted
pip install -r requirements.txt
python scripts/descargar_datos.py --publicado
```

The last command downloads the Binance candles: 32 coins, about 130 MB, a few minutes. No account or API key needed.

## Test your own idea

The tester is a page that runs on your own computer. You write when to enter, where the stop goes and when to exit, and it runs the idea on the 32 coins against the same bar as every other strategy.

```bash
python probador/app.py
```

It opens at `http://127.0.0.1:8765`. Stop it with `Ctrl + C`.

![Strategy tester page](docs/probador.png)

*An example that has just been trained. That profit is training only: it proves nothing until you see validation and test.*

The page and the rule language are in Spanish. Fill in the form, or paste your idea into the **Texto** tab and press **Aplicar a la ficha** (apply):

```yaml
nombre: Moving average cross with RSI     # name
marco: 4H                                 # timeframe: 1D, 4H, 1H or 15M
lados: largos                             # largos = long, cortos = short, ambos = both
largos:
  entrada:                                # entry: all conditions must be true
    - ema(rapida) cruza_arriba ema(50)    # cruza_arriba = crosses above
    - rsi(14) > 50
  salida: ema(rapida) cruza_abajo ema(50) # exit; cruza_abajo = crosses below
stop: 2 * atr(14)                         # stop distance from entry
variables:                                # parameter grid
  rapida: [10, 20, 30]
```

Then press **1 · Entrenar** (train), which shows training results only. Validation and test are revealed with the second button, so you can't tune the idea while looking at the outcome. All options are in the [tester guide](probador/README.md) (Spanish).

## Re-run a test

```bash
python scripts/auditoria/bateria/estrategias_1h.py bollinger
```

- It takes a minute or two and overwrites the strategy sheet and its data in `analisis/`.
- The name is the folder name inside `estrategias/bateria_1h/`: `macd_hist`, `rsi2`, `supertrend`… With no name, it re-runs them all.
- `--publicado`, in the download step, gets candles only up to the date of the original tests. Without it you get data up to today and the numbers change.
- Results are almost identical to the published ones. They can differ slightly because of the last candle, which had not closed at the time, and the random draws.
- For 4h candles, set the environment variable `BATERIA_MARCO=4H` first.
- Forex, stocks and sentiment use other sources (Dukascopy, Yahoo…): see the `datos_*.py` and `descargar_*.py` files in `scripts/auditoria/bateria/`.

## Strategies with a video

Videos are in Spanish.

| Strategy | Result | Data and rules | Video | Web |
|---|---|---|---|---|
| ICT Silver Bullet | 🔴 Fails | [sheet](estrategias/bateria_3/silver_bullet/) | [watch](https://youtu.be/YwhW3VJ59NM) | [page](https://backtestbusted.com/estrategias/ict-silver-bullet/) |
| Asian Range Breakout | 🔴 Fails | [sheet](estrategias/bateria_1h/sesion/) | [watch](https://youtu.be/bu7IwyZbuhU) | [page](https://backtestbusted.com/estrategias/asian-range-breakout/) |
| Daily Donchian (the Turtles) | 🔴 Fails | [sheet](estrategias/donchian_retest_2026_10_07/) | [watch](https://youtu.be/hStJBNkEqT0) | [page](https://backtestbusted.com/estrategias/donchian-d1/) |
| Golden Cross 50/200 | 🔴 Fails | [sheet](estrategias/golden_cross_50_200_d1/) | [watch](https://youtu.be/JykQLBsQTs0) | [page](https://backtestbusted.com/estrategias/golden-cross-50-200/) |
| Bollinger + RSI | 🔴 Fails | [sheet](estrategias/bateria_1h/bollinger/) | [watch](https://youtu.be/5F0WzAm43uY) | [page](https://backtestbusted.com/estrategias/bollinger-rsi-1h/) |
| CCI + EMA | 🔴 Fails | [sheet](estrategias/cci_ema_4h/) | [watch](https://youtu.be/VPjfK9Dv6YE) | [page](https://backtestbusted.com/estrategias/cci-ema-4h/) |

## Folders

| Folder | Contents |
|---|---|
| [`estrategias/`](estrategias/README.md) | One folder per strategy: rules, parameters and results |
| [`estrategias/metodo_antiguo/`](estrategias/metodo_antiguo/README.md) | 96 strategies tested before October 2026, many with Pine Script for TradingView. **Their results are not reliable**; kept for transparency |
| `analisis/` | Full results in JSON: every variant and every coin |
| `scripts/auditoria/bateria/` | The engine (`motor.py`) and the strategy code |
| [`probador/`](probador/README.md) | The page to test ideas without coding |
| [`investigacion/`](investigacion/FINAL.md) | 108 original ideas on Solana and other coins, from hypothesis to final test |
| [`docs/`](docs/METODO.md) | The method and the mistakes |

## Spanish glossary

| Spanish | Meaning |
|---|---|
| R | Amount risked on one trade. If you risk $10 per trade, +5 R is $50 made |
| Entrenamiento / Validación / Test | Training / validation / test periods |
| Operaciones (Ops.) | Number of trades |
| Acierto | Win rate |
| PF (factor de beneficio) | Profit factor: gross profit divided by gross loss |
| Caída máx. | Maximum drawdown |
| Gana al azar (18/20) | Beats random entries in 18 of 20 draws |
| Rejilla + en test | Share of the parameter grid that is profitable in the test |
| Largos / Cortos | Longs / shorts |
| Listón | The bar: the criteria a strategy has to meet |
| ✅ Aprobada, pasa / 🔴 Descartada, no pasa | Passes / fails |

## What is not here

- The parameters and code of my own bots.
- The candles, which the script downloads.
- Some scripts that depend on those. Their sheets have the results, but these tests can't be re-run from this repository alone: Kronos, QuantDinger factors, residual momentum, contrarian volume, and the delisted-coin part of Triple RSI and Williams %R.
- Support for `scripts/metodo_antiguo/`: kept as an archive, it may not run.

## Found a mistake or want to suggest a strategy?

Open an [issue](https://github.com/Deibiz4/BacktestBusted/issues), in English or Spanish. For a mistake, say which sheet or script. For a strategy, say when it enters, where the stop goes and when it exits: the more specific, the easier to test.

## Disclaimer and license

Educational content, with no warranty of any kind. Past results do not guarantee future ones.

[MIT](LICENSE) license: you can use, change and share it as long as you keep the copyright notice. The exceptions are the files listed in [LICENCIAS_TERCEROS.md](LICENCIAS_TERCEROS.md), which do not allow commercial use.
