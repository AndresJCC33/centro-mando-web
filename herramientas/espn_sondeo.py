"""Sondeo de la API pública de ESPN (bajas, boxscores por jugador, rangos de fechas). Solo imprime; no escribe nada.
Uso: python herramientas/espn_sondeo.py"""
import json
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from actualizar import bajar, CARACAS  # noqa: E402

ESPN = "https://site.api.espn.com/apis/site/v2/sports"
RUTAS = ["basketball/nba", "football/nfl", "hockey/nhl", "football/college-football", "basketball/mens-college-basketball",
         "soccer/eng.1", "soccer/arg.1", "soccer/eng.4"]


def j(url):
    try:
        return json.loads(bajar(url))
    except Exception as e:  # noqa: BLE001
        return {"_error": f"{type(e).__name__}: {e}"[:200]}


def corto(x, n=700):
    return json.dumps(x, ensure_ascii=False)[:n]


def limpiar(x, prof=0):
    if isinstance(x, dict):
        return {k: limpiar(v, prof + 1) for k, v in x.items()
                if k not in ("links", "logos", "logo", "headshot", "flag", "uid", "guid", "$ref", "alternateIds", "images")}
    if isinstance(x, list):
        return [limpiar(v, prof + 1) for v in x[:3]]
    return x


def main():
    hoy = datetime.now(CARACAS)
    for ruta in RUTAS:
        print("\n==========", ruta)
        # 1. bajas
        d = j(f"{ESPN}/{ruta}/injuries")
        if "_error" in d:
            print("injuries:", d["_error"])
        else:
            eqs = d.get("injuries", [])
            print("injuries: equipos", len(eqs), "| jugadores", sum(len(e.get("injuries", [])) for e in eqs))
            for e in eqs[:1]:
                print("  ", e.get("displayName"), corto(limpiar(e.get("injuries", [])[:2]), 900))
        # 2. rango de fechas en el marcador
        a, b = (hoy - timedelta(days=21)).strftime("%Y%m%d"), (hoy - timedelta(days=1)).strftime("%Y%m%d")
        extra = "&groups=50" if "college-basketball" in ruta else ("&groups=80" if "college-football" in ruta else "")
        for lim in ("&limit=300", ""):
            d = j(f"{ESPN}/{ruta}/scoreboard?dates={a}-{b}{lim}{extra}")
            print("rango 21 días", lim or "sin limit", ":", d.get("_error") or f"{len(d.get('events', []))} eventos")
        fin = []
        for k in range(1, 8):
            f = (hoy - timedelta(days=k)).strftime("%Y%m%d")
            d = j(f"{ESPN}/{ruta}/scoreboard?dates={f}&limit=300{extra}")
            fin = [e for e in d.get("events", []) if (e.get("status") or {}).get("type", {}).get("state") == "post"]
            if fin:
                print("día", f, len(fin), "terminados")
                break
        if not fin:
            continue
        ev = fin[-1]
        eq = ev["competitions"][0]["competitors"]
        print("evento", ev["id"], ev.get("name"), [(c["homeAway"], c["team"]["id"], c.get("score")) for c in eq])
        # 3. calendario de un equipo
        tid = eq[0]["team"]["id"]
        d = j(f"{ESPN}/{ruta}/teams/{tid}/schedule")
        print("calendario del equipo:", d.get("_error") or f"{len(d.get('events', []))} eventos")
        # 4. resumen del juego
        s = j(f"{ESPN}/{ruta}/summary?event={ev['id']}")
        if "_error" in s:
            print("summary:", s["_error"])
            continue
        print("summary claves:", list(s.keys()))
        bx = s.get("boxscore", {})
        print("boxscore claves:", list(bx.keys()))
        for tp in bx.get("players", [])[:1]:
            print(" equipo", tp.get("team", {}).get("displayName"))
            for cat in tp.get("statistics", [])[:6]:
                ats = cat.get("athletes", [])
                print("  cat", cat.get("name"), "| keys", cat.get("keys"), "| labels", cat.get("labels"),
                      "| n", len(ats))
                if ats:
                    a0 = ats[0]
                    print("    ej:", corto({"athlete": {k: a0.get("athlete", {}).get(k) for k in ("id", "displayName", "position")},
                                         "stats": a0.get("stats"), "starter": a0.get("starter"), "didNotPlay": a0.get("didNotPlay"),
                                         "reason": a0.get("reason"), "active": a0.get("active")}, 500))
        if s.get("rosters"):
            r0 = s["rosters"][0]
            print(" rosters equipo", r0.get("team", {}).get("displayName"), "n", len(r0.get("roster", [])))
            for p in r0.get("roster", [])[:2]:
                print("   ej:", corto({"athlete": {k: (p.get("athlete") or {}).get(k) for k in ("id", "displayName")},
                                     "position": (p.get("position") or {}).get("abbreviation"), "starter": p.get("starter"),
                                     "subbedIn": p.get("subbedIn"), "stats": p.get("stats")}, 900))
        if s.get("injuries"):
            print(" injuries en summary:", corto(limpiar(s["injuries"][:1]), 600))
        if bx.get("teams"):
            t0 = bx["teams"][0]
            print(" stats de equipo:", corto([(x.get("name"), x.get("displayValue")) for x in t0.get("statistics", [])], 800))
        if s.get("leaders"):
            print(" leaders:", corto(limpiar(s["leaders"][:1]), 500))


if __name__ == "__main__":
    main()
