"""Líneas de cierre y marcadores de la temporada (NBA, NCAAB, NFL, NCAAF, NHL), para el motor de fuerza (25-dic).

Lee de ESPN los juegos terminados y la última línea de DraftKings que ESPN guarda de cada uno (gratis, sin llave).
Escribe datos/lineas_eeuu.json: {dep: {id: [fecha UTC, id local, id visita, neutral, pts local, pts visita,
hándicap de cierre del local, total de cierre, prob. local sin margen, hándicap de apertura, total de apertura]}} y
"_nombres": {dep: {id: nombre}}.
Uso: python herramientas/lineas_eeuu.py [dias]          últimos días (4 por defecto)
     python herramientas/lineas_eeuu.py desde AAAA-MM-DD [DEP]   para llenar la temporada
"""
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

DATOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "datos")
SALIDA = os.path.join(DATOS, "lineas_eeuu.json")
LIGAS = {"NBA": ("basketball", "nba", ""), "NCAAB": ("basketball", "mens-college-basketball", "&groups=50&limit=500"),
         "NFL": ("football", "nfl", ""), "NCAAF": ("football", "college-football", "&groups=80&limit=300"), "NHL": ("hockey", "nhl", "")}
CASAS = ("draftkings", "espn bet", "caesars", "fanduel", "betmgm", "consensus")


def get(u, n=3):
    for i in range(n):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=25).read())
        except Exception:  # noqa: BLE001
            if i == n - 1:
                return None
            time.sleep(1 + 2 * i)


def _num(x):
    if isinstance(x, dict):
        x = x.get("american") or x.get("alternateDisplayValue") or x.get("value")
    if x is None:
        return None
    t = str(x).strip().lower().lstrip("ou+")
    if t in ("pk", "pick", "even"):
        return 0.0 if t != "even" else 100.0
    try:
        return float(t)
    except ValueError:
        return None


def _prob(l, v):
    q = [100 / (a + 100) if a > 0 else -a / (-a + 100) for a in (l, v)]
    return round(q[0] / sum(q), 4)


def linea(dep, eid):
    """(hándicap local, total, prob. local, hándicap de apertura, total de apertura) de la mejor casa disponible."""
    s, lg, _ = LIGAS[dep]
    d = get(f"https://sports.core.api.espn.com/v2/sports/{s}/leagues/{lg}/events/{eid}/competitions/{eid}/odds?limit=20")
    its = [i for i in (d or {}).get("items") or [] if "live" not in str((i.get("provider") or {}).get("name")).lower()]
    orden = lambda i: next((k for k, c in enumerate(CASAS) if c in str((i.get("provider") or {}).get("name")).lower()), 99)
    for i in sorted(its, key=orden):
        h, a = i.get("homeTeamOdds") or {}, i.get("awayTeamOdds") or {}
        ce = lambda o, k: _num(((o.get("close") or {}).get(k)))
        ap = lambda o, k: _num(((o.get("open") or {}).get(k)))
        hc = ce(h, "pointSpread")
        if hc is None and i.get("spread") is not None:
            hc = float(i["spread"])
        tt = _num((i.get("close") or {}).get("total"))
        if tt is None:
            tt = i.get("overUnder")
        ml, mv = ce(h, "moneyLine") or _num(h.get("moneyLine")), ce(a, "moneyLine") or _num(a.get("moneyLine"))
        p = _prob(ml, mv) if ml and mv and abs(ml) >= 100 and abs(mv) >= 100 else None
        if hc is None and p is None and tt is None:
            continue
        return [hc, tt, p, ap(h, "pointSpread"), _num((i.get("open") or {}).get("total"))]
    return [None] * 5


NOMBRES = {}


def equipos(dep):
    s, lg, _ = LIGAS[dep]
    d = get(f"https://site.api.espn.com/apis/site/v2/sports/{s}/{lg}/teams?limit=1000") or {}
    return {str(t["team"]["id"]): t["team"]["displayName"] for x in d.get("sports") or [] for l in x.get("leagues") or [] for t in l.get("teams") or []}


def terminados(dep, dia):
    s, lg, ex = LIGAS[dep]
    d = get(f"https://site.api.espn.com/apis/site/v2/sports/{s}/{lg}/scoreboard?dates={dia:%Y%m%d}{ex}") or {}
    out = {}
    for e in d.get("events") or []:
        c = (e.get("competitions") or [{}])[0]
        if not ((e.get("status") or {}).get("type") or {}).get("completed") or (e.get("season") or {}).get("type") == 1:
            continue
        q = {x.get("homeAway"): x for x in c.get("competitors") or []}
        for x in q.values():
            t = x.get("team") or {}
            if t.get("id") and t.get("displayName"):
                NOMBRES.setdefault(dep, {})[str(t["id"])] = t["displayName"]
        try:
            out[str(e["id"])] = [e["date"], str(q["home"]["team"]["id"]), str(q["away"]["team"]["id"]), int(bool(c.get("neutralSite"))),
                                 int(q["home"]["score"]), int(q["away"]["score"])]
        except (KeyError, TypeError, ValueError):
            continue
    return out


def actualizar(desde, hasta, deps=None):
    try:
        J = json.load(open(SALIDA, encoding="utf-8"))
    except (OSError, ValueError):
        J = {}
    for dep in deps or LIGAS:
        D, dias = J.setdefault(dep, {}), [desde + timedelta(days=k) for k in range((hasta - desde).days + 1)]
        with ThreadPoolExecutor(6) as ex:
            nue = {}
            for r in ex.map(lambda x: terminados(dep, x), dias):
                nue.update(r)
            falta = [k for k in nue if k not in D or D[k][6:8] == [None, None]]
            for k, l in zip(falta, ex.map(lambda k: linea(dep, k), falta)):
                D[k] = nue[k] + l
        N = J.setdefault("_nombres", {}).setdefault(dep, {})
        N.update(NOMBRES.get(dep) or {})
        if {x for v in D.values() for x in v[1:3]} - set(N):   # equipos sin nombre todavía
            N.update({k: v for k, v in equipos(dep).items() if k not in N})
        print(dep, "juegos", len(D), "nuevos", len(falta), "con hándicap", sum(v[6] is not None for v in D.values()))
    json.dump(J, open(SALIDA, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    h = datetime.now(timezone.utc).date()
    if len(sys.argv) > 2 and sys.argv[1] == "desde":
        actualizar(datetime.fromisoformat(sys.argv[2]).date(), h, sys.argv[3:] or None)
    else:
        actualizar(h - timedelta(days=int(sys.argv[1]) if len(sys.argv) > 1 else 4), h)
