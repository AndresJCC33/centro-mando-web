import urllib.request, json
L=json.load(open("datos/lvbp_abridores.json")); ks=list(L)
print("SON", len(ks), ks[-3:], json.dumps(L[ks[-1]],ensure_ascii=False)[:300])
for pk in ks[-2:]+ks[:1]:
    for u in (f"https://statsapi.mlb.com/api/v1/schedule?gamePk={pk}&hydrate=linescore", f"https://statsapi.mlb.com/api/v1/schedule?sportId=17&gamePk={pk}&hydrate=linescore&fields=dates,games,gamePk,status,detailedState,abstractGameState,linescore,currentInning,isTopInning,inningState,outs,teams,home,away,runs,score,team,name"):
        try:
            r=urllib.request.urlopen(urllib.request.Request(u,headers={"Origin":"https://andresjcc33.github.io","User-Agent":"Mozilla/5.0"}),timeout=20); b=r.read()
            print("SON",pk,len(b),"CORS",r.headers.get("Access-Control-Allow-Origin"),b.decode()[:900])
        except Exception as e: print("SON",pk,repr(e)[:200])
