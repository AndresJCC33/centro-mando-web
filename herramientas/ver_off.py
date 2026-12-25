import json,urllib.request,gzip,base64,time
def g(u): return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=60).read())
out=[]
for a,b in(("2025-10-10","2025-12-31"),("2026-01-01","2026-02-05"),("2026-10-10","2027-01-05")):
    d=g(f"https://statsapi.mlb.com/api/v1/schedule?sportId=17&leagueId=135&gameType=R,F,D,L,W&startDate={a}&endDate={b}&hydrate=officials")
    for x in d.get("dates",[]):
        for j in x["games"]: out.append([j["gamePk"],x["date"],j["gameDate"],j["gameType"],j["status"]["detailedState"],j["teams"]["home"]["team"]["name"],j["teams"]["away"]["team"]["name"],(j.get("venue") or {}).get("name"),[[o["officialType"],o["official"]["id"],o["official"]["fullName"]] for o in j.get("officials",[])],j.get("seriesDescription"),(j.get("status") or {}).get("startTimeTBD")])
print("SON",len(out),"con árbitros",sum(bool(x[8]) for x in out),"futuros con árbitros",[x for x in out if x[8] and x[1]>="2026-12-25"][:3])
for x in out:
    if x[1]>="2026-12-24": print("SON",x)
t=g("https://statsapi.mlb.com/api/v1/standings?leagueId=135&season=2026&hydrate=team")
print("SON tabla",[(r["team"]["name"],r["wins"],r["losses"],r.get("clinched"),r.get("eliminationNumber")) for q in t["records"] for r in q["teamRecords"]])
b=base64.b64encode(gzip.compress(json.dumps(out).encode())).decode()
for i in range(0,len(b),30000): print("CRU off",b[i:i+30000])
