"""Alineaciones de cada juego (24-dic, pedido de Andrés: «las alineaciones cuando las publiquen o posibles alineaciones»). Todo gratis.

  oficial    la publicada: NBA (alineaciones del día de stats.nba.com), fútbol (ESPN, ~1 h antes), LVBP (statsapi, lvbp_abridores.json)
             y portero confirmado de la NHL.
  esperada   la que espera la fuente: NBA antes de confirmar y formaciones de ESPN (NFL, NHL y NBA del día siguiente), sin los que
             están fuera en el reporte de lesiones.
  probable   si nadie la publica: los que más arrancaron en los últimos 5 partidos (jugadores.json, «tit»).

datos/alineaciones.json {generado, juegos: {id: {ojo: [..], l: lado, v: lado}}}
  lado = {est, fuente, t (cuándo salió la oficial), form, ult (1: es la última que usó), f: [[puesto, nombre, marca, dorsal, dato]], f2: [título, …], falta: [nombres]}
  marca: «duda» si está en duda en el reporte; «esperado» portero sin confirmar; «3/5» arrancó 3 de los últimos 5. falta: habituales que no arrancan.
  c, c2 (26-dic, Andrés: «ponerlo así», en la cancha): los del dibujo cuando no son los mismos de f. NFL: ataque y defensa; NHL: portero, primer par
  y primera línea; LVBP: los nueve en su posición (6.º = orden al bate) y el lanzador. dorsal: planteles de ESPN y statsapi. dato: goles y
  asistencias (fútbol, de su liga), puntos por juego (básquet), yardas por juego (NFL y NCAAF), G y A de sus últimos juegos (NHL), promedio (LVBP).
Lo corre tb_rapido.yml (~15 min). Uso: python herramientas/alineaciones.py
"""
import json
import math
import os
import re
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from itertools import permutations

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from beisbol import DEPS as BEIS  # noqa: E402
DATOS = os.path.join(AQUI, "..", "datos")
SALIDA = os.path.join(DATOS, "alineaciones.json")
CACHE = os.path.join(DATOS, "cache", "formaciones.json")
PUESTOS_NBA = os.path.join(DATOS, "cache", "puestos_nba.json")
PLANTEL = os.path.join(DATOS, "cache", "dorsales.json")
ESPN = "https://site.api.espn.com/apis/site/v2/sports"
CCS = timezone(timedelta(hours=-4))
ET = timezone(timedelta(hours=-5))      # la NBA nombra el archivo por el día del Este; basta con la hora de invierno (de noche no cruza)
FUERA = re.compile(r"^(Fuera|Out|Suspen|Lista|Lesionado|Injured|Physically|Non-Football|Doubtful|Duda \(dif)", re.I)
DUDA = re.compile(r"^(Duda|Questionable|Day-To-Day|En duda)", re.I)
HORAS = {"NFL": 8 * 24, "NCAAF": 8 * 24}


def leer(n, vacio=None):
    try:
        with open(n if os.path.isabs(n) else os.path.join(DATOS, n + ".json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {} if vacio is None else vacio


def bajar(u, **k):
    from curl_cffi import requests as rq
    for i in range(2):
        try:
            r = rq.get(u, impersonate="chrome", timeout=20, **k)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (403, 404):
                return None
        except Exception:  # noqa: BLE001
            if i:
                return None
    return None


def n_(t):
    t = unicodedata.normalize("NFD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", t))


def ap(nombre):
    """Apellido: «Kevin De Bruyne» → «De Bruyne»."""
    w = re.sub(r"\s(Jr\.?|Sr\.?|II|III|IV)$", "", nombre).split()
    return " ".join(w[1:]) or nombre


def ini(t):
    d = datetime.fromisoformat(str(t).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=CCS)


# ---------------------------------------------------------------- lo que dice el reporte de lesiones de cada equipo
class Reporte:
    def __init__(self):
        self.D = leer("reportes")

    def de(self, dep, equipo, inicio):
        """{nombre normalizado: estado} del último reporte (NBA oficial; NFL y NHL de ESPN)."""
        out = {}
        k1 = equipo.split()[-1].lower()
        for k, v in (self.D.get("estados") or {}).items():
            d, _, e = k.split("|")
            if d == dep and (e == k1 or e.endswith(k1)):
                out.update({n_(x[0]): x[1] for x in v.values()})
        for k, v in (self.D.get("nba") or {}).items():
            if dep == "NBA" and k.split("|")[1].endswith(k1) and k.split("|")[0] == ini(inicio).astimezone(ET).date().isoformat():
                out.update({n_(x[0]): x[1] for x in v.values()})
        return out


def marca(nombre, rep):
    e = rep.get(n_(nombre)) or ""
    return "duda" if DUDA.match(e) and not FUERA.match(e) else ""


# ---------------------------------------------------------------- formaciones de ESPN (NFL, NBA, NHL)
def formacion(j):
    """{nombre de la formación: {puesto: [[nombre, fuera, duda]]}}"""
    out = {}
    for c in (j or {}).get("depthchart") or []:
        out[c["name"]] = {k: [[a["displayName"], bool(FUERA.match(e := str(((a.get("injuries") or [{}])[0]).get("status") or ""))), bool(DUDA.match(e))]
                              for a in (v.get("athletes") or [])[:5]] for k, v in (c.get("positions") or {}).items()}
    return out


# ---------------------------------------------------------------- dorsal de cada jugador (y en fútbol, goles y asistencias en su liga)
def plantel(j):
    """{nombre normalizado: [dorsal, dato, número de ficha]} de un plantel de ESPN (lista o por grupos) o de statsapi."""
    out = {}
    for a in (j or {}).get("roster") or []:   # statsapi (LVBP)
        out[n_(a["person"]["fullName"])] = [str(a.get("jerseyNumber") or ""), "", str(a["person"].get("id") or "")]
    for x in (j or {}).get("athletes") or []:
        for a in x.get("items") if "items" in x else [x]:
            st = {s["name"]: s.get("value") or 0 for c in ((a.get("statistics") or {}).get("splits") or {}).get("categories") or [] for s in c.get("stats") or []}
            g, s = int(st.get("totalGoals") or 0), int(st.get("goalAssists") or 0)
            d = " · ".join(t for t in (f"{g} G" if g else "", f"{s} A" if s else "") if t) or (f'{int(st["appearances"])} PJ' if st.get("appearances") else "")
            out[n_(a.get("displayName"))] = [str(a.get("jersey") or ""), d, str(a.get("id") or "")]
    return out


def vestir(xs, dor, dat):
    """[puesto, nombre, marca, dorsal, dato, turno al bate, ficha]: la ficha es con la que la página pide su temporada."""
    out = []
    for x in xs or []:
        q = [*(dor.get(n_(x[1])) or []), "", "", ""][:3]
        num = (x[3] if len(x) > 3 else "") or q[0]
        y = [*x[:3], num, dat.get(n_(x[1])) or q[1], x[5] if len(x) > 5 else "", q[2]]
        while len(y) > 3 and not y[-1]:
            y.pop()
        out.append(y)
    return out


def sanos(xs, rep):
    return [x for x in xs or [] if not (x[1] and n_(x[0]) not in rep or FUERA.match(rep.get(n_(x[0])) or ""))]


def elegir(P, puestos, rep):
    """El primero sano de cada puesto sin repetir; y los primeros de la lista que están fuera."""
    f, ya, falta = [], set(), []
    for k, et in puestos:
        xs = P.get(k) or []
        if xs and xs[0] not in sanos(xs, rep):
            falta.append(xs[0][0])
        x = next((x for x in sanos(xs, rep) if x[0] not in ya), None)
        if x:
            ya.add(x[0])
            f.append([et, x[0], "duda" if x[2] or marca(x[0], rep) else ""])
    return f, list(dict.fromkeys(falta))


DEF_NFL = {"lde": "DE", "rde": "DE", "nt": "DT", "ldt": "DT", "rdt": "DT", "dt": "DT", "wlb": "LB", "slb": "LB", "mlb": "LB", "lilb": "LB", "rilb": "LB",
           "ilb": "LB", "olb": "LB", "lcb": "CB", "rcb": "CB", "nb": "CB", "cb": "CB", "ss": "S", "fs": "S"}


def lado_nfl(D, rep):
    of = next((p for p in D.values() if "qb" in p), None)
    if not of:
        return None
    f, falta = elegir(of, [("qb", "QB"), ("rb", "RB"), ("wr1", "WR"), ("wr2", "WR"), ("wr3", "WR"), ("te", "TE")], rep)
    li, fl = elegir(of, [("lt", "LT"), ("lg", "LG"), ("c", "C"), ("rg", "RG"), ("rt", "RT")], rep)
    if li:
        f.append(["Línea", ", ".join(ap(x[1]) for x in li), ""])
    de = next((p for k, p in D.items() if "qb" not in p and "pk" not in p and set(p) & set(DEF_NFL)), {})
    d, fd = elegir(de, [(k, DEF_NFL[k]) for k in de if k in DEF_NFL], rep)
    s = {"est": "esperada", "fuente": "ESPN", "f": f, "falta": falta + fl + fd}
    if d:
        s["f2"] = ["Defensa", d]
    # el dibujo: 11 de ataque y 11 de defensa (sin el tercer esquinero, que entra en vez de un apoyador)
    s["c"] = elegir(of, [(k, k.upper()) for k in ("wr1", "wr2", "wr3", "te", "lt", "lg", "c", "rg", "rt", "qb", "rb")], rep)[0]
    s["c2"] = elegir(de, [(k, k.upper()) for k in de if k in DEF_NFL and k != "nb"], rep)[0]
    return s


def lado_nba_formacion(D, rep):
    P = next(iter(D.values()), {})
    f, falta = elegir(P, [("pg", "PG"), ("sg", "SG"), ("sf", "SF"), ("pf", "PF"), ("c", "C")], rep)
    return {"est": "esperada", "fuente": "ESPN", "f": f, "falta": falta} if len(f) == 5 else None


def lado_nhl(D, rep, portero):
    P = D.get("Default") or next(iter(D.values()), {})
    s, c = {k: [ap(x[0]) for x in sanos(P.get(k), rep)] for k in ("lw", "c", "rw", "ld", "rd", "g")}, []
    g = portero or (([P["g"][0][0], "Expected"]) if P.get("g") else None)
    if g:
        c.append(["Portero", g[0], "" if g[1] == "Confirmed" else "esperado"])
    for i, et in enumerate(("1.ª línea", "2.ª línea", "3.ª línea", "4.ª línea")):
        x = [s[k][i] for k in ("lw", "c", "rw") if len(s[k]) > i]
        if len(x) >= 2:
            c.append([et, ", ".join(x), ""])
    for i, et in enumerate(("1.er par", "2.º par", "3.er par")):
        x = [s[k][i] for k in ("ld", "rd") if len(s[k]) > i]
        if len(x) == 2:
            c.append([et, ", ".join(x), ""])
    falta = [x[0] for k in ("c", "lw", "rw", "ld", "rd") for x in (P.get(k) or [])[:2] if x not in sanos(P.get(k), rep)]
    dib = ([["G", g[0], "" if g[1] == "Confirmed" else "esperado"]] if g else []) + [
        [k.upper(), x[0], "duda" if x[2] or marca(x[0], rep) else ""] for k in ("ld", "rd", "lw", "c", "rw") for x in sanos(P.get(k), rep)[:1]]
    return {"est": "oficial" if g and g[1] == "Confirmed" else "esperada", "fuente": "ESPN", "f": c, "falta": falta, "c": dib} if c else None


# ---------------------------------------------------------------- NBA: alineaciones oficiales del día
def nba_dia(d):
    j = bajar(f"https://stats.nba.com/js/data/leaders/00_daily_lineups_{d:%Y%m%d}.json", headers={"Referer": "https://www.nba.com/"})
    if j is None:
        return None
    out = {}
    for x in j.get("games") or []:
        for t in ("homeTeam", "awayTeam"):
            q = x.get(t) or {}
            ps = [p for p in q.get("players") or [] if p.get("position")]
            if len(ps) == 5:
                ps.sort(key=lambda p: ["PG", "SG", "SF", "PF", "C"].index(p["position"]) if p["position"] in ("PG", "SG", "SF", "PF", "C") else 9)
                out[q["teamAbbreviation"]] = {"est": "oficial" if all(p.get("lineupStatus") == "Confirmed" for p in ps) else "esperada",
                                              "f": [[p["position"], p["playerName"], ""] for p in ps]}
    return out


# 1-ene (Andrés: «revisemos si estas posiciones son las reales»): la oficial coincide siempre con la hoja del juego (1.700 de 1.700), pero la
# esperada no: con los mismos cinco, la NBA acertó los cinco puestos en 49 de 80 y ESPN en 25 de 44. Repartiéndolos según el puesto que cada uno
# tuvo en sus últimos juegos oficiales (pesa más lo reciente; la fuente cuenta como medio juego): 67 de 80 y 35 de 44.
P5 = ("PG", "SG", "SF", "PF", "C")


def puestos_nba(ahora):
    """{día: {equipo: {jugador: puesto}}} de las alineaciones oficiales de la temporada (con menos, los que vuelven de lesión salían peor: 64 en vez de 67);
    cada día se baja una sola vez."""
    C, hoy = leer(PUESTOS_NBA), ahora.astimezone(ET).date()
    arranca = date(hoy.year if hoy.month >= 10 else hoy.year - 1, 10, 20)
    ds = [hoy - timedelta(days=i) for i in range(1, (hoy - arranca).days + 1)]
    faltan = [d for d in ds if d.isoformat() not in C]
    with ThreadPoolExecutor(6) as ex:
        for d, x in zip(faltan, ex.map(nba_dia, faltan)):
            if x is not None and (all(v["est"] == "oficial" for v in x.values()) or (hoy - d).days > 2):
                C[d.isoformat()] = {e: {n_(n): p for p, n, _ in v["f"]} for e, v in x.items() if v["est"] == "oficial" and {p for p, _, _ in v["f"]} == set(P5)}
    C = {d: C[d] for d in sorted(C) if d >= arranca.isoformat()}
    if faltan:
        with open(PUESTOS_NBA, "w", encoding="utf-8") as h:
            json.dump(C, h, ensure_ascii=False, separators=(",", ":"))
    return C


def repartir(f, C):
    """Los mismos cinco, cada uno en el puesto que viene jugando."""
    if {x[0] for x in f} != set(P5) or len(f) != 5:
        return f
    c = []
    for p, n, *_ in f:
        v, k = [q[n_(n)] for d in sorted(C, reverse=True) for q in C[d].values() if n_(n) in q][:20], dict.fromkeys(P5, 0.0)
        for i, y in enumerate(v):
            k[y] += .5 ** (i / 3)
        k[p] += .5
        t = sum(k.values())
        # un puesto de al lado le queda más cerca que uno lejano
        c.append([math.log((k[y] + .15 * sum(z * (0, .5, .15, .03, .03)[abs(P5.index(w) - i)] for w, z in k.items()) + .01) / (t + .05)) for i, y in enumerate(P5)])
    o = max(permutations(range(5)), key=lambda o: sum(c[i][k] for i, k in enumerate(o)))
    return sorted(([P5[k], *x[1:]] for k, x in zip(o, f)), key=lambda x: P5.index(x[0]))


# ---------------------------------------------------------------- fútbol: once publicado en ESPN
# 29-dic (Andrés: «salieron 4-2-3-1 y la página muestra otra cosa»): antes del juego ESPN solo dice defensa, medio o delantero, y las filas
# salían 4-5-1. Lo que sí trae siempre es el lugar de cada uno en la formación (formationPlace, 1 a 11). Aquí, el orden de esos lugares
# desde el portero y de izquierda a derecha (medido en 420 partidos de 29 torneos). app.js tiene la misma tabla (ORDEN_FUT).
ORDEN_FUT = {
    "4-2-3-1": "1 3 6 5 2 4 8 11 10 7 9",
    "3-4-2-1": "1 4 5 6 3 8 7 2 11 10 9",
    "4-4-2": "1 3 6 5 2 11 8 4 7 9 10",
    "4-3-3": "1 3 6 5 2 8 4 7 11 9 10",
    "3-5-2": "1 4 5 6 3 8 11 7 2 9 10",
    "3-4-3": "1 4 5 6 3 8 7 2 11 9 10",
    "4-1-4-1": "1 3 6 5 2 4 11 10 8 7 9",
    "5-3-2": "1 3 4 5 6 2 11 8 7 9 10",
    "3-1-4-2": "1 6 4 5 8 3 11 7 2 10 9",
    "5-4-1": "1 3 4 5 6 2 11 10 8 7 9",
    "3-4-1-2": "1 4 5 6 3 8 7 2 9 11 10",
    "4-1-3-2": "1 3 6 5 2 4 11 8 7 10 9",
    "4-4-1-1": "1 3 6 5 2 11 8 4 7 10 9",
    "3-5-1-1": "1 4 5 6 3 8 11 7 2 10 9",
    "4-3-2-1": "1 3 6 5 2 7 4 8 11 10 9",
    "4-5-1": "1 3 6 5 2 11 8 10 4 7 9",
    "4-3-1-2": "1 3 6 5 2 11 4 7 8 10 9",
    "3-2-4-1": "1 4 5 6 3 2 11 8 7 10 9",
    "4-1-2-1-2": "1 3 6 5 2 4 11 7 8 9 10",
    "4-2-2-2": "1 3 6 5 2 8 4 11 7 9 10",
}


def en_orden(form, xs):
    """xs = [(lugar, jugador)]: los once en el orden de su formación, o None si no se puede."""
    q = {str(a): b for a, b in xs}
    o = ORDEN_FUT.get(form, "").split()
    return [q[k] for k in o] if o and len(xs) == 11 and set(o) == set(q) else None


def futbol_once(j):
    out = {}
    for r in (j or {}).get("rosters") or []:
        t = [p for p in r.get("roster") or [] if p.get("starter")]
        if len(t) >= 11:
            pos = lambda p: (p.get("position") or {}).get("abbreviation") if isinstance(p.get("position"), dict) else p.get("position") or ""
            f = [[pos(p) or "", (p.get("athlete") or {}).get("displayName") or "", "", str(p.get("jersey") or "")] for p in t[:11]]
            o = en_orden(r.get("formation") or "", [(p.get("formationPlace"), x) for p, x in zip(t, f)])
            out[str((r.get("team") or {}).get("id"))] = {"est": "oficial", "fuente": "ESPN", "form": r.get("formation") or "", "f": o or f, "ord": 1 if o else 0}
    return out


def correr(ahora=None):
    ahora = ahora or datetime.now(timezone.utc)
    from reloj import eventos, dia
    J = [g for g in leer("juegos_analisis").get("juegos") or [] if not g.get("sin_hora") and ahora - timedelta(minutes=20) < ini(g["inicio"]) < ahora + timedelta(hours=HORAS.get(g["deporte"], 48))]
    EN, JG, LA = leer("espn_enlaces"), {}, leer("lvbp_abridores")
    EV = eventos(EN)
    for x in leer("jugadores").get("juegos") or []:
        JG[(x["local"], x["visita"], ini(x["inicio"]).astimezone(CCS).date().isoformat())] = x
    antes = leer(SALIDA).get("juegos") or {}
    rep = Reporte()
    tid, ref = {}, {}
    for g in J:
        e = EV.get((g["local"], g["visita"], dia(g)))
        if e:
            v = EN[e[0].split("/")[-1]]
            t = (str(v["tl"]), str(v["tv"]))
            tid[g["id"]], ref[g["id"]] = (t[::-1] if e[1] else t), (e[0], v["ruta"], v["inicio"])
    # formaciones: se guardan 3 h (30 min si el juego está cerca)
    FC = leer(CACHE)
    pedir = {}
    for g in J:
        if g["deporte"] in ("NFL", "NBA", "NHL") and g["id"] in tid:
            vida = timedelta(minutes=25) if ini(g["inicio"]) - ahora < timedelta(hours=3) else timedelta(hours=3)
            for t in tid[g["id"]]:
                k = f'{ref[g["id"]][1]}|{t}'
                if k not in FC or ahora - ini(FC[k]["t"]) > vida:
                    pedir[k] = f'{ESPN}/{ref[g["id"]][1]}/teams/{t}/depthcharts'
    # onces de fútbol que ya deberían estar publicados
    once = {g["id"]: f'{ESPN}/{ref[g["id"]][1]}/summary?event={ref[g["id"]][0].split("/")[-1]}' for g in J
            if g["deporte"] == "Fútbol" and g["id"] in ref and ini(g["inicio"]) - ahora < timedelta(minutes=100)}
    # planteles: una vez al día por equipo, los de juegos más cercanos primero y hasta 250 por corrida
    PL, faltan = leer(PLANTEL), {}
    for g in sorted(J, key=lambda g: ini(g["inicio"])):
        x = JG.get((g["local"], g["visita"], dia(g))) or {}
        ks = ([f'{g["deporte"].lower()}|{x[t]}' for t in ("tl", "tv") if x.get(t)] if g["deporte"] in BEIS
              else [f'{ref[g["id"]][1]}|{t}' for t in tid[g["id"]]] if g["id"] in tid else [])
        for k in ks:
            if (k not in PL or ahora - ini(PL[k]["t"]) > timedelta(hours=20) or len(next(iter(PL[k]["d"].values()), [0] * 3)) < 3) and len(faltan) < 250:
                r, t = k.split("|")
                faltan[k] = (f"https://statsapi.mlb.com/api/v1/teams/{t}/roster?rosterType=fullSeason&season={ahora.year if ahora.month > 8 else ahora.year - 1}"
                             if r.upper() in BEIS else f"{ESPN}/{r}/teams/{t}/roster")
    PN = puestos_nba(ahora) if any(g["deporte"] == "NBA" for g in J) else {}
    dias_nba = sorted({ini(g["inicio"]).astimezone(ET).date() for g in J if g["deporte"] == "NBA"})
    dias_nhl = sorted({ini(g["inicio"]).astimezone(ET).date() for g in J if g["deporte"] == "NHL"})
    with ThreadPoolExecutor(12) as ex:
        fo = dict(zip(pedir, ex.map(bajar, pedir.values())))
        pls = dict(zip(faltan, ex.map(lambda u: plantel(bajar(u)), faltan.values())))
        on = dict(zip(once, ex.map(lambda u: futbol_once(bajar(u)), once.values())))
        nb = {}
        for d, x in zip(dias_nba, ex.map(nba_dia, dias_nba)):
            nb[d] = x or {}
        po = {}
        for x in ex.map(lambda d: bajar(f"{ESPN}/hockey/nhl/scoreboard?dates={d:%Y%m%d}"), dias_nhl):
            for e in (x or {}).get("events") or []:
                for t in e["competitions"][0]["competitors"]:
                    for q in t.get("probables") or []:
                        if q.get("athlete"):
                            po[(e["id"], str(t["id"]))] = [q["athlete"]["displayName"], (q.get("status") or {}).get("name") or "Expected"]
    for k, j in fo.items():
        f = formacion(j)
        if f:
            FC[k] = {"t": ahora.isoformat(timespec="minutes"), "f": f}
    FC = {k: v for k, v in FC.items() if ahora - ini(v["t"]) < timedelta(days=9)}
    for k, p in pls.items():
        if len(p) >= 5:
            PL[k] = {"t": ahora.isoformat(timespec="minutes"), "d": p}
    PL = {k: v for k, v in PL.items() if ahora - ini(v["t"]) < timedelta(days=9)}
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    with open(PLANTEL, "w", encoding="utf-8") as h:
        json.dump(PL, h, ensure_ascii=False, separators=(",", ":"))
    with open(CACHE, "w", encoding="utf-8") as h:
        json.dump(FC, h, ensure_ascii=False, separators=(",", ":"))

    out, cuenta, qbs = {}, {}, {}
    for g in J:
        x = JG.get((g["local"], g["visita"], dia(g))) or {}
        o = {}
        for i, (lado, eq) in enumerate((("l", g["local"]), ("v", g["visita"]))):
            dep, s, dibujo = g["deporte"], None, None
            t = (x.get(lado) or {}).get("tit") or {}
            r = rep.de(dep, eq, g["inicio"]) if dep in ("NBA", "NFL", "NHL") else {}
            D = (FC.get(f'{ref[g["id"]][1]}|{tid[g["id"]][i]}') or {}).get("f") if g["id"] in tid else None
            if dep == "NBA":
                q = nb.get(ini(g["inicio"]).astimezone(ET).date(), {}).get(g["cod"][i])
                s = {**q, "fuente": "NBA", "f": [[p, n, marca(n, r)] for p, n, _ in q["f"]]} if q else D and lado_nba_formacion(D, r)
                if s and s["est"] == "esperada":
                    s["f"] = repartir(s["f"], PN)
            elif dep == "NFL":
                s = D and lado_nfl(D, r)
            elif dep == "NHL":
                s = D and lado_nhl(D, r, po.get((ref[g["id"]][0].split("/")[-1], tid[g["id"]][i])))
            elif dep == "Fútbol" and g["id"] in on:
                s = on[g["id"]].get(tid[g["id"]][i])
            elif dep in BEIS:
                b = LA.get(str(g["mlb"]), {}) if g.get("mlb") else next((b for b in LA.values() if isinstance(b, dict) and b.get("inicio") and n_(b["local"]) == n_(g["local"]) and n_(b["visita"]) == n_(g["visita"])
                          and abs((ini(b["inicio"]) - ini(g["inicio"])).total_seconds()) < 8 * 3600), {})
                k = "local" if lado == "l" else "visita"
                al, sp = (b.get("alineacion") or {}).get(k) or {}, b.get("sp_" + k)
                if al.get("bateadores"):
                    if len(set(al.get("pos") or [])) == 9:   # los nueve puestos completos: se puede dibujar
                        dibujo = [[p, y, "", "", "", f"{q + 1}.º"] for q, (p, y) in enumerate(zip(al["pos"], al["bateadores"]))] + ([["P", sp, ""]] if sp else [])
                    s = {"est": "oficial", "fuente": "MLB", "f": ([["Abridor", sp, ""]] if sp else []) + [[str(q + 1), y, ""] for q, y in enumerate(al["bateadores"])], "falta": al.get("faltan") or []}
            if not s and t.get("xs"):
                s = {"est": "probable", "n": t["n"], "fuente": "", "ult": t.get("ult"), "f": [[p, n, "" if z >= t["n"] else f'{z}/{t["n"]}'] for n, p, z in t["xs"]]}
                if dep in BEIS and len({p for _, p, _ in t["xs"]}) == 9:
                    a = (x.get(lado) or {}).get("abridor")
                    dibujo = [[p, n, ""] for n, p, _ in t["xs"]] + ([["P", a, ""]] if a else [])
            if not s:
                continue
            if "falta" not in s:
                van = {n_(p[1]) for p in s["f"]}
                s["falta"] = [n for n in t.get("fijos") or [] if n_(n) not in van]
            s["falta"] = s["falta"][:6]
            if dibujo:
                s["c"] = dibujo
            kp = f'{dep.lower()}|{x.get("t" + lado)}' if dep in BEIS else f'{ref[g["id"]][1]}|{tid[g["id"]][i]}' if g["id"] in tid else ""
            dor, dat = (PL.get(kp) or {}).get("d") or {}, {n_(k): v for k, v in ((x.get(lado) or {}).get("dat") or {}).items()}
            for k in ("f", "c", "c2"):
                if s.get(k) and not (k == "f" and dep in ("NHL",)):
                    s[k] = vestir(s[k], dor, dat)
            a = (antes.get(g["id"]) or {}).get(lado) or {}
            if s["est"] == "oficial":
                s["t"] = a["t"] if a.get("est") == "oficial" and a.get("t") else ahora.astimezone(CCS).isoformat(timespec="minutes")
            o[lado] = {k: v for k, v in s.items() if v or k in ("est", "f")}
            cuenta[(dep, s["est"])] = cuenta.get((dep, s["est"]), 0) + 1
        if not o:
            continue
        if g["deporte"] == "NFL":
            qbs[f'{g["local"]}|{g["visita"]}|{dia(g)}'] = [next((y[1] for y in (o.get(k) or {}).get("f") or [] if y[0] == "QB"), None) for k in ("l", "v")]
        # NFL: el mariscal que usó el motor contra el que sale en la formación
        ojo = []
        m = next((re.match(r"Mariscales: (.+?) y (.+?)(?: \(ajuste.*)?$", l) for l in g.get("pocas") or [] if l.startswith("Mariscales:")), None)
        if m:
            for lado, nm in (("l", m[1]), ("v", m[2])):
                q = next((y[1] for y in (o.get(lado) or {}).get("f") or [] if y[0] == "QB"), None)
                if q and n_(q) != n_(nm) and n_(ap(q)) != n_(ap(nm)):
                    ojo.append(f"El motor usó a {nm} de mariscal y el que sale es {q}: sus números no valen para este juego.")
        if ojo:
            o["ojo"] = ojo
        out[g["id"]] = o
    # los que ya empezaron se quedan con lo último que se supo (hasta 10 h), para «En vivo» y «Ayer»
    for g in leer("juegos_analisis").get("juegos") or []:
        if g["id"] not in out and g["id"] in antes and not g.get("sin_hora") and ahora - timedelta(hours=10) < ini(g["inicio"]) <= ahora:
            out[g["id"]] = antes[g["id"]]
    with open(SALIDA, "w", encoding="utf-8") as h:
        json.dump({"generado": ahora.astimezone(CCS).isoformat(timespec="minutes"), "mariscales": qbs, "juegos": out}, h, ensure_ascii=False, separators=(",", ":"))
    sin = sum(1 for o in out.values() for k in "lv" if o.get(k) for y in o[k].get("c") or o[k]["f"] if len(y) < 4 or not y[3])
    print(f"planteles: {len(PL)} guardados, {len(pls)} pedidos | jugadores sin dorsal {sin}")
    print(f"alineaciones: {len(out)} de {len(J)} juegos | formaciones pedidas {len(pedir)} | " + ", ".join(f"{d} {e} {n}" for (d, e), n in sorted(cuenta.items())))
    for k, o in out.items():
        for x in o.get("ojo") or []:
            print("  OJO", k, x)


if __name__ == "__main__":
    correr()
