"""Sondeo: ¿funciona la confirmación con eventIds y cuánto cuesta? (1-2 créditos)"""
from datetime import datetime, timezone
import precios as P, pin_fresco as PF
pr = P.leer(P.SALIDA, {}); ah = datetime.now(timezone.utc)
l = next(l for l in pr["ligas"] if l["clave"] == "basketball_nba")
ev = [p for p in l["partidos"] if datetime.fromisoformat(p["inicio"]) > ah][:2]
d, i = P.api("/sports/basketball_nba/odds", P.clave_odds(), regions=P.REGIONES, markets="h2h", oddsFormat="decimal", eventIds=",".join(p["id"] for p in ev))
print("SONDEO pedidos", len(ev), "recibidos", len(d), "costo", i.get("x-requests-last"), "quedan", i.get("x-requests-remaining"))
for e in d:
    a = P.analizar_evento(e, ah); v = next(p for p in ev if p["id"] == e["id"])
    print("SONDEO", a["local"], a["visita"], [x["p"] for x in a["lados"]], "antes", [x["p"] for x in v["lados"]], v.get("act"))
