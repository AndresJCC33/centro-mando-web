"""Polymarket: precio y dinero de verdad por juego (21-dic), segunda opinión junto a Kalshi.

Polymarket es un mercado de predicción con API pública y gratis (gamma-api, sin cuenta ni créditos). Cada juego trae un
mercado de ganador: en NBA, NHL, NFL y universitario es de dos lados (un equipo u otro); en fútbol son tres contratos
sí/no (gana el local, empate, gana la visita). El precio (0 a 1) es la probabilidad que le da la gente que opera ahí y
el volumen viene en dólares.

Solo se lee y se muestra como contexto (no cambia ningún pick).
Uso suelto: python herramientas/polymarket.py   (imprime qué juegos del análisis encontró)
"""
import gzip
import json
import os
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from emparejar import unir  # noqa: E402
from beisbol import DEPS as BEIS  # noqa: E402

BASE = "https://gamma-api.polymarket.com"
DATOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos")
EEUU = {"NBA": "nba", "NHL": "nhl", "NFL": "nfl", "NCAAB": "cbb", "NCAAF": "cfb"}
FUTBOL_TAG = "100350"   # etiqueta «soccer» de Polymarket: todas sus ligas de fútbol
ERRORES = []
SPREAD_MAX = 0.10       # si la oferta y la demanda están más separadas, se usa el último precio negociado


def _get(url, intentos=2):
    for i in range(intentos):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=20) as r:
                b = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    b = gzip.decompress(b)
                return json.loads(b.decode("utf-8"))
        except Exception:  # noqa: BLE001
            if i == intentos - 1:
                raise
            time.sleep(1.5 * (i + 1))
    return []


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _lista(x):
    if isinstance(x, list):
        return x
    try:
        return json.loads(x or "[]")
    except ValueError:
        return []


def series_de(juegos):
    """Etiquetas (tag_id) de Polymarket para los deportes que hay en el análisis: una consulta por deporte en vez de
    una por liga (en fútbol hay más de 150 ligas)."""
    deps = {j.get("deporte") for j in juegos}
    try:
        sp = _get(f"{BASE}/sports")
    except Exception as ex:  # noqa: BLE001
        ERRORES.append(f"sports: {type(ex).__name__}: {ex}")
        return []
    out = set()
    if "Fútbol" in deps:
        out.add(FUTBOL_TAG)
    for s in sp:
        if any(EEUU.get(d) == s.get("sport") for d in deps):
            out.update(t for t in str(s.get("tags") or "").split(",") if t and t not in ("1", "100639"))
    return sorted(out)


def _precio(m):
    bid, ask = _num(m.get("bestBid")), _num(m.get("bestAsk"))
    if bid is not None and ask is not None and 0 < ask - bid <= SPREAD_MAX:
        return (bid + ask) / 2
    last = _num(m.get("lastTradePrice"))
    if last:
        return last
    ps = _lista(m.get("outcomePrices"))
    return _num(ps[0]) if ps else None


def _evento(titulo, slug, ms):
    """Mercados de ganador de un juego → {equipos: [a, b], p: {a, b[, empate]}, vol, vol24, ini, slug} o None."""
    ms = [m for m in ms if not m.get("closed")]
    if not ms:
        return None
    ini = str(ms[0].get("gameStartTime") or ms[0].get("endDate") or "").replace(" ", "T")
    if not ini:
        return None
    if ini.endswith("Z"):
        ini = ini[:-1] + "+00:00"
    elif re.search(r"[+-]\d\d$", ini):
        ini += ":00"
    vol = sum(_num(m.get("volume")) or 0 for m in ms)
    vol24 = sum(_num(m.get("volume24hr")) or 0 for m in ms)
    if len(ms) == 1:   # dos lados: los resultados son los equipos
        m = ms[0]
        oc = _lista(m.get("outcomes"))
        p0 = _precio(m)
        if len(oc) != 2 or p0 is None or "Yes" in oc:
            return None
        return {"equipos": oc, "p": {oc[0]: p0, oc[1]: 1 - p0}, "vol": vol, "vol24": vol24, "ini": ini, "slug": slug}
    # fútbol: tres contratos sí/no (gana uno, empate, gana el otro)
    t = re.split(r"\s+vs\.?\s+", str(titulo or ""), maxsplit=1)
    if len(t) != 2:
        return None
    p = {}
    for m in ms:
        q = str(m.get("question") or "")
        pr = _precio(m)
        if pr is None:
            return None
        if re.search(r"\bdraw\b", q, re.I):
            p["empate"] = pr
        else:
            nom = m.get("groupItemTitle") or (re.match(r"Will (.+?) win", q) or [None, None])[1]
            if not nom:
                return None
            p[nom.strip()] = pr
    eq = [x for x in p if x != "empate"]
    if len(eq) != 2 or "empate" not in p:
        return None
    a = eq[0] if eq[0].lower() in t[0].lower() or t[0].lower() in eq[0].lower() else eq[1]
    b = eq[1] if a == eq[0] else eq[0]
    return {"equipos": [a, b], "p": p, "vol": vol, "vol24": vol24, "ini": ini, "slug": slug}


def bajar(etiquetas, horas=96, tope=120):
    """Mercados de ganador que cierran en los próximos 4 días, agrupados por juego. tope: segundos máximos en total
    (es contexto: no debe frenar el análisis)."""
    t0 = time.time()
    ahora = datetime.now(timezone.utc)
    d0, d1 = (ahora - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"), (ahora + timedelta(hours=horas)).strftime("%Y-%m-%dT%H:%M:%SZ")
    por_juego = {}
    for tag in etiquetas:
        if time.time() - t0 > tope:
            ERRORES.append(f"tope de {tope} s: quedaron deportes sin leer")
            break
        for off in range(0, 3000, 500):
            try:
                ms = _get(f"{BASE}/markets?tag_id={tag}&sports_market_types=moneyline&closed=false&limit=500&offset={off}"
                          f"&end_date_min={d0}&end_date_max={d1}")
            except Exception as ex:  # noqa: BLE001
                ERRORES.append(f"{tag}: {type(ex).__name__}: {ex}")
                break
            for m in ms or []:
                ev = (m.get("events") or [{}])[0]
                slug = ev.get("slug") or m.get("slug")
                x = por_juego.setdefault(slug, {"titulo": ev.get("title") or m.get("question"), "ms": {}})
                x["ms"][m.get("id") or m.get("question")] = m
            if len(ms or []) < 500:
                break
    out = []
    for slug, x in por_juego.items():
        r = _evento(x["titulo"], slug, list(x["ms"].values()))
        if r:
            out.append(r)
    return out


def _norm(ps):
    if any(p is None or p <= 0 for p in ps):
        return None
    t = sum(ps)
    return [round(p / t, 4) for p in ps]


def anotar(juegos):
    """Pone j['poly'] en cada juego (que no ha empezado) que está en Polymarket. Devuelve cuántos."""
    ss = series_de(juegos)
    if not ss:
        return 0
    evs = bajar(ss)
    cands = [(i, e["equipos"][0], e["equipos"][1], e["ini"]) for i, e in enumerate(evs)]
    ahora = datetime.now(timezone.utc)
    t = ahora.astimezone().isoformat(timespec="minutes")
    n = 0
    for j in juegos:
        j.pop("poly", None)
        try:
            empezo = datetime.fromisoformat(j["inicio"]) <= ahora
        except (KeyError, ValueError):
            empezo = True
        if j.get("en_juego") or empezo or j.get("sin_hora") or j.get("deporte") in BEIS:
            continue
        r = unir(j["local"], j["visita"], j["inicio"], cands, horas=4, minimo=0.75)
        if not r:
            continue
        e = evs[r[0]]
        a, b = (e["equipos"][1], e["equipos"][0]) if r[1] else (e["equipos"][0], e["equipos"][1])   # a = nuestro local
        ps = [e["p"][a], e["p"]["empate"], e["p"][b]] if "empate" in e["p"] else [e["p"][a], e["p"][b]]
        p = _norm(ps)
        if not p:
            continue
        j["poly"] = {"p": p, "vol": round(e["vol"]), "vol24": round(e["vol24"]), "l": a, "v": b, "slug": e["slug"], "t": t}
        n += 1
    return n


if __name__ == "__main__":
    J = json.load(open(os.path.join(DATOS, "juegos_analisis.json"), encoding="utf-8"))["juegos"]
    t0 = time.time()
    ss = series_de(J)
    print("series:", len(ss), f"{time.time() - t0:.1f}s", flush=True)
    evs = bajar(ss)
    print("juegos en Polymarket:", len(evs), f"{time.time() - t0:.1f}s", "errores:", len(ERRORES), ERRORES[:5], flush=True)
    for e in evs[:8]:
        print("   ", e["equipos"], e["ini"], {k: round(v, 3) for k, v in e["p"].items()}, round(e["vol"]), flush=True)
    n = anotar(J)
    import collections
    tot, con = collections.Counter(j["deporte"] for j in J), collections.Counter(j["deporte"] for j in J if j.get("poly"))
    print("Polymarket:", n, "de", len(J), "juegos |", {d: f"{con[d]}/{tot[d]}" for d in tot})
    for j in [j for j in J if j.get("poly")][:20]:
        k = j["poly"]
        ks = (j.get("kalshi") or {}).get("p")
        print(f"  {j['deporte']:7} {j['local'][:22]:22} vs {j['visita'][:22]:22} | {k['l']} / {k['v']} | p {k['p']} | kalshi {ks} | vol ${k['vol']:,} 24h ${k['vol24']:,}")
    sin = [f"{j['deporte']} {j.get('liga')}: {j['local']} vs {j['visita']}" for j in J if not j.get("poly") and j["deporte"] not in BEIS]
    print("sin Polymarket:", len(sin))
    for s in sin[:30]:
        print("   ", s)
