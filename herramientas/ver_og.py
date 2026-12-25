# args: sportId torneos(coma) desde hasta cada_n minutos_max casas1 casas2
import json,os,sys,time,urllib.request,urllib.parse,urllib.error,gzip,base64
from datetime import datetime,timezone,timedelta
K=os.environ["ODDSPAPI_KEY"].strip(); T0=time.time(); ult=[0]
def g(r,**p):
    for i in range(4):
        time.sleep(max(0,3.05-(time.time()-ult[0]))); ult[0]=time.time()
        try: return json.loads(urllib.request.urlopen(urllib.request.Request("https://api.oddspapi.io/v4/"+r+"?"+urllib.parse.urlencode(dict(p,apiKey=K)),headers={"User-Agent":"Mozilla/5.0","Accept":"application/json"}),timeout=60).read())
        except urllib.error.HTTPError as e:
            if e.code!=429: print("SON error",r,e.code) if e.code!=404 else None; return None
            time.sleep(4)
        except Exception as e: print("SON error",r,type(e).__name__)
D=lambda s:datetime.fromisoformat(s.replace("Z","+00:00")); SID=int(sys.argv[1]); a,b=[datetime.fromisoformat(x+"T00:00:00+00:00") for x in sys.argv[3:5]]; N=int(sys.argv[5]); MX=int(sys.argv[6])*60
H=(48,36,24,18,12,9,6,4,3,2,1,.5,0)
m=[x for x in (g("markets",sportId=SID) or []) if x.get("sportId")==SID and x.get("playerProp") is not True and x.get("period") in("result","fulltime") and x.get("marketType") in("moneyline","1x2")]
MK={str(x["marketId"]):[x.get("marketName"),x.get("marketType"),x.get("period"),[[o.get("outcomeId"),o.get("outcomeName")] for o in x.get("outcomes",[])]] for x in m}; print("SON mercados",list(MK.items())[:4])
F=[]
for t in sys.argv[2].split(","):
    x=a
    while x<b: y=min(x+timedelta(days=9),b); F+=g("fixtures",tournamentId=int(t),**{"from":x.strftime("%Y-%m-%dT%H:%M:%SZ"),"to":y.strftime("%Y-%m-%dT%H:%M:%SZ")}) or []; x=y
F=sorted({f["fixtureId"]:f for f in F if f.get("statusId")==2}.values(),key=lambda f:f["startTime"]); print("SON terminados",len(F)); F=F[::-1][::N]; out={}
for f in F:
    if time.time()-T0>MX: print("SON sin tiempo, quedó en",f["startTime"]); break
    t=D(f["startTime"]); r={}
    for cs in sys.argv[7:]:
        ex={"outcomeId":[o[0] for k,v in MK.items() if v[1]==("1x2" if SID==10 else "moneyline") and v[2] in("fulltime","result") for o in v[3]][0]} if cs=="betfair-ex" else {}
        h=g("historical-odds",fixtureId=f["fixtureId"],bookmakers=cs,**ex)
        for bk,v in ((h or {}).get("bookmakers") or {}).items():
            q={}
            for mid,mm in v.get("markets",{}).items():
                if mid not in MK: continue
                for oid,o in mm.get("outcomes",{}).items():
                    e=sorted(((D(z["createdAt"]),z.get("price")) for z in (o.get("players") or {}).get("0") or [] if z.get("price")),key=lambda z:z[0])
                    l=[]
                    for n in H:
                        lim=t-timedelta(hours=n); u=[z for z in e if z[0]<=lim]; l.append([u[-1][1],round((lim-u[-1][0]).total_seconds()/3600,2)] if u else None)
                    if any(l): q[f"{mid}|{oid}"]=l
            if q: r[bk]=q
    out[f["fixtureId"]]=[f["startTime"],f["participant1Name"],f["participant2Name"],r]
print("SON con cuota",{k:sum(bool(v[3].get(k)) for v in out.values()) for k in ",".join(sys.argv[7:]).split(",")},"de",len(out)); z=base64.b64encode(gzip.compress(json.dumps([MK,out]).encode(),9)).decode(); print("SON bytes",len(z))
for i in range(0,len(z),30000): print("CRU og",z[i:i+30000])
