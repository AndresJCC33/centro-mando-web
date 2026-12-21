"""Sondeo: ¿qué trae Polymarket (gamma API) para deportes?"""
import json, urllib.request
def get(u): return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read())
try:
    sp = get("https://gamma-api.polymarket.com/sports")
    print("sports:", [(s.get("sport"), s.get("series"), s.get("tags")) for s in sp][:40])
except Exception as e: print("sports", e)
for tag in ("nba", "nfl", "nhl", "epl"):
    try:
        ev = get(f"https://gamma-api.polymarket.com/events?tag_slug={tag}&closed=false&limit=5&order=startDate&ascending=true")
        for e in ev[:3]:
            ms = e.get("markets") or []
            print(tag, e.get("title"), e.get("startDate"), e.get("volume"), [(m.get("question"), m.get("outcomes"), m.get("outcomePrices"), m.get("volume"), m.get("sportsMarketType")) for m in ms[:3]])
    except Exception as ex: print(tag, ex)
