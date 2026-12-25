import urllib.request, json, gzip, base64
B="https://site.api.espn.com/apis/site/v2/sports/"
E={"nfl":"football/nfl/401873139","ncaaf":"football/college-football/401874416","nba":"basketball/nba/401910186","ncaab":"basketball/mens-college-basketball/401911194","nhl":"hockey/nhl/401892993","fut":"soccer/eng.1/401879202"}
g=lambda u: json.loads(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=30).read())
def sal(n,j): print("CRU",n,base64.b64encode(gzip.compress(json.dumps(j).encode())).decode())
for n,r in E.items():
    ruta,k=r.rsplit("/",1)
    sal(n+"_sb",g(f"{B}{ruta}/scoreboard/{k}")); j=g(f"{B}{ruta}/summary?event={k}")
    q={a:j.get(a) for a in ("boxscore","scoringPlays","keyEvents","winprobability","header")}; q["plays"]=[p for p in j.get("plays") or [] if p.get("scoringPlay")] if n=="nhl" else []
    sal(n+"_su",q)
sal("mlb_sb",g("https://statsapi.mlb.com/api/v1/schedule?gamePk=869893&hydrate=linescore"))
