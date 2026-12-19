"""Sondeo (solo lee): ¿ESPN trae los resultados de la liga saudí (ksa.1)? Prueba formatos de fecha."""
import json
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))
from actualizar import bajar  # noqa: E402

for liga in ("ksa.1", "uefa.champions"):
    for q in ("dates=20261212", "dates=20261201-20261218", "dates=20261101-20261218&limit=200", "dates=20260801-20261218&limit=400"):
        u = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{liga}/scoreboard?{q}"
        try:
            d = json.loads(bajar(u))
            ev = d.get("events", [])
            fin = [e for e in ev if (e.get("status", {}).get("type", {}) or {}).get("completed")]
            print(liga, q, "→ eventos", len(ev), "terminados", len(fin), (ev[0]["date"], ev[-1]["date"]) if ev else "")
        except Exception as e:  # noqa: BLE001
            print(liga, q, "→ error", str(e)[:150])
