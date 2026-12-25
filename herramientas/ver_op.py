import json,os,time,urllib.request,urllib.parse,urllib.error,re
from datetime import datetime,timezone,timedelta
K=(os.environ.get("ODDSPAPI_KEY") or "").strip(); print("SON clave guardada",bool(K),"forma UUID",bool(re.fullmatch(r"[0-9a-fA-F-]{36}",K)))
def g(r,**p):
    time.sleep(3.5)
    try: return json.loads(urllib.request.urlopen(urllib.request.Request("https://api.oddspapi.io/v4/"+r+"?"+urllib.parse.urlencode(dict(p,apiKey=K)),headers={"User-Agent":"Mozilla/5.0","Accept":"application/json"}),timeout=60).read())
    except urllib.error.HTTPError as e: print("SON error",r,p,e.code,e.read().decode("utf-8","ignore")[:300].replace(K or "\0","***"))
    except Exception as e: print("SON error",r,type(e).__name__)
def cuenta():
    a=g("account"); f=lambda o,q="":[x for k,v in o.items() for x in (f(v,q+k+".") if isinstance(v,dict) else [(q+k,v)] if isinstance(v,(int,float)) else [])]
    print("SON cuenta",f(a) if isinstance(a,dict) else type(a).__name__)
if K:
    cuenta(); S=g("sports") or []; b=[s for s in S if "baseball" in json.dumps(s).lower()]; print("SON deporte",b)
    if b:
        T=g("tournaments",sportId=b[0].get("sportId") or b[0].get("id")) or []; print("SON torneos de béisbol",len(T))
        V=[t for t in T if re.search("venez|lvbp",json.dumps(t),re.I)]; print("SON venezuela",V)
        if not V: print("SON todos",[(t.get("tournamentName"),t.get("categoryName")) for t in T][:80])
        ah=datetime.now(timezone.utc)
        for t in V[:2]:
            F=g("fixtures",tournamentId=t["tournamentId"],**{"from":(ah-timedelta(days=5)).strftime("%Y-%m-%dT%H:%M:%SZ"),"to":(ah+timedelta(days=4)).strftime("%Y-%m-%dT%H:%M:%SZ")}) or []; print("SON juegos",len(F),json.dumps(F[:1])[:900])
            for f in F: print("SON  ",f.get("fixtureId"),f.get("startTime"),f.get("participant1Name"),"-",f.get("participant2Name"),f.get("statusId"),f.get("hasOdds"))
            fin=[f for f in F if f.get("statusId")==2][-2:]
            for f in fin:
                for bk in ("pinnacle,bet365,draftkings","kalshi,betcris,1xbet"):
                    h=g("historical-odds",fixtureId=f["fixtureId"],bookmakers=bk) or {}
                    print("SON hist",f["fixtureId"],bk,{q:(len(v.get("markets",{})),list(v.get("markets",{}))[:8]) for q,v in (h.get("bookmakers") or {}).items()})
            pr=[f for f in F if f.get("statusId")==0][:1]
            for f in pr:
                o=g("odds",fixtureId=f["fixtureId"]) or {}; print("SON casas ahora",{q:len(v.get("markets",{})) for q,v in (o.get("bookmakerOdds") or o.get("bookmakers") or {}).items()})
    cuenta()
