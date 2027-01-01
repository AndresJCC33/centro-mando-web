"""Historial del motor: cada juego que la página analizó, con lo que decían el mercado, los motores y el final
ANTES de empezar, y lo que pasó. Sirve para evaluar si el motor le gana al mercado.

- foto(g): la foto previa de una tarjeta de juegos_analisis.json.
- actualizar(juegos, ahora, R, res_extra): agrega/actualiza fotos de juegos que no han empezado y califica los terminados.
- resumen(fotos, picks): métricas por deporte (aciertos, error de probabilidad, calibración, hándicap, totales, picks).
- python herramientas/historial_motor.py reconstruir: arma el historial desde el 26-nov con el historial de git
  de datos/juegos_analisis.json (una versión por hora) y los marcadores de ESPN. Necesita git con historia completa.

Archivo: datos/analisis_historial.json = {"generado", "desde", "juegos": [...], "resumen": {...}}
"""
import json
import math
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
from emparejar import unir, DATOS, ESPERA_RES, Resultados  # noqa: E402
from beisbol import DEPS as BEIS  # noqa: E402

HIST = os.path.join(DATOS, "analisis_historial.json")
PICKS = os.path.join(DATOS, "picks_historial.json")
DESDE = "2026-11-26"
CARACAS = timezone(timedelta(hours=-4))


def _ini(x):
    return datetime.fromisoformat(str(x).replace("Z", "+00:00"))


def _empezo(g, ahora):
    if g.get("sin_hora"):  # NBA sin hora exacta: se congela al final del día
        return _ini(str(g["inicio"])[:10] + "T23:59-04:00") <= ahora
    return _ini(g["inicio"]) <= ahora


def _p(fuentes, nombre):
    for f in fuentes or []:
        if f["n"] == nombre or f["n"].startswith(nombre + " ("):   # «Mercado (Pinnacle)» en fútbol
            return [float(x) for x in f["p"]]
    return None


# ---------------------------------------------------------------- foto previa
def _p_mas(hist, linea):
    """P(total > línea) con la distribución del motor [[valor, prob]]; cada tramo se reparte parejo en su ancho."""
    if not hist or linea is None:
        return None
    vs = [v for v, _ in hist]
    ancho = min((b - a for a, b in zip(vs, vs[1:]) if b > a), default=1.0)
    tot = sum(p for _, p in hist) or 1.0
    if ancho <= 1.0:   # enteros (goles, carreras): exacto
        return round(sum(p for v, p in hist if v > linea) / tot, 4)
    s = 0.0
    for v, p in hist:
        a, b = v - ancho / 2, v + ancho / 2
        s += p * (1.0 if a >= linea else 0.0 if b <= linea else (b - linea) / ancho)
    return round(s / tot, 4)


def mercado_totales(doc):
    """{(local, visita): línea de total del mercado} desde datos/mercado.json."""
    out = {}
    for j in (doc or {}).get("juegos", []):
        if j.get("tot") is not None:
            out[(j.get("n_local") or j["local"], j.get("n_visita") or j["visita"])] = j["tot"]
    return out


def total_foto(g, mk):
    """Alta o baja del partido: línea (de la casa o del mercado), lo que esperaba el motor y su probabilidad de Alta."""
    tt = g.get("total") or {}
    linea, fuente = tt.get("linea"), "casa"
    if linea is None and mk:
        linea, fuente = mk.get((g["local"], g["visita"])), "mercado"
    if g.get("tres"):
        hist = g.get("goles")
        ex = g.get("extras") or {}
        esp = round(sum(ex["xg"]), 2) if ex.get("xg") else None
    else:
        hist = tt.get("hist")
        esp = g.get("total_esp")
    if linea is None and esp is None:
        return None
    p = tt.get("over") if (tt.get("linea") is not None and linea == tt.get("linea") and tt.get("over") is not None) else _p_mas(hist, linea)
    return {"linea": linea, "fuente": fuente if linea is not None else None, "esp": esp, "p_alta": p}


def foto(g, t, mk=None):
    fu = g.get("fuentes") or []
    mot = [[f["n"], [float(x) for x in f["p"]]] for f in fu if f["n"] != "FINAL" and not f["n"].startswith("Mercado")]
    s = {"id": g["id"], "deporte": g["deporte"], "liga": g.get("liga"), "inicio": g["inicio"],
         "sin_hora": bool(g.get("sin_hora")), "local": g["local"], "visita": g["visita"], "tres": bool(g.get("tres")),
         "pm": None if g.get("sin_pinnacle") else _p(fu, "Mercado"), "mot": mot, "pf": _p(fu, "FINAL"), "t": t}
    ks = g.get("kalshi") or {}
    if ks.get("p"):   # 19-dic: precio de Kalshi y contratos negociados antes del juego (para medir si anticipa el cierre)
        s["ks"], s["ksv"] = ks["p"], ks.get("vol")
    po = g.get("poly") or {}
    if po.get("p"):   # 21-dic: lo mismo para Polymarket (volumen en dólares)
        s["po"], s["pov"] = po["p"], po.get("vol")
    if (g.get("espn") or {}).get("p"):   # 21-dic: pronóstico de ESPN (BPI/FPI), para medirlo
        s["es"] = g["espn"]["p"]
    if not g.get("tres"):
        if g.get("marcador"):
            s["marc"] = g["marcador"]
            s["tot_esp"] = g.get("total_esp")
            if g.get("fz"):
                s["fz"] = g["fz"]   # 25-dic: fuerza por líneas de cierre (m, t) y lo que decía el motor solo (m0, t0)
        h = g.get("hcp") or {}
        if h.get("linea") is not None:
            s["hcp"] = h["linea"]
            tr = {x["c"]: x["p"] for x in h.get("tramos") or []}
            # local favorito (hcp < 0): cubre si gana por más de la línea; local no favorito: cubre si gana o pierde por menos
            s["p_cubre_l"] = round(tr.get("l", 0) + (tr.get("vc", 0) if h["linea"] > 0 else 0), 4)
            s["p_push"] = tr.get("push", 0)
        tt = g.get("total") or {}
        if tt.get("linea"):
            s["tot_linea"], s["p_over"] = tt["linea"], tt.get("over")
    else:
        ex = g.get("extras") or {}
        if ex.get("xg"):
            s["xg"] = ex["xg"]
    tf = total_foto(g, mk)
    if tf:
        s["tot"] = tf
    m = g.get("mejor")
    if m:
        s["mejor"] = {k: m.get(k) for k in ("apuesta", "casa", "cuota", "p", "ev", "meta", "motor_ok")}
    s["apostar"] = bool(g.get("apostar"))
    return s


# ---------------------------------------------------------------- calificar
def calificar(s, gl, gv, prorroga=False):
    s["res"] = [int(gl), int(gv)]
    s["gano"] = "l" if gl > gv else "v" if gv > gl else "e"
    if prorroga:  # fútbol con tiempo extra o penales: a los 90' fue empate; el total a los 90' no se sabe
        s["gano"], s["prorroga"] = "e", True
    return s


def _ganador(probs, tres):
    """Lado más probable según una lista de probabilidades ([local] o [local, empate, visita])."""
    if not probs:
        return None
    if tres and len(probs) == 3:
        return ["l", "e", "v"][max(range(3), key=lambda i: probs[i])]
    return "l" if probs[0] >= 0.5 else "v"


def _brier(probs, gano, tres):
    if not probs:
        return None
    if tres and len(probs) == 3:
        y = {"l": (1, 0, 0), "e": (0, 1, 0), "v": (0, 0, 1)}[gano]
        return sum((p - q) ** 2 for p, q in zip(probs, y))
    if gano == "e":
        return None
    return (probs[0] - (1.0 if gano == "l" else 0.0)) ** 2 * 2  # misma escala que el de tres resultados (0 = perfecto, 2 = peor)


def _motor(s):
    """Probabilidades promedio de los motores de la tarjeta."""
    ms = [m[1] for m in s.get("mot") or [] if m[1]]
    if not ms:
        return None
    n = len(ms[0])
    ms = [m for m in ms if len(m) == n]
    return [sum(m[i] for m in ms) / len(ms) for i in range(n)]


def actualizar(juegos, ahora, R=None, res_extra=None, ruta=HIST):
    """juegos: tarjetas de juegos_analisis.json. R: emparejar.Resultados. res_extra(s) -> (gl, gv) o None (LVBP)."""
    try:
        doc = json.load(open(ruta, encoding="utf-8"))
        H = {x["id"]: x for x in doc.get("juegos", [])}
    except (OSError, ValueError):
        H = {}
    t = ahora.astimezone(CARACAS).isoformat(timespec="minutes")
    try:
        mk = mercado_totales(json.load(open(os.path.join(DATOS, "mercado.json"), encoding="utf-8")))
    except (OSError, ValueError):
        mk = {}
    for g in juegos:
        if not _empezo(g, ahora):
            if g.get("deporte") in BEIS and not g.get("abr"):   # 21-dic: con lanzador promedio no cuenta en el historial
                H.pop(g["id"], None)
                continue
            if g.get("sin_pinnacle") and (H.get(g["id"]) or {}).get("pm"):
                continue   # 28-dic: Pinnacle cerró el juego antes de empezar; vale más la última foto con su precio
            H[g["id"]] = foto(g, t, mk)
    for g in juegos:      # 26-dic: la foto que se guardó «sin hora» toma la hora real; si no, no se califica hasta la medianoche
        s = H.get(g["id"])
        if s and s.get("sin_hora") and not g.get("sin_hora") and g.get("deporte") in BEIS:
            s.update(inicio=g["inicio"], sin_hora=False)
    calificar_pendientes(H, ahora, R, res_extra)
    quitar_aplazados(H, ahora)
    lista = sorted(H.values(), key=lambda x: x["inicio"], reverse=True)
    return lista


def quitar_aplazados(H, ahora):
    """Fútbol: si un partido cambió de día, la ficha con la fecha vieja nunca tendrá marcador; se queda solo la que se jugó."""
    jug = {}
    for s in H.values():
        if s["deporte"] == "Fútbol" and s.get("res"):
            jug.setdefault((s["local"], s["visita"]), []).append(_ini(s["inicio"]))
    for k, s in list(H.items()):
        if s["deporte"] == "Fútbol" and not s.get("res") and _ini(s["inicio"]) < ahora - timedelta(days=1) \
                and any(timedelta(0) < t - _ini(s["inicio"]) < timedelta(days=10) for t in jug.get((s["local"], s["visita"]), [])):
            del H[k]


def calificar_pendientes(H, ahora, R=None, res_extra=None):
    R = R or Resultados()
    for s in H.values():
        if s.get("res") and ahora < _ini(s["inicio"]) + ESPERA_RES:   # 23-dic: nadie termina en menos de una hora
            for q in ("res", "gano", "prorroga"):
                s.pop(q, None)
            continue
        # LVBP: hasta el 5-dic se calificaba con el marcador de ayer si el de hoy no estaba; se corrige con el del mismo día
        if s.get("res") and s["deporte"] in BEIS and res_extra:
            r = res_extra(s)
            if r is not None and list(r) != list(s["res"]):
                calificar(s, *r)
            continue
        # 15-dic: un calificado que no coincide con el marcador de ESPN enlazado antes del juego se corrige (Islanders 10-3)
        if s.get("res") and s["deporte"] not in ("Fútbol", *BEIS):
            rx = R.buscar_exacto(s["deporte"], s["local"], s["visita"], s["inicio"])
            if rx is not None and list(rx) != list(s["res"]):
                calificar(s, *rx, prorroga=getattr(rx, "prorroga", False))
            continue
        revisar = s.get("res") and s["deporte"] == "Fútbol" and not s.get("prorroga")  # los ya calificados antes de la regla de 90'
        if (s.get("res") and not revisar) or not _empezo(s, ahora):
            continue
        r = None
        if res_extra:
            r = res_extra(s)
        if r is None and s["deporte"] not in BEIS:
            r = R.buscar(s["deporte"], s["local"], s["visita"], s["inicio"])
        if revisar:
            if r is not None and getattr(r, "prorroga", False):
                calificar(s, *r, prorroga=True)
            continue
        if r is not None:
            calificar(s, *r, prorroga=getattr(r, "prorroga", False))


# ---------------------------------------------------------------- resumen
def _bins(xs, tres):
    """Calibración: probabilidad del favorito (final) contra lo que pasó."""
    cortes = [0.33, 0.45, 0.55, 0.65, 0.75, 0.85, 1.01] if tres else [0.5, 0.6, 0.7, 0.8, 0.9, 1.01]
    out = []
    for a, b in zip(cortes, cortes[1:]):
        g = [(p, ok) for p, ok in xs if a <= p < b]
        if g:
            out.append({"de": a, "a": min(b, 1.0), "n": len(g), "p": round(sum(p for p, _ in g) / len(g), 4),
                        "real": round(sum(ok for _, ok in g) / len(g), 4)})
    return out


def _bloque(fotos):
    n = len(fotos)
    out = {"n": n}
    if not n:
        return out
    for nombre, f in (("final", lambda s: s.get("pf")), ("mercado", lambda s: s.get("pm")), ("motor", _motor)):
        ac, br, nb, na = 0, 0.0, 0, 0
        for s in fotos:
            pr = f(s)
            if not pr:
                continue
            g = _ganador(pr, s["tres"])
            if s["gano"] != "e" or s["tres"]:
                na += 1
                ac += g == s["gano"]
            b = _brier(pr, s["gano"], s["tres"])
            if b is not None:
                br += b
                nb += 1
        out[nombre] = {"n": na, "aciertos": round(ac / na, 4) if na else None, "brier": round(br / nb, 4) if nb else None}
    # mismos juegos para comparar motor contra mercado (solo donde hay los dos)
    par = [s for s in fotos if s.get("pm") and _motor(s)]
    if par:
        bm = [b for b in (_brier(_motor(s), s["gano"], s["tres"]) for s in par) if b is not None]
        bk = [b for b in (_brier(s["pm"], s["gano"], s["tres"]) for s in par) if b is not None]
        if bm and bk and len(bm) == len(bk):
            out["motor_vs_mercado"] = {"n": len(bm), "brier_motor": round(sum(bm) / len(bm), 4),
                                       "brier_mercado": round(sum(bk) / len(bk), 4)}
    # margen y total (deportes de dos resultados con línea)
    mm, mk, tm, tk, ats, ou = [], [], [], [], [], []
    for s in fotos:
        if s["tres"] or not s.get("res") or s.get("prorroga"):
            continue
        real_m, real_t = s["res"][0] - s["res"][1], s["res"][0] + s["res"][1]
        if s.get("marc") and s.get("hcp") is not None:
            mm.append(abs((s["marc"][0] - s["marc"][1]) - real_m))
            mk.append(abs(-s["hcp"] - real_m))
            c = real_m + s["hcp"]
            if c != 0 and s.get("p_cubre_l") is not None and abs(s["p_cubre_l"] - 0.5) >= 0.02:
                ats.append((s["p_cubre_l"] > 0.5) == (c > 0))
        if s.get("tot_esp") and s.get("tot_linea"):
            tm.append(abs(s["tot_esp"] - real_t))
            tk.append(abs(s["tot_linea"] - real_t))
            if real_t != s["tot_linea"] and s.get("p_over") is not None and abs(s["p_over"] - 0.5) >= 0.02:
                ou.append((s["p_over"] > 0.5) == (real_t > s["tot_linea"]))
    if mm:
        out["margen"] = {"n": len(mm), "motor": round(sum(mm) / len(mm), 2), "linea": round(sum(mk) / len(mk), 2)}
    if tm:
        out["totales"] = {"n": len(tm), "motor": round(sum(tm) / len(tm), 2), "linea": round(sum(tk) / len(tk), 2)}
    if ats:
        out["hcp_lado"] = {"n": len(ats), "aciertos": round(sum(ats) / len(ats), 4)}
    if ou:
        out["total_lado"] = {"n": len(ou), "aciertos": round(sum(ou) / len(ou), 4)}
    cal = [(max(s["pf"]) if s["tres"] else max(s["pf"][0], 1 - s["pf"][0]), _ganador(s["pf"], s["tres"]) == s["gano"])
           for s in fotos if s.get("pf") and (s["tres"] or s["gano"] != "e")]
    out["calibracion"] = _bins(cal, False) if not any(s["tres"] for s in fotos) else _bins(cal, True)
    return out


def _picks(picks):
    liq = [p for p in picks if p.get("resultado") in ("GANADO", "PERDIDO", "PUSH")]
    out = {"n": len(picks), "liquidados": len(liq), "pendientes": len(picks) - len(liq)}
    if liq:
        u = sum(p.get("unidades") or 0 for p in liq)
        out.update(ganados=sum(p["resultado"] == "GANADO" for p in liq), perdidos=sum(p["resultado"] == "PERDIDO" for p in liq),
                   nulos=sum(p["resultado"] == "PUSH" for p in liq), unidades=round(u, 2), roi=round(u / len(liq), 4),
                   cuota_media=round(sum(p["cuota"] for p in liq) / len(liq), 3),
                   p_media=round(sum(p["p"] for p in liq) / len(liq), 4),
                   esperado=round(sum(p["p"] * p["cuota"] - 1 for p in liq), 2))
    return out


def resumen(fotos, picks):
    cal = [s for s in fotos if s.get("res")]
    deportes = sorted({s["deporte"] for s in cal} | {p["deporte"] for p in picks})
    r = {"todos": {**_bloque(cal), "picks": _picks(picks)}, "deportes": {}}
    # la calibración de «todos» mezcla deportes de 2 y 3 resultados: se deja solo por deporte
    r["todos"].pop("calibracion", None)
    for d in deportes:
        r["deportes"][d] = {**_bloque([s for s in cal if s["deporte"] == d]),
                            "picks": _picks([p for p in picks if p["deporte"] == d])}
    # picks por nivel: confiable (45 %+) y valor probado (25–45 %)
    r["niveles"] = {"Confiable (45 %+)": _picks([p for p in picks if p["p"] >= 0.45]),
                    "Valor probado (25–45 %)": _picks([p for p in picks if p["p"] < 0.45])}
    return r


def _sin_nan(x):
    """NaN → None: un NaN en el JSON rompe la página entera (JSON.parse no lo acepta)."""
    if isinstance(x, float):
        return x if math.isfinite(x) else None
    if isinstance(x, dict):
        return {k: _sin_nan(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_sin_nan(v) for v in x]
    return x


def sin_duplicados(lista):
    """El mismo partido dos veces (fecha de la vitrina contra la de Caracas, o un partido que Pinnacle movió de día y se
    calificó con el resultado del otro): queda una sola foto, la que tiene motor y, si no, la más reciente.
    La LVBP no se toca: allí los mismos equipos juegan series de días seguidos."""
    por = {}
    for s in lista:
        por.setdefault((s["deporte"], s["local"], s["visita"]), []).append(s)
    fuera = set()
    for k, xs in por.items():
        if k[0] in BEIS or len(xs) < 2:
            continue
        xs = sorted(xs, key=lambda s: s["inicio"])
        for a, b in zip(xs, xs[1:]):
            if a["id"] in fuera or abs(_ini(b["inicio"]) - _ini(a["inicio"])) >= timedelta(hours=36):
                continue
            prio = lambda s: (bool(s.get("mot")), s.get("t", ""))  # noqa: E731
            fuera.add((a if prio(a) < prio(b) else b)["id"])
    return [s for s in lista if s["id"] not in fuera]


def escribir(lista, picks, ruta=HIST):
    lista = sin_duplicados([s for s in lista if str(s["inicio"])[:10] >= DESDE])
    doc = {"generado": datetime.now(CARACAS).isoformat(timespec="minutes"), "desde": DESDE,
           "juegos": lista, "resumen": resumen(lista, [p for p in picks if str(p["inicio"])[:10] >= DESDE])}
    with open(ruta, "w", encoding="utf-8") as fh:
        json.dump(_sin_nan(doc), fh, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return doc


# ---------------------------------------------------------------- reconstruir desde git
def reconstruir():
    raiz = os.path.dirname(DATOS)
    log = subprocess.run(["git", "-C", raiz, "log", "--since=2026-11-25", "--format=%H %cI", "--reverse", "--",
                          "datos/juegos_analisis.json"], capture_output=True, text=True, check=True).stdout.split("\n")
    H = {}
    vistos = 0
    for linea in log:
        if not linea.strip():
            continue
        sha, cuando = linea.split()
        try:
            doc = json.loads(subprocess.run(["git", "-C", raiz, "show", f"{sha}:datos/juegos_analisis.json"],
                                            capture_output=True, text=True, check=True).stdout)
        except (subprocess.CalledProcessError, ValueError):
            continue
        vistos += 1
        try:   # el mercado de esa misma versión (si ya existía) para la línea de total
            mk = mercado_totales(json.loads(subprocess.run(["git", "-C", raiz, "show", f"{sha}:datos/mercado.json"],
                                                            capture_output=True, text=True, check=True).stdout))
        except (subprocess.CalledProcessError, ValueError):
            mk = {}
        t = doc.get("generado") or cuando
        tt = _ini(t)
        for g in doc.get("juegos", []):
            if not _empezo(g, tt):
                H[g["id"]] = foto(g, t, mk)
    print(f"versiones leídas: {vistos} | juegos con foto previa: {len(H)}")
    return H


if __name__ == "__main__":
    if sys.argv[1:2] == ["reconstruir"]:
        ahora = datetime.now(timezone.utc)
        H = reconstruir()
        try:
            viejo = {x["id"]: x for x in json.load(open(HIST, encoding="utf-8")).get("juegos", [])}
        except (OSError, ValueError):
            viejo = {}
        for k, v in viejo.items():   # lo que ya estaba guardado manda (es la foto más reciente antes del juego)
            if k not in H or v.get("t", "") > H[k].get("t", ""):
                if k in H and "tot" not in v and H[k].get("tot"):
                    v["tot"] = H[k]["tot"]   # las fotos viejas no tenían la alta/baja del partido
                H[k] = v
            elif v.get("res") and not H[k].get("res"):
                # 15-dic: al reconstruir, un juego ya calificado no pierde su marcador (la vitrina nueva ya no trae
                # los marcadores viejos de la LVBP y 35 juegos quedaron sin calificar)
                calificar(H[k], *v["res"], prorroga=bool(v.get("prorroga")))
        # LVBP: marcadores de la vitrina
        try:
            vt = json.load(open(os.path.join(DATOS, "vitrina.json"), encoding="utf-8"))["tablas"]["previa"]
            rows = [dict(zip(vt["cols"], r)) for r in vt["data"]]
            lv = {(r["local"], r["visitante"], r["fecha"]): r["marcador"] for r in rows if r["deporte"] == "LVBP" and r.get("marcador")}
        except (OSError, ValueError, KeyError):
            lv = {}
        # 15-dic: ligas que ESPN no trae (Suiza sale vacía, Polonia no existe): marcador de football-data
        FD_RESPALDO = {"Suiza · Super League": "SWZ", "Polonia · Ekstraklasa": "POL"}
        fd_cache = {}

        def fd_marcador(s):
            cod = FD_RESPALDO.get(s.get("liga"))
            if not cod:
                return None
            if cod not in fd_cache:
                try:
                    from analisis import _fecha as fd_fecha, filas_fd
                    fd_cache[cod] = [(i, r["HomeTeam"], r["AwayTeam"], fd_fecha(r["Date"]) + "T15:00Z", int(float(r["FTHG"])), int(float(r["FTAG"])))
                                     for i, r in enumerate(filas_fd(cod, [], dias=90))]
                except Exception as e:  # noqa: BLE001
                    print(f"football-data {cod}: {type(e).__name__}: {e}")
                    fd_cache[cod] = []
            filas = fd_cache[cod]
            u = unir(s["local"], s["visita"], s["inicio"], [f[:4] for f in filas], horas=36)
            if not u:
                return None
            f = filas[u[0]]
            return (f[5], f[4]) if u[1] else (f[4], f[5])

        def extra(s):
            if s["deporte"] == "Fútbol":
                return fd_marcador(s)
            if s["deporte"] not in BEIS:
                return None
            # solo el mismo día (series de días seguidos entre los mismos equipos: el de ayer no es este juego)
            # 26-dic: primero el marcador oficial de la liga (cada ~12 min); la vitrina solo cambia cuando corren los motores
            from analisis_juego import _es_segundo, _lvbp_final
            dos, dia = _es_segundo(s["id"]), _ini(s["inicio"]).astimezone(CARACAS).date().isoformat()
            r = _lvbp_final(s["local"], s["visita"], dia, n=int(dos))
            if r or dos:
                return r
            m = lv.get((s["local"], s["visita"], dia))
            if m and "-" in str(m):
                v_, l_ = (int(z) for z in str(m).split("-")[:2])
                return (l_, v_)
            return None
        calificar_pendientes(H, ahora, Resultados(), extra)
        try:
            picks = json.load(open(PICKS, encoding="utf-8"))["picks"]
        except (OSError, ValueError, KeyError):
            picks = []
        doc = escribir(sorted(H.values(), key=lambda x: x["inicio"], reverse=True), picks)
        r = doc["resumen"]["todos"]
        print("calificados:", sum(1 for s in doc["juegos"] if s.get("res")), "de", len(doc["juegos"]),
              "| final:", r.get("final"), "| mercado:", r.get("mercado"), "| motor:", r.get("motor"))
        for d, x in doc["resumen"]["deportes"].items():
            print(" ", d, x.get("n"), "aciertos final/mercado/motor:",
                  [(x.get(k) or {}).get("aciertos") for k in ("final", "mercado", "motor")], "| mvm:", x.get("motor_vs_mercado"),
                  "| margen:", x.get("margen"), "| picks:", x.get("picks"))
