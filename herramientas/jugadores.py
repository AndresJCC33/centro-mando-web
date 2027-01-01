"""Bajas y apuestas por jugador de los juegos de hoy y mañana (deportes de ESPN y la LVBP por statsapi).

  python herramientas/jugadores.py            recolecta (caché de boxscores, lesiones, noticias) y arma datos/jugadores.json
  python herramientas/jugadores.py recolectar solo actualiza la caché

Entrada: datos/mercado.json (juegos de ESPN ya unidos a los nombres de la página, con los ids de cada equipo).
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
import jugadores_datos as JD  # noqa: E402
from emparejar import DATOS  # noqa: E402

SALIDA = os.path.join(DATOS, "jugadores.json")
CARACAS = timezone(timedelta(hours=-4))
HORAS = 50   # juegos que empiezan en las próximas 50 h


def juegos_proximos(ahora):
    m = json.load(open(os.path.join(DATOS, "mercado.json"), encoding="utf-8"))
    out = []
    for j in m.get("juegos", []):
        if not j.get("ruta") or not j.get("tl") or not j.get("tv"):
            continue
        ini = datetime.fromisoformat(j["inicio"].replace("Z", "+00:00"))
        horas = 8 * 24 if j.get("deporte") in ("NFL", "NCAAF") else HORAS   # 15-dic: la NFL, la semana completa
        if ini < ahora - timedelta(hours=4) or ini > ahora + timedelta(hours=horas):   # en juego: se sigue mostrando
            continue
        out.append(j)
    return out


def recolectar(ahora, cache=None):
    cache = cache or JD.Cache()
    js, previos = juegos_proximos(ahora), []
    for liga in JD.BEIS:   # el béisbol de invierno no está en ESPN: sale de statsapi
        try:
            js += JD.lvbp_proximos(ahora, HORAS, liga)
        except Exception as e:  # noqa: BLE001
            previos.append(f"juegos {liga}: {type(e).__name__}")
    equipos = {(j["ruta"], j["tl"]) for j in js} | {(j["ruta"], j["tv"]) for j in js}
    deporte_de = {j["ruta"]: j["deporte"] for j in js}
    n_cal, n_box, err = JD.actualizar_cache(cache, equipos, deporte_de, ahora)
    err = previos + err
    cache.guardar()
    print(f"recolectar: {len(js)} juegos, {len(equipos)} equipos | calendarios refrescados {n_cal} | boxscores nuevos {n_box}"
          f" | errores {len(err)} {err[:5]}")
    return cache, js, err


if __name__ == "__main__":
    ahora = datetime.now(timezone.utc)
    if sys.argv[1:2] == ["recolectar"]:
        recolectar(ahora)
    else:
        import jugadores_modelo as JM  # noqa: E402
        cache, js, err = recolectar(ahora)
        doc = JM.armar(cache, js, ahora, err)
        try:   # historial de altas y bajas: foto previa y calificación con el boxscore
            import props_historial as PH  # noqa: E402
            PH.correr(doc, ahora)
        except Exception as e:  # noqa: BLE001
            print("historial de props:", type(e).__name__, e)
        try:   # clima a la hora del juego (deportes al aire libre)
            import clima  # noqa: E402
            clima.correr(ahora)
        except Exception as e:  # noqa: BLE001
            print("clima:", type(e).__name__, e)
