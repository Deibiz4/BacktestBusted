# Triple RSI (QuantifiedStrategies), diario, solo largos

> **Veredicto (28-10-2026): 🔴 DESCARTADA.**
> - **Índices de bolsa:** hay algo real desde los años 90, y no solo en SPY. Pero antes de 1993 no funcionaba, cada década gana menos y la validación sale negativa.
> - **Cripto:** en las 32 monedas de la watchlist pasa por los pelos, pero en las 159 monedas restantes pierde en el test.

Probada el 28-oct-2026. Lo que se vende: 83 operaciones en SPY desde 1993, un 90 % de acierto y +1,4 % por operación. Backtest en Amibroker, sin control al azar y sin separar entrenamiento y test.

## Reglas

- **Entrada** al cierre si se cumplen las cuatro:
  - el RSI(5) está por debajo de 30;
  - el RSI baja 3 días seguidos;
  - hace 3 días el RSI estaba por debajo de 60;
  - el cierre está por encima de la media de 200 días.
- **Salida** al cierre del primer día con el RSI(5) por encima de 50.
- **Sin stop.**
- RSI de Wilder.
- **Costes:** 0,05 % por lado. En cripto, además, funding de 0,01 % cada 8 h.

## Método

- **Dos controles al azar,** de 20 sorteos cada uno:
  - *Azar:* cada operación se mueve a un día al azar del mismo mercado, año y tramo, con la misma duración.
  - *Azar en tendencia:* igual, pero solo entre los días con el cierre por encima de la media de 200. Así se separa lo que aporta el RSI de lo que da simplemente estar comprado cuando el mercado sube.
- **Rejilla:** RSI 4/5/6 × entrada 25/30/35 × salida 45/50/55 × media 150/200/250. Son 81 variantes.
- **Tramos del listón:** entrenamiento < 2024-10-02 ≤ validación < 2025-10-02 ≤ test.
- **Datos:**
  - Yahoo diario, ajustado por dividendos: SPY, ^GSPC, 17 índices del mundo y los 9 sectores SPDR.
  - Binance 4 h agrupadas a diario: las 32 de la watchlist y el universo histórico de 195 monedas.

## Resultados

### A. Réplica en SPY (feb-1994 → oct-2026, todo el capital en cada operación)

| | Triple RSI | Comprar y mantener |
|---|---|---|
| Operaciones | 90 (89 % de acierto, +1,29 % de media) | — |
| Rentabilidad anual | **3,5 %** | 10,9 % |
| Tiempo dentro | 5,1 % de los días | 100 % |
| Caída máxima | 13,8 % | 55,2 % |
| Peor operación | −7,5 % (jul-2011, 18 días); llegó a ir −13,8 % | — |

- La réplica sale como la anuncian (83 operaciones, 90 % y +1,4 %).
- **Por décadas** la media baja: +1,82 % en los 90, +1,58 % en los 2000, +1,12 % en los 2010 y +0,82 % en los 2020, con el acierto pasando del 89-94 % al 76 %.

### B. S&P 500 de 1950 a 1992: años que su backtest no usa

| Operaciones | Acierto | Media | Peor | Azar | Azar en tendencia | Rejilla positiva |
|---|---|---|---|---|---|---|
| 143 | 66 % | **−0,10 %** | −19,2 % (oct-1987) | +0,18 % (gana 2/20) | +0,05 % (3/20) | 14 % |

Por décadas: 1950 +0,23 %, 1960 −0,78 %, 1970 −0,34 %, 1980 +0,10 %. **Antes de los 90 no funcionaba.**

### C. 26 mercados que no son SPY (17 índices del mundo y los 9 sectores del S&P 500)

| Tramo | Ops | Acierto | Media | Azar | Azar en tendencia |
|---|---|---|---|---|---|
| Todo su histórico | 2.540 | 73 % | +0,42 % | +0,15 % (20/20) | −0,01 % (20/20) |
| — antes de 1993 | 279 | 62 % | **−0,54 %** | | |
| — desde 1993 | 2.261 | 74 % | +0,54 % | | |
| Validación (oct-24 → oct-25) | 76 | 61 % | **−0,31 %** | +0,11 % (0/20) | −0,30 % (12/20) |
| Test (oct-25 → oct-26) | 107 | 72 % | +0,55 % | +0,12 % (18/20) | +0,04 % (19/20) |

- **Por décadas:** 1970 −0,59 %, 1980 −0,50 %, 1990 +0,44 %, 2000 +0,69 %, 2010 +0,60 % y **2020 +0,20 %**.
- La rejilla es positiva en el test al 100 %.
- **Sin stop:** las peores son XLF −28,6 % y XLI −28,3 % (feb-2020), ^IXIC −25,2 % (oct-1987) y ^GDAXI −24,3 % (feb-2020).
- La validación negativa la marcan las compras de diciembre de 2024 (15 operaciones, −1,6 % de media) y las de febrero y marzo de 2025 (15 operaciones, entre −2,2 % y −3,8 % de media), antes del desplome de abril.

### D. Cripto en diario

| Universo | Configuración | Validación | Test | Rejilla + en test |
|---|---|---|---|---|
| 32 de la watchlist | Exacta | +0,69 %/op, 103 ops (azar 6/20) | +2,70 %, 24 ops (19/20) | 92 % |
| 32 de la watchlist | Elegida (RSI 4, < 35, > 50, media 250) | +2,04 %, 131 ops (16/20 · 20/20) | +1,76 %, 29 ops (19/20 · 20/20) | 92 % |
| **159 fuera de las 32** | Exacta | +2,13 % (17/20) | **−3,06 %**, 45 ops (4/20) | **5 %** |
| **159 fuera de las 32** | La elegida en las 32 | +2,38 % (19/20) | **−3,42 %**, 56 ops (1/20) | **5 %** |

- En las 32, la elegida cumple el listón por los pelos: 16/20 en validación y solo 29 operaciones en el test, de 20 días distintos.
- Pero las 32 son supervivientes: la watchlist se eligió en 2026. En las otras 159, con las mismas reglas, el test pierde y solo el 5 % de la rejilla es positivo.
- **Sin stop:** LUNA, comprada el 7-may-2022, perdió un **−98,4 %**. También RAY −60 %, KAITO −59 %, SNX −56 % y WAVES −50 %.

## Conclusión

- **Índices:** la reversión a la media de corto plazo existe desde los 90 en muchos índices y en los sectores, no solo en SPY. Le gana a los dos controles al azar en todo su histórico.
- **Pero no pasa el listón:**
  - antes de 1993 perdía;
  - la ventaja se ha encogido de +0,6-0,7 % a +0,2 % por operación en los 2020;
  - la validación sale negativa.
- **Como sistema en SPY:** da un 3,5 % al año estando dentro solo el 5 % del tiempo. Su valor sería como complemento, no como estrategia principal.
- **Cripto:** en las 32 parece que funciona y en el resto no, así que no es una ventaja.
- **El 90 % de acierto es real, pero esconde las colas:** sin stop, una sola operación puede perder un 20-30 % en un índice y casi todo en una moneda.

## Ficheros

- `scripts/auditoria/bateria/triple_rsi.py`: la prueba completa.
- `analisis/bateria_2026_10/triple_rsi.json`: resultados completos, con la rejilla, por mercado, por década y las peores operaciones.
