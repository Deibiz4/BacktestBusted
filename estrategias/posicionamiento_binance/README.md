# Posicionamiento de Binance: la masa frente a las cuentas grandes

> **Veredicto (5-nov-2026): NO PASA ninguna de las tres hipótesis.** Con 7 monedas, «contra la masa» parecía funcionar; con las 32 se apaga en el test. Además, lo que el ratio tiene de propio (quitando lo que ya dice el precio) se hunde en el test.

- Scripts: `scripts/auditoria/posicionamiento/datos_metrics.py` (descarga), `estudio.py` (hipótesis A, B y C) y `control_precio.py` (¿es el precio disfrazado?).
- Salidas: `salida_estudio.txt`, `salida_control_precio.txt` y `resultado.json`.

## Datos
- Archivo público de Binance (ficheros «metrics» de 5 minutos), de 2022 a 2026, de las 32 monedas de la watchlist. Se usa el valor de las 23:55 UTC de cada día.
- `glob`: cuentas en largo / en corto, de todas las cuentas («la masa»).
- `top_po`: posición larga / corta de las cuentas grandes.

## Hipótesis (fijadas antes de mirar) y resultados

Todas con el motor de la batería: velas 1D, cupo 4, stop de 2 ATR, salida a las 3 o 7 velas. Rejilla: N de 14, 30 o 60 días y umbral de 1,5 o 2.

| Hipótesis | Train R/op (azar) | Val R/op (azar) | Test R/op (azar) | Rejilla + en test |
|---|---|---|---|---|
| A. Contra la masa: corto si la masa está mucho más larga de lo normal (z > k), largo al revés | +0,058 (20/20) | +0,035 (18/20) | **−0,019** (6/20) | 9 % |
| B. Con los grandes cuando no coinciden con la masa | +0,074 (19/20) | −0,113 (1/20) | −0,076 (2/20) | 27 % |
| C. Ranking semanal neutral: largo en las 5 con la masa más corta, corto en las 5 más largas | −0,08 %/sem (9/20) | +2,19 %/sem (20/20) | +0,07 %/sem (13/20) | — |

## ¿Es el precio disfrazado? (`control_precio.py`)
- **El precio explica el 22-25 % del ratio de la masa:** la masa se pone larga cuando el precio ha caído en los últimos 1-7 días.
- **Parte propia** (quitando el precio, con coeficientes de entrenamiento): +0,076 / +0,022 / **−0,073** R/op, 0 % de la rejilla positiva en test.
- **Parte de precio:** +0,055 / −0,122 / +0,081 R/op.
- **Ninguna de las dos aguanta.** El posicionamiento no aporta una ventaja estable.
