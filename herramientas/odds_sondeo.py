"""Sondeo (solo imprime): qué más ofrece The Odds API con el plan 20K. Gasta ~10 créditos."""
import os
import sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(__file__))
import precios as P  # noqa: E402

k = P.clave_odds()
dep, info = P.api("/sports", k)
activos = {d["key"]: d["title"] for d in dep}
print("créditos:", info)
for c in ("basketball_nba", "soccer_turkey_super_league", "soccer_portugal_primeira_liga", "soccer_spl", "soccer_poland_ekstraklasa",
          "soccer_norway_eliteserien", "soccer_sweden_allsvenskan", "soccer_switzerland_superleague", "soccer_saudi_arabia_pro_league",
          "soccer_uefa_europa_league", "soccer_uefa_europa_conference_league", "soccer_england_league1", "soccer_france_ligue_two",
          "soccer_chile_campeonato", "soccer_conmebol_copa_libertadores", "soccer_fa_cup", "soccer_spain_copa_del_rey", "baseball_mlb"):
    print(f"{c:42s}", "ACTIVA" if c in activos else "no")
ahora = datetime.now(timezone.utc)
for sp in ("basketball_nba", "basketball_ncaab", "icehockey_nhl", "americanfootball_nfl"):
    d, info = P.api(f"/sports/{sp}/odds", k, regions="eu", markets="h2h,spreads,totals", oddsFormat="decimal")
    con = sum(1 for e in d if any(b["key"] == "pinnacle" for b in e["bookmakers"]))
    mk = {}
    for e in d:
        for b in e["bookmakers"]:
            if b["key"] == "pinnacle":
                for m in b["markets"]:
                    mk[m["key"]] = mk.get(m["key"], 0) + 1
    print(sp, "partidos", len(d), "con Pinnacle", con, "mercados Pinnacle", mk, "| créditos", info)
d, _ = P.api("/sports/basketball_nba/events", k)
pr = [e for e in d if datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00")) > ahora]
if pr:
    e = pr[0]
    o, info = P.api(f"/sports/basketball_nba/events/{e['id']}/odds", k, regions="eu,us", markets="player_points,player_rebounds",
                    oddsFormat="decimal")
    print("props NBA", e["home_team"], "| créditos", info)
    for b in o.get("bookmakers", []):
        print("  ", b["key"], [(m["key"], len(m["outcomes"])) for m in b["markets"]])
        if b["key"] == "pinnacle":
            print("   ej:", b["markets"][0]["outcomes"][:4])
