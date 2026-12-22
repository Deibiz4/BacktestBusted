#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
check_portfolio_overlap.py — Analizador de Solapamiento y Cobertura de Cartera
==============================================================================
Compara todas las estrategias auditadas en la carpeta `estrategias/` para:
1. Detectar activos que superaron el ciego en más de una estrategia (riesgo de doble exposición).
2. Proponer asignación óptima de capital o exclusiones mutuas.
"""

import os
import sys
import glob
import json
import pandas as pd

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ESTRATEGIAS_DIR = os.path.join(ROOT_DIR, 'estrategias')

def check_overlaps():
    strat_dirs = [d for d in glob.glob(os.path.join(ESTRATEGIAS_DIR, '*')) if os.path.isdir(d)]
    
    validadas_por_estrategia = {}

    for s_dir in strat_dirs:
        strat_name = os.path.basename(s_dir)
        readme_path = os.path.join(s_dir, 'README.md')
        if os.path.exists(readme_path):
            with open(readme_path, 'r', encoding='utf-8') as rf:
                r_text = rf.read()
                if 'DESCARTADA GLOBALMENTE' in r_text or '[DESCARTADA]' in r_text:
                    continue

        csv_path = os.path.join(s_dir, 'monedas_validadas_y_descartadas.csv')
        if os.path.exists(csv_path):
            df = pd.read_csv(csv_path)
            if 'Estado' in df.columns:
                valid = df[df['Estado'].str.contains('VALIDADA', case=False, na=False)]['Moneda'].tolist()
                validadas_por_estrategia[strat_name] = valid

    print("\n=======================================================")
    print("📊 MATRIZ DE SOLAPAMIENTO DE CARTERA CUANTITATIVA")
    print("=======================================================\n")

    for s_name, coins in validadas_por_estrategia.items():
        print(f"🔹 {s_name}: {len(coins)} monedas validadas")

    # Contar frecuencia por moneda
    coin_counts = {}
    for s_name, coins in validadas_por_estrategia.items():
        for c in coins:
            coin_counts.setdefault(c, []).append(s_name)

    dobles = {c: strats for c, strats in coin_counts.items() if len(strats) > 1}

    print(f"\n⚠️ Activos con doble/triple asignación activa ({len(dobles)} monedas):")
    for c, strats in sorted(dobles.items()):
        print(f"   • {c:6s} -> Activa en: {', '.join(strats)}")

    print("\n💡 Regla de Gestión de Riesgo:")
    print("   Si dos estrategias dan señal simultánea en la misma moneda, el bot debe priorizar")
    print("   la de mayor Profit Factor Out-of-Sample o limitar la exposición conjunta a 1R máximo.\n")

if __name__ == '__main__':
    check_overlaps()
