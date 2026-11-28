"""Sondeo de statsapi para la LVBP: calendario con abridores probables y boxscore por jugador. Solo imprime."""
import json
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from actualizar import bajar, CARACAS  # noqa: E402

hoy = datetime.now(CARACAS).date()
d = json.loads(bajar(f"https://statsapi.mlb.com/api/v1/schedule?sportId=17&leagueId=135&startDate={hoy}&endDate={hoy + timedelta(days=1)}"
                     "&hydrate=probablePitcher,team"))
for x in d.get("dates", []):
    for g in x.get("games", []):
        t = g["teams"]
        print(g["gamePk"], g["gameDate"], g["status"]["detailedState"], t["away"]["team"]["name"], t["away"]["team"]["id"],
              (t["away"].get("probablePitcher") or {}).get("fullName"), "@", t["home"]["team"]["name"], t["home"]["team"]["id"],
              (t["home"].get("probablePitcher") or {}).get("fullName"))
d = json.loads(bajar(f"https://statsapi.mlb.com/api/v1/schedule?sportId=17&leagueId=135&startDate={hoy - timedelta(days=2)}&endDate={hoy - timedelta(days=1)}"))
pk = [g["gamePk"] for x in d.get("dates", []) for g in x.get("games", []) if g["status"].get("codedGameState") == "F"][0]
b = json.loads(bajar(f"https://statsapi.mlb.com/api/v1/game/{pk}/boxscore"))
t = b["teams"]["home"]
print("equipo", t["team"]["name"], "| bateadores", t.get("batters")[:5], "| lanzadores", t.get("pitchers"), "| orden", t.get("battingOrder"))
for pid in (t.get("batters") or [])[:2] + (t.get("pitchers") or [])[:1]:
    p = t["players"][f"ID{pid}"]
    print(p["person"]["fullName"], p.get("position", {}).get("abbreviation"), "| bateo", p.get("stats", {}).get("batting"),
          "| pitcheo", p.get("stats", {}).get("pitching"), "| battingOrder", p.get("battingOrder"))
