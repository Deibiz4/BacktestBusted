# Factores de QuantDinger en el ranking semanal — NO CAMBIA NADA (1-nov-2026)

[QuantDinger](https://github.com/OpenByteInc/QuantDinger) es una **plataforma**, no una estrategia: servidor con PostgreSQL, Redis y Kafka en Docker, conexión a exchanges, backtests, papel y real, y un filtro con IA. No trae reglas de trading ni resultados. Su propio README avisa de que los backtests «no predicen rentabilidades futuras».

Lo único que se puede probar es su **catálogo de factores** (`backend_api_python/app/services/factors/registry.py`): 56 técnicos y 7 fundamentales. Los fundamentales son de acciones y aquí no aplican. No se instaló la plataforma: los técnicos se reescribieron con sus parámetros por defecto y se pasaron por el banco del ML Ranking.

- Script: `scripts/auditoria/factores_quantdinger.py`.
- Resultados: `analisis/factores_quantdinger_2026_11_01.json`.

## Cómo se probó
- **Banco del ML Ranking:** cada lunes, las 40 monedas con más volumen de 91 (incluidas las retiradas); objetivo, la rentabilidad de 7 días.
- **Factores:** 54 (detalle en el script).
  - Los que van en unidades de precio se pasan a distancia o a porcentaje del cierre.
  - sma, ema y atr se quitan porque son duplicados de sma_distance, ema_distance y atr_pct.
  - Elder se separa en dos salidas.
- **Selección solo con el entrenamiento** (hasta oct-2024): IC semanal y control de falsos descubrimientos (Benjamini-Hochberg al 10 %).
- **Validación y test:** largo-corto K=5 solo con monedas de HL, funding real, comisiones y 20/500 sorteos.

## Resultado
- **13 de 54 tienen señal en entrenamiento.** Casi todos dicen lo mismo, que **las monedas menos volátiles rinden más** la semana siguiente (realized, Parkinson, Garman-Klass, downside, atr_pct, ulcer, max_drawdown, Amihud).
  - **Eso ya lo recoge el Ridge base** (vol7 y vol28): su correlación con él es de 0,45 a 0,80.
  - **Las de volatilidad tienen buen IC en test (+0,11 a +0,14), pero el largo-corto pierde** en la mayoría: las monedas más volátiles, que se venden, no se hunden en el último año.
- **Los de volumen y acumulación** (CMF, A/D, Chaikin, Elder) pierden en test.

| | IC val | IC test | L/C val | L/C test | Azar test |
|---|---|---|---|---|---|
| **Ridge base (sin cambios)** | +0,163 | +0,139 | **+0,72 %/sem** | **+0,69 %/sem** | 20/20 |
| Media de los 13 supervivientes | +0,168 | +0,119 | +0,37 % | +0,47 % | 19/20 |
| Ridge + los 13 supervivientes | +0,171 | +0,122 | +0,76 % | +0,15 % | 14/20 |
| volume_zscore (20) | +0,004 | +0,009 | +0,13 % | +0,24 % | 17/20 |
| ulcer_index (14) | +0,118 | +0,065 | +0,71 % | +0,27 % | 17/20 |

- **Añadirlos al Ridge empeora el test** (+0,69 % → +0,15 %). El modelo de papel no se toca.
- **ulcer_index:** gana en val y test, pero sus vecinos (ventanas de 7, 10, 21 y 28) solo son positivos en test el 50 %. **No pasa.**
- **volume_zscore** (volumen del día frente a su media de 20 días; compra las monedas con volumen bajo y vende las del pico) **pasa el listón por los pelos:**
  - en entrenamiento, +0,11 %/sem en 5 de 7 años, pero 2024 deja −62 %;
  - contra el azar, 16/20 en validación y 17/20 en test;
  - vecinos positivos en test, el 75 % (dos de ellos casi a cero y por debajo del azar); en validación pierden las ventanas de 30 y 40.
  - **Sin embargo, su IC es cero** en validación y test. No ordena las monedas: solo funcionan los extremos.
  - Además, salió de **13 candidatos probados en validación y test**, y con tantos intentos uno pasa por suerte con facilidad.
  - **No es fiable.** Si se quiere vigilar, conviene revisarlo sin tocar nada hacia mayo de 2027, junto al contrario con volumen (`estrategias/contrario_actividad/`), que es una idea parecida.
