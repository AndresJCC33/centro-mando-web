import sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import precios as P
from datetime import datetime,timezone
k=P.clave_odds(); 
for dep in ("basketball_nba","americanfootball_nfl"):
    try: d,i=P.api(f"/sports/{dep}/odds",k,regions="eu",markets="h2h,spreads,totals",oddsFormat="decimal")
    except Exception as e: print("SON error",type(e).__name__); continue
    a=datetime.now(timezone.utc); print("SON",dep,len(d),i.get("x-requests-last"),i.get("x-requests-remaining"),a.isoformat()[:19])
    for e in d[:12]:
        p=next((b for b in e["bookmakers"] if b["key"]=="pinnacle"),None)
        if not p: print("SON sin pin",e["home_team"]); continue
        ed=lambda s:(a-datetime.fromisoformat(s.replace("Z","+00:00"))).total_seconds()
        otros=[ed(m["last_update"]) for b in e["bookmakers"] if b["key"]!="pinnacle" for m in b["markets"] if m["key"]=="h2h" and m.get("last_update")]
        print("SON",e["home_team"],e["commence_time"][5:16],"casa",round(ed(p["last_update"])) if p.get("last_update") else None,[(m["key"],round(ed(m["last_update"])) if m.get("last_update") else None) for m in p["markets"]],"otras",round(min(otros)) if otros else None,round(max(otros)) if otros else None)
