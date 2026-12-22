# DaviddTech 4 · StiffTrend

> **Veredicto (2026-11-04): 🔴 NO PASA**

Tuit de @DaviddTech (3-nov-2026), n.º 4 «StiffTrend» (XRP 30m, dice PF 1,79 en vivo): T3 + ADX + Stiffness. Gatillo: el cierre cruza la T3 con tendencia firme (Stiffness > 90) y ADX > 20.

## Reglas

```yaml
nombre: DaviddTech 4 · StiffTrend
descripcion: 'Tuit de @DaviddTech (3-nov-2026), n.º 4 «StiffTrend» (XRP 30m, dice PF 1,79 en vivo): T3 + ADX + Stiffness.
  Gatillo: el cierre cruza la T3 con tendencia firme (Stiffness > 90) y ADX > 20.'
marco:
- 1H
- 4H
lados: ambos
largos:
  entrada:
  - cierre cruza_arriba t3(n)
  - stiffness() > 90
  - adx(14) > 20
cortos:
  entrada:
  - cierre cruza_abajo t3(n)
  - stiffness_baja() > 90
  - adx(14) > 20
stop: 1.5 * atr(14)
objetivo_r: obj
calentamiento: 300
variables:
  n:
  - 5
  - 8
  - 13
  obj:
  - 1.5
  - 2
  - 3
```

## Método

- Probador estándar (`probador/`), con el motor de la batería: 32 monedas de Hyperliquid, cupo 4, una posición por moneda, comisión 0,05 % por lado y funding.
- Variante elegida solo con el entrenamiento (< 2024-10-02): **4H n=5 obj=3** (4H), de 18.
- Validación hasta 2025-10-02; test hasta 2026-10-01 (últimos datos disponibles).
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).

## Resultados

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Azar R/op | Gana al azar |
|---|---|---|---|---|---|---|---|---|
| Entrenamiento | 2078 | +132.1 | +0.064 | 27.8 % | 1.08 | 62.16 | +0.043 | 16/20 |
| Validación | 382 | -32.4 | -0.085 | 24.1 % | 0.89 | 46.43 | -0.042 | 4/20 |
| Test | 336 | +51.8 | +0.154 | 31.0 % | 1.21 | 36.72 | +0.048 | 19/20 |

## Listón

1. ✅ Parámetros elegidos solo con el entrenamiento: 18 variantes; la mejor en entrenamiento es «4H n=5 obj=3».
2. ❌ Gana en validación y en test: Validación -32.4 R, test +51.8 R.
3. ❌ Gana al azar en ≥ 16 de 20 sorteos, en validación y en test: Validación 4/20, test 19/20.
4. ❌ ≥ 70 % de las otras variantes ganan en test: 35 % de 17 variantes.
5. ⏳ Papel 2-3 meses: Se hace después, con el bot en papel.
6. ✅ Gana en al menos la mitad de los años de entrenamiento: 5/8 años positivos.

## Variantes

| Variante | Entrenamiento (R) | Validación (R) | Test (R) |
|---|---|---|---|
| **4H n=5 obj=3** | +132.1 | -32.4 | +51.8 |
| 4H n=13 obj=3 | +110.2 | +23.5 | +7.6 |
| 4H n=5 obj=2 | +91.5 | -61.9 | +51.2 |
| 4H n=13 obj=2 | +85.9 | -15.5 | -10.9 |
| 4H n=5 obj=1.5 | +79.6 | -63.7 | +33.5 |
| 4H n=8 obj=3 | +78.8 | -37.8 | +33.8 |
| 4H n=13 obj=1.5 | +62.0 | -10.2 | -13.1 |
| 4H n=8 obj=1.5 | +42.0 | -78.0 | +29.1 |
| 4H n=8 obj=2 | +8.0 | -64.1 | +25.1 |
| 1H n=13 obj=3 | -185.7 | -133.3 | -146.8 |
| 1H n=8 obj=3 | -267.3 | -138.2 | -132.9 |
| 1H n=13 obj=2 | -363.4 | -170.9 | -200.2 |
| 1H n=13 obj=1.5 | -463.8 | -147.0 | -166.7 |
| 1H n=5 obj=3 | -465.9 | -152.1 | -121.6 |
| 1H n=8 obj=2 | -487.8 | -182.3 | -178.6 |
| 1H n=8 obj=1.5 | -563.9 | -205.9 | -118.5 |
| 1H n=5 obj=2 | -644.6 | -182.1 | -138.1 |
| 1H n=5 obj=1.5 | -867.7 | -183.9 | -203.8 |

Ficheros: `ficha.yaml` (las reglas), `operaciones.csv` (cada operación de la variante elegida) y `resultado.json`.
