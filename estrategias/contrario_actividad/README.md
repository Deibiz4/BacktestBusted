# Contrario con volumen e interés abierto (151 Trading Strategies, 10.3.1) — NO PASA (31-oct-2026)

Regla del libro de Kakushadze y Serur, sin parámetros que elegir. Cada semana:
1. De las monedas, la mitad cuyo **volumen** ha subido más frente a la semana anterior.
2. De esas, la mitad cuyo **interés abierto** ha subido menos.
3. En ese grupo, comprar las que más han caído frente a la media del grupo y vender las que más han subido, con peso proporcional a la diferencia (Σ|w| = 1, neutral en dólares).

Scripts:
- `scripts/auditoria/contrario_actividad.py` (la prueba);
- `scripts/auditoria/datos_binance_oi.py` (los datos).

Resultados: `analisis/contrario_actividad_2026_10_31.json`.

## Datos
- **Interés abierto:** del archivo público de Binance (`data.binance.vision`, ficheros diarios «metrics»), con el valor del cierre de cada lunes. Hay 20.103 lunes de las 91 monedas, desde 2021 (BTC desde sep-2020), en `scratch/data_binance_oi/oi_lunes.csv`. Su API solo da 30 días; el archivo, años.
- **Aproximaciones:**
  - el interés abierto es el del cierre del lunes frente al del lunes anterior, no la suma de los 7 días;
  - el volumen es el de contado de Binance;
  - no se comparan semanas con cambio de contrato (MATIC→POL, RNDR→RENDER).
- **Universo:** el panel del ML Ranking (40 monedas por volumen de 91) con interés abierto, unas 32 por semana.
- **Costes:** 0,13 % por semana. La versión HL usa solo monedas operables en Hyperliquid y su funding real.

## Resultado (media por semana)

| | Entrenamiento (2021 – oct-2024) | Validación | Test | Pesos al azar (test) |
|---|---|---|---|---|
| **10.3.1, regla del libro** | **−0,03 %** | +0,12 % | +0,80 % | 20/20 |
| 10.3.1, monedas de HL con funding real | — | **−0,09 %** | +0,27 % | 17/20 |
| 10.3 sin filtros (todas las monedas) | −0,17 % | +0,23 % | −0,53 % | — |
| 10.3.1 con pesos 1/σ | −0,09 % | −0,55 % | +0,36 % | — |

- **Falla en entrenamiento:** −0,03 % por semana; 2 de 4 años positivos; contra pesos al azar, 13/20.
- **Con las monedas de HL y su funding, la validación es negativa.**
- **Vecinos positivos:** 17 % en entrenamiento, 44 % en validación y 56 % en test. Las variantes de 14 días pierden todas en validación.

## Lo único curioso
- Las 9 variantes de 7 días ganan en test, y casi todas en validación, pero en 2021-2024 perdían.
- Encaja con el cambio de régimen visto desde oct-2025 (`analisis/CAMBIO_REGIMEN_2025.md`: rupturas sin seguimiento).
- Elegirla ahora sería escoger mirando la validación y el test.
- Si se quiere vigilar, la forma honesta es volver a pasar el script hacia **mayo de 2027**, con 6 meses de datos que nadie ha visto, sin tocar nada.
