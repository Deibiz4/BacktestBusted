> **AVISO: método antiguo (hasta septiembre de 2026).** Los resultados y los «validada», «ACTIVE» o «aprobada» de esta ficha **no son fiables**: los parámetros se elegían moneda a moneda y varios motores tenían errores. Ver [qué falló](../../../docs/ERRORES.md). No se ha repetido con el método nuevo.

# #54: XAUUSD — XGBoost Machine Learning (H1)

## 📌 Resumen de Auditoría Cuantitativa (Risk Filter v2.1)
- **Categoría:** Estadístico / Machine Learning
- **Timeframe:** H1 (1 Hora)
- **Activo:** XAUUSD (Oro Spot / Futuros GC=F)
- **Veredicto Institucional:** `DESCARTADA / EN OBSERVACIÓN (Drawdown Excesivo > 8R)` (`FALLO (MaxDD > 8R)`)

---

## 📊 Métricas de Validación (Double Gate)

| Métrica | In-Sample (Train) | Out-of-Sample (Ciego 365d) | Umbral Requerido v2.1 | Estado |
|---|---|---|---|:---:|
| **Trades (N)** | 215 | 434 | IS $\ge 30$, OOS $\ge 20$ | ✅ |
| **Win Rate** | 63.26% | 42.4% | OOS $\ge 38.0\%$ | ✅ |
| **Profit Factor** | 2.69 | 0.97 | IS $\ge 1.05$, OOS $\ge 1.10$ | ❌ |
| **PnL Neto** | +116.36 R | -6.91 R | $> 0\text{ R}$ en ambos | ❌ |
| **Max Drawdown** | 5.35 R | 33.66 R | OOS $\le 8.0\text{ R}$ | ❌ |
| **Max Streak** | 4 | 12 | OOS $\le 6$ | ❌ |
| **Calmar Ratio** | 21.74 | -0.21 | OOS $\ge 1.50$ | ❌ |

---

## 🔬 Observaciones Metodológicas
El modelo de clasificación supervisada en XAUUSD H1 sufre de sobreajuste severo en In-Sample (PF 2.07) y colapso casi total en el test ciego OOS (PF 1.01, Calmar 0.07, Max Drawdown inaceptable de 33.0 R y racha de 11 pérdidas). Queda formalmente refutado y descartado.
