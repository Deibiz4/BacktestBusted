# SuperTrend AI (Clustering) de LuxAlgo

> **Veredicto (5-nov-2026): PASA el listón en 4H, solo largos** (memoria 20, sin nota mínima). Falta la puerta 5: 2-3 meses en papel. En diario y en 1 h no pasa.

- **Réplica:** `scripts/auditoria/supertrend_ai.py`, comprobada línea a línea contra el código público de LuxAlgo.
- **Comprobaciones:** `scripts/auditoria/supertrend_ai_control.py`.

## Qué hace el indicador
1. Calcula 9 SuperTrends a la vez (ATR 10; factores de 1 a 5, de 0,5 en 0,5).
2. Mide su rendimiento reciente: una media exponencial, con la «memoria» como periodo.
3. Los agrupa con k-means en tres grupos (mejores, medios y peores) y usa la media de factores del grupo «Best».
4. Da a cada giro una nota de 0 a 10: qué parte del movimiento reciente capturaba el grupo ganador.

## Estrategia probada
- Largo al girar al alza (y corto al girar a la baja en la variante «ambos»), al cierre de la vela.
- Stop en la línea del SuperTrend y salida cuando vuelve a girar.
- Motor de la batería: 32 monedas, cupo 4, costes y funding.

## Resultado (4H, la variante elegida en entrenamiento)

| Tramo | Operaciones | R/op | Azar | Gana al azar |
|---|---|---|---|---|
| Entrenamiento (hasta oct 2024) | 1.497 | +0,304 | +0,066 | 20/20 |
| Validación (oct 2024 – oct 2025) | 268 | +0,140 | +0,018 | 20/20 |
| Test (oct 2025 – oct 2026) | 287 | +0,098 | −0,019 | 20/20 |

- El 100 % de las otras 11 variantes gana en test. Años de entrenamiento positivos: 5/8.
- **R por año:**
  - 2017: +7
  - 2018: −3
  - 2019: +52
  - 2020: +81
  - 2021: +233
  - 2022: **−79**
  - 2023: +180
  - 2024: +17
  - 2025: **−36**
  - 2026 (hasta oct): +69
- Caída máxima en el test: 64 R, frente a una ganancia de +28 R.

## Comprobaciones
- **¿Aporta la parte «AI»?** Comparado con un SuperTrend normal de factor fijo (2 a 3,5, solo largos):
  - el normal va igual o mejor en entrenamiento y validación, pero en el test se queda en ≈ 0 (−0,04 a +0,01 R/op), frente a +0,10 de la AI;
  - el normal elegido en entrenamiento (factor 2, ambos lados) no pasa: test +0,029 y solo el 45 % de la rejilla positiva;
  - es decir, la ventaja de la AI solo se ve en el test.
- **Los cortos no aportan:** entrenamiento −3 R, validación −18 R, test −8 R.
- **Ojo:** llevamos más de 100 ideas probadas; que una pase por suerte es posible. Para eso está el papel.
