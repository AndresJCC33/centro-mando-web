# velas de Kalshi por juego: args serie desde(AAAA-MM-DD) cada_n minutos_max
import json,sys,time,urllib.request,gzip,base64
from datetime import datetime,timedelta,timezone
B="https://api.elections.kalshi.com/trade-api/v2"; T0=time.time()
def g(u,n=4):
    for i in range(n):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(B+u,headers={"User-Agent":"Mozilla/5.0","Accept":"application/json"}),timeout=25).read())
        except Exception as e:
            if i==n-1: print("SON fallo",u[:110],type(e).__name__,str(e)[:60]); return {}
            time.sleep(1.5+2*i)
S=sys.argv[1]; d0=datetime.fromisoformat(sys.argv[2]+"T00:00:00+00:00"); N=int(sys.argv[3]); MX=int(sys.argv[4])*60; ms,c=[],""
while True:
    d=g(f"/markets?series_ticker={S}&limit=1000&min_close_ts={int(d0.timestamp())}"+(f"&cursor={c}" if c else "")); ms+=d.get("markets") or []; c=d.get("cursor") or ""
    if not c: break
E={}
for m in ms:
    if m.get("result") in("yes","no"): E.setdefault(m["event_ticker"],[]).append(m)
L=sorted(E.items(),key=lambda x:x[1][0].get("close_time") or "")[::-1][::N]; print("SON",S,"juegos",len(E),"uso",len(L)); out={}
for ev,mm in L:
    if time.time()-T0>MX: print("SON sin tiempo"); break
    f=datetime.fromisoformat((mm[0].get("close_time") or "").replace("Z","+00:00")); r=[]
    for m in mm:
        x=g(f"/series/{S}/markets/{m['ticker']}/candlesticks?start_ts={int((f-timedelta(hours=54)).timestamp())}&end_ts={int(f.timestamp())}&period_interval=60").get("candlesticks") or []
        v=lambda z,k:((z.get(k) or {}).get("close_dollars") or (z.get(k) or {}).get("close"))
        r.append([m["ticker"],m.get("yes_sub_title"),m["result"],[[z["end_period_ts"],v(z,"yes_bid"),v(z,"yes_ask"),z.get("volume_fp") or z.get("volume")] for z in x]]); time.sleep(.08)
    out[ev]=[mm[0].get("occurrence_datetime") or mm[0].get("expected_expiration_time"),mm[0].get("title"),r]
print("SON con velas",len(out)); z=base64.b64encode(gzip.compress(json.dumps(out).encode(),9)).decode(); print("SON bytes",len(z))
for i in range(0,len(z),30000): print("CRU kc",z[i:i+30000])
