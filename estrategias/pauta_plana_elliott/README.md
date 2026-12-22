# Pauta plana de Elliott (David Trullàs)

> **Veredicto (5-nov-2026): NO PASA** en ninguno de los tres mercados.

Script: `scripts/auditoria/trullas/pauta_plana.py`. Resultado: `resultado.json`.

## Regla, tal como la explica «Elliott Wave Flat Pattern»

- **Contexto:** tendencia alcista con máximo 0 y una corrección en tres tramos: A cae, B rebota sin superar 0, C cae y termina cerca de A.
- **Entrada:** larga al romper la línea que une 0 con B.
- **Stop:** en el mínimo de C.
- **Objetivo:** él lo deja a cada uno; aquí se prueban 2 R y 3 R.

**Cómo se pasa a reglas:**
- Giros con un zigzag de k ATR (k = 2, 3 o 4).
- B rebota al menos el 38,2 % de A.
- C debe llegar a la zona de A (±38,2 % del tramo A).
- Filtro EMA200 opcional y espejo bajista opcional.
- Rejilla de 24 variantes, cupo 4, costes y control al azar del motor de la batería.

## Resultados (variante elegida en entrenamiento)

| Mercado | Train R/op | Val R/op (azar) | Test R/op (azar) | Por qué no pasa |
|---|---|---|---|---|
| 32 criptos 4H | +0,12 (20/20) | +0,10 (16/20) | **−0,20** (3/20) | Se hunde en el test |
| 32 criptos 1D | +0,36 (20/20) | −0,00 (7/20) | +0,02 (17/20) | Nula en validación y test |
| ~95 acciones EE. UU. 1D (2000-2026) | +0,19 (9/20) | +0,26 (18/20) | +0,07 (5/20) | Gana, pero igual que comprar en días al azar: es la subida de las acciones, no la figura |

Es el patrón de siempre: bien en entrenamiento y nada en datos nuevos. En acciones, cualquier largo gana porque el mercado sube, y la figura no añade nada sobre eso.
