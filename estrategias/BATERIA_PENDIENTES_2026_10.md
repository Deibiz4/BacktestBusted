# Batería de estrategias pendientes (octubre 2026)

Estrategias clásicas o de la literatura que **nunca se habían probado** en el proyecto, o solo en parte. Se prueban todas con el mismo método y el mismo listón, fijados **antes** de ver ningún resultado. Las reglas exactas de cada una están abajo y no se cambian después de mirar el test.

## Método común

- **Universo:** las 32 monedas de la watchlist que cotizan en Hyperliquid con su nombre (sin MANA, THETA ni HYPE).
- **Datos:** velas de Binance:
  - diario: velas de 4 h agrupadas por día;
  - 4 h: `scratch/data_4h`;
  - 1 h: `scratch/data_1h`.
- **Tramos:**
  - entrenamiento < 2024-10-02;
  - validación hasta 2025-10-02;
  - test después, mirado una sola vez.
- **Parámetros:** comunes a todas las monedas, elegidos **solo con entrenamiento** en una rejilla pequeña declarada abajo.
- **Cartera:** máximo 4 posiciones a la vez y una por moneda. Comisiones de 0,05 % por lado y funding de 0,01 % cada 8 h en contra.
- **Controles:**
  - las mismas señales en momentos al azar del mismo año y moneda (20 sorteos);
  - en las de calendario, ventanas al azar.

**Listón** (`.agents/skills/quant-strategy-audit` + liston del 5-oct-2026). Una estrategia pasa si:
1. es positiva en validación **y** en test;
2. gana al control al azar en ≥ 16 de 20 sorteos (o percentil ≥ 90) en los dos tramos;
3. tiene ≥ 70 % de parámetros vecinos positivos en el test.

Si pasa, después van 2-3 meses en papel.


## Listado

| # | Estrategia | Carpeta | Marco | Reglas (fijadas antes de probar) | Rejilla de entrenamiento | Estado |
|---|---|---|---|---|---|---|
| 1 | IBS (Internal Bar Strength) | `ibs_reversion_d1` | 1D | IBS = (cierre − mín) / (máx − mín). Largo si IBS < u; sale cuando IBS > 0,7 o tras N velas. Variante con corto simétrico (IBS > 1 − u). Stop 2 ATR | u ∈ {0,1; 0,2}, N ∈ {1; 3}, solo largos / ambos | 🔴 Descartada — val -14 R (0/20), test -17 R (3/20), rejilla+ 0 % |
| 2 | RSI(2) de Connors | `rsi2_connors` | 1D y 4H | Largo si RSI(2) < u con cierre > SMA200; sale al cerrar por encima de la SMA5. Corto simétrico (RSI(2) > 100 − u bajo la SMA200; sale bajo la SMA5). Stop 3 ATR; tope de 20 velas | u ∈ {5; 10}, solo largos / ambos | 🔴 Descartada — val +3 R (20/20), test +1 R (20/20), rejilla+ 0 % |
| 3 | Turtle Soup (Raschke) | `turtle_soup` | 1D y 4H | Nuevo mínimo de L velas, cuando el mínimo anterior tiene ≥ 4 velas de antigüedad, y cierre de nuevo por encima de él → largo; stop bajo el mínimo de la vela; salida a K velas o a 2 R. Corto simétrico | L ∈ {20; 55}, K ∈ {5; 10} | 🔴 Descartada — val -31 R (4/20), test -28 R (3/20), rejilla+ 0 % |
| 4 | NR7 (Crabel) | `nr7_breakout` | 1D y 4H | Vela de menor rango de las últimas 7. En la siguiente, entrada en la ruptura de su máximo (largo) o de su mínimo (corto); stop en el otro extremo de la NR7; salida a K velas | K ∈ {3; 5; 10}, con / sin filtro EMA200 | 🔴 Descartada — val +60 R (19/20), test +63 R (19/20), rejilla+ 18 % |
| 5 | Turn of the Month | `turn_of_month_d1` | 1D | Largo desde el cierre del penúltimo día del mes hasta el cierre del día D del mes siguiente | D ∈ {2; 3; 4} | 🔴 Descartada — cesta: val -1.59 % (p32), test -0.22 % (p50) |
| 6 | Anchored VWAP desde un giro | `anchored_vwap` | 4H y 1D | Ancla en el último mínimo de giro (pivote de 10 velas a cada lado). Con cierre > EMA200, largo cuando el mínimo toca el AVWAP y el cierre queda por encima; stop 1 ATR bajo el AVWAP; salida a K velas o a 2 R. Corto simétrico desde máximos de giro | K ∈ {10; 20}, con / sin corto | 🔴 Descartada — val -46 R (8/20), test -5 R (14/20), rejilla+ 43 % |
| 7 | Donchian 55 con filtro ADX | `donchian_adx` | 1D | Ruptura del máximo (mínimo) de 55 días con ADX(14) > a; salida en la ruptura contraria de 20 días o con stop de 2 ATR | a ∈ {20; 25; 30} | 🔴 Descartada — val +17 R (8/20), test +1 R (5/20), rejilla+ 50 % |
| 8 | Fisher Transform (Ehlers) | `ehlers_fisher` | 4H y 1D | Fisher(10) cruza su valor anterior hacia arriba desde < −z → largo; hacia abajo desde > +z → corto; salida en la señal contraria o a 20 velas; stop 2 ATR | z ∈ {1,5; 2,0}, longitud ∈ {10; 20} | 🔴 Descartada — val -2 R (15/20), test -1 R (9/20), rejilla+ 71 % |
| 9 | Even Better Sinewave (Ehlers, ciclo) | `ehlers_sinewave` | 4H y 1D | Onda EBSW (paso alto 40 + super suavizador 10, normalizada). Largo cuando cruza hacia arriba −0,9; corto cuando cruza hacia abajo +0,9; salida en el cruce contrario o a 20 velas; stop 2 ATR | paso alto ∈ {20; 40} | 🔴 Descartada — val -18 R (5/20), test -21 R (8/20), rejilla+ 67 % |
| 10 | MAMA / FAMA (Ehlers) | `ehlers_mama` | 4H y 1D | MAMA cruza por encima de FAMA → largo; por debajo → corto; salida en el cruce contrario; stop 3 ATR | límite rápido ∈ {0,5; 0,3}, lento ∈ {0,05} | 🔴 Descartada — val +11 R (13/20), test +8 R (14/20), rejilla+ 67 % |
| 11 | Variance ratio como régimen | `variance_ratio_regimen` | 1D | VR(q = 5) en 100 días. Si VR > 1 + m: ruptura Donchian 20 (tendencia). Si VR < 1 − m: RSI(2) de Connors (reversión). Si no, nada | m ∈ {0; 0,1} | 🔴 Descartada — val +3 R (5/20), test +4 R (17/20), rejilla+ 0 % |
| 12 | Volume climax reversal | `volume_climax_reversal` | 4H y 1H | Volumen > media + k·σ (50 velas) y mecha en contra ≥ 50 % del rango, tras un movimiento en esa dirección → entrada en reversión; stop en el extremo de la mecha; salida a K velas o a 2 R | k ∈ {2,5; 3}, K ∈ {5; 10} | 🔴 Descartada — val -33 R (3/20), test -31 R (4/20), rejilla+ 0 % |
| 13 | Cascada de liquidaciones (proxy) | `liquidation_cascade_proxy` | 1H y 4H | Caída de las últimas 3 velas > c·ATR, volumen > media + 2,5σ y mecha inferior ≥ 40 % → largo en el rebote; stop bajo el mínimo; salida a K velas. Simétrico en subidas bruscas (corto) | c ∈ {3; 4}, K ∈ {6; 12} | 🔴 Descartada — val -5 R (3/20), test -23 R (0/20), rejilla+ 43 % |
| 14 | Pre-FOMC drift | `pre_fomc` | 1H | Largo desde 24 h antes del comunicado de la Fed (18:00/19:00 UTC) hasta el comunicado. Calendario oficial de la Reserva Federal 2018-2026 | horas antes ∈ {24; 48} | 🔴 Descartada — cesta: val -0.77 % (p42), test -1.34 % (p28) |
| 15 | Vencimiento de opciones cripto (opex) | `opex_cripto` | 1D | Vencimiento mensual de Deribit: último viernes del mes, 08:00 UTC. Largo la semana del vencimiento (lunes → viernes); variante con corto la semana siguiente | con / sin corto | 🔴 Descartada — cesta: val -1.67 % (p32), test -1.06 % (p34) |
| 16 | Efecto pre-festivo | `pre_festivo` | 1D | Largo desde el cierre de 2 días antes hasta el cierre del día anterior a un festivo de la bolsa de EE. UU. (NYSE) | día anterior / dos días antes | 🔴 Descartada — cesta: val -0.06 % (p54), test -1.12 % (p16) |
| 17 | Volatility targeting (capa de riesgo) | `volatility_targeting` | — | Sobre las operaciones de Keltner y CCI: el riesgo de cada operación se multiplica por objetivo / volatilidad de los últimos 30 días del propio bot (entre 0,5 y 1,5). No es una estrategia, es una capa: pasa si mejora rentabilidad/caída en validación y test | objetivo = mediana de entrenamiento | 🔴 Descartada — rentab./caída val 4.78→4.73, test 3.53→3.29 |

## Resultado (5-oct-2026)

**Ninguna de las 17 pasa el listón.**

- **NR7** pareció aprobarse con cifras imposibles, por un error de mirar el futuro en el motor: se descartaban las velas que rompen los dos lados. Corregido, en 4 h pierde y en diario solo 2 de 11 variantes son positivas en test.
- **Pre-FOMC** era muy fuerte en entrenamiento (BTC +1,6 % por reunión, percentil 97) y pierde en test.
- **RSI(2), MAMA y variance ratio** salen positivos pero frágiles: pocas variantes positivas o sin ganar al azar.
- **IBS, Turtle Soup, volume climax y cascadas** pierden también en entrenamiento: en cripto la reversión a la media de corto plazo no funciona.

Detalle de cada una en su carpeta y en `analisis/bateria_2026_10/`.

## Aparte (infraestructura)


## No aplican o sin datos (no se prueban)

- **Regla del 80 % del Market Profile y fade de gaps:** cripto no tiene apertura ni gaps (el del CME ya se probó el 2-oct).
- **Rebalanceo de índices:** en cripto no hay fondos pasivos obligados a comprar en una fecha.
- **Dispersión con opciones y estructura del VIX:** sin histórico de opciones.
- **Ciclos lunares:** folclore.
