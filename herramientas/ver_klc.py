import json,sys,time,urllib.request,gzip,base64,re
from datetime import datetime,timedelta,timezone
B="https://api.elections.kalshi.com/trade-api/v2"
def g(u,n=4):
    for i in range(n):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(B+u,headers={"User-Agent":"Mozilla/5.0","Accept":"application/json"}),timeout=25).read())
        except Exception as e:
            if i==n-1: print("SON fallo",u[:110],type(e).__name__,str(e)[:60]); return {}
            time.sleep(2+2*i)
M=dict(JAN=1,FEB=2,MAR=3,APR=4,MAY=5,JUN=6,JUL=7,AUG=8,SEP=9,OCT=10,NOV=11,DEC=12)
out={}; ej=0
for s in ("KXLVBPGAME","KXLVBPTOTAL"):
    ms,c=[],""
    while True:
        d=g(f"/markets?series_ticker={s}&limit=1000"+(f"&cursor={c}" if c else "")); ms+=d.get("markets") or []; c=d.get("cursor") or ""
        if not c: break
    for m in ms:
        r=re.search(r"-(\d\d)([A-Z]{3})(\d\d)(\d{4})",m["ticker"])
        if not r: continue
        ini=datetime(2000+int(r[1]),M[r[2]],int(r[3]),int(r[4][:2]),int(r[4][2:]),tzinfo=timezone(timedelta(hours=-5)))
        if ini>datetime.now(timezone.utc): continue
        a,b=int((ini-timedelta(hours=30)).timestamp()),int((ini+timedelta(minutes=40)).timestamp())
        x=g(f"/series/{s}/markets/{m['ticker']}/candlesticks?start_ts={a}&end_ts={b}&period_interval=60").get("candlesticks") or []
        y=g(f"/series/{s}/markets/{m['ticker']}/candlesticks?start_ts={int((ini-timedelta(minutes=100)).timestamp())}&end_ts={b}&period_interval=1").get("candlesticks") or []
        if x and not ej: print("SON ej",json.dumps(x[-1])[:700]); ej=1
        f=lambda z:[z["end_period_ts"],*(((z.get(k) or {}).get("close_dollars") or (z.get(k) or {}).get("close")) for k in ("yes_bid","yes_ask","price")),z.get("volume_fp") or z.get("volume")]
        out[m["ticker"]]=[int(ini.timestamp()),m.get("yes_sub_title"),m.get("result"),[f(z) for z in x],[f(z) for z in y]]; time.sleep(.12)
print("SON",len(out)); b=base64.b64encode(gzip.compress(json.dumps(out).encode())).decode(); print("SON bytes",len(b))
for i in range(0,len(b),30000): print("CRU klc",b[i:i+30000])
