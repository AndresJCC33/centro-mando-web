"""Unir nombres de equipos entre fuentes (The Odds API, ESPN, football-data…) y buscar resultados finales.

Los resultados salen del marcador público de ESPN (datos/resultados.json, lo escribe mercado.py cada media hora)
para NBA, NFL, NCAAF, NCAAB, NHL y fútbol. La LVBP no está en ESPN: sus marcadores siguen saliendo de la vitrina.
"""
import difflib
import json
import os
import re
import unicodedata
from datetime import datetime, timedelta, timezone

DATOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos")
RESULTADOS = os.path.join(DATOS, "resultados.json")
RES_ODDS = os.path.join(DATOS, "resultados_odds.json")   # ligas que ESPN no trae (Suiza): marcadores de The Odds API (precios.py)
QUITAR = {"fc", "cf", "afc", "sc", "ac", "cd", "ud", "club", "de", "the", "1", "sv", "vfb", "vfl", "rc", "ssc", "as", "us",
          "ca", "cs", "sd", "fk", "bk", "if", "aik", "kv", "krc", "rsc", "tsg", "fsv", "spvgg", "calcio"}


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ").replace("st.", "saint").replace("utd", "united").replace("'", "").replace("internazionale", "inter milan").replace("fbbp 01", "bourg peronnas")
    return " ".join(t for t in re.findall(r"[a-z0-9]+", s) if t not in QUITAR)


def parecido(a, b):
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    ta, tb = set(na.split()), set(nb.split())
    if ta <= tb or tb <= ta:
        return 0.9
    return difflib.SequenceMatcher(None, na, nb).ratio()


def _fecha(iso):
    return datetime.fromisoformat(str(iso).replace("Z", "+00:00"))


def unir(local, visita, inicio, candidatos, horas=14, minimo=0.72, parecido=parecido):
    """candidatos: lista de (clave, local, visita, inicio_iso). Devuelve (clave, invertido) del más parecido o None."""
    try:
        ini = _fecha(inicio)
    except ValueError:
        return None
    mejor, puntos = None, 0.0
    for clave, l, v, ini2 in candidatos:
        try:
            if abs((_fecha(ini2) - ini).total_seconds()) > horas * 3600:
                continue
        except ValueError:
            continue
        for inv, (a, b) in ((False, (l, v)), (True, (v, l))):
            pa, pb = parecido(local, a), parecido(visita, b)
            s = min(pa, pb)
            # 15-dic: un lado igual y el otro solo parecido («Inter Milan» / «Internazionale», «1. FC Köln» / «FC Cologne»):
            # en esas horas ese equipo juega un solo partido, así que basta con que el otro lado se parezca algo
            if s < minimo and max(pa, pb) >= 0.9 and s >= 0.4:
                s = minimo + (s - 0.4) * 0.05
            s -= 0.01 if inv else 0
            if s > puntos:
                mejor, puntos = (clave, inv), s
    return mejor if puntos >= minimo - 0.01 else None


def solo_draftkings(dep, partidos, ahora, datos=DATOS):
    """28-dic (Capitals–Oilers): un juego entraba a la página solo con el precio de Pinnacle, y Pinnacle abre tarde los de un equipo que
    jugó anoche (y la NBA, de madrugada). Mientras tanto entran desde ESPN con la línea de DraftKings, como las supercopas.
    partidos: los que ya tienen precio. Devuelve los demás con la forma de precios.json; «_mercado» dice de quién es el precio. Son
    informativos: sin Pinnacle no hay valor ni pick."""
    try:
        with open(os.path.join(datos, "mercado.json"), encoding="utf-8") as f:
            MK = json.load(f)["juegos"]
        with open(os.path.join(datos, "espn_enlaces.json"), encoding="utf-8") as f:
            EN = json.load(f)
    except (OSError, ValueError, KeyError):
        return []
    nom = {}      # número de equipo en ESPN → el nombre que usa la página (Montréal, St Louis)
    for x in EN.values():
        if x.get("deporte") == dep and x.get("n_local") and x.get("tl") and x.get("tv"):
            nom.update({str(x["tl"]): x["n_local"], str(x["tv"]): x["n_visita"]})
    ya, out = [(i, p["local"], p["visita"], p["inicio"]) for i, p in enumerate(partidos)], []
    for g in MK:
        q = g.get("p") or {}
        if g.get("deporte") != dep or g.get("estado") != "pre" or None in (q.get("l"), q.get("v")) or _fecha(g["inicio"]) <= ahora:
            continue
        l, v = nom.get(str(g.get("tl")), g["local"]), nom.get(str(g.get("tv")), g["visita"])
        if unir(l, v, g["inicio"], ya):
            continue
        out.append({"id": f"espn{g['id']}", "inicio": _fecha(g["inicio"]).astimezone(timezone(timedelta(hours=-4))).isoformat(timespec="minutes"),
                    "local": l, "visita": v, "empezado": False, "_mercado": "DraftKings",
                    "lados": [{"nombre": n, "clave": n, "p": q[k], "mejor": None, "casa": None} for n, k in ((l, "l"), (v, "v"))],
                    "hcp": {"linea": g["hcp"]} if g.get("hcp") is not None else None, "tot": {"linea": g["tot"]} if g.get("tot") is not None else None})
    return out


class Marcador(tuple):
    """(local, visita) con una marca: prorroga=True si el partido de fútbol se fue a tiempo extra o penales.
    En ese caso el marcador incluye la prórroga: el 1X2 se califica como empate a los 90' y totales/hándicap quedan nulos."""
    prorroga = False


def _marcador(x, par):
    m = Marcador(par)
    m.prorroga = x.get("deporte") == "Fútbol" and (x.get("detalle") or "").upper() in ("AET", "FT-PENS", "PENS", "AP", "FT-PEN")
    return m


# 23-dic (Andrés): Warriors–Clippers salió «ganado» al minuto de empezar con el marcador de Warriors–Mavericks de la noche
# anterior, porque se aceptaban partidos a 30 h y bastaba con un equipo igual y el otro parecido. Ahora el marcador tiene que
# ser de un partido que empezó a menos de 12 h del nuestro (en ese tiempo un equipo no juega dos veces), el más cercano, y
# ningún juego se califica antes de una hora de haber empezado.
HORAS_RES = 12
ESPERA_RES = timedelta(minutes=60)


def _lejos(a, b):
    return abs((_fecha(a) - _fecha(b)).total_seconds()) / 3600


def al_reves(r, e):
    """¿Nuestro local es la visita en ESPN? En cancha neutral ESPN a veces cambia quién es el local entre el último precio y el final:
    la marca guardada antes no sirve (25-dic: 8 marcadores quedaron volteados). Mandan los números de equipo. e["tl"] = nuestro local."""
    a = str(e.get("tl") or "")
    if a and str(r.get("tl") or "") != str(r.get("tv") or ""):
        if a == str(r.get("tl")):
            return False
        if a == str(r.get("tv")):
            return True
    return bool(e.get("invertido"))


class Resultados:
    """Marcadores finales de ESPN. buscar() devuelve (goles/puntos del local, de la visita) según NUESTRO local."""

    def __init__(self, ruta=RESULTADOS, ahora=None):
        self.ahora = ahora
        try:
            self.r = json.load(open(ruta, encoding="utf-8"))
        except (OSError, ValueError):
            self.r = {}
        if ruta == RESULTADOS:
            try:
                self.r = {**json.load(open(RES_ODDS, encoding="utf-8")), **self.r}
            except (OSError, ValueError):
                pass
        self.por_dep, self.exacto = {}, {}
        for k, x in self.r.items():
            self.por_dep.setdefault(x["deporte"], []).append((k, x["local"], x["visita"], x["inicio"]))
            if x.get("n_local"):
                self.exacto.setdefault((x["deporte"], x["n_local"], x["n_visita"]), []).append(k)

    def _nuestro(self, x, inv):
        """Marcador ordenado como nuestro local/visita."""
        return _marcador(x, (x["gv"], x["gl"]) if inv else (x["gl"], x["gv"]))

    def buscar_exacto(self, deporte, local, visita, inicio):
        """Solo por el enlace guardado antes del juego (sin parecido de nombres). Si los mismos equipos juegan dos días
        seguidos, el partido más cercano a la hora del nuestro."""
        if not self._ya(inicio):
            return None
        ks = [k for k in self.exacto.get((deporte, local, visita), []) if _lejos(self.r[k]["inicio"], inicio) <= HORAS_RES]
        if not ks:
            return None
        x = self.r[min(ks, key=lambda k: _lejos(self.r[k]["inicio"], inicio))]
        return self._nuestro(x, bool(x.get("invertido")))

    def _ya(self, inicio):
        """¿Ya pudo terminar? Antes de una hora de juego no hay marcador final que valga."""
        try:
            ini = _fecha(inicio)
        except ValueError:
            return False
        return (self.ahora or datetime.now(timezone.utc)) >= ini + ESPERA_RES

    def buscar(self, deporte, local, visita, inicio):
        """(puntos de nuestro local, de nuestra visita) o None. Primero por el enlace guardado antes del juego;
        si no, por parecido de nombres (también con local y visita cruzados) y hora (±12 h)."""
        r = self.buscar_exacto(deporte, local, visita, inicio)
        if r is not None or not self._ya(inicio):
            return r
        u = unir(local, visita, inicio, self.por_dep.get(deporte, []), horas=HORAS_RES)
        if not u:
            return None
        return self._nuestro(self.r[u[0]], u[1])
