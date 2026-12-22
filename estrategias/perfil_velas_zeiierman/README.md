# Rolling Candle Profile (Zeiierman)

> **Veredicto (6-nov-2026): NO PASA.**
> - **4H:** la variante que elige el entrenamiento no gana al azar ni en validación (6/20) ni en test (7/20).
> - **1H:** pierde.
> - **Diario:** se queda cerca, pero solo el 55 % de las variantes gana en test y el listón pide el 70 %.

- **Réplica:** `scripts/auditoria/perfil_velas_zeiierman.py`; a partir del código público de TradingView (CC BY-NC-SA 4.0, © Zeiierman). Usa sus ajustes por defecto: ancla EMA 21 y «Price Pressure», sin velas de marco menor.
- **Datos completos:** `analisis/bateria_2026_10/perfil_velas_zeiierman.json`.

## Qué hace el indicador
1. Reparte cada vela en presión compradora y vendedora según cómo cierra: el avance, el cuerpo y dónde cae el cierre. También cuentan las mechas.
2. Traza un «pasillo» entre la EMA 21 y el cuerpo de la vela y lo parte en 12 bandas.
3. Cada banda suma la presión de las últimas 60 velas que cae en ella. Las velas recientes pesan más: el peso se reduce a la mitad cada 3 velas.
4. Da la señal BUY cuando se cumplen todas estas condiciones:
   - al menos 7 bandas están coloreadas;
   - la compra domina al menos 62,5 contra 37,5;
   - el cierre está por encima de la EMA;
   - la EMA sube.

   La señal SELL es lo mismo al revés.

## Estrategia probada
Las reglas se fijaron antes de ver los resultados.
- Entrada al cierre de la vela de la etiqueta.
- Stop donde el indicador dibuja la etiqueta: un poco más allá del mínimo o del máximo de las últimas 10 velas.
- Salida con la etiqueta contraria o con un cierre al otro lado de la EMA.
- Variantes:
  - umbrales por defecto (25 % y 7 bandas), suaves (15 % y 5) y estrictos (40 % y 9);
  - ambos lados o solo largos.
- El marco principal es 4H. El diario y 1 h son solo información.
- Motor de la batería: 32 monedas, cupo 4, comisiones y funding.
- Control: la misma regla de la EMA sin el perfil de presión, es decir, el cuerpo entero por encima de una EMA 21 que sube.

## Resultado

| Marco | Elegida en entrenamiento | Val R/op (azar) | Test R/op (azar) | Gana al azar (val / test) | Rejilla positiva en test |
|---|---|---|---|---|---|
| 4H | por defecto, salida contraria, ambos lados | −0,044 (+0,107) | +0,099 (+0,111) | 6/20 · 7/20 | 91 % |
| 1D | suave, salida contraria, ambos lados | +1,229 (+0,071) | +0,329 (+0,140) | 20/20 · 16/20 | 55 % |
| 1H | estricta, salida contraria, solo largos | +0,328 (+0,251) | −0,438 (−0,152) | 13/20 · 0/20 | 9 % |
| 4H, control sin perfil | salida contraria, ambos lados | +0,126 (+0,015) | −0,012 (+0,012) | 19/20 · 7/20 | 100 % |

## Lo que se ve
- **Lo que gana es la salida, no la señal.** En 4H, si se entra en momentos al azar y se sale igual, aguantando hasta la etiqueta contraria, se gana lo mismo o más.
- **El perfil de presión apenas aporta** frente a la regla simple de la EMA que lleva dentro. Ese control tampoco pasa: en el test pierde y gana al azar solo 7/20.
- **En diario se queda cerca** (gana al azar 20/20 y 16/20), pero no pasa por tres motivos:
  - hay pocas operaciones: 51 en validación y 42 en test;
  - solo 6 de las otras 11 variantes son positivas en el test;
  - el diario era solo información.
- **Nota hecha a posteriori, que no cuenta:** en 4H, la variante estricta con salida contraria y ambos lados gana al azar 17/20 en validación y 19/20 en test (+0,20 y +0,75 R/op).
  - La regla no la eligió: era la 6.ª en entrenamiento, que además solo gana al azar 14/20. Elegirla ahora sería escoger mirando el resultado.
  - Pierde en 2018 (−19 R), en 2022 (−51 R) y en 2025 (−35 R), igual que el SuperTrend AI.
