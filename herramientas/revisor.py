"""Revisor (27-dic-2026, Andrés: «¿cómo evitamos que estos errores sucedan otra vez y aseguramos que todo esté actualizado y bien corrido?»).

Las fallas de la semana tenían algo en común: el proceso terminaba «en verde» y el resultado estaba mal. La guardia mira que los flujos
corran; el revisor mira el RESULTADO: compara lo publicado con la fuente oficial (ESPN, statsapi, GitHub) sin usar el código que lo produjo.
Cada ~15 min (revisor.yml, repo público: gratis):
  1. pasa las revisiones de abajo (cada una devuelve [(clave, texto)] con lo que está mal, y un resumen de lo que miró);
  2. si algo falla, lanza el flujo que lo arregla y vuelve a mirar en la próxima vuelta;
  3. si a la segunda vuelta sigue mal, queda como falla firme: la corrige Claude en su próxima revisión programada (Andrés, 27-dic: «si algo
     falla tienes que arreglarlo eres tú»). A él no se le avisa de las fallas del sistema;
  4. escribe salud.json en la rama «estado» (no en main: así no estorba a la publicación y se ve aunque GitHub Pages se atasque).
Una revisión que no se pudo hacer cuenta como falla, nunca como «todo bien».
python herramientas/revisor.py [--seco]   (--seco: no arregla, no guarda)
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import beisbol  # noqa: E402
DATOS = os.path.join(AQUI, "..", "datos")
CCS = timezone(timedelta(hours=-4))
REPO, PRIV = "AndresJCC33/centro-mando-web", "AndresJCC33/centro-mando-motores"
SITIO = "https://andresjcc33.github.io/centro-mando-web/"
ESTADO = f"https://raw.githubusercontent.com/{REPO}/estado/salud.json"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/"
MLB = "https://statsapi.mlb.com/api/"
LIGAS = {"NBA": "basketball/nba", "NHL": "hockey/nhl", "NFL": "football/nfl"}
GRUPOS = {"football/college-football": "&groups=80", "basketball/mens-college-basketball": "&groups=50"}   # sin esto ESPN da solo los destacados (28-dic: 5 de 36)
NOMBRE = {"soccer/eng.1": "Premier League", "soccer/esp.1": "LaLiga", "soccer/ita.1": "Serie A", "soccer/ger.1": "Bundesliga", "soccer/fra.1": "Ligue 1",
          "soccer/uefa.champions": "Champions League", "soccer/uefa.europa": "Europa League"}


def bajar(url, cab=None, t=20):
    h = {"User-Agent": "Mozilla/5.0", **(cab or {})}
    for i in range(3):          # un tropiezo pasajero de la fuente (503, conexión cortada) no es una falla
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=t) as r:
                return json.loads(r.read())
        except OSError as e:
            if i == 2 or getattr(e, "code", 500) in (400, 401, 403, 404):
                raise
            time.sleep(4 * (i + 1))


def T(s):
    d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=CCS)


def hh(d):
    d = d.astimezone(CCS)
    return f"{d.hour % 12 or 12}:{d.minute:02d} {'am' if d.hour < 12 else 'pm'}"


class Mundo:
    """Todo lo que se mira en una vuelta: lo publicado (datos/) y la fuente. En las pruebas se cambia por datos fijos."""

    def __init__(self, ahora=None, datos=DATOS, bajar=bajar, gh=None):
        self.ahora, self.datos, self.bajar = ahora or datetime.now(timezone.utc), datos, bajar
        self.gh = gh or self._gh
        self._m, self._f = {}, {}
        self.antes, self.tam = {}, {}      # el estado de la vuelta anterior y el tamaño de los historiales

    def d(self, n):
        if n not in self._m:
            with open(os.path.join(self.datos, n + ".json"), encoding="utf-8") as f:
                self._m[n] = json.load(f)
        return self._m[n]

    def _gh(self, ruta, repo=REPO, cuerpo=None):
        tok = os.environ.get("GITHUB_TOKEN", "") if repo == REPO else os.environ.get("MOTORES_TOKEN", "")
        req = urllib.request.Request(f"https://api.github.com/repos/{repo}/{ruta}", data=None if cuerpo is None else json.dumps(cuerpo).encode(),
                                     headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"}, method="GET" if cuerpo is None else "POST")
        with urllib.request.urlopen(req, timeout=30) as r:
            b = r.read()
            return json.loads(b) if b else {}

    def vence(self):
        """Cuándo vence el permiso con el que la guardia lanza los motores del repositorio privado (GitHub lo dice en cada respuesta)."""
        req = urllib.request.Request(f"https://api.github.com/repos/{PRIV}", headers={"Authorization": f"Bearer {os.environ.get('MOTORES_TOKEN', '')}"})
        with urllib.request.urlopen(req, timeout=20) as r:
            v = r.headers.get("github-authentication-token-expiration")
        return datetime.strptime(v[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc) if v else None

    def minutos(self):
        import guardia as G
        if "min" not in self._f:
            self._f["min"] = G.minutos_privado(self.ahora)
        return self._f["min"]

    def local(self):
        return self.ahora.astimezone(CCS)

    def dia(self, n=0):
        return (self.local() + timedelta(days=n)).date().isoformat()

    def juegos(self):
        """Los de la página: los de ahora y las fotos de ayer y de hoy. {id: juego}"""
        if "j" not in self._f:
            J = {}
            for n in (-1, 0):
                try:
                    J.update({k: f["g"] for k, f in self.d("dias/" + self.dia(n))["juegos"].items()})
                except (OSError, ValueError):
                    pass
            J.update({g["id"]: g for g in self.d("juegos_analisis")["juegos"]})
            self._f["j"] = J
        return self._f["j"]

    def enlace(self, i):
        return self.d("vivo_enlaces")["juegos"].get(i, "").lstrip("!")

    def espn(self, ruta, n):
        """Los eventos de una liga un día de Caracas. ESPN los agrupa por día del Este, que en invierno va una hora detrás: los de 12 a 1 de
        la madrugada están en el día anterior (2-ene: Wellington–Newcastle Jets, 12:00 am; el revisor no lo veía terminar)."""
        k = (ruta, n)
        if k not in self._f:
            xs = {}
            for m in (n - 1, n):
                for e in self.bajar(f"{ESPN}{ruta}/scoreboard?dates={self.dia(m).replace('-', '')}&limit=300{GRUPOS.get(ruta, '')}").get("events") or []:
                    if T(e["date"]).astimezone(CCS).date().isoformat() == self.dia(n):
                        xs[str(e["id"])] = e
            self._f[k] = xs
        return self._f[k]

    def lvbp(self, n):
        if ("lvbp", n) not in self._f:
            xs = []      # 1-ene: las tres ligas de invierno, cada juego con la suya; día de Caracas (en México los de la noche)
            for dep, l in beisbol.LIGAS.items():
                for m in (n, n - 1) if dep == "LMP" else (n,):
                    d = self.bajar(f"{MLB}v1/schedule?sportId=17&leagueId={l['id']}&date={self.dia(m)}&hydrate=lineups,linescore")
                    xs += [dict(g, dep=dep) for x in d.get("dates") or [] for g in x["games"]
                           if "Determined" not in g["teams"]["home"]["team"]["name"] + g["teams"]["away"]["team"]["name"]
                           and (dep != "LMP" or T(g["gameDate"]).astimezone(CCS).date().isoformat() == self.dia(n))]
            self._f["lvbp", n] = xs
        return self._f["lvbp", n]


# ------------------------------------------------------------------ las revisiones: devuelven (resumen, [(clave, texto, flujo que lo arregla)])
LIMITES = {   # archivo: (minutos de día, qué es, flujo). Son el doble de lo normal: si se pasan, algo está parado
    "juegos_analisis": (100, "El análisis de los juegos", "motores_eeuu.yml"), "triunfobet": (45, "Las cuotas de TriunfoBet", "tb_rapido.yml"),
    "pick_dale": (45, "Los picks", "tb_rapido.yml"), "parley": (45, "El parley", "tb_rapido.yml"), "mercado": (100, "El mercado", "mercado.yml"), "jugadores": (160, "Jugadores y bajas", "jugadores.yml"),
    "alineaciones": (45, "Las alineaciones", "tb_rapido.yml"), "reportes": (45, "El reporte de lesiones", "tb_rapido.yml"), "tabla": (130, "Las posiciones", "motores_eeuu.yml"),
    "dk_splits": (100, "El reparto del dinero", "mercado.yml"), "motores_eeuu": (300, "Los motores NFL, NHL y universitario", "motores_eeuu.yml"),
}


def r_datos(m):
    """¿Está al día cada archivo?"""
    mal = []
    if not 7 <= m.local().hour < 23:
        return "De noche no se exige", mal
    for n, (tope, que, wf) in LIMITES.items():
        t = (m.ahora - T(m.d(n)["generado"])).total_seconds() / 60
        if t > tope:
            mal.append((n, f"{que}: sin actualizar desde las {hh(T(m.d(n)['generado']))}", wf))
    t = (m.ahora - T(m.d("precios")["completa"])).total_seconds() / 60
    if t > 240:
        mal.append(("precios", f"Los precios de Pinnacle: sin corrida completa desde las {hh(T(m.d('precios')['completa']))}", None))
    return f"Cuotas de las {hh(T(m.d('triunfobet')['generado']))}, análisis de las {hh(T(m.d('juegos_analisis')['generado']))}", mal


def r_pagina(m):
    """¿Lo que sirve la página es lo último que se guardó? (GitHub Pages puede atascarse)"""
    v = T(m.bajar(f"{SITIO}datos/triunfobet.json?{int(m.ahora.timestamp())}")["generado"])
    g = T(m.d("triunfobet")["generado"])
    mal = [("pages", f"La página muestra datos de las {hh(v)} y ya hay de las {hh(g)}", None)] if (g - v).total_seconds() > 25 * 60 else []
    with open(os.path.join(m.datos, "..", "reloj", "index.html"), encoding="utf-8") as f:
        t = re.search(r'data-g="(\d+)"', f.read(3000))
    if t and 7 <= m.local().hour < 23 and m.ahora.timestamp() - int(t[1]) > 50 * 60:
        mal.append(("reloj", f"El reloj no se rehace desde las {hh(datetime.fromtimestamp(int(t[1]), timezone.utc))}", "tb_rapido.yml"))
    return f"La página sirve lo de las {hh(v)}", mal


def _apodo(n):
    return unicodedata.normalize("NFKD", n or "").encode("ascii", "ignore").decode().lower().split()[-1:]


def _pal(n):
    return {w for w in unicodedata.normalize("NFKD", n or "").encode("ascii", "ignore").decode().lower().split() if len(w) > 3}


def _sin_enlace(m, e):
    """¿El partido de fútbol ya está en la página y solo le falta su enlace con la liga? A la misma hora y con uno de los dos equipos igual."""
    eq = [_pal((x.get("team") or {}).get("displayName")) for x in e["competitions"][0]["competitors"]]
    return any(g["deporte"] == "Fútbol" and not m.enlace(i) and abs((T(g["inicio"]) - T(e["date"])).total_seconds()) < 15 * 60
               and any(x and x in eq for x in (_pal(g["local"]), _pal(g["visita"]))) for i, g in m.juegos().items())


def _por_nombres(J, dep, e):
    """El juego de ESPN entre los de la página cuando todavía no tiene su enlace (se escribe un rato después de entrar)."""
    eq = {x["homeAway"]: _apodo((x.get("team") or {}).get("displayName")) for x in e["competitions"][0]["competitors"]}
    if not all(eq.values()):
        return None
    return next((g for g in J.values() if g["deporte"] == dep and (_apodo(g["local"]), _apodo(g["visita"])) in ((eq["home"], eq["away"]), (eq["away"], eq["home"]))
                 and abs((T(g["inicio"]) - T(e["date"])).total_seconds()) < 14 * 3600), None)


def _hora_nhl(m, g):
    """A qué hora es según la propia NHL, o None. 28-dic: ESPN tenía Jets–Sharks a las 9:00 pm; la liga, Pinnacle y TriunfoBet, a las 8."""
    if "nhl" not in m._f:
        try:
            d = m.bajar(f"https://api-web.nhle.com/v1/schedule/{m.dia(-1)}")
            m._f["nhl"] = [(_apodo(x["homeTeam"]["commonName"]["default"]), _apodo(x["awayTeam"]["commonName"]["default"]), T(x["startTimeUTC"]))
                           for s in d.get("gameWeek") or [] for x in s.get("games") or []]
        except (OSError, KeyError, TypeError, ValueError) as e:      # sin la liga queda lo que diga ESPN
            print("calendario de la NHL:", type(e).__name__)
            m._f["nhl"] = []
    return next((t for l, v, t in m._f["nhl"] if [l, v] == [_apodo(g["local"]), _apodo(g["visita"])] and abs((t - T(g["inicio"])).total_seconds()) < 14 * 3600), None)


def r_calendario(m):
    """¿Están todos los juegos de hoy, a su hora? Contra el calendario oficial."""
    mal, n, sin_cuota = [], 0, 0
    J = m.juegos()
    por = {m.enlace(i): g for i, g in J.items() if m.enlace(i)}
    # 28-dic: un juego entra a la página con su precio. Si los precios completos son de hace rato, eso es lo que hay que pedir
    comp = m.d("precios").get("completa")
    arregla = "precios.yml" if not comp or m.ahora - T(comp) > timedelta(minutes=75) else "actualizar.yml"
    leidos = {str(x.get("id")) for x in m.d("mercado").get("juegos") or []}
    rutas = [(d, r) for d, r in LIGAS.items()] + [(v, k) for k, v in NOMBRE.items()]
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(lambda x: m.espn(x[1], 0), rutas))
    for nom, ruta in rutas:
        for ev, e in m.espn(ruta, 0).items():
            s = e["competitions"][0].get("status") or e["status"]
            if re.search("POSTPONED|CANCEL", s["type"].get("name") or ""):
                continue
            n += 1
            g, eq, t = por.get(f"{ruta}/{ev}") or (_por_nombres(J, nom, e) if nom in LIGAS else None), e.get("shortName") or e.get("name"), T(e["date"])
            if not g:
                clave, wf = "falta", arregla
                if nom in ("NBA", "NHL"):   # 28-dic: entran con la línea de DraftKings (por ESPN) aunque Pinnacle no los haya abierto: no se gastan créditos
                    if t - m.ahora > timedelta(hours=3):
                        if not e["competitions"][0].get("odds"):
                            sin_cuota += 1      # ninguna casa lo ha abierto todavía: no hay nada que mostrar
                            continue
                        clave = "por_entrar"
                    wf = "motores_eeuu.yml" if ev in leidos else "mercado.yml"
                elif _sin_enlace(m, e):     # 2-ene (Troyes–Rennes): se contaba como «falta» y se pedían precios (con créditos) cada hora y media, sin arreglar nada
                    mal.append((f"enlace|{ev}", f"{nom}: {eq}, {hh(t)}, está en la página sin su enlace con la liga", "mercado.yml"))
                    continue
                mal.append((f"{clave}|{ev}", f"{nom}: falta {eq}, {hh(t)}", wf))
                continue
            t = (_hora_nhl(m, g) if nom == "NHL" else None) or t      # en la NHL manda la liga, no ESPN
            if not g.get("sin_hora") and abs((T(g["inicio"]) - t).total_seconds()) > 15 * 60:
                mal.append((f"hora|{ev}", f"{nom}: {eq} es a las {hh(t)} y dice {hh(T(g['inicio']))}", "actualizar.yml"))
    for g0 in m.lvbp(0):
        if re.search("postpon|cancel", g0["status"].get("detailedState") or "", re.I):
            continue
        n += 1
        g, eq = por.get(f"mlb/{g0['gamePk']}"), f"{g0['teams']['home']['team']['name']} – {g0['teams']['away']['team']['name']}"
        if not g:
            mal.append((f"falta|{g0['gamePk']}", f"{g0['dep']}: falta {eq}", "actualizar.yml"))
        elif not g0["status"].get("startTimeTBD") and abs((T(g["inicio"]) - T(g0["gameDate"])).total_seconds()) > 15 * 60:
            mal.append((f"hora|{g0['gamePk']}", f"{g0['dep']}: {eq} es a las {hh(T(g0['gameDate']))} y dice {hh(T(g['inicio']))}", "actualizar.yml"))
    return f"{n} juegos de hoy" + (f"; {sin_cuota} sin cuotas en ninguna casa todavía" if sin_cuota else ""), mal


def _oficiales(m):
    """{enlace: (local, visita, en prórroga)} de los terminados de ayer y de hoy, según la fuente."""
    if "of" in m._f:
        return m._f["of"]
    rutas = sorted({m.enlace(i).rsplit("/", 1)[0] for i in m.juegos() if m.enlace(i) and not m.enlace(i).startswith("mlb/")})
    pares = [(r, n) for r in rutas for n in (-1, 0)]
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda x: m.espn(*x), pares))
    out = {}
    for r, n in pares:
        for ev, e in m.espn(r, n).items():
            c = e["competitions"][0]
            s = (c.get("status") or e["status"])["type"]
            if s.get("state") == "post" and s.get("completed"):
                q = {x["homeAway"]: int(float(x.get("score") or 0)) for x in c["competitors"]}
                out[f"{r}/{ev}"] = (q["home"], q["away"], bool(re.search("AET|PEN", s.get("name") or "")))
    for n in (-1, 0):
        for g in m.lvbp(n):
            if g["status"]["abstractGameState"] == "Final" and not re.search("postpon|suspend|cancel", g["status"].get("detailedState") or "", re.I):
                out[f"mlb/{g['gamePk']}"] = (g["teams"]["home"].get("score"), g["teams"]["away"].get("score"), False)
    m._f["of"] = out
    return out


def _finales(m):
    """Los finales como los lee la página: el historial y, si falta, el marcador publicado."""
    import reloj as R
    viejo, R.DATOS = R.DATOS, m.datos
    try:
        return {x["id"]: x for x in R.con_finales(m.d("analisis_historial")).get("juegos") or [] if x.get("res")}
    finally:
        R.DATOS = viejo


def r_resultados(m):
    """¿Todo juego terminado dice Final, con el marcador correcto?"""
    of, H, mal, n = _oficiales(m), _finales(m), [], 0
    for i, g in m.juegos().items():
        e = m.enlace(i)
        if e not in of:
            continue
        n += 1
        a, b, pro = of[e]
        a, b = (b, a) if m.d("vivo_enlaces")["juegos"][i].startswith("!") else (a, b)
        h = H.get(i)
        if not h:
            mal.append((f"final|{i}", f"{g['local']} – {g['visita']} terminó {a}-{b} y la página no lo sabe", "tb_rapido.yml"))
        elif not (pro or h.get("prorroga")) and list(h["res"]) != [a, b]:
            mal.append((f"marca|{i}", f"{g['local']} – {g['visita']}: el final es {a}-{b} y dice {h['res'][0]}-{h['res'][1]}", "actualizar.yml"))
    return f"{n} juegos terminados entre ayer y hoy", mal


MOTOR = {"NBA": "Motor NBA", **{d: f"Motor {d}" for d in beisbol.DEPS}, "NHL": "Motor NHL", "NFL": "Motor 1 (ratings)", "NCAAF": "Motor NCAAF", "Fútbol": "Motor (Poisson)"}


def _por_jugar(m, horas=None, dep=None):
    return [g for g in m.d("juegos_analisis")["juegos"] if (not dep or g["deporte"] == dep) and not g.get("sin_hora") and T(g["inicio"]) > m.ahora
            and (horas is None or T(g["inicio"]) < m.ahora + timedelta(hours=horas)) and T(g["inicio"]).astimezone(CCS).date().isoformat() == m.dia()]


def _sin_minutos(m, tope):
    """¿Se frenaron los motores privados a propósito? A fin de mes lo que queda de los minutos gratis de GitHub se guarda para la corrida de la mañana de la NBA (guardia.py)."""
    return m.minutos() >= tope


def r_motores(m):
    """¿Corrió cada motor hoy, para todos los juegos, y con números que tengan sentido?"""
    import guardia as G
    mal, priv, xs = [], [], _por_jugar(m)       # priv: lo que hace la corrida de la mañana en el repositorio privado
    for g in xs:
        f = {x["n"]: x["p"] for x in g["fuentes"]}
        if m.local().hour >= 8 and g["deporte"] in MOTOR and MOTOR[g["deporte"]] not in f and "Temporada" not in f:
            (priv if g["deporte"] == "NBA" else mal).append((f"motor|{g['id']}", f"{g['deporte']}: {g['local']} – {g['visita']} no tiene número del motor", "actualizar.yml"))
        for n, p in f.items():
            s = sum(p) if len(p) == 3 else 1
            if any(x is None or not 0 < x < 1 for x in p) or abs(s - 1) > .02:
                mal.append((f"prob|{g['id']}", f"{g['local']} – {g['visita']}: las probabilidades de «{n}» no cuadran", "motores_eeuu.yml"))
    v = T(m.d("vitrina")["generado"].replace(" ", "T"))
    if m.local().hour >= 8 and any(g["deporte"] == "NBA" for g in xs) and v.astimezone(CCS).date().isoformat() != m.dia():
        priv.append(("vitrina", f"El motor NBA no corre desde el {v.day}/{v.month} a las {hh(v)}", "actualizar.yml"))
    if priv and _sin_minutos(m, G.MINUTOS_TOPE_DIA):
        priv = [("sin_minutos|motores", "NBA: hoy no hubo corrida de la mañana: se acabaron los minutos gratis de GitHub del mes", None)]
    return f"{len(xs)} juegos por jugar con su motor; NBA de las {hh(v)}", mal + priv


def r_bajas(m):
    """NBA: ¿el motor ya corrió con la última baja importante? ¿Y el reporte es el último que hay?"""
    import guardia as G
    xs = _por_jugar(m, dep="NBA")
    if not xs:
        return "Sin juegos de NBA por jugar", []
    rep, mal = m.d("reportes"), []
    v = T(m.d("vitrina")["generado"].replace(" ", "T"))
    todos = (rep.get("cambios") or []) + (rep.get("entregas") or [])
    c = G.baja_que_pide_motor(todos, v, m.ahora)
    if c and m.local().hour >= 8 and (m.ahora - max(v, T(c["t"]))).total_seconds() > 50 * 60:   # 28-dic: de madrugada no se corre: la corrida de la mañana lo lee todo
        poco = _sin_minutos(m, G.MINUTOS_TOPE_BAJAS)
        mal.append(("sin_minutos|bajas" if poco else "nba_motor", f"NBA: {c['nombre']} ({c['a'].lower()}) salió a las {hh(T(c['t']))} y el motor es de las {hh(v)}"
                    + (": los minutos de GitHub que quedan son para la corrida de la mañana" if poco else ""), None if poco else "actualizar.yml"))
    if m.local().hour >= 11 and (m.ahora - T(rep["hora_nba"])).total_seconds() > 75 * 60:
        mal.append(("nba_reporte", f"NBA: el último reporte de lesiones leído es de las {hh(T(rep['hora_nba']))}", "tb_rapido.yml"))
    return f"Reporte de las {hh(T(rep['hora_nba']))}; motor de las {hh(v)}", mal


def r_lvbp(m):
    """Béisbol de invierno (LVBP, LIDOM y LMP): ¿se leyeron los abridores que la liga ya publicó, y el motor corrió con ellos? Contra el juego oficial, sin usar lvbp_abridores.py."""
    mal, listos, js = [], 0, m.lvbp(0)
    reg, S = m.d("lvbp_abridores"), m.d("caribe_senal").get("juegos") or {}
    por = {m.enlace(i): g for i, g in m.juegos().items()}
    for g in js:
        pk, st = str(g["gamePk"]), g["status"].get("detailedState") or ""
        eq = f"{g['teams']['home']['team']['name'].split()[0]} – {g['teams']['away']['team']['name'].split()[0]}"
        if re.search("postpon|cancel", st, re.I):
            continue
        r = reg.get(pk) or {}
        jugando = g["status"]["abstractGameState"] != "Preview" and not re.match("Warmup|Pre-Game|Delayed Start", st)
        if jugando:
            if not r.get("sp_local"):
                mal.append((f"lvbp_perdido|{pk}", f"{g['dep']}: {eq} empezó sin que el motor viera a los abridores", None))
            continue
        f = m.bajar(f"{MLB}v1.1/game/{pk}/feed/live")
        bx, jug = f["liveData"]["boxscore"]["teams"], f["gameData"].get("players") or {}
        sp = [(jug.get(f"ID{(bx[k].get('pitchers') or [0])[0]}") or {}).get("fullName") for k in ("home", "away")]
        if not all(sp):
            continue
        listos += 1
        if [r.get("sp_local"), r.get("sp_visita")] != sp:
            mal.append((f"lvbp_abr|{pk}", f"{g['dep']}: {eq} ya tiene abridores ({sp[0]} y {sp[1]}) y no los leímos", "lvbp_abridores.yml"))
            continue
        visto = max(x for x in (r.get("visto"), r.get("cambio_sp"), (r.get("alineacion") or {}).get("cambio")) if x)
        gen = (S.get(pk) or {}).get("generado")
        if (not gen or T(gen) < T(visto)) and (m.ahora - T(visto)).total_seconds() > 10 * 60:   # corre en la misma vuelta que lee a los abridores
            mal.append((f"lvbp_senal|{pk}", f"{g['dep']}: {eq} tiene abridores desde las {hh(T(visto))} y el motor no ha corrido con ellos", "lvbp_abridores.yml"))
        elif gen and (m.ahora - T(gen)).total_seconds() > 25 * 60 and not (por.get(f"mlb/{pk}") or {}).get("abr"):
            mal.append((f"lvbp_pag|{pk}", f"{g['dep']}: el motor corrió con los abridores de {eq} y la página no lo muestra", "motores_eeuu.yml"))
    return f"{len(js)} juegos hoy" + (f", {listos} con abridores publicados" if listos else ", sin abridores publicados todavía" if js else ""), mal


def _ofrece(eventos, g):
    """¿Está este juego en la lista de TriunfoBet? (27-dic: la casa retiró el segundo Caribes–Bravos; eso no es una falla nuestra)"""
    return any(abs((T(e["inicio"]) - T(g["inicio"])).total_seconds()) < 90 * 60 and _pal(e["local"]) & _pal(g["local"]) and _pal(e["visita"]) & _pal(g["visita"]) for e in eventos)


def r_cuotas(m):
    """¿Las cuotas de TriunfoBet son del juego correcto y de antes de empezar? Contra Pinnacle."""
    mal, n, fuera = [], 0, 0
    EV = {str(e["id"]): e for e in m.d("triunfobet")["eventos"]}
    for g in _por_jugar(m, 8):
        tb = g.get("tb")
        if not tb:
            if g["deporte"] in ("NBA", "NFL", *beisbol.DEPS) and not _ofrece(EV.values(), g):
                fuera += 1
            elif g["deporte"] in ("NBA", "NFL", *beisbol.DEPS):
                mal.append((f"sin_tb|{g['id']}", f"{g['deporte']}: {g['local']} – {g['visita']} sin cuota de TriunfoBet", "tb_rapido.yml"))
            continue
        ml = {o["lado"]: o["cuota"] for o in tb["op"] if o["m"] in ("ml", "1x2")}
        e = EV.get((tb.get("url") or "").rsplit("/", 1)[-1])
        if e and e.get("ml") and ml.get("l"):
            n += 1
            if any(a and b and abs(a / b - 1) > .15 for a, b in ((ml.get("l"), e["ml"][0]), (ml.get("v"), e["ml"][-1]))) and \
                    any(a and b and abs(a / b - 1) > .15 for a, b in ((ml.get("l"), e["ml"][-1]), (ml.get("v"), e["ml"][0]))):
                mal.append((f"tb_vieja|{g['id']}", f"{g['local']} – {g['visita']}: la cuota de TriunfoBet de la tarjeta no es la de ahora", "tb_rapido.yml"))
        p = next((x["p"] for x in g["fuentes"] if x["n"].startswith("Mercado") and "TriunfoBet" not in x["n"]), None)
        if p and ml.get("l") and ml.get("v"):
            inv = [1 / ml[k] for k in ("l", "e", "v") if ml.get(k)]
            if len(inv) == (3 if g.get("tres") else 2) and abs(inv[0] / sum(inv) - p[0]) > .12:
                mal.append((f"tb_rara|{g['id']}", f"{g['local']} – {g['visita']}: TriunfoBet le da {inv[0] / sum(inv) * 100:.0f} % al local y Pinnacle {p[0] * 100:.0f} %", None))
    for g in _por_jugar(m, 2):
        t = (g.get("pin_t") or {}).get("ml")
        if t and (m.ahora - T(t)).total_seconds() > 4 * 3600:
            mal.append((f"pin|{g['id']}", f"{g['local']} – {g['visita']}: el precio de Pinnacle es de las {hh(T(t))}", None))
    return f"{n} juegos con su cuota de ahora" + (f"; TriunfoBet no ofrece {fuera}" if fuera else ""), mal


def r_picks(m):
    """¿Hay picks activos de juegos ya empezados, o terminados sin calificar?"""
    of, mal, H = _oficiales(m), [], m.d("pick_dale")["hist"]
    viv = [h for h in H.values() if h.get("estado") == "vivo"]
    for h in viv:
        if not h.get("sin_hora") and h.get("inicio") and (m.ahora - T(h["inicio"])).total_seconds() > 40 * 60:
            mal.append((f"pick_emp|{h['id']}", f"El pick {h['apuesta']} sigue activo y su juego empezó a las {hh(T(h['inicio']))}", "tb_rapido.yml"))
    for h in H.values():
        if h.get("resultado") == "PENDIENTE" and h.get("tipo") != "jugador" and m.enlace(h.get("juego") or "") in of and (m.ahora - T(h["inicio"])).total_seconds() > 7 * 3600:
            mal.append((f"pick_cal|{h['id']}", f"El pick {h['apuesta']} no se ha calificado y su juego terminó", "actualizar.yml"))
    return f"{len(viv)} picks activos", mal


FLUJOS = {"actualizar.yml": "Datos de la página", "motores_eeuu.yml": "Motores y análisis", "tb_rapido.yml": "TriunfoBet", "precios.yml": "Precios de Pinnacle", "mercado.yml": "Mercado",
          "jugadores.yml": "Jugadores y bajas", "lvbp_abridores.yml": "Abridores y motor de béisbol", "pickdale_prueba.yml": "Pick Dale", "ojo.yml": "La comprobación en pantalla", "pruebas.yml": "Las pruebas del código"}
FLUJOS_PRIV = {"correr_todo.yml": "Los motores", "nba_bajas.yml": "El motor NBA", "cartelera_auto.yml": "La cartelera"}


def r_procesos(m):
    """¿La última corrida de cada proceso salió bien, también por dentro? (hay pasos que «si fallan, siguen» y la corrida sale en verde)"""
    mal = []

    def uno(x):
        repo, wf, nom = x
        rs = m.gh(f"actions/workflows/{wf}/runs?per_page=8&branch=main", repo).get("workflow_runs") or []
        r = next((q for q in rs if q["status"] == "completed" and q["conclusion"] not in ("cancelled", "skipped")), None)
        if not r:
            return []
        if r["conclusion"] != "success":
            return [(f"{'flujo' if repo == REPO else 'motor_caido'}|{wf}", f"{nom}: la última corrida falló a las {hh(T(r['created_at']))}", wf if repo == REPO and wf != "pruebas.yml" else None)]
        if repo != REPO:
            return []
        malos = [a for j in m.gh(f"actions/runs/{r['id']}/jobs", repo).get("jobs") or [] for a in m.gh(f"check-runs/{j['id']}/annotations", repo) or [] if a.get("annotation_level") == "failure"]
        return [(f"paso|{wf}", f"{nom}: un paso falló por dentro a las {hh(T(r['created_at']))}", wf)] if malos else []
    xs = [(REPO, k, v) for k, v in FLUJOS.items()] + ([(PRIV, k, v) for k, v in FLUJOS_PRIV.items()] if os.environ.get("MOTORES_TOKEN") or m.gh != m._gh else [])

    def seguro(x):
        try:
            return uno(x)
        except urllib.error.HTTPError as e:
            if e.code == 404:   # flujo que todavía no existe
                return []
            raise
    with ThreadPoolExecutor(6) as ex:
        for r in ex.map(seguro, xs):
            mal += r
    g = m.gh("actions/workflows/guardia.yml/runs?per_page=5").get("workflow_runs") or []
    if not any(r["status"] == "in_progress" for r in g) and not (g and (m.ahora - T(g[0]["created_at"])).total_seconds() < 15 * 60):
        mal.append(("guardia", "La guardia que lanza los procesos está parada", "guardia.yml"))
    return f"{len(xs) + 1} procesos", mal


def r_vigia(m):
    """El que manda los avisos de TriunfoBet y de final de juego (otro repositorio)."""
    t = T(m.bajar(f"https://raw.githubusercontent.com/AndresJCC33/medidor-cloudbet/main/datos/vivo.json?{int(m.ahora.timestamp())}")["t"])
    return f"Última señal a las {hh(t)}", [("vigia", f"El que manda los avisos no da señales desde las {hh(t)}", None)] if (m.ahora - t).total_seconds() > 45 * 60 else []


def r_ojo(m):
    """Lo que vio el navegador (ojo.py) la última vez que abrió la página y el reloj como en el teléfono."""
    o = m.bajar(f"https://raw.githubusercontent.com/{REPO}/ojo/ojo.json?{int(m.ahora.timestamp())}")
    t, mal = T(o["generado"]), [("ojo|" + x["id"], x["txt"], x.get("wf") or "ojo.yml") for x in o["fallas"]]
    if 9 <= m.local().hour < 23 and (m.ahora - t).total_seconds() > 5 * 3600:
        mal.append(("ojo_viejo", f"Nadie abre la página para comprobarla desde las {hh(t)}", "ojo.yml"))
    return f"Abierta a las {hh(t)}: {o['mirado']}", mal


HISTORIALES = {"analisis_historial": "juegos", "pick_dale": "hist", "picks_historial": "picks", "mercado_historial": "juegos", "motores_eeuu_historial": "juegos"}


def r_historial(m):
    """Los historiales solo crecen. Muchos procesos publican a la vez: si uno pisa a otro, aquí se nota y se recupera de la versión anterior."""
    mal, antes = [], m.antes.get("tam") or {}
    for n, k in HISTORIALES.items():
        x, y = len(m.d(n)[k]), antes.get(n) or 0
        m.tam[n] = x
        if y - x > max(10, y * .02):
            mal.append((f"historial|{n}", f"El historial {n} bajó de {y} a {x} registros", None))
            m.tam[n] = y        # la referencia se queda en lo que había
    return f"{m.tam['analisis_historial']:,} juegos y {m.tam['pick_dale'] + m.tam['picks_historial']:,} picks guardados".replace(",", "."), mal


def r_creditos(m):
    """Lo que se acaba o se vence: consultas de cuotas, minutos de GitHub y el permiso para lanzar los motores."""
    c, mal = int(m.d("precios").get("creditos_restantes") or 0), []
    if c < 400:
        mal.append(("creditos", f"Quedan {c} consultas de The Odds API", None))
    import guardia as G
    q, v = m.minutos(), m.vence()
    if q > 1995:
        mal.append(("minutos", f"Se usaron {q:.0f} de los 2.000 minutos de GitHub del mes: los motores privados se frenan", None))
    elif q >= G.MINUTOS_TOPE_BAJAS:   # previsto: la NBA corre una vez al día y lo demás espera; no es una falla
        mal.append(("sin_minutos|mes", f"Se usaron {q:.0f} de los 2.000 minutos de GitHub del mes: lo que queda es para una corrida de la NBA al día", None))
    if v and (v - m.ahora).days < 12:
        mal.append(("permiso", f"El {v.astimezone(CCS):%d/%m} vence el permiso de GitHub que lanza los motores", None))
    miles = lambda x: f"{x:,.0f}".replace(",", ".")  # noqa: E731
    return f"Quedan {miles(c)} consultas de cuotas; motores: {miles(q)} de 2.000 minutos" + (f"; el permiso vence el {v.astimezone(CCS):%d/%m/%Y}" if v else ""), mal


REVISIONES = [("motores", "Motores", r_motores), ("lvbp", "Abridores de béisbol", r_lvbp), ("bajas", "Bajas NBA", r_bajas), ("cuotas", "Cuotas", r_cuotas), ("picks", "Picks", r_picks),
              ("resultados", "Resultados", r_resultados), ("calendario", "Calendario", r_calendario), ("datos", "Datos al día", r_datos), ("pagina", "Página y reloj", r_pagina),
              ("procesos", "Procesos", r_procesos), ("ojo", "Vista en pantalla", r_ojo), ("historial", "Historial", r_historial), ("vigia", "Avisos", r_vigia), ("creditos", "Créditos y permisos", r_creditos)]


def revisar(m, revisiones=REVISIONES):
    puntos, fallas = [], []
    for k, nom, f in revisiones:
        try:
            txt, mal = f(m)
        except Exception as e:  # noqa: BLE001  no poder mirar NO es estar bien
            print(k, type(e).__name__, str(e)[:200])
            txt, mal = "No se pudo revisar", [(f"sin_revisar|{k}", f"{nom}: no se pudo revisar ({type(e).__name__})", None)]
        puntos.append({"k": k, "n": nom, "t": txt})
        fallas += [{"id": i, "k": k, "txt": t, "wf": wf} for i, t, wf in mal]
    return puntos, fallas


# (vueltas seguidas, minutos) antes de contarla como falla de verdad: un juego recién terminado tarda hasta 17 min en publicarse
# 28-dic: un juego recién abierto entra en dos pasos (leer ESPN, armar la tarjeta), uno por vuelta; quedarse sin minutos se dice, pero no hay nada que corregir
PACIENCIA, NORMAL = {"sin_revisar": (3, 30), "lvbp_perdido": (1, 0), "lvbp_abr": (2, 10), "lvbp_senal": (1, 0), "motor_caido": (1, 0),
                     "por_entrar": (4, 45), "enlace": (4, 45), "sin_minutos": (10 ** 6, 0)}, (2, 20)


def sumar(antes, puntos, fallas, ahora):
    """Junta esta vuelta con la anterior: desde cuándo falla cada cosa, qué se arregló sola."""
    t = ahora.astimezone(CCS).isoformat(timespec="minutes")
    A = {f["id"]: f for f in antes.get("fallas") or []}
    out = []
    for f in fallas:
        a = A.pop(f["id"], None) or {}
        f.update(desde=a.get("desde") or t, veces=(a.get("veces") or 0) + 1, lanzado=a.get("lanzado"))
        v, mi = PACIENCIA.get(f["id"].split("|")[0], NORMAL)
        f["firme"] = f["veces"] >= v and (ahora - T(f["desde"])).total_seconds() >= (mi - 1) * 60
        out.append(f)
    hechas = [h for h in antes.get("hechas") or [] if T(h["hasta"]) > ahora - timedelta(days=7)]
    hechas += [{"k": a["k"], "txt": a["txt"], "desde": a["desde"], "hasta": t} for a in A.values() if a.get("firme")]
    vueltas = [v for v in antes.get("vueltas") or [] if T(v) > ahora - timedelta(hours=24)] + [t]
    for p in puntos:
        q = [f for f in out if f["k"] == p["k"]]
        p["e"] = "mal" if any(f["firme"] for f in q) else "mira" if q else "ok"
    return {"generado": t, "ok": not any(f["firme"] for f in out), "puntos": puntos, "fallas": out, "hechas": hechas[-60:], "vueltas": vueltas}


def reparar(m, doc):
    """Lanza lo que arregla cada falla (cada flujo una vez por vuelta y no antes de 12 min)."""
    import guardia as G
    for wf in sorted({f["wf"] for f in doc["fallas"] if f.get("wf")}):
        try:
            rs = [r for r in m.gh(f"actions/workflows/{wf}/runs?per_page=3").get("workflow_runs") or []
                  if not G.perdida(r, m.ahora, lambda: m.gh("actions/runs?per_page=50").get("workflow_runs") or [])]
            if any(r["status"] != "completed" for r in rs) or (rs and (m.ahora - T(rs[0]["created_at"])).total_seconds() < 12 * 60):
                continue
            m.gh(f"actions/workflows/{wf}/dispatches", REPO, {"ref": "main"})
            for f in doc["fallas"]:
                if f.get("wf") == wf:
                    f["lanzado"] = doc["generado"]
            print("lanzado para arreglar:", wf)
        except Exception as e:  # noqa: BLE001
            print("no pude lanzar", wf, type(e).__name__)


def guardar(doc, rama="estado", archivo="salud.json"):
    """La rama tiene solo este archivo y un solo commit."""
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, archivo), "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
        g = lambda *a: subprocess.run(["git", *a], cwd=d, check=True, capture_output=True)  # noqa: E731
        g("init", "-q", "-b", rama)
        g("config", "user.name", "centro-mando-bot")
        g("config", "user.email", "actions@users.noreply.github.com")
        g("add", ".")
        g("commit", "-qm", f"{archivo} {doc['generado']}")
        g("push", "-qf", f"https://x-access-token:{os.environ['GITHUB_TOKEN']}@github.com/{REPO}", rama)


def main():
    seco = "--seco" in sys.argv
    m = Mundo()
    try:
        antes = m.gh("contents/salud.json?ref=estado")
        import base64
        antes = json.loads(base64.b64decode(antes["content"]))
    except Exception as e:  # noqa: BLE001
        print("sin estado anterior:", type(e).__name__)
        antes = {}
    m.antes = antes
    doc = sumar(antes, *revisar(m), m.ahora)
    doc["tam"] = m.tam or antes.get("tam") or {}
    for p in doc["puntos"]:
        print(f"{p['e']:5} {p['n']}: {p['t']}")
    for f in doc["fallas"]:
        print("  -", f["txt"], f"({f['veces']} vueltas)")
    if seco:
        return
    reparar(m, doc)
    guardar(doc)


if __name__ == "__main__":
    main()
