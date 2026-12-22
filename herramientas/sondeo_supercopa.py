"""Sondeo 22-dic: qué fuentes traen la Supercoppa y qué otras copas faltan. Solo imprime; no gasta créditos (/sports y /events)."""
import json, re, sys, os
sys.path.insert(0, os.path.dirname(__file__))
import precios, triunfobet
from curl_cffi import requests as creq
k = precios.clave_odds()
d, info = precios.api("/sports", k, all="true"); print("créditos", info)
fut = {x["key"]: x for x in d if x["key"].startswith("soccer_")}
print("NO SEGUIMOS:", [(x["key"], x["title"], x["active"]) for x in fut.values() if x["key"] not in precios.LIGAS])
for c, x in fut.items():
    if x["active"] and c not in precios.LIGAS and "winner" not in c:
        try:
            e, _ = precios.api(f"/sports/{c}/events", k); print(" ", c, [(y["commence_time"], y["home_team"], y["away_team"]) for y in e[:4]])
        except Exception as z: print(" ", c, type(z).__name__)
e, _ = precios.api("/sports/soccer_italy_serie_a/events", k); print("serie a:", [(y["commence_time"], y["home_team"], y["away_team"]) for y in e][:14])
for r in ["ita.super_cup", "esp.super_cup", "ger.super_cup", "fra.super_cup", "eng.charity", "uefa.super_cup", "por.super_cup", "tur.super_cup", "ned.supercup", "bel.super_cup", "por.taca.portugal", "por.taca.da.liga", "ned.cup", "tur.1.cup", "sco.cis", "sco.tennents", "fifa.intercontinental_cup", "fifa.cwc", "bel.cup", "conmebol.libertadores", "ksa.kings.cup"]:
    try:
        j = creq.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{r}/scoreboard?dates=20261220-20270115", impersonate="chrome", timeout=25)
        js = j.json(); print("ESPN", r, j.status_code, (js.get("leagues") or [{}])[0].get("name"), [(v["date"], v["name"], bool(v["competitions"][0].get("odds"))) for v in js.get("events", [])][:4])
    except Exception as z: print("ESPN", r, type(z).__name__)
T = triunfobet.bajar(guardar=False)
print("TB:", [x for x in T["eventos"] if "Lazio" in x["local"] + x["visita"]])
print("TB fútbol torneos:", sorted({(x["pais"], x["torneo"]) for x in T["eventos"] if x["dep"] == "Fútbol"}))
s = creq.get("https://api.elections.kalshi.com/trade-api/v2/series?category=Sports", timeout=40).json().get("series") or []
print("Kalshi:", [(x["ticker"], x["title"]) for x in s if re.search("super ?c|supercoppa|supercopa", x["title"] + x["ticker"], re.I)])
