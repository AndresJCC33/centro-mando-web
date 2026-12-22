"""Unir nombres de equipos entre fuentes (The Odds API, ESPN, football-data…) y buscar resultados finales.

Los resultados salen del marcador público de ESPN (datos/resultados.json, lo escribe mercado.py cada media hora)
para NBA, NFL, NCAAF, NCAAB, NHL y fútbol. La LVBP no está en ESPN: sus marcadores siguen saliendo de la vitrina.
"""
import difflib
import json
import os
import re
import unicodedata
from datetime import datetime, timedelta

DATOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos")
RESULTADOS = os.path.join(DATOS, "resultados.json")
QUITAR = {"fc", "cf", "afc", "sc", "ac", "cd", "ud", "club", "de", "the", "1", "sv", "vfb", "vfl", "rc", "ssc", "as", "us",
          "ca", "cs", "sd", "fk", "bk", "if", "aik", "kv", "krc", "rsc", "tsg", "fsv", "spvgg", "calcio"}


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ").replace("st.", "saint").replace("utd", "united").replace("'", "").replace("internazionale", "inter milan")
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


def unir(local, visita, inicio, candidatos, horas=14, minimo=0.72):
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


class Marcador(tuple):
    """(local, visita) con una marca: prorroga=True si el partido de fútbol se fue a tiempo extra o penales.
    En ese caso el marcador incluye la prórroga: el 1X2 se califica como empate a los 90' y totales/hándicap quedan nulos."""
    prorroga = False


def _marcador(x, par):
    m = Marcador(par)
    m.prorroga = x.get("deporte") == "Fútbol" and (x.get("detalle") or "").upper() in ("AET", "FT-PENS", "PENS", "AP", "FT-PEN")
    return m


class Resultados:
    """Marcadores finales de ESPN. buscar() devuelve (goles/puntos del local, de la visita) según NUESTRO local."""

    def __init__(self, ruta=RESULTADOS):
        try:
            self.r = json.load(open(ruta, encoding="utf-8"))
        except (OSError, ValueError):
            self.r = {}
        self.por_dep, self.exacto = {}, {}
        for k, x in self.r.items():
            self.por_dep.setdefault(x["deporte"], []).append((k, x["local"], x["visita"], x["inicio"]))
            if x.get("n_local"):
                self.exacto.setdefault((x["deporte"], x["n_local"], x["n_visita"]), []).append(k)

    def _nuestro(self, x, inv):
        """Marcador ordenado como nuestro local/visita."""
        return _marcador(x, (x["gv"], x["gl"]) if inv else (x["gl"], x["gv"]))

    def buscar_exacto(self, deporte, local, visita, inicio):
        """Solo por el enlace guardado antes del juego (sin parecido de nombres)."""
        try:
            ini = _fecha(inicio)
        except ValueError:
            return None
        for k in self.exacto.get((deporte, local, visita), []):
            x = self.r[k]
            if abs((_fecha(x["inicio"]) - ini).total_seconds()) <= 30 * 3600:
                return self._nuestro(x, bool(x.get("invertido")))
        return None

    def buscar(self, deporte, local, visita, inicio):
        """(puntos de nuestro local, de nuestra visita) o None. Primero por el enlace guardado antes del juego;
        si no, por parecido de nombres (también con local y visita cruzados) y fecha (±30 h)."""
        try:
            ini = _fecha(inicio)
        except ValueError:
            return None
        for k in self.exacto.get((deporte, local, visita), []):
            x = self.r[k]
            if abs((_fecha(x["inicio"]) - ini).total_seconds()) <= 30 * 3600:
                return self._nuestro(x, bool(x.get("invertido")))
        u = unir(local, visita, inicio, self.por_dep.get(deporte, []), horas=30)
        if not u:
            return None
        return self._nuestro(self.r[u[0]], u[1])
