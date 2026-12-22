# DaviddTech 6 · Supercycle Surge

> **Veredicto (2026-11-04): 🔴 NO PASA**

Tuit de @DaviddTech (3-nov-2026), n.º 6 «Supercycle Surge» (AVAX 1h, dice +130 %): Super Smoother de Ehlers como tendencia, Schaff Trend Cycle como gatillo, Choppiness y ADX como filtros.

## Reglas

```yaml
nombre: DaviddTech 6 · Supercycle Surge
descripcion: 'Tuit de @DaviddTech (3-nov-2026), n.º 6 «Supercycle Surge» (AVAX 1h, dice +130 %): Super Smoother de Ehlers
  como tendencia, Schaff Trend Cycle como gatillo, Choppiness y ADX como filtros.'
marco:
- 1H
- 4H
lados: ambos
largos:
  entrada:
  - stc() cruza_arriba 25
  - cierre > super_suave(n)
  - chop(14) < 50
  - adx(14) > 20
cortos:
  entrada:
  - stc() cruza_abajo 75
  - cierre < super_suave(n)
  - chop(14) < 50
  - adx(14) > 20
stop: 1.5 * atr(14)
objetivo_r: obj
calentamiento: 300
variables:
  n:
  - 20
  - 40
  - 80
  obj:
  - 1.5
  - 2
  - 3
```

## Método

- Probador estándar (`probador/`), con el motor de la batería: 32 monedas de Hyperliquid, cupo 4, una posición por moneda, comisión 0,05 % por lado y funding.
- Variante elegida solo con el entrenamiento (< 2024-10-02): **4H n=80 obj=2** (4H), de 18.
- Validación hasta 2025-10-02; test hasta 2026-10-01 (últimos datos disponibles).
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).

## Resultados

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Azar R/op | Gana al azar |
|---|---|---|---|---|---|---|---|---|
| Entrenamiento | 1332 | +87.3 | +0.066 | 36.8 % | 1.1 | 43.97 | -0.012 | 20/20 |
| Validación | 206 | +19.4 | +0.094 | 37.9 % | 1.15 | 13.7 | +0.003 | 18/20 |
| Test | 253 | -14.9 | -0.059 | 33.2 % | 0.92 | 48.15 | -0.025 | 5/20 |

## Listón

1. ✅ Parámetros elegidos solo con el entrenamiento: 18 variantes; la mejor en entrenamiento es «4H n=80 obj=2».
2. ❌ Gana en validación y en test: Validación +19.4 R, test -14.9 R.
3. ❌ Gana al azar en ≥ 16 de 20 sorteos, en validación y en test: Validación 18/20, test 5/20.
4. ❌ ≥ 70 % de las otras variantes ganan en test: 12 % de 17 variantes.
5. ⏳ Papel 2-3 meses: Se hace después, con el bot en papel.
6. ✅ Gana en al menos la mitad de los años de entrenamiento: 6/8 años positivos.

## Variantes

| Variante | Entrenamiento (R) | Validación (R) | Test (R) |
|---|---|---|---|
| **4H n=80 obj=2** | +87.3 | +19.4 | -14.9 |
| 1H n=80 obj=3 | +78.0 | -15.1 | -68.8 |
| 4H n=80 obj=1.5 | +76.3 | +10.9 | -7.3 |
| 4H n=80 obj=3 | +44.3 | -0.8 | +1.1 |
| 1H n=40 obj=3 | +39.7 | -19.7 | -51.6 |
| 4H n=40 obj=2 | +18.0 | +56.8 | -43.6 |
| 4H n=40 obj=3 | +8.7 | +53.4 | -4.7 |
| 4H n=40 obj=1.5 | +6.6 | +30.2 | -14.5 |
| 1H n=80 obj=2 | +1.4 | -18.2 | -101.2 |
| 1H n=80 obj=1.5 | -58.6 | +8.4 | -69.2 |
| 4H n=20 obj=2 | -73.5 | +73.3 | -23.9 |
| 4H n=20 obj=3 | -80.5 | +50.2 | +0.4 |
| 4H n=20 obj=1.5 | -106.1 | +55.3 | -23.6 |
| 1H n=40 obj=2 | -120.7 | -6.4 | -135.1 |
| 1H n=40 obj=1.5 | -185.9 | -9.7 | -119.1 |
| 1H n=20 obj=3 | -462.6 | -89.3 | -149.4 |
| 1H n=20 obj=2 | -542.1 | -89.8 | -298.0 |
| 1H n=20 obj=1.5 | -616.2 | -138.5 | -253.3 |

Ficheros: `ficha.yaml` (las reglas), `operaciones.csv` (cada operación de la variante elegida) y `resultado.json`.
