"""Sondeo (solo lectura): ¿ESPN trae cuotas de apuestas por jugador gratis? Solo imprime."""
import json
from curl_cffi import requests as R
def j(u):
    r = R.get(u, impersonate="chrome", timeout=25); return r.status_code, (r.json() if r.ok else r.text[:200])
for dep, liga in (("basketball", "nba"), ("football", "nfl"), ("hockey", "nhl")):
    s, sb = j(f"https://site.api.espn.com/apis/site/v2/sports/{dep}/{liga}/scoreboard")
    evs = sb.get("events", []) if isinstance(sb, dict) else []
    print(f"\n==== {liga}: {len(evs)} juegos")
    for ev in evs[:2]:
        eid = ev["id"]
        base = f"https://sports.core.api.espn.com/v2/sports/{dep}/leagues/{liga}/events/{eid}/competitions/{eid}/odds"
        s, od = j(base)
        print(eid, ev["name"], "odds", s)
        items = od.get("items", []) if isinstance(od, dict) else []
        for it in items[:6]:
            ref = it.get("$ref") or ""
            s2, o = j(ref) if ref else (0, it)
            prov = (o.get("provider") or {}).get("name") if isinstance(o, dict) else None
            pid = (o.get("provider") or {}).get("id") if isinstance(o, dict) else None
            print("  proveedor", pid, prov, "claves", list(o.keys())[:15] if isinstance(o, dict) else o)
            if pid:
                s3, pb = j(f"{base}/{pid}/propBets?lang=en&region=us&limit=50")
                print("   propBets", s3, (json.dumps(pb)[:1500] if s3 == 200 else pb))
        break
