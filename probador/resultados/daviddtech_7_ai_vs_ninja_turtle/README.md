# DaviddTech 7 · AI vs Ninja Turtle

> **Veredicto (2026-11-04): 🔴 NO PASA**

Tuit de @DaviddTech (3-nov-2026), n.º 7 «AI vs Ninja Turtle» (BTC 76m, dice +115 %): ruptura tortuga + T3 + Keltner + MACD de retraso cero + TDFI.

## Reglas

```yaml
nombre: DaviddTech 7 · AI vs Ninja Turtle
descripcion: 'Tuit de @DaviddTech (3-nov-2026), n.º 7 «AI vs Ninja Turtle» (BTC 76m, dice +115 %): ruptura tortuga + T3 +
  Keltner + MACD de retraso cero + TDFI.'
marco:
- 1H
- 4H
lados: ambos
largos:
  entrada:
  - cierre cruza_arriba mas_alto(ruptura)[1]
  - t3(8) > t3(8)[1]
  - cierre > keltner_alto(20, 1.5)
  - macd_cero() > macd_cero_senal()
  - tdfi() > 0.05
cortos:
  entrada:
  - cierre cruza_abajo mas_bajo(ruptura)[1]
  - t3(8) < t3(8)[1]
  - cierre < keltner_bajo(20, 1.5)
  - macd_cero() < macd_cero_senal()
  - tdfi() < -0.05
stop: 1.5 * atr(14)
objetivo_r: obj
calentamiento: 300
variables:
  ruptura:
  - 20
  - 40
  - 55
  obj:
  - 1.5
  - 2
  - 3
```

## Método

- Probador estándar (`probador/`), con el motor de la batería: 32 monedas de Hyperliquid, cupo 4, una posición por moneda, comisión 0,05 % por lado y funding.
- Variante elegida solo con el entrenamiento (< 2024-10-02): **4H ruptura=40 obj=3** (4H), de 18.
- Validación hasta 2025-10-02; test hasta 2026-10-01 (últimos datos disponibles).
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).

## Resultados

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Azar R/op | Gana al azar |
|---|---|---|---|---|---|---|---|---|
| Entrenamiento | 2540 | +477.1 | +0.188 | 30.8 % | 1.26 | 38.75 | +0.028 | 20/20 |
| Validación | 439 | +52.1 | +0.119 | 29.2 % | 1.16 | 36.42 | -0.065 | 19/20 |
| Test | 406 | +51.2 | +0.126 | 30.0 % | 1.17 | 37.84 | +0.022 | 18/20 |

## Listón

1. ✅ Parámetros elegidos solo con el entrenamiento: 18 variantes; la mejor en entrenamiento es «4H ruptura=40 obj=3».
2. ✅ Gana en validación y en test: Validación +52.1 R, test +51.2 R.
3. ✅ Gana al azar en ≥ 16 de 20 sorteos, en validación y en test: Validación 19/20, test 18/20.
4. ❌ ≥ 70 % de las otras variantes ganan en test: 47 % de 17 variantes.
5. ⏳ Papel 2-3 meses: Se hace después, con el bot en papel.
6. ✅ Gana en al menos la mitad de los años de entrenamiento: 8/8 años positivos.

## Variantes

| Variante | Entrenamiento (R) | Validación (R) | Test (R) |
|---|---|---|---|
| **4H ruptura=40 obj=3** | +477.1 | +52.1 | +51.2 |
| 4H ruptura=40 obj=2 | +392.3 | +60.7 | +39.4 |
| 4H ruptura=40 obj=1.5 | +359.4 | +59.8 | +26.0 |
| 4H ruptura=20 obj=3 | +355.8 | +82.3 | -2.7 |
| 4H ruptura=20 obj=2 | +355.4 | +52.2 | +53.1 |
| 4H ruptura=20 obj=1.5 | +354.4 | +59.4 | +23.3 |
| 4H ruptura=55 obj=3 | +322.1 | +76.0 | +64.0 |
| 4H ruptura=55 obj=2 | +315.3 | +61.0 | +58.6 |
| 4H ruptura=55 obj=1.5 | +287.8 | +66.7 | +27.3 |
| 1H ruptura=20 obj=3 | +87.0 | +63.9 | -124.6 |
| 1H ruptura=40 obj=3 | +4.2 | -5.2 | -2.0 |
| 1H ruptura=40 obj=2 | -200.7 | -84.9 | -33.6 |
| 1H ruptura=55 obj=3 | -230.0 | +22.8 | +75.3 |
| 1H ruptura=20 obj=2 | -270.9 | -102.4 | -139.4 |
| 1H ruptura=55 obj=2 | -312.3 | -6.1 | -27.6 |
| 1H ruptura=40 obj=1.5 | -355.8 | -106.6 | -120.9 |
| 1H ruptura=55 obj=1.5 | -377.9 | -26.1 | -83.7 |
| 1H ruptura=20 obj=1.5 | -380.6 | -126.8 | -213.7 |

Ficheros: `ficha.yaml` (las reglas), `operaciones.csv` (cada operación de la variante elegida) y `resultado.json`.
