#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Grid bot neutral en 1H con el método de la batería (13-nov-2026). Reglas fijadas ANTES de ejecutar:

POR QUÉ NO SE REUTILIZA LA SIMULACIÓN DE AGOSTO (scripts/divisas/backtest_grid_bot.py · simulate_grid_window):
  tiene un fallo de lógica. En cada vela «compra» todos los niveles que están POR ENCIMA del cierre anterior
  (condición `lo <= lv and lv > prev_close`, que se cumple siempre) y «vende en corto» todos los que están por debajo,
  aunque el precio no los toque. Con el precio plano en 100 y una rejilla del 1 % abre 4 operaciones fantasma y las
  cierra todas en pérdida (−1,07 %, −2,04 %, −2,12 %, −1,09 %). Es lo contrario de un grid (que compra por debajo y
  vende por encima) y explica el PF 0,52 / 0 de 34 monedas de agosto. Aquí se escribe un grid correcto.

GRID (neutral, órdenes límite que se reponen):
  - Al empezar cada ventana: centro P0 = apertura de su primera vela. Niveles L_k = P0·(1 + k·sep), k = −N..N
    (aritméticos, como en agosto). Entre cada par de niveles hay un «hueco» con una orden:
      · huecos por debajo de P0: compra límite en el nivel de abajo; al llenarse, venta límite en el de arriba (ciclo largo);
      · huecos por encima de P0: venta límite (corto) en el nivel de arriba; al llenarse, recompra en el de abajo (ciclo corto).
    Al cerrar un ciclo se repone la orden inicial del hueco. Fuera de la rejilla no hay órdenes.
  - Recorrido dentro de la vela: cierre anterior → apertura → (mínimo y luego máximo si la vela cierra ≥ apertura;
    máximo y luego mínimo si no) → cierre. Una orden se llena si el recorrido toca su nivel, al precio del nivel.
  - Reinicio cada W días: el inventario abierto se cierra al cierre de la última vela de la ventana («cierre forzado»)
    y la rejilla se vuelve a centrar. También se reinicia en los cortes de tramo (2024-10-02 y 2025-10-02), para que
    ninguna ventana mezcle tramos.

CAPITAL Y UNIDADES:
  - Cada una de las 32 monedas tiene una «bolsa» de capital igual; cada orden mueve 1/N de la bolsa. Exposición
    máxima por moneda = 1× su bolsa (todas las órdenes de un lado llenas); exposición total ≤ 1× el capital de la
    cartera. Las monedas sin datos todavía no operan (su bolsa queda en efectivo).
  - Unidad principal: % del capital TOTAL de la cartera (32 bolsas). Es la que se usa para elegir la combinación
    (las R de combinaciones con separación distinta no son comparables).
  - Unidad secundaria «R» := beneficio bruto de un ciclo = sep × tamaño de orden (como en agosto). Solo para R/op.

COSTES: comisión 0,05 % por lado sobre el nominal de cada llenado; funding 0,01 % cada 8 h en contra sobre el nominal
  del inventario abierto (se cobra en cada cierre horario mientras el hueco está abierto).

REJILLA (16 combinaciones, comunes a las 32 monedas): sep ∈ {0,5; 1; 1,5; 2} % × N ∈ {5; 10} × W ∈ {15; 30} días.
  Se elige UNA por el resultado neto de la cartera SOLO en entrenamiento (< 2024-10-02).

CONTROL AL AZAR (20 sorteos, semillas 100–119): la misma combinación con el calendario de reinicios desplazado un
  desfase al azar (0..W días, en horas) por moneda y tramo. Ojo: un grid no elige momentos de entrada, así que este
  control solo mide si el calendario importa; se cuenta «gana al control» comparando el neto de la cartera del tramo.

LISTÓN: el de siempre (motor.py): positiva en validación y test, ≥ 16/20 frente al control en los dos, ≥ 70 % de las
  15 vecinas positivas en test y positiva en ≥ la mitad de los años de entrenamiento.

    python scripts/auditoria/bateria/grid_bot.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import random
import subprocess
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor as M  # noqa: E402

FEE = 0.0005
FUND_H = 0.0001 / 8
SEPS = [0.005, 0.010, 0.015, 0.020]
NIVELES = [5, 10]
VENTANAS = [15, 30]
COMBOS = [(s, n, w) for s in SEPS for n in NIVELES for w in VENTANAS]
CORTES = [M.VAL_INI, M.TEST_INI]
SEMILLAS = list(range(100, 120))
N_BOLSAS = 32
EPS = 1e-9


def etiqueta(c):
    s, n, w = c
    return f"sep {s * 100:.1f}% · {n} niveles · reinicio {w} d"


# ═══════════════════════ Simulación de una ventana ═══════════════════════

def ventana(o, h, l, c, cs, i0, i1, sep, n):
    """Barras [i0, i1). Devuelve (eventos, max_inventario). cs = suma acumulada de cierres (para el funding).
    Evento: (tipo, dir, i_ent, i_sal, px_ent, px_sal, qty, bruto, com, fund)."""
    p0 = o[i0]
    q = 1.0 / n                       # nominal de cada orden, en fracción de la bolsa
    abierto = [False] * (2 * n)       # hueco g ∈ [−n, n−1] -> índice g + n
    pent = [0.0] * (2 * n)
    ient = [0] * (2 * n)
    ev = []
    inv = 0
    inv_max = 0
    lv = lambda m: p0 * (1.0 + m * sep)

    def cerrar(gi, i, px, tipo):
        g = gi - n
        d = 1 if g <= -1 else -1
        e = pent[gi]
        qty = q / e
        bruto = d * qty * (px - e)
        com = FEE * qty * (e + px)
        fund = FUND_H * qty * (cs[i] - cs[ient[gi]])
        ev.append((tipo, d, ient[gi], i, e, px, q, bruto, com, fund))
        abierto[gi] = False

    def subir(a, b, i):
        nonlocal inv, inv_max
        m0 = math.floor((a / p0 - 1.0) / sep + EPS) + 1
        m1 = math.floor((b / p0 - 1.0) / sep + EPS)
        for m in range(max(m0, -n), min(m1, n) + 1):
            g = m - 1
            if -n <= g <= -1 and abierto[g + n]:
                cerrar(g + n, i, lv(m), "ciclo")
                inv -= 1
            elif 0 <= g <= n - 1 and not abierto[g + n]:
                abierto[g + n], pent[g + n], ient[g + n] = True, lv(m), i
                inv += 1
                inv_max = max(inv_max, inv)

    def bajar(a, b, i):
        nonlocal inv, inv_max
        m1 = math.ceil((a / p0 - 1.0) / sep - EPS) - 1
        m0 = math.ceil((b / p0 - 1.0) / sep - EPS)
        for m in range(min(m1, n), max(m0, -n) - 1, -1):
            g = m
            if -n <= g <= -1 and not abierto[g + n]:
                abierto[g + n], pent[g + n], ient[g + n] = True, lv(m), i
                inv += 1
                inv_max = max(inv_max, inv)
            elif 0 <= g <= n - 1 and abierto[g + n]:
                cerrar(g + n, i, lv(m), "ciclo")
                inv -= 1

    prev = o[i0]
    for i in range(i0, i1):
        pts = (o[i], l[i], h[i], c[i]) if c[i] >= o[i] else (o[i], h[i], l[i], c[i])
        a = prev
        for b in pts:
            if b > a:
                subir(a, b, i)
            elif b < a:
                bajar(a, b, i)
            a = b
        prev = c[i]
    last = i1 - 1
    for gi in range(2 * n):
        if abierto[gi]:
            cerrar(gi, last, c[last], "cierre_forzado")
    return ev, inv_max


def calendario(dt, w, desfases):
    """Índices de inicio de ventana. Segmentos separados por los cortes de tramo; en cada segmento la primera
    ventana empieza en el inicio del segmento y los reinicios siguen cada W días desde inicio + desfase."""
    t = dt.to_numpy()
    lims = [t[0]] + [np.datetime64(x) for x in CORTES if t[0] < np.datetime64(x) <= t[-1]] + [t[-1] + np.timedelta64(1, "h")]
    inicios = []
    for k in range(len(lims) - 1):
        a, b = lims[k], lims[k + 1]
        marcas = [a]
        x = a + np.timedelta64(int(desfases[k]), "h") if desfases[k] else a + np.timedelta64(w * 24, "h")
        while x < b:
            marcas.append(x)
            x = x + np.timedelta64(w * 24, "h")
        inicios += [int(np.searchsorted(t, m)) for m in marcas]
    inicios.append(len(t))
    return sorted(set(inicios))


COLS = ["moneda", "tramo", "ventana", "tipo", "dir", "t_ent", "t_sal", "pe", "px", "q", "bruto", "com", "fund", "r_unidad"]
TRAMOS = ("train", "val", "test")


def simular_moneda(args):
    """Devuelve (sym, matriz de eventos [n x len(COLS)] en float64, lista de ventanas)."""
    k_sym, sym, combo, desfases, con_ventanas = args
    sep, n, w = combo
    d = M.Datos.de("1H").df[sym]
    o, h, l, c = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    cs = np.concatenate([[0.0], np.cumsum(c)])   # hueco abierto en ie y cerrado en ix: cierres ie..ix-1 = cs[ix]-cs[ie]
    dt = d["dt"]
    tns = dt.to_numpy().astype("datetime64[ns]").astype(np.int64).astype(np.float64)
    idx = calendario(dt, w, desfases)
    filas, ventanas = [], []
    for k in range(len(idx) - 1):
        i0, i1 = idx[k], idx[k + 1]
        if i1 - i0 < 2:
            continue
        ev, inv_max = ventana(o, h, l, c, cs, i0, i1, sep, n)
        tr = TRAMOS.index(M.tramo(dt.iloc[i0]))
        for (tipo, dd, ie, ix, pe, px, qq, bruto, com, fund) in ev:
            filas.append((k_sym, tr, k, 0 if tipo == "ciclo" else 1, dd, tns[ie], tns[ix], pe, px, qq, bruto, com, fund, sep * qq))
        if con_ventanas:
            ventanas.append(dict(moneda=sym, tramo=TRAMOS[tr], ventana=k, inicio_utc=str(dt.iloc[i0]), fin_utc=str(dt.iloc[i1 - 1]),
                                 p0=o[i0], cierre=c[i1 - 1], cambio_pct=round((c[i1 - 1] / o[i0] - 1) * 100, 3),
                                 ciclos=sum(1 for e in ev if e[0] == "ciclo"), forzados=sum(1 for e in ev if e[0] != "ciclo"),
                                 inventario_max_ordenes=inv_max,
                                 neto_bolsa_pct=round(sum(e[7] - e[8] - e[9] for e in ev) * 100, 4)))
    return sym, np.array(filas, dtype=np.float64).reshape(-1, len(COLS)), ventanas


def correr(combo, desfases_por_moneda, pool, con_ventanas=False):
    syms = sorted(M.Datos.de("1H").df)
    res = pool.map(simular_moneda, [(k, s, combo, desfases_por_moneda.get(s, (0, 0, 0)), con_ventanas) for k, s in enumerate(syms)])
    ev = np.concatenate([r[1] for r in res])
    ev = ev[np.lexsort((ev[:, 0], ev[:, 6]))]      # por hora de salida y moneda
    ve = [v for r in res for v in r[2]]
    return ev, ve


# ═══════════════════════ Métricas ═══════════════════════

C = {k: i for i, k in enumerate(COLS)}


def resumen(ev, tr=None):
    x = ev if tr is None else ev[ev[:, C["tramo"]] == TRAMOS.index(tr)]
    if len(x) == 0:
        return dict(n=0, neto_cartera_pct=0.0)
    bruto, com, fund = x[:, C["bruto"]], x[:, C["com"]], x[:, C["fund"]]
    neto = bruto - com - fund
    r = neto / x[:, C["r_unidad"]]
    cart = neto / N_BOLSAS * 100
    cum = np.cumsum(cart)
    dd = float((np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:] - cum).max())
    st = mx = 0
    for v in neto <= 0:
        st = st + 1 if v else 0
        mx = max(mx, st)
    g, p = neto[neto > 0].sum(), -neto[neto <= 0].sum()
    cic = x[:, C["tipo"]] == 0
    comc = float(com.sum()) / N_BOLSAS * 100
    ts = lambda v: str(pd.Timestamp(int(v)))
    return dict(
        n=int(len(x)), ciclos=int(cic.sum()), cierres_forzados=int((~cic).sum()),
        neto_cartera_pct=round(float(cart.sum()), 4),
        neto_r=round(float(r.sum()), 2), r_op=round(float(r.mean()), 4),
        neto_op_bolsa_pct=round(float(neto.mean()) * 100, 5),
        pf=round(float(g / p), 3) if p > 0 else None, wr=round(float((neto > 0).mean()) * 100, 1),
        dd_cartera_pct=round(dd, 4), racha=int(mx),
        bruto_cartera_pct=round(float(bruto.sum()) / N_BOLSAS * 100, 4), comisiones_cartera_pct=round(comc, 4),
        funding_cartera_pct=round(float(fund.sum()) / N_BOLSAS * 100, 4),
        neto_con_maker_0015_pct=round(float(cart.sum()) + comc * (1 - 0.00015 / FEE), 4),
        ciclo_medio_bolsa_pct=round(float(neto[cic].mean()) * 100, 5) if cic.any() else None,
        ciclo_medio_r=round(float(r[cic].mean()), 4) if cic.any() else None,
        forzado_medio_bolsa_pct=round(float(neto[~cic].mean()) * 100, 5) if (~cic).any() else None,
        forzado_medio_r=round(float(r[~cic].mean()), 4) if (~cic).any() else None,
        forzados_negativos_pct=round(float((neto[~cic] <= 0).mean()) * 100, 1) if (~cic).any() else None,
        primera_salida=ts(x[0, C["t_sal"]]), ultima_salida=ts(x[-1, C["t_sal"]]))


def main():
    datos = M.Datos.de("1H")
    syms = sorted(datos.df)
    print(f"{len(syms)} monedas; última vela {max(d['dt'].iloc[-1] for d in datos.df.values())}", flush=True)
    rej = {}
    with Pool(8) as pool:
        for combo in COMBOS:
            ev, _ = correr(combo, {}, pool)
            rej[combo] = {tr: resumen(ev, tr) for tr in TRAMOS}
            t = rej[combo]
            print(f"  {etiqueta(combo):<38} train {t['train']['neto_cartera_pct']:+9.2f}% | val {t['val']['neto_cartera_pct']:+8.2f}% | "
                  f"test {t['test']['neto_cartera_pct']:+8.2f}%  (n train {t['train']['n']}, test {t['test']['n']})", flush=True)
            del ev
        orden = sorted(COMBOS, key=lambda k: rej[k]["train"]["neto_cartera_pct"], reverse=True)
        eleg = orden[0]
        sep, n, w = eleg
        ev, ve = correr(eleg, {}, pool, con_ventanas=True)
        azar = []
        for s in SEMILLAS:
            rng = random.Random(s)
            desf = {sym: tuple(rng.randint(1, w * 24 - 1) for _ in range(3)) for sym in syms}
            z, _ = correr(eleg, desf, pool)
            azar.append({tr: resumen(z, tr)["neto_cartera_pct"] for tr in TRAMOS})
            del z
            print(f"   control semilla {s}: " + " | ".join(f"{tr} {azar[-1][tr]:+.2f}%" for tr in TRAMOS), flush=True)

    out = {"estrategia": "Grid bot neutral 1H", "elegido": etiqueta(eleg), "marco": "1H",
           "params": {"separacion": sep, "niveles_por_lado": n, "reinicio_dias": w},
           "unidad_principal": "% del capital total de la cartera (32 bolsas iguales; cada orden = 1/N de la bolsa de su moneda)",
           "unidad_r": "R = separación × tamaño de una orden (beneficio bruto de un ciclo, como en agosto)",
           "costes": "comisión 0,05 % por lado; funding 0,01 %/8 h en contra sobre el inventario abierto", "tramos": {}}
    for tr in TRAMOS:
        x = resumen(ev, tr)
        zs = [a[tr] for a in azar]
        x["control_neto_cartera_pct"] = [round(z, 4) for z in zs]
        x["control_semillas"] = SEMILLAS
        x["control_media_pct"] = round(float(np.mean(zs)), 4)
        x["gana_al_control"] = int(sum(x["neto_cartera_pct"] > z for z in zs))
        out["tramos"][tr] = x
    otros = [k for k in COMBOS if k != eleg]
    pos = float(np.mean([rej[k]["test"]["neto_cartera_pct"] > 0 for k in otros])) * 100
    out["vecinos_test_positivos_pct"] = round(pos, 1)
    out["vecinos_denominador"] = "15 combinaciones (sin la elegida)"
    trm = ev[:, C["tramo"]] == 0
    netos = ev[trm, C["bruto"]] - ev[trm, C["com"]] - ev[trm, C["fund"]]
    anios = pd.Series(netos, index=pd.to_datetime(ev[trm, C["t_sal"]].astype(np.int64)).year).groupby(level=0).sum()
    out["anios_train_positivos"] = f"{int((anios > 0).sum())}/{len(anios)}"
    out["anios_train_neto_cartera_pct"] = {int(k): round(float(v) / N_BOLSAS * 100, 3) for k, v in anios.items()}
    v, t = out["tramos"]["val"], out["tramos"]["test"]
    out["aprobada"] = bool(v["neto_cartera_pct"] > 0 and t["neto_cartera_pct"] > 0 and v["gana_al_control"] >= 16
                           and t["gana_al_control"] >= 16 and pos >= 70 and (anios > 0).mean() >= 0.5)
    out["rejilla"] = {etiqueta(k): rej[k] for k in COMBOS}
    out["rejilla_orden_train"] = [etiqueta(k) for k in orden]
    out["por_moneda"] = {s: {tr: resumen(ev[ev[:, C["moneda"]] == k], tr) for tr in ("train", "test")} for k, s in enumerate(syms)}
    vt = [x for x in ve if x["tramo"] == "test"]
    out["ejemplos_test"] = {"peor_ventana": min(vt, key=lambda x: x["neto_bolsa_pct"]),
                            "mejor_ventana": max(vt, key=lambda x: x["neto_bolsa_pct"]),
                            "ventana_con_mas_ciclos": max(vt, key=lambda x: x["ciclos"])}
    out["ventanas_test_resumen"] = dict(n=len(vt), positivas=sum(x["neto_bolsa_pct"] > 0 for x in vt))
    out["datos"] = {"velas": "Binance 1H (scratch/data_1h), UTC", "ultima_vela_utc": str(max(d["dt"].iloc[-1] for d in datos.df.values())),
                    "ventana_por_moneda": {s: [str(datos.df[s]["dt"].iloc[0]), str(datos.df[s]["dt"].iloc[-1])] for s in syms},
                    "sha256_velas": {s: hashlib.sha256((M.ROOT / "scratch" / "data_1h" / f"{s}_1h.csv").read_bytes()).hexdigest()
                                     for s in syms if (M.ROOT / "scratch" / "data_1h" / f"{s}_1h.csv").exists()}}
    try:
        out["commit"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=M.ROOT, text=True).strip()
    except Exception:
        out["commit"] = None
    out["script_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()

    dst = M.ROOT / "analisis" / "bateria_2026_10"
    (dst / "grid_bot_1h.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    neto = ev[:, C["bruto"]] - ev[:, C["com"]] - ev[:, C["fund"]]
    df = pd.DataFrame({
        "moneda": [syms[int(k)] for k in ev[:, C["moneda"]]], "tramo": [TRAMOS[int(k)] for k in ev[:, C["tramo"]]],
        "ventana": ev[:, C["ventana"]].astype(int), "tipo": np.where(ev[:, C["tipo"]] == 0, "ciclo", "cierre_forzado"),
        "dir": np.where(ev[:, C["dir"]] == 1, "largo", "corto"),
        "entrada_utc": pd.to_datetime(ev[:, C["t_ent"]].astype(np.int64)), "salida_utc": pd.to_datetime(ev[:, C["t_sal"]].astype(np.int64)),
        "precio_entrada": ev[:, C["pe"]], "precio_salida": ev[:, C["px"]], "nominal_frac_bolsa": ev[:, C["q"]],
        "bruto_frac_bolsa": ev[:, C["bruto"]], "comision_frac_bolsa": ev[:, C["com"]], "funding_frac_bolsa": ev[:, C["fund"]],
        "neto_frac_bolsa": neto, "neto_r": neto / ev[:, C["r_unidad"]], "neto_cartera_pct": neto / N_BOLSAS * 100})
    df["acum_cartera_pct"] = df["neto_cartera_pct"].cumsum()
    df.to_csv(dst / "grid_bot_1h_operaciones.csv", index=False, float_format="%.10g")
    pd.DataFrame(ve).to_csv(dst / "grid_bot_1h_ventanas.csv", index=False)
    print(f"\nElegida en entrenamiento: {etiqueta(eleg)}")
    for tr in TRAMOS:
        x = out["tramos"][tr]
        print(f"  {tr:<5} n={x['n']} (ciclos {x['ciclos']}, forzados {x['cierres_forzados']}) neto {x['neto_cartera_pct']:+.2f}% "
              f"({x['neto_r']:+.1f} R, {x['r_op']:+.3f} R/op) PF {x['pf']} acierto {x['wr']}% DD {x['dd_cartera_pct']:.2f}% | "
              f"bruto {x['bruto_cartera_pct']:+.2f}% com {x['comisiones_cartera_pct']:.2f}% fund {x['funding_cartera_pct']:.2f}% | "
              f"control {x['control_media_pct']:+.2f}% gana {x['gana_al_control']}/20")
    print(f"  vecinas positivas en test: {pos:.0f} % | años train positivos {out['anios_train_positivos']} => "
          f"{'APROBADA' if out['aprobada'] else 'NO APROBADA'}")


if __name__ == "__main__":
    main()
