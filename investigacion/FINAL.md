# FINAL – investigación original en Solana (14-dic-2026)

## Veredicto

**Ninguna estrategia cumple con honradez el listón del 20 % final** (PF > 1,3, DD < 20 R y ≥ 30 operaciones cerradas).
- Se ha llegado a «TERMINADO» por la otra vía: **63 hipótesis probadas** (37 de ellas raras).
- La única que lo cumplía sobre el papel (H26, PF 1,49) lo hacía gracias a una operación de +7,1 R que **sigue abierta** al acabar los datos. Con solo operaciones cerradas: PF 1,17.

**Proceso:**
- **Fase 1:** autopsia.
- **Fase 2:** 63 hipótesis (H01–H55 mías; H56–H63 de un subagente).
- **Fase 3:**
  - Elegir la configuración con entrenamiento (60 %) y medirla en validación (20 %).
  - Control al azar con 20 sorteos.
  - De ahí salen 21 candidatas.
  - Walk-forward (2 años de entrenamiento y 6 meses fuera) y 8 monedas más.
  - **Regla de selección fijada antes de mirar el test:** una por familia y orden por el PF del walk-forward. Ver `seleccion_congelada.json`.
  - **Test final una sola vez** (11-jun-2025 → 26-ago-2026) sobre las 5 finalistas.
  - Revisión independiente de un subagente con una reimplementación propia: las cifras coinciden exactamente y no hay fugas de futuro.

## Top 5 (finalistas congeladas)

Formato de cada celda: n · R/op · PF · DD en R. Todo con costes.

| # | Estrategia | Entrenamiento (2020-24) | Validación (2024-25) | Walk-forward (fuera de muestra, 2022-25) | **Test final (2025-26)** | Test, solo cerradas | Azar test | Otras 8 monedas en test |
|---|---|---|---|---|---|---|---|---|
| 1 | **H26** Keltner 4 h (EMA20 + 2 ATR10, a favor de la EMA200), salida al cerrar al otro lado de la EMA20 | 139 · +0,382 · 1,81 · 8,1 | 49 · +0,112 · 1,25 · 7,1 | 107 · +0,372 · 1,84 | **45 · +0,242 · 1,49 · 5,7** | 44 · +0,086 · **1,17** | 20/20 | 7/8 positivas |
| 2 | **H61** ★ Vela de 6 h «eficiente»: grande (> 0,75 ATR) y hecha casi en línea recta → continuación | 162 · +0,445 · 2,05 · 10,4 | 58 · +0,093 · 1,23 · 7,6 | 134 · +0,395 · 2,06 | 59 · +0,000 · 1,00 · 7,1 | 58 · +0,007 · 1,02 | 15/20 | 6/8 |
| 3 | **H46** Votación: ≥ 2 de 4 entradas de tendencia (Donchian, Keltner, z-continuación, área de valor) el mismo día | 205 · +0,243 · 1,56 · 8,4 | 73 · +0,071 · 1,16 · 6,5 | 167 · +0,217 · 1,50 | 74 · +0,046 · 1,08 · 17,5 | 73 · +0,053 · 1,10 | 5/20 | 7/8 |
| 4 | **H29** ★ BTC rompe su Donchian 40 en 4 h y SOL todavía no → entrar en SOL | 133 · +0,249 · 1,58 · 8,0 | 42 · +0,313 · 1,78 · 3,2 | 101 · +0,349 · 1,84 | 50 · +0,037 · 1,06 · 10,7 | igual | 6/20 | 5/7 |
| 5 | **H42** ★ Aceptación fuera del área de valor de 14 días (perfil de volumen), salida por EMA20 | 219 · +0,379 · 2,04 · 8,4 | 75 · +0,107 · 1,32 · 5,4 | 195 · +0,333 · 2,01 | 90 · −0,025 · 0,95 · 19,0 | 89 · −0,174 · 0,68 | 11/20 | 7/8 |

## Por qué no creo que haya una ventaja real (todavía)

1. **Todas caen en el test.** En el walk-forward de 2022-25 las cinco tenían un PF de 1,5–2,1 sobre 100–200 operaciones. En el test, solo H26 queda por encima de 1,1 con operaciones cerradas. Es el mismo cambio de régimen de 2025 que ya se vio en la batería de octubre: la tendencia en 4 h dejó de pagar en cripto.
2. **H26 vive de las colas.**
   - Sin sus 3 mejores operaciones pierde (−0,13 R/op).
   - Solo ganan los largos (+0,50 R/op frente a +0,04 los cortos).
   - Con el multiplicador en 1,5 casi desaparece (PF 1,11).
   - **A favor:** gana al azar 20/20, aguanta el doble de costes y la entrada retrasada una vela, y sale positiva en 7 de 8 monedas en el test. Hay efecto tendencia, pero con 45 operaciones no se distingue de la suerte tras probar 63 ideas.
   - Además, H26 es casi una **Keltner 4H clásica**: solo cambia la salida. No es una idea nueva ni diversifica.
3. **Lo que la autopsia sí confirmó y es útil:**
   - En Solana la reversión a la media pierde en todos los regímenes.
   - En 1 h los costes se comen la ventaja.
   - Las salidas de tendencia regalan unos 2/3 del recorrido.
   - Ninguna barra alternativa ayudó de forma estable: Renko, Kagi, punto y figura, y barras de volumen, rango y volatilidad. Heikin Ashi y las barras de rango dan algo en validación, pero no en entrenamiento.

## Si se quiere seguir

- **H26 en papel como variante de salida de una Keltner 4H** (sale al cruzar la EMA20 en vez de stop/objetivo por ATR). Es lo único que merece la pena seguir mirando y no cuesta nada. **No a real.**
- **H61 (vela eficiente de 6 h)** fue la idea nueva más sólida antes del test. En el test quedó a cero. Revisarla con datos de 2026-27 cuando haya 50 operaciones más.

## Fallos del marco encontrados (para la próxima vez)

- **Operaciones abiertas al acabar los datos:** el motor las cuenta como cerradas al último precio (motivo «fin»). Afectó a H26 (+7,1 R) y a H42. Hay que excluirlas o marcarlas.
- **Puerta de la rejilla demasiado blanda:** solo miraba validación. H57 pasó como CANDIDATA con +0,009 R/op en entrenamiento. Hay que exigir también entrenamiento.
- **Datos que faltan o no se usaron:**
  - El interés abierto de SOL solo tiene 1 mes de datos.
  - Aún no se han usado `data_funding_rate` ni `data_binance_metrics`.

## Archivos (carpeta `investigacion/`)

`AUTOPSIA.md`, `HIPOTESIS.md`, `RESULTADOS.md` (las 63), `DECISIONES.md`, `PROGRESO.md`, `seleccion_congelada.json`, `validacion.json`, `final.json`, `ops_*.csv`.

Código: `motor_sol.py`, `barras.py`, `hipotesis*.py`, `bucle.py`, `validar.py`, `final.py`, `revision_independiente.py`.

---

# Continuación (rondas 3–5, 14-dic): 45 hipótesis más, fuera de la familia «tendencia en 4 h»

**Total del proyecto: 108 hipótesis.** Ninguna supera con honradez un periodo no visto.

## Qué se probó (todo nuevo en este proyecto)

- **Datos nunca usados:**
  - Funding liquidado (H64–H67).
  - Posicionamiento de Binance, cuentas grandes frente a la masa (H68–H71, H95).
  - Flujo agresor por hora (H72–H73).
  - Volatilidad implícita (DVOL) y prima de varianza (H74–H75).
  - Vencimientos de opciones (H76).
  - Bolsa de EE. UU. y Japón, rotación de sectores y curva del VIX (H77–H79, H112).
- **Estadística de la distribución:** asimetría, saltos de bipotencia, volumen en velas verdes, volumen raro para la hora, «escalera» (H81–H84, H91–H94, H118).
- **Pares cubiertos contra BTC:** el residuo vuelve o sigue (H85, H86, H96).
- **Modelos reentrenados cada 6 meses sin afinar:** logística con 15 rasgos y árboles potenciados (H87–H88).
- **Calendario:** bloque horario aprendido, cambio de mes, fin de semana, números redondos (H80, H89, H90, H103, H106).
- **Estructura del mercado entero:** compresión colectiva, absorción colectiva, rezagados tras un golpe de BTC (H99, H115, H117).
- **Régimen aprendido:** seguir o ir contra las rupturas según cómo acabaron las del mercado en los últimos meses (H119).

## Método (más duro que en las rondas 1–2)

- Los eventos raros se prueban en un **panel de 35 monedas** (`panel.py`, `RESULTADOS_PANEL.md`). En SOL sola daban 5–40 operaciones.
- Dos fallos encontrados y corregidos:
  1. **Fuga de 1 vela al alinear series horarias.** H94 parecía la mejor del proyecto: entrenamiento +0,19 → +0,06 R/op al corregirla.
  2. **Stops optimistas en pares sintéticos que solo tienen cierres.** H85 pasó el test final con PF 1,69 y era un artefacto: con ejecución conservadora o con vigilancia horaria pierde en TODOS los tramos.
- **Segunda selección congelada** (`seleccion_panel_congelada.json`: H93, H85, H92, H80, H94). Test una vez (`final_panel.json`): ninguna pasa con ejecución realista.
- **Para la ronda 5,** el antiguo test sirvió de segunda validación, y hay una **reserva fresca** (27-ago → 13-dic-2026, `datos_frescos/`) que no se ha usado: ninguna idea llegó tan lejos.

## Qué aprendimos (lo útil)

1. **El problema no es la señal: es el régimen.** `autopsia_regimen.py`, 35 monedas por semestre:
   - En 4 h y diario, el cociente de varianzas está casi siempre por debajo de 1. No hay tendencia estadística estable.
   - Las rupturas siguen en unos semestres (+1,2 ATR en 2021a) y se dan la vuelta en otros (−0,5 en 2022b, −0,2 y −0,4 en 2025).
   - **Todo lo que funcionó en 2020-24 era, en el fondo, apostar a que «sigue».** Por eso todo cae a la vez a mitad de 2025.
2. **El régimen no se puede aprender mirando atrás** (H119): cambia más rápido que la memoria.
3. **Más correlación con BTC desde 2025** (0,74–0,76): queda menos movimiento propio que aprovechar en cada moneda.
4. **Un modelo de 15 variables bien hecho (sin fugas, reentrenado) no predice las 24 h siguientes.** Es la señal más clara de que, en estas escalas, el precio y el flujo público están muy cerca de ser impredecibles.
5. **Perdedoras consistentes:**
   - La asimetría negativa como señal de compra (H81) pierde en 30 de 34 monedas.
   - El funding alto sin avance (H64) pierde.
   - Sus inversas ganan algo en desarrollo, pero no en datos nuevos.

## Hacia dónde tendría sentido ir (no predecir el precio)

- **Eventos de oferta programados:** desbloqueos de tokens (hay datos en `scratch/data_desbloqueos`).
- **Ventajas estructurales, no predictivas:**
  - Cobrar el funding con posición cubierta.
  - Operar como creador de mercado (maker) en lugar de tomador. Ojo: los costes taker (0,07 %) son la mitad del problema en 1 h.
- **Usar la reserva fresca** solo para las ideas de esos ejes.
