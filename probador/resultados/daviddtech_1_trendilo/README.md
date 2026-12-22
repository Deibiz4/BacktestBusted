# DaviddTech 1 · Trendilo

> **Veredicto (2026-11-04): 🔴 NO PASA**

Tuit de @DaviddTech (3-nov-2026), n.º 1 «Trendhoo» (MNT 37m, dice +352 %): Trendilo con las bandas RMS como gatillo. Reglas reconstruidas con el Trendilo público: sus scripts son de pago. Stop ATR y objetivo fijo en R.

## Reglas

```yaml
nombre: DaviddTech 1 · Trendilo
descripcion: 'Tuit de @DaviddTech (3-nov-2026), n.º 1 «Trendhoo» (MNT 37m, dice +352 %): Trendilo con las bandas RMS como
  gatillo. Reglas reconstruidas con el Trendilo público: sus scripts son de pago. Stop ATR y objetivo fijo en R.'
marco:
- 1H
- 4H
lados: ambos
largos:
  entrada: trendilo(n) cruza_arriba 0.5
cortos:
  entrada: trendilo(n) cruza_abajo -0.5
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
| Entrenamiento | 3746 | +376.5 | +0.101 | 38.1 % | 1.16 | 70.62 | -0.025 | 20/20 |
| Validación | 603 | +29.8 | +0.049 | 36.5 % | 1.07 | 34.08 | -0.030 | 18/20 |
| Test | 585 | -7.1 | -0.012 | 34.7 % | 0.98 | 34.22 | -0.027 | 14/20 |

## Listón

1. ✅ Parámetros elegidos solo con el entrenamiento: 18 variantes; la mejor en entrenamiento es «4H n=30 obj=2».
2. ❌ Gana en validación y en test: Validación +29.8 R, test -7.1 R.
3. ❌ Gana al azar en ≥ 16 de 20 sorteos, en validación y en test: Validación 18/20, test 14/20.
4. ❌ ≥ 70 % de las otras variantes ganan en test: 18 % de 17 variantes.
5. ⏳ Papel 2-3 meses: Se hace después, con el bot en papel.
6. ✅ Gana en al menos la mitad de los años de entrenamiento: 8/8 años positivos.

## Variantes

| Variante | Entrenamiento (R) | Validación (R) | Test (R) |
|---|---|---|---|
| **4H n=30 obj=2** | +376.5 | +29.8 | -7.1 |
| 4H n=50 obj=2 | +375.8 | +64.0 | -40.7 |
| 4H n=70 obj=2 | +354.1 | +32.0 | -13.8 |
| 4H n=70 obj=3 | +321.3 | +26.1 | +15.6 |
| 4H n=50 obj=3 | +305.3 | -2.5 | +3.9 |
| 4H n=50 obj=1.5 | +303.4 | +9.9 | -33.4 |
| 4H n=30 obj=3 | +296.5 | +16.1 | -4.4 |
| 4H n=30 obj=1.5 | +286.1 | +32.8 | -17.2 |
| 4H n=70 obj=1.5 | +218.1 | +4.2 | +1.4 |
| 1H n=50 obj=3 | +160.8 | -39.9 | -161.9 |
| 1H n=70 obj=3 | +43.8 | -24.6 | -79.7 |
| 1H n=30 obj=3 | -106.8 | +33.8 | -76.1 |
| 1H n=50 obj=2 | -153.3 | -120.7 | -270.8 |
| 1H n=50 obj=1.5 | -205.8 | -117.3 | -200.1 |
| 1H n=70 obj=2 | -246.0 | -134.1 | -133.9 |
| 1H n=30 obj=2 | -356.1 | -225.3 | -166.2 |
| 1H n=30 obj=1.5 | -402.9 | -171.3 | -161.4 |
| 1H n=70 obj=1.5 | -522.0 | -140.6 | -169.0 |

Ficheros: `ficha.yaml` (las reglas), `operaciones.csv` (cada operación de la variante elegida) y `resultado.json`.
