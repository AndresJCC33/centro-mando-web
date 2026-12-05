"""Sondeo (solo imprime): copas de fútbol que ofrece The Odds API (la lista de deportes no gasta créditos)."""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
import precios as P  # noqa: E402

k = P.clave_odds()
dep, info = P.api("/sports", k, all="true")
print("créditos:", info)
for d in sorted(dep, key=lambda x: x["key"]):
    if d["key"].startswith("soccer_"):
        print(f"{d['key']:48s} {d['title']:35s} {d.get('description',''):30s} {'ACTIVA' if d.get('active') else 'inactiva'}")
