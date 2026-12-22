# Probador de estrategias

Una página para probar una idea de trading **sin escribir código**. Se rellena una ficha con las reglas (cuándo entra, dónde va el stop, cuándo sale) y el probador la pasa por el mismo motor y el mismo listón que la batería de octubre.

## Cómo se abre
- `python probador/app.py` (desde la raíz del repositorio). La página se abre en `http://127.0.0.1:8765`.
- Para apagarlo, `Ctrl + C`.
- Funciona solo en local: no se publica nada ni se toca ningún exchange.

También hay versión de línea de comandos:
```
python probador/probar.py probador/fichas/mi_idea.yaml              (fase 1: entrenamiento)
python probador/probar.py probador/fichas/mi_idea.yaml --revelar    (fase 2: validación, test y veredicto)
python probador/probar.py probador/fichas/mi_idea.yaml --comprobar  (solo revisa la ficha)
```

## Las dos fases (para no hacerse trampas)
1. **Entrenar.**
   - Prueba todas las variantes en las 32 monedas.
   - Se queda con la mejor **solo con los datos hasta el 2-oct-2024**.
   - Solo enseña el entrenamiento.
2. **Ver validación y test.**
   - Enseña los dos años que no se usaron para elegir y da el veredicto del listón.
   - Solo se puede con unas reglas que ya se han entrenado.
   - Cada revelado queda en `registro.jsonl`.
   - Si una idea se revela otra vez con reglas distintas, se avisa de que el resultado vale menos.
   - Arriba de la página hay un contador de revelados en 30 días: si se prueban 20 ideas, alguna pasa por suerte.

## El listón (el mismo de siempre)
1. Parámetros elegidos solo con el entrenamiento (lo hace solo).
2. Gana en validación y en test.
3. Gana a las mismas señales en momentos al azar en ≥ 16 de 20 sorteos, en validación y en test.
4. ≥ 70 % de las otras variantes ganan en test. Hace falta al menos una variable con 3 valores.
5. Papel 2-3 meses (después, con el bot).
6. Gana en al menos la mitad de los años del entrenamiento.

## La ficha
Se rellena en la página. Por debajo es un fichero de texto en `fichas/`:

```yaml
nombre: Cruce de medias con RSI
descripcion: La idea en una frase y de dónde sale.
marco: 4H                  # 1D, 4H, 1H o 15M; una lista prueba varios
lados: largos              # largos, cortos o ambos; una lista prueba varios
largos:
  entrada:                 # se tiene que cumplir todo, al cierre de la vela
    - ema(rapida) cruza_arriba ema(50)
    - rsi(14) > 50
    - btc(cierre > ema(200))
  salida: ema(rapida) cruza_abajo ema(50)    # opcional; basta con una
cortos:                    # opcional, igual que largos
  entrada: ...
stop: 2 * atr(14)          # distancia al precio de entrada
objetivo_r: obj            # opcional: cerrar a X veces lo arriesgado
velas: 30                  # opcional: cerrar a las X velas
prioridad: adx(14)         # opcional: con más señales que hueco, entra antes la mayor
calentamiento: 200         # velas iniciales sin operar (por defecto 200)
variables:                 # cada combinación es una variante (máximo 60)
  rapida: [10, 20, 30]
  obj: [2, 3]
```

- **Opciones solo para un lado:**
  - `stop` (distancia propia);
  - `stop_nivel` (un nivel de precio, p. ej. `mas_bajo(10)`);
  - `prioridad`.
- **Lenguaje de las reglas:**
  - comparar con `> < >= <= =`;
  - unir con `y`, `o`, `no`;
  - cruces con `cruza_arriba` y `cruza_abajo`;
  - `x[1]` es el valor de la vela anterior.
- **Indicadores (64):** medias, RSI, ATR, ADX, MACD, Bollinger, Keltner, Donchian, Supertrend, Ichimoku, VWAP, OBV, velas... La lista completa, con ejemplos, está en la pestaña **Ayuda**.
- **Los de TradingView** (4-nov): T3, Jurik (JMA), ALMA, Super Smoother de Ehlers, Trendilo, Stiffness, Waddah Attar Explosion, Range Filter, Schaff Trend Cycle, Choppiness, MACD de retraso cero, TDFI y JP Oscillator. Están hechos con las fórmulas de los scripts públicos. Un script de pago con el mismo nombre puede llevar retoques que no se ven.
- **La chuleta** de la derecha los inserta con un clic.

## Cómo prueba (el motor de la batería)
- **Monedas:** 32 de Hyperliquid. Velas de Binance: 4H, 1D (que son las 4H agrupadas), 1H y 15M.
- **Cartera:** 4 posiciones como máximo y una por moneda.
- **Entrada:** al cierre de la vela de señal.
- **Salida:** stop y objetivo dentro de la vela (primero el stop), salida por indicador al cierre, salida por tiempo y un tope de 500 velas.
- **Costes:** comisión del 0,05 % por lado y funding del 0,01 % cada 8 h, en contra.
- **Tramos:**
  - entrenamiento, hasta el 2-oct-2024;
  - validación, hasta el 2-oct-2025;
  - test, hasta la última vela descargada: el 1-oct-2026 en 4H y 1D, y el 26-ago-2026 en 1H. Los datos no se actualizan solos.
- **Comprobado:** con las fichas de ejemplo (`donchian_55_adx.yaml` y `rsi2_connors.yaml`), las 11 variantes dan exactamente lo mismo que `scripts/auditoria/bateria/motor.py` con el código original de la batería.

## Qué no cubre (todavía)
Para esto hay que escribir código (sirven de ejemplo los scripts de `scripts/auditoria/bateria/`):
- rankings entre monedas (ML Ranking, momentum semanal);
- pares, funding e interés abierto;
- entradas con orden stop o límite;
- salidas parciales.

## Ficheros
| | |
|---|---|
| `fichas/` | Las fichas (una por idea). |
| `resultados/<idea>/` | Informe de cada revelado: README, operaciones y la ficha. |
| `registro.jsonl` | Historial de todo lo entrenado y revelado. |
| `reglas.py` | El lenguaje de reglas y los indicadores. Se evalúa sin `eval`, con una lista blanca. |
| `nucleo.py` | Variantes, señales, motor, azar, listón e informe. |
| `app.py`, `web/index.html` | La página (Flask, solo en 127.0.0.1). |
| `probar.py` | La versión de línea de comandos. |
