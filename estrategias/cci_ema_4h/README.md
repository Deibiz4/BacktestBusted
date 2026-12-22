# CCI + EMA (4H)

> **Veredicto (23-oct-2026): 🔴 DESCARTADA.** Gana en el test, pero pierde en validación y ahí no mejora al azar.

El CCI cruza un umbral, con filtro de EMA opcional. Stop en múltiplos del ATR y cierre a las 30 velas, sin objetivo. Cartera de 2 posiciones como máximo y una por moneda, con comisiones de 0,05 % por lado y financiación.

| Cómo se eligen los parámetros de cada moneda | Entrenamiento | Validación (gana al azar) | Test (gana al azar) | Ops. test |
|---|---|---|---|---|
| **Solo con entrenamiento** (la prueba buena) | +287,0 R | −10,3 R (4/20) | +17,8 R (18/20) | 181 |
| Mirando también el periodo de examen (la versión anterior) | +278,4 R | +99,6 R | +19,9 R | 164 |

La versión anterior parecía ganar mucho en validación porque se había quedado con las monedas que salían bien justo en esos meses.

- **Código:** `scripts/auditoria/bateria/cci_standalone_honesto.py`. La muestra entera necesita velas de 4 h de todas las monedas de `universo_cci_hyperliquid.json`.
- **Resultados:** `analisis/bateria_2026_10/cci_standalone_honesto.json`.
- **`config_cci_validadas_por_moneda.json`:** la configuración anterior, la que miraba el examen. No es fiable.
- Versión todavía más antigua: [metodo_antiguo/cci_ema_momentum_4h](../metodo_antiguo/cci_ema_momentum_4h/).
