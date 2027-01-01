"""Colores de cada equipo (22-dic, para el diseño): el principal y el alterno que publica ESPN; si ESPN no lo tiene (LVBP y
algunas copas), el color que más se repite en su escudo. Escribe datos/colores.json {nombre: [principal, alterno]}."""
import collections
import colorsys
import io
import json
import os
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beisbol  # noqa: E402
from mercado import DATOS, RUTAS  # noqa: E402

SALIDA = os.path.join(DATOS, "colores.json")
UA = {"User-Agent": "Mozilla/5.0"}


def bajar(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25).read()


def clave(url):
    m = re.search(r"/i/teamlogos/([a-z]+)/500(?:-dark)?/(?:scoreboard/)?([^/.?&]+)\.png", url or "")
    return f"{m.group(1)}/{m.group(2).lower()}" if m else None


# nombres nuestros que no se parecen lo suficiente a los de ESPN
ALIAS = {"Sporting Lisbon": "Sporting CP", "Inter Milan": "Internazionale", "1. FC Köln": "FC Cologne", "FC Copenhagen": "F.C. København",
         "Olympiakos Piraeus": "Olympiacos", "Gazişehir Gaziantep": "Gaziantep FK", "Hearts": "Heart of Midlothian", "Rennes": "Stade Rennais",
         "OB Odense BK": "Odense Boldklub", "Atletico Paranaense": "Athletico-PR", "Atletico Mineiro": "Atlético-MG", "Bragantino-SP": "Red Bull Bragantino",
         "SK Beveren": "Waasland-Beveren", "Grasshopper Zürich": "Grasshoppers", "FC St Gallen": "St. Gallen", "UMass Minutemen": "Massachusetts Minutemen",
         "Sam Houston State Bearkats": "Sam Houston Bearkats", "Southern Mississippi Golden Eagles": "Southern Miss Golden Eagles", "Brondby IF": "Brøndby", "SonderjyskE": "Sønderjyske"}


def completar_escudos(eq, T):
    """Escudos que faltan de equipos que salen en el análisis: se buscan en la lista de su propia liga en ESPN."""
    from emparejar import norm, parecido

    def parece(a, b):
        """Parecido, pero «Grasshopper Zürich» no es «Zürich»: si a un nombre le sobra una palabra larga, no es el mismo."""
        x, y = set(norm(a).split()), set(norm(b).split())
        if x != y and (x <= y or y <= x) and any(len(w) > 3 for w in x ^ y):
            return 0.0
        return parecido(a, b)
    vistos = {}
    for f in ("juegos_analisis.json", "analisis_historial.json"):
        try:
            for g in json.load(open(os.path.join(DATOS, f), encoding="utf-8"))["juegos"]:
                for n in (g["local"], g["visita"]):
                    if n not in eq:
                        vistos.setdefault(n, set()).add(g["liga"])
        except (OSError, ValueError, KeyError):
            pass
    n_ok = 0
    for n, ligas in vistos.items():
        xs = [t for l in ligas for t in T.get(l, [])] or ([t for ts in T.values() for t in ts] if n in ALIAS else [])
        busca = ALIAS.get(n)
        mejor = None
        for t in (xs if not busca else [t for ts in T.values() for t in ts]):
            ns = [t.get(k) for k in ("displayName", "shortDisplayName") if t.get(k)]
            p = (1.0 if busca in ns else 0) if busca else max(parece(n, x) for x in ns)
            if p >= 0.86 and (not mejor or p > mejor[0]):
                mejor = (p, t)
        lg = ((mejor[1].get("logos") or [{}])[0].get("href")) if mejor else None
        if lg:
            eq[n] = lg
            n_ok += 1
            print("  escudo:", n, "→", mejor[1].get("displayName"), round(mejor[0], 2))
    for n, a in ALIAS.items():
        if n in vistos and n not in eq:
            print("  alias sin equipo:", n, "→", a, "| parecidos:", [t["displayName"] for ts in T.values() for t in ts if any(len(w) > 4 and w in norm(t["displayName"]).split() for w in norm(n).split())][:6])
    print("escudos que faltaban:", len(vistos), "| encontrados", n_ok, "| sin escudo", sorted(n for n in vistos if n not in eq)[:60])
    return n_ok


def de_espn():
    out, T = {}, {}

    def una(ruta):
        try:
            d = json.loads(bajar(f"https://site.api.espn.com/apis/site/v2/sports/{ruta}/teams?limit=1000"))
            return [t["team"] for t in d["sports"][0]["leagues"][0]["teams"]]
        except Exception as e:  # noqa: BLE001
            print("colores", ruta, type(e).__name__)
            return []
    with ThreadPoolExecutor(8) as ex:
        for ruta, ts in zip(RUTAS, ex.map(una, list(RUTAS))):
            T[RUTAS[ruta][1]] = ts
            for t in ts:
                cs = [c for c in (t.get("color"), t.get("alternateColor")) if c]
                if not cs:
                    continue
                for l in t.get("logos") or []:
                    k = clave(l.get("href"))
                    if k:
                        out[k] = [f"#{c}" for c in cs]
    return out, T


def del_escudo(url):
    """Color más repetido del escudo, sin blancos, negros ni grises."""
    from PIL import Image
    try:
        im = Image.open(io.BytesIO(bajar(url))).convert("RGBA").resize((80, 80))
    except Exception:  # noqa: BLE001
        return None
    c = collections.Counter()
    for r, g, b, a in im.getdata():
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        if a > 200 and s > 0.35 and v > 0.2:
            c[(r // 24, g // 24, b // 24)] += 1
    if not c:
        return None
    sal, vistos = [], []
    for (r, g, b), _ in c.most_common(30):
        x = (r * 24 + 12, g * 24 + 12, b * 24 + 12)
        if all(sum(abs(p - q) for p, q in zip(x, y)) > 140 for y in vistos):
            vistos.append(x)
            sal.append("#%02x%02x%02x" % tuple(min(255, k) for k in x))
        if len(sal) == 2:
            break
    return sal


def main():
    r_logos = os.path.join(DATOS, "logos.json")
    logos = json.load(open(r_logos, encoding="utf-8"))
    eq = logos["equipos"]
    try:
        viejo = json.load(open(SALIDA, encoding="utf-8"))
    except (OSError, ValueError):
        viejo = {}
    # la lista de equipos de ESPN casi no cambia: se baja una vez al día, o si apareció un equipo sin color
    dia = datetime.now(timezone(timedelta(hours=-4))).date().isoformat()
    # el mismo equipo con otro nombre ya tiene escudo
    otros = {n: eq[a] for n, a in ALIAS.items() if n not in eq and a in eq}
    if otros:
        eq.update(otros)
        with open(r_logos, "w", encoding="utf-8") as f:
            json.dump(logos, f, ensure_ascii=False, separators=(",", ":"))
    try:
        hoy = {n for g in json.load(open(os.path.join(DATOS, "juegos_analisis.json"), encoding="utf-8"))["juegos"] for n in (g["local"], g["visita"])}
    except (OSError, ValueError, KeyError):
        hoy = set()
    nuevos = {n for n in hoy if n not in eq and n not in viejo.get("_sin_escudo", [])}   # 26-dic: uno que aparece a media tarde no espera a mañana
    if viejo.get("_dia") == dia and not nuevos and all(viejo.get(n) == c for n, c in beisbol.COLORES.items()) and all(n in viejo for n in eq if n not in viejo.get("_sin", [])):
        print("colores: al día")
        return
    (E, T), out, faltan = de_espn(), {"_dia": dia}, []
    viejo.update(beisbol.COLORES)      # LIDOM y LMP: los del escudo oficial
    if completar_escudos(eq, T):
        with open(r_logos, "w", encoding="utf-8") as f:
            json.dump(logos, f, ensure_ascii=False, separators=(",", ":"))
    for n, u in eq.items():
        c = E.get(clave(u) or "")
        if c:
            out[n] = c
        elif viejo.get(n):
            out[n] = viejo[n]
        else:
            faltan.append((n, u))
    with ThreadPoolExecutor(8) as ex:
        for (n, _), c in zip(faltan, ex.map(lambda x: del_escudo(x[1]), faltan)):
            if c:
                out[n] = c
    out["_sin_escudo"] = sorted(n for n in hoy if n not in eq)
    out["_sin"] = [n for n, _ in faltan if n not in out]
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print("colores:", len(out) - 2, "de", len(eq), "| de ESPN", len(eq) - len(faltan), "| del escudo", sum(1 for n, _ in faltan if n in out))


if __name__ == "__main__":
    main()
