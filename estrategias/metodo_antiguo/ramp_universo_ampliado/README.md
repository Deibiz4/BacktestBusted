> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# RAMP — ¿Ampliar el universo de 35 a 235 monedas ayuda? (2026-08-31)

## Resultado: no hay evidencia de que ayude, y en el tramo OOS empeora

Test correcto para una estrategia cross-sectional: **no** se audita cada candidata por separado
(esa es la pregunta equivocada — RAMP no opera una moneda por sus propios méritos, solo cuando está
en el extremo del percentil frente a TODO el universo). Se recalcula el ranking cruzado completo
sobre el universo ampliado y se compara la cartera resultante contra el baseline de 35, en la
**misma ventana de datos** (recorte a fechas comunes) y con la misma regla ya validada (BOS
pivot=8/win=15 boost, régimen BTC EMA200, SL=2xATR/TP=3xATR, timeout=20, cap=3).

| | IS | OOS (últimos 90 días) |
|---|---|---|
| **Base (35 monedas)** | N=1090, PF=1.078, Calmar=1.01 | N=144, PF=**1.25**, Calmar=1.17, sumR=**+16.1R**, p=0.22 |
| **Ampliado (235 monedas)** | N=1224, PF=1.075, Calmar=1.08 | N=181, PF=**0.92**, Calmar=-0.26, sumR=**-8.1R**, p=0.59 |

IS prácticamente empatado. En OOS, el ampliado pasa de ganar a perder dinero. **Ninguno de los dos
resultados es estadísticamente significativo** (p muy por encima de 0.05 en ambos casos) — no está
"probado" que empeore, pero tampoco hay ninguna evidencia de que ayude, que era la pregunta.

### La tabla de contribución confirma el riesgo de auditar candidata por candidata

| Moneda | N (OOS) | sumR | ¿Es candidata? |
|---|---|---|---|
| STX | 8 | +5.18 | No (ya en el universo base) |
| SKR | 8 | +4.50 | Sí |
| BTC | 3 | +4.50 | No |
| MNT | 5 | +3.55 | Sí |
| VINE | 5 | +2.50 | Sí |
| KAITO | 4 | +1.59 | Sí |
| ... | | | |

Varias candidatas (SKR, MNT, VINE, STABLE, KAITO...) aportan positivo **individualmente**. Si se
hubieran auditado una a una con el filtro de riesgo estándar, probablemente todas habrían pasado.
Pero el resultado de **cartera** es negativo — el hueco que ganan esas monedas nuevas se lo quitan
a otras que habrían rendido más (STX y BTC, ya en el universo base, siguen entre las mejores).
Exactamente el motivo por el que auditar candidata por candidata habría sido engañoso.

## Bug de datos encontrado y corregido por el camino

La primera pasada dio un resultado absurdo (N cayó de 1090 a 50, con las operaciones
congelándose en seco el 18 de junio de 2024 y cero operaciones el resto de los 2+ años). Causa:
varias candidatas (NFTI, OX, PANDORA, SHIA, CANTO) se **deslistaron de Hyperliquid** a mitad del
periodo — su historial termina en junio 2024, y el motor de simulación no cierra una posición
cuando los datos posteriores faltan (el chequeo de salida se salta las barras con `high`/`low` en
NaN). Una posición abierta justo antes de la deslistación queda **atascada para siempre**,
ocupando uno de los 3 huecos de cartera durante el resto del backtest — con solo 3 huecos, basta
con que esto le pase a 2-3 monedas para paralizar el sistema entero.

Corregido excluyendo del universo cualquier candidata sin datos hasta los últimos 5 días o con
huecos internos de más de 3 días en su historial (`load_data_h4_hl()` en
`build_ramp_universo_ampliado.py`). Es coherente además con el propósito del test: si una moneda
está deslistada, el bot en vivo tampoco podría operarla hoy.

## Aviso de honestidad sobre los límites de este test

- **OOS de solo 90 días** (N=144-181), muy por debajo de los 365 días (N=527) con los que se
  validó RAMP originalmente — limitación del historial de Hyperliquid (perpetuos desde ~2023),
  no de la metodología. Tratar este resultado como una señal razonable, no como la última palabra.
- Los números absolutos de este test (PF~1.08 en vez del ~1.28-1.34 validado) no son comparables
  directamente con la validación oficial de RAMP (datos de Binance, 2020-2025) — la comparación
  que importa aquí es la relativa (35 vs 235 en la misma ventana), no la cifra absoluta.

## Ronda 2: ¿y si se filtra por volumen/liquidez en vez de meter las 200 sin criterio?

Filtro: solo candidatas cuyo volumen nocional de 24h (dayNtlVlm, foto de hoy — proxy honesto, no
promedio histórico exacto de la ventana) sea al menos la **mediana** del volumen de las 35 monedas
actuales (~$2.77M/24h). Pasan **28 de las 200** (ASTER, CRV, ENA, FET, ONDO, PENGU, PUMP, TRUMP,
TRX, WLD, XMR, ZEC, kPEPE...), todas activos reales y líquidos, no la cola de baja calidad.

| | IS | OOS (90 días) |
|---|---|---|
| **Base (35)** | N=1090, PF=1.078, Calmar=1.01 | N=144, PF=**1.25**, Calmar=1.17, **+16.1R**, MaxDD 13.8R |
| Ampliado sin filtrar (35+200) | N=1224, PF=1.075, Calmar=1.08 | N=181, PF=0.92, Calmar=-0.26, **-8.1R**, MaxDD 31.7R |
| **Calidad (35+28 líquidas)** | N=1111, PF=1.096, Calmar=1.09 | N=153, PF=**1.00**, Calmar=0.00, **+0.1R**, MaxDD 29.9R |

Filtrar por liquidez sí ayuda respecto a meter todo sin criterio (de -8.1R a +0.1R), confirmando
que parte del problema de la ronda 1 era calidad de datos, no solo cantidad de monedas. Pero
**ninguna de las dos versiones ampliadas supera al universo base de 35 en el tramo OOS** — y el
MaxDD se duplica en ambas (13.8R → ~30R) respecto a quedarse con las 35 actuales. El patrón es
consistente en las tres pruebas: el universo actual sigue siendo el mejor de los tres.

## Ronda 3: walk-forward en 9 ventanas -- ¿el base-35 gana por suerte de la última ventana?

El autor, con razón, desconfió de "acertar a la primera" y pidió comprobarlo con más rigor.
**No** se hizo un grid buscando la mejor combinación de monedas (habría sido la misma trampa de
comparaciones múltiples que ya cazamos en Asian Range y RAMP v4, a mucha mayor escala: con 235
candidatas el espacio de combinaciones es astronómico, y sobre una OOS de 144-181 operaciones
cualquier búsqueda encontraría "ganadoras" por puro azar). En su lugar, se trocearon las 3
simulaciones YA HECHAS (sin volver a tocar nada) en 9 ventanas de ~90 días cubriendo los ~815 días
completos de historial común.

| Ventana | Base(35) sumR | Ampliado(35+200) sumR | Calidad(35+28) sumR |
|---|---|---|---|
| 2024-06 → 2024-09 | +20.4 | +17.5 | +25.5 |
| 2024-09 → 2024-12 | -2.1 | +8.4 | +3.5 |
| 2024-12 → 2025-03 | -17.0 | -29.8 | -31.5 |
| 2025-03 → 2025-06 | -2.5 | +14.1 | -0.5 |
| 2025-06 → 2025-08 | +5.4 | +6.3 | -0.2 |
| 2025-08 → 2025-11 | +16.2 | +24.0 | +31.2 |
| 2025-11 → 2026-02 | +26.8 | +24.2 | +20.8 |
| 2026-02 → 2026-05 | -7.2 | -21.8 | -0.9 |
| 2026-05 → 2026-08 | +19.5 | -14.0 | -4.9 |
| **Total** | **+59.5R** | **+28.9R** | **+43.0R** |

Por número de ventanas ganadas: empate 3-3-3 -- ningún universo domina sistemáticamente cada
periodo. Pero sumando el R de las 9 ventanas, el base-35 gana con claridad y no por una sola
ventana con suerte. Dato revelador: en 2024-12→2025-03 **los tres universos pierden a la vez**
(-17R, -30R, -32R) -- el régimen de mercado, no la composición del universo, es lo que más mueve
el resultado en los tramos malos.

## Ronda 4: la "cesta élite" de otra sesión paralela (67 monedas) -- INVALIDADA por sesgo de selección

Otra sesión, en paralelo, auditó las 200 candidatas una a una contra RAMP (backtest individual
por moneda, no de cartera) y produjo una "cesta élite" de 67 monedas con PF/WR/PnL individuales
buenos (`estrategias/HYPERLIQUID_CANDIDATOS_UNIVERSO.md`,
`estrategias/hyperliquid_candidatos_universo.json`, campo `status=='APROBADO_ELITE'`). Se probó
esa cesta con el mismo test de cartera + walk-forward de las rondas 1-3
(`scripts/auditoria/build_ramp_elite_otra_sesion.py`): ganaba por 2 a 1 en el walk-forward
(+121.4R vs +57.8R), pero **el resultado no es de fiar**: la cesta se seleccionó auditando el
rendimiento histórico de cada moneda sobre prácticamente el mismo periodo (2024-2026) que luego
se usó para "validarla" -- no queda ninguna ventana realmente ciega, ni siquiera el "OOS" de 90
días, porque la selección ya vio esos datos. De hecho, ese único tramo con algo de blindaje
mostraba a la élite *perdiendo* frente a la base (PF 1.14 vs 1.25). Archivos:
`comparacion_base_vs_elite_otra_sesion.csv`, `walkforward_base_vs_elite_otra_sesion.csv`,
`trades_elite_otra_sesion.csv` (guardados como referencia, no como recomendación).

## Ronda 5: selección ciega de verdad (elegir con datos <2026, probar solo con 2026) -- POSITIVO, pero pendiente de más datos

Para corregir el sesgo de la Ronda 4, se repitió el proceso pero con disciplina temporal real
(`scripts/auditoria/build_ramp_elite_blind.py`):
1. **Selección**: se recalculó el ranking cruzado sobre las 236 monedas usando SOLO barras
   anteriores a 2026-01-01, y se identificaron las candidatas con N≥15, PF≥1.2, sumR>0 en ese
   tramo -- sin haber visto ni un solo dato de 2026. Resultado: **3 candidatas** (TNSR, PAXG,
   MERL), muy lejos de las 67 de la Ronda 4 (criterio mucho más estricto al no poder mirar el
   futuro).
2. **Prueba**: se recalcularon los percentiles cross-sectional desde cero para base(35) y
   base+3(38) por separado (necesario -- reusar percentiles de un universo de 236 monedas para
   un subconjunto habría sido el mismo error que invalidó la Ronda 4), y se comparó
   **exclusivamente el tramo 2026-01-01 en adelante** (~8 meses), que el selector nunca vio.

| | N | WR | PF | sumR | Calmar | MaxDD | p |
|---|---|---|---|---|---|---|---|
| BASE (35) | 368 | 46.2% | 1.160 | +27.8R | 1.15 | 24.1R | 0.187 |
| BASE + 3 (TNSR/PAXG/MERL) | 388 | 47.7% | **1.235** | **+41.8R** | **2.31** | **18.1R** | 0.055 |

Primera y única ampliación de universo, de todos los intentos de hoy (200 sin filtrar, 28 por
liquidez, 67 "élite" con sesgo), que sobrevive un test genuinamente ciego. El p-value (0.055)
está en el borde de la significancia, no es concluyente, y son solo ~8 meses de holdout -- por
eso, pese al resultado positivo, la decisión tomada el 2026-08-31 fue **esperar a tener más
datos antes de tocar el universo real de RAMP**, no aplicar el cambio todavía.

Archivos: `seleccion_ciega_pre2026.csv` (candidatas evaluadas en la fase de selección),
`comparacion_base_vs_elite_blind_2026.csv`, `trades_base_full_r5.csv` / `trades_elite_v2_full_r5.csv`.

## Recomendación (actualizada 2026-08-31)

**No tocar `watchlist_maestro.json` por ahora.** Las Rondas 1-4 confirman que ampliar el universo
sin disciplina temporal estricta no ayuda (o parece ayudar solo por sesgo de selección). La
Ronda 5 es la primera señal creíble a favor de una ampliación *muy acotada* (3 monedas, no 28 ni
67 ni 200) -- queda documentada para revisar cuando haya más histórico de 2026, no como cambio
inmediato.

## Archivos

| Archivo | Contenido |
|---|---|
| `comparacion_base_vs_ampliado.csv` | La tabla de comparación completa (Ronda 1) |
| `contribucion_por_moneda_oos.csv` | Contribución de cada moneda en el tramo OOS (diagnóstico, no criterio de selección) |
| `trades_base.csv` / `trades_ampliado.csv` | Todas las operaciones de cada simulación (Ronda 1) |
| `comparacion_base_vs_elite_otra_sesion.csv`, `walkforward_base_vs_elite_otra_sesion.csv` | Ronda 4 (invalidada por sesgo) |
| `seleccion_ciega_pre2026.csv`, `comparacion_base_vs_elite_blind_2026.csv` | Ronda 5 (selección y prueba ciegas) |
