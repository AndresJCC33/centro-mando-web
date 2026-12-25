import json,urllib.request
def g(u):
    return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=20).read())
for d in ("20261219","20261220","20261219-20261220"):
    try:
        x=g(f"https://site.api.espn.com/apis/site/v2/sports/soccer/sui.1/scoreboard?dates={d}&limit=100"); print("SON",d,len(x.get("events",[])),[(e["shortName"],e["status"]["type"]["state"],[c.get("score") for c in e["competitions"][0]["competitors"]]) for e in x.get("events",[])][:8])
    except Exception as e: print("SON",d,type(e).__name__,e)
for u in ("https://www.thesportsdb.com/api/v1/json/3/eventsday.php?d=2026-12-19&l=4675","https://www.thesportsdb.com/api/v1/json/3/eventspastleague.php?id=4675"):
    try: x=g(u); print("SON",[(e["dateEvent"],e["strHomeTeam"],e["strAwayTeam"],e["intHomeScore"],e["intAwayScore"]) for e in (x.get("events") or [])][:12])
    except Exception as e: print("SON",type(e).__name__,e)
