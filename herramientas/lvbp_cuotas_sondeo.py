"""Sondeo 2: cuotas LVBP en 365scores (juegos por empezar) y betexplorer. Solo imprime."""
import json, re
from curl_cffi import requests as R

def get(url):
    return R.get(url, impersonate="chrome", timeout=25)

gs = get("https://webws.365scores.com/web/games/current/?appTypeId=5&langId=14&timezoneName=America/Caracas&userCountryId=108&competitions=5722").json().get("games", [])
fut = [g for g in gs if g.get("statusGroup") == 2]
print("por empezar:", [(g["id"], g["startTime"], g["homeCompetitor"]["name"], g["awayCompetitor"]["name"]) for g in fut])
for g in fut[:2]:
    for u in (f"https://webws.365scores.com/web/bets/lines/?appTypeId=5&langId=14&games={g['id']}",
              f"https://webws.365scores.com/web/bets/lines/?appTypeId=5&langId=14&games={g['id']}&userCountryId=108",
              f"https://webws.365scores.com/web/bets/lines/?appTypeId=5&langId=14&games={g['id']}&userCountryId=1",
              f"https://webws.365scores.com/web/game/?appTypeId=5&langId=14&gameId={g['id']}&userCountryId=1"):
        r = get(u)
        t = r.text
        i = t.find('"odds"') if '"odds"' in t else t.find('lines')
        print("\n==", u[-60:], r.status_code, len(t)); print(t[:300]); print('...', t[max(0, i - 200):i + 1500] if i > 0 else '')
h = get("https://www.betexplorer.com/baseball/venezuela/lvbp/").text
print("\n== betexplorer filas")
for m in re.finditer(r'<tr[^>]*>(.*?)</tr>', h, re.S):
    fila = m.group(1)
    if 'data-odd' in fila:
        txt = re.sub(r'<[^>]+>', ' ', fila); txt = re.sub(r'\s+', ' ', txt)
        print(txt[:200], re.findall(r'data-odd="([\d.]+)"', fila))
h2 = get("https://www.betexplorer.com/baseball/venezuela/lvbp/fixtures/").text
print("\n== betexplorer fixtures", len(h2))
for m in re.finditer(r'<tr[^>]*>(.*?)</tr>', h2, re.S):
    fila = m.group(1)
    if 'data-odd' in fila:
        txt = re.sub(r'<[^>]+>', ' ', fila); txt = re.sub(r'\s+', ' ', txt)
        print(txt[:200], re.findall(r'data-odd="([\d.]+)"', fila), re.findall(r'href="(/baseball/venezuela/lvbp/[^"]+)"', fila)[:1])
