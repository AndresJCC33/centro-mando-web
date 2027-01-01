"""Datos por jugador desde la API pública de ESPN (gratis): calendario de cada equipo, boxscores de sus últimos
partidos (caché incremental), reportes de lesiones (NBA, NFL, NHL) y titulares de noticias sobre bajas.

La caché vive fuera del repo (carpeta cache_jugadores/, guardada entre corridas con actions/cache): solo se bajan los
partidos nuevos. Formato compacto por partido:
  {"f": fecha ISO, "eq": {team_id: {"st": {estadística de equipo}, "pl": [[id, nombre, pos, titular, {stat: valor}]],
                                    "dnp": [[id, nombre, motivo]]}}}
"""
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
from actualizar import bajar  # noqa: E402
from beisbol import DEPS as BEIS, LIGAS, nombre  # noqa: E402

ESPN = "https://site.api.espn.com/apis/site/v2/sports"
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.environ.get("JUGADORES_CACHE") or os.path.join(RAIZ, "cache_jugadores")
LESIONES = {"NBA": "basketball/nba", "NFL": "football/nfl", "NHL": "hockey/nhl"}
ULTIMOS = {"NBA": 12, "NCAAB": 10, "NFL": 8, "NCAAF": 8, "NHL": 12, "Fútbol": 10, **{d: 60 for d in BEIS}}
STATSAPI = "https://statsapi.mlb.com/api/v1"
HILOS = 8


def _j(url, intentos=3):
    for k in range(intentos):
        try:
            return json.loads(bajar(url, timeout=30))
        except Exception as e:  # noqa: BLE001
            if k == intentos - 1:
                raise
            time.sleep(1.5 * (k + 1))
            last = e  # noqa: F841


def _slug(ruta):
    return ruta.replace("/", "_")


def _num(x):
    try:
        return float(str(x).replace(",", ""))
    except (TypeError, ValueError):
        return None


def _min(x):
    """«21:13» -> 21.2 minutos; «27» -> 27."""
    if x is None:
        return None
    s = str(x)
    if ":" in s:
        a, b = s.split(":")[:2]
        try:
            return int(a) + int(b) / 60
        except ValueError:
            return None
    return _num(s)


class Cache:
    def __init__(self):
        os.makedirs(CACHE, exist_ok=True)
        self.cajas, self.cal = {}, None

    def _ruta(self, nombre):
        return os.path.join(CACHE, nombre)

    def cajas_de(self, ruta):
        if ruta not in self.cajas:
            try:
                self.cajas[ruta] = json.load(open(self._ruta(f"cajas_{_slug(ruta)}.json"), encoding="utf-8"))
            except (OSError, ValueError):
                self.cajas[ruta] = {}
        return self.cajas[ruta]

    def calendarios(self):
        if self.cal is None:
            try:
                self.cal = json.load(open(self._ruta("calendarios.json"), encoding="utf-8"))
            except (OSError, ValueError):
                self.cal = {}
        return self.cal

    def guardar(self):
        lim = (datetime.now(timezone.utc) - timedelta(days=120)).isoformat()
        for ruta, c in self.cajas.items():
            c = {k: v for k, v in c.items() if v.get("f", "") >= lim}
            with open(self._ruta(f"cajas_{_slug(ruta)}.json"), "w", encoding="utf-8") as fh:
                json.dump(c, fh, ensure_ascii=False, separators=(",", ":"))
        if self.cal is not None:
            with open(self._ruta("calendarios.json"), "w", encoding="utf-8") as fh:
                json.dump(self.cal, fh, ensure_ascii=False, separators=(",", ":"))


# ---------------------------------------------------------------- lectura de un boxscore
def _leer_basket(s):
    out = {}
    for tp in (s.get("boxscore") or {}).get("players") or []:
        tid = str((tp.get("team") or {}).get("id"))
        pl, dnp = [], []
        for cat in tp.get("statistics") or []:
            keys = cat.get("keys") or []
            for a in cat.get("athletes") or []:
                at = a.get("athlete") or {}
                pid, nom = str(at.get("id")), at.get("displayName")
                pos = ((at.get("position") or {}).get("abbreviation")) or ""
                st = a.get("stats") or []
                if a.get("didNotPlay") or not st:
                    dnp.append([pid, nom, a.get("reason") or ""])
                    continue
                d = dict(zip(keys, st))
                m = _min(d.get("minutes"))
                if not m:
                    dnp.append([pid, nom, a.get("reason") or ""])
                    continue
                tres = str(d.get("threePointFieldGoalsMade-threePointFieldGoalsAttempted", "0-0")).split("-")[0]
                pl.append([pid, nom, pos, bool(a.get("starter")), {
                    "min": round(m, 1), "pts": _num(d.get("points")), "reb": _num(d.get("rebounds")),
                    "ast": _num(d.get("assists")), "tpm": _num(tres), "stl": _num(d.get("steals")),
                    "blk": _num(d.get("blocks")), "tov": _num(d.get("turnovers"))}])
        out[tid] = {"pl": pl, "dnp": dnp}
    return out


def _leer_futbol_am(s):
    """NFL y NCAAF: pase, carrera y recepción por jugador."""
    out = {}
    for tp in (s.get("boxscore") or {}).get("players") or []:
        tid = str((tp.get("team") or {}).get("id"))
        jug = {}
        for cat in tp.get("statistics") or []:
            nombre = cat.get("name")
            keys = cat.get("keys") or []
            for a in cat.get("athletes") or []:
                at = a.get("athlete") or {}
                pid = str(at.get("id"))
                d = dict(zip(keys, a.get("stats") or []))
                j = jug.setdefault(pid, [pid, at.get("displayName"), "", None, {}])
                st = j[4]
                if nombre == "passing":
                    c_a = str(d.get("completions/passingAttempts", "0/0")).split("/")
                    st.update(pass_cmp=_num(c_a[0]), pass_att=_num(c_a[1]) if len(c_a) > 1 else None,
                              pass_yds=_num(d.get("passingYards")), pass_td=_num(d.get("passingTouchdowns")),
                              ints=_num(d.get("interceptions")))
                elif nombre == "rushing":
                    st.update(rush_att=_num(d.get("rushingAttempts")), rush_yds=_num(d.get("rushingYards")),
                              rush_td=_num(d.get("rushingTouchdowns")))
                elif nombre == "receiving":
                    st.update(rec=_num(d.get("receptions")), rec_yds=_num(d.get("receivingYards")),
                              rec_td=_num(d.get("receivingTouchdowns")), tgt=_num(d.get("receivingTargets")))
        for j in jug.values():   # papel por lo que hizo (ESPN no trae la posición en el boxscore)
            st = j[4]
            j[2] = "QB" if (st.get("pass_att") or 0) >= 5 else (
                "RB" if (st.get("rush_att") or 0) > (st.get("rec") or 0) else ("WR" if st.get("rec") is not None else ""))
        out[tid] = {"pl": [j for j in jug.values() if j[4]], "dnp": []}
    return out


def _leer_hockey(s):
    out = {}
    for tp in (s.get("boxscore") or {}).get("players") or []:
        tid = str((tp.get("team") or {}).get("id"))
        pl = []
        for cat in tp.get("statistics") or []:
            keys = cat.get("keys") or []
            portero = cat.get("name") == "goalies"
            for a in cat.get("athletes") or []:
                at = a.get("athlete") or {}
                d = dict(zip(keys, a.get("stats") or []))
                toi = _min(d.get("timeOnIce"))
                if not toi:
                    continue
                pos = ((at.get("position") or {}).get("abbreviation")) or ("G" if portero else "")
                if portero:
                    st = {"toi": round(toi, 1), "sv": _num(d.get("saves")), "sa": _num(d.get("shotsAgainst")),
                          "ga": _num(d.get("goalsAgainst"))}
                else:
                    g, asis = _num(d.get("goals")) or 0, _num(d.get("assists")) or 0
                    st = {"toi": round(toi, 1), "sog": _num(d.get("shotsTotal")), "g": g, "a": asis, "pts": g + asis,
                          "blk": _num(d.get("blockedShots")), "hits": _num(d.get("hits"))}
                pl.append([str(at.get("id")), at.get("displayName"), pos, None, st])
        out[tid] = {"pl": pl, "dnp": []}
    return out


def _leer_soccer(s):
    out = {}
    for r in s.get("rosters") or []:
        tid = str((r.get("team") or {}).get("id"))
        pl, dnp = [], []
        for p in r.get("roster") or []:
            at = p.get("athlete") or {}
            st = {x.get("name"): x.get("value") for x in p.get("stats") or []}
            pos = p.get("position")
            pos = pos.get("abbreviation") if isinstance(pos, dict) else (pos or "")
            fila = [str(at.get("id")), at.get("displayName"), pos, bool(p.get("starter"))]
            if not st.get("appearances"):
                dnp.append([fila[0], fila[1], "suplente sin jugar"])
                continue
            pl.append(fila + [{"tiros": st.get("totalShots"), "arco": st.get("shotsOnTarget"),
                               "faltas": st.get("foulsCommitted"), "amarillas": st.get("yellowCards"),
                               "rojas": st.get("redCards"), "goles": st.get("totalGoals"), "asist": st.get("goalAssists"),
                               "atajadas": st.get("saves"), "entro": bool(p.get("subbedIn")), "salio": bool(p.get("subbedOut"))}])
        out[tid] = {"pl": pl, "dnp": dnp}
    return out


def _stats_equipo(s):
    out = {}
    for t in (s.get("boxscore") or {}).get("teams") or []:
        tid = str((t.get("team") or {}).get("id"))
        out[tid] = {x.get("name"): _num(x.get("displayValue")) for x in t.get("statistics") or [] if x.get("name")}
    return out


def leer_resumen(s, deporte):
    if deporte in ("NBA", "NCAAB"):
        eq = _leer_basket(s)
    elif deporte in ("NFL", "NCAAF"):
        eq = _leer_futbol_am(s)
    elif deporte == "NHL":
        eq = _leer_hockey(s)
    else:
        eq = _leer_soccer(s)
    ste = _stats_equipo(s)
    for tid, x in eq.items():
        x["st"] = ste.get(tid, {})
    for tid, st in ste.items():
        eq.setdefault(tid, {"pl": [], "dnp": [], "st": st})
    return eq


# ---------------------------------------------------------------- LVBP (statsapi, no está en ESPN)
_LV_TEMP = {}


def lvbp_temporada(hoy, liga="LVBP"):
    """Todos los juegos terminados de la temporada: {team_id: [[pk, fecha, rival, local]]}."""
    if liga not in _LV_TEMP:
        ini = hoy.replace(month=10, day=1) if hoy.month >= 9 else hoy.replace(year=hoy.year - 1, month=10, day=1)
        d = _j(f"{STATSAPI}/schedule?sportId=17&leagueId={LIGAS[liga]['id']}&gameType=R,F,D,L,W&startDate={ini}&endDate={hoy}")
        out = {}
        for x in d.get("dates", []):
            for g in x.get("games", []):
                if (g.get("status") or {}).get("codedGameState") != "F":
                    continue
                h, a = g["teams"]["home"]["team"], g["teams"]["away"]["team"]
                for yo, otro, loc in ((h, a, True), (a, h, False)):
                    out.setdefault(str(yo["id"]), []).append([str(g["gamePk"]), g.get("gameDate") or x["date"], str(otro["id"]), loc])
        for v in out.values():
            v.sort(key=lambda e: e[1])
        _LV_TEMP[liga] = out
    return _LV_TEMP[liga]


def lvbp_proximos(ahora, horas=50, liga="LVBP"):
    hoy = ahora.astimezone(timezone(timedelta(hours=-4))).date()
    d = _j(f"{STATSAPI}/schedule?sportId=17&leagueId={LIGAS[liga]['id']}&startDate={hoy}&endDate={hoy + timedelta(days=2)}"
           "&hydrate=probablePitcher")
    out = []
    for x in d.get("dates", []):
        for g in x.get("games", []):
            ini = datetime.fromisoformat(g["gameDate"].replace("Z", "+00:00"))
            if not (ahora - timedelta(hours=4) <= ini <= ahora + timedelta(hours=horas)):
                continue
            if (g.get("status") or {}).get("codedGameState") in ("F", "D", "C"):
                continue
            if g.get("ifNecessary") == "Y" and ini.astimezone(timezone(timedelta(hours=-4))).date() > hoy:
                continue   # 28-dic: el segundo del comodín solo si hace falta: sale el mismo día
            h, a = (dict(g["teams"][q]["team"], name=nombre(g["teams"][q]["team"]["name"])) for q in ("home", "away"))
            if "Determined" in h["name"] + a["name"]:
                continue   # series por definir

            def abr(lado):
                pp = g["teams"][lado].get("probablePitcher") or {}
                return [str(pp["id"]), pp.get("fullName")] if pp.get("id") else None
            out.append({"id": str(g["gamePk"]), "deporte": liga, "liga": liga, "inicio": g["gameDate"], "ruta": liga.lower(),
                        "local": h["name"], "visita": a["name"], "n_local": h["name"], "n_visita": a["name"],
                        "tl": str(h["id"]), "tv": str(a["id"]), "abr_l": abr("home"), "abr_v": abr("away")})
    return out


def _leer_lvbp(b):
    out = {}
    for lado in ("home", "away"):
        t = b["teams"][lado]
        pl = []
        for pid in t.get("batters") or []:
            p = t["players"].get(f"ID{pid}") or {}
            st = (p.get("stats") or {}).get("batting") or {}
            if not st.get("plateAppearances") or (p.get("position") or {}).get("abbreviation") == "P":
                continue   # un lanzador que batea no es bateador para los props
            orden = str(p.get("battingOrder") or "")
            abre = bool(orden) and orden.endswith("00")
            # 1-ene: «position» es el último puesto que tuvo; el titular cuenta con el primero (salían dos terceras base y ningún central)
            pos = ((p.get("allPositions") or [{}])[0] if abre else {}).get("abbreviation") or (p.get("position") or {}).get("abbreviation") or ""
            pl.append([str(pid), (p.get("person") or {}).get("fullName"), pos, abre, {
                           "hits": _num(st.get("hits")), "tb": _num(st.get("totalBases")), "hr": _num(st.get("homeRuns")),
                           "rbi": _num(st.get("rbi")), "runs": _num(st.get("runs")), "ab": _num(st.get("atBats")),
                           "pa": _num(st.get("plateAppearances")), "kb": _num(st.get("strikeOuts")), "bb": _num(st.get("baseOnBalls"))}])
        for pid in t.get("pitchers") or []:
            p = t["players"].get(f"ID{pid}") or {}
            st = (p.get("stats") or {}).get("pitching") or {}
            if not st:
                continue
            pl.append([str(pid), (p.get("person") or {}).get("fullName"), "P", bool(st.get("gamesStarted")), {
                "k_p": _num(st.get("strikeOuts")), "outs": _num(st.get("outs")), "er": _num(st.get("earnedRuns")),
                "bf": _num(st.get("battersFaced")), "pc": _num(st.get("numberOfPitches"))}])
        bat = (t.get("teamStats") or {}).get("batting") or {}
        out[str(t["team"]["id"])] = {"pl": pl, "dnp": [], "st": {"carreras": _num(bat.get("runs")), "hits": _num(bat.get("hits"))}}
    return out


# ---------------------------------------------------------------- calendario de cada equipo
def calendario(ruta, tid):
    d = _j(f"{ESPN}/{ruta}/teams/{tid}/schedule")
    evs = []
    for e in d.get("events") or []:
        comp = (e.get("competitions") or [{}])[0]
        if ((comp.get("status") or {}).get("type") or {}).get("state") != "post":
            continue
        cs = comp.get("competitors") or []
        yo = next((c for c in cs if str((c.get("team") or {}).get("id")) == str(tid)), None)
        otro = next((c for c in cs if str((c.get("team") or {}).get("id")) != str(tid)), None)
        if not yo or not otro:
            continue
        evs.append([str(e["id"]), e.get("date"), str(otro["team"]["id"]), yo.get("homeAway") == "home"])
    evs.sort(key=lambda x: x[1])
    return evs


def repetidos(c):
    """Béisbol: una hoja guardada antes del 1-ene con dos titulares en el mismo puesto se vuelve a bajar."""
    return not c.get("p0") and any(len(xs) != len(set(xs)) for xs in ([p[2] for p in e["pl"] if p[3] and p[2] != "P"] for e in c["eq"].values()))


def actualizar_cache(cache, equipos, deporte_de, ahora, max_nuevos=900):
    """equipos: {(ruta, tid)}; deporte_de: ruta -> deporte. Refresca calendarios (cada 6 h) y baja los boxscores
    que falten de los últimos partidos de cada equipo. Devuelve (calendarios refrescados, partidos nuevos, errores)."""
    cal = cache.calendarios()

    def tope(r):   # cuántos juegos se guardan del calendario de cada equipo
        return max(20, ULTIMOS.get(deporte_de[r], 10))
    viejos = [(r, t) for r, t in equipos
              if (ahora - datetime.fromisoformat(cal.get(f"{r}|{t}", {}).get("t", "2000-01-01T00:00+00:00"))) > timedelta(hours=6)
              or cal.get(f"{r}|{t}", {}).get("tope", 20) < tope(r)]
    errores = []

    def un_cal(rt):
        r, t = rt
        try:
            if r.upper() in BEIS:
                return rt, lvbp_temporada(ahora.astimezone(timezone(timedelta(hours=-4))).date(), r.upper()).get(str(t), [])
            return rt, calendario(r, t)
        except Exception as e:  # noqa: BLE001
            return rt, e

    with ThreadPoolExecutor(HILOS) as ex:
        for (r, t), evs in ex.map(un_cal, viejos):
            if isinstance(evs, Exception):
                errores.append(f"calendario {r} {t}: {type(evs).__name__}")
                continue
            cal[f"{r}|{t}"] = {"t": ahora.isoformat(timespec="minutes"), "ev": evs[-tope(r):], "tope": tope(r)}
    # partidos que faltan, primero los más recientes
    falta = {}
    for r, t in equipos:
        n = ULTIMOS.get(deporte_de[r], 10)
        cj = cache.cajas_de(r)
        for eid, fecha, _, _ in (cal.get(f"{r}|{t}", {}).get("ev") or [])[-n:]:
            if eid not in cj or r.upper() in BEIS and repetidos(cj[eid]):
                falta[(r, eid)] = fecha
    pedir = sorted(falta, key=lambda k: falta[k], reverse=True)[:max_nuevos]

    def un_box(re_):
        r, eid = re_
        try:
            if r.upper() in BEIS:
                return re_, _leer_lvbp(_j(f"{STATSAPI}/game/{eid}/boxscore"))
            s = _j(f"{ESPN}/{r}/summary?event={eid}")
            return re_, leer_resumen(s, deporte_de[r])
        except Exception as e:  # noqa: BLE001
            return re_, e

    nuevos = 0
    with ThreadPoolExecutor(HILOS) as ex:
        for (r, eid), eq in ex.map(un_box, pedir):
            if isinstance(eq, Exception):
                errores.append(f"boxscore {r} {eid}: {type(eq).__name__}")
                continue
            cache.cajas_de(r)[eid] = {"f": falta[(r, eid)], "eq": eq, **({"p0": 1} if r.upper() in BEIS else {})}
            nuevos += 1
    return len(viejos), nuevos, errores


# ---------------------------------------------------------------- lesiones y noticias
ESTADO = {"out": "Fuera", "injured reserve": "Lista de lesionados", "doubtful": "Duda (difícil)",
          "questionable": "Duda", "day-to-day": "Día a día", "probable": "Probable", "suspension": "Suspendido",
          "suspended": "Suspendido", "out for season": "Fuera (temporada)", "physically unable to perform": "Fuera (PUP)",
          "injured reserve - designated for return": "Lesionado (puede volver)"}


def plantel(ruta, tid):
    """Ids de ESPN de los jugadores que HOY están en el equipo (para no contar como baja a uno que ya se fue)."""
    d = _j(f"{ESPN}/{ruta}/teams/{tid}/roster")
    ids = set()
    for a in d.get("athletes") or []:
        for x in (a.get("items") or []) if isinstance(a, dict) and "items" in a else [a]:   # NFL agrupa por posición
            if isinstance(x, dict) and x.get("id"):
                ids.add(str(x["id"]))
    return ids


def sleeper(deporte):
    """Segunda fuente (Sleeper, independiente de ESPN): {nombre: {equipos}} (None = sin equipo)."""
    lg = {"NFL": "nfl", "NBA": "nba"}[deporte]
    d = _j(f"https://api.sleeper.app/v1/players/{lg}")
    out = {}
    for x in d.values():
        nom = x.get("full_name") or " ".join(filter(None, (x.get("first_name"), x.get("last_name"))))
        if nom:
            out.setdefault(nom, set()).add(x.get("team"))   # hay nombres repetidos: se guardan todos los equipos
    return out


def lesiones(deporte):
    """{team_id: [{id, nombre, pos, estado, estado_en, nota, fecha}]} del reporte de ESPN (fuente: RotoWire)."""
    d = _j(f"{ESPN}/{LESIONES[deporte]}/injuries")
    out = {}
    for e in d.get("injuries") or []:
        for x in e.get("injuries") or []:
            at = x.get("athlete") or {}
            tid = str(((at.get("team") or {}).get("id")) or e.get("id"))
            est = str(x.get("status") or "")
            out.setdefault(tid, []).append({
                "id": str(x.get("id") if not at.get("id") else at.get("id")), "nombre": at.get("displayName"),
                "pos": ((at.get("position") or {}).get("abbreviation")) or "", "estado": ESTADO.get(est.lower(), est),
                "estado_en": est, "nota": x.get("shortComment") or "", "fecha": x.get("date")})
    return out


CLAVES_NOTICIA = re.compile(r"\b(injur\w*|out for|ruled out|questionable|doubtful|suspend\w*|surgery|sidelined|"
                            r"will miss|to miss|misses|out with|day-to-day|torn|fractur\w*|concussion|lesi[oó]n\w*|"
                            r"baja\w*|descartad\w*|sancionad\w*)\b", re.I)


def noticias(ruta, tid, ahora, dias=12):
    d = _j(f"{ESPN}/{ruta}/news?team={tid}&limit=15")
    out = []
    for a in d.get("articles") or []:
        tit = a.get("headline") or ""
        pub = a.get("published") or a.get("lastModified") or ""
        try:
            f = datetime.fromisoformat(pub.replace("Z", "+00:00"))
        except ValueError:
            continue
        if f < ahora - timedelta(days=dias):
            continue
        if CLAVES_NOTICIA.search(tit) or CLAVES_NOTICIA.search(a.get("description") or ""):
            out.append({"titulo": tit, "fecha": pub[:16], "desc": (a.get("description") or "")[:220]})
    return out[:4]
