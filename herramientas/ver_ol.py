import json,os,sys,time,urllib.request,urllib.parse,urllib.error
K=os.environ["ODDSPAPI_KEY"].strip()
def g(r,**p):
    time.sleep(3.3)
    try: return json.loads(urllib.request.urlopen(urllib.request.Request("https://api.oddspapi.io/v4/"+r+"?"+urllib.parse.urlencode(dict(p,apiKey=K)),headers={"User-Agent":"Mozilla/5.0","Accept":"application/json"}),timeout=60).read())
    except urllib.error.HTTPError as e: print("SON error",r,p,e.code,e.read().decode("utf-8","ignore")[:200].replace(K,"***"))
    except Exception as e: print("SON error",r,type(e).__name__)
def nums(o,q=""): return [x for k,v in o.items() for x in (nums(v,q+k+".") if isinstance(v,dict) else [(q+k,v)] if isinstance(v,(int,float)) else [])]
print("SON cuenta",nums(g("account") or {}))
b=g("bookmakers") or []; print("SON casas",len(b),json.dumps(b[:1])); s=sorted((x.get("slug") or x.get("bookmaker") or str(x)) if isinstance(x,dict) else str(x) for x in b); print("SON slugs"," ".join(s))
S=g("sports") or []; print("SON deportes",[(x.get("sportId"),x.get("sportName")) for x in S])
import re
for sid,pat in((11,r"NBA|NCAA"),(15,r"NHL"),(14,r"NFL|NCAA")):
    T=g("tournaments",sportId=sid) or []; print("SON torneos",sid,len(T),[(t["tournamentId"],t["tournamentName"],t.get("categoryName")) for t in T if re.search(pat,t["tournamentName"])][:14])
print("SON cuenta",nums(g("account") or {}))
