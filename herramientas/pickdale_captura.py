"""Captura en modo prueba para «Pick Dale» (NO cambia la página): cuotas de DraftKings para apuestas por jugador
(líneas alternas «X o más», vía ESPN) junto a nuestra probabilidad calibrada, y calificación con el boxscore.

  python herramientas/pickdale_captura.py capturar   → guarda/actualiza datos_pickdale/props_AAAA-MM-DD.json
  python herramientas/pickdale_captura.py calificar  → califica los juegos terminados
Cada línea guarda el primer precio visto y el último antes del juego (para medir si le ganamos al cierre)."""
import glob
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jugadores_datos as JD  # noqa: E402
import jugadores_modelo as JM  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARPETA = os.path.join(RAIZ, "datos_pickdale")
CARACAS = timezone(timedelta(hours=-4))
CORE = "https://sports.core.api.espn.com/v2/sports"
LIGA = {"basketball/nba": ("basketball", "nba"), "football/nfl": ("football", "nfl"), "hockey/nhl": ("hockey", "nhl"),
        "basketball/mens-college-basketball": ("basketball", "mens-college-basketball"), "football/college-football": ("football", "college-football")}
# tipo de DraftKings (líneas alternas «X o más») → nuestra estadística
TIPOS = [(r"^points \+ assists \+ rebounds milestones$", "pra"), (r"^points milestones$", {"NHL": "hpts", "*": "pts"}),
         (r"^rebounds milestones$", "reb"), (r"^assists milestones$", "ast"), (r"^3-point field goals milestones$", "tpm"),
         (r"^passing yards milestones$", "pass_yds"), (r"^rushing yards milestones$", "rush_yds"), (r"^receiving yards milestones$", "rec_yds"),
         (r"^receptions milestones$", "rec"), (r"^passing touchdowns milestones$", "pass_td"), (r"^shots on goal milestones$", "sog"),
         (r"^saves milestones$", "sv")]


def _k(nombre, dep):
    n = nombre.lower().strip()
    for pat, k in TIPOS:
        if re.match(pat, n):
            return k.get(dep, k.get("*")) if isinstance(k, dict) else k
    return None


# mercado «Total X» (más/menos) del juego completo: sirve de ancla para saber qué serie «X o más» es la buena
TOTALES = {"total points": "pts", "total rebounds": "reb", "total assists": "ast", "total 3-point field goals": "tpm",
           "total points, rebounds, and assists": "pra"}


def _anclas(items, dep):
    """{(pid, k): (línea, [cuotas])} del mercado más/menos del juego completo (solo NBA y NCAAB)."""
    out = {}
    if dep not in ("NBA", "NCAAB"):
        return out
    for it in items:
        k = TOTALES.get(it.get("type", {}).get("name", "").lower().strip())
        if not k or not it.get("athlete"):
            continue
        try:
            ln = float((it["odds"].get("total") or {}).get("value"))
            dec = float((it["odds"].get("decimal") or {}).get("value"))
        except (TypeError, ValueError, KeyError):
            continue
        pid = it["athlete"]["$ref"].split("/athletes/")[1].split("?")[0]
        a = out.setdefault((pid, k), (ln, []))
        if a[0] == ln:
            a[1].append(dec)
    return out


def _depurar(mejor, anclas):
    """Quita las cuotas que no pueden ser del juego completo:
    · la cuota de «X o más» tiene que subir con X: si una línea más alta paga menos, la de abajo es de otra serie;
    · si hay mercado más/menos, «L+½ o más» tiene que parecerse a esas cuotas (±25 %); si no, se descarta todo ese jugador-estadística;
    · en NBA/NCAAB, sin ese más/menos tampoco se usa."""
    grupos = {}
    for clave, v in mejor.items():
        pid, k, linea = clave.split("|")
        grupos.setdefault((pid, k), []).append((float(linea), clave, v))
    out = {}
    for (pid, k), xs in grupos.items():
        xs.sort()
        buenos, minimo = [], float("inf")
        for linea, clave, v in reversed(xs):
            if v[0] < minimo:
                buenos.append((linea, clave, v))
                minimo = v[0]
        a = anclas.get((pid, k))
        if anclas and not a:
            continue   # en NBA/NCAAB sin más/menos del jugador la casa lo ve fuera de lo normal (minutos, lesión): no se usa
        if a:
            ln, cuotas = a
            en = [v for linea, _, v in buenos if linea == ln]
            if en and not any(abs(en[0][0] / c - 1) <= 0.25 for c in cuotas):
                continue
        for _, clave, v in buenos:
            out[clave] = v
    return out


def _ini(x):
    return datetime.fromisoformat(x["inicio"].replace("Z", "+00:00"))


def _leer(dia):
    try:
        return json.load(open(os.path.join(CARPETA, f"props_{dia}.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return {"dia": dia, "juegos": {}}


def _escribir(doc):
    os.makedirs(CARPETA, exist_ok=True)
    with open(os.path.join(CARPETA, f"props_{doc['dia']}.json"), "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))


def capturar(ahora, horas=14):
    jg = json.load(open(os.path.join(RAIZ, "datos", "jugadores.json"), encoding="utf-8"))
    sin_tipo, n_lineas, n_nuestras, n_juegos = set(), 0, 0, 0
    docs = {}
    for x in jg["juegos"]:
        if x.get("ruta") not in LIGA or not (ahora < _ini(x) <= ahora + timedelta(hours=horas)):
            continue
        dep, liga = LIGA[x["ruta"]]
        nuestro = {}
        for lado in ("l", "v"):
            for p in x[lado]["props"]:
                for st in p["stats"]:
                    for ln in st["lineas"]:
                        nuestro[(str(p.get("pid")), st["k"], float(ln["linea"]))] = (p["jugador"], lado, ln["p_mas"], st["media"])
        url = f"{CORE}/{dep}/leagues/{liga}/events/{x['id']}/competitions/{x['id']}/odds/100/propBets?lang=en&region=us&limit=1000"
        try:
            d = JD._j(url)
            for pag in range(2, int(d.get("pageCount") or 1) + 1):   # más de 1000 ítems: vienen en varias páginas
                d["items"] = d.get("items", []) + JD._j(f"{url}&page={pag}").get("items", [])
        except Exception as e:  # noqa: BLE001
            print("sin props", x["id"], type(e).__name__)
            continue
        dia = _ini(x).astimezone(CARACAS).date().isoformat()
        doc = docs.setdefault(dia, _leer(dia))
        g = doc["juegos"].setdefault(x["id"], {"deporte": x["deporte"], "inicio": x["inicio"], "local": x["local"], "visita": x["visita"],
                                               "ruta": x["ruta"], "l": {}})
        n_juegos += 1
        # DraftKings publica con el mismo nombre la serie del juego completo y la de un cuarto o mitad
        # (p. ej. «4+ rebotes» a 1.30 y otra a 13.60). La del juego completo siempre paga menos por el mismo
        # umbral, así que por cada línea se queda la cuota más baja de esta captura.
        mejor = {}
        for it in d.get("items", []):
            if not it.get("athlete") or not it.get("odds"):
                continue
            k = _k(it["type"]["name"], x["deporte"])
            if not k:
                if "milestone" in it["type"]["name"].lower():
                    sin_tipo.add(it["type"]["name"])
                continue
            pid = it["athlete"]["$ref"].split("/athletes/")[1].split("?")[0]
            # el umbral va junto a la cuota en «odds.total» («20+»): «current.target» a veces queda viejo
            try:
                umbral = float(str((it["odds"].get("total") or {}).get("value", "")).rstrip("+"))
                dec = float((it["odds"].get("decimal") or {}).get("value") or 0)
            except (TypeError, ValueError):
                continue
            if umbral is None or dec <= 1:
                continue
            linea = float(umbral) - 0.5   # «20 o más» = más de 19.5
            nos = nuestro.get((pid, k, linea))
            clave = f"{pid}|{k}|{linea}"
            if (it.get("current") or {}).get("target", {}).get("value") not in (None, umbral):
                continue   # el umbral de la cuota y el del mercado no coinciden: dato dudoso
            if clave not in mejor or dec < mejor[clave][0]:
                mejor[clave] = (dec, nos)
        mejor = _depurar(mejor, _anclas(d.get("items", []), x["deporte"]))
        for clave, (dec, nos) in mejor.items():
            fila = g["l"].get(clave)
            reg = [ahora.isoformat(timespec="minutes"), dec, nos[2] if nos else None]
            if fila is None:
                g["l"][clave] = {"jugador": nos[0] if nos else None, "lado": nos[1] if nos else None, "media": nos[3] if nos else None,
                                 "primero": reg, "ultimo": reg}
            else:
                fila["ultimo"] = reg
                if nos and fila.get("jugador") is None:
                    fila.update(jugador=nos[0], lado=nos[1], media=nos[3])
            n_lineas += 1
            n_nuestras += bool(nos)
    for doc in docs.values():
        _escribir(doc)
    print(f"captura: {n_juegos} juegos, {n_lineas} líneas de DraftKings, {n_nuestras} con nuestra probabilidad",
          ("| tipos sin mapear: " + ", ".join(sorted(sin_tipo))) if sin_tipo else "")


def calificar(ahora):
    for f in sorted(glob.glob(os.path.join(CARPETA, "props_*.json")))[-4:]:
        doc = json.load(open(f, encoding="utf-8"))
        cambio = False
        for gid, g in doc["juegos"].items():
            if g.get("res") or _ini(g) > ahora - timedelta(hours=3):
                continue
            try:
                s = JD._j(f"{JD.ESPN}/{g['ruta']}/summary?event={gid}")
            except Exception as e:  # noqa: BLE001
                print("sin caja", gid, type(e).__name__)
                continue
            tipo = ((((s.get("header") or {}).get("competitions") or [{}])[0].get("status") or {}).get("type") or {})
            if not tipo.get("completed"):
                continue
            eq = JD.leer_resumen(s, g["deporte"])
            pl = {str(p[0]): p[4] for t in eq.values() for p in t.get("pl", [])}
            for clave, fila in g["l"].items():
                pid, k, _ = clave.split("|")
                fila["real"] = JM._valor(g["deporte"], pl[pid], k) if pid in pl else None   # no jugó: anulada
            g["res"] = True
            cambio = True
        if cambio:
            with open(f, "w", encoding="utf-8") as fh:
                json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    print("calificación lista")


if __name__ == "__main__":
    ahora = datetime.now(timezone.utc)
    if "capturar" in sys.argv:
        capturar(ahora)
    if "calificar" in sys.argv:
        calificar(ahora)
