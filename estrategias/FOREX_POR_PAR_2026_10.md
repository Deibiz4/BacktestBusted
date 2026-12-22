# Todo el catálogo en forex, con configuración independiente por par (9-oct-2026)

> Reglas fijadas **antes de ejecutar**: "quiero probar las 100, y cada divisa con su configuración
> independiente". Script: `scripts/auditoria/bateria/forex_por_par.py`. Resultados: `analisis/forex_por_par/*.json`.

## Método

- **Universo:** 10 pares de forex más oro y plata, velas de Dukascopy **desde 2016**.
- **Costes:** spread ECN más 5 $/lote ida y vuelta. No se cuentan swaps.
- **Catálogo (121 pruebas):** las 11 de la batería del 5-oct; las 37 familias de la batería de 1 h, en 1 h y en 4 h; las
  8 del 5-oct en 1 h; 8 de la batería 3; 9 inventadas; las 11 de la batería de forex.
- **Excluidas:** las que necesitan datos que solo existen en cripto (funding, prima, compras agresoras, CVD, Fear &
  Greed, DVOL, COT de bitcoin, relación con BTC), los rankings entre monedas, la de 15 min y las de calendario o régimen
  con motor propio.
- **Configuración por par, elegida SOLO con entrenamiento** (2016 a oct-2024):
  - Cada variante de la rejilla se simula con el par solo.
  - El par se queda con la de mayor R, si tiene al menos 30 operaciones y R positivo.
  - Si ninguna lo cumple, el par no se opera.
- **Cartera:** los pares elegidos con su configuración, 4 posiciones como máximo.
- **Listón:**
  1. Validación y test positivos.
  2. Gana al azar en ≥ 16/20 sorteos en los dos.
  3. Robustez: la cartera con la **segunda mejor** variante de cada par también es positiva en test.
  4. Al menos 3 pares elegidos.
  5. Positiva en al menos la mitad de los años de entrenamiento.
  6. Si pasa, papel antes de dinero real.

## Resultados (9-oct-2026): 7 de 121 pasan el listón, pero solo 2-3 parecen sólidas

Con 121 pruebas y este listón, unas 3-4 podrían pasar por azar. Por eso cada aprobada se revisa por pares.

| Estrategia | Pares | R/op train · val · test | Validación (azar) | Test (azar) | 2.ª mejor (test) | Caída test | Lectura |
|---|---|---|---|---|---|---|---|
| **Even Better Sinewave (Ehlers), 4H/D1** | 9 | +0,04 · **+0,10** · **+0,10** | +35,5 R (20/20) | +34,1 R (18/20) | +21,8 R | 12 R | **La más sólida.** Ganancia repartida, sobre todo en GBPUSD (val +18,8 / test +13,3) y EURUSD |
| **Elder con 3 marcos (1D+4H+1H)** | 4 | +0,10 · **+0,13** · **+0,23** | +10,9 R (20/20) | +17,1 R (20/20) | +15,4 R | 7,5 R | Sólida pero con pocas operaciones (~80/año); tira EURJPY |
| **KDJ + RSI (1H)** | 3 | +0,04 · +0,08 · +0,13 | +17,1 R (16/20) | +23,8 R (20/20) | +22,0 R | 20,6 R | Prometedora; solo 3 pares, tira EURGBP |
| BOS + Fibonacci (4H) | 9 | +0,06 · +0,01 · +0,07 | +4,1 R (16/20) | +24,2 R (20/20) | +35,8 R | 22,6 R | Validación casi plana; pares mezclados. Floja |
| Onda 3 de Elliott (4H) | 9 | +0,10 · +0,03 · +0,14 | +5,3 R (16/20) | +22,1 R (18/20) | +23,2 R | 24,7 R | El test lo hacen oro y plata (+29 R). Floja |
| RSI(2) de Connors | 12 | +0,02 · +0,03 · +0,03 | +10,6 R (20/20) | +10,3 R (20/20) | +2,6 R | 5,8 R | Ventaja diminuta; la comería un poco más de coste. Floja |
| ADX + DI (4H) | 11 | +0,11 · +0,13 · +0,03 | +24,3 R (19/20) | +5,6 R (16/20) | +19,5 R | 29,1 R | Test justo y caída grande. Floja |

- **Las 114 restantes no pasan.** Muchas son positivas en test (por ejemplo Aroon + CMF +42 R, Chandelier 1H +47 R), pero fallan
  en validación o frente al azar. Tabla completa: `analisis/forex_por_par/*.json`.
- **Sin swaps:** en estrategias que aguantan días (Sinewave en D1, por ejemplo) el swap puede restar algo.
- **Siguiente paso recomendado:** probar en papel Sinewave, Elder 3 marcos y KDJ 1H con sus configuraciones por par, sustituyendo
  a las de la Prop Firm 10k, que no tienen ventaja (BATERIA_FOREX_2026_10.md).
