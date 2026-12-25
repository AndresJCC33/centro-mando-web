import json,os,sys,time,urllib.request,urllib.parse,urllib.error,gzip,base64
from datetime import datetime,timezone,timedelta
K=os.environ["ODDSPAPI_KEY"].strip(); T0=time.time(); ult=[0]
def g(r,**p):
    for i in range(3):
        time.sleep(max(0,3.15-(time.time()-ult[0]))); ult[0]=time.time()
        try: return json.loads(urllib.request.urlopen(urllib.request.Request("https://api.oddspapi.io/v4/"+r+"?"+urllib.parse.urlencode(dict(p,apiKey=K)),headers={"User-Agent":"Mozilla/5.0","Accept":"application/json"}),timeout=60).read())
        except urllib.error.HTTPError as e:
            if e.code!=429: print("SON error",r,e.code,e.read().decode("utf-8","ignore")[:160].replace(K,"***")); return None
            time.sleep(4)
        except Exception as e: print("SON error",r,type(e).__name__)
D=lambda s:datetime.fromisoformat(s.replace("Z","+00:00"))
a,b=[datetime.fromisoformat(x+"T00:00:00+00:00") for x in sys.argv[1:3]]; MK={}
if len(sys.argv)>3:
    m=g("markets",sportId=13) or []; print("SON mercados",len(m),json.dumps(m[:1])[:500]); m=[x for x in m if x.get("sportId")==13]
    MK={str(x["marketId"]):[x.get("marketName"),x.get("handicap"),x.get("period"),[[o.get("outcomeId"),o.get("outcomeName")] for o in x.get("outcomes",[])]] for x in m if x.get("playerProp") is not True}
F=[]; x=a
while x<b:
    y=min(x+timedelta(days=9),b); F+=g("fixtures",tournamentId=30997,**{"from":x.strftime("%Y-%m-%dT%H:%M:%SZ"),"to":y.strftime("%Y-%m-%dT%H:%M:%SZ")}) or []; x=y
F=list({f["fixtureId"]:f for f in F if f.get("statusId")==2}.values()); print("SON terminados",len(F)); out={}
for f in F:
    if time.time()-T0>800: print("SON sin tiempo"); break
    h=g("historical-odds",fixtureId=f["fixtureId"],bookmakers="bet365,1xbet,kalshi"); t=D(f["startTime"]); r={}
    for bk,v in ((h or {}).get("bookmakers") or {}).items():
        q={}
        for mid,m in v.get("markets",{}).items():
            for oid,o in m.get("outcomes",{}).items():
                e=sorted(((D(z["createdAt"]),z.get("price"),z.get("active")) for z in (o.get("players") or {}).get("0") or []),key=lambda z:z[0]); e=[z for z in e if z[0]<=t and z[1]]
                if not e: continue
                at=lambda n:next((z[1] for z in reversed(e) if z[0]<=t-timedelta(hours=n)),None)
                q[f"{mid}|{oid}"]=[e[0][1],at(12),at(3),at(1),e[-1][1],round((t-e[0][0]).total_seconds()/3600,1),round((t-e[-1][0]).total_seconds()/3600,2)]
        r[bk]=q
    out[f["fixtureId"]]=[f["startTime"],f["participant1Name"],f["participant2Name"],r]
print("SON con cuota",{k:sum(bool(v[3].get(k)) for v in out.values()) for k in("bet365","1xbet","kalshi")})
z=base64.b64encode(gzip.compress(json.dumps([MK,out]).encode(),9)).decode(); print("SON bytes",len(z))
for i in range(0,len(z),30000): print("CRU oh",z[i:i+30000])
