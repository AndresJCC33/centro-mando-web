import urllib.request, urllib.error, datetime as dt
B="https://gamma-api.polymarket.com/events?"
a=dt.datetime.utcnow(); d0=f"{a:%Y-%m-%dT%H:%M:%SZ}"; d1=f"{a+dt.timedelta(hours=36):%Y-%m-%dT%H:%M:%SZ}"
for q in [f"series_id=10345&closed=false&limit=6&end_date_min={d0}&order=endDate&ascending=true",
          f"tag_id=745&closed=false&limit=6&end_date_min={d0}&order=endDate&ascending=true",
          f"tag_id=745&closed=false&limit=100&end_date_min={d0}&order=endDate&ascending=true",
          f"tag_id=745&closed=false&limit=100&offset=0&end_date_min={d0}&order=endDate&ascending=true",
          f"tag_id=745&closed=false&limit=6&end_date_min={d0}&end_date_max={d1}&order=endDate&ascending=true",
          f"tag_id=100350&closed=false&limit=100&offset=100&end_date_min={d0}&end_date_max={d1}",
          f"tag_id=100350&closed=false&limit=50&offset=50&end_date_min={d0}&end_date_max={d1}"]:
    try:
        r=urllib.request.urlopen(urllib.request.Request(B+q,headers={"User-Agent":"Mozilla/5.0"}),timeout=20); b=r.read(); print("OK", len(b), q)
    except urllib.error.HTTPError as e: print("ERR", e.code, e.read()[:200], q)
