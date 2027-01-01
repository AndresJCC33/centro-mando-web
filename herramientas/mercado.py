"""Hacia dónde se mueve el mercado, gratis y sin créditos.

Fuente: el marcador público de ESPN (site.api.espn.com), que trae para cada juego la línea de APERTURA y la ACTUAL
de DraftKings (ganador, hándicap y total). Cada corrida guarda además una foto propia de la línea, así se ve también
el movimiento de las últimas horas.

Ojo con la lectura: una línea se mueve por dinero fuerte (apostadores profesionales) o por noticias (lesiones,
alineaciones). Esta fuente no dice cuál de las dos fue; sí dice hacia dónde y cuánto.

Escribe datos/mercado.json (lo que lee la página) y datos/mercado_fotos.json (la foto de cada corrida).
Uso: python herramientas/mercado.py [sondeo]
"""
import difflib
import json
import os
import re
import sys
import unicodedata
import urllib.parse
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
import beisbol  # noqa: E402
from actualizar import bajar, CARACAS, DATOS  # noqa: E402
from emparejar import al_reves  # noqa: E402

ESPN = "https://site.api.espn.com/apis/site/v2/sports"
SALIDA = os.path.join(DATOS, "mercado.json")
RESULTADOS = os.path.join(DATOS, "resultados.json")   # marcadores finales (todos los deportes de ESPN)
LOGOS = os.path.join(DATOS, "logos.json")                # escudos de ligas y equipos (de ESPN) para la página
ENLACES = os.path.join(DATOS, "espn_enlaces.json")    # evento de ESPN -> nuestros nombres (para calificar y para jugadores)
GRUPOS = {"basketball/mens-college-basketball": "&groups=50", "football/college-football": "&groups=80"}
FOTOS = os.path.join(DATOS, "mercado_fotos.json")
# ruta de ESPN -> (deporte de la página, nombre de la liga como en Precios)
RUTAS = {
    "basketball/nba": ("NBA", "NBA"),
    "football/nfl": ("NFL", "NFL"),
    "football/college-football": ("NCAAF", "NCAAF"),
    "basketball/mens-college-basketball": ("NCAAB", "NCAAB"),
    "hockey/nhl": ("NHL", "NHL"),
    "soccer/uefa.champions": ("Fútbol", "Champions League"),
    "soccer/eng.1": ("Fútbol", "Inglaterra · Premier League"),
    "soccer/eng.2": ("Fútbol", "Inglaterra · Championship"),
    "soccer/eng.4": ("Fútbol", "Inglaterra · League Two"),
    "soccer/esp.1": ("Fútbol", "España · LaLiga"),
    "soccer/esp.2": ("Fútbol", "España · LaLiga 2"),
    "soccer/ger.1": ("Fútbol", "Alemania · Bundesliga"),
    "soccer/ger.2": ("Fútbol", "Alemania · 2. Bundesliga"),
    "soccer/ita.1": ("Fútbol", "Italia · Serie A"),
    "soccer/ita.2": ("Fútbol", "Italia · Serie B"),
    "soccer/fra.1": ("Fútbol", "Francia · Ligue 1"),
    "soccer/ned.1": ("Fútbol", "Países Bajos · Eredivisie"),
    "soccer/bel.1": ("Fútbol", "Bélgica · Pro League"),
    "soccer/aut.1": ("Fútbol", "Austria · Bundesliga"),
    "soccer/den.1": ("Fútbol", "Dinamarca · Superliga"),
    "soccer/gre.1": ("Fútbol", "Grecia · Super League"),
    "soccer/arg.1": ("Fútbol", "Argentina · Liga Profesional"),
    "soccer/bra.1": ("Fútbol", "Brasil · Serie A"),
    "soccer/mex.1": ("Fútbol", "México · Liga MX"),
    "soccer/jpn.1": ("Fútbol", "Japón · J1 League"),
    # ligas nuevas del 29-nov (plan 20K): mismos nombres que en precios.py
    "soccer/eng.3": ("Fútbol", "Inglaterra · League One"),
    "soccer/fra.2": ("Fútbol", "Francia · Ligue 2"),
    "soccer/por.1": ("Fútbol", "Portugal · Primeira Liga"),
    "soccer/tur.1": ("Fútbol", "Turquía · Süper Lig"),
    "soccer/sco.1": ("Fútbol", "Escocia · Premiership"),
    "soccer/sui.1": ("Fútbol", "Suiza · Super League"),
    "soccer/ksa.1": ("Fútbol", "Arabia Saudita · Pro League"), "soccer/aus.1": ("Fútbol", "Australia · A-League"),
    "soccer/uefa.europa": ("Fútbol", "Europa League"),
    "soccer/uefa.europa.conf": ("Fútbol", "Conference League"),
    "soccer/eng.fa": ("Fútbol", "Inglaterra · FA Cup"),
    "soccer/esp.copa_del_rey": ("Fútbol", "España · Copa del Rey"),
    "soccer/ger.dfb_pokal": ("Fútbol", "Alemania · DFB-Pokal"),
    "soccer/eng.league_cup": ("Fútbol", "Inglaterra · EFL Cup"),
    "soccer/ita.coppa_italia": ("Fútbol", "Italia · Coppa Italia"),
    "soccer/fra.coupe_de_france": ("Fútbol", "Francia · Coupe de France"),
    # 22-dic: supercopas. The Odds API (Pinnacle) no las trae; ESPN sí (faltó Inter-Lazio en la página)
    "soccer/ita.super_cup": ("Fútbol", "Italia · Supercoppa"),
    "soccer/esp.super_cup": ("Fútbol", "España · Supercopa"),
    "soccer/ger.super_cup": ("Fútbol", "Alemania · Supercopa"),
    "soccer/fra.super_cup": ("Fútbol", "Francia · Supercopa"),
    "soccer/eng.charity": ("Fútbol", "Inglaterra · Community Shield"),
    "soccer/uefa.super_cup": ("Fútbol", "UEFA · Supercopa"),
}
# Umbrales para llamar «fuerte» a un movimiento (puntos de probabilidad del ganador; puntos de hándicap)
FUERTE_P = 0.04
FUERTE_HCP = {"NBA": 1.5, "NFL": 1.5, "NCAAF": 2.0, "NCAAB": 1.5}
RECIENTE_H = 3          # «en las últimas horas»
RECIENTE_P = 0.02


def am_dec(x):
    try:
        v = float(str(x).replace("+", ""))
    except (TypeError, ValueError):
        return None
    if str(x).upper() in ("EVEN", "EV"):
        v = 100
    if -100 < v < 100:
        return None
    return 1 + (v / 100 if v > 0 else 100 / -v)


def sin_margen(decs):
    """Probabilidad justa por el método de potencia (como en Precios)."""
    inv = [1 / d for d in decs]
    if sum(inv) <= 1:
        s = sum(inv)
        return [x / s for x in inv]
    lo, hi = 1.0, 10.0
    for _ in range(60):
        k = (lo + hi) / 2
        if sum(x ** k for x in inv) > 1:
            lo = k
        else:
            hi = k
    return [x ** k for x in inv]


def _linea(s):
    try:
        return float(re.sub(r"^[ou]", "", str(s)))
    except (TypeError, ValueError):
        return None


def _g(d, *ks):
    for k in ks:
        d = d.get(k) if isinstance(d, dict) else None
    return d


def _probs(ml, cual, tres):
    lados = ["home", "away"] + (["draw"] if tres else [])
    decs = [am_dec(_g(ml, l, cual, "odds")) for l in lados]
    if any(d is None for d in decs):
        return None
    p = sin_margen(decs)
    return {"l": round(p[0], 4), "v": round(p[1], 4), **({"e": round(p[2], 4)} if tres else {})}


def leer_evento(ev, deporte, liga):
    comp = (ev.get("competitions") or [{}])[0] or {}
    od = next((x for x in (comp.get("odds") or []) if isinstance(x, dict)), None)
    if not od:
        return None
    eq = {c.get("homeAway"): c.get("team") or {} for c in comp.get("competitors") or [] if isinstance(c, dict)}
    if "home" not in eq or "away" not in eq:
        return None
    ml = od.get("moneyline") if isinstance(od.get("moneyline"), dict) else {}
    tres = deporte == "Fútbol"
    p0, p1 = _probs(ml, "open", tres), _probs(ml, "close", tres)
    ps = od.get("pointSpread") if isinstance(od.get("pointSpread"), dict) else {}
    tt = od.get("total") if isinstance(od.get("total"), dict) else {}
    h0, h1 = _linea(_g(ps, "home", "open", "line")), _linea(_g(ps, "home", "close", "line"))
    t0, t1 = _linea(_g(tt, "over", "open", "line")), _linea(_g(tt, "over", "close", "line"))
    if p1 is None and h1 is None:
        return None
    fav0 = "l" if (od.get("homeTeamOdds") or {}).get("favoriteAtOpen") else "v" if (od.get("awayTeamOdds") or {}).get("favoriteAtOpen") else None
    fav1 = "l" if (od.get("homeTeamOdds") or {}).get("favorite") else "v" if (od.get("awayTeamOdds") or {}).get("favorite") else None
    return {
        "id": ev["id"], "deporte": deporte, "liga": liga, "inicio": ev["date"],
        "estado": _g(comp.get("status") or ev.get("status") or {}, "type", "state"),
        "local": eq["home"].get("displayName"), "visita": eq["away"].get("displayName"),
        "sl": eq["home"].get("abbreviation"), "sv": eq["away"].get("abbreviation"),
        "tl": str(eq["home"].get("id") or ""), "tv": str(eq["away"].get("id") or ""),
        "casa": (od.get("provider") or {}).get("displayName") or (od.get("provider") or {}).get("name"),
        "neutral": bool(comp.get("neutralSite")),
        "p0": p0, "p": p1, "hcp0": h0, "hcp": h1, "tot0": t0, "tot": t1,
        "volteo": bool(fav0 and fav1 and fav0 != fav1),
    }


# ---------------------------------------------------------------- unir con los nombres de la página
def _norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ").replace("st.", "saint").replace("utd", "united").replace("internazionale", "inter milan")
    quitar = {"fc", "cf", "afc", "sc", "ac", "cd", "ud", "club", "de", "the", "1", "sv", "vfb", "vfl", "rc"}
    s = " ".join(t for t in re.findall(r"[a-z0-9]+", s) if t not in quitar)
    s = re.sub(r"^man (?=city$|united$)", "manchester ", s)      # así los escribe DraftKings
    return {"hearts": "heart midlothian", "heart of midlothian": "heart midlothian", "waasland beveren": "beveren", "sk beveren": "beveren"}.get(s, s)


def _parecido(a, b):
    na, nb = _norm(a), _norm(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    ta, tb = set(na.split()), set(nb.split())
    if ta <= tb or tb <= ta:
        return 0.9
    return difflib.SequenceMatcher(None, na, nb).ratio()


def nuestros_juegos():
    """(deporte, fecha, local, visita) de los juegos que muestra la página (análisis y precios)."""
    xs = []
    for ruta, clave in (("juegos_analisis.json", "juegos"),):
        try:
            for g in json.load(open(os.path.join(DATOS, ruta), encoding="utf-8"))[clave]:
                xs.append((g["deporte"], g["inicio"], g["local"], g["visita"]))
        except (OSError, ValueError, KeyError):
            pass
    try:
        for l in json.load(open(os.path.join(DATOS, "precios.json"), encoding="utf-8"))["ligas"]:
            for p in l["partidos"]:
                xs.append((l["deporte"], p["inicio"], p["local"], p["visita"]))
    except (OSError, ValueError, KeyError):
        pass
    return xs


def invertir(j):
    """La página tiene local y visita al revés (cancha neutral): se voltea todo lo de este juego."""
    sw = {"l": "v", "v": "l", "e": "e"}
    j["local"], j["visita"], j["sl"], j["sv"] = j["visita"], j["local"], j["sv"], j["sl"]
    j["tl"], j["tv"] = j.get("tv"), j.get("tl")
    for k in ("p0", "p"):
        if j.get(k):
            j[k] = {sw[x]: v for x, v in j[k].items()}
    for k in ("hcp0", "hcp", "dhcp"):
        if j.get(k) is not None:
            j[k] = -j[k]
    if j.get("hacia"):
        j["hacia"] = sw[j["hacia"]]
    if j.get("serie"):
        j["serie"] = [round(1 - x, 4) for x in j["serie"]]
    if j.get("d3h") is not None:
        j["d3h"] = -j["d3h"]
    j["invertido"] = True


def unir(j, nuestros):
    ini = datetime.fromisoformat(j["inicio"].replace("Z", "+00:00"))
    mejor, puntos = None, 0.0
    for dep, inicio, l, v in nuestros:
        if dep != j["deporte"]:
            continue
        try:
            if abs((datetime.fromisoformat(inicio) - ini).total_seconds()) > 14 * 3600:
                continue
        except ValueError:
            continue
        for inv, (a, b) in ((False, (l, v)), (True, (v, l))):
            s = min(_parecido(j["local"], a), _parecido(j["visita"], b)) - (0.01 if inv else 0)
            if s > puntos:
                mejor, puntos = (l, v, inv), s
    return mejor if puntos >= 0.72 else None


# ---------------------------------------------------------------- lectura del movimiento
def _coherente(p, h):
    if not p or h is None:
        return True
    return not ((p["l"] > 0.55 and h > 0.5) or (p["l"] < 0.45 and h < -0.5))


def lectura(j):
    # La apertura de ESPN a veces viene con local y visita cruzados entre el ganador y el hándicap.
    # Si el favorito según el ganador no es el que da puntos en el hándicap, esa apertura no se usa.
    if j["deporte"] != "Fútbol":
        if not _coherente(j["p0"], j["hcp0"]):
            j.update(p0=None, hcp0=None, tot0=None, apertura_dudosa=True)
        if not _coherente(j["p"], j["hcp"]):
            j["hcp"] = None
    if j["hcp0"] is not None and j["hcp"] is not None and j["p0"] and j["p"]:
        dl, dh = j["p"]["l"] - j["p0"]["l"], j["hcp"] - j["hcp0"]
        if abs(dh) >= 3 and dl * -dh < 0:   # hándicap y ganador se movieron en sentidos opuestos: dato dudoso
            j.update(hcp0=None, apertura_dudosa=True)
    nombres = {"l": j["local"], "v": j["visita"], "e": "el empate"}
    out = {"hacia": None, "dp": 0.0, "fuerte": False, "texto": "", "total": None}
    if j["p0"] and j["p"]:
        d = {k: j["p"][k] - j["p0"][k] for k in j["p"]}
        k = max(d, key=d.get)
        out.update(hacia=k, dp=round(d[k], 4), nombre=nombres[k])
        if d[k] >= FUERTE_P:
            out["fuerte"] = True
    if j["hcp0"] is not None and j["hcp"] is not None:
        dh = j["hcp"] - j["hcp0"]   # hándicap del local: si baja, el mercado va con el local
        out["dhcp"] = round(dh, 2)
        if abs(dh) >= FUERTE_HCP.get(j["deporte"], 99):
            out["fuerte"] = True
            if out["hacia"] is None:
                out.update(hacia="l" if dh < 0 else "v", nombre=nombres["l" if dh < 0 else "v"])
    if j["tot0"] is not None and j["tot"] is not None and j["tot"] != j["tot0"]:
        out["total"] = "sube" if j["tot"] > j["tot0"] else "baja"
        out["dtot"] = round(j["tot"] - j["tot0"], 2)
    if j["p0"] and j["p"]:  # quién era favorito y quién lo es ahora, según el ganador (más fiable que la marca de ESPN)
        f0 = max(("l", "v"), key=lambda k: j["p0"][k])
        f1 = max(("l", "v"), key=lambda k: j["p"][k])
        j["volteo"] = f0 != f1 and abs(j["p"]["l"] - j["p"]["v"]) > 0.02
    else:
        j["volteo"] = False   # sin apertura fiable no se sabe quién era favorito
    if j["volteo"]:
        out["fuerte"] = True
    return out


# ---------------------------------------------------------------- LVBP: el mercado de TriunfoBet (18-dic)
def lvbp_triunfobet(ahora, hoy, fotos, previos, avisos):
    """La LVBP no está en ESPN ni en The Odds API: su mercado sale de TriunfoBet (cuotas públicas, solo lectura).
    Cada corrida (cada 30 min) guarda una foto; la «apertura» es la primera foto nuestra del día (TriunfoBet publica la
    LVBP el mismo día). Devuelve entradas con la misma forma que las de ESPN, así la página las lee igual."""
    import triunfobet as TB
    try:
        analisis = json.load(open(os.path.join(DATOS, "juegos_analisis.json"), encoding="utf-8"))["juegos"]
    except (OSError, ValueError, KeyError):
        return []
    lv = [g for g in analisis if beisbol.es(g["deporte"])]   # 1-ene: también LIDOM y LMP
    if not lv:
        return []
    try:
        evs = TB.bajar(guardar=False, deportes=(76,)).get("eventos") or []
    except Exception as e:  # noqa: BLE001
        avisos.append(f"TriunfoBet béisbol: {type(e).__name__}")
        evs = []
    out = []
    for g in lv:
        ini = datetime.fromisoformat(g["inicio"])
        if (ini.astimezone(CARACAS).date() - hoy).days > 1 or ini < ahora - timedelta(hours=5):
            continue
        e, inv = TB.buscar(g, evs)
        clave = f"tb|{g['local']}|{g['visita']}|{g['inicio'][:10]}" + (f"|{g['doble']}" if g.get("doble") else "")
        if not e or not e.get("ml"):
            v = previos.get(clave)   # ya empezó (TriunfoBet lo quita): queda como estaba justo antes
            if v and ini <= ahora:
                out.append(dict(v, estado="in", congelado=True))
            continue
        a, _, b = e["ml"]
        cl, cv = (b, a) if inv else (a, b)
        pl = round(sin_margen([cl, cv])[0], 4)
        t0 = (e.get("tot") or [{}])[0]
        tot, po = t0.get("linea"), None
        if tot is not None and t0.get("o") and t0.get("u"):
            po = round(sin_margen([t0["o"], t0["u"]])[0], 4)
        fs = fotos.setdefault(clave, {"inicio": ini.astimezone(timezone.utc).isoformat(timespec="minutes"), "f": []})
        fs["f"].append([ahora.isoformat(timespec="minutes"), pl, None, tot, po, cl, cv])
        fs["f"] = fs["f"][-60:]
        f0 = fs["f"][0]
        j = {"id": clave, "deporte": g["deporte"], "liga": g["deporte"], "inicio": g["inicio"], "estado": "pre",
             "local": g["local"], "visita": g["visita"], "n_local": g["local"], "n_visita": g["visita"],
             "casa": "TriunfoBet", "apertura_propia": f0[0],
             "p0": {"l": f0[1], "v": round(1 - f0[1], 4)}, "p": {"l": pl, "v": round(1 - pl, 4)},
             "hcp0": None, "hcp": None, "tot0": f0[3], "tot": tot, "po0": f0[4] if len(f0) > 4 else None, "po": po,
             "ml0": f0[5:7] if len(f0) > 6 else None, "ml": [cl, cv],
             "serie": [x[1] for x in fs["f"]]}
        atras = [x for x in fs["f"] if datetime.fromisoformat(x[0]) <= ahora - timedelta(hours=RECIENTE_H)]
        if atras:
            j["d3h"] = round(pl - atras[-1][1], 4)
        if len(fs["f"]) < 2:   # una sola foto: todavía no hay movimiento que medir
            j.update(p0=None, tot0=None, po0=None, ml0=None)
        j.update(lectura(j))
        # misma línea de total pero el precio del over se movió 3 puntos o más: también es movimiento del total
        if j.get("total") is None and j.get("po0") is not None and j.get("po") is not None and j["tot0"] == j["tot"]:
            dpo = j["po"] - j["po0"]
            if abs(dpo) >= 0.03:
                j["total"] = "sube" if dpo > 0 else "baja"
        j["reciente"] = bool(j.get("d3h") is not None and abs(j["d3h"]) >= RECIENTE_P)
        out.append(j)
    return out


# Escudos que ESPN no tiene (LVBP): TheSportsDB, liga 5112 (Liga Venezolana de Béisbol Profesional)
SPORTSDB = {"LVBP": "5112"}
# ESPN solo da un icono genérico para la NCAA, que en fondo oscuro no se ve: se usa el de TheSportsDB (se comprueba que sea NCAA)
SPORTSDB_FORZAR = {"NCAAB": "4607", "NCAAF": "4479"}


def _sin_tilde(t):
    return "".join(c for c in unicodedata.normalize("NFD", t or "") if unicodedata.category(c) != "Mn").lower()


def escudos_sportsdb(logos, avisos, nuestros):
    """Escudo de la liga y de sus equipos (buscados uno por uno por el nombre que usa la página)."""
    logos["equipos"].update(beisbol.ESCUDOS)      # LIDOM y LMP: los oficiales
    logos["ligas"].update(beisbol.ESCUDO_LIGA)
    logos.setdefault("ligas_osc", {}).update(beisbol.ESCUDO_LIGA_OSC)
    for liga, lid in SPORTSDB.items():
        for clave in ("123", "3"):
            try:
                if liga not in logos["ligas"]:
                    lg = (json.loads(bajar(f"https://www.thesportsdb.com/api/v1/json/{clave}/lookupleague.php?id={lid}")).get("leagues") or [{}])[0] or {}
                    if str(lg.get("idLeague")) == lid and (lg.get("strBadge") or lg.get("strLogo")):
                        logos["ligas"][liga] = lg.get("strBadge") or lg.get("strLogo")
                faltan = sorted({n for (dep, _i, a, b) in nuestros if dep == liga for n in (a, b)} - set(logos["equipos"]))
                n = 0
                for nombre in faltan:
                    r = json.loads(bajar(f"https://www.thesportsdb.com/api/v1/json/{clave}/searchteams.php?t={urllib.parse.quote(nombre)}")).get("teams") or []
                    t = next((t for t in r if str(t.get("idLeague")) == lid or (t.get("strSport") == "Baseball" and "Venezuela" in (t.get("strCountry") or ""))), None)
                    if t and t.get("strBadge"):
                        logos["equipos"][nombre] = t["strBadge"]
                        n += 1
                print(f"TheSportsDB {liga}: escudo de liga {'sí' if liga in logos['ligas'] else 'no'}; equipos nuevos {n} de {len(faltan)}")
                break
            except Exception as e:  # noqa: BLE001
                avisos.append(f"TheSportsDB {liga} ({clave}): {type(e).__name__}")


def escudos_ncaa(logos, avisos):
    for liga, lid in SPORTSDB_FORZAR.items():
        for clave in ("123", "3"):
            try:
                lg = (json.loads(bajar(f"https://www.thesportsdb.com/api/v1/json/{clave}/lookupleague.php?id={lid}")).get("leagues") or [{}])[0] or {}
            except Exception as e:  # noqa: BLE001
                avisos.append(f"TheSportsDB {liga} ({clave}): {type(e).__name__}")
                continue
            url = lg.get("strBadge") or lg.get("strLogo")
            print(f"TheSportsDB {liga}: id {lg.get('idLeague')} «{lg.get('strLeague')}» escudo {'sí' if url else 'no'}")
            if url and str(lg.get("idLeague")) == lid and "NCAA" in (lg.get("strLeague") or "").upper():
                logos["ligas"][liga] = url
                logos.setdefault("ligas_osc", {}).pop(liga, None)
            break


def escudos_fuera_de_temporada(logos, avisos):
    """Ligas sin juegos ahora (MLB hasta 2027): el escudo de la liga y de sus equipos, una sola vez, para la página."""
    for ruta, liga in (("baseball/mlb", "MLB"),):
        if liga in logos["ligas"]:
            continue
        try:
            d = json.loads(bajar(f"{ESPN}/{ruta}/scoreboard"))
            lg = ((d.get("leagues") or [{}])[0] or {}).get("logos") or []
            href = next((x.get("href") for x in lg if "dark" not in (x.get("rel") or [])), None) or (lg[0].get("href") if lg else None)
            osc = next((x.get("href") for x in lg if "dark" in (x.get("rel") or [])), None)
            eqs = 0
            t = json.loads(bajar(f"{ESPN}/{ruta}/teams"))
            for x in (((t.get("sports") or [{}])[0].get("leagues") or [{}])[0].get("teams") or []):
                tm = (x or {}).get("team") or {}
                ls = tm.get("logos") or []
                u = next((y.get("href") for y in ls if "default" in (y.get("rel") or [])), None) or (ls[0].get("href") if ls else None)
                if u and tm.get("displayName"):
                    logos["equipos"][tm["displayName"]] = u
                    eqs += 1
            if href:
                logos["ligas"][liga] = href
            if osc:
                logos.setdefault("ligas_osc", {})[liga] = osc
            print(f"escudos {liga}: liga {'sí' if href else 'no'} (oscuro {'sí' if osc else 'no'}), equipos {eqs}")
        except Exception as e:  # noqa: BLE001
            avisos.append(f"escudos {liga}: {type(e).__name__}")


def correr():
    ahora = datetime.now(timezone.utc)
    hoy = ahora.astimezone(CARACAS).date()
    dias = {(hoy + timedelta(days=k)).isoformat() for k in (0, 1, 2)}
    try:
        fotos = json.load(open(FOTOS, encoding="utf-8"))
    except (OSError, ValueError):
        fotos = {}
    nuestros = nuestros_juegos()
    try:   # la salida anterior: un juego en vivo ya no trae cuotas en ESPN y se conserva tal como estaba antes de empezar
        previos = {g["id"]: g for g in json.load(open(SALIDA, encoding="utf-8"))["juegos"]}
    except (OSError, ValueError, KeyError):
        previos = {}
    try:
        resultados = json.load(open(RESULTADOS, encoding="utf-8"))
    except (OSError, ValueError):
        resultados = {}
    try:
        enlaces = json.load(open(ENLACES, encoding="utf-8"))
    except (OSError, ValueError):
        enlaces = {}
    try:
        logos = json.load(open(LOGOS, encoding="utf-8"))
    except (OSError, ValueError):
        logos = {}
    logos.setdefault("ligas", {})
    logos.setdefault("equipos", {})
    juegos, avisos = [], []
    for ruta, (dep, liga) in RUTAS.items():
        vistos = set()
        # 15-dic: NFL y NCAAF juegan una vez por semana: se mira la semana completa (para mercado, bajas y análisis)
        for k in (range(-2, 9) if dep in ("NFL", "NCAAF") else (-2, -1, 0, 1, 2)):
            f = (hoy + timedelta(days=k)).strftime("%Y%m%d")
            try:
                d = json.loads(bajar(f"{ESPN}/{ruta}/scoreboard?dates={f}&limit=400" + GRUPOS.get(ruta, "")))
            except Exception as e:  # noqa: BLE001
                avisos.append(f"{liga} {f}: {type(e).__name__}")
                continue
            lg = ((d.get("leagues") or [{}])[0] or {}).get("logos") or []
            href = next((x.get("href") for x in lg if "dark" not in (x.get("rel") or [])), None) or (lg[0].get("href") if lg else None)   # la página los pone sobre un círculo blanco
            if href:
                logos["ligas"][liga] = href
            osc = next((x.get("href") for x in lg if "dark" in (x.get("rel") or [])), None)   # para fondo oscuro (cabecera)
            if osc:
                logos.setdefault("ligas_osc", {})[liga] = osc
            for ev in d.get("events", []):
                if ev["id"] in vistos:
                    continue
                vistos.add(ev["id"])
                escudo = {}
                en = enlaces.get(ev["id"]) or {}
                if en.get("n_local"):   # quién es el local para ESPN ahora mismo (el marcador en vivo y el aviso final lo usan)
                    ids = {c.get("homeAway"): str((c.get("team") or {}).get("id") or "") for c in ((ev.get("competitions") or [{}])[0] or {}).get("competitors") or []}
                    en["invertido"] = al_reves({"tl": ids.get("home"), "tv": ids.get("away")}, en)
                for c in ((ev.get("competitions") or [{}])[0] or {}).get("competitors") or []:
                    t = (c or {}).get("team") or {}
                    if t.get("logo") and t.get("displayName"):
                        escudo[t["displayName"]] = t["logo"]
                        logos["equipos"][t["displayName"]] = t["logo"]
                r = marcador_final(ev, dep, liga, ruta)
                if r:
                    if en.get("n_local"):
                        r.update(n_local=en["n_local"], n_visita=en["n_visita"], invertido=al_reves(r, en))
                    resultados[ev["id"]] = r
                    continue
                if k < 0:
                    continue
                try:
                    j = leer_evento(ev, dep, liga)
                except (AttributeError, KeyError, TypeError, ValueError) as e:
                    avisos.append(f"{liga} {ev.get('id')}: {type(e).__name__}: {e}")
                    continue
                if not j:
                    est = _g(ev.get("status") or {}, "type", "state")
                    v = previos.get(ev["id"])
                    if est == "in" and v and datetime.fromisoformat(v["inicio"].replace("Z", "+00:00")) > ahora - timedelta(hours=5):
                        v = dict(v, estado="in", congelado=True)   # datos del previo, congelados al empezar
                        if v.get("n_local"):
                            enlaces[v["id"]] = dict(enlaces.get(v["id"]) or {}, inicio=v["inicio"])
                        juegos.append(v)
                    continue
                ini = datetime.fromisoformat(j["inicio"].replace("Z", "+00:00"))
                if (ini.astimezone(CARACAS).date() - hoy).days > (8 if dep in ("NFL", "NCAAF") else 2) \
                        or (dep not in ("NFL", "NCAAF") and ini.astimezone(CARACAS).date().isoformat() not in dias) or ini < ahora - timedelta(hours=4):
                    continue
                # foto propia (solo antes de empezar: en vivo la línea ya no es de apertura a cierre)
                fs = fotos.setdefault(j["id"], {"inicio": j["inicio"], "f": []})
                if j["estado"] == "pre" and j["p"]:
                    fs["f"].append([ahora.isoformat(timespec="minutes"), j["p"]["l"], j["hcp"], j["tot"]])
                    fs["f"] = fs["f"][-60:]
                serie = fs["f"]
                j["serie"] = [x[1] for x in serie]
                atras = [x for x in serie if datetime.fromisoformat(x[0]) <= ahora - timedelta(hours=RECIENTE_H)]
                if atras and j["p"]:
                    j["d3h"] = round(j["p"]["l"] - atras[-1][1], 4)   # cambio del local en las últimas horas
                j.update(lectura(j))
                j["reciente"] = bool(j.get("d3h") is not None and abs(j["d3h"]) >= RECIENTE_P)
                n = unir(j, nuestros)
                if n:
                    if n[2]:
                        invertir(j)
                    j["n_local"], j["n_visita"] = n[0], n[1]
                    for nuestro, de_espn in ((n[0], j["local"]), (n[1], j["visita"])):   # también con el nombre que usa la página
                        if escudo.get(de_espn):
                            logos["equipos"][nuestro] = escudo[de_espn]
                    enlaces[j["id"]] = {"n_local": n[0], "n_visita": n[1], "invertido": bool(n[2]), "deporte": dep,
                                        "inicio": j["inicio"], "ruta": ruta, "tl": j["tl"], "tv": j["tv"]}
                j["ruta"] = ruta
                juegos.append(j)
    try:
        juegos += lvbp_triunfobet(ahora, hoy, fotos, previos, avisos)
    except Exception as e:  # noqa: BLE001
        avisos.append(f"béisbol TriunfoBet: {type(e).__name__}: {e}")
    # fotos de juegos viejos fuera
    fotos = {k: v for k, v in fotos.items()
             if datetime.fromisoformat(v["inicio"].replace("Z", "+00:00")) > ahora - timedelta(days=2)}
    for k_, r_ in resultados.items():   # los guardados antes del 25-dic con la marca vieja
        if r_.get("n_local") and enlaces.get(k_):
            r_["invertido"] = al_reves(r_, enlaces[k_])
    lim = ahora - timedelta(days=45)
    resultados = {k: v for k, v in resultados.items() if datetime.fromisoformat(v["inicio"].replace("Z", "+00:00")) > lim}
    enlaces = {k: v for k, v in enlaces.items() if datetime.fromisoformat(v["inicio"].replace("Z", "+00:00")) > lim}
    with open(RESULTADOS, "w", encoding="utf-8") as fh:
        json.dump(resultados, fh, ensure_ascii=False, separators=(",", ":"))
    with open(ENLACES, "w", encoding="utf-8") as fh:
        json.dump(enlaces, fh, ensure_ascii=False, separators=(",", ":"))
    juegos.sort(key=lambda j: j["inicio"])
    doc = {"generado": ahora.astimezone(CARACAS).isoformat(timespec="minutes"), "fuente": "ESPN (líneas de DraftKings)",
           "juegos": juegos, "avisos": avisos}
    with open(SALIDA, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    with open(FOTOS, "w", encoding="utf-8") as fh:
        json.dump(fotos, fh, ensure_ascii=False, separators=(",", ":"))
    try:
        escudos_sportsdb(logos, avisos, nuestros)
        escudos_ncaa(logos, avisos)
        escudos_fuera_de_temporada(logos, avisos)
    except Exception as e:  # noqa: BLE001
        avisos.append(f"TheSportsDB: {type(e).__name__}")
    with open(LOGOS, "w", encoding="utf-8") as fh:
        json.dump(logos, fh, ensure_ascii=False, separators=(",", ":"))
    from collections import Counter
    print("mercado:", len(juegos), "juegos", dict(Counter(j["deporte"] for j in juegos)),
          "| fuertes:", sum(j["fuerte"] for j in juegos), "| unidos a la página:", sum("n_local" in j for j in juegos),
          "| avisos:", avisos[:5], "| resultados guardados:", len(resultados))


def marcador_final(ev, dep, liga, ruta):
    """Marcador de un juego terminado (None si no terminó o no se puede leer)."""
    comp = (ev.get("competitions") or [{}])[0] or {}
    st = _g(comp.get("status") or ev.get("status") or {}, "type") or {}
    if st.get("state") != "post" or not st.get("completed", True):
        return None
    if str(st.get("name", "")).upper() in ("STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_ABANDONED", "STATUS_FORFEIT"):
        return None
    eq = {c.get("homeAway"): c for c in comp.get("competitors") or [] if isinstance(c, dict)}
    if "home" not in eq or "away" not in eq:
        return None
    def pts(c):
        x = c.get("score")
        x = x.get("value") if isinstance(x, dict) else x
        try:
            return int(float(x))
        except (TypeError, ValueError):
            return None
    gl, gv = pts(eq["home"]), pts(eq["away"])
    if gl is None or gv is None:
        return None
    t = lambda c: c.get("team") or {}  # noqa: E731
    return {"deporte": dep, "liga": liga, "ruta": ruta, "inicio": ev.get("date"), "local": t(eq["home"]).get("displayName"),
            "visita": t(eq["away"]).get("displayName"), "tl": str(t(eq["home"]).get("id") or ""),
            "tv": str(t(eq["away"]).get("id") or ""), "gl": gl, "gv": gv, "detalle": st.get("shortDetail") or ""}


def _limpio(x):
    if isinstance(x, dict):
        return {k: _limpio(v) for k, v in x.items() if k not in ("link", "logos", "team", "tracking", "links")}
    if isinstance(x, list):
        return [_limpio(v) for v in x]
    return x


def sondeo():
    hoy = datetime.now(CARACAS)
    for ruta in RUTAS:
        f = (hoy + timedelta(days=1)).strftime("%Y%m%d")
        try:
            d = json.loads(bajar(f"{ESPN}/{ruta}/scoreboard?dates={f}&limit=300"))
        except Exception as e:  # noqa: BLE001
            print(ruta, f, "ERROR", e)
            continue
        evs = d.get("events", [])
        print(ruta, f, len(evs), "juegos,", sum(bool(e["competitions"][0].get("odds")) for e in evs), "con cuotas")


if __name__ == "__main__":
    if sys.argv[1:] == ["sondeo"]:
        sondeo()
    else:
        correr()
