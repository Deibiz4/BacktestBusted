# Tendencia multimercado (time-series momentum)

> **Veredicto (5-nov-2026): NO PASA.** Funcionó muy bien hasta 2008 (+9 %/año sobre la liquidez y Sharpe 0,93 sin costes), pero desde 2009 da ~0 incluso sin costes de financiación. Con el recargo típico de un CFD (2,5 %/año sobre el nocional) pierde ~5 %/año.

Script: `scripts/auditoria/tendencia_multimercado.py`. Resultados: `RESULTADOS_recargo2.5.md` (CFD) y `RESULTADOS_recargo0.md` (futuros, sin recargo).

## Qué se probó

Cada fin de mes, en cada mercado por separado: largo si su rendimiento sobre la liquidez de los últimos L meses es positivo, y corto si es negativo.
- **Rejilla de 24 variantes:** L de 1, 3, 6, 9 o 12 meses, o la mezcla; señal de signo o media; tamaño por volatilidad o igual.
- **Escala:** a un 10 % de volatilidad, fijada en el entrenamiento.

Universo, con datos de 1986 a 2026:
- 5 bolsas y 2 de bonos: fondos Vanguard.
- 7 divisas: FRED, solo el precio, sin carry.
- WTI, Brent y cobre: spot de FRED.
- Oro y plata: futuros de Yahoo desde 2000.

Los rendimientos son en exceso sobre las letras a 3 meses.

## Resultados (la elegida en entrenamiento: 12 meses, signo, tamaño por volatilidad)

| Tramo | Sin recargo (futuros) | Con recargo 2,5 % (CFD) | Siempre largo, sin recargo |
|---|---|---|---|
| Entrenamiento 1987-2008 | +9,2 %/año, Sharpe 0,93 | +4,0 % | +4,8 % |
| Validación 2009-2016 | −0,7 % | −4,6 % | +1,8 % |
| Test 2017-2026 | −0,6 % | −5,3 % | +4,2 % |

- Gana al azar (16-20/20), pero solo porque el azar pierde aún más.
- En el test sin recargo, solo el 29 % de la rejilla es positiva. Con recargo, el 0 %.
- Por grupos, desde 2009 solo aportan algo los bonos. Las divisas pierden; aquí falta el carry, así que esto es aproximado.
- Va en línea con los índices de fondos de tendencia (SG Trend): década plana de 2009 a 2021, salvo años sueltos como 2022.

## Conclusión

- **Con CFD, descartada:** la financiación sobre ~2 veces el nocional se come cualquier ventaja.
- **Con futuros:** sería más barato, pero en 2009-2026 no gana a la liquidez y queda por debajo de simplemente estar largo.
