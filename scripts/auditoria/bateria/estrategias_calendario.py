#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Estrategias de calendario de la bateria (5, 14, 15 y 16 de estrategias/BATERIA_PENDIENTES_2026_10.md).

Todas son "estar comprado en una ventana de tiempo fija". Se miden en % sobre BTC y sobre la cesta
equiponderada de las 32 monedas, con costes (0,05 % por lado y funding 0,01 %/8 h). Control: 500
ventanas de la misma duracion con inicio al azar dentro del mismo año -> percentil. La variante se elige
SOLO con entrenamiento (< 2024-10-02). Liston: media positiva en val y test, percentil >= 90 en los
dos y >= 70 % de las demas variantes positivas en test.
"""
from __future__ import annotations

import calendar
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motor as M  # noqa: E402

FEE, FUNDING_H = 0.0005, 0.0001 / 8
SORTEOS = 500

# Reuniones programadas de la Fed (federalreserve.gov, consultado el 5-oct-2026). Dia del comunicado.
FOMC = ["2020-01-29", "2020-04-29", "2020-06-10", "2020-07-29", "2020-09-16", "2020-11-05", "2020-12-16",
        "2021-01-27", "2021-03-17", "2021-04-28", "2021-06-16", "2021-07-28", "2021-09-22", "2021-11-03", "2021-12-15",
        "2022-01-26", "2022-03-16", "2022-05-04", "2022-06-15", "2022-07-27", "2022-09-21", "2022-11-02", "2022-12-14",
        "2023-02-01", "2023-03-22", "2023-05-03", "2023-06-14", "2023-07-26", "2023-09-20", "2023-11-01", "2023-12-13",
        "2024-01-31", "2024-03-20", "2024-05-01", "2024-06-12", "2024-07-31", "2024-09-18", "2024-11-07", "2024-12-18",
        "2025-01-29", "2025-03-19", "2025-05-07", "2025-06-18", "2025-07-30", "2025-09-17", "2025-10-29", "2025-12-10",
        "2026-01-28", "2026-03-18", "2026-04-29", "2026-06-17", "2026-07-29", "2026-09-16"]


def horario_verano_eeuu(d: date) -> bool:
    """Segundo domingo de marzo -> primer domingo de noviembre."""
    m = date(d.year, 3, 8 + (6 - date(d.year, 3, 8).weekday()) % 7)
    n = date(d.year, 11, 1 + (6 - date(d.year, 11, 1).weekday()) % 7)
    return m <= d < n


def pascua(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    mes = (h + l_ - 7 * m + 114) // 31
    dia = ((h + l_ - 7 * m + 114) % 31) + 1
    return date(y, mes, dia)


def festivos_nyse(y):
    def n_esimo(mes, dia_sem, n):
        d = date(y, mes, 1)
        d += timedelta(days=(dia_sem - d.weekday()) % 7)
        return d + timedelta(weeks=n - 1)

    def ultimo(mes, dia_sem):
        d = date(y, mes, calendar.monthrange(y, mes)[1])
        return d - timedelta(days=(d.weekday() - dia_sem) % 7)

    def obs(d):
        return d - timedelta(days=1) if d.weekday() == 5 else (d + timedelta(days=1) if d.weekday() == 6 else d)
    f = [obs(date(y, 1, 1)), n_esimo(1, 0, 3), n_esimo(2, 0, 3), pascua(y) - timedelta(days=2), ultimo(5, 0),
         obs(date(y, 7, 4)), n_esimo(9, 0, 1), n_esimo(11, 3, 4), obs(date(y, 12, 25))]
    if y >= 2022:
        f.append(obs(date(y, 6, 19)))
    return sorted(f)


# ═══════════════════════ Series de precio ═══════════════════════

def series(marco):
    datos = M.Datos.de(marco)
    px = pd.DataFrame({s: d.set_index("dt")["close"] for s, d in datos.df.items()}).sort_index()
    ret = px.pct_change()
    cesta = (1 + ret.mean(axis=1, skipna=True).fillna(0)).cumprod()
    return {"BTC": px["BTC"].dropna(), "CESTA": cesta}, px


def ret_ventana(serie, t0, t1):
    """Rentabilidad de comprar en t0 y vender en t1 (ultimo dato <= t), con costes."""
    a = serie.loc[:t0]
    b = serie.loc[:t1]
    if a.empty or b.empty or b.index[-1] <= a.index[-1]:
        return None
    horas = (b.index[-1] - a.index[-1]).total_seconds() / 3600
    return b.iloc[-1] / a.iloc[-1] - 1 - 2 * FEE - horas * FUNDING_H


def evaluar_ventanas(serie, ventanas, lado=None):
    """ventanas: [(t0, t1, signo)]. Devuelve dict por tramo con media, percentil frente al azar, etc."""
    rng = np.random.default_rng(9)
    out = {}
    for tr in ("train", "val", "test"):
        sub = [(a, b, sg) for a, b, sg in ventanas if M.tramo(pd.Timestamp(a)) == tr]
        r = [sg * ret_ventana(serie, a, b) - (0 if sg > 0 else 0) for a, b, sg in sub if ret_ventana(serie, a, b) is not None]
        r = np.array([x for x in r if x is not None])
        if len(r) == 0:
            out[tr] = dict(n=0, media_pct=None)
            continue
        # control: misma duracion y mismo signo, inicio al azar en el mismo año
        idx = serie.index
        medias = []
        for _ in range(SORTEOS):
            vals = []
            for a, b, sg in sub:
                dur = pd.Timestamp(b) - pd.Timestamp(a)
                y = pd.Timestamp(a).year
                cand = idx[(idx.year == y) & (idx + dur <= idx[-1])]
                if len(cand) == 0:
                    continue
                t0 = cand[rng.integers(len(cand))]
                x = ret_ventana(serie, t0, t0 + dur)
                if x is not None:
                    vals.append(sg * x)
            medias.append(np.mean(vals) if vals else np.nan)
        medias = np.array(medias)
        out[tr] = dict(n=int(len(r)), media_pct=round(float(r.mean()) * 100, 3), total_pct=round(float(r.sum()) * 100, 1),
                       ganadoras=round(float((r > 0).mean()) * 100, 1), azar_media_pct=round(float(np.nanmean(medias)) * 100, 3),
                       percentil=round(float(np.nanmean(medias < r.mean())) * 100, 1))
    return out


# ═══════════════════════ Ventanas de cada estrategia ═══════════════════════

def v_tom(D):
    out = []
    for y in range(2018, 2027):
        for m in range(1, 13):
            ult = calendar.monthrange(y, m)[1]
            t0 = pd.Timestamp(date(y, m, ult - 1))                  # cierre del penultimo dia
            ny, nm = (y, m + 1) if m < 12 else (y + 1, 1)
            t1 = pd.Timestamp(date(ny, nm, D))                       # cierre del dia D del mes siguiente
            out.append((t0, t1, 1))
    return out


def v_fomc(horas_antes):
    out = []
    for f in FOMC:
        d = date.fromisoformat(f)
        hora = 18 if horario_verano_eeuu(d) else 19
        t1 = pd.Timestamp(datetime(d.year, d.month, d.day, hora))
        out.append((t1 - pd.Timedelta(hours=horas_antes), t1, 1))
    return out


def v_opex(con_corto):
    out = []
    for y in range(2019, 2027):
        for m in range(1, 13):
            d = date(y, m, calendar.monthrange(y, m)[1])
            d -= timedelta(days=(d.weekday() - 4) % 7)               # ultimo viernes
            lunes = d - timedelta(days=4)
            out.append((pd.Timestamp(lunes), pd.Timestamp(datetime(d.year, d.month, d.day, 8)), 1))
            if con_corto:
                out.append((pd.Timestamp(datetime(d.year, d.month, d.day, 8)), pd.Timestamp(d + timedelta(days=7)), -1))
    return out


def v_festivo(dias_antes):
    out = []
    for y in range(2018, 2027):
        for f in festivos_nyse(y):
            t1 = pd.Timestamp(f - timedelta(days=1))                 # cierre del dia anterior al festivo
            out.append((t1 - pd.Timedelta(days=dias_antes), t1, 1))
    return out


ESTRATEGIAS = {
    "tom": dict(carpeta="turn_of_month_d1", titulo="Turn of the Month (D1)", marco="1D", gen=v_tom, rejilla={"D=2": 2, "D=3": 3, "D=4": 4},
                desc="Efecto cambio de mes: los flujos de nóminas y fondos al empezar el mes empujan el precio.",
                reglas=["Largo desde el cierre del penúltimo día del mes hasta el cierre del día D del mes siguiente."]),
    "fomc": dict(carpeta="pre_fomc", titulo="Pre-FOMC drift (1H)", marco="1H", gen=v_fomc, rejilla={"24h": 24, "48h": 48},
                 desc="El mercado tiende a subir en las horas previas al comunicado de la Reserva Federal.",
                 reglas=["Largo desde 24 o 48 h antes del comunicado de la Fed (14:00 de Nueva York) hasta el comunicado.",
                         "Calendario oficial de reuniones programadas (federalreserve.gov)."]),
    "opex": dict(carpeta="opex_cripto", titulo="Vencimiento de opciones cripto — opex (4H)", marco="4H", gen=v_opex,
                 rejilla={"solo largo": False, "largo + corto": True},
                 desc="Sesgo alcista la semana del vencimiento mensual de opciones de Deribit y debilidad la siguiente.",
                 reglas=["Vencimiento mensual de Deribit: último viernes del mes, 08:00 UTC.", "Largo de lunes a viernes de la semana del vencimiento.",
                         "Variante: corto la semana siguiente."]),
    "festivo": dict(carpeta="pre_festivo", titulo="Efecto pre-festivo (D1)", marco="1D", gen=v_festivo,
                    rejilla={"1 dia": 1, "2 dias": 2},
                    desc="Rendimientos anormalmente altos antes de los festivos de la bolsa de EE. UU.",
                    reglas=["Largo los 1 o 2 días previos a cada festivo de la NYSE (cierre a cierre)."]),
}


def estudiar(k):
    e = ESTRATEGIAS[k]
    ser, _ = series(e["marco"])
    res = {}
    for etiqueta, p in e["rejilla"].items():
        ventanas = e["gen"](p)
        res[etiqueta] = {activo: evaluar_ventanas(s, ventanas) for activo, s in ser.items()}
    # Eleccion en entrenamiento: mejor media en la cesta
    eleg = max(res, key=lambda x: res[x]["CESTA"]["train"].get("media_pct") or -99)
    sel = res[eleg]
    otros = [x for x in res if x != eleg]
    pos = (float(np.mean([(res[x]["CESTA"]["test"].get("media_pct") or -1) > 0 for x in otros])) * 100) if otros else 100.0
    ok = lambda a: all((sel[a][tr].get("media_pct") or -1) > 0 and (sel[a][tr].get("percentil") or 0) >= 90 for tr in ("val", "test"))
    aprobada = ok("CESTA") and ok("BTC") and pos >= 70
    print(f"\n{'=' * 96}\n{e['titulo']}: elegido en entrenamiento {eleg}")
    for a in ("BTC", "CESTA"):
        for tr in ("train", "val", "test"):
            x = sel[a][tr]
            if x.get("n"):
                print(f"   {a:<5} {tr:<5} n={x['n']:>3} media {x['media_pct']:+.3f}% ganadoras {x['ganadoras']}% total {x['total_pct']:+.1f}% | "
                      f"azar {x['azar_media_pct']:+.3f}% -> percentil {x['percentil']}")
    print(f"   otras variantes positivas en test (cesta): {pos:.0f} %  =>  {'APROBADA' if aprobada else 'NO APROBADA'}")
    out = dict(estrategia=e["titulo"], elegido=eleg, marco=e["marco"], resultados=res, otras_positivas_test_pct=pos, aprobada=aprobada)
    escribir(e, out)
    M.guardar_resultado(e["carpeta"], out)
    return out


def escribir(e, out):
    d = M.ROOT / "estrategias" / e["carpeta"]
    d.mkdir(parents=True, exist_ok=True)
    sel = out["resultados"][out["elegido"]]
    estado = "✅ APROBADA (pasa a papel)" if out["aprobada"] else "🔴 DESCARTADA"
    filas = []
    for a in ("BTC", "CESTA"):
        for tr, nombre in (("train", "Entrenamiento"), ("val", "Validación"), ("test", "Test")):
            x = sel[a][tr]
            if x.get("n"):
                filas.append(f"| {a} | {nombre} | {x['n']} | {x['media_pct']:+.3f} % | {x['ganadoras']} % | {x['total_pct']:+.1f} % | "
                             f"{x['azar_media_pct']:+.3f} % | {x['percentil']} |")
    readme = [f"# {e['titulo']}", "", f"> **Veredicto ({pd.Timestamp.now():%d-%m-%Y}): {estado}**", "", e["desc"], "",
              "## Reglas (fijadas antes de probar, `estrategias/BATERIA_PENDIENTES_2026_10.md`)", ""] + [f"- {r}" for r in e["reglas"]] + [
              "", "## Método", "",
              "- Se mide la rentabilidad de cada ventana sobre **BTC** y sobre la **cesta equiponderada** de las 32 monedas de la watchlist, con comisiones (0,05 % por lado) y funding.",
              "- Control: 500 sorteos de ventanas de la misma duración con inicio al azar en el mismo año → percentil.",
              f"- Variante elegida solo con entrenamiento (< 2024-10-02): **{out['elegido']}**.", "",
              "## Resultados", "", "| Activo | Tramo | Ventanas | Media por ventana | Ganadoras | Total | Media al azar | Percentil |",
              "|---|---|---|---|---|---|---|---|"] + filas + [
              "", f"Otras variantes positivas en test (cesta): **{out['otras_positivas_test_pct']:.0f} %**.", "",
              "Listón: media positiva y percentil ≥ 90 en validación y test, en BTC y en la cesta, y ≥ 70 % de las demás variantes positivas.", "",
              "Script: `scripts/auditoria/bateria/estrategias_calendario.py`."]
    (d / "README.md").write_text("\n".join(readme), encoding="utf-8")
    # CSV por activo y tramo (las de calendario no se evaluan moneda a moneda)
    pd.DataFrame([dict(Activo=a, Tramo=tr, **sel[a][tr]) for a in ("BTC", "CESTA") for tr in ("train", "val", "test")]) \
        .to_csv(d / "monedas_validadas_y_descartadas.csv", index=False, encoding="utf-8-sig")
    json.dump(dict(strategy_name=e["titulo"], timeframe=e["marco"], estado=estado, auditoria="bateria_pendientes_2026_10",
                   variante=out["elegido"], resultados=out["resultados"], aprobada=out["aprobada"]),
              open(d / "bot_config.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    c, t = sel["CESTA"], sel["BTC"]
    guion = f"""# 🎬 Guión de Vídeo: {e['titulo']}

## 📌 Ficha técnica
- **Estrategia:** `{e['carpeta']}` · **Marco:** {e['marco']}
- **Universo:** BTC y una cesta de 32 criptomonedas · **Costes:** comisiones + funding
- **Veredicto:** {estado}

## 🎥 Guión (~4 minutos)

### [00:00 - 00:40] El gancho
> *"{e['desc']} ¿Es verdad en cripto? Lo hemos medido en todos los casos desde 2018, con costes, y comparándolo con elegir fechas al azar."*

### [00:40 - 01:40] Las reglas
{chr(10).join(f'> - {r}' for r in e['reglas'])}

### [01:40 - 03:00] Los resultados
> *"En el último año, la cesta de criptomonedas ganó de media un {c['test'].get('media_pct') or 0:+.2f} % por ventana y BTC un {t['test'].get('media_pct') or 0:+.2f} %. Comparado con elegir las mismas fechas al azar, queda en el percentil {c['test'].get('percentil')} (cesta) y {t['test'].get('percentil')} (BTC). Para fiarnos de un efecto de calendario tendría que estar por encima del 90 en los dos últimos años."*

### [03:00 - 04:00] Conclusión
> *"{'El efecto aguanta: lo pasamos a una prueba en papel.' if out['aprobada'] else 'No hay efecto que se pueda aprovechar: lo que se ve a veces es casualidad de calendario.'}"*
"""


if __name__ == "__main__":
    claves = sys.argv[1:] or list(ESTRATEGIAS)
    res = {k: estudiar(k) for k in claves}
    print("\nRESUMEN")
    for k, o in res.items():
        c = o["resultados"][o["elegido"]]["CESTA"]
        print(f"  {k:<8} {o['elegido']:<14} val {c['val'].get('media_pct')}% (p{c['val'].get('percentil')}) | test {c['test'].get('media_pct')}% "
              f"(p{c['test'].get('percentil')}) => {'APROBADA' if o['aprobada'] else 'no'}")
