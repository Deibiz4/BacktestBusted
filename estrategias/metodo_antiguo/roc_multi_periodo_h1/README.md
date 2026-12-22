> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). Repetida con el método nuevo: [bateria_1h/roc_multi](../../bateria_1h/roc_multi/).

# 🚀 ROC Multi-Periodo (3h+8h+24h) (H1)

> **Veredicto:** **DESCARTADA (0/35 VALIDADAS)** — El momentum multi-periodo de ROC en H1 no supera de forma robusta el Filtro de Riesgo Institucional v2 en la ventana ciega OOS.

---

## 🎯 1. Tesis de la Estrategia
Construye un oscilador compuesto ponderado:
ROC_comp = 0.5 * ROC_3 + 0.3 * ROC_8 + 0.2 * ROC_24
* Ruptura alcista del umbral -> Señal LONG.
* Ruptura bajista del umbral -> Señal SHORT.

---

## 📊 2. Resultados de la Auditoría OOS (12 Meses Ciegos)

Ver tabla completa en [`monedas_validadas_y_descartadas.csv`](../../../estrategias/metodo_antiguo/roc_multi_periodo_h1/monedas_validadas_y_descartadas.csv).
