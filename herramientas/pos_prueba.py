import json,urllib.request
def ab(u):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=20) as r: return json.loads(r.read())
for u in ("https://statsapi.mlb.com/api/v1/standings?leagueId=135&season=2026&hydrate=team","https://statsapi.mlb.com/api/v1/standings?leagueId=135&season=2027","https://statsapi.mlb.com/api/v1/leagues/135?season=2026","https://statsapi.mlb.com/api/v1/leagues/135?season=2027"):
    try:
        j=ab(u); r=j.get("records")
        print("SON",u[33:],len(r or []),json.dumps(j)[:500])
        for x in r or []:
            print("SON  ",x.get("standingsType"),x.get("lastUpdated"),(x.get("division") or {}).get("name"),[(t["team"]["name"],t["wins"],t["losses"],t.get("gamesBack"),(t.get("streak") or {}).get("streakCode"),t.get("runDifferential"),t.get("divisionRank"),t.get("leagueRank")) for t in x["teamRecords"]])
        if r: print("SON fila",json.dumps(r[0]["teamRecords"][0])[:2600])
    except Exception as e: print("SON FALLA",u[33:],e)
j=ab("https://statsapi.mlb.com/api/v1/schedule?sportId=17&leagueId=135&startDate=2026-10-01&endDate=2027-01-31")
import collections; print("SON tipos",collections.Counter((g["gameType"],g["status"]["abstractGameState"],g.get("seriesDescription")) for d in j["dates"] for g in d["games"]),j["dates"][0]["date"],j["dates"][-1]["date"])
