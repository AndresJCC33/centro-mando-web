"""Posiciones, próximos juegos y récords de los equipos que juegan (23-dic, pedido de Andrés para la pestaña «Forma»).

Todo gratis, de ESPN: tabla oficial de cada liga (posición, casa y visita, últimos 10, racha) y calendario de cada equipo.
El récord contra la línea y de altas/bajas se calcula aquí con las líneas de cierre: NBA (DraftKings, las que ya guarda
arbitros_cache.json por juego) y NFL (nflverse). El que publica ESPN no sirve: no cuadra con los récords de los equipos.

Además (24-dic, Andrés: «quería revisar la tabla de la LVBP y como no hay juego no la puedo ver») datos/tablas.json: las posiciones
completas de todas las ligas, haya juego o no, para la pestaña «Posiciones». La LVBP sale de statsapi.mlb.com.

Escribe datos/tabla.json {generado, juegos: {id: {l, v}}, equipos: {clave: {...}}, tablas: {clave: {nombre, cab, filas}}}
Solo contexto: no cambia ningún pick.
"""
import csv
import io
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beisbol  # noqa: E402
import emparejar  # noqa: E402

DATOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos")
SALIDA = os.path.join(DATOS, "tabla.json")
CCS = timezone(timedelta(hours=-4))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
V2 = "https://site.api.espn.com/apis/v2/sports"
SITIO = "https://site.api.espn.com/apis/site/v2/sports"
NFLVERSE = "https://github.com/nflverse/nflverse-data/releases/download/schedules/games.csv"
RUTA = {"NBA": "basketball/nba", "NFL": "football/nfl", "NHL": "hockey/nhl", "NCAAB": "basketball/mens-college-basketball",
        "NCAAF": "football/college-football"}
NIVEL = {"NBA": 2, "NFL": 3, "NHL": 3}      # conferencias en la NBA, divisiones en NFL y NHL
COPA = {"eng": 4, "esp": 2, "ita": 2, "ger": 2, "fra": 2}     # copas nacionales: cada equipo con la tabla de su liga
N_PROX = 5
CAB = {"NBA": ["G-P", "JD", "U10", "Racha"], "NFL": ["G-P", "Div", "Dif", "Racha"], "NHL": ["PJ", "Récord", "Pts", "U10", "Racha"],
       "NCAAB": ["Conf", "Total", "%", "Racha"], "NCAAF": ["Conf", "Total", "%", "Racha"], "Fútbol": ["PJ", "G-E-P", "DG", "Pts"]}
GRUPO_ES = {"Eastern Conference": "Conferencia Este", "Western Conference": "Conferencia Oeste", "Atlantic Division": "División Atlántico",
            "Metropolitan Division": "División Metropolitana", "Central Division": "División Central", "Pacific Division": "División Pacífico"}
ZONAS = [(r"relegation play|relegation round|relegation group", "Repechaje de descenso", "m"), (r"relegat", "Descenso", "m"), (r"round of 16", "Octavos", "b"),
         (r"knockout|play-?off round", "Repechaje", "r"), (r"eliminat", "Eliminado", "m"), (r"champions league qualif", "Previa de Champions", "r"), (r"champions league", "Champions", "b"),
         (r"europa league", "Europa League", "r"), (r"conference league", "Conference League", "r"), (r"promotion play|promotion quali", "Repechaje de ascenso", "r"),
         (r"promot", "Ascenso", "b"), (r"championship (round|playoff|group)", "Grupo por el título", "b"), (r"libertadores", "Libertadores", "b"), (r"sudamericana", "Sudamericana", "r")]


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


def num(x):
    try:
        return float(str(x).replace("+", ""))
    except (TypeError, ValueError):
        return None


def racha(s):
    """«W3» → «G3», «L1»/«OTL1» → «P1», «D2»/«T2» → «E2»."""
    m = re.match(r"^([A-Z]+)(\d+)$", str(s or "").upper())
    if not m or m.group(2) == "0":
        return ""
    return {"W": "G", "D": "E", "T": "E"}.get(m.group(1), "P") + m.group(2)


def zona(nota):
    d = str((nota or {}).get("description") or "").lower()
    return next(([t, c] for p, t, c in ZONAS if re.search(p, d)), None) if d else None


def hojas(n):
    if (n.get("standings") or {}).get("entries"):
        yield n.get("name") or n.get("abbreviation") or "", n["standings"]["entries"]
    for c in n.get("children") or []:
        yield from hojas(c)


def fila(dep, e):
    """Una fila de la tabla de ESPN con nuestros nombres de campo."""
    s = {str(x.get("type") or x.get("name")).lower(): (x.get("displayValue") if x.get("displayValue") is not None else x.get("summary")) for x in e.get("stats") or []}
    t = e["team"]
    g, p, em, otl = (int(num(s.get(k)) or 0) for k in ("wins", "losses", "ties", "otlosses"))
    corto = lambda k: str(s[k]).split(",")[0] if s.get(k) else None  # noqa: E731
    f = {"id": str(t["id"]), "eq": t.get("displayName"), "corto": t.get("shortDisplayName") or t.get("displayName"), "ab": t.get("abbreviation"),
         "logo": ((t.get("logos") or [{}])[0]).get("href"), "g": g, "p": p, "e": em}
    if dep != "Fútbol" and corto("total") and re.match(r"^\d+-\d+(-\d+)?$", corto("total")):   # universitarios: el total manda
        n = [int(x) for x in corto("total").split("-")]
        g, p = n[0], n[1]
        em, otl = (0, n[2]) if dep == "NHL" and len(n) > 2 else (n[2] if len(n) > 2 else 0, 0)
        f.update(g=g, p=p, e=em)
    f["rec"] = f"{g}-{em}-{p}" if dep == "Fútbol" else f"{g}-{p}-{otl}" if dep == "NHL" else f"{g}-{p}" + (f"-{em}" if em else "")
    f["pj"] = g + p + em + otl
    f["pct"] = round((g + em / 2) / f["pj"], 3) if f["pj"] else None
    f["casa"], f["fuera"] = corto("home") or corto("homerecord"), corto("road") or corto("awayrecord")
    f["u10"], f["racha"] = corto("lasttengames"), racha(s.get("streak"))
    f["conf"], f["div"] = corto("vsconf"), corto("vsdiv")
    f["jd"], f["pts"] = s.get("gamesbehind"), int(num(s.get("points")) or 0)
    f["sem"] = int(num(s.get("playoffseed")) or 0) or None
    pf, pc = num(s.get("pointsfor")), num(s.get("pointsagainst"))
    if pf is not None and pc is not None and f["pj"]:
        f["dif"] = int(pf - pc) if dep == "Fútbol" else round((pf - pc) / f["pj"], 1)
        f["pf"], f["pc"] = round(pf / f["pj"], 1 if dep != "Fútbol" else 2), round(pc / f["pj"], 1 if dep != "Fútbol" else 2)
        f["dift"] = int(pf - pc)
    f["zona"], f["rk"] = zona(e.get("note")), int(num(s.get("rank")) or 0) or None
    f["rw"] = num(s.get("regwins")) or 0
    if dep == "NBA" and f["sem"] and f["pj"]:
        f["zona"] = ["Playoffs", "b"] if f["sem"] <= 6 else ["Play-in", "r"] if f["sem"] <= 10 else None
    if dep == "NFL" and f["sem"]:
        f["zona"] = ["Playoffs", "b"] if f["sem"] <= 7 else None
    return f


def ordenar(dep, fs):
    if dep == "NHL":
        fs.sort(key=lambda f: (-f["pts"], f["pj"], -f["rw"], -(f.get("dift") or 0)))
    elif dep == "NFL":
        fs.sort(key=lambda f: (-(f["pct"] or 0), f["sem"] or 99))
    elif dep == "Fútbol":
        if any(f["rk"] for f in fs):
            fs.sort(key=lambda f: f["rk"] or 99)
        else:
            fs.sort(key=lambda f: (-f["pts"], -(f.get("dif") or 0)))
    else:
        fs.sort(key=lambda f: (f["sem"] or 99, -(f["pct"] or 0)))
    for i, f in enumerate(fs):
        f["pos"] = i + 1
    return fs


def celdas(dep, f):
    pct = "" if f["pct"] is None else f"{f['pct']:.3f}".lstrip("0") if f["pct"] < 1 else "1.000"
    sg = lambda x: "" if x is None else f"{int(x):+d}" if int(x) else "0"  # noqa: E731
    guion = lambda x: x if x not in (None, "") else "–"  # noqa: E731
    return {"NBA": [f["rec"], guion(f["jd"]).replace("-", "–"), guion(f["u10"]), guion(f["racha"])],
            "NFL": [f["rec"], guion(f["div"]), sg(f.get("dift")), guion(f["racha"])],
            "NHL": [f["pj"], f["rec"], f["pts"], guion(f["u10"]), guion(f["racha"])],
            "NCAAB": [guion(f["conf"]), f["rec"], pct, guion(f["racha"])], "NCAAF": [guion(f["conf"]), f["rec"], pct, guion(f["racha"])],
            "Fútbol": [f["pj"], f["rec"], sg(f.get("dif")), f["pts"]]}[dep]


class Tablas:
    """Tablas de ESPN, cada una se baja una sola vez."""

    def __init__(self, bajar=get):
        self.bajar, self.t = bajar, {}

    def de(self, dep, ruta):
        if ruta not in self.t:
            grupos = []
            try:
                d = self.bajar(f"{V2}/{ruta}/standings" + (f"?level={NIVEL[dep]}" if dep in NIVEL else ""))
                for n, es in hojas(d):
                    nom = GRUPO_ES.get(n, n.replace(" Conference", "") if dep in ("NCAAB", "NCAAF") else n)
                    if dep == "Fútbol":
                        nom = "" if re.search(r"\d{4}|league phase", n, re.I) or n.strip() == "" else n
                    grupos.append((nom, ordenar(dep, [fila(dep, e) for e in es])))
            except Exception as e:  # noqa: BLE001
                print("tabla", ruta, type(e).__name__, e)
            self.t[ruta] = grupos
        return self.t[ruta]

    def buscar(self, dep, rutas, eid):
        """(ruta, nombre del grupo, filas, fila del equipo) o None."""
        for r in rutas:
            for i, (nom, fs) in enumerate(self.de(dep, r)):
                f = next((x for x in fs if x["id"] == eid), None)
                if f:
                    return r, i, nom, fs, f
        return None

    def por_nombre(self, dep, rutas, nombre):
        c = sorted(((emparejar.parecido(nombre, f["eq"]), f["id"]) for r in rutas for _, fs in self.de(dep, r) for f in fs), reverse=True)
        return c[0][1] if c and c[0][0] >= 0.72 and (len(c) == 1 or c[0][0] - c[1][0] >= 0.05 or c[0][1] == c[1][1]) else None


def rutas_tabla(ruta):
    """Dónde buscar la posición: su liga; en copa nacional, las ligas de ese país."""
    if not ruta.startswith("soccer/"):
        return [ruta]
    pais, _, resto = ruta[7:].partition(".")
    if pais == "uefa" or re.fullmatch(r"\d", resto):
        return [ruta]
    return [f"soccer/{pais}.{i}" for i in range(1, COPA.get(pais, 1) + 1)]


def juego_de(ev, eid):
    """Un juego del calendario visto desde ese equipo."""
    c = ev["competitions"][0]
    yo = next((x for x in c["competitors"] if str(x["team"].get("id") or x.get("id")) == eid), None)
    ri = next((x for x in c["competitors"] if x is not yo), None)
    if not yo or not ri:
        return None
    pts = lambda x: num((x.get("score") or {}).get("value") if isinstance(x.get("score"), dict) else x.get("score"))  # noqa: E731
    st = c["status"]["type"]
    return {"id": str(ev["id"]), "t": ev["date"], "casa": yo["homeAway"] == "home", "neutral": bool(c.get("neutralSite")), "estado": st.get("state"), "valido": st.get("completed"),
            "sin_hora": c.get("timeValid") is False or ev.get("timeValid") is False, "rid": str(ri["team"].get("id") or ri.get("id")), "rival": ri["team"].get("shortDisplayName") or ri["team"].get("displayName"),
            "rnom": ri["team"].get("displayName"), "logo": ((ri["team"].get("logos") or [{}])[0]).get("href"), "liga": (ev.get("league") or {}).get("name"),
            "tipo": (ev.get("seasonType") or {}).get("abbreviation") or (ev.get("seasonType") or {}).get("name"), "yo": pts(yo), "el": pts(ri)}


def calendario(dep, ruta, eid, bajar=get):
    """(jugados de la temporada, por jugar) en orden de fecha."""
    if dep == "Fútbol":
        liga = next((r for r in rutas_tabla(ruta)), ruta)
        L = [bajar(f"{SITIO}/{liga}/teams/{eid}/schedule"), bajar(f"{SITIO}/soccer/all/teams/{eid}/schedule?fixture=true")]
    else:
        L = [bajar(f"{SITIO}/{ruta}/teams/{eid}/schedule")]
    js, vis = [], set()
    for d in L:
        for ev in (d or {}).get("events") or []:
            j = juego_de(ev, eid) if ev.get("competitions") else None
            if j and j["id"] not in vis:
                vis.add(j["id"])
                js.append(j)
    js.sort(key=lambda j: j["t"])
    return [j for j in js if j["estado"] == "post" and j["valido"] and j["yo"] is not None and j["el"] is not None], [j for j in js if j["estado"] == "pre"]


def gep(js):
    g, e, p = (sum(f(j["yo"], j["el"]) for j in js) for f in (lambda a, b: a > b, lambda a, b: a == b, lambda a, b: a < b))
    return g, e, p


def linea(js, lineas):
    """Contra la línea y altas/bajas. lineas: {id: (línea del local, total)}. [cubrió, no, empate], [altas, bajas, empate]"""
    a, o = [0, 0, 0], [0, 0, 0]
    for j in js:
        sp, ou = lineas.get(j["id"], (None, None))
        if sp is not None:
            d = j["yo"] - j["el"] + (sp if j["casa"] else -sp)
            a[0 if d > 0 else 1 if d < 0 else 2] += 1
        if ou is not None:
            d = j["yo"] + j["el"] - ou
            o[0 if d > 0 else 1 if d < 0 else 2] += 1
    return a, o


def lineas_nba():
    try:
        J = json.load(open(os.path.join(DATOS, "arbitros_cache.json"), encoding="utf-8"))["juegos"]
    except (OSError, ValueError, KeyError):
        return {}
    return {k: (x.get("sp"), x.get("ou")) for k, x in J.items()}


def lineas_nfl(bajar=get):
    """nflverse trae el número de ESPN de cada juego. spread_line es a favor del local: +3 = local favorito por 3."""
    out = {}
    try:
        for x in csv.DictReader(io.StringIO(bajar(NFLVERSE, js=False))):
            if x.get("season") and int(x["season"]) >= datetime.now(CCS).year - 1 and x.get("espn"):
                sp = num(x.get("spread_line"))
                out[str(x["espn"]).split(".")[0]] = (None if sp is None else -sp, num(x.get("total_line")))
    except Exception as e:  # noqa: BLE001
        print("líneas NFL:", type(e).__name__, e)
    return out


def txt3(a):
    return f"{a[0]}-{a[1]}" + (f"-{a[2]}" if a[2] else "") if sum(a) else None


def equipo(dep, f, rivales, jugados, porjugar, inicio, lineas):
    """La ficha de un equipo para un partido. rivales: {id: fila} SOLO de su deporte (los números de ESPN se repiten entre deportes)."""
    d = {k: f.get(k) for k in ("eq", "corto", "pos", "rec", "casa", "fuera", "u10", "racha", "dif", "pf", "pc", "pts", "sem", "zona", "conf", "pj") if f.get(k) not in (None, "")}
    if dep not in ("NHL", "Fútbol"):
        d.pop("pts", None)
    reg = [j for j in jugados if str(j["tipo"] or "").lower() not in ("pre", "preseason")]
    if dep == "Fútbol" and reg:
        s = lambda js: "-".join(map(str, gep(js)))  # noqa: E731
        d["casa"], d["fuera"] = s([j for j in reg if j["casa"]]), s([j for j in reg if not j["casa"]])
        u = [("G" if j["yo"] > j["el"] else "P" if j["yo"] < j["el"] else "E") for j in reg]
        n = 1
        while n < len(u) and u[-1 - n] == u[-1]:
            n += 1
        d["racha"] = f"{u[-1]}{n}"
        d["u10"] = s(reg[-10:]) if len(reg) >= 10 else None
        d["m25"] = [sum(j["yo"] + j["el"] > 2.5 for j in reg), len(reg)]
        d["ambos"] = [sum(j["yo"] > 0 and j["el"] > 0 for j in reg), len(reg)]
        d["cero"] = [sum(j["el"] == 0 for j in reg), len(reg)]
    if lineas:
        a, o = linea(reg, lineas)
        d["linea"], d["altas"] = txt3(a), txt3(o)
    t0 = datetime.fromisoformat(inicio)
    prox, antes = [], t0
    for j in porjugar:
        t = datetime.fromisoformat(j["t"].replace("Z", "+00:00"))
        if t <= t0 + timedelta(hours=2):
            continue
        r = rivales.get(j["rid"])
        x = {"f": t.astimezone(CCS).isoformat(timespec="minutes"), "casa": j["casa"], "rival": j["rival"], "logo": j["logo"]}
        if j["neutral"]:
            x["neutral"] = True
        if j["sin_hora"]:
            x["sin_hora"] = True
            x["f"] = (t - timedelta(hours=4)).date().isoformat()      # sin hora, ESPN pone la medianoche del Este
        if r and r["pj"]:
            x["rec"], x["rpct"] = r["rec"], r["pct"]
        if dep == "Fútbol" and j["liga"]:
            x["liga"] = j["liga"]
        if dep in ("NBA", "NHL", "NCAAB") and (t - antes).total_seconds() < 30 * 3600 and not j["sin_hora"]:
            x["seguido"] = True
        prox.append(x)
        antes = t
        if len(prox) == N_PROX:
            break
    d["prox"] = prox
    return {k: v for k, v in d.items() if v is not None}


def enlaces(juegos):
    """{id nuestro: (ruta, id ESPN del local, id ESPN de la visita)}"""
    try:
        E = list(json.load(open(os.path.join(DATOS, "espn_enlaces.json"), encoding="utf-8")).values())
    except (OSError, ValueError):
        E = []
    por = {}
    for e in E:
        por.setdefault((e["deporte"], frozenset((e["n_local"], e["n_visita"]))), []).append(e)
    out = {}
    for g in juegos:
        t = datetime.fromisoformat(g["inicio"])
        for e in por.get((g["deporte"], frozenset((g["local"], g["visita"]))), []):
            if abs((datetime.fromisoformat(e["inicio"].replace("Z", "+00:00")) - t).total_seconds()) < 86400 and e.get("tl") and e.get("tv"):
                # tl/tv son los del evento de ESPN: si allá el local es nuestra visita, se cruzan
                l, v = (e["tv"], e["tl"]) if e.get("invertido") else (e["tl"], e["tv"])
                out[g["id"]] = (e["ruta"], str(l), str(v))
    return out


def ruta_de(g, rutas):
    return RUTA.get(g["deporte"]) or next((r for r, (d, n) in rutas.items() if d == g["deporte"] and n == g.get("liga")), None)


def armar(juegos, bajar=get, rutas=None, lin=None, T=None):
    if rutas is None:
        import mercado
        rutas = mercado.RUTAS
    T, en = T or Tablas(bajar), enlaces(juegos)
    lin = lin if lin is not None else {"NBA": lineas_nba() if any(g["deporte"] == "NBA" for g in juegos) else {},
                                       "NFL": lineas_nfl(bajar) if any(g["deporte"] == "NFL" for g in juegos) else {}}
    pend, faltan = [], []
    for g in juegos:
        dep = g["deporte"]
        if dep not in CAB:
            continue
        ruta, l, v = en.get(g["id"]) or (ruta_de(g, rutas), None, None)
        if not ruta:
            continue
        rs = rutas_tabla(ruta)
        for lado, eid in (("l", l), ("v", v)):
            nombre = g["local"] if lado == "l" else g["visita"]
            h = T.buscar(dep, rs, eid) if eid else None
            # comprobación: el nombre de la tabla tiene que parecerse al nuestro; si no, se busca por nombre
            if not h or max(emparejar.parecido(nombre, h[4]["eq"]), emparejar.parecido(nombre, h[4]["corto"])) < 0.5:
                eid = T.por_nombre(dep, rs, nombre)
                h = T.buscar(dep, rs, eid) if eid else None
            if h:
                pend.append((g, lado, dep, h))
            else:
                faltan.append(f"{dep}: {nombre}")
    cal = {}

    def baja(k):
        try:
            return k, calendario(*k, bajar=bajar)
        except Exception as e:  # noqa: BLE001
            print("calendario", k, type(e).__name__)
            return k, None
    with ThreadPoolExecutor(8) as ex:
        for k, c in ex.map(baja, {(dep, h[0], h[4]["id"]) for _, _, dep, h in pend}):
            cal[k] = c
    # un nombre que no se reconoció («Olympiakos Piraeus» / «Olympiacos»): el calendario del otro equipo dice contra quién juega
    for g, lado, dep, (r, _, _, _, f) in list(pend):
        otro = "v" if lado == "l" else "l"
        if any(x[0] is g and x[1] == otro for x in pend):
            continue
        t0 = datetime.fromisoformat(g["inicio"])
        cerca = [j for js in (cal.get((dep, r, f["id"])) or ([], [])) for j in js
                 if abs((datetime.fromisoformat(j["t"].replace("Z", "+00:00")) - t0).total_seconds()) < 3 * 3600]
        nombre = g["local"] if otro == "l" else g["visita"]
        if len(cerca) == 1 and emparejar.parecido(nombre, cerca[0]["rnom"]) >= 0.5:
            h = T.buscar(dep, [r], cerca[0]["rid"])
            if h:
                pend.append((g, otro, dep, h))
                k = (dep, h[0], h[4]["id"])
                if k not in cal:
                    cal[k] = baja(k)[1]
                faltan.remove(f"{dep}: {nombre}")
    por_dep = {}
    for ruta, gs in T.t.items():
        dep = next((d for d, x in RUTA.items() if x == ruta), "Fútbol")
        # en el fútbol, el récord del rival es el de su liga, no el de la fase de Europa
        for _, fs in gs if ".uefa" not in ruta and "/uefa" not in ruta else []:
            for x in fs:
                por_dep.setdefault(dep, {})[x["id"]] = x
    out = {"juegos": {}, "equipos": {}, "tablas": {}}
    for g, lado, dep, (r, i, nom, fs, f) in pend:
        jug, por = cal.get((dep, r, f["id"])) or ([], [])
        kt, ke = f"{r}|{i}", f"{g['id']}|{lado}"
        out["equipos"][ke] = dict(equipo(dep, f, por_dep.get(dep, {}), jug, por, g["inicio"], lin.get(dep)), tabla=kt)
        if not (cal.get((dep, r, f["id"]))):
            out["equipos"][ke]["sin_cal"] = True
        out["tablas"].setdefault(kt, {"nombre": nom, "cab": CAB[dep], "filas": [[x["corto"], x["logo"], (x["zona"] or [None, None])[1], *celdas(dep, x)] for x in fs],
                                      "zonas": sorted({tuple(x["zona"]) for x in fs if x["zona"]}, key=lambda z: "brm".index(z[1]))})
        out["juegos"].setdefault(g["id"], {})[lado] = ke
    return out, faltan


SIEMPRE = ["eng.1", "esp.1", "ita.1", "ger.1", "fra.1", "uefa.champions", "uefa.europa"]
MLB = "https://statsapi.mlb.com/api/v1/standings?leagueId={}&hydrate=team&season={}"
MLB_RR = "https://statsapi.mlb.com/api/v1/schedule?sportId=17&leagueId={}&gameType=L&startDate={}-12-20&endDate={}-02-10"


def _corto_lvbp(n):
    n = beisbol.nombre(n)
    return "La Guaira" if "La Guaira" in n else n.split()[-1] if "Magallanes" in n else n.split()[0]


def round_robin(d, escudo):
    """La tabla del Round Robin a partir del calendario (la liga no la publica como posiciones). None si aún no hay juegos."""
    e, js = {}, []
    for x in d.get("dates") or []:
        for g in x.get("games") or []:
            h, a = g["teams"]["home"], g["teams"]["away"]
            for t in (h, a):
                e.setdefault(t["team"]["name"], {"g": 0, "p": 0, "d": 0, "r": []})
            if (g.get("status") or {}).get("codedGameState") == "F" and None not in (h.get("score"), a.get("score")):
                js.append((g.get("gameDate") or "", h["team"]["name"], a["team"]["name"], h["score"], a["score"]))
    if not js:
        return None
    for _, h, a, ph, pa in sorted(js):
        for yo, f, c in ((h, ph, pa), (a, pa, ph)):
            t = e[yo]
            t["g" if f > c else "p"] += 1
            t["d"] += f - c
            t["r"].append("G" if f > c else "P")
    x = sorted(e.items(), key=lambda kv: (-(kv[1]["g"] - kv[1]["p"]), -kv[1]["g"], -kv[1]["d"], kv[0]))
    g0, p0, fs = x[0][1]["g"], x[0][1]["p"], []
    for i, (n, t) in enumerate(x):
        jd, r, k = ((g0 - t["g"]) + (t["p"] - p0)) / 2, t["r"], 0
        while k < len(r) and r[-1 - k] == r[-1]:
            k += 1
        fs.append([_corto_lvbp(n), escudo(n), "b" if i < 2 else None, f'{t["g"]}-{t["p"]}', "–" if jd <= 0 else f"{jd:g}", f'{t["d"]:+d}',
                   f'{r[-10:].count("G")}-{r[-10:].count("P")}' if r else "–", f"{r[-1]}{k}" if r else "–"])
    return {"nombre": "Round Robin", "cab": ["G-P", "JD", "Dif", "U10", "Racha"], "filas": fs, "zonas": [["A la final", "b"]]}


MLB_CAL = "https://statsapi.mlb.com/api/v1/schedule?sportId=17&leagueId={}&gameType=R,F,D,L,W&startDate={}&endDate={}"


def fichas_lvbp(juegos, ts, d, cal, liga="LVBP"):
    """Lo mismo que «armar» para los juegos de la LVBP (26-dic, Andrés: «en LVBP no consigo la tabla»): cómo llega cada equipo, su tabla
    y sus próximos juegos. ts: las tablas de lvbp(); d: la respuesta de posiciones; cal: el calendario, o None si no llegó."""
    out = {"juegos": {}, "equipos": {}, "tablas": {}}
    eq = {_corto_lvbp(t["team"]["name"]): t for r in d.get("records") or [] for t in r.get("teamRecords") or []}
    claves = [(liga.lower() + "|" + (t["nombre"] or "Ronda regular"), t) for t in ts]
    claves.sort(key=lambda x: x[1]["cab"][0] != "G-P")     # las fichas usan el récord; las series, si no hay otra
    fila_de = lambda n: next(((k, t, i, f) for k, t in claves if t["cab"][0] == "G-P" for i, f in enumerate(t["filas"]) if f[0] == n), None)  # noqa: E731
    prox = {}
    for x in (cal or {}).get("dates") or []:
        for g in x.get("games") or []:
            s = g.get("status") or {}
            if s.get("abstractGameState") == "Final" or not g.get("gameDate"):
                continue
            t = datetime.fromisoformat(g["gameDate"].replace("Z", "+00:00"))
            n = {k: _corto_lvbp(g["teams"][k]["team"]["name"]) for k in ("home", "away")}
            for yo, el in (("home", "away"), ("away", "home")):
                prox.setdefault(n[yo], []).append((t, yo == "home", n[el], bool(s.get("startTimeTBD")), g.get("officialDate")))
    for g in juegos:
        if g["deporte"] != liga:
            continue
        t0 = datetime.fromisoformat(g["inicio"])
        for lado, nombre in (("l", g["local"]), ("v", g["visita"])):
            c = _corto_lvbp(nombre)
            h, t = fila_de(c), eq.get(c)
            if not h or not t:
                print(liga, "sin tabla:", nombre)
                continue
            k, T, i, f = h
            v = dict(zip(T["cab"], f[3:]))
            z = next((z for z in T["zonas"] if z[1] == f[2]), None)
            e = {"eq": nombre, "corto": c, "pos": i + 1, "rec": v["G-P"], "u10": v["U10"], "racha": v["Racha"], "zona": z, "tabla": k}
            if T["nombre"] != "Round Robin":   # casa, visita y carreras son de la ronda regular
                sr = {s["type"]: f'{s["wins"]}-{s["losses"]}' for s in (t.get("records") or {}).get("splitRecords") or []}
                n = t["wins"] + t["losses"]
                e.update(casa=sr.get("home"), fuera=sr.get("away"), pj=n)
                if n and t.get("runDifferential") is not None:
                    e["dif"] = round(t["runDifferential"] / n, 1)
            if cal is None:
                e["sin_cal"] = True
            e["prox"] = []
            for f_, casa, rival, tbd, dia in sorted(prox.get(c) or []):
                if f_ <= t0 + timedelta(hours=2) or len(e["prox"]) == N_PROX:
                    continue
                x = {"f": dia if tbd else f_.astimezone(CCS).isoformat(timespec="minutes"), "casa": casa, "rival": rival}
                if tbd:
                    x["sin_hora"] = True
                r = fila_de(rival)
                if r:
                    a, b = map(int, r[3][3].split("-"))
                    x.update(logo=r[3][1], rec=r[3][3], **({"rpct": round(a / (a + b), 3)} if a + b else {}))
                e["prox"].append(x)
            ke = f'{g["id"]}|{lado}'
            out["equipos"][ke] = {q: y for q, y in e.items() if y is not None}
            out["tablas"][k] = {q: T[q] for q in ("nombre", "cab", "filas", "zonas")}
            out["juegos"].setdefault(g["id"], {})[lado] = ke
    return out


# cuántos pasan de la ronda regular. LVBP 2026-27: 4 directos al Round Robin; 5.º y 6.º juegan el comodín. LIDOM: 4. LMP: 8 a los playoffs,
# pero por puntos de las dos vueltas (no por récord): van los que aparecen en la primera ronda
ZONAS_BEI = {"LVBP": (((4, "b"), (6, "r")), [["Round Robin", "b"], ["Comodín", "r"]]), "LIDOM": (((4, "b"),), [["Round Robin", "b"]]),
             "LMP": ((), [["Playoffs", "b"]])}
LMP_PASAN = {2026: ("hermosillo", "culiacan", "mochis", "guasave", "mexicali", "obregon", "jalisco", "mazatlan")}
MLB_SERIES = "https://statsapi.mlb.com/api/v1/schedule?sportId=17&leagueId={}&gameType={}&startDate={}-12-20&endDate={}-02-15"
SERIES = {"LVBP": {"W": "Final"}, "LIDOM": {"W": "Final"}, "LMP": {"W": "Final", "L": "Semifinal", "D": "Primera ronda", "F": "Primera ronda"}}   # de la última a la primera


def series(d, escudo, nombres):
    """Las series de postemporada (una fila por equipo, los rivales juntos) a partir del calendario. Una tabla por ronda."""
    R = {}
    for x in d.get("dates") or []:
        for g in x.get("games") or []:
            h, a = g["teams"]["home"], g["teams"]["away"]
            n = (h["team"]["name"], a["team"]["name"])
            if g.get("gameType") not in nombres or "Determined" in n[0] + n[1]:
                continue
            s = R.setdefault(nombres[g["gameType"]], {}).setdefault(frozenset(n), {"o": n, "g": {n[0]: 0, n[1]: 0}, "d": 0, "t": g.get("gameDate") or ""})   # o: abre en casa el primero
            if (g.get("status") or {}).get("codedGameState") == "F" and None not in (h.get("score"), a.get("score")) and h["score"] != a["score"]:
                s["g"][n[0] if h["score"] > a["score"] else n[1]] += 1
                s["d"] += (h["score"] - a["score"]) * (1 if n[0] == s["o"][0] else -1)
    out = []
    for nom in dict.fromkeys(nombres.values()):
        fs = []
        for s in sorted((R.get(nom) or {}).values(), key=lambda s: (s["t"], s["o"])):
            a, b = s["o"] if s["g"][s["o"][0]] >= s["g"][s["o"][1]] else s["o"][::-1]
            q = s["d"] if a == s["o"][0] else -s["d"]
            for yo, el, df in ((a, b, q), (b, a, -q)):
                fs.append([_corto_lvbp(yo), escudo(yo), "b" if s["g"][yo] >= 4 else None, f'{s["g"][yo]}-{s["g"][el]}', _corto_lvbp(el), f"{df:+d}" if df else "0"])
        if fs:
            out.append({"nombre": nom, "cab": ["Serie", "Rival", "Dif"], "filas": fs, "zonas": [["Ganó la serie", "b"]] if any(f[2] for f in fs) else []})
    return out


def lvbp(bajar=get, hoy=None, crudo=None, liga="LVBP"):
    """La tabla de la ronda regular de la LVBP, LIDOM o LMP (statsapi.mlb.com, la misma fuente de los abridores)."""
    hoy = hoy or datetime.now(CCS)
    d = bajar(MLB.format(beisbol.LIGAS[liga]["id"], hoy.year if hoy.month >= 8 else hoy.year - 1))
    if crudo is not None:
        crudo.update(d)
    try:
        esc = json.load(open(os.path.join(DATOS, "logos.json"), encoding="utf-8")).get("equipos") or {}
    except (OSError, ValueError):
        esc = {}
    llano = lambda t: unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode().lower()  # noqa: E731
    por = {llano(k): v for k, v in esc.items()}
    ts = []
    for r in d.get("records") or []:
        x = sorted(r.get("teamRecords") or [], key=lambda t: (int(t.get("leagueRank") or 99), -float(t.get("winningPercentage") or 0)))
        if not x:
            continue
        g0, p0 = x[0]["wins"], x[0]["losses"]
        fs = []
        for i, t in enumerate(x):
            n, g, p = t["team"]["name"], t["wins"], t["losses"]
            jd = ((g0 - g) + (p - p0)) / 2
            u = next((f'{s["wins"]}-{s["losses"]}' for s in (t.get("records") or {}).get("splitRecords") or [] if s["type"] == "lastTen"), "–")
            c = (t.get("streak") or {}).get("streakCode") or ""
            z = next((z for hasta, z in ZONAS_BEI[liga][0] if i < hasta), None)
            if liga == "LMP" and any(c in beisbol.llano(n) for c in LMP_PASAN.get(hoy.year if hoy.month >= 8 else hoy.year - 1, ())):
                z = "b"
            fs.append([_corto_lvbp(n), por.get(llano(n)), z, f"{g}-{p}", "–" if jd <= 0 else f"{jd:g}", f'{t.get("runDifferential", 0):+d}', u, c.replace("W", "G").replace("L", "P") or "–"])
        ts.append({"nombre": "", "cab": ["G-P", "JD", "Dif", "U10", "Racha"], "filas": fs, "zonas": ZONAS_BEI[liga][1] if any(f[2] for f in fs) else []})
    if hoy.month in (12, 1, 2):   # 25-dic: en enero manda el Round Robin; va arriba y la ronda regular queda debajo
        a = hoy.year if hoy.month == 12 else hoy.year - 1
        try:
            rr = None if liga == "LMP" else round_robin(bajar(MLB_RR.format(beisbol.LIGAS[liga]["id"], a, a + 1)), lambda n: por.get(llano(n)))
        except Exception as ex:  # noqa: BLE001
            print("Round Robin", liga, type(ex).__name__, ex)
            rr = None
        try:
            sr = series(bajar(MLB_SERIES.format(beisbol.LIGAS[liga]["id"], ",".join(SERIES[liga]), a, a + 1)), lambda n: por.get(llano(n)), SERIES[liga])
        except Exception as ex:  # noqa: BLE001
            print("series", liga, type(ex).__name__, ex)
            sr = []
        if (rr or sr) and ts:
            ts[0]["nombre"] = "Ronda regular"
            ts[:0] = [*sr, *([rr] if rr else [])]
    return ts


def completas(T, rutas, usadas=(), bajar=get, crudo=None):
    """[{dep, liga, tablas}] de todas las ligas. T trae las que ya se bajaron: no se piden dos veces."""
    out = []
    for dep in ("NBA", "NFL", *beisbol.DEPS, "Fútbol", "NHL", "NCAAF", "NCAAB"):
        if beisbol.es(dep):
            try:
                ts = lvbp(bajar, crudo=None if crudo is None else crudo.setdefault(dep, {}), liga=dep)
            except Exception as e:  # noqa: BLE001
                print("tabla", dep, type(e).__name__, e)
                ts = []
            if ts:
                out.append({"dep": dep, "liga": dep, "tablas": ts})
            continue
        rs = [RUTA[dep]] if dep in RUTA else list(dict.fromkeys([*("soccer/" + x for x in SIEMPRE), *sorted(r for r in usadas if r.startswith("soccer/"))]))
        for r in rs:
            liga = dep if dep in RUTA else (rutas.get(r) or (None, None))[1]
            ts = [{"nombre": n, "cab": CAB[dep], "filas": [[x["corto"], x["logo"], (x["zona"] or [None, None])[1], *celdas(dep, x)] for x in fs],
                   "zonas": sorted({tuple(x["zona"]) for x in fs if x["zona"]}, key=lambda z: "brm".index(z[1]))} for n, fs in T.de(dep, r) if fs]
            if liga and ts and any(re.search("[1-9]", str(c)) for t in ts for f in t["filas"] for c in f[3:]):
                out.append({"dep": dep, "liga": liga, "tablas": ts})
    return out


def main():
    t0 = time.time()
    J = json.load(open(os.path.join(DATOS, "juegos_analisis.json"), encoding="utf-8"))["juegos"]
    T = Tablas()
    out, faltan = armar(J, T=T)
    try:
        import mercado
        crudo = {}
        L = completas(T, mercado.RUTAS, list(T.t), crudo=crudo)
        for dep in beisbol.DEPS:
            lv = next((x["tablas"] for x in L if x["dep"] == dep), None)
            if not lv or not any(g["deporte"] == dep for g in J):
                continue
            h = datetime.now(CCS).date()
            try:
                cal = get(MLB_CAL.format(beisbol.LIGAS[dep]["id"], h, h + timedelta(days=30)))
            except Exception as e:  # noqa: BLE001
                print("calendario", dep, type(e).__name__, e)
                cal = None
            for k, x in fichas_lvbp(J, lv, crudo.get(dep) or {}, cal, dep).items():
                out[k].update(x)
        ya = {}
        sal = os.path.join(DATOS, "tablas.json")
        if os.path.exists(sal):
            ya = {x["liga"]: x for x in json.load(open(sal, encoding="utf-8")).get("ligas") or []}
        ahora = datetime.now(CCS).isoformat(timespec="minutes")
        for x in L:
            x["t"] = ahora
        # una liga que hoy no respondió se queda con su última tabla y su hora
        L += [x for n, x in ya.items() if n not in {y["liga"] for y in L} and datetime.fromisoformat(x["t"]) > datetime.now(CCS) - timedelta(days=3)]
        orden = ["NBA", "NFL", *beisbol.DEPS, "Fútbol", "NHL", "NCAAF", "NCAAB"]
        L.sort(key=lambda x: orden.index(x["dep"]))
        with open(sal, "w", encoding="utf-8") as f:
            json.dump({"generado": ahora, "ligas": L}, f, ensure_ascii=False, separators=(",", ":"))
        print("tablas completas:", ", ".join(f"{x['liga']} ({sum(len(t['filas']) for t in x['tablas'])})" for x in L))
    except Exception as e:  # noqa: BLE001  sin esto, lo demás sigue igual
        print("tablas completas:", type(e).__name__, e)
    print(f"{len(out['juegos'])} de {len(J)} juegos, {len(out['equipos'])} equipos, {len(out['tablas'])} tablas en {time.time() - t0:.0f} s; sin tabla: {faltan}")
    if not out["juegos"] and J:
        print("no llegó nada: se deja el archivo anterior")
        return 0
    out = dict(generado=datetime.now(CCS).isoformat(timespec="minutes"), fuente="ESPN", **out)
    if "--volcar" in sys.argv:
        import base64
        import gzip
        b = base64.b64encode(gzip.compress(json.dumps(out, ensure_ascii=False).encode())).decode()
        for i in range(0, len(b), 4000):
            print("VOLCADO", b[i:i + 4000])
        return 0
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
