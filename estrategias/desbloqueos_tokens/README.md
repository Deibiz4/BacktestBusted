# Desbloqueos de tokens (equipo e inversores)

> **Veredicto (5-nov-2026): NO PASA, por poco.** Corto 7 días antes de un desbloqueo de equipo + inversores (≥ 1 % de lo ya desbloqueado), cerrando el mismo día del desbloqueo: positivo en entrenamiento, validación y test. Pero en la validación no gana a ponerse corto en semanas al azar de las mismas monedas (6/20).

- Scripts: `scripts/auditoria/desbloqueos/datos.py` (descarga) y `estudio.py` (prueba).
- Detalle completo: `RESULTADOS.md`.

## Datos
- **Calendario:** el de DefiLlama, gratis (`defillama-datasets.llama.fi/emissions/<token>`). Da la curva diaria de tokens desbloqueados por grupo y su clasificación (insiders = equipo, privateSale = inversores, airdrop, comunidad...).
- **Tokens:** 189 con perpetuo en Binance; precios diarios y funding real de su API pública.
- **Desbloqueos detectados** (equipo + inversores): 1.513 de al menos el 1 %, 878 del 2 % y 258 del 5 %.

## Regla y método
- Corto al cierre del día U−E y cierre al del día U+X, siendo U el día del desbloqueo.
  - E (días antes): 3, 7, 14 o 30.
  - X (días después): 0, 3 o 7.
  - Umbral: 1, 2 o 5 % de lo ya desbloqueado. Son 36 variantes.
- Costes del 0,05 % por lado y funding real; una posición por moneda.
- Control: la misma moneda, el mismo año y la misma duración, entrando en un día al azar (20 sorteos).

## Resultados de la variante elegida en entrenamiento (E = 7, X = 0, ≥ 1 %)

| Tramo | Operaciones | Media | Mediana | Azar (media) | Gana al azar |
|---|---|---|---|---|---|
| Entrenamiento (2020 – oct 2024) | 269 | +1,30 % | +3,37 % | −0,78 % | 20/20 |
| Validación (oct 2024 – oct 2025) | 189 | +0,66 % | +1,77 % | +1,19 % | **6/20** |
| Test (oct 2025 – nov 2026) | 305 | +3,03 % | +4,23 % | +0,69 % | 20/20 |

- El 74 % de las otras variantes son positivas en test. Años de entrenamiento positivos: 3/5 (2020 y 2021, mercado alcista, negativos).
- **Lo que encaja con la teoría:**
  - Cuanto mayor es el desbloqueo, mayor la caída (todos los tramos): menos del 2 %, +1,2 %; del 2 al 5 %, +1,9 %; del 5 al 10 %, +2,1 %; más del 10 %, +3,6 %.
  - El efecto está en la última semana. Ponerse corto 30 días antes pierde mucho, porque se come los rebotes.
- **La pega:** en la validación, las alts cayeron tanto que cualquier corto de 7 días en esas monedas ganaba lo mismo o más.
- **Riesgo:** sin stop, algunas operaciones pierden más del 100 % (el peor caso, −163 % en 7 días). Las medias dependen bastante de las 5 mejores operaciones.
- **Versión cubierta** (corto en la moneda + largo en BTC; elegida E = 7, X = 0, ≥ 5 %): +2,19 / +0,79 / +5,56 % por operación. También falla en validación frente al azar (6/20) y en regularidad por años (2/5).
