> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# 📊 Open Interest Divergence (H4)

> **Veredicto:** 🔴 **DESCARTADA (Limitación de Retención de Datos de Plataforma)** — La API pública de Binance Futures (`fapi/v1/openInterestHist`) impone una restricción dura de retención de datos de aproximadamente 30 días, lo que impide técnicamente realizar una validación fuera de muestra (OOS) de 365 días móviles con rigor estadístico y confianza institucional.

---

## 🎯 1. Tesis Teórica de la Estrategia

Busca divergencias entre el precio y el Interés Abierto (Open Interest):
* **Divergencia Alcista (Absorción/Liquidación de Shorts):** El precio marca nuevos mínimos mientras el Open Interest disminuye drásticamente $\rightarrow$ Cierre masivo de posiciones cortas y agotamiento vendedor.
* **Divergencia Bajista (Agotamiento Comprador):** El precio marca nuevos máximos pero el Open Interest cae $\rightarrow$ Falta de capital fresco institucional respaldando el impulso.

---

## ⚠️ 2. Motivo Técnico de Descarte Institucional

1. **Retención de Datos en Binance Futures API:** Al igual que se documentó exhaustivamente en `estrategias/metodo_antiguo/oi_cvd_confluence_h1/` (Estrategia #2), el endpoint `fapi/v1/openInterestHist` solo almacena un búfer rodante de ~30 días.
2. **Imposibilidad de Validación Ciega OOS:** El protocolo institucional Risk Filter v2 exige un mínimo de 12 meses móviles ciegos (OOS) para auditar la robustez y evitar sobreajuste temporal. Operar una estrategia sin histórico verificado viola los principios fundamentales de gestión de riesgo institucional.

---

## 📁 3. Archivos del Registro
* [`monedas_validadas_y_descartadas.csv`](../../../estrategias/metodo_antiguo/open_interest_divergence_h4/monedas_validadas_y_descartadas.csv)
* [`bot_config.json`](../../../estrategias/metodo_antiguo/open_interest_divergence_h4/bot_config.json)
