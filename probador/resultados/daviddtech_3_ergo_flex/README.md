# DaviddTech 3 · Ergo-Flex

> **Veredicto (2026-11-04): 🔴 NO PASA**

Tuit de @DaviddTech (3-nov-2026), n.º 3 «Ergo-Flex» (ETH 51m): Supertrend + Waddah Attar Explosion, stop ATR 3,6 y riesgo/beneficio 2,8 (los únicos números que da). Gatillo: las barras del WAE superan la línea de explosión.

## Reglas

```yaml
nombre: DaviddTech 3 · Ergo-Flex
descripcion: 'Tuit de @DaviddTech (3-nov-2026), n.º 3 «Ergo-Flex» (ETH 51m): Supertrend + Waddah Attar Explosion, stop ATR
  3,6 y riesgo/beneficio 2,8 (los únicos números que da). Gatillo: las barras del WAE superan la línea de explosión.'
marco:
- 1H
- 4H
lados: ambos
largos:
  entrada:
  - supertrend(10, k) > 0
  - wae_fuerza() cruza_arriba wae_explosion()
  - wae_explosion() > wae_zona()
cortos:
  entrada:
  - supertrend(10, k) < 0
  - -wae_fuerza() cruza_arriba wae_explosion()
  - wae_explosion() > wae_zona()
stop: 3.6 * atr(14)
objetivo_r: obj
calentamiento: 300
variables:
  k:
  - 2
  - 3
  - 4
  obj:
  - 2
  - 2.8
  - 3.5
```

## Método

- Probador estándar (`probador/`), con el motor de la batería: 32 monedas de Hyperliquid, cupo 4, una posición por moneda, comisión 0,05 % por lado y funding.
- Variante elegida solo con el entrenamiento (< 2024-10-02): **1H k=3 obj=3.5** (1H), de 18.
- Validación hasta 2025-10-02; test hasta 2026-08-26 (últimos datos disponibles).
- Control: las mismas señales en momentos al azar del mismo año y moneda (20 sorteos).

## Resultados

| Tramo | Operaciones | R total | R/op | Acierto | PF | Caída máx. (R) | Azar R/op | Gana al azar |
|---|---|---|---|---|---|---|---|---|
| Entrenamiento | 1245 | +134.2 | +0.108 | 28.5 % | 1.15 | 70.1 | +0.054 | 16/20 |
| Validación | 290 | -5.0 | -0.017 | 24.8 % | 0.98 | 27.4 | -0.024 | 9/20 |
| Test | 210 | +62.4 | +0.297 | 35.2 % | 1.45 | 20.24 | +0.061 | 20/20 |

## Listón

1. ✅ Parámetros elegidos solo con el entrenamiento: 18 variantes; la mejor en entrenamiento es «1H k=3 obj=3.5».
2. ❌ Gana en validación y en test: Validación -5.0 R, test +62.4 R.
3. ❌ Gana al azar en ≥ 16 de 20 sorteos, en validación y en test: Validación 9/20, test 20/20.
4. ✅ ≥ 70 % de las otras variantes ganan en test: 82 % de 17 variantes.
5. ⏳ Papel 2-3 meses: Se hace después, con el bot en papel.
6. ✅ Gana en al menos la mitad de los años de entrenamiento: 3/5 años positivos.

## Variantes

| Variante | Entrenamiento (R) | Validación (R) | Test (R) |
|---|---|---|---|
| **1H k=3 obj=3.5** | +134.2 | -5.0 | +62.4 |
| 1H k=4 obj=3.5 | +131.9 | -1.8 | +49.7 |
| 1H k=4 obj=2.8 | +105.2 | +55.8 | +56.3 |
| 1H k=4 obj=2 | +103.0 | +6.0 | +34.0 |
| 1H k=3 obj=2.8 | +100.9 | +13.7 | +55.9 |
| 4H k=3 obj=2.8 | +99.0 | +9.0 | +6.3 |
| 4H k=3 obj=3.5 | +97.3 | +3.3 | +1.4 |
| 4H k=2 obj=2 | +82.5 | +13.6 | -1.9 |
| 1H k=2 obj=3.5 | +82.0 | -14.8 | +56.5 |
| 4H k=2 obj=3.5 | +78.5 | +11.3 | +1.4 |
| 4H k=3 obj=2 | +72.7 | +19.7 | +14.5 |
| 4H k=4 obj=2.8 | +71.0 | -16.0 | +15.9 |
| 4H k=4 obj=2 | +62.7 | +18.4 | +27.2 |
| 4H k=2 obj=2.8 | +57.6 | -8.8 | +2.2 |
| 4H k=4 obj=3.5 | +47.4 | -24.9 | +19.2 |
| 1H k=3 obj=2 | +24.8 | +1.1 | -18.4 |
| 1H k=2 obj=2.8 | +7.9 | +12.9 | +10.1 |
| 1H k=2 obj=2 | -39.1 | -31.9 | -4.6 |

Ficheros: `ficha.yaml` (las reglas), `operaciones.csv` (cada operación de la variante elegida) y `resultado.json`.
