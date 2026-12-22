# Momentum residual (151 Trading Strategies, 3.7) — NO PASA (31-oct-2026)

Ordena las monedas por lo que han subido **descontando lo que explican BTC y el conjunto de altcoins**. Es el apartado 3.7 del libro de Kakushadze y Serur. Lo propuso un análisis de Grok sobre el libro; era de las pocas ideas que no se habían probado.

Script: `scripts/auditoria/momentum_residual.py`. Resultados: `analisis/momentum_residual_2026_10_31.json`.

## Cómo se probó
- **Banco del ML Ranking:** cada lunes, las 40 monedas con más volumen de 91 (incluidas las retiradas). Largo-corto K=5 solo con monedas operables en HL, funding real, comisiones y 20/500 sorteos.
- **Señal:**
  - regresión de 180 días de cada moneda sobre BTC y un índice de altcoins;
  - suma de los residuos de F días que acaban S días antes del lunes, dividida por su ruido (Blitz, Huij y Martens).
- **Rejilla:** F de 28, 56 u 84 días; S de 0 o 7. Se eligió **solo con el entrenamiento**: F=84, S=7.

## Resultado

| | IC val | IC test | L/C K=5 val | L/C K=5 test | Azar test |
|---|---|---|---|---|---|
| Momentum residual (F84 S7) | +0,011 | −0,043 | +0,26 %/sem | −0,22 %/sem | percentil 40 |
| Momentum normal (F84 S7) | −0,001 | +0,029 | −0,10 %/sem | +0,14 %/sem | percentil 71 |
| Ridge (modelo base) | +0,163 | +0,139 | +0,72 %/sem | +0,69 %/sem | percentil 97 |
| Ridge + momentum residual | +0,164 | +0,127 | +1,00 %/sem | +0,37 %/sem | percentil 88 |

- **Ya en entrenamiento la señal es casi nula:** IC +0,013, t 1,05.
- **Las 6 variantes de la rejilla pierden en test**, así que no hay vecinos positivos.
- **Añadida al Ridge,** mejora la validación pero empeora el test. No se cambia el modelo base.

No repetir sin datos nuevos.
