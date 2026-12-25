"""Clima a la hora del juego para los deportes al aire libre (NFL, NCAAF, fútbol y LVBP) → datos/clima.json.

Fuentes gratis y sin clave:
  - estadio y si es techado: el scoreboard de ESPN (venue.indoor) para NFL, NCAAF y fútbol;
  - coordenadas: geocodificador de Open-Meteo (ciudad del estadio), guardadas en datos/cache/estadios.json;
  - pronóstico por hora: Open-Meteo (temperatura, probabilidad y milímetros de lluvia, viento y ráfagas).
LVBP: no está en ESPN; se usa la ciudad sede de cada equipo (todos sus estadios son abiertos).
Clave de cada juego: «deporte|local|visita|AAAA-MM-DD» con nuestros nombres (los de las tarjetas del análisis).
"""
import json
import os
import sys
import time
from urllib.parse import quote
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from curl_cffi import requests  # noqa: E402

DATOS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos")
SALIDA = os.path.join(DATOS, "clima.json")
ESTADIOS = os.path.join(DATOS, "cache", "estadios.json")
ESPN = "https://site.api.espn.com/apis/site/v2/sports"
GRUPOS = {"football/college-football": "&groups=80"}
CARACAS = timezone(timedelta(hours=-4))
AL_AIRE = ("NFL", "NCAAF", "Fútbol")
# LVBP: ciudad sede de cada equipo (estadios sin techo)
SEDE_LVBP = {"Tigres de Aragua": ("Maracay", "Venezuela"), "Tiburones de La Guaira": ("La Guaira", "Venezuela"),
             "Leones del Caracas": ("Caracas", "Venezuela"), "Navegantes del Magallanes": ("Valencia", "Venezuela"),
             "Cardenales de Lara": ("Barquisimeto", "Venezuela"), "Aguilas del Zulia": ("Maracaibo", "Venezuela"),
             "Caribes de Anzoategui": ("Puerto La Cruz", "Venezuela"), "Bravos de Margarita": ("Porlamar", "Venezuela")}
# 25-dic (auditoría): ESPN marca SoFi como abierto y tiene techo fijo. Los demás son respaldo por si ESPN falla
TECHADOS = ("SoFi", "Allegiant", "Caesars Superdome", "Ford Field", "U.S. Bank Stadium")
CODIGO = {0: "despejado", 1: "casi despejado", 2: "parcialmente nublado", 3: "nublado", 45: "niebla", 48: "niebla",
          51: "llovizna", 53: "llovizna", 55: "llovizna intensa", 61: "lluvia ligera", 63: "lluvia", 65: "lluvia fuerte",
          66: "lluvia helada", 67: "lluvia helada", 71: "nieve ligera", 73: "nieve", 75: "nieve fuerte", 77: "granizo fino",
          80: "chubascos", 81: "chubascos", 82: "chubascos fuertes", 85: "chubascos de nieve", 86: "chubascos de nieve",
          95: "tormenta", 96: "tormenta con granizo", 99: "tormenta con granizo"}


def _j(url, intentos=3):
    for i in range(intentos):
        try:
            r = requests.get(url, timeout=15)
            r.raise_for_status()
            return r.json()
        except Exception:  # noqa: BLE001
            if i == intentos - 1:
                raise
            time.sleep(2 * (i + 1))


def _leer(ruta, defecto):
    try:
        return json.load(open(ruta, encoding="utf-8"))
    except (OSError, ValueError):
        return defecto


def geocodificar(ciudad, pais, cache):
    k = f"{ciudad}|{pais}"
    if k in cache:
        return cache[k]
    d = _j(f"https://geocoding-api.open-meteo.com/v1/search?name={quote(ciudad)}&count=10&language=es&format=json")
    res = d.get("results") or []
    # preferir el país del estadio
    m = next((r for r in res if pais and (r.get("country") or "").lower() in (pais.lower(), _pais_es(pais).lower())), res[0] if res else None)
    cache[k] = [round(m["latitude"], 3), round(m["longitude"], 3), m.get("name"), m.get("country")] if m else None
    return cache[k]


def _pais_es(p):
    return {"USA": "Estados Unidos", "England": "Reino Unido", "Scotland": "Reino Unido", "Wales": "Reino Unido",
            "Spain": "España", "Germany": "Alemania", "Italy": "Italia", "France": "Francia", "Netherlands": "Países Bajos",
            "Belgium": "Bélgica", "Portugal": "Portugal", "Turkey": "Turquía", "Greece": "Grecia", "Austria": "Austria",
            "Denmark": "Dinamarca", "Brazil": "Brasil", "Argentina": "Argentina", "Mexico": "México", "Japan": "Japón"}.get(p, p)


def pronostico(lat, lon, cache):
    k = f"{lat},{lon}"
    if k not in cache:
        cache[k] = _j(f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&timezone=UTC&forecast_days=4"
                      "&hourly=temperature_2m,precipitation_probability,precipitation,wind_speed_10m,wind_gusts_10m,weather_code")["hourly"]
    return cache[k]


def a_la_hora(h, inicio):
    """Valores de la hora más cercana al inicio (Open-Meteo en UTC, formato AAAA-MM-DDTHH:00)."""
    t = datetime.fromisoformat(inicio.replace("Z", "+00:00")).astimezone(timezone.utc)
    clave = t.replace(minute=0, second=0, microsecond=0).strftime("%Y-%m-%dT%H:00")
    if clave not in h["time"]:
        return None
    i = h["time"].index(clave)
    # el juego dura 2-3 h: lluvia y viento, lo peor de esas horas
    js = range(i, min(i + 3, len(h["time"])))
    return {"temp": h["temperature_2m"][i], "lluvia_p": max((h["precipitation_probability"][j] or 0) for j in js),
            "lluvia_mm": round(sum((h["precipitation"][j] or 0) for j in js), 1),
            "viento": max(h["wind_speed_10m"][j] for j in js), "rafagas": max(h["wind_gusts_10m"][j] for j in js),
            "cielo": CODIGO.get(h["weather_code"][i], "")}


def notas(dep, w):
    """Qué mirar, en palabras; sin cifras de efecto inventadas."""
    n = []
    if w["viento"] >= 25 or w["rafagas"] >= 45:
        n.append({"NFL": "Viento fuerte: complica pases largos y patadas; suele pesar en el total.",
                  "NCAAF": "Viento fuerte: complica pases largos y patadas; suele pesar en el total.",
                  "Fútbol": "Viento fuerte: juego más impreciso, sobre todo por arriba.",
                  "LVBP": "Viento fuerte: puede ayudar o frenar los batazos según hacia dónde sople."}[dep])
    if w["lluvia_p"] >= 60 or w["lluvia_mm"] >= 3:
        n.append("Lluvia probable: cancha pesada y balón resbaloso." if dep != "LVBP" else "Lluvia probable: riesgo de demora o juego suspendido.")
    if w["temp"] is not None and w["temp"] <= 0:
        n.append("Frío bajo cero.")
    elif w["temp"] is not None and w["temp"] >= 32:
        n.append("Mucho calor: desgaste físico." if dep != "LVBP" else "Mucho calor: la pelota viaja más.")
    return n


def correr(ahora=None):
    ahora = ahora or datetime.now(timezone.utc)
    t0 = time.time()
    enl = _leer(os.path.join(DATOS, "espn_enlaces.json"), {})
    est = _leer(ESTADIOS, {})
    pron, sal, err = {}, {}, []
    # eventos de ESPN unidos a nuestras tarjetas, en las próximas 50 h (o empezados hace menos de 3 h)
    evs = {}
    for eid, x in enl.items():
        if x.get("deporte") not in AL_AIRE or not x.get("n_local") or not x.get("ruta"):
            continue
        ini = datetime.fromisoformat(x["inicio"].replace("Z", "+00:00"))
        if ahora - timedelta(hours=3) <= ini <= ahora + timedelta(hours=50):
            evs[eid] = x
    venue = {}
    # ESPN arma el calendario con la fecha de EE. UU. (un juego del lunes 9:15 pm ET es «martes» en UTC): se piden los dos días
    pedir = set()
    for x in evs.values():
        ini = datetime.fromisoformat(x["inicio"].replace("Z", "+00:00"))
        pedir.add((x["ruta"], ini.strftime("%Y%m%d")))
        pedir.add((x["ruta"], (ini - timedelta(hours=6)).strftime("%Y%m%d")))
    for ruta, dia in sorted(pedir):
        try:
            d = _j(f"{ESPN}/{ruta}/scoreboard?dates={dia}{GRUPOS.get(ruta, '')}&limit=500")
        except Exception as e:  # noqa: BLE001
            err.append(f"{ruta} {dia}: {type(e).__name__}")
            continue
        for ev in d.get("events", []):
            v = ((ev.get("competitions") or [{}])[0].get("venue") or {})
            venue[ev["id"]] = v
    for eid, x in evs.items():
        v = venue.get(eid)
        if v is None:
            continue
        clave = f"{x['deporte']}|{x['n_local']}|{x['n_visita']}|{datetime.fromisoformat(x['inicio'].replace('Z', '+00:00')).astimezone(CARACAS).date()}"
        nombre = v.get("fullName") or ""
        if v.get("indoor") or any(t in nombre for t in TECHADOS):
            sal[clave] = {"estadio": nombre, "techado": True}
            continue
        ad = v.get("address") or {}
        ciudad, pais = ad.get("city"), ad.get("country") or ("USA" if ad.get("state") else "")
        if not ciudad:
            continue
        try:
            g = geocodificar(ciudad, pais, est)
            if not g:
                continue
            w = a_la_hora(pronostico(g[0], g[1], pron), x["inicio"])
        except Exception as e:  # noqa: BLE001
            err.append(f"{ciudad}: {type(e).__name__}")
            continue
        if w:
            sal[clave] = {"estadio": nombre, "ciudad": ciudad, "techado": False, **w, "notas": notas(x["deporte"], w)}
    # LVBP: tarjetas del análisis y ciudad sede
    for g in _leer(os.path.join(DATOS, "juegos_analisis.json"), {}).get("juegos", []):
        if g.get("deporte") != "LVBP" or g.get("sin_hora") or g["local"] not in SEDE_LVBP:
            continue
        ini = datetime.fromisoformat(g["inicio"])
        if not (ahora - timedelta(hours=3) <= ini <= ahora + timedelta(hours=50)):
            continue
        ciudad, pais = SEDE_LVBP[g["local"]]
        try:
            c = geocodificar(ciudad, pais, est)
            w = a_la_hora(pronostico(c[0], c[1], pron), g["inicio"]) if c else None
        except Exception as e:  # noqa: BLE001
            err.append(f"{ciudad}: {type(e).__name__}")
            continue
        if w:
            sal[f"LVBP|{g['local']}|{g['visita']}|{g['inicio'][:10]}"] = {"estadio": "", "ciudad": ciudad, "techado": False, **w,
                                                                         "notas": notas("LVBP", w)}
    os.makedirs(os.path.dirname(ESTADIOS), exist_ok=True)
    json.dump(est, open(ESTADIOS, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    doc = {"generado": ahora.astimezone(CARACAS).isoformat(timespec="minutes"), "fuente": "Open-Meteo y ESPN", "juegos": sal, "avisos": err[:10]}
    json.dump(doc, open(SALIDA, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"clima ({time.time() - t0:.0f} s): {len(sal)} juegos ({sum(1 for v in sal.values() if v.get('techado'))} techados), {len(pron)} pronósticos", ("avisos: " + "; ".join(err[:5])) if err else "")


if __name__ == "__main__":
    correr()
