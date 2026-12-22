"""Sondeo 22-dic: ESPN y Kalshi para las supercopas. Solo imprime."""
from curl_cffi import requests as creq
B="https://site.api.espn.com/apis/site/v2/sports/soccer/"
for r in ["ita.super_cup","esp.super_cup","ger.super_cup","fra.super_cup","eng.charity","uefa.super_cup","tur.1.cup","gre.1.cup","eng.trophy","ita.1"]:
    for d in ("20261222",""):
        j=creq.get(f"{B}{r}/scoreboard"+(f"?dates={d}" if d else ""),impersonate="chrome",timeout=25); js=j.json()
        print("ESPN",r,d,j.status_code,(js.get("leagues") or [{}])[0].get("name"),js.get("message"),[(v["id"],v["date"],v["name"],[(o.get("provider",{}).get("name"),o.get("details"),o.get("overUnder")) for o in v["competitions"][0].get("odds") or [] if o]) for v in js.get("events",[])][:4])
for s in ("KXITASUPERCUPGAME","KXITASUPERCUPTOTAL","KXITASUPERCUPBTTS","KXESPSUPERCUPGAME","KXFRASUPERCUPGAME"):
    m=creq.get(f"https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker={s}&status=open&limit=20",timeout=30).json().get("markets") or []
    print("KALSHI",s,[(x["ticker"],x.get("yes_sub_title"),x.get("yes_bid_dollars"),x.get("yes_ask_dollars"),x.get("volume_fp") or x.get("volume")) for x in m])
