"""Descanso y calendario de cada equipo (21-dic, gratis: marcadores de ESPN). NBA, NHL y NFL.

Por equipo con juego hoy o mañana: días desde su último juego, si es el segundo de dos días seguidos, cuántos juegos
jugó en los últimos 7 días (NBA/NHL) y si su último juego fue de visitante (viene de viajar). En NBA y NHL el cansancio
pesa (segundo de dos seguidos, 3 juegos en 4 noches); en NFL importa el descanso corto (jueves) o largo (después de un
juego de lunes o una semana libre).

Escribe datos/descanso.json  {generado, equipos: {"NBA|Brooklyn Nets": {...}}}
"""
import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone

AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(AQUI, "..", "datos")
SALIDA = os.path.join(DATOS, "descanso.json")
CCS = timezone(timedelta(hours=-4))
LIGAS = {"NBA": ("basketball/nba", 8, 1), "NHL": ("hockey/nhl", 8, 1), "NFL": ("football/nfl", 21, 7)}   # (días atrás, días adelante)


def get(u):
    return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=25).read())


def juegos_liga(path, dias_atras, hoy, adelante=1):
    """[(fecha Caracas, local, visita, estado)] desde dias_atras antes hasta mañana."""
    out = []
    for k in range(-dias_atras, adelante + 1):
        f = hoy + timedelta(days=k)
        try:
            d = get(f"https://site.api.espn.com/apis/site/v2/sports/{path}/scoreboard?dates={f:%Y%m%d}&limit=100")
        except Exception as e:  # noqa: BLE001
            print(path, f, type(e).__name__)
            continue
        for ev in d.get("events", []):
            cs = ev["competitions"][0]["competitors"]
            loc = next((c["team"]["displayName"] for c in cs if c["homeAway"] == "home"), None)
            vis = next((c["team"]["displayName"] for c in cs if c["homeAway"] == "away"), None)
            ini = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(CCS)
            out.append((ini, loc, vis, ev["status"]["type"]["state"]))
    return sorted(set(out))


def main():
    hoy = datetime.now(CCS).date()
    equipos = {}
    for dep, (path, atras, adelante) in LIGAS.items():
        js = juegos_liga(path, atras, hoy, adelante)
        por_eq = {}
        for ini, loc, vis, est in js:
            for eq, casa in ((loc, True), (vis, False)):
                por_eq.setdefault(eq, []).append((ini, casa, est))
        for eq, xs in por_eq.items():
            prox = [x for x in xs if x[0].date() >= hoy and x[2] == "pre"]
            if not prox:
                continue
            p = prox[0]
            antes = [x for x in xs if x[0] < p[0] - timedelta(hours=6)]
            if not antes:
                continue
            u = antes[-1]
            dias = (p[0].date() - u[0].date()).days
            r = {"proximo": p[0].isoformat(timespec="minutes"), "ultimo": u[0].isoformat(timespec="minutes"),
                 "dias": dias, "seguidos": dias == 1, "ultimo_visita": not u[1], "proximo_casa": p[1]}
            if dep in ("NBA", "NHL"):
                r["en_7"] = sum(1 for x in antes if (p[0].date() - x[0].date()).days <= 7)
                r["en_4"] = sum(1 for x in antes if (p[0].date() - x[0].date()).days <= 3) + 1   # contando el de hoy
            equipos[f"{dep}|{eq}"] = r
        print(dep, len(js), "juegos leídos,", sum(1 for k in equipos if k.startswith(dep + "|")), "equipos con juego")
    doc = {"generado": datetime.now(CCS).isoformat(timespec="minutes"), "fuente": "ESPN (marcadores)", "equipos": equipos}
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
