import urllib.request, urllib.error, datetime as dt, gzip, json, time
a=dt.datetime.utcnow(); d0=f"{a:%Y-%m-%dT%H:%M:%SZ}"; d1=f"{a+dt.timedelta(hours=36):%Y-%m-%dT%H:%M:%SZ}"
def get(u):
    r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0","Accept-Encoding":"gzip"}),timeout=30); b=r.read()
    if r.headers.get("Content-Encoding")=="gzip": b=gzip.decompress(b)
    return json.loads(b), len(b)
for q in [f"markets?tag_id=100350&sports_market_types=moneyline&closed=false&end_date_min={d0}&end_date_max={d1}&limit=500",
          f"markets?tag_id=745&sports_market_types=moneyline&closed=false&end_date_min={d0}&end_date_max={d1}&limit=500",
          f"markets?tag_id=101178&sports_market_types=moneyline&closed=false&end_date_min={d0}&end_date_max={d1}&limit=500"]:
    t=time.time()
    try:
        d,n=get("https://gamma-api.polymarket.com/"+q); print("OK", n, len(d), f"{time.time()-t:.1f}s", q[:60])
        from collections import Counter; print("  tipos", Counter(m.get("sportsMarketType") for m in d).most_common(5))
        for m in d[:4]: print("  ", m.get("question"), m.get("outcomes"), m.get("bestBid"), m.get("bestAsk"), m.get("gameStartTime"), m.get("volume"), [ (e.get("title"), e.get("slug")) for e in (m.get("events") or [])][:1], m.get("groupItemTitle"))
    except urllib.error.HTTPError as e: print("ERR", e.code, e.read()[:200], q)
