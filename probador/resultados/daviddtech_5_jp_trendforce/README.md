# DaviddTech 5 · JP TrendForce

> **Veredicto (2026-11-04): 🔴 NO PASA**

Tuit de @DaviddTech (3-nov-2026), n.º 5 «JP TrendForce» (GALA 2h, dice +183 %, 61 % aciertos, PF 2): Trendilo + JP Oscillator (fórmula pública de fxcodebase). Gatillo del Trendilo con el JP subiendo.

## Reglas

```yaml
nombre: DaviddTech 5 · JP TrendForce
descripcion: 'Tuit de @DaviddTech (3-nov-2026), n.º 5 «JP TrendForce» (GALA 2h, dice +183 %, 61 % aciertos, PF 2): Trendilo
  + JP Oscillator (fórmula pública de fxcodebase). Gatillo del Trendilo con el JP subiendo.'
marco:
- 1H
- 4H
lados: ambos
largos:
  entrada:
  - trendilo(n) cruza_arriba 0.5
  - jp(5) > jp(5)[1]
cortos:
  entrada:
  - trendilo(n) cruza_abajo -0.5
  - jp(5) < jp(5)[1]
stop: 1.5 * atr(14)
objetivo_r: obj
calentamiento: 300
variables:
  n:
  - 30
  - 50
  - 70
  obj:
  - 1.5
  - 2
  - 3
```

## Método

- Probador estándar (`probador/`), con el motor de la batería: 32 monedas de Hyperliquid, cupo 4, una posición por moneda, comisión 0,05 % por lado y funding.
- Variante elegida solo con el entrenamiento (< 2024-10-02): **4H n=30 obj=2** (4H), de 18.
- Validación hasta 2025-10-02; test hasta 2026-10-01 (últimos datos disponibles).
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).

## Resultados

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Azar R/op | Gana al azar |
|---|---|---|---|---|---|---|---|---|
| Entrenamiento | 3702 | +353.6 | +0.096 | 37.9 % | 1.15 | 61.04 | -0.022 | 20/20 |
| Validación | 592 | +62.5 | +0.105 | 38.3 % | 1.16 | 32.76 | -0.030 | 20/20 |
| Test | 581 | -10.6 | -0.018 | 34.6 % | 0.97 | 41.74 | -0.035 | 9/20 |

## Listón

1. ✅ Parámetros elegidos solo con el entrenamiento: 18 variantes; la mejor en entrenamiento es «4H n=30 obj=2».
2. ❌ Gana en validación y en test: Validación +62.5 R, test -10.6 R.
3. ❌ Gana al azar en ≥ 16 de 20 sorteos, en validación y en test: Validación 20/20, test 9/20.
4. ❌ ≥ 70 % de las otras variantes ganan en test: 35 % de 17 variantes.
5. ⏳ Papel 2-3 meses: Se hace después, con el bot en papel.
6. ✅ Gana en al menos la mitad de los años de entrenamiento: 8/8 años positivos.

## Variantes

| Variante | Entrenamiento (R) | Validación (R) | Test (R) |
|---|---|---|---|
| **4H n=30 obj=2** | +353.6 | +62.5 | -10.6 |
| 4H n=30 obj=1.5 | +351.7 | +72.1 | -21.2 |
| 4H n=50 obj=3 | +342.1 | -14.5 | +46.7 |
| 4H n=30 obj=3 | +335.6 | +9.3 | -5.2 |
| 4H n=50 obj=2 | +331.8 | +24.2 | +15.3 |
| 4H n=70 obj=3 | +322.5 | +25.9 | +4.5 |
| 4H n=70 obj=2 | +296.7 | +23.9 | +2.5 |
| 4H n=50 obj=1.5 | +264.1 | +11.4 | +3.8 |
| 4H n=70 obj=1.5 | +259.7 | +1.8 | +11.1 |
| 1H n=50 obj=3 | +152.8 | -20.6 | -114.2 |
| 1H n=70 obj=3 | +123.7 | +50.3 | -69.7 |
| 1H n=30 obj=3 | +60.7 | +17.5 | -2.1 |
| 1H n=50 obj=2 | -33.2 | -128.8 | -201.0 |
| 1H n=70 obj=2 | -131.1 | -71.4 | -73.6 |
| 1H n=50 obj=1.5 | -222.7 | -131.1 | -213.3 |
| 1H n=30 obj=2 | -238.6 | -204.2 | -71.7 |
| 1H n=70 obj=1.5 | -301.5 | -73.9 | -111.5 |
| 1H n=30 obj=1.5 | -432.1 | -194.6 | -144.3 |

Ficheros: `ficha.yaml` (las reglas), `operaciones.csv` (cada operación de la variante elegida) y `resultado.json`.
