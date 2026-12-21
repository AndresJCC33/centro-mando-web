"""Árbitros de la NBA y pronóstico de ESPN (21-dic, todo gratis).

1. Árbitros NBA. La NBA publica cada día (~9 am de Nueva York) los tres árbitros de cada juego en official.nba.com.
   Para cada árbitro se arma su historial de la temporada con los resúmenes de ESPN (árbitros, marcador final y la
   línea de DraftKings que ESPN guarda en «pickcenter»): cuántos juegos, % de juegos que pasaron el total, cuántos
   puntos más o menos que la línea, % que ganó el local y % que cubrió el local. Se guarda un caché
   (datos/arbitros_cache.json) para bajar solo los juegos nuevos.
2. Pronóstico de ESPN («Matchup Predictor»: BPI en NBA y básquet universitario, FPI en fútbol americano): la
   probabilidad de ganar que da el modelo de ESPN para los juegos de hoy y mañana. Otra opinión de modelo, aparte.

Escribe datos/espn_extra.json  {generado, arbitros: {"NBA|local|visita": {...}}, liga_arb: {...}, pronostico: {...}}
Solo contexto: no cambia ningún pick.
"""
import html as H
import json
import os
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(AQUI, "..", "datos")
SALIDA = os.path.join(DATOS, "espn_extra.json")
CACHE = os.path.join(DATOS, "arbitros_cache.json")
CCS = timezone(timedelta(hours=-4))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
ESPN = "https://site.api.espn.com/apis/site/v2/sports"
INICIO_NBA = date(2026, 10, 20)   # arranque de la temporada 2026-27
TOPE = 300                        # segundos máximos para ponerse al día con el caché (sigue en la próxima corrida)
PRONOSTICO = {"NBA": "basketball/nba", "NFL": "football/nfl", "NHL": "hockey/nhl", "NCAAB": "basketball/mens-college-basketball",
              "NCAAF": "football/college-football"}


def get(u, js=True):
    for i in range(3):
        try:
            b = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25).read()
            return json.loads(b) if js else b.decode("utf-8", "replace")
        except Exception:  # noqa: BLE001
            if i == 2:
                raise
            time.sleep(1.5 * (i + 1))
    return None


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _norm(t):
    return re.sub(r"[^a-z0-9 ]", "", str(t or "").lower().replace(".", "")).strip()


# ---------- 1. caché de juegos terminados con sus árbitros ----------
def resumen_final(ev_id):
    s = get(f"{ESPN}/basketball/nba/summary?event={ev_id}")
    refs = [o.get("displayName") for o in (s.get("gameInfo") or {}).get("officials") or [] if o.get("displayName")]
    comp = ((s.get("header") or {}).get("competitions") or [{}])[0]
    pts = {}
    for c in comp.get("competitors") or []:
        pts[c.get("homeAway")] = _num(c.get("score"))
    pc = next((p for p in s.get("pickcenter") or [] if p.get("overUnder") is not None), None)
    return {"refs": refs, "pl": pts.get("home"), "pv": pts.get("away"),
            "ou": _num(pc.get("overUnder")) if pc else None, "sp": _num(pc.get("spread")) if pc else None}


def poner_al_dia(cache, t0):
    hoy = datetime.now(CCS).date()
    hechos = set(cache.setdefault("dias", []))
    juegos = cache.setdefault("juegos", {})
    nuevos = []
    d = INICIO_NBA
    while d < hoy:
        k = d.isoformat()
        if k not in hechos and time.time() - t0 < TOPE:
            try:
                sb = get(f"{ESPN}/basketball/nba/scoreboard?dates={d:%Y%m%d}&limit=100")
                todos = True
                for ev in sb.get("events", []):
                    if ev["status"]["type"]["state"] != "post":
                        todos = False
                        continue
                    if ev["id"] not in juegos:
                        nuevos.append((ev["id"], k))
                if todos:
                    hechos.add(k)
            except Exception as e:  # noqa: BLE001
                print("scoreboard", k, type(e).__name__)
        d += timedelta(days=1)

    def uno(x):
        try:
            return x, resumen_final(x[0])
        except Exception:  # noqa: BLE001
            return x, None

    n = 0
    for i in range(0, len(nuevos), 40):
        if time.time() - t0 > TOPE:
            break
        with ThreadPoolExecutor(8) as ex:
            for (eid, fecha), r in ex.map(uno, nuevos[i:i + 40]):
                if r and r["refs"] and r["pl"] is not None:
                    juegos[eid] = dict(r, f=fecha)
                    n += 1
                elif r is not None:   # terminado sin árbitros publicados: no se reintenta para siempre
                    juegos[eid] = dict(r, f=fecha, sin=True)
    # un día queda «hecho» solo si todos sus juegos quedaron en el caché
    falta = {f for (eid, f) in nuevos if eid not in juegos}
    cache["dias"] = sorted(hechos - falta)
    return n, len(nuevos)


def estad(js):
    """Cifras de un grupo de juegos (con línea de DraftKings)."""
    con = [j for j in js if j.get("ou") is not None]
    tot = [j["pl"] + j["pv"] for j in con]
    over = [t > j["ou"] for t, j in zip(tot, con) if t != j["ou"]]
    cub = [(j["pl"] - j["pv"]) + j["sp"] > 0 for j in con if j.get("sp") is not None and (j["pl"] - j["pv"]) + j["sp"] != 0]
    return {"n": len(js), "n_linea": len(con),
            "over": round(sum(over) / len(over), 3) if over else None,
            "dif": round(sum(t - j["ou"] for t, j in zip(tot, con)) / len(con), 1) if con else None,
            "pts": round(sum(j["pl"] + j["pv"] for j in js) / len(js), 1) if js else None,
            "local_gana": round(sum(j["pl"] > j["pv"] for j in js) / len(js), 3) if js else None,
            "local_cubre": round(sum(cub) / len(cub), 3) if cub else None}


# ---------- 2. asignación de hoy (official.nba.com) ----------
def asignaciones():
    h = get("https://official.nba.com/referee-assignments/", js=False)
    filas = []
    i = h.find("Crew Chief")
    tabla = h[i:] if i >= 0 else h
    tabla = tabla[:tabla.find("</table>")] if "</table>" in tabla else tabla
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", tabla, re.S | re.I):
        tds = [re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", x))).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S | re.I)]
        if len(tds) >= 4 and " @ " in tds[0]:
            vis, loc = [x.strip() for x in tds[0].split(" @ ", 1)]
            crew = []
            for rol, x in zip(("Jefe de cuadrilla", "Árbitro", "Umpire", "Suplente"), tds[1:5]):
                nom = re.sub(r"\s*\(#\d+\)\s*", "", x).strip()
                if nom:
                    crew.append((rol, nom))
            filas.append((vis, loc, crew))
    return filas


def _empareja(nom_ofi, equipos):
    """Nombre de official.nba.com («Philadelphia», «LA Clippers») → displayName de ESPN."""
    n = _norm(nom_ofi)
    for t in equipos:
        loc, corto, largo = _norm(t.get("location")), _norm(t.get("shortDisplayName") or t.get("name")), _norm(t.get("displayName"))
        if n in (loc, largo, corto) or (corto and corto in n.split()) or (corto and n.endswith(corto)):
            if loc in ("los angeles", "la") and corto not in n and n in ("la", "los angeles"):
                continue   # «LA» solo no alcanza: hay dos equipos
            return t.get("displayName")
    return None


def arbitros(cache, liga):
    hoy = datetime.now(CCS).date()
    sb = get(f"{ESPN}/basketball/nba/scoreboard?dates={hoy:%Y%m%d}&limit=100")
    equipos = [c["team"] for ev in sb.get("events", []) for c in ev["competitions"][0]["competitors"]]
    por_ref = {}
    for j in cache["juegos"].values():
        if j.get("sin"):
            continue
        for r in j.get("refs") or []:
            por_ref.setdefault(_norm(r), []).append(j)
    out, sin = {}, []
    for vis, loc, crew in asignaciones():
        L, V = _empareja(loc, equipos), _empareja(vis, equipos)
        if not L or not V:
            sin.append(f"{vis} @ {loc}")
            continue
        filas, juntos = [], []
        for rol, nom in crew:
            js = por_ref.get(_norm(nom), [])
            filas.append(dict(estad(js), nombre=nom, rol=rol))
            if rol != "Suplente":
                juntos += [j for j in js if id(j) not in {id(x) for x in juntos}]
        out[f"NBA|{L}|{V}"] = {"local": L, "visita": V, "cuadrilla": filas, "juntos": estad(juntos)}
    if sin:
        print("árbitros sin unir:", sin)
    return out


# ---------- 3. pronóstico de ESPN ----------
def pronosticos():
    hoy = datetime.now(CCS).date()
    pedir = []
    for dep, path in PRONOSTICO.items():
        for k in (0, 1):
            f = hoy + timedelta(days=k)
            try:
                sb = get(f"{ESPN}/{path}/scoreboard?dates={f:%Y%m%d}&limit=300" + ("&groups=50" if dep == "NCAAB" else ""))
            except Exception as e:  # noqa: BLE001
                print("pronóstico", dep, f, type(e).__name__)
                continue
            for ev in sb.get("events", []):
                if ev["status"]["type"]["state"] != "pre":
                    continue
                cs = ev["competitions"][0]["competitors"]
                loc = next((c["team"]["displayName"] for c in cs if c["homeAway"] == "home"), None)
                vis = next((c["team"]["displayName"] for c in cs if c["homeAway"] == "away"), None)
                pedir.append((dep, path, ev["id"], loc, vis, ev["date"]))

    def uno(x):
        dep, path, eid, loc, vis, ini = x
        try:
            p = get(f"{ESPN}/{path}/summary?event={eid}").get("predictor") or {}
        except Exception:  # noqa: BLE001
            return None
        pl, pv = _num((p.get("homeTeam") or {}).get("gameProjection")), _num((p.get("awayTeam") or {}).get("gameProjection"))
        if pl is None or pv is None or pl + pv <= 0:
            return None
        pe = max(0.0, 100 - pl - pv)   # en fútbol americano y hockey puede quedar un resto (empate): se reparte
        t = pl + pv
        return f"{dep}|{loc}|{vis}", {"local": loc, "visita": vis, "inicio": ini, "p_local": round(pl / t, 4),
                                       "modelo": "FPI" if dep in ("NFL", "NCAAF") else "BPI" if dep in ("NBA", "NCAAB") else "ESPN",
                                       "empate_quitado": round(pe / 100, 3) if pe > 0.5 else 0}

    out = {}
    with ThreadPoolExecutor(8) as ex:
        for r in ex.map(uno, pedir):
            if r:
                out[r[0]] = r[1]
    return out, len(pedir)


def main():
    t0 = time.time()
    try:
        cache = json.load(open(CACHE, encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    doc = {"generado": datetime.now(CCS).isoformat(timespec="minutes"), "fuente": "official.nba.com y ESPN"}
    try:
        n, pend = poner_al_dia(cache, t0)
        with open(CACHE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, separators=(",", ":"))
        validos = [j for j in cache["juegos"].values() if not j.get("sin")]
        doc["liga_arb"] = estad(validos)
        print(f"caché de árbitros: {len(validos)} juegos ({n} nuevos de {pend} pendientes) · liga {doc['liga_arb']}")
        doc["arbitros"] = arbitros(cache, doc["liga_arb"])
        print("árbitros de hoy:", len(doc["arbitros"]), "juegos")
        for k, v in list(doc["arbitros"].items())[:3]:
            print("  ", k, [(c["nombre"], c["n"], c["over"], c["dif"]) for c in v["cuadrilla"]], v["juntos"])
    except Exception as e:  # noqa: BLE001
        print("árbitros:", type(e).__name__, e)
    try:
        doc["pronostico"], pedidos = pronosticos()
        print("pronóstico de ESPN:", len(doc["pronostico"]), "de", pedidos, "juegos")
    except Exception as e:  # noqa: BLE001
        print("pronóstico:", type(e).__name__, e)
    viejo = {}
    try:
        viejo = json.load(open(SALIDA, encoding="utf-8"))
    except (OSError, ValueError):
        pass
    for k in ("arbitros", "liga_arb", "pronostico"):   # si una parte falló, se queda la anterior
        if k not in doc and k in viejo:
            doc[k] = viejo[k]
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    print(f"listo en {time.time() - t0:.0f} s")


if __name__ == "__main__":
    sys.exit(main())
