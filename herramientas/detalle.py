"""El detalle de cada juego empezado (26-dic, Andrés: «se acabó Brighton y no vi quién metió gol, la posesión, las tarjetas»).

El detalle de ESPN pesa cerca de medio mega por juego y con poca señal no llegaba. Aquí se guarda solo lo que se muestra (unos 5 KB)
en datos/detalle/<ruta>-<evento>.json, en el mismo sitio que la página:
  t: segundos; fin: 1 si ya terminó (no se vuelve a pedir); j: lo mínimo de la respuesta, que lee app.js; w: ya resuelto, para el reloj.
Gratis; en cada corrida de tb_rapido.yml, después de marcadores.py.
"""
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

import marcadores as M
import reloj as R

DIR = os.path.join(R.DATOS, "detalle")
MLB = "https://statsapi.mlb.com/api/v1/"
EST = {
    "soccer": [("possessionPct", "Posesión (%)"), ("totalShots", "Tiros"), ("shotsOnTarget", "Al arco"), ("wonCorners", "Córners"), ("foulsCommitted", "Faltas"), ("yellowCards", "Amarillas"),
               ("redCards", "Rojas"), ("offsides", "Fuera de juego"), ("saves", "Atajadas"), ("accuratePasses", "Pases buenos")],
    "basketball": [("fieldGoalPct", "Campo (%)"), ("threePointFieldGoalsMade-threePointFieldGoalsAttempted", "Triples"), ("totalRebounds", "Rebotes"), ("assists", "Asistencias"), ("turnovers", "Pérdidas")],
    "football": [("totalYards", "Yardas"), ("netPassingYards", "Por pase"), ("rushingYards", "Por tierra"), ("firstDowns", "Primeros downs"), ("turnovers", "Balones perdidos")],
    "hockey": [("shotsTotal", "Tiros al arco"), ("hits", "Golpes"), ("powerPlayGoals", "Goles con ventaja"), ("penaltyMinutes", "Min. de castigo")],
}
# los que pide app.js (EST_V) y no están arriba
MAS = {"fieldGoalsMade-fieldGoalsAttempted", "freeThrowsMade-freeThrowsAttempted", "steals", "blocks", "pointsInPaint", "fastBreakPoints", "fouls", "thirdDownEff", "sacksYardsLost",
       "totalPenaltiesYards", "possessionTime", "blockedShots", "faceoffPercent", "takeaways", "giveaways"}
EVENTO = {"Single": "sencillo", "Double": "doble", "Triple": "triple", "Home Run": "jonrón", "Walk": "base por bolas", "Intent Walk": "base intencional", "Hit By Pitch": "golpeado", "Sac Fly": "elevado de sacrificio",
          "Sac Bunt": "toque de sacrificio", "Groundout": "rodado", "Forceout": "rodado", "Fielders Choice": "jugada de selección", "Fielders Choice Out": "jugada de selección", "Field Error": "error",
          "Grounded Into DP": "doble play", "Wild Pitch": "lanzamiento desviado", "Passed Ball": "pasbol", "Balk": "balk"}


def archivo(k):
    return k.replace("/", "-") + ".json"


def minimo(k, j):
    """Solo los campos que se muestran, con la misma forma de la fuente."""
    q = lambda x, *ks: {a: x[a] for a in ks if x.get(a) is not None}  # noqa: E731
    dep = k.split("/")[0]
    if dep == "mlb":
        g = j["dates"][0]["games"][0]
        an = [{"result": q(p["result"], "event", "homeScore", "awayScore", "rbi"), "about": q(p["about"], "halfInning", "inning"), "matchup": {"batter": q(p["matchup"]["batter"], "fullName")}} for p in g.get("scoringPlays") or []]
        caja = {}
        for s in ("home", "away"):
            ps = [(p["person"]["fullName"], (p.get("stats") or {})) for p in (((j.get("box") or {}).get("teams") or {}).get(s) or {}).get("players", {}).values()]
            bat = [[n, b.get("hits", 0), b.get("atBats", 0), b.get("homeRuns", 0), b.get("rbi", 0), b.get("runs", 0)] for n, x in ps for b in [x.get("batting") or {}] if b.get("plateAppearances")]
            pit = [[n, b["inningsPitched"], b.get("earnedRuns", 0), b.get("strikeOuts", 0)] for n, x in ps for b in [x.get("pitching") or {}] if b.get("inningsPitched")]
            caja[s] = {"bat": sorted(bat, key=lambda b: (-b[3], -b[4], -b[1], -b[5]))[:4], "pit": sorted(pit, key=lambda b: -float(b[1]))[:3]}
        return {"dates": [{"games": [{"decisions": {a: q(x, "fullName") for a, x in (g.get("decisions") or {}).items()}, "scoringPlays": an}]}], "caja": caja}
    ids = {a for a, _ in EST[dep]} | MAS | ({"totalPasses"} if dep == "soccer" else set())
    c = ((j.get("header") or {}).get("competitions") or [{}])[0].get("competitors") or []
    bx = j.get("boxscore") or {}
    eq = lambda x: {"id": str((x.get("team") or {}).get("id") or "")}  # noqa: E731
    o = {"header": {"competitions": [{"competitors": [q(x, "id", "homeAway") for x in c]}]},
         "boxscore": {"teams": [{"team": eq(t), "statistics": [q(s, "name", "displayValue") for s in t.get("statistics") or [] if s.get("name") in ids]} for t in bx.get("teams") or []]}}
    if dep != "soccer":
        o["boxscore"]["players"] = [{"team": eq(t), "statistics": [
            {**q(s, "name", "labels"), **({} if s.get("labels") else q(s, "names")), "athletes": [{"athlete": q(a["athlete"], "id", "displayName", "shortName"), "stats": a["stats"]} for a in s.get("athletes") or [] if a.get("stats")]}
            for s in t.get("statistics") or [] if dep != "football" or s.get("name") in ("passing", "rushing", "receiving")]} for t in bx.get("players") or []]
    jug = lambda p: {**q(p, "scoringPlay", "homeScore", "awayScore", "shootout"), "type": q(p.get("type") or {}, "text"), "clock": q(p.get("clock") or {}, "displayValue"), "period": q(p.get("period") or {}, "number"),  # noqa: E731
                     "team": eq(p), "participants": [{"athlete": q(x.get("athlete") or {}, "displayName")} for x in p.get("participants") or []]}
    if dep == "soccer":
        o["keyEvents"] = [jug(p) for p in j.get("keyEvents") or [] if p.get("scoringPlay") or re.search(r"card|substitution", (p.get("type") or {}).get("text") or "", re.I)]
        o["rosters"] = [{"roster": [{"athlete": q(a["athlete"], "id"), "stats": [q(s, "name", "value") for s in a.get("stats") or [] if s.get("name") in ("totalShots", "shotsOnTarget", "foulsCommitted")]}
                                    for a in t.get("roster") or [] if a.get("starter") or a.get("subbedIn")]} for t in j.get("rosters") or []]
    elif dep == "football":
        o["scoringPlays"] = [{**jug(p), **q(p, "text")} for p in j.get("scoringPlays") or []]
    elif dep == "hockey":
        o["plays"] = [jug(p) for p in j.get("plays") or [] if p.get("scoringPlay")]
    return o


def reloj(k, j, inv=False):
    """Para el reloj, ya en español y con el local de la página primero: an (goles o carreras), tar (tarjetas), est (estadísticas) y jug."""
    dep, w = k.split("/")[0], {"an": [], "tar": [], "est": [], "jug": []}
    if dep == "mlb":
        g = j["dates"][0]["games"][0]
        for p in g["scoringPlays"]:
            r, a = p["result"], p["about"]
            m = [r["homeScore"], r["awayScore"]]
            m = m[::-1] if inv else m
            alta = a["halfInning"] == "top"
            w["an"].append([f'{"↑" if alta else "↓"}{a["inning"]}', "l" if alta == inv else "v", p["matchup"]["batter"]["fullName"], EVENTO.get(r["event"], ""), m])
        d = g["decisions"]
        w["jug"] = [[n, d[q]["fullName"]] for q, n in (("winner", "Ganó"), ("loser", "Perdió"), ("save", "Salvó")) if q in d]
        return w
    c = j["header"]["competitions"][0]["competitors"]
    loc = next((str(x["id"]) for x in c if x.get("homeAway") == ("away" if inv else "home")), "")
    lado = lambda t: "l" if t["id"] == loc else "v"  # noqa: E731
    T = {lado(t["team"]): {s["name"]: s.get("displayValue") for s in t["statistics"]} for t in j["boxscore"]["teams"]}
    if set(T) == {"l", "v"}:
        w["est"] = [[n, T["l"].get(q), T["v"].get(q)] for q, n in EST[dep] if T["l"].get(q) is not None and T["v"].get(q) is not None]
        w["est"] = [[n, *(str(round(float(x))) for x in xs)] if n.endswith("(%)") else [n, *xs] for n, *xs in w["est"]]
    quien = lambda p: [x["athlete"].get("displayName", "") for x in p["participants"]]  # noqa: E731
    m = [0, 0]
    for p in j.get("keyEvents") or j.get("plays") or j.get("scoringPlays") or []:
        t, ps, cu = p["type"].get("text", ""), quien(p), p["clock"].get("displayValue", "")
        if dep == "soccer" and re.search(r"card", t, re.I):
            w["tar"].append([cu, lado(p["team"]), "r" if re.search(r"red", t, re.I) else "a", ps[0] if ps else ""])
        elif p.get("scoringPlay") or dep == "football":
            if p.get("shootout"):
                continue
            if dep == "soccer":
                m["lv".index(lado(p["team"]))] += 1
                q, n = list(m), (ps[0] if ps else "Gol") + (" (en contra)" if re.search("own goal", t, re.I) else " (penal)" if re.search("penalty", t, re.I) else "")
                w["an"].append([cu, lado(p["team"]), n, "" if "own" in t.lower() or len(ps) < 2 else "Asist.: " + ps[1], q])
            else:
                q = [p.get("homeScore"), p.get("awayScore")]
                n = re.split(r"\s+\d+ Yd", p.get("text", ""), maxsplit=1)[0] if dep == "football" else ps[0] if ps else "Gol"
                w["an"].append([f'{"C" if dep == "football" else "P"}{p["period"].get("number", "")} {cu}', lado(p["team"]), n, "Asist.: " + ", ".join(ps[1:3]) if dep == "hockey" and len(ps) > 1 else "", q[::-1] if inv else q])
    if dep == "basketball":
        for t in j["boxscore"].get("players") or []:
            s = (t["statistics"] or [{}])[0]
            L = s.get("labels") or s.get("names") or []
            if "PTS" in L:
                xs = sorted(s["athletes"], key=lambda a: -float(a["stats"][L.index("PTS")] or 0))[:3]
                w["jug"] += [[a["athlete"].get("shortName") or a["athlete"].get("displayName"), " · ".join(f"{a['stats'][L.index(c)]} {n}" for c, n in (("PTS", "pts"), ("REB", "reb"), ("AST", "ast"))), lado(t["team"])] for a in xs]
    return w


def pedir(k, abrir=M.bajar):
    r, e = k.rsplit("/", 1)
    if r != "mlb":
        return minimo(k, abrir(f"{M.ESPN}{r}/summary?event={e}"))
    j = abrir(f"{MLB}schedule?gamePk={e}&hydrate=linescore,decisions,scoringplays")
    return minimo(k, {**j, "box": abrir(f"{MLB}game/{e}/boxscore")})


def actualizar(marc, inv, d=DIR, ahora=None, abrir=M.bajar):
    """marc: los juegos de marcadores.json; inv: los enlaces que la fuente tiene con el local al revés."""
    ahora = ahora or time.time()
    os.makedirs(d, exist_ok=True)
    for n in set(os.listdir(d)) - {archivo(k) for k in marc}:
        os.remove(os.path.join(d, n))

    def uno(k):
        r = os.path.join(d, archivo(k))
        fin = M.fase(k, marc[k]["j"]) == "post"
        try:
            with open(r, encoding="utf-8") as f:
                if json.load(f).get("fin"):
                    return 0
        except (OSError, ValueError):
            pass
        try:
            j = pedir(k, abrir)
            o = {"t": int(ahora), "j": j, "w": reloj(k, j, k in inv)}
            if fin:
                o["fin"] = 1
            with open(r, "w", encoding="utf-8") as f:
                json.dump(o, f, ensure_ascii=False, separators=(",", ":"))
            return 1
        except Exception as e:  # noqa: BLE001  la fuente falla de mil maneras; el juego se vuelve a intentar en la corrida siguiente
            print("detalle", k, type(e).__name__, str(e)[:120])
            return -1
    with ThreadPoolExecutor(8) as ex:
        xs = list(ex.map(uno, marc))
    return xs.count(1), xs.count(-1)


def main():
    lee = lambda n: json.load(open(os.path.join(R.DATOS, n), encoding="utf-8"))  # noqa: E731
    marc = lee("marcadores.json")["juegos"]
    n, mal = actualizar(marc, {e[1:] for e in lee("vivo_enlaces.json")["juegos"].values() if e.startswith("!")})
    kb = sum(os.path.getsize(os.path.join(DIR, x)) for x in os.listdir(DIR)) / 1024
    print(f"detalle: {n} nuevos, {mal} fallaron, {len(os.listdir(DIR))} archivos, {kb:.0f} KB")


if __name__ == "__main__":
    main()
