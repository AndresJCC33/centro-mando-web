"""Repetición: pasa el bot por el pasado, vuelta por vuelta, con los datos que había publicados en cada momento.

  python -m centrobet.repeticion --repo ../ [--desde 2026-12-18] [--db repeticion.db] [clave=valor …]

Usa la historia de git del Centro de Mando: en cada vuelta el bot solo ve lo publicado hasta esa hora. Los marcadores se le
muestran cuando el partido ya terminó.
"""
import argparse
import json
import os
import subprocess
import sys
from datetime import timedelta

from . import estadisticas, resultados, tiempo
from .bot import Bot
from .db import Base
from .red import DatosMalos, SinConexion


class LectorGit:
    """Hace de «internet»: entrega cada archivo como estaba en una versión de la página."""
    es_carpeta = True

    def __init__(self, repo):
        self.repo, self.sha, self.ya, self.cache = repo, None, None, {}
        self.finales = {}

    def git(self, *a):
        return subprocess.run(["git", "-C", self.repo, *a], check=True, capture_output=True).stdout

    def versiones(self, desde):
        s = self.git("log", "origin/main" if self._hay("origin/main") else "main", "--reverse", "--format=%H %cI", f"--since={desde}T00:00:00-04:00", "--",
                     "datos/triunfobet.json", "datos/pick_dale.json").decode().split("\n")
        return [(x.split()[0], tiempo.leer(x.split()[1])) for x in s if x]

    def _hay(self, r):
        return subprocess.run(["git", "-C", self.repo, "rev-parse", "-q", "--verify", r], capture_output=True).returncode == 0

    def json(self, ruta, obligatorio=True):
        f = os.path.basename(ruta)[:-5]
        if f in ("analisis_historial", "resultados", "lvbp_abridores"):
            return self._final(f)
        try:
            blob = self.git("rev-parse", f"{self.sha}:{ruta}").decode().strip()
        except subprocess.CalledProcessError:
            if obligatorio:
                raise SinConexion(ruta) from None
            return None
        if self.cache.get(ruta, (None,))[0] != blob:
            try:
                self.cache[ruta] = (blob, json.loads(self.git("cat-file", "blob", blob)))
            except ValueError:
                raise DatosMalos(ruta) from None
        return self.cache[ruta][1]

    def _final(self, f):
        if f not in self.finales:
            self.finales[f] = json.loads(self.git("show", f"{'origin/main' if self._hay('origin/main') else 'main'}:datos/{f}.json"))
        d, tope = self.finales[f], self.ya - timedelta(hours=3, minutes=30)
        pasado = lambda x: (tiempo.leer(x.get("inicio")) or self.ya) <= tope  # noqa: E731
        if f == "analisis_historial":
            return {"juegos": [x for x in d["juegos"] if x.get("res") and pasado(x)]}
        return {k: x for k, x in d.items() if pasado(x)}


def repetir(repo, desde, ruta=":memory:", cambios=None, cada_min=0, ver=False):
    g = LectorGit(repo)
    db = Base(ruta, reloj=lambda: g.ya)
    vs = g.versiones(desde)
    if not vs:
        raise SystemExit("No hay versiones de los datos desde esa fecha")
    g.sha, g.ya = vs[0]
    if cambios:
        db.cambiar_config(cambios)
    bot, antes, n = Bot(db, lector=g), None, 0
    # al final, dos días más para que se liquiden las últimas con los marcadores que ya hay
    fin = tiempo.ahora()
    for sha, t in [*vs, (vs[-1][0], max(fin, vs[-1][1]))]:
        if antes and cada_min and tiempo.minutos(antes, t) < cada_min:
            continue
        g.sha, g.ya, antes = sha, t, t
        R = bot.ciclo()
        n += 1
        if ver and (R["simuladas"] or R["liquidadas"]):
            print(tiempo.iso(t)[:16], R, flush=True)
    return db, bot, n


def main(a):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo", default=os.path.dirname(resultados.__file__) + "/../..")
    p.add_argument("--desde", default="2026-12-18")
    p.add_argument("--db", default=":memory:")
    p.add_argument("--ver", action="store_true")
    p.add_argument("cambios", nargs="*")
    x = p.parse_args(a)
    db, bot, n = repetir(x.repo, x.desde, x.db, dict(c.split("=", 1) for c in x.cambios), ver=x.ver)
    e = estadisticas.calcular(db, 0)
    print(f"{n} vueltas · {db.valor('SELECT COUNT(*) FROM recomendaciones')} picks distintos")
    print(json.dumps({k: e[k] for k in ("resumen", "abiertas", "por_categoria", "por_deporte")}, ensure_ascii=False, indent=1))
    for f in db.filas("SELECT estado, substr(motivo, 1, 60) m, COUNT(*) n FROM recomendaciones GROUP BY 1, 2 ORDER BY 3 DESC LIMIT 25"):
        print(f["n"], f["estado"], f["m"] or "")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
