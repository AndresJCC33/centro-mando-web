import json, urllib.request
from datetime import date, timedelta
UA = {"User-Agent": "Mozilla/5.0"}
def get(u):
    try: return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25).read())
    except Exception as e: print("ERR", type(e).__name__, str(e)[:60], u[30:]); return {}
def hojas(n, r=()):
    r = r + (n.get("name") or n.get("abbreviation") or "?",)
    if (n.get("standings") or {}).get("entries"): yield r, n["standings"]["entries"]
    for c in n.get("children") or []: yield from hojas(c, r)
for p, extra in (("basketball/nba", "?level=3"), ("football/nfl", "?level=3"), ("hockey/nhl", "?level=3"), ("basketball/mens-college-basketball", ""), ("football/college-football", ""), ("soccer/eng.1", ""), ("soccer/gre.1", ""), ("soccer/uefa.champions", ""), ("soccer/ita.1", "")):
    d = get(f"https://site.api.espn.com/apis/v2/sports/{p}/standings{extra}"); hs = list(hojas(d))
    print("##", p, len(hs), "grupos", sum(len(e) for _, e in hs), "equipos", [h[0][-1] for h in hs][:8], "temp", str(d.get("season") or d.get("seasons") or "")[:0])
    if hs:
        e = hs[0][1][0]; print("  ", e["team"].get("id"), e["team"].get("displayName"), "nota", e.get("note")); print("  ", {s.get("type") or s.get("name"): s.get("displayValue") or s.get("summary") for s in e["stats"]})
for p, t in (("basketball/nba", 1), ("football/nfl", 21), ("hockey/nhl", 1), ("basketball/mens-college-basketball", 2086), ("football/college-football", 77), ("soccer/eng.1", 359), ("soccer/all", 359), ("soccer/all", 435)):
    for q in (("",) if "soccer" not in p else ("?fixture=true",)):
        d = get(f"https://site.api.espn.com/apis/site/v2/sports/{p}/teams/{t}/schedule{q}"); ev = d.get("events") or []
        f = [e for e in ev if e["competitions"][0]["status"]["type"]["state"] == "pre"]
        print("##cal", p, t, q, len(ev), "futuros", len(f), str((d.get("team") or {}).get("standingSummary")), (d.get("team") or {}).get("recordSummary"))
        for e in f[:3]: print("   ", e["date"], e.get("name"), "|", (e.get("league") or {}).get("name"), "|", (e.get("seasonType") or {}).get("name"), [ (c["homeAway"], c["team"].get("displayName"), c["team"].get("id")) for c in e["competitions"][0]["competitors"]], e["competitions"][0].get("neutralSite"))
for p, t in (("basketball/leagues/nba", 1), ("football/leagues/nfl", 21), ("hockey/leagues/nhl", 1), ("basketball/leagues/mens-college-basketball", 2086), ("football/leagues/college-football", 77)):
    y = 2027 if "ball/leagues/nfl" not in p and "college-football" not in p else 2026
    d = get(f"https://sports.core.api.espn.com/v2/sports/{p}/seasons/{y}/types/2/teams/{t}/ats"); print("##ats", p, json.dumps(d)[:700])
    d = get(f"https://sports.core.api.espn.com/v2/sports/{p}/seasons/{y}/types/2/teams/{t}/odds-records"); print("##odds", p, len(d.get("items") or []), json.dumps(d)[:500])
