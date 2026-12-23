import json, urllib.request
from datetime import datetime, timedelta, timezone
def g(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=25))
import time
for ruta in ("basketball/nba", "football/nfl", "hockey/nhl", "basketball/mens-college-basketball", "football/college-football"):
    t = time.time()
    try:
        d = g(f"https://site.api.espn.com/apis/site/v2/sports/{ruta}/injuries")
    except Exception as e:
        print(ruta, type(e).__name__, e); continue
    xs = [(i.get("date"), eq["displayName"], i["athlete"]["displayName"], i.get("status"), i.get("shortComment")) for eq in d["injuries"] for i in eq["injuries"]]
    xs.sort(key=lambda x: x[0] or "", reverse=True)
    print("==", ruta, len(xs), "lesionados", round(time.time() - t, 1), "s")
    for x in xs[:14]: print("  ", *x)
    for x in xs:
        if "Knicks" in x[1] or "Jazz" in x[1]: print("  >>", *x)
for q in ("basketball/nba",):
    d = g(f"https://site.api.espn.com/apis/site/v2/sports/{q}/news?limit=15")
    for a in d["articles"]: print("N", a.get("published"), a.get("headline"))
    d = g("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261223")
    for e in d["events"]:
        if "NY" in e["shortName"] or "UTAH" in e["shortName"]:
            s = g(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={e['id']}")
            print(e["shortName"], [ (i["team"]["abbreviation"], [(k["athlete"]["displayName"], k["status"], k.get("date")) for k in i["injuries"]]) for i in s.get("injuries", [])])
            print(json.dumps(s.get("pickcenter"), ensure_ascii=False)[:900])
