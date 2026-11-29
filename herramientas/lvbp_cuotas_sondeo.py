"""Sondeo: ¿alguna fuente gratis y sin clave trae cuotas de la LVBP? Solo imprime."""
import json
from curl_cffi import requests as R

def ver(nombre, url, **kw):
    try:
        r = R.get(url, impersonate="chrome", timeout=25, **kw)
        t = r.text
        print(f"\n== {nombre} {r.status_code} {len(t)}b")
        print(t[:1500])
        return r
    except Exception as e:  # noqa: BLE001
        print(f"\n== {nombre} ERROR {type(e).__name__}: {e}")

# 365scores (competición LVBP = 5722)
r = ver("365 juegos", "https://webws.365scores.com/web/games/current/?appTypeId=5&langId=14&timezoneName=America/Caracas&userCountryId=108&competitions=5722")
try:
    gs = r.json().get("games", [])
    print("juegos:", len(gs))
    for g in gs[:4]:
        print(g.get("id"), g.get("startTime"), g["homeCompetitor"]["name"], g["awayCompetitor"]["name"], "odds" in g, json.dumps(g.get("odds"))[:600])
    if gs:
        gid = gs[0]["id"]
        ver("365 apuestas juego", f"https://webws.365scores.com/web/bets/lines/?appTypeId=5&langId=14&games={gid}")
        ver("365 juego", f"https://webws.365scores.com/web/game/?appTypeId=5&langId=14&gameId={gid}")
except Exception as e:  # noqa: BLE001
    print("365 parse", e)
# betexplorer / oddsportal (HTML)
ver("betexplorer", "https://www.betexplorer.com/baseball/venezuela/lvbp/")
# sofascore
ver("sofascore", "https://api.sofascore.com/api/v1/unique-tournament/11181/seasons")
