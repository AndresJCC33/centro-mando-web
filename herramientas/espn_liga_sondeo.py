"""Sondeo: ¿ESPN trae los partidos de una liga en una fecha? python herramientas/espn_liga_sondeo.py sui.1 20261213 [sui.1 20261206 ...]
Solo imprime."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from actualizar import bajar  # noqa: E402

ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer"
a = sys.argv[1:]
for liga, fecha in zip(a[::2], a[1::2]):
    try:
        d = json.loads(bajar(f"{ESPN}/{liga}/scoreboard?dates={fecha}&limit=100"))
        evs = d.get("events", [])
        print(liga, fecha, "liga:", ((d.get("leagues") or [{}])[0] or {}).get("name"), "| partidos:", len(evs))
        for e in evs[:8]:
            c = e["competitions"][0]["competitors"]
            print("   ", e["date"], " - ".join(f"{x['team']['displayName']} {x.get('score')}" for x in c), e["status"]["type"]["name"])
    except Exception as e:  # noqa: BLE001
        print(liga, fecha, "ERROR", type(e).__name__, str(e)[:150])
