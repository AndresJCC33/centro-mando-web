"""Sondeo 2: partidos del día en Polymarket por serie."""
import json, urllib.request, datetime as dt
def get(u): return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read())
sp = get("https://gamma-api.polymarket.com/sports")
want = ("nba", "nfl", "nhl", "epl", "lal", "ucl", "cbb", "cfb", "bun", "sea", "fl1", "mls")
for s in sp:
    if s.get("sport") in want: print("SP", s.get("sport"), s.get("series"), s.get("tags"))
hoy = dt.datetime.utcnow()
for s in sp:
    if s.get("sport") not in ("nba", "nhl", "nfl", "epl"): continue
    u = (f"https://gamma-api.polymarket.com/events?series_id={s['series']}&closed=false&limit=6"
         f"&end_date_min={hoy:%Y-%m-%dT00:00:00Z}&order=endDate&ascending=true")
    try:
        ev = get(u)
        for e in ev[:4]:
            ms = e.get("markets") or []
            print("EV", s["sport"], e.get("slug"), e.get("title"), e.get("startTime") or e.get("startDate"), e.get("endDate"), round(float(e.get("volume") or 0)),
                  [(m.get("sportsMarketType"), m.get("question"), m.get("outcomes"), m.get("outcomePrices"), m.get("bestBid"), m.get("bestAsk"), round(float(m.get("volume") or 0)), m.get("gameStartTime")) for m in ms[:4]])
    except Exception as ex: print("ERR", s["sport"], ex)
