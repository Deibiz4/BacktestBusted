# Plantillas del minero con parámetros comunes (2-oct-2026)

Script: `scripts/auditoria/plantillas_comunes.py` (resultado en `analisis/plantillas_comunes_2026_10_02.json`).
Validado con 1 fold de test (últimos 12 meses móviles ciegos), no walk-forward multi-fold.

## Por qué

Ese mismo día se apagó el minero por moneda (tareas `BotAcciones_MinerStart/Stop` desactivadas). En su primera noche completa, lo que elegía rendía en el test **peor que parámetros al azar**:
- percentil mediano ~17;
- 11 de 35 monedas por debajo del percentil 10, cuando por azar serían 3-4.

Buscar lo mejor de cada moneda con 15-30 operaciones selecciona ruido. Aquí se aplica el método que sí funcionó con Keltner: los mismos parámetros para todas las monedas.

## Método

- 32 monedas (la lista del minero menos MANA, THETA y SHIB).
- Indicadores, señales y simulador del minero (comprobado: 60/60 casos idénticos), comisión 0,08 %/lado y funding aproximado.
- Búsqueda solo en entrenamiento (< 2024-10-02) con todas las monedas juntas: 1.800 parámetros por plantilla, n ≥ 300.
- La validación filtra y el test se examina una vez.
- Controles en test:
  - 300 parámetros al azar;
  - las mismas señales en momentos al azar (cartera con cupo 3);
  - 50 vecinos ±10 %.

## Resultados

| Plantilla | Entrenamiento | Validación | Test | Veredicto |
|---|---|---|---|---|
| MVAER | ≈ 0 R/op | negativo | — | Sin ventaja |
| FTAE | ≈ 0 R/op | negativo | — | Sin ventaja |
| SLSVE | ≈ 0 R/op | negativo | — | Sin ventaja |
| PVOE (mejor: solo cortos, SL 0,6) | +0,83 R/op | +1,10 R/op | **−0,27 R/op**; percentil 0; 0 % de vecinos positivos | Se hunde fuera de muestra |
| KERM (SL 0,66 / TP 2,94) | +0,25 R/op | +0,41 R/op | +0,09 R/op; percentil 100; 98 % de vecinos positivos | La señal existe, pero **con cupo 3 pierde** (−0,06 R/op en val y en test); solo sale positiva con 20 posiciones (+0,065 R/op), y con un stop tan corto el deslizamiento real se la comería |

**PVOE en papel (parámetros `cand3`), con todas las señales:**
- entrenamiento +0,115 R/op, validación +0,098, **test +0,003**;
- con cupo 3, negativo en validación y en test.

Lo previsible es que el papel salga plano.

## Conclusión

Ninguna de las 5 plantillas del minero ofrece una ventaja que sobreviva a las reglas reales del bot con parámetros comunes. Se cierra el capítulo del minero. Las ventajas que se mantienen fuera de muestra siguen siendo seguir la tendencia y el momentum (CCI, Keltner, RAMP).
