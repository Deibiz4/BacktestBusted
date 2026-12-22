# DaviddTech 2 · Stiff Surge

> **Veredicto (2026-11-04): 🔴 NO PASA**

Tuit de @DaviddTech (3-nov-2026), n.º 2 «Stiff Surge» (SEI 45m, dice +287 %): media de Jurik como línea base, Range Filter como confirmación y ADX como filtro. Reconstruida con versiones públicas.

## Reglas

```yaml
nombre: DaviddTech 2 · Stiff Surge
descripcion: 'Tuit de @DaviddTech (3-nov-2026), n.º 2 «Stiff Surge» (SEI 45m, dice +287 %): media de Jurik como línea base,
  Range Filter como confirmación y ADX como filtro. Reconstruida con versiones públicas.'
marco:
- 1H
- 4H
lados: ambos
largos:
  entrada:
  - cierre cruza_arriba jma(n)
  - filtro_rango_dir() > 0
  - adx(14) > 20
cortos:
  entrada:
  - cierre cruza_abajo jma(n)
  - filtro_rango_dir() < 0
  - adx(14) > 20
stop: 1.5 * atr(14)
objetivo_r: obj
calentamiento: 300
variables:
  n:
  - 7
  - 14
  - 28
  obj:
  - 1.5
  - 2
  - 3
```

## Método

- Probador estándar (`probador/`), con el motor de la batería: 32 monedas de Hyperliquid, cupo 4, una posición por moneda, comisión 0,05 % por lado y funding.
- Variante elegida solo con el entrenamiento (< 2024-10-02): **4H n=28 obj=3** (4H), de 18.
- Validación hasta 2025-10-02; test hasta 2026-10-01 (últimos datos disponibles).
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).

## Resultados

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Azar R/op | Gana al azar |
|---|---|---|---|---|---|---|---|---|
| Entrenamiento | 2117 | +76.0 | +0.036 | 27.1 % | 1.05 | 113.53 | +0.002 | 16/20 |
| Validación | 382 | -37.2 | -0.098 | 23.8 % | 0.88 | 42.36 | -0.061 | 8/20 |
| Test | 322 | +48.9 | +0.152 | 31.1 % | 1.21 | 28.19 | +0.003 | 19/20 |

## Listón

1. ✅ Parámetros elegidos solo con el entrenamiento: 18 variantes; la mejor en entrenamiento es «4H n=28 obj=3».
2. ❌ Gana en validación y en test: Validación -37.2 R, test +48.9 R.
3. ❌ Gana al azar en ≥ 16 de 20 sorteos, en validación y en test: Validación 8/20, test 19/20.
4. ❌ ≥ 70 % de las otras variantes ganan en test: 35 % de 17 variantes.
5. ⏳ Papel 2-3 meses: Se hace después, con el bot en papel.
6. ✅ Gana en al menos la mitad de los años de entrenamiento: 6/8 años positivos.

## Variantes

| Variante | Entrenamiento (R) | Validación (R) | Test (R) |
|---|---|---|---|
| **4H n=28 obj=3** | +76.0 | -37.2 | +48.9 |
| 4H n=28 obj=1.5 | +14.7 | -87.8 | -1.4 |
| 4H n=28 obj=2 | +11.2 | -70.6 | +30.6 |
| 4H n=14 obj=3 | +1.5 | +9.5 | +44.9 |
| 4H n=14 obj=2 | -49.8 | -15.7 | +30.7 |
| 4H n=14 obj=1.5 | -139.3 | -41.1 | +33.6 |
| 4H n=7 obj=3 | -158.1 | -17.7 | -2.0 |
| 4H n=7 obj=2 | -162.4 | -34.6 | +21.0 |
| 4H n=7 obj=1.5 | -213.1 | -62.5 | +8.2 |
| 1H n=28 obj=3 | -500.8 | -73.2 | -75.7 |
| 1H n=7 obj=3 | -554.4 | -56.4 | -2.6 |
| 1H n=14 obj=3 | -826.4 | -54.9 | -96.4 |
| 1H n=28 obj=2 | -832.5 | -103.2 | -112.1 |
| 1H n=7 obj=2 | -896.4 | -88.5 | -153.2 |
| 1H n=14 obj=2 | -926.2 | -160.2 | -152.9 |
| 1H n=7 obj=1.5 | -1126.8 | -111.5 | -200.0 |
| 1H n=28 obj=1.5 | -1192.2 | -123.7 | -157.4 |
| 1H n=14 obj=1.5 | -1214.7 | -144.5 | -213.0 |

Ficheros: `ficha.yaml` (las reglas), `operaciones.csv` (cada operación de la variante elegida) y `resultado.json`.
