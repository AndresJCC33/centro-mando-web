"""Sondeo: árbitros NBA (official.nba.com y ESPN summary) y otras piezas del summary de ESPN."""
import json, re, urllib.request, datetime as dt
UA={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
def get(u, js=True):
    b=urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=25).read()
    return json.loads(b) if js else b.decode("utf-8","replace")
try:
    h=get("https://official.nba.com/referee-assignments/", js=False)
    print("OFICIAL len", len(h)); i=h.find("Crew Chief"); print("OFICIAL tabla:", re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",h[i:i+3000]))[:1500])
except Exception as e: print("OFICIAL ERR", e)
hoy=dt.datetime.utcnow()-dt.timedelta(hours=5)
for d,et in ((hoy,"hoy"),(hoy-dt.timedelta(days=1),"ayer")):
    sb=get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={d:%Y%m%d}")
    evs=sb.get("events",[])
    print(et, len(evs))
    for e in evs[:2]:
        s=get(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={e['id']}")
        print(" ", e["name"], e["status"]["type"]["name"], "keys:", list(s.keys()))
        gi=s.get("gameInfo",{}); print("   officials:", [(o.get("displayName"), (o.get("position") or {}).get("name")) for o in gi.get("officials",[])])
        print("   predictor:", json.dumps(s.get("predictor"))[:300])
        print("   ats:", json.dumps(s.get("againstTheSpread"))[:400])
        print("   pickcenter:", json.dumps(s.get("pickcenter"))[:400])
        c=e["competitions"][0]; print("   odds sb:", json.dumps(c.get("odds"))[:300])
