import json, gzip, datetime as dt
from curl_cffi import requests as rq
E=json.load(open("datos/espn_enlaces.json"))
def g(u,**k):
    r=rq.get(u,impersonate="chrome",timeout=25,**k); return r
def pr(n,u,f,**k):
    try:
        r=g(u,**k); print("SON ##",n,r.status_code,len(r.content),r.headers.get("access-control-allow-origin"),r.headers.get("last-modified"))
        if r.status_code==200: f(r)
        else: print("SON",r.text[:150].replace("\n"," "))
    except Exception as e: print("SON",n,repr(e)[:200])
J=lambda f: (lambda r: f(r.json()))
for d in ("20261223","20261224","20261225"):
    pr("nba lineups "+d,f"https://stats.nba.com/js/data/leaders/00_daily_lineups_{d}.json",J(lambda j: print("SON",json.dumps(j)[:1500])),headers={"Referer":"https://www.nba.com/"})
def by(dep,n=1,fut=False):
    a=[(v["inicio"],k,v) for k,v in E.items() if v["deporte"]==dep]; a.sort(); hoy="2026-12-25T00"
    p=[x for x in a if (x[0]>=hoy)==fut]; return p[:n] if fut else p[-n:]
B="https://site.api.espn.com/apis/site/v2/sports/"
def nhl(j):
    c=j["competitions"][0]
    for t in c["competitors"]: print("SON nhl",t["homeAway"],json.dumps(t.get("probables"))[:600])
for _,k,v in by("NHL",1,True): pr("nhl sb "+v["inicio"],f"{B}{v['ruta']}/scoreboard/{k}",J(nhl)); pr("nhl sum",f"{B}{v['ruta']}/summary?event={k}",J(lambda j: print("SON",{a:len(json.dumps(b)) for a,b in j.items()},json.dumps(j.get("goalies") or j.get("rosters"))[:700])))
def nfl(j): print("SON",{a:len(json.dumps(b)) for a,b in j.items()}); print("SON inj",json.dumps(j.get("injuries"))[:900]); print("SON bc",json.dumps(j.get("broadcasts"))[:400]); print("SON gi",json.dumps(j.get("gameInfo"))[:900])
for _,k,v in by("NFL",1,True): pr("nfl sum",f"{B}{v['ruta']}/summary?event={k}",J(nfl))
pr("nfl depth",f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/teams/21/depthcharts",J(lambda j: print("SON",json.dumps(j)[:1800])))
pr("nba depth",f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/9/depthcharts",J(lambda j: print("SON",json.dumps(j)[:1500])))
pr("nhl depth",f"https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/teams/1/depthcharts",J(lambda j: print("SON",json.dumps(j)[:900])))
pr("cfb depth",f"https://site.api.espn.com/apis/site/v2/sports/football/college-football/teams/2439/depthcharts",J(lambda j: print("SON",json.dumps(j)[:500])))
def nbas(j):
    print("SON",{a:len(json.dumps(b)) for a,b in j.items()}); 
    for t in (j.get("boxscore") or {}).get("players") or []: print("SON tit",[a["athlete"]["displayName"] for s in t["statistics"] for a in s["athletes"] if a.get("starter")])
for _,k,v in by("NBA",1): pr("nba sum",f"{B}{v['ruta']}/summary?event={k}",J(nbas))
for _,k,v in by("NCAAB",1): pr("ncaab sum",f"{B}{v['ruta']}/summary?event={k}",J(nbas))
def fut(j):
    for r in j.get("rosters") or []: print("SON ros",r["homeAway"],r.get("formation"),json.dumps((r.get("roster") or [])[:2])[:900],[ (x["athlete"]["displayName"],(x.get("position") or {}).get("abbreviation"),x.get("formationPlace")) for x in r.get("roster") or [] if x.get("starter")])
    print("SON gi",json.dumps(j.get("gameInfo"))[:600])
for _,k,v in by("Fútbol",1): pr("fut sum",f"{B}{v['ruta']}/summary?event={k}",J(fut))
for _,k,v in by("Fútbol",1,True): pr("fut fut "+v["inicio"],f"{B}{v['ruta']}/summary?event={k}",J(lambda j: print("SON",{a:len(json.dumps(b)) for a,b in j.items()})))
pr("nhl api",f"https://api-web.nhle.com/v1/schedule/2026-12-26",J(lambda j: print("SON",json.dumps(j["gameWeek"][0]["games"][:1])[:1200])))
pr("mlb lvbp","https://statsapi.mlb.com/api/v1/schedule?sportId=17&startDate=2026-12-25&endDate=2026-12-30&hydrate=probablePitcher,lineups,venue",J(lambda j: print("SON",j.get("totalGames"),json.dumps(j["dates"][:1])[:900])))
