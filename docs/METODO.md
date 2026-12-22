# Cómo se prueba cada estrategia

Método en uso desde octubre de 2026. El código está en `scripts/auditoria/bateria/motor.py`.

## Las reglas se escriben antes

Reglas, rejilla de parámetros y listón se dejan escritos antes de ver ningún resultado. Lo que se añadió después de mirar el test está marcado como «a posteriori» y no cuenta como validado.

## Datos y tramos

- **Cripto:** 32 monedas, velas de Binance. Las de 1 h llegan al 26-ago-2026 y las de 4 h y diarias, a finales de septiembre.
- **Entrenamiento:** antes del 2-oct-2024. Es el único tramo con el que se eligen los parámetros.
- **Validación:** del 2-oct-2024 al 1-oct-2025.
- **Test:** desde el 2-oct-2025.

Los parámetros son **los mismos para todas las monedas**. Elegir los mejores de cada moneda por separado encuentra casualidades. La excepción es el estudio de forex por par, que lo hace a propósito y lo dice.

## Cartera y costes

- Máximo 4 posiciones a la vez y una por moneda.
- Entrada al cierre de la vela que da la señal, o al nivel de ruptura en las de orden stop.
- Si en una vela se tocan el stop y el objetivo, cuenta el stop.
- Comisión de 0,05 % por lado y financiación (*funding*) de 0,01 % cada 8 horas, siempre en contra.
- Resultados en **R**: 1 R es lo que se arriesga en la operación.

## Comparación con el azar

Las mismas señales se colocan en momentos al azar del mismo año y la misma moneda, con los mismos stops y objetivos. Se repite 20 veces. Si la estrategia no gana a casi todos esos sorteos, lo que gana es del mercado y no de la señal.

## El listón

1. Gana en validación **y** en test.
2. Mejora al azar en al menos 16 de 20 sorteos, en los dos tramos.
3. Al menos el 70 % de la rejilla de parámetros gana en el test. Si solo funciona una combinación, es suerte.
4. Gana en al menos la mitad de los años de entrenamiento. Se añadió el 6-oct-2026, así que las primeras fichas no la llevan.
5. Dos o tres meses en simulación con precios en directo antes de plantearse usar dinero.

El «✅» de los índices se refiere a las comprobaciones automáticas de cada ficha, no a la quinta.

## Lo que este método no resuelve

- **El test ya no es virgen.** Cada estrategia lo mira una vez, pero entre todas lo han mirado cientos de veces. Alguna pasa por suerte.
- **Las 32 monedas son supervivientes.** Las que quebraron o se retiraron no están, y eso favorece a las estrategias de compra.
- **El test es un solo periodo de mercado,** de 11 o 12 meses.
- **Los costes son una media.** En monedas poco líquidas el deslizamiento real puede ser mayor.
