# Decisiones (investigación original, dic-2026)

El encargo dejaba huecos (`<N>`, `<X %>`, carpeta de resultados). Estas son las decisiones tomadas y por qué.

| # | Decisión | Por qué |
|---|---|---|
| 1 | **Activo principal: SOLUSDT de Binance**, 1 h desde 11-ago-2020 y 15 m desde oct-2020. Otros marcos (2h, 3h, 6h, 8h, 12h, 1d) se construyen agrupando la de 1 h; las barras alternativas (Renko, rango, volumen, volatilidad) salen de la de 15 m. | El encargo pide primero todo en Solana. Son los datos que ya había, revisados en estudios anteriores. |
| 2 | **Tramos por fecha: train < 27-mar-2024 ≤ validación < 11-jun-2025 ≤ test** (60/20/20 de las velas de 1 h). | 60/20/20 tal como pide el encargo. El test va de jun-2025 a ago-2026 (~14 meses) y no se mira hasta el final. |
| 3 | **Costes: 0,05 % de comisión + 0,02 % de deslizamiento por lado**, más 0,01 % de funding cada 8 h en contra. | Es la comisión taker de Binance/Hyperliquid más un deslizamiento prudente para SOL. El funding es el de referencia de los estudios anteriores. |
| 4 | **Entrada a la apertura de la vela siguiente** a la señal. | Más exigente que entrar al cierre de la vela de señal, como hacía el motor anterior. |
| 5 | **Máximo 4 parámetros por estrategia** (contando los de salida), y como mucho **3 optimizables**. | Pocos grados de libertad para que no se pueda «encontrar» una curva buena por casualidad. |
| 6 | **Mínimo de operaciones: 100 en entrenamiento, 30 en validación y 30 en test.** | Por debajo de eso un PF de 1,3 se consigue con suerte. |
| 7 | **«Terminado» = PF > 1,3 en el test final, drawdown < 20 R (20 % arriesgando el 1 % por operación) y ≥ 30 operaciones en el test.** Además debe ser positiva en validación y ganar al control al azar (≥ 16 de 20). | Son los huecos del encargo rellenados con valores razonables para un 1 % de riesgo. |
| 8 | **Control al azar:** las mismas señales (número y lados) puestas en velas al azar del mismo tramo, con las mismas salidas, en 20 sorteos. | Separa la ventaja de la entrada de la de las salidas y del sesgo del mercado (p. ej. largos en un año alcista). |
| 9 | **Walk-forward:** las finalistas se reoptimizan en ventanas móviles (2 años de entrenamiento y 6 meses de prueba, dentro del 80 % inicial). **Otro activo:** ETH, BTC y AVAX con los mismos parámetros. | Es lo que pide el encargo. |
| 10 | **Nada por debajo de 1 h de media por vela.** Las barras alternativas se calibran para que duren de media ≥ 1 h. Sí se prueban marcos raros (2h, 3h, 6h, 8h, 12h). Los 7 m y 45 m del encargo no se prueban. | El autor ya dijo antes que no quiere estrategias de minutos. |
| 11 | **Los backtests van de uno en uno**, no en paralelo. Los subagentes se usan para proponer ideas y para revisar las candidatas con ojos frescos, no para lanzar backtests a la vez. | El PC tiene poca memoria y ya se cortaron procesos por eso. |
| 12 | **La autopsia (fase 1) solo usa entrenamiento + validación.** | Para no contaminar el test final. |
| 13 | Una sola posición a la vez en Solana; sin apalancamiento en el cálculo (todo en R). | Es lo más simple de medir. La cartera multi-activo queda para más adelante. |

## Añadidas en las rondas 3–4 (14-dic)

| # | Decisión | Por qué |
|---|---|---|
| 14 | **Las operaciones abiertas al acabar los datos ya no cuentan** (antes se valoraban al último precio). | Inflaban H26 y H42 en el test final. |
| 15 | **Puerta extra para ser candidata:** PF de entrenamiento ≥ 1,1 y al menos el 50 % de la rejilla positiva en entrenamiento. | H57 pasó con +0,009 R/op en entrenamiento. |
| 16 | **Ideas de eventos raros (funding, posicionamiento, macro) se prueban en un PANEL de 35 monedas** (`panel.py`). En Solana sola dan 5–40 operaciones. | Sin eso no hay potencia estadística. Se cuentan las fechas distintas porque los eventos macro son comunes a todas las monedas. |
| 17 | **Series externas indexadas por el momento en que se CONOCEN.** Series de velas: apertura + duración (`alinear_vela`). Métricas y diarios: día + 1. Bolsa y VIX: 22:00 UTC. Funding: hora de liquidación. | Se encontró una fuga de 1 vela (H94 pasó de +0,19 a +0,06 R/op en entrenamiento al corregirla). |
| 18 | **Pares sintéticos (SOL contra beta·BTC): open = high = low = close** y vigilancia horaria. Nada de rellenar stops al nivel exacto con solo cierres. | H85 parecía la mejor del proyecto (test PF 1,69) y era un artefacto: con ejecución realista pierde en todos los tramos. |
| 19 | **Segunda selección congelada (panel):** `seleccion_panel_congelada.json`. Test una sola vez: `final_panel.json`. | Misma disciplina que en la ronda 1. |
