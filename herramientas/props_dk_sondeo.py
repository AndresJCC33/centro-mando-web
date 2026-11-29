"""Sondeo (solo imprime): todos los ítems de props de DraftKings de un jugador en un juego NBA, crudos."""
import json
import sys
import urllib.request

gid, pid = sys.argv[1], sys.argv[2]
u = f"https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/{gid}/competitions/{gid}/odds/100/propBets?lang=en&region=us&limit=1000"
d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))
print("items", len(d.get("items", [])), "count", d.get("count"), "pageCount", d.get("pageCount"))
n = 0
for it in d.get("items", []):
    if f"/athletes/{pid}" not in (it.get("athlete") or {}).get("$ref", ""):
        continue
    n += 1
    if n == 1:
        print(json.dumps(it)[:1500])
    o = it.get("odds") or {}
    print(it["type"].get("name"), "| total:", o.get("total"), "| dec:", (o.get("decimal") or {}).get("value"),
          "| am:", (o.get("american") or {}).get("value"), "| current:", json.dumps(it.get("current"))[:200], "| open:", json.dumps(it.get("open"))[:120],
          "| id:", it.get("id"), "| prop:", it.get("propBet", it.get("name")))
