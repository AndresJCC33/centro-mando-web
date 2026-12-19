"""Sondeo (solo lee): ¿statsapi trae los abridores probables de la LVBP? Hoy, mañana y los últimos días."""
import json
import urllib.request
from datetime import date, timedelta

for k in (-3, -2, -1, 0, 1):
    f = (date.today() + timedelta(days=k)).isoformat()
    u = f"https://statsapi.mlb.com/api/v1/schedule?sportId=17&leagueId=135&date={f}&hydrate=probablePitcher"
    try:
        d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))
    except Exception as e:  # noqa: BLE001
        print(f, "error", e)
        continue
    for x in d.get("dates", []):
        for g in x.get("games", []):
            a, h = g["teams"]["away"], g["teams"]["home"]
            print(f, g.get("gamePk"), g.get("status", {}).get("detailedState"), "|", a["team"]["name"], "-", (a.get("probablePitcher") or {}).get("fullName"),
                  "@", h["team"]["name"], "-", (h.get("probablePitcher") or {}).get("fullName"))
