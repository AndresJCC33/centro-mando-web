import urllib.request, json, gzip
E=json.load(open("datos/espn_enlaces.json")); R=json.load(open("datos/resultados.json"))
B="https://site.api.espn.com/apis/site/v2/sports/"
def g(u):
    r=urllib.request.urlopen(urllib.request.Request(u,headers={"Origin":"https://andresjcc33.github.io","User-Agent":"Mozilla/5.0","Accept-Encoding":"gzip"}),timeout=25); b=r.read()
    d=gzip.decompress(b) if b[:2]==b"\x1f\x8b" else b
    return json.loads(d),len(b),r.headers.get("Access-Control-Allow-Origin"),r.headers.get("Cache-Control")
ult={}
for k,v in E.items():
    if k in R: ult[v["ruta"]]=k
ult["football/college-football"]="401874416"   # UNLV-SDSU, en juego
ult["football/nfl"]=next((k for k,v in reversed(list(E.items())) if v["ruta"]=="football/nfl" and k in R),"")
for ruta in ("football/college-football","football/nfl","basketball/nba","basketball/mens-college-basketball","hockey/nhl","soccer/eng.1","soccer/gre.1"):
    k=ult.get(ruta)
    if not k: print("SON sin",ruta); continue
    try:
        j,n,c,cc=g(f"{B}{ruta}/scoreboard/{k}"); q=(j.get("competitions") or [{}])[0]
        print("SON ##",ruta,k,"scoreboard",n,c,cc,list(q)); print("SON st",json.dumps(q.get("status") or j.get("status"))[:300])
        for t in q.get("competitors",[])[:2]:
            print("SON eq",t.get("homeAway"),t.get("score"),"LS",json.dumps(t.get("linescores"))[:260],"STATS",json.dumps(t.get("statistics"))[:700],"LEAD",json.dumps(t.get("leaders"))[:300],"rec",json.dumps(t.get("records"))[:80])
        print("SON sit",json.dumps(q.get("situation"))[:600]); print("SON det",json.dumps(q.get("details"))[:500]); print("SON lead",json.dumps(q.get("leaders"))[:500])
    except Exception as e: print("SON",ruta,repr(e)[:200])
    try:
        j,n,c,cc=g(f"{B}{ruta}/summary?event={k}")
        print("SON ==",ruta,"summary",n,c,cc,{a:len(json.dumps(b)) for a,b in j.items()})
        bx=j.get("boxscore") or {}
        for t in (bx.get("teams") or [])[:1]: print("SON bt",t.get("homeAway"),json.dumps([(s.get("name"),s.get("label"),s.get("displayValue")) for s in t.get("statistics",[])])[:1500])
        for t in (bx.get("players") or [])[:1]:
            for s in t.get("statistics",[])[:3]: print("SON bp",s.get("name"),s.get("labels"),json.dumps((s.get("athletes") or [{}])[0])[:500])
        for kk in ("scoringPlays","keyEvents","plays"):
            if j.get(kk): print("SON",kk,len(j[kk]),json.dumps(j[kk][-1])[:600])
        if j.get("winprobability"): print("SON wp",json.dumps(j["winprobability"][-1]))
        if j.get("rosters"): print("SON ro",json.dumps(j["rosters"][0])[:300])
    except Exception as e: print("SON",ruta,repr(e)[:200])
