import json
from curl_cffi import requests as rq
g=lambda u,**k: rq.get(u,impersonate="chrome",timeout=25,**k).json()
B="https://site.api.espn.com/apis/site/v2/sports/"
j=g("https://stats.nba.com/js/data/leaders/00_daily_lineups_20261223.json",headers={"Referer":"https://www.nba.com/"})
for x in j["games"][:2]: print("SON nba",x["gameId"],x["homeTeam"]["teamAbbreviation"],x["awayTeam"]["teamAbbreviation"],[(p["playerName"],p["position"],p["lineupStatus"],p["rosterStatus"]) for p in x["homeTeam"]["players"]])
print("SON claves",list(j["games"][0]), {p["lineupStatus"] for x in j["games"] for t in("homeTeam","awayTeam") for p in x[t]["players"]},{p["rosterStatus"] for x in j["games"] for t in("homeTeam","awayTeam") for p in x[t]["players"]})
for d in ("20261226","20261223"):
    j=g(f"{B}hockey/nhl/scoreboard?dates={d}")
    for e in j["events"][:3]:
        for t in e["competitions"][0]["competitors"]: print("SON nhl",d,e["name"],t["homeAway"],[k for k in t],json.dumps(t.get("probables"))[:700])
for dep,t in (("football/nfl",21),("basketball/nba",9),("hockey/nhl",1)):
    j=g(f"{B}{dep}/teams/{t}/depthcharts")
    for c in j["depthchart"]: print("SON dc",dep,c["name"],{k:[(a["displayName"],(a.get("injuries") or [{}])[0].get("status")) for a in v["athletes"][:3]] for k,v in c["positions"].items()})
ns=json.load(open("datos/espn_enlaces.json"))
j=g("https://api-web.nhle.com/v1/gamecenter/2026020601/landing"); print("SON nhlapi",{k:len(json.dumps(v)) for k,v in j.items()},json.dumps((j.get("matchup") or {}).get("goalieComparison"))[:900])
j=g("https://api-web.nhle.com/v1/gamecenter/2026020601/right-rail"); print("SON rail",{k:len(json.dumps(v)) for k,v in j.items()})
# fútbol: ¿cuánto antes publica ESPN?  próximos partidos de hoy/mañana con rosters
for r in ("eng.1","eng.2","ita.1","esp.1","sco.1","bel.1"):
    j=g(f"{B}soccer/{r}/scoreboard?dates=20261225-20261227"); print("SON fut",r,[(e["name"],e["date"],e["id"]) for e in j["events"][:3]])
