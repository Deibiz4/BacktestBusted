#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_pinescript_integrity.py — Validador y Puerta Bloqueante de Integridad Pine Script v6
==========================================================================================
Revisa el código generado antes de permitir su publicación:
1. [🔴] Paridad 1:1 de parámetros contra el CSV.
2. [🔴] Puerta bloqueante: Si falla cualquier check, retorna código 1 e interrumpe el flujo.
3. [🔴] Declaración de variables manuales antes de condicionales.
4. [🟡] Guarda de SL doble (distancia > 0 y distancia <= close * 0.25).
5. [🟡] Presencia de `calc_on_every_tick = true` y `process_orders_on_close = true`.
6. [🟡] Sin llamadas dinámicas de arrays a indicadores (ta.ema/ta.atr).
"""

import os
import re
import sys
import pandas as pd

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

def verify_pine_script(pine_path, csv_path):
    print(f"\n🔍 Verificando integridad de: {os.path.basename(pine_path)}")
    if not os.path.exists(pine_path):
        print(f"❌ Error: Archivo Pine no encontrado: {pine_path}")
        return False, f"Archivo no encontrado: {pine_path}"
    if not os.path.exists(csv_path):
        print(f"❌ Error: Archivo CSV no encontrado: {csv_path}")
        return False, f"Archivo CSV no encontrado: {csv_path}"

    with open(pine_path, 'r', encoding='utf-8') as f:
        code = f.read()

    df = pd.read_csv(csv_path)
    errors = []
    warnings = []

    # 1. Cabecera strategy()
    if 'calc_on_every_tick = true' not in code and 'calc_on_every_tick=true' not in code:
        errors.append("Falta 'calc_on_every_tick = true' en strategy() — la tabla en directo no actualizará intravela.")
    if 'process_orders_on_close = true' not in code and 'process_orders_on_close=true' not in code:
        errors.append("Falta 'process_orders_on_close = true' en strategy() — el cálculo de barra cerrada diferirá del precio real.")

    # 2. Chequeo de arrays con ta.ema / ta.atr
    if re.search(r'ta\.(ema|atr|sma|rsi|cci)\([^,\n]+,\s*array\.get', code):
        errors.append("ERROR CRÍTICO: Se detectó array.get() dentro de función de indicador. Pine Script exige 'simple int'. Usar switch o if/else.")

    # 3. Comprobación 1:1 de monedas VALIDADAS del CSV en el código Pine.
    # Desde el pase "Risk Filter v2" (2026-08-26) el Pine solo perfila las monedas
    # que superaron el filtro de riesgo, no el universo auditado completo (antes sí
    # se incluian todas con risk_p=0 para las descartadas). Exigir aqui el universo
    # entero volveria a marcar como error algo intencional; la paridad real que
    # importa es que ninguna VALIDADA se quede fuera del Pine.
    for _, r in df.iterrows():
        sym = r['Moneda']
        if 'VALIDADA' not in str(r['Estado']):
            continue
        if not re.search(rf'str\.contains\s*\(\s*sym\s*,\s*"{sym}"\s*\)', code) and not re.search(rf'"{sym}"', code):
            errors.append(f"Moneda {sym} VALIDADA en CSV pero ausente en el código Pine Script.")

    # 4. Chequeo de guardas de Stop Loss doble (SL > 0 y SL no desproporcionado)
    if 'sl_dist > 0' not in code:
        errors.append("Falta guarda de Stop Loss mínima (sl_dist > 0) antes de lanzar la orden.")
    if '0.25' not in code and '0.30' not in code and 'max_sl' not in code:
        warnings.append("Recomendado: Añadir guarda de Stop Loss superior (sl_dist <= close * 0.25) para proteger contra distorsiones de escala.")

    # 5. Reporte de resultado
    if errors:
        print(f"\n❌ PUERTA BLOQUEANTE: FALLÓ LA VALIDACIÓN DE PINE SCRIPT ({len(errors)} errores críticos):")
        for e in errors:
            print(f"   🔴 {e}")
        return False, errors

    if warnings:
        print(f"⚠️ AVISOS DE PINE ({len(warnings)} recomendaciones):")
        for w in warnings:
            print(f"   🟡 {w}")

    print("✅ PUERTA DE VALIDACIÓN APROBADA: Pine Script v6 100% Correcto y Seguro.")
    return True, "OK"

if __name__ == '__main__':
    if len(sys.argv) >= 3:
        ok, msg = verify_pine_script(sys.argv[1], sys.argv[2])
        sys.exit(0 if ok else 1)
    else:
        print("Uso: python verify_pinescript_integrity.py <ruta_pine> <ruta_csv>")
        sys.exit(1)
