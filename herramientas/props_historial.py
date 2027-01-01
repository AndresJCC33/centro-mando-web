"""Historial de altas y bajas por jugador (y del partido en fútbol): foto antes del juego y calificación con el boxscore.

Cada corrida de «Jugadores»:
  1. guarda, para cada juego que no ha empezado, las líneas de cada apuesta por jugador con su probabilidad de «Más»
     (se sobrescribe hasta el inicio: queda la última foto previa);
  2. califica los juegos que terminaron con su boxscore (ESPN o statsapi para la LVBP): lo que hizo cada jugador;
     si el jugador no jugó, la línea queda anulada (como en las casas);
  3. rehace el resumen (datos/props_resumen.json) con los últimos DIAS días.

Detalle por día en datos/props/AAAA-MM-DD.json (fecha de Caracas del inicio), para no cargar todo en la página.
"""
import glob
import json
import os
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import jugadores_datos as JD
import jugadores_modelo as JM
from beisbol import DEPS as BEIS  # noqa: E402

DATOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos")
CARPETA = os.path.join(DATOS, "props")
RESUMEN = os.path.join(DATOS, "props_resumen.json")
CARACAS = timezone(timedelta(hours=-4))
DIAS = 30


def _ini(x):
    return datetime.fromisoformat(x["inicio"].replace("Z", "+00:00"))


def _dia(x):
    return _ini(x).astimezone(CARACAS).date().isoformat()


def _leer(dia):
    try:
        return json.load(open(os.path.join(CARPETA, f"{dia}.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return {"dia": dia, "juegos": {}}


def _escribir(doc):
    os.makedirs(CARPETA, exist_ok=True)
    with open(os.path.join(CARPETA, f"{doc['dia']}.json"), "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))


def _lineas(st):
    return [[e["linea"], e["p_mas"]] for e in (st.get("lineas") or [])]


def fotos(doc_j, ahora):
    """Línea central de cada apuesta de los juegos que aún no empiezan."""
    por_dia = defaultdict(list)
    for x in doc_j.get("juegos", []):
        if _ini(x) <= ahora or not x.get("ruta"):
            continue
        filas = []
        for lado in ("l", "v"):
            for p in x[lado]["props"]:
                for st in p["stats"]:
                    if _lineas(st) and p.get("pid"):
                        filas.append([lado, str(p["pid"]), p["jugador"], st["k"], st["media"], _lineas(st), None])
        for e in x.get("equipo") or []:
            if _lineas(e):
                filas.append(["eq", None, e["nombre"], e["k"], e["media"], _lineas(e), None])
        if filas:
            por_dia[_dia(x)].append({k: x[k] for k in ("id", "deporte", "liga", "inicio", "local", "visita", "ruta", "tl", "tv")}
                                    | {"t": ahora.isoformat(timespec="minutes"), "f": filas, "estado": "pendiente"})
    n = 0
    for dia, js in por_dia.items():
        d = _leer(dia)
        for g in js:
            if (d["juegos"].get(g["id"]) or {}).get("estado") in ("final", "anulado"):
                continue
            d["juegos"][g["id"]] = g
            n += 1
        _escribir(d)
    return n


def _caja(g):
    """Boxscore del juego terminado: {tid: {...}} o None si no ha terminado; 'anulado' si se suspendió."""
    if g["ruta"].upper() in BEIS:
        s = JD._j(f"{JD.STATSAPI}/schedule?gamePk={g['id']}")
        est = next((x["status"].get("codedGameState") for d in s.get("dates", []) for x in d.get("games", [])), None)
        if est in ("D", "C"):
            return "anulado"
        if est != "F":
            return None
        return JD._leer_lvbp(JD._j(f"{JD.STATSAPI}/game/{g['id']}/boxscore"))
    s = JD._j(f"{JD.ESPN}/{g['ruta']}/summary?event={g['id']}")
    tipo = ((((s.get("header") or {}).get("competitions") or [{}])[0].get("status") or {}).get("type") or {})
    if tipo.get("name") in ("STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_ABANDONED"):
        return "anulado"
    if not tipo.get("completed"):
        return None
    return JD.leer_resumen(s, g["deporte"])


def calificar(ahora, max_juegos=400):
    pend = []
    for f in sorted(glob.glob(os.path.join(CARPETA, "*.json")))[-4:]:
        d = json.load(open(f, encoding="utf-8"))
        for g in d["juegos"].values():
            if g.get("estado") == "pendiente" and _ini(g) < ahora - timedelta(hours=3):
                pend.append((d["dia"], g["id"]))
    hechos, errores = 0, []
    docs = {}
    for dia, gid in pend[:max_juegos]:
        d = docs.setdefault(dia, _leer(dia))
        g = d["juegos"][gid]
        try:
            eq = _caja(g)
        except Exception as e:  # noqa: BLE001
            errores.append(f"{g['deporte']} {gid}: {type(e).__name__}")
            continue
        if eq == "anulado" or (eq is None and _ini(g) < ahora - timedelta(days=2)):
            g["estado"] = "anulado"
            continue
        if not eq:
            continue
        tids = {"l": str(g["tl"]), "v": str(g["tv"])}
        for fila in g["f"]:
            lado, pid, _, k = fila[0], fila[1], fila[2], fila[3]
            if lado == "eq":
                vs = [JM._f(((eq.get(t) or {}).get("st") or {}).get(JM.EQ.get(k, ""))) for t in tids.values()]
                fila[6] = None if None in vs else sum(vs)
                continue
            jug = next((p for p in (eq.get(tids[lado]) or {}).get("pl", []) if str(p[0]) == pid), None)
            fila[6] = JM._valor(g["deporte"], jug[4], k) if jug else None   # no jugó: anulada
        g["estado"] = "final"
        hechos += 1
    for d in docs.values():
        _escribir(d)
    return hechos, errores


def resumen(ahora):
    """Agregados para la página: por día, deporte, liga, estadística y tramo de probabilidad del lado elegido."""
    lim = (ahora.astimezone(CARACAS).date() - timedelta(days=DIAS)).isoformat()
    agg = defaultdict(lambda: [0, 0, 0.0])
    for f in sorted(glob.glob(os.path.join(CARPETA, "*.json"))):
        dia = os.path.basename(f)[:10]
        if dia < lim:
            os.remove(f)   # más de DIAS días: fuera
            continue
        d = json.load(open(f, encoding="utf-8"))
        for g in d["juegos"].values():
            if g.get("estado") != "final":
                continue
            for lado, _, _, k, _, lineas, real in g["f"]:
                if real is None:
                    continue
                for linea, p_mas in lineas:   # cada línea cuenta: el lado que el modelo veía más probable
                    if real == linea:
                        continue
                    mas = p_mas >= 0.5
                    p = p_mas if mas else 1 - p_mas
                    ok = (real > linea) == mas
                    tramo = min(int(p * 10), 9)   # 5 = 50-60 %, 6 = 60-70 %...
                    a = agg[(dia, g["deporte"], g["liga"], k, tramo, "eq" if lado == "eq" else "j")]
                    a[0] += 1
                    a[1] += ok
                    a[2] += p
    filas = [[*k, v[0], v[1], round(v[2], 3)] for k, v in sorted(agg.items())]
    doc = {"generado": ahora.astimezone(CARACAS).isoformat(timespec="minutes"),
           "cols": ["dia", "deporte", "liga", "k", "tramo", "tipo", "n", "ok", "sum_p"],
           "filas": filas, "dias": sorted({os.path.basename(f)[:10] for f in glob.glob(os.path.join(CARPETA, "*.json"))})}
    with open(RESUMEN, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    return len(filas)


def correr(doc_j, ahora):
    n = fotos(doc_j, ahora)
    h, err = calificar(ahora)
    r = resumen(ahora)
    print(f"historial de props: {n} juegos con foto, {h} calificados, {r} filas de resumen", ("errores: " + "; ".join(err[:5])) if err else "")


if __name__ == "__main__":
    ahora = datetime.now(timezone.utc)
    correr(json.load(open(os.path.join(DATOS, "jugadores.json"), encoding="utf-8")), ahora)
