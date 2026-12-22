# Even Better Sinewave — John Ehlers (4H y D1)

> **Veredicto (05-10-2026): 🔴 DESCARTADA**

Indicador de ciclo: detecta giros del ciclo dominante en mercados cíclicos.

## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)

- Onda EBSW (paso alto + super suavizador 10, normalizada).
- Largo cuando cruza al alza −0,9; corto cuando cruza a la baja +0,9.
- Salida en el cruce contrario o a 20 velas; stop 2 ATR.

## Método

- 32 monedas de la watchlist en Hyperliquid; parámetros comunes elegidos solo con entrenamiento (< 2024-10-02).
- Cartera: 4 posiciones como máximo y una por moneda; comisiones de 0,05 % por lado y funding.
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).
- Configuración elegida en entrenamiento: **4H duracion=40** (4H).

## Resultados (cartera)

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Gana al azar |
|---|---|---|---|---|---|---|---|
| Entrenamiento | 5101 | +183.2 | +0.036 | 37.4 % | 1.09 | 85.31 | 20/20 |
| Validación | 783 | -17.6 | -0.022 | 34.4 % | 0.95 | 53.41 | 5/20 |
| Test | 771 | -21.4 | -0.028 | 38.0 % | 0.94 | 57.61 | 8/20 |

Rejilla positiva en test: **67 %** (el listón pide ≥ 70 %).

## Ficheros

- `monedas_validadas_y_descartadas.csv`: métricas por moneda en entrenamiento (IS) y test (OOS), solo informativas.
- `bot_config.json`: parámetros, resultados y veredicto.
- Pine Script: solo se genera si la estrategia se aprueba (puerta de la guía de auditoría).

Script: `scripts/auditoria/bateria/` (motor común + señal de esta estrategia).