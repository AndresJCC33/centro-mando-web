import json,os,sys,time,urllib.request,urllib.parse,urllib.error,gzip,base64
from datetime import datetime,timezone,timedelta
K=os.environ["ODDSPAPI_KEY"].strip(); T0=time.time(); ult=[0]
def g(r,**p):
    for i in range(3):
        time.sleep(max(0,3.05-(time.time()-ult[0]))); ult[0]=time.time()
        try: return json.loads(urllib.request.urlopen(urllib.request.Request("https://api.oddspapi.io/v4/"+r+"?"+urllib.parse.urlencode(dict(p,apiKey=K)),headers={"User-Agent":"Mozilla/5.0","Accept":"application/json"}),timeout=60).read())
        except urllib.error.HTTPError as e:
            if e.code!=429: print("SON error",r,e.code) if e.code!=404 else None; return None
            time.sleep(4)
        except Exception as e: print("SON error",r,type(e).__name__)
D=lambda s:datetime.fromisoformat(s.replace("Z","+00:00")); TID,SID=int(sys.argv[1]),int(sys.argv[2]); a,b=[datetime.fromisoformat(x+"T00:00:00+00:00") for x in sys.argv[3:5]]
m=[x for x in (g("markets",sportId=SID) or []) if x.get("sportId")==SID and x.get("playerProp") is not True and x.get("period") in("result","fulltime")]
MK={str(x["marketId"]):[x.get("marketName"),x.get("handicap"),x.get("marketType"),[[o.get("outcomeId"),o.get("outcomeName")] for o in x.get("outcomes",[])]] for x in m}; print("SON mercados",sorted({(v[0],v[2]) for v in MK.values()},key=str)[:14])
F=[]; x=a
while x<b: y=min(x+timedelta(days=9),b); F+=g("fixtures",tournamentId=TID,**{"from":x.strftime("%Y-%m-%dT%H:%M:%SZ"),"to":y.strftime("%Y-%m-%dT%H:%M:%SZ")}) or []; x=y
F=sorted({f["fixtureId"]:f for f in F if f.get("statusId")==2}.values(),key=lambda f:f["startTime"]); print("SON terminados",len(F)); out={}
for f in F:
    if time.time()-T0>820: print("SON sin tiempo, quedó en",f["startTime"]); break
    h=g("historical-odds",fixtureId=f["fixtureId"],bookmakers="pinnacle"); t=D(f["startTime"]); q={}
    for mid,mm in (((h or {}).get("bookmakers") or {}).get("pinnacle") or {}).get("markets",{}).items():
        if mid not in MK: continue
        for oid,o in mm.get("outcomes",{}).items():
            e=sorted(((D(z["createdAt"]),z.get("price"),z.get("active")) for z in (o.get("players") or {}).get("0") or []),key=lambda z:z[0]); e=[z for z in e if z[0]<=t and z[1]]
            if not e: continue
            at=lambda n:next((z[1] for z in reversed(e) if z[0]<=t-timedelta(hours=n)),None); q[f"{mid}|{oid}"]=[e[0][1],at(6),at(1),e[-1][1],round((t-e[-1][0]).total_seconds()/3600,2),int(bool(e[-1][2]))]
    out[f["fixtureId"]]=[f["startTime"],f["participant1Name"],f["participant2Name"],f.get("participant1Abbr"),f.get("participant2Abbr"),q]
print("SON con Pinnacle",sum(bool(v[5]) for v in out.values()),"de",len(out)); z=base64.b64encode(gzip.compress(json.dumps([MK,out]).encode(),9)).decode(); print("SON bytes",len(z))
for i in range(0,len(z),30000): print("CRU on",z[i:i+30000])
