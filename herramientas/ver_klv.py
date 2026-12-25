import json,sys,time,urllib.request,gzip,base64
B="https://api.elections.kalshi.com/trade-api/v2"
def g(u,n=4):
    for i in range(n):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(B+u,headers={"User-Agent":"Mozilla/5.0","Accept":"application/json"}),timeout=25).read())
        except Exception as e:
            if i==n-1: print("SON fallo",u[:80],type(e).__name__,str(e)[:60]); return {}
            time.sleep(2+2*i)
S=[s for s in (g("/series?category=Sports").get("series") or []) if "LVBP" in s["ticker"].upper() or "VENEZUEL" in (s.get("title") or "").upper()]
print("SON series",[(s["ticker"],s["title"]) for s in S])
out={}
for s in S:
    ms,c=[],""
    while True:
        d=g(f"/markets?series_ticker={s['ticker']}&limit=1000"+(f"&cursor={c}" if c else "")); ms+=d.get("markets") or []; c=d.get("cursor") or ""
        if not c: break
        time.sleep(.3)
    out[s["ticker"]]=ms; print("SON",s["ticker"],len(ms),len({m["event_ticker"] for m in ms}),min((m["open_time"] for m in ms),default=""),max((m["close_time"] for m in ms),default=""),sum(float(m.get("volume_fp") or m.get("volume") or 0) for m in ms))
k=next(iter(out.values()))[:1] if out else []
print("SON ej",json.dumps(k)[:1500])
b=base64.b64encode(gzip.compress(json.dumps(out).encode())).decode(); print("SON bytes",len(b))
for i in range(0,len(b),30000): print("CRU klv",b[i:i+30000])
