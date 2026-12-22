# Kronos en el ranking semanal — NO PASA (30-oct-2026)

[Kronos](https://github.com/shiyu-coder/Kronos) es un modelo base de velas: un transformer preentrenado con más de 12.000 millones de velas de unas 45 bolsas, publicado en AAAI 2026, licencia MIT. Predice las velas siguientes como un modelo de lenguaje predice palabras.

Script: `scripts/auditoria/kronos_ranking.py`. Resultados: `analisis/kronos_ranking_small_L90_S10.json`. El código de Kronos está en `scratch/ext/Kronos`, fuera de git. Los pesos se bajan de HuggingFace (NeoQuasar).

## Por qué se pudo probar sin trampa
- **Datos no vistos.** El preentrenamiento llega hasta junio de 2024 y los pesos no han cambiado desde el 30-jun-2025. Validación (oct-2024 → oct-2025) y test (oct-2025 → oct-2026) son datos que no ha visto.
- **Configuración fijada antes de ver nada:**
  - Kronos-small, 90 velas diarias de contexto (como el artículo), 7 velas de predicción, T=1, top_p=0,9, 10 trayectorias.
  - Señal: cierre previsto a 7 días / cierre actual − 1.
- **Mismo banco que el modelo semanal propio (Ridge):**
  - 40 monedas por volumen de 91 (incluidas las retiradas);
  - largo-corto K=5 solo con monedas operables en HL;
  - funding real y comisiones;
  - 20 y 500 sorteos al azar.

## Resultado

| Señal | IC val | IC test | L/C K=5 val | L/C K=5 test | Azar (test) |
|---|---|---|---|---|---|
| **Kronos** | +0,006 | +0,009 | −0,03 %/sem | **−0,59 %/sem** | 1/20 |
| Ridge (modelo base) | +0,163 | +0,139 | +0,72 %/sem | +0,69 %/sem | 20/20 |
| Mezcla Ridge + Kronos a partes iguales | +0,114 | +0,101 | +0,42 %/sem | −0,24 %/sem | 5/20 |
| Volatilidad prevista por Kronos (baja = largo) | +0,058 | +0,053 | −0,26 %/sem | −0,75 %/sem | 0/20 |

- **Kronos no ordena las monedas:** el IC es cero en validación y en test.
- **Mezclado con el Ridge, lo empeora.**
- **Lo que predice es la vuelta a la media de 90 días.** Su señal tiene una correlación de −0,49 con la rentabilidad de 28 días.
  - Cuando una moneda está muy por encima de esa media, predice desplomes del 30-60 % en una semana, en todos los caminos.
  - Ejemplo del 7-oct-2024: predijo SUI −53 % y TAO −47 %; en realidad subieron +11 % y +4 %.
  - Probablemente lo aprendió en el preentrenamiento, por normalizar con la ventana que incluía el futuro. Ese fallo existía en su código de ajuste fino (issue #227, corregido en abril de 2026); el del preentrenamiento no es público.

## Qué no se probó y por qué
- **Kronos como filtro de Keltner o Ichimoku.** Su sesgo es justo el contrario a seguir la tendencia: tras una subida fuerte predice caída, así que vetaría las entradas que dan dinero.
- **Ajuste fino.** Hace falta tarjeta gráfica, y su código tenía el fallo de normalización.
- **Vecinos de la configuración** (otro contexto u otro tamaño de modelo). Con el IC en cero en validación y en test, buscar la variante que salga bien sería elegir mirando el resultado.

No repetir sin un motivo nuevo, como un modelo reentrenado con normalización sin fuga.
