"""Segundo sondeo de ESPN: nombres completos de estadísticas en fútbol, resumen antes del partido (alineaciones y bajas),
calendario de un equipo y lesiones en el resumen de NCAAF/NCAAB. Solo imprime."""
import json
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from actualizar import bajar, CARACAS  # noqa: E402

ESPN = "https://site.api.espn.com/apis/site/v2/sports"


def j(url):
    try:
        return json.loads(bajar(url))
    except Exception as e:  # noqa: BLE001
        return {"_error": f"{type(e).__name__}: {e}"[:200]}


def eventos(ruta, dia, extra=""):
    d = j(f"{ESPN}/{ruta}/scoreboard?dates={dia.strftime('%Y%m%d')}&limit=300{extra}")
    return d.get("events", [])


def main():
    hoy = datetime.now(CARACAS)
    # 1. fútbol: todas las estadísticas por jugador y por equipo de un partido terminado
    for ruta in ("soccer/eng.1", "soccer/esp.1"):
        fin = []
        for k in range(1, 9):
            fin = [e for e in eventos(ruta, hoy - timedelta(days=k)) if e["status"]["type"]["state"] == "post"]
            if fin:
                break
        if fin:
            s = j(f"{ESPN}/{ruta}/summary?event={fin[0]['id']}")
            r = s.get("rosters", [{}])[0].get("roster", [])
            nombres = sorted({st["name"] for p in r for st in (p.get("stats") or [])})
            print(ruta, "stats jugador:", nombres)
            con = [p for p in r if any(st["name"] == "totalShots" and st.get("value") for st in p.get("stats") or [])]
            if con:
                p = con[0]
                print("  ej", p["athlete"]["displayName"], {st["name"]: st.get("value") for st in p["stats"]},
                      "| subbedIn", p.get("subbedIn"), "subbedOut", p.get("subbedOut"), "starter", p.get("starter"),
                      "| plays", [k for k in p.keys()])
            print("  keyEvents tipos:", sorted({(k.get("type") or {}).get("text") for k in s.get("keyEvents", [])})[:20])
            print("  header comp:", json.dumps(s.get("header", {}).get("competitions", [{}])[0].get("status", {}), ensure_ascii=False)[:300])
    # 2. resumen ANTES de jugar (hoy/mañana): ¿alineaciones, bajas?
    for ruta, extra in (("soccer/eng.1", ""), ("soccer/arg.1", ""), ("football/college-football", "&groups=80"),
                        ("basketball/mens-college-basketball", "&groups=50"), ("basketball/nba", ""), ("football/nfl", "")):
        pre = []
        for k in (0, 1, 2):
            pre = [e for e in eventos(ruta, hoy + timedelta(days=k), extra) if e["status"]["type"]["state"] == "pre"]
            if pre:
                break
        print("\n==", ruta, "previos:", len(pre))
        if not pre:
            continue
        s = j(f"{ESPN}/{ruta}/summary?event={pre[0]['id']}")
        print("  claves:", list(s.keys()))
        if s.get("rosters"):
            print("  rosters:", [(x.get("team", {}).get("displayName"), len(x.get("roster", []))) for x in s["rosters"]])
        if s.get("injuries"):
            print("  injuries:", [(x.get("team", {}).get("displayName"), len(x.get("injuries", []))) for x in s["injuries"]])
        bx = s.get("boxscore", {})
        print("  boxscore:", list(bx.keys()), "| players:", len(bx.get("players", [])))
        if s.get("leaders"):
            l0 = s["leaders"][0]
            print("  leaders:", l0.get("team", {}).get("displayName"),
                  [(c.get("name"), [(x.get("athlete", {}).get("displayName"), x.get("displayValue")) for x in c.get("leaders", [])[:1]])
                   for c in l0.get("leaders", [])][:4])
        # calendario del equipo local
        tid = pre[0]["competitions"][0]["competitors"][0]["team"]["id"]
        c = j(f"{ESPN}/{ruta}/teams/{tid}/schedule")
        evs = c.get("events", [])
        fin = [e for e in evs if e["competitions"][0]["status"]["type"]["state"] == "post"]
        print("  calendario equipo", tid, ":", len(evs), "eventos,", len(fin), "terminados | temporada", c.get("season"),
              "| ej:", json.dumps({k: fin[-1].get(k) for k in ("id", "date", "name", "seasonType")}, ensure_ascii=False)[:250] if fin else "")
        if fin:
            comp = fin[-1]["competitions"][0]
            print("  ej competidores:", [(x["homeAway"], x["team"]["id"], x.get("score")) for x in comp["competitors"]])
    # 3. NCAAF: ¿cuántos juegos trae el marcador con y sin groups=80?
    for extra in ("", "&groups=80"):
        print("NCAAF sábado", extra or "(sin groups)", len(eventos("football/college-football", hoy, extra)))
    # 4. noticias de un equipo (para NCAAF sin reporte de lesiones)
    d = j(f"{ESPN}/football/college-football/news?team=249&limit=5")
    print("noticias North Texas:", d.get("_error") or [(a.get("headline"), a.get("published")) for a in d.get("articles", [])[:5]])


if __name__ == "__main__":
    main()
